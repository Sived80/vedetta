# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""Builds the card of ONE device (probe_device): asks its adapter, adds what the search, Bonjour, DHCP and Home Assistant know, decides name, brand and "mobile", and
returns a single record. The decisions about names are in probe_names, the web address in probe_web, "mobile" in probe_mobile."""
from . import dhcp, presence, touch_policy
from .. import studio_events
from .probe_record import Brand, Facts, Naming, Signal, _build_probe_record
from .adapters import ADAPTERS
from ..formatters import should_show_title, wifi_quality, lan_quality
from ..recognition import brands, naming
from ..ha import ha_registry
from . import mdns_listener
from ..recognition.brands import match_model
from ..recognition.identity import battery_assess, default_gateway, identify_brand
from ..recognition import roles
from .probe_names import _GENERIC_MODELS, _add_announced_name_extras, _add_declared_service_extras, NameState, choose_automatic_name, name_from_brand_and_model, name_from_brand_and_type, name_from_network_role, prefer_home_assistant_name  # noqa: F401
from .probe_web import _unverified_url, _verified_pages, _web_open, _web_url  # noqa: F401
from .probe_mobile import _MOBILE_SERVICES, _is_mobile, _media_receiver, _probe_device_mobile  # noqa: F401

async def probe_device(device: dict, arp_task=None) -> dict:
    ip, port, result = await _probe_device_gather(device, arp_task)
    signal = Signal(*_probe_device_signal(result, device))
    f = _read_facts(device, ip, port, result)
    base_name = device.get("name") or result.get("name")
    placeholder, ha_stale = _stale_name(f, base_name)
    names = NameState(base_name, placeholder, ha_stale)
    choose_automatic_name(f, names)
    prefer_home_assistant_name(f, names)
    brand_stage = _probe_device_brand(f, names)
    assessment, is_mobile = _probe_device_mobile(f, names.display_name, brand_stage)
    product = name_from_brand_and_model(f, names, brand_stage.ident)
    name_from_brand_and_type(f, names, product, brand_stage.ident, is_mobile)
    name_from_network_role(f, names)
    return _build_probe_record(f, signal, brand_stage, Naming(names.display_name, names.kept_placeholder, names.generated, names.auto_name), product, assessment, is_mobile)


async def _probe_device_gather(device, arp_task):
    ip = device["ip"]
    port = device.get("port", 80)
    adapter = touch_policy.adapter_of(device)
    adapter_fn = ADAPTERS.get(adapter)

    result = {"online": False}
    early = presence.start_ping(device, ip)   # behind the router, a card whose port was closed: the ping runs together with the adapter
    if adapter_fn and touch_policy.may_touch(device):   # a device that must not be touched is not asked: ARP alone says if it is there
        try:
            job = adapter_fn(ip, port)
            # the Studio: the question of every cycle (the ping adapter already records its echo in latency.icmp_ms)
            result = await (job if adapter == "ping" else studio_events.timed("check", "tcp" if adapter == "generic" else "http", ip, job,
                                                                                found=lambda r: bool(r.get("online"))))
        except Exception:
            result = {"online": False}

    # ARP is the most reliable presence signal on a LAN (established practice:
    # used by arp-scan/Fing/Advanced IP Scanner, also recommended in home
    # automation projects such as Domoticz instead of ping):
    # a device can block ping and TCP ports (typical of phones and
    # tablets) but cannot avoid answering ARP if it communicates at all on the
    # network. If the adapter did not find it online but it appears in the latest
    # ARP scan, ARP wins - never the other way around (the adapter can still
    # provide extra information even for a host seen "only" via ARP).
    #
    # arp_task is an asyncio.Task shared by all devices, started
    # BEFORE the probes begin: this way the ARP scan (~2s) runs in parallel
    # with all the checks instead of before them in sequence (otherwise
    # every page refresh cost the sum of the two, not the slower of the two -
    # verified: 4.2s in sequence versus 2.2s in parallel).
    result = await presence.complete(result, device, ip, arp_task, early)   # ARP, and behind the router the ping (decision A of 15/11)
    return ip, port, result


def _probe_device_signal(result, device):
    signal_label = None            # set below on some paths only
    signal_color = None            # set below on some paths only
    signal_kind = result.get("signal_kind")
    signal_value = result.get("signal_value")

    lan_speed = device.get("lan_speed_mbps")
    if signal_kind is None and result.get("online") and lan_speed is not None:
        signal_kind = "lan"
        signal_value = f"{lan_speed} Mbps"

    if signal_kind == "wifi":
        signal_label, signal_color = wifi_quality(result.get("signal_value"))
    elif signal_kind == "lan":
        signal_label, signal_color = lan_quality(lan_speed)
    else:
        signal_label, signal_color = None, None
    return signal_kind, signal_value, signal_label, signal_color


def _identity_mac(mac, device, ip):
    """The MAC the memories (brand, DHCP, Home Assistant) are asked with: this cycle's or the last one; None when it is the router's MAC at an
    address the router answers for (roles.answered_by_router: a VPN client), which says nothing of the device there."""
    identity_mac = mac or device.get("last_mac")
    return None if roles.answered_by_router(ip, identity_mac) else identity_mac


def _read_facts(device, ip, port, result) -> Facts:
    """Everything the later decisions need to know: what the search and Bonjour remember (the announced names and the declared services are added to `extra`), the MAC the
    memories are asked with, what DHCP and Home Assistant say about it."""
    mac, extra, scan_info, accessories = _merge_remembered_mdns_info(result, ip, device)
    _add_announced_name_extras(extra, scan_info, device)
    key = _add_declared_service_extras(extra, scan_info)
    identity_mac = _identity_mac(mac, device, ip)
    dhcp_entry = dhcp.seen.get((identity_mac or "").lower())
    dhcp_name = (dhcp_entry or {}).get("hostname")
    dhcp_class = (dhcp_entry or {}).get("vendor_class")
    if dhcp_class and "dhcp_class" not in extra:
        extra["dhcp_class"] = dhcp_class   # e.g. "PS3", "MSFT 5.0", "android-dhcp-13"
    return Facts(device=device, ip=ip, port=port, result=result, mac=mac, extra=extra, scan_info=scan_info, scanned_ports=scan_info.get("ports") or [], identity_mac=identity_mac,
                 dhcp_name=dhcp_name, dhcp_class=dhcp_class, ha_card=ha_registry.lookup(identity_mac, ip), key=key, accessories=accessories)


def _merge_remembered_mdns_info(result, ip, device):
    mac = result.get("mac")
    extra = {k: v for k, v in result.get("extra", {}).items() if v}
    scan_info, accessories = _with_remembered_mdns(device.get("scan_info") or {}, mac, ip, device)
    if should_show_title(scan_info.get("http_title")) and "title" not in extra:
        extra["title"] = scan_info["http_title"]
    return mac, extra, scan_info, accessories


def _with_remembered_mdns(scan_info, mac, ip, device):
    """Remembered Bonjour names fill in what the scan did not find (mdns_listener.remembered_info, which also returns the accessory values of a
    bridge at this address). The names of a proxy (AirCast, AirConnect...) are those of OTHER devices: they are dropped."""
    scan_info, accessories = mdns_listener.remembered_info(scan_info, mac or device.get("last_mac"), ip)
    if brands.is_bridge(scan_info.get("mdns_model")):
        scan_info = {k: v for k, v in scan_info.items() if k not in ("mdns_name", "mdns_manufacturer")}
    return scan_info, accessories


def _stale_name(f: Facts, base_name):
    """(placeholder, ha_stale): the name must be recomputed from the other sources. A system placeholder ("Android_1MRKG1M7", random on every
    boot) is not a chosen name; a name whose source no longer gives it is stale (_source_gone)."""
    source = f.device.get("name_source")
    placeholder = (source != "user") and naming.is_placeholder(base_name)
    gone = _source_gone(f, source, base_name)
    return placeholder or gone, gone


def _source_gone(f: Facts, source, base_name) -> bool:
    """The source of the saved name no longer gives it: Home Assistant (linked by mistake or removed; only when HA answers, ha_registry.answers:
    with the function off or the registry never read the name stays), a page title that fails the checks today, or a bridge's accessory."""
    if source in ("ha", "ha_user"):
        return (f.ha_card is not None or ha_registry.answers()) and not ha_registry.choose_name(f.ha_card)[0]
    if source == "web":
        return not naming.title_name(f.scan_info.get("http_title"))
    return source == "mdns" and str(base_name or "").lower() in f.accessories


