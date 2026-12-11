# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""Whether the device of a card is mobile (a phone, a tablet) or fixed (probe_device): a choice by hand wins, then the Home Assistant app,
then the automatic score from the name, the services, the ports, the battery and how often it comes and goes."""
import re

from ..recognition import brands, roles
from ..recognition.identity import mobile_assess, presence_churn, presence_mac_changes
from .probe_record import Brand, Facts

_MOBILE_NAME_WEAK = ("android",)
# What the device declares when it RECEIVES or PLAYS video (cast, mirroring,
# renderer): mDNS services, UPnP types, services and OS recognized by nmap.
# (no _airplay: Macs announce it too, and they are laptops)
_MEDIA_SERVICES = {"_googlecast._tcp", "_amzn-wplay._tcp", "_androidtvremote2._tcp"}
_MEDIA_UPNP = {"MediaRenderer", "dial"}
# mDNS services announced only by phones and tablets.
_MOBILE_SERVICES = {"_nearbypresence._tcp", "_apple-mobdev2._tcp"}
_MEDIA_TEXT = re.compile(r"tv\b|\btv|television", re.IGNORECASE)  # FireTV, AndroidTV, SmartTV, TV, tvOS: no brand


def _probe_device_mobile(f: Facts, display_name, brand_stage: Brand):
    # The saved explicit choice (device["mobile"], set by hand in the edit
    # popup) always wins over the automatic score.
    explicit_mobile = f.device.get("mobile")
    if explicit_mobile is not None:
        return None, explicit_mobile
    assessment = _mobile_score(f, display_name, brand_stage)
    # The HA mobile app only exists on phones and tablets.
    is_mobile = True if "mobile_app" in ((f.ha_card or {}).get("domains") or []) else assessment["mobile"]
    return assessment, is_mobile


def _mobile_score(f: Facts, display_name, brand_stage: Brand):
    """The automatic assessment: mobile or fixed, from the name, the services, the ports, the battery and how often it comes and goes."""
    scanned = bool(f.scan_info.get("scanned_at"))
    return mobile_assess(
        mac=f.identity_mac, name_is_mobile=_is_mobile(display_name) or _is_mobile(f.dhcp_name) or brands.is_phone_only(brand_stage.ident.get("brand")),
        name_weak=any(k in (display_name or "").lower() for k in _MOBILE_NAME_WEAK),
        media_receiver=_media_receiver(f.ip, f.scan_info, f.scanned_ports),
        mobile_service=bool(_MOBILE_SERVICES & set((f.scan_info.get("mdns_services") or "").replace(" ", "").split(","))),
        has_ports=(not f.scanned_ports) if scanned else None, model_class=brand_stage.model_class,
        battery=brand_stage.battery, battery_source=brand_stage.battery_source,
        churn=presence_churn(f.device["id"]), mac_changes=presence_mac_changes(f.device["id"]))


def _is_mobile(name: str | None) -> bool:
    return bool(name) and any(k in name.lower() for k in brands.mobile_name_words())


def _media_receiver(ip: str, scan_info: dict, ports: list[dict]) -> bool:
    services = set((scan_info.get("mdns_services") or "").replace(" ", "").split(","))
    if services & _MEDIA_SERVICES or _MEDIA_UPNP & set(roles.upnp_types(ip)):
        return True
    texts = [scan_info.get("upnp_model"), scan_info.get("mdns_model")]
    texts += [p.get("label") for p in ports if p.get("confirmed")]
    return any(_MEDIA_TEXT.search(t) for t in texts if t)
