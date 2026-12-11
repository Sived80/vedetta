# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""The touch policy: how much a device is contacted. Rule: never risk commanding a device.
  none   - only watching (ARP, announcements, presence). The user chose «don't touch», or the device has a printing or industrial control port open and the user did not say otherwise;
  calm   - the device is slow, or a camera (many handle extra connections poorly, issue #21): no risky step (all ports, service detection),
           everything else as the profile says;
  normal - everything the profile says.
This is also the pre-analysis of the fragile devices: it reads only what the saved scan already knows (the slow flag, the open ports) and sends nothing.
The choice of the user is the field `no_touch` of the card: "on" (or true) = don't touch; "off" (or false) = the user took the automatic protection away (the device stays calm if it is fragile).
Pure functions, no network and no clock."""
from dataclasses import replace

from . import flows
from .scan_common import INDUSTRIAL_PORTS, PRINT_PORTS, is_no_talk_port, port_number

NONE, CALM, NORMAL = "none", "calm", "normal"
NET_TOUCH = "net_touch"        # set for one cycle by networks.registry.mark_off_limits, never saved: the most its network allows (K1)
OFF_LIMITS = "off_limits"      # set for one cycle by networks.registry.mark_off_limits, never saved: the address may not be touched (K9b)
_ON, _OFF = (True, "on"), (False, "off")


def fragile_reasons(device: dict) -> list[str]:
    """Why a device is fragile, from the saved scan: an open printing or industrial control port ("no_talk_port"), one printing port only guessed
    from its number ("print_port_guess", #119), the slow flag, a camera."""
    info = device.get("scan_info") or {}
    found = []
    talk = [p for p in info.get("ports") or [] if is_no_talk_port(p)]
    if talk:
        found.append("no_talk_port" if _surely_no_talk(device, talk) else "print_port_guess")
    if info.get("slow_scan"):
        found.append("slow")
    if is_camera(device):
        found.append("camera")
    return found


def _surely_no_talk(device: dict, talk: list[dict]) -> bool:
    """The no-talk ports make the device silent: an industrial control port (even guessed), a confirmed service, two printing ports, or a printer by
    its type. One printing port that nmap only guessed from its number is no proof (#119: routers and access points open 9100 too); nothing is ever
    sent to that port anyway (scan_common.NO_REQUEST_PORTS), the device is only careful."""
    if device.get("type") == "printer" or any(p.get("confirmed") for p in talk):
        return True
    numbers = {p["port"] if p.get("port") is not None else port_number(p) for p in talk}
    return bool(numbers & INDUSTRIAL_PORTS) or len(numbers & PRINT_PORTS) >= 2 or bool(numbers - PRINT_PORTS)


def is_camera(device: dict) -> bool:
    """A camera by the user's choice of type, or by what it declared to a past scan (an RTSP server, ONVIF)."""
    info = device.get("scan_info") or {}
    return (device.get("type") == "camera" or bool(info.get("rtsp_server") or info.get("onvif_name") or info.get("onvif_hardware"))
            or "NetworkVideoTransmitter" in (info.get("wsd_types") or ""))


def touch_level(device: dict) -> str:
    choice = device.get("no_touch")
    if choice in _ON or device.get(OFF_LIMITS):
        return NONE
    reasons = fragile_reasons(device)
    if "no_talk_port" in reasons and choice not in _OFF:
        return NONE
    return CALM if reasons else NORMAL


def adapter_of(device: dict) -> str:
    """The adapter that asks the device: "ping" when its network allows only presence (NET_TOUCH set for the cycle), else its own."""
    return "ping" if device.get(NET_TOUCH) == "presence" else device.get("adapter")


def saved_part(device: dict) -> dict:
    """The card as it is saved, for the check "did the card change while it was asked": without NET_TOUCH, a mark of one cycle that is never
    written (with it every card of a network behind the router kept its first state for ever). OFF_LIMITS stays: a card that may not be asked
    (a paused network) keeps its state, as before, instead of falling offline at every cycle."""
    return {k: v for k, v in device.items() if k != NET_TOUCH} if NET_TOUCH in device else device


def may_touch(device: dict) -> bool:
    """False when only watching is allowed: no adapter call, no response-time measure, no scan."""
    return touch_level(device) != NONE


def may_ping(device: dict) -> bool:
    """One ICMP echo for its presence (behind the router, where ARP never answers): it asks no service, so a card that is only watched may get it
    too (#119: else it stayed offline for ever); never an address that may not be touched (a paused network, outside every network)."""
    return not device.get(OFF_LIMITS)


def touchable(devices: list[dict]) -> list[dict]:
    """The cards that may be asked something (the others are only watched)."""
    return [d for d in devices if may_touch(d)]


def calm_steps(steps: list[str]) -> list[str]:
    """The steps of a profile without the risky ones (flows.Step.risk), in the same order."""
    risky = {s.id for s in flows.STEPS if s.risk == "risky"}
    return [s for s in steps if s not in risky]


def calm_batch(batch):
    return replace(batch, steps=calm_steps(batch.steps))


# Behind the router (a network with touch "ports", decision «B» of 14/11) a device is asked for its ports and its model: what crosses the
# router by unicast TCP (ports, web page, certificate, local interface, adapter) and what arrives anyway (mDNS through a reflector, Home
# Assistant's registry, names). Left out: ARP and the multicast searches (they never leave the link) and NetBIOS/SNMP (UDP, more than ports).
ROUTED_LEFT_OUT = ("arp", "ssdp", "onvif", "netbios_snmp", "igmp")


def routed_steps(steps: list[str]) -> list[str]:
    """The steps of a profile that a device behind the router may be asked, in the same order."""
    return [s for s in steps if s not in ROUTED_LEFT_OUT]


def routed_batch(batch):
    return replace(batch, steps=routed_steps(batch.steps))
