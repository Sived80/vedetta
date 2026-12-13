# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""Presence heard on the network (#125). Some devices answer no ARP request at all while they are on the network and in use (an iPad and a
MacBook of a real export asked DHCP and announced Bonjour from their address for hours, and were never heard by a sweep): with ARP as the only
proof they were never listed as new, and a card made for them would always be offline.

"Heard" is what the passive listeners say, nothing is sent: an address a MAC asked by DHCP within DHCP_BIND_S (the DHCP request comes from the
device itself, chaddr), whose last sign of life (a DHCP request of that MAC, or a Bonjour announcement at that address) is at most HOLD_S old
(Bonjour comes back every 10-17 minutes from an Apple device that is awake, measured on the same export). A Bonjour announcement alone is
never enough: it says what a device claims, not that it is the one at the address. An address someone answers ARP at is never "heard":
the answer is the truth.

Two uses, the same rule:
  - sightings(): the MACs heard and not answering, for the list of new devices (newdevicewatch; the list says they answer no ARP);
  - mark(): a card that never had a MAC (it never answered ARP) and is silent in a check stays online while its address is heard, held as
    HELD (state_cycle.settle, as the hold by Home Assistant). A card that answered once has a MAC and keeps the usual rule: nothing changes
    for it."""
import time

from . import i18n
from .scan import dhcp, mdns_listener

HELD = "heard"
HOLD_S = 1200            # 20 minutes: longer than the gaps between two announcements of a device that is awake
DHCP_BIND_S = 86400      # the address is still the device's own when it asked for it by DHCP within a day


def _dhcp_owner(ip: str, now: float) -> tuple[str, dict] | None:
    """(MAC, entry) of the latest DHCP request for this address within DHCP_BIND_S, or None."""
    best = None
    for mac, entry in list(dhcp.seen.items()):
        when = (entry or {}).get("ip_ts")
        if (entry or {}).get("ip") == ip and when and now - when <= DHCP_BIND_S and (best is None or when > best[1]["ip_ts"]):
            best = (mac, entry)
    return best


def _bonjour_at(ip: str) -> float | None:
    """When a Bonjour announcement at this address was last heard (by address, or a card by MAC that has this address), or None."""
    times = [c.get("seen") for c in [mdns_listener.by_ip.get(ip) or {}] + [c for c in list(mdns_listener.by_mac.values()) if c.get("ip") == ip]]
    times = [t for t in times if isinstance(t, (int, float))]
    return max(times) if times else None


def last_heard(ip: str | None, now: float | None = None) -> float | None:
    """When the device at this address was last heard (None: it is not a DHCP address of the last DHCP_BIND_S)."""
    now = time.time() if now is None else now
    owner = _dhcp_owner(ip, now) if ip else None
    if owner is None:
        return None
    return max(t for t in (owner[1]["ip_ts"], _bonjour_at(ip)) if t is not None)


def is_heard(ip: str | None, now: float | None = None) -> bool:
    now = time.time() if now is None else now
    when = last_heard(ip, now)
    return when is not None and now - when <= HOLD_S


def sightings(answered: dict, now: float | None = None) -> dict[str, dict]:
    """{MAC (upper case): {"ip", "hostname", "vendor": None}} of the devices heard now at an address nobody answered ARP at (answered: the ARP view,
    address -> host with "mac"), whose DHCP request and Bonjour announcement are both recent: what the list of new devices may show."""
    now = time.time() if now is None else now
    answering = _answering(answered)
    return {mac.upper(): {"ip": entry["ip"], "hostname": entry.get("hostname") or None, "vendor": None}
            for mac, entry in list(dhcp.seen.items()) if _unanswered(mac, entry, answered, answering) and _both_recent(mac, entry, now)}


def _answering(answered: dict) -> set[str]:
    """The MACs (upper case) that answered ARP in the view."""
    return {str((h or {}).get("mac") or "").upper() for h in answered.values() if isinstance(h, dict)}


def _unanswered(mac: str, entry, answered: dict, answering: set[str]) -> bool:
    """The DHCP entry names an address, nobody answered ARP there and this MAC answered nowhere."""
    ip = entry.get("ip") if isinstance(entry, dict) else None
    return bool(ip) and ip not in answered and mac.upper() not in answering


def _recent(when, now: float) -> bool:
    return isinstance(when, (int, float)) and now - when <= HOLD_S


def _both_recent(mac: str, entry: dict, now: float) -> bool:
    """This MAC's DHCP request for its address and a Bonjour announcement at that address are both recent, and no other MAC asked for the
    address after it."""
    ip = entry["ip"]
    owner = _dhcp_owner(ip, now)
    return owner is not None and owner[0] == mac and _recent(entry.get("ip_ts"), now) and _recent(_bonjour_at(ip), now)


def _never_had_mac(probe_input: dict, result: dict) -> bool:
    return not (probe_input.get("link") or probe_input.get("last_mac") or result.get("mac") or result.get("mac_known"))


async def mark(inputs: list[dict], results: list) -> None:
    """The silent cards that never had a MAC and whose address is heard get `presence_held` = HELD in their result (in place)."""
    now = time.time()
    for probe_input, result in zip(inputs, results):
        if (isinstance(result, dict) and not result.get("online") and not result.get("presence_held")
                and _never_had_mac(probe_input, result) and is_heard(probe_input.get("ip"), now)):
            result["presence_held"] = HELD


def attrs_for(device: dict) -> list[dict]:
    """The line of the device sheet that says the presence is heard on the network, or nothing."""
    if device.get("presence_held") != HELD:
        return []
    return [{"key": "presence_held", "label": i18n.t("extra.presence_held"), "value": i18n.t("extra.presence_held_heard")}]