def _probe_device_brand(f: Facts, names: NameState) -> Brand:
    # Brand, battery and "mobile" are decided in identity.py (multiple evidences with source and confidence). The MAC prefix is only the maker
    # of the network card: the product brand comes from the device's own sources (UPnP/mDNS, name, web title, DHCP fingerprint). A saved name
    # that Home Assistant no longer gives is no clue (#36: six Shelly plugs kept the FRITZ!Box's old name and became AVM routers).
    info, card = f.scan_info, f.ha_card
    shelly_model = (f.result.get("extra") or {}).get("model")
    models = [info.get("mdns_model"), info.get("upnp_model"), info.get("onvif_hardware"),
              info.get("api_model"), shelly_model, (card or {}).get("model")]
    ident = identify_brand(
        f.identity_mac,
        names=[None if names.ha_stale else f.device.get("name"), f.dhcp_name, f.dhcp_class, info.get("mdns_name"), info.get("upnp_name"),
               info.get("netbios_name"), info.get("onvif_name"), info.get("api_name"),
               (f.result.get("extra") or {}).get("hostname"), *models],
        upnp_manufacturer=info.get("upnp_manufacturer"),
        declared=[info.get("api_vendor"), info.get("mdns_manufacturer"), info.get("onvif_manufacturer"),
                  info.get("onvif_hardware"), (card or {}).get("manufacturer")],
        web_text=_web_text(info, f.scanned_ports),
        os_family=dhcp.os_family(f.identity_mac),
        is_gateway=f.ip == default_gateway(),
        hardware=[p["cpe"] for p in f.scanned_ports if p.get("cpe") and p.get("confirmed")],
    )
    ident = _chosen_brand(ident, card, f.device)
    model_class = match_model([*models, f.dhcp_name, names.display_name])
    battery, battery_source = battery_assess(
        api=f.result.get("battery"), scan=info.get("battery"), model_class=model_class,
        texts=[*models, info.get("snmp_descr"), info.get("http_title"), names.display_name])
    return Brand(ident, model_class, battery, battery_source)


