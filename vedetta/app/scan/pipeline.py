# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""Single search flow: independent functions (steps) enabled by profiles.

Registry and defaults in flows.py, user choices in settings.json (key
"flows"), read on every run: changing a setting takes effect from the next
scan, without a restart.

Function -> primitive map in scanner.py:
  arp            scanner.arp_scan             host discovery (initial profile only)
  mdns           scanner.mdns_scan            passive Bonjour/Avahi names
  reverse_names  scanner.resolve_mdns_name    avahi reverse resolution, for IPs without a name
  ssdp           scanner.ssdp_scan            UPnP (once for the whole batch)
  netbios_snmp   scanner.protocol_scan        NetBIOS (light nmap -sU; no SNMP: no community is ever tried)
  ports_fast     (nmap flag)                  -p- with host-timeout 30s
  ports_all      (nmap flag)                  -p- with host-timeout 150s
  service_os     (nmap flag)                  -sV --version-light
  http_title     (nmap flag + direct GET)     --script http-title (with service_os) and
                                              HTTP confirmation of ports (_confirm_http_ports)
  adapter_probe  adapter shelly_gen1.probe    Shelly detection on port 80

Steps that are flags of the same nmap are composed into ONE single invocation
(compose_nmap_args). A step that depends on the output of another (http_title and
adapter_probe need the ports) is skipped with an INFO log, without errors,
when the dependency is missing."""
import asyncio
import time

from . import arpplan, dhcp, flows, scanner, touch_policy
from ..recognition import naming
from .adapters import shelly_gen1  # noqa: F401  the tests replace pipeline.shelly_gen1.probe with a fake one
from .. import macverdict
from ..applog import logger
from ..formatters import truncate_name
from ..networks import registry
from ..recognition.vendor_lookup import resolve_vendor_info
from ..storage import devices_config
from ..storage.history import history
from .pipeline_plan import Batch, NEEDS_PORTS, NMAP_PORT_STEPS, _log_skipped, _names_for, _wsd, active_steps, compose_nmap_args, prepare_batch, resolve_plan  # noqa: F401
from .pipeline_probes import _EMPTY_HOST, _attach_adapter_result, _confirm_web_identity, _merge_mdns_and_upnp_info, _merge_onvif_rtsp_igmp_info, _plan_nmap_scan, _probe_shelly_adapter, _read_tls_ssh_and_local_api, _run_parallel_probes  # noqa: F401


def calm_on_camera_evidence(batch: Batch, ip: str) -> Batch:
    """The calm profile (touch_policy.calm_batch) for an address that the batch itself shows as a camera (WS-Discovery NetworkVideoTransmitter), as for a card
    already known as one: a device not recognised yet gets the same care. The batch is never changed (it is shared by the devices of one search)."""
    types = (batch.wsd_info.get(ip) or {}).get("types") or []
    return touch_policy.calm_batch(batch) if touch_policy.is_camera({"scan_info": {"wsd_types": ", ".join(types)}}) else batch


async def scan_host(ip: str, batch: Batch, slow: bool = False) -> dict:
    """The profile's "per host" functions (composed nmap, NetBIOS/SNMP, web
    port confirmation, adapter) merged with the batch data. Returns the same dict that
    full_scan produced (plus the 'adapter'/'adapter_extra' keys). Behind the router only the steps of touch_policy.routed_steps."""
    if registry.through_router(ip):
        batch = touch_policy.routed_batch(batch)
    chosen, nmap_args, slow = await _plan_nmap_scan(batch, ip, slow)
    protocol_info, rtsp_info, info = await _run_parallel_probes(nmap_args, ip, slow, chosen)
    meta = _merge_mdns_and_upnp_info(info, ip, protocol_info, chosen, batch)
    _merge_onvif_rtsp_igmp_info(chosen, ip, rtsp_info, info, meta, batch)
    await _read_tls_ssh_and_local_api(chosen, info, ip)
    adapter, extra = await _confirm_web_identity(chosen, ip, info)
    adapter, extra = await _probe_shelly_adapter(chosen, info, ip, adapter, extra)
    return _attach_adapter_result(adapter, extra, info)


# ---- initial profile: initial search ----
def _dhcp_hostname(mac: str | None, ip: str | None) -> str | None:
    """The DHCP name heard for the MAC. A MAC lent by a repeater (#127) answers for several devices: there the name is only the one of the
    address that asked for it, not of every device behind the repeater."""
    entry = dhcp.seen.get((mac or "").lower()) or {}
    if macverdict.shared(mac) and entry.get("ip") != ip:
        return None
    return entry.get("hostname")


def _known_ips() -> list[str]:
    """Addresses of the configured devices first, then of the known ones (thread)."""
    ips = [c["ip"] for c in devices_config.load_devices() if c.get("ip")]
    return ips + [r["ip"] for r in history.known_all().values() if r.get("ip")]


async def _initial_targets(net: str | None, own_ip: str | None) -> list[str] | None:
    """None: the whole network (a /24 or smaller, or unreadable), as always. A wider network is asked as the periodic check asks it (scan/arpplan.py):
    with a mask of 255.0.0.0 the whole network is 16 million addresses, arp-scan would be killed after ARP_TIMEOUT_S and the search would fail.
    The blocks are not marked as asked: that stays with the periodic check."""
    if net is None:
        return None
    try:
        known = await asyncio.to_thread(_known_ips)
        blocks = await asyncio.to_thread(history.scan_blocks)
        plan = arpplan.plan(net, own_ip, known, blocks)
    except Exception:
        logger.exception("ARP plan of the search failed: only the network around this computer is asked")
        plan = arpplan.own_block_only(own_ip)
    return plan["targets"] if plan else None


async def run_initial() -> list[dict]:
    """Host discovery: ARP only, hence IP and MAC (and the MAC vendor). No name
    search: the only name that gets through is the DHCP one already heard, kept as an internal
    hint for the analysis that starts on adding (it is not shown)."""
    t0 = time.monotonic()
    try:
        net, own_ip = await registry.main()
    except Exception:
        net, own_ip = None, None
    targets = await _initial_targets(net, own_ip)
    logger.info("Started: ARP scan (%s)", "the whole LAN" if targets is None else "large network: %d blocks and the known devices" % sum("/" in t for t in targets))
    arp_hosts = await scanner.arp_scan(targets)
    arp_hosts = scanner.with_neighbours(arp_hosts, await scanner.neighbors(net))   # a device silent to broadcast ARP that the system has just seen (issue #35)
    me = scanner.own_host(own_ip, arp_hosts)
    if me:
        arp_hosts.append(me)
    logger.info("Completed (%.1fs): ARP scan, %d hosts found", time.monotonic() - t0, len(arp_hosts))
    hosts = []
    for h in arp_hosts:
        name, _ = naming.pick([("dhcp", _dhcp_hostname(h["mac"], h["ip"]))])
        hosts.append({
            "ip": h["ip"],
            "mac": h["mac"],
            **resolve_vendor_info(h["mac"], h["vendor"], [name]),
            "hostname": name,
            "ports": [],
        })
    return hosts


# ---- associative profile: scan of the chosen devices before adding them ----
async def run_associative(ip: str, name_hint: str | None = None, batch: Batch | None = None) -> dict:
    """Scan of a single host + adapter detection. It must stay
    fast (see compose_nmap_args). name_hint is the name already found by the
    initial search: it must be preserved, otherwise it would be lost (nmap alone
    rarely finds a hostname on a home LAN without local DNS)."""
    if batch is None:
        batch = await prepare_batch(flows.ASSOCIATIVE, [ip])
    info = await scan_host(ip, calm_on_camera_evidence(batch, ip))
    adapter, extra = info["adapter"], info["adapter_extra"]
    mac = info["mac"] or extra.get("mac")
    name, name_source = naming.pick([
        ("adapter", extra.get("name") if adapter == "shelly_gen1" else None),
        ("adapter", info.get("api_name")),  # local interface (Tasmota, ESPHome, Roku, Sonos...)
        ("mdns", name_hint), ("mdns", batch.mdns_names.get(ip)), ("onvif", info.get("onvif_name")),
        ("tls", naming.cn_host(info.get("tls_subject"))), ("web", naming.title_name(info.get("http_title"))),
        ("upnp", info.get("upnp_name")), ("dhcp", _dhcp_hostname(mac, ip)),
        ("netbios", info.get("netbios_name")), ("nmap", info["hostname"]),
    ])
    suggested_name = truncate_name(name) or ip
    suggested_port = scanner._guess_port(info["ports"])
    return {
        "ip": info["ip"],
        "mac": info["mac"] or extra.get("mac"),
        "hostname": info["hostname"],
        "ports": info["ports"],
        "adapter": adapter,
        "suggested_name": suggested_name,
        "name_source": name_source if name else None,
        "suggested_port": suggested_port,
        "shelly_extra": extra.get("extra") if adapter == "shelly_gen1" else None,
        # Data from the optional functions (os, title, NetBIOS/SNMP, UPnP...).
        "scan_info": scanner.format_scan_info(info),
    }


_running: dict[str, asyncio.Task] = {}


def cancel_associative(ips: list[str] | None = None) -> int:
    """Cancel the associative searches in progress (None = all). Returns how many."""
    n = 0
    for ip, task in list(_running.items()):
        if (ips is None or ip in ips) and not task.done():
            task.cancel()
            n += 1
    return n


# «Add all» (1.0.4): how many devices are analysed at once. Before, one after the other (each pilot waited to be alone, then its port scan held
# a heavy slot): about 23 s a device. Three: two port scans at a time (the heavy slots of scan_nmap, unchanged) and a third device on its pilot
# or its light steps meanwhile. More would only queue on those slots. Each device still gets one nmap at a time, as before: nothing is harder on
# any single device; the slow ones keep their verdict and their targeted scan (scan_nmap.pilot). For every request together, not each one.
ASSOCIATIVE_PARALLEL = 3
_associative_slots = asyncio.Semaphore(ASSOCIATIVE_PARALLEL)


async def _associative_batch(ips: list[str]) -> Batch:
    batch = await prepare_batch(flows.ASSOCIATIVE, ips)
    batch.shared_pilot = len(ips) > 1
    return batch


def start_associative(ips: list[str], hints: dict) -> list[asyncio.Task]:
    """Start the associative search on several IPs: the tasks start here (outside the
    SSE generator), so they carry on even if the browser disconnects. The
    batch functions (mDNS, SSDP) run only once, shared. At most ASSOCIATIVE_PARALLEL devices at once, in the order given."""
    batch_task = asyncio.create_task(_associative_batch(ips))

    async def one(ip: str) -> dict:
        async with _associative_slots:
            return await run_associative(ip, hints.get(ip), await batch_task)

    tasks = []
    for ip in ips:
        task = asyncio.create_task(one(ip))
        _running[ip] = task
        task.add_done_callback(lambda t, ip=ip: _running.pop(ip, None) if _running.get(ip) is t else None)
        tasks.append(task)
    return tasks


# ---- deep profile: deep search ----
async def run_deep(ip: str, batch: Batch, slow: bool = False) -> dict:
    """Deep scan of a host, with the batch data already ready
    (prepare_batch('deep', ips)). Used by the button and by nightly maintenance."""
    return await scan_host(ip, batch, slow)
