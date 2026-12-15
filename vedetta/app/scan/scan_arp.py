# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""scan_arp: moved out of scanner.py (see tools/split_module.py)."""
import asyncio
from .scan_common import is_valid_ipv4
from .. import netutil
from ..macaddr import device_mac, is_device_mac
from ..networks import registry
from .arpplan import parse_neighbor_entries, parse_neighbors
import contextlib
from .. import studio_events



ARP_TIMEOUT_S = 120.0   # arp-scan that does not finish is closed: the cycle goes on with the last result


async def arp_scan(targets: list[str] | None = None, timeout: float = ARP_TIMEOUT_S, interval_ms: int | None = None,
                   dest_mac: str | None = None) -> list[dict]:
    """Host discovery via ARP: layer 2 only, no ICMP/TCP fallback like nmap
    -sn. On a typical /24 it runs in 1-2 seconds instead of 3-5.
    targets None: the whole network of the interface (--localnet). Otherwise only those (addresses and CIDR blocks, see
    scan/arpplan.py), given on the standard input. A scan that does not end within `timeout` seconds is killed and TimeoutError raised.

    No logging in here: it is also called on every page refresh (behind
    a 15s cache, see get_cached_arp_by_ip in main.py), not only when
    the user launches a search - logging it anyway would have filled the buffer
    with routine events invisible to the user, burying in a few minutes
    the useful ones (real scans, errors). Whoever calls it for an
    explicit action (quick_scan) logs at that level.

    interval_ms: minimum pause between two packets (arp-scan --interval, milliseconds). Without it arp-scan sends about 500 packets a
    second, a burst that a weak Wi-Fi, a repeater or a mesh feels; with 20 ms the same sweep is spread over a few seconds.

    dest_mac: the request goes straight to this MAC instead of to everyone (arp-scan --destaddr; only with targets). A station in Wi-Fi power
    saving may sleep through the broadcasts, which the access point sends only after some beacons, while it keeps a frame sent to the
    station's own MAC until the station wakes (IEEE 802.11 power management). Anything but a device MAC is refused (ValueError)."""
    args = _arp_scan_args(targets, interval_ms, dest_mac)
    sent = studio_events.now()
    proc = await asyncio.create_subprocess_exec(
        *args, stdin=asyncio.subprocess.PIPE if targets else None,
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
    )
    try:
        out, _ = await asyncio.wait_for(proc.communicate("\n".join(targets).encode() if targets else None), timeout)
    except BaseException:       # timeout, or the cycle was cancelled: never leave the process running
        with contextlib.suppress(ProcessLookupError):
            proc.kill()
        await proc.wait()
        raise
    hosts = parse_arp_scan(out.decode(errors="replace"))
    # One block for the whole sweep: arp-scan does not give the time of each answer, so none is invented (studio_events.py).
    studio_events.note("arp", "arp", "", ts=sent, end=studio_events.now(), result="found" if hosts else "none", label=str(len(targets) if targets else "localnet"),
                       ips=[h["ip"] for h in hosts])
    if not hosts and proc.returncode not in (0, None):
        raise RuntimeError("arp-scan ended with code %s" % proc.returncode)   # not an empty network: the check keeps the last result
    return hosts


def _arp_scan_args(targets: list[str] | None, interval_ms: int | None, dest_mac: str | None) -> list[str]:
    """The command line of arp_scan; ValueError for a direct request without targets or with anything but a device MAC."""
    if dest_mac is not None and not (targets and is_device_mac(dest_mac)):
        raise ValueError("a direct ARP request needs targets and a device MAC")
    args = ["arp-scan", f"--interface={registry.main_interface()}", "-x"] + (["--file=-"] if targets else ["--localnet"])
    if interval_ms:
        args.append(f"--interval={int(interval_ms)}")
    if dest_mac:
        args.append("--destaddr=" + dest_mac.strip().lower().replace("-", ":"))
    return args


