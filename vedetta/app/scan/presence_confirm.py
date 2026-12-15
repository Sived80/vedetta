# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""Confirm before saying offline (1.0.2). A card on Home Assistant's own network that was online and whose miss in this cycle reaches the
tolerance gets one more chance before it is called offline: ONE targeted ARP request (arp-scan of its address, the tool every cycle already
uses) and a fresh read of the neighbour table (no packet). If it answers there as itself (presence.complete_with_arp: not another card's MAC)
it stays online.

Straight to its MAC (#125). The sweeps ask everyone at once (broadcast), and a station in Wi-Fi power saving may sleep through those: the
access point sends them only after some beacons, while it keeps a frame sent to the station's own MAC until the station wakes (IEEE 802.11
power management). So a card about to drop with a known MAC (its link, else the last MAC seen at its address) is ALSO asked straight at that
MAC (the broadcast stays, as before: what answered then still answers). And an OFFLINE card with a known MAC that the sweep did not hear is asked the same way, each one at most once
every RECHECK_S: a laptop that dozes is found again without waiting for a broadcast it never hears. Only an answer counts, from that MAC at
that address, now: a device that is really gone answers nothing, so nothing is held up by time. Not a device that sleeps on battery and is not
a phone (#122: each question wakes its radio): it keeps the broadcast.

Bounded so that the cycle is not delayed on a big network: at most MAX_PER_CYCLE cards a cycle (those about to drop first), the broadcast
ones in one arp-scan run whose packets are INTERVAL_MS apart, the direct ones in runs of one address side by side; arp-scan gives up on a
silent address after about 1.3 s (two tries, 500 ms then 750 ms), and every run is killed after TIMEOUT_S. So a cycle with cards to ask
costs about 1.5 s more, at most 5 s. Behind the router nothing changes: ARP does not cross it, the ping of the sweep
(presence.complete_with_ping) stays the rule there."""
import asyncio
import ipaddress
import time

from .. import netutil
from ..applog import logger
from ..macaddr import is_device_mac
from ..storage.history import history
from . import presence, scan_arp

MAX_PER_CYCLE = 16
INTERVAL_MS = 20
TIMEOUT_S = 5.0
RECHECK_S = 300.0                 # an offline card is looked for straight at its MAC at most this often (one full sweep, arpview.FULL_SWEEP_S)
_looked_for: dict[str, float] = {}   # device id -> when its offline card was last looked for
ANSWER_SOURCES = ("arp", "neigh")    # the sources of the MAC layer that are answers to ARP (maclayer)


def _on_main_network(ip: str | None) -> bool:
    try:
        return bool(netutil.last_network) and ipaddress.ip_address(ip) in ipaddress.ip_network(netutil.last_network, strict=False)
    except (TypeError, ValueError):
        return False


def _about_to_drop(state, device: dict, result) -> bool:
    """Online until now, offline in this check, and this miss reaches the tolerance; not a device held through the usual silence of its rhythm (state_support.Presence.held)."""
    if not isinstance(result, dict) or result.get("online"):
        return False
    before = state.devices.get(device["id"]) or {}
    return (bool(before.get("online")) and state._misses.get(device["id"], 0) + 1 >= state._miss_limit() and _on_main_network(device.get("ip"))
            and not _held(state, device["id"]))


def _held(state, device_id: str) -> bool:
    """A phone or tablet held through the usual silence of its rhythm (only a mobile card is held: state_cycle._after_miss)."""
    presence = getattr(state, "_presence", None)      # the presence of DeviceState (state_support.Presence); a state without one holds nothing
    mobile = bool((state.devices.get(device_id) or {}).get("is_mobile"))
    return bool(mobile and presence and presence.held(device_id, time.time()))


def _sleeps_on_battery(state, device_id: str) -> bool:
    seen = state.devices.get(device_id) or {}
    return seen.get("battery") == "yes" and not seen.get("is_mobile")


def _known_mac(device: dict) -> str | None:
    """The MAC the card knows: its link, else the last MAC it had."""
    mac = device.get("link") or device.get("last_mac")
    return mac if is_device_mac(mac) else None


def _answered_at(device: dict) -> str | None:
    """The last MAC that answered ARP at the card's address (the history of the MAC layer), unless it is another card's link: a card that
    never went online has no MAC of its own yet (thread)."""
    others = device.get("links_of_others") or frozenset()
    for row in history.macs_for_ip(device["ip"]):
        if row["source"] in ANSWER_SOURCES and is_device_mac(row["mac"]) and row["mac"].lower() not in others:
            return row["mac"]
    return None


async def _direct_mac(state, device: dict) -> str | None:
    """The MAC a card is asked at, None when there is none or the device sleeps on battery."""
    if _sleeps_on_battery(state, device["id"]):
        return None
    return _known_mac(device) or await asyncio.to_thread(_answered_at, device)


def _looked_for_now(state, device: dict, result, now: float) -> bool:
    """Offline before and in this check, on the main network, not sleeping on battery, not looked for in the last RECHECK_S."""
    if not isinstance(result, dict) or result.get("online") or (state.devices.get(device["id"]) or {}).get("online"):
        return False
    if not _on_main_network(device.get("ip")) or _sleeps_on_battery(state, device["id"]):
        return False
    return now - _looked_for.get(device["id"], 0.0) >= RECHECK_S


async def _broadcast(ips: list[str]) -> list[dict]:
    if not ips:
        return []
    try:
        return await scan_arp.arp_scan(ips, timeout=TIMEOUT_S, interval_ms=INTERVAL_MS)
    except Exception as exc:
        logger.debug("Check before offline failed (%r)", exc)
        return []


async def _direct(ip: str, mac: str) -> list[dict]:
    try:
        return await scan_arp.arp_scan([ip], timeout=TIMEOUT_S, dest_mac=mac)
    except Exception as exc:
        logger.debug("Direct check of %s failed (%r)", ip, exc)
        return []


async def _answers(broadcast: list[str], direct: list[tuple[str, str]]) -> dict[str, dict]:
    """{ip: host} of the addresses that answer one ARP request now, straight to their MAC (`direct`) or to everyone (`broadcast`), or that
    the neighbour table has just seen answer; a direct answer comes first. {} on any error."""
    got = await asyncio.gather(*[_direct(ip, mac) for ip, mac in direct], _broadcast(broadcast))
    hosts = [h for run in got for h in run]
    try:
        hosts = scan_arp.with_neighbours(hosts, await scan_arp.neighbors(netutil.last_network))
    except Exception as exc:
        logger.debug("Neighbour table not read for the check (%r)", exc)
    wanted, found = set(broadcast) | {ip for ip, _ in direct}, {}
    for h in hosts:
        if h.get("ip") in wanted:
            found.setdefault(h["ip"], h)
    return found


async def _to_ask(state, inputs: list[dict], results: list) -> tuple[list[int], dict[int, str]]:
    """The cards asked in this cycle, at most MAX_PER_CYCLE: those about to drop, then the offline ones looked for that have a MAC to ask
    at; and the MAC each one is asked at ({index: MAC}, only those that have one)."""
    now = time.time()
    dropping = [k for k, (i, r) in enumerate(zip(inputs, results)) if _about_to_drop(state, i, r)][:MAX_PER_CYCLE]
    macs = {k: m for k in dropping if (m := await _direct_mac(state, inputs[k]))}
    for k in [k for k, (i, r) in enumerate(zip(inputs, results)) if _looked_for_now(state, i, r, now)]:
        if len(set(dropping) | set(macs)) >= MAX_PER_CYCLE:
            break
        _looked_for[inputs[k]["id"]] = now
        if mac := await _direct_mac(state, inputs[k]):
            macs[k] = mac
    return dropping, macs


async def confirm_before_offline(state, inputs: list[dict], results: list) -> None:
    """The cards about to go offline asked once more, and the offline ones with a known MAC looked for (see above); a result that answers is
    made online in place."""
    dropping, macs = await _to_ask(state, inputs, results)
    waiting = list(dict.fromkeys(dropping + list(macs)))
    if not waiting:
        return
    found = await _answers([inputs[k]["ip"] for k in dropping], [(inputs[k]["ip"], m) for k, m in macs.items()])

    async def view():
        return found

    for k in waiting:
        ip = inputs[k]["ip"]
        confirmed = await presence.complete_with_arp(results[k], inputs[k], ip, view())
        if confirmed.get("online"):
            results[k] = confirmed
        logger.debug("Check before offline: %s %s", ip, "answers, online" if confirmed.get("online") else "no answer")