def _web_text(scan_info, scanned_ports):
    """Everything the device says about itself on the web: title, Server header and the services recognized by nmap on its ports (e.g. "... REST API")."""
    return " ".join(filter(None, [scan_info.get("http_title"), scan_info.get("http_server"), scan_info.get("rtsp_server"),
                                  scan_info.get("tls_subject"), scan_info.get("api_fw")]
                           + [p.get("label") for p in scanned_ports])) or None


def _chosen_brand(ident, ha_card, device):
    """The brand declared by Home Assistant (integration) counts more than MAC, name and web page; not if it is only the chip maker ("Espressif")
    or if the device itself has already declared its brand. A manually chosen brand wins over any source and does not change with scans."""
    mfr = ((ha_card or {}).get("manufacturer") or "").strip()
    if _ha_brand_usable(mfr, ident, ha_card):
        ident = {**ident, "brand": brands.known_brand(mfr) or mfr, "brand_source": "ha", "brand_confidence": "high",
                 "brand_evidence": "confirmed"}
    if (device.get("brand_user") or "").strip():
        ident = {**ident, "brand": device["brand_user"].strip(), "brand_source": "user",
                 "brand_confidence": "high", "brand_evidence": "confirmed"}
    return ident


def _ha_brand_usable(mfr: str, ident: dict, ha_card) -> bool:
    """The manufacturer Home Assistant gives may become the brand: there is one, the device has not declared its own and nobody chose one by hand,
    it is not only the chip maker, and Home Assistant does not merely see the device through an observer (issue #36)."""
    return bool(mfr) and ident.get("brand_source") not in ("declared", "user") and brands.vendor_role(mfr) != "component" and not _seen_only(ha_card)


def _seen_only(ha_card: dict) -> bool:
    """Home Assistant only SEES the device: a router or controller integration tracks it and no other integration owns it. The manufacturer it gives
    is then the observer's, not the device's (issue #36)."""
    observers = ha_registry.observer_domains()
    domains = set(ha_card.get("domains") or [])
    tracked = bool(ha_card.get("entity_domains")) and ha_registry.tracker_only(ha_card)      # a device_tracker and nothing else (a card with no entity says nothing)
    return tracked or (bool(domains) and domains <= observers and ha_registry.observed_only(ha_card, observers))