async def _neigh_text() -> str | None:
    """The text of `ip -4 -o neigh show dev <main interface>`; None if it cannot be read."""
    try:
        proc = await asyncio.create_subprocess_exec(
            "ip", "-4", "-o", "neigh", "show", "dev", registry.main_interface(),
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
        )
        out, _ = await asyncio.wait_for(proc.communicate(), 10)
    except Exception:
        return None
    return out.decode(errors="replace")


async def neighbors(net: str | None = None) -> list[dict]:
    """The neighbours the system has just seen answer (`ip neigh`): they cost no packet. [] if it cannot be read."""
    text = await _neigh_text()
    return parse_neighbors(text, net) if text is not None else []


async def neighbor_entries(net: str | None = None) -> list[dict]:
    """The neighbour table in every state that holds a MAC, with how long ago each entry was confirmed (1.0 step P7: a source of the
    inventory). Only read: no packet. [] if it cannot be read."""
    text = await _neigh_text()
    return parse_neighbor_entries(text, net) if text is not None else []


def with_neighbours(hosts: list[dict], neighbours: list[dict]) -> list[dict]:
    """The hosts of arp-scan followed by the neighbours it did not get (by address): what arp-scan said about an address wins (it has the vendor)."""
    seen = {h["ip"] for h in hosts}
    return hosts + [h for h in neighbours if h["ip"] not in seen]


def _interface_mac() -> str | None:
    """The MAC of the main interface of this computer (upper case), None when it cannot be read or is no device MAC."""
    try:
        with open(f"/sys/class/net/{registry.main_interface()}/address", encoding="ascii") as fh:
            mac = fh.read().strip().upper()
    except OSError:
        return None
    return mac if is_device_mac(mac) else None


def own_host(own_ip: str | None, arp_hosts: list[dict]) -> dict | None:
    """The computer the app runs on: ARP never lists it (nobody asks itself
    "who has this IP?"), so it is added by hand with the MAC of its network interface."""
    if not own_ip or any(h["ip"] == own_ip for h in arp_hosts):
        return None
    mac = _interface_mac()
    return {"ip": own_ip, "mac": mac, "vendor": None} if mac else None


def own_answer(ip: str | None) -> dict | None:
    """The answer of this computer at its own address (netutil.last_own, the address of the last reading of the network): it is there while
    the app runs, whatever ARP says, with the MAC of its interface (None when it cannot be read). None for any other address."""
    if not ip or ip != netutil.last_own:
        return None
    return {"ip": ip, "mac": _interface_mac(), "vendor": None}


def parse_arp_scan(text: str) -> list[dict]:
    """arp-scan lines -> hosts. An address that replies more than once ("DUP" lines,
    typical of repeaters and routers with proxy ARP, and of two devices on one address)
    appears only once: the first reply is the host, and the other MACs that replied for it
    (in order, each once) are listed in "also" - only on those addresses, with no judgment
    (the single MAC layer judges them in time, 1.0 step P3)."""
    hosts, by_ip = [], {}
    for ip, mac, vendor in _arp_rows(text):
        host = by_ip.get(ip)
        if host is None:
            by_ip[ip] = {"ip": ip, "mac": mac, "vendor": vendor}
            hosts.append(by_ip[ip])
        elif mac != host["mac"] and mac not in host.get("also", ()):
            host.setdefault("also", []).append(mac)
    return hosts


def _arp_rows(text: str):
    """(ip, MAC in capitals, vendor or None) of each valid line of arp-scan, in order; the same address may appear more than once."""
    for line in text.splitlines():
        parts = line.split("\t")
        if len(parts) >= 2 and is_valid_ipv4(parts[0]) and device_mac(parts[1], "arp-scan"):
            vendor = parts[2].strip() if len(parts) >= 3 and not parts[2].startswith("(Unknown") else None
            yield parts[0], parts[1].upper(), vendor
