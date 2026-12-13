# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""Memory and continuous listening of Bonjour (mDNS) names, like the DHCP memory.

Many devices (iPhones, tablets) announce their name only when they are awake: a scan of a few
seconds often misses them. Here it is done in two ways:
- continuous listening: an always-on DNS-SD browser (zeroconf) collects the announcements as soon as they arrive;
- memory: every name seen (even from a scan) is remembered per MAC in /data/mdns_seen.json and is not lost
  when the device goes back to sleep.

The name arrives with an IP: it is tied to the MAC through the ARP table; if the MAC is not known yet it is kept by IP
(valid for 14 days, an IP can change owner). Passive reading only: no request targeted at a device."""
import asyncio
import json
import ipaddress
import re
import time

from .. import studio_events
from .. import macverdict, netutil, paths
from ..atomic import write_atomic
from . import mdns_parse, scan_common
from .mdns_browsing import Browsing, TypesQuestion
from ..applog import logger
from ..formatters import truncate_name
import contextlib

STORE_PATH = paths.data_path("mdns_seen.json")
IP_TTL_S = 14 * 86400
MAC_TTL_S = 90 * 86400   # a card by MAC not heard for this long is forgotten (the presence history keeps 90 days too)
CARDS_MAX = 2000         # cards by MAC and by IP, each: anyone on the segment can announce from invented addresses (the oldest go first)
ACCESSORIES_MAX = 32     # accessory instances listed per card (see _note_accessory)
_NAME_STRONG = 3   # score of a user-chosen name (friendly_name / service with a user name)

by_mac: dict[str, dict] = {}   # lowercase mac -> {"name", "score", "model", "manufacturer", "services", "ip", "seen"} (+ "hap_category", "accessories", "host_name")
by_ip: dict[str, dict] = {}    # ip -> same card, until the MAC is known
_mac_for_ip = lambda ip: None  # noqa: E731  (set by start)


def _is_lent_mac(mac: str) -> bool:
    """A MAC that names no single device: a repeater lends it to the clients behind it, or it is shared by design. The single MAC verdict says so
    (macverdict, over the last days): who is awake right now does not change it, and a phone that got a new address is not lent."""
    return bool(mac) and macverdict.shared(mac)


_task: asyncio.Task | None = None
_dirty = False


def score_name(stype: str, instance: str, txt: str) -> tuple[int, str]:
    """(score, name) of an announcement: same choice as the scan (TXT keys, services with a user name)."""
    score, value = (2 if stype in mdns_parse._MDNS_USER_NAMED else 1), instance
    for key, key_score in mdns_parse._MDNS_NAME_KEYS:
        m = re.search(key + r'=([^"]*)', txt)
        if m and m.group(1) and not mdns_parse._MDNS_SLUG_RE.match(m.group(1)):
            return key_score, m.group(1)
    return score, value


def record(ip: str, stype: str, instance: str, txt: str, now: float | None = None) -> None:
    """Remembers an announcement (called both by continuous listening and by the scan)."""
    global _dirty
    if not _device_address(ip):
        return
    instance, txt = scan_common.clean_text(instance, 255) or "", scan_common.clean_text(txt, 2048) or ""
    now = time.time() if now is None else now
    score, name = score_name(stype, instance, txt)
    meta = mdns_parse.parse_mdns_txt(txt, stype)
    mac = _own_mac(ip)
    card = _updated_card(by_mac.get(mac) if mac else by_ip.get(ip), stype, name, score, meta, ip, now)
    if mac:
        by_mac[mac] = card
        by_ip.pop(ip, None)
        scan_common.trim_oldest(by_mac, CARDS_MAX, scan_common.seen_time)
    else:
        by_ip[ip] = card
        scan_common.trim_oldest(by_ip, CARDS_MAX, scan_common.seen_time)
    _dirty = True


def _device_address(ip: str) -> bool:
    """A dotted IPv4 address a device can have: not 0.0.0.0 (a service bound to every interface announces it), loopback, multicast or broadcast."""
    if not scan_common.is_valid_ipv4(ip):
        return False
    addr = ipaddress.IPv4Address(ip)
    return not (addr.is_unspecified or addr.is_loopback or addr.is_multicast or addr == ipaddress.IPv4Address("255.255.255.255"))


def _own_mac(ip: str) -> str | None:
    """The MAC that identifies the device at this address, or None: unknown yet, or lent by a repeater to several addresses (it names none of them)."""
    mac = _mac_for_ip(ip)
    return None if mac and _is_lent_mac(mac) else mac


def _updated_card(card: dict | None, stype: str, name: str, score: int, meta: dict, ip: str, now: float) -> dict:
    """A copy of the card remembered for a device, updated with one announcement: the service is added, a better name replaces the old one
    (on equal score the most recent wins, but never for an accessory), model, manufacturer and HomeKit category are filled when the announcement has them, address and time are renewed.
    An accessory instance (mdns_parse._MDNS_ACCESSORY) is also listed in `accessories`; on a bridge it gives the card nothing, and what an
    accessory gave the card before is taken away (_forget_accessories)."""
    card = dict(card or {})
    services = set(card.get("services") or []) | {stype}
    accessory = stype in mdns_parse._MDNS_ACCESSORY
    if accessory:
        _note_accessory(card, name, meta)
    if is_bridge(card, ip):
        _forget_accessories(card)
    if not (accessory and is_bridge(card, ip)):
        _take(card, name, score, meta, strict=accessory)
    card.update(services=sorted(services), ip=ip, seen=now)
    return card


def _take(card: dict, name: str, score: int, meta: dict, strict: bool) -> None:
    """The name (a better one; an equal one too unless `strict`, the rule of an accessory), model, manufacturer and HomeKit category of one
    announcement. While the card lists accessories, the best name the device gave ITSELF is kept in `host_name` ([name, score]), so that
    it comes back when the accessories turn out to be a bridge's."""
    _take_name(card, name, score, strict)
    if not strict and card.get("accessories") and score >= int((card.get("host_name") or ("", 0))[1]):
        card["host_name"] = [truncate_name(name), score]
    card.update({key: meta[key] for key in ("model", "manufacturer", "hap_category") if meta.get(key)})


def _take_name(card: dict, name: str, score: int, strict: bool) -> None:
    """A better name (an equal one too unless `strict`); an accessory that takes over keeps the device's own name in `host_name`."""
    old = int(card.get("score") or 0)
    if score > old or (score == old and not strict):
        if strict and card.get("name") and "host_name" not in card:
            card["host_name"] = [card["name"], old]
        card.update(name=truncate_name(name), score=score)


def _note_accessory(card: dict, name: str, meta: dict) -> None:
    """The accessory instance in the card's list (name -> model and manufacturer), at most ACCESSORIES_MAX: the oldest go first."""
    listed = dict(card.get("accessories") or {})
    listed.pop(name, None)
    listed[name] = {k: meta[k] for k in ("model", "manufacturer") if meta.get(k)}
    card["accessories"] = dict(list(listed.items())[-ACCESSORIES_MAX:])


def is_bridge(card: dict | None, ip: str | None = None) -> bool:
    """The device announces accessories of a bridge (mdns_parse.bridge_host): the machine the app runs on, or two or more accessories."""
    if not card:
        return False
    own = netutil.last_own is not None and (ip or card.get("ip")) == netutil.last_own
    return mdns_parse.bridge_host(len(card.get("accessories") or ()), own)


def accessory_values(card: dict | None) -> frozenset:
    """The names, models and manufacturers of the accessories of a bridge, in lower case; empty for any other device."""
    return _accessory_texts(card) if is_bridge(card) else frozenset()


def _accessory_texts(card: dict) -> frozenset:
    listed = card.get("accessories") or {}
    found = {truncate_name(n) for n in listed} | {v for row in listed.values() for v in row.values()}
    return frozenset(str(v).lower() for v in found if v)


def _forget_accessories(card: dict) -> None:
    """What the accessories of a bridge gave the card (also before it was known to be one) is taken away: they are not this device."""
    told = _accessory_texts(card)
    if str(card.get("name") or "").lower() in told:
        card.pop("name", None)
        card.pop("score", None)
        if card.get("host_name"):
            card["name"], card["score"] = card["host_name"]
    for key in ("model", "manufacturer"):
        if str(card.get(key) or "").lower() in told:
            card.pop(key)
    card.pop("hap_category", None)      # only an accessory announces it, and on a bridge it is never the host's


def remember_scan(found: list[tuple[str, str, str, str]]) -> None:
    """Announcements collected by an mDNS scan (type, instance, ip, txt)."""
    for stype, instance, ip, txt in found:
        record(ip, stype, instance, txt)


def lookup(mac, ip: str | None = None) -> dict | None:
    """Card remembered for that MAC or, if missing, for that IP (recent). None if never seen."""
    m = str(mac or "").strip().lower().replace("-", ":")
    if m and m in by_mac and not _is_lent_mac(m):
        return by_mac[m]
    card = by_ip.get(ip or "")
    if card and time.time() - float(card.get("seen") or 0) < IP_TTL_S:
        return card
    return None


def remembered_info(scan_info: dict, mac, ip: str | None) -> tuple[dict, frozenset]:
    """The scan data of a device over the card remembered for it (continuous listening and past scans fill in what the scan did not find because
    the device was asleep; scan data, if present, wins), and the accessory values of a bridge at that address (accessory_values): the name,
    model and maker that an older scan saved from one of those accessories are dropped first."""
    card = lookup(mac, ip)
    accessories = accessory_values(card)
    if accessories:
        scan_info = {k: v for k, v in scan_info.items() if not (k in ("mdns_name", "mdns_model", "mdns_manufacturer") and str(v).lower() in accessories)}
    remembered = as_scan_info(card)
    if remembered:
        scan_info = {**remembered, **{k: v for k, v in scan_info.items() if v}}
    return scan_info, accessories


def _label_only(card: dict) -> bool:
    """Every service heard from the device names only itself (see mdns_parse._MDNS_LABEL_ONLY): the remembered name is a label, not the name of the device."""
    services = set(card.get("services") or ())
    return bool(services) and services <= mdns_parse._MDNS_LABEL_ONLY


def as_scan_info(card: dict | None) -> dict:
    """The remembered card in the format of the scan_info fields (only the fields present)."""
    if not card:
        return {}
    if is_bridge(card):
        card = dict(card)
        _forget_accessories(card)
    fields = (("name", "mdns_name"), ("model", "mdns_model"), ("manufacturer", "mdns_manufacturer"))
    out = {dst: card[src] for src, dst in fields if card.get(src) and not (src == "name" and _label_only(card))}
    if card.get("services"):
        out["mdns_services"] = ", ".join(card["services"])[:200]
    return out


def start(state) -> None:
    """From the lifespan: loads the memory and starts listening (if zeroconf is missing only the memory remains)."""
    global _task, _mac_for_ip
    _load()

    def arp() -> dict:
        return state._view.cache[1] if getattr(getattr(state, "_view", None), "cache", None) else {}

    def mac_for_ip(ip: str):
        m = (arp().get(ip) or {}).get("mac")
        return str(m).lower() if m else None
    _mac_for_ip = mac_for_ip
    try:
        import zeroconf  # noqa: F401
    except ImportError:
        logger.warning("zeroconf not installed: continuous mDNS listening not active")
        return
    if _task is None or _task.done():
        _task = asyncio.create_task(_listen())


def _load() -> None:
    try:
        data = json.loads(STORE_PATH.read_text(encoding="utf-8"))
        by_mac.update(data.get("by_mac") or {})
        by_ip.update(data.get("by_ip") or {})
    except (OSError, ValueError, AttributeError, TypeError):
        pass
    for memory in (by_mac, by_ip):
        scan_common.trim_oldest(memory, CARDS_MAX, scan_common.seen_time)


async def _listen() -> None:
    """Always-on DNS-SD browser: discovers the service types and browses each type; every instance seen is recorded."""
    browsing = Browsing.open(_remember, 3000)
    try:
        browsing.start()
        logger.info("Continuous mDNS listening started")
        question = TypesQuestion(time.monotonic())
        while True:
            await asyncio.sleep(60)
            if question.due(time.monotonic()):      # the types that appeared after the start (zeroconf asks only at the start)
                browsing.ask_types()
                question.asked(time.monotonic())
            _housekeeping()
            if _dirty:
                await asyncio.to_thread(_save)
    finally:
        await browsing.close()
        if _dirty:
            _save()


def _remember(reading: tuple) -> None:
    short, instance, address, txt = reading
    record(address, short, instance, txt)
    studio_events.note("mdns", short, address, result="heard", direction="in")       # the device spoke: an announcement heard


def _save() -> None:
    global _dirty
    _dirty = False
    snapshot = {"by_mac": dict(by_mac), "by_ip": dict(by_ip)}      # a copy made in one step: the loop may change the dictionaries while a worker thread serialises them
    try:
        write_atomic(STORE_PATH, lambda f: json.dump(snapshot, f, ensure_ascii=False), ".mdns-", folder=STORE_PATH.parent)
    except (OSError, ValueError, RuntimeError):
        logger.warning("mDNS memory not saved", exc_info=True)      # never stop the listener for a failed save


def _housekeeping() -> None:
    """Ties to the MAC the cards kept by IP (as soon as ARP knows it) and discards the old ones (by IP after IP_TTL_S, by MAC after MAC_TTL_S)."""
    global _dirty
    now = time.time()
    for mac, card in list(by_mac.items()):
        if now - scan_common.seen_time(card) > MAC_TTL_S:
            del by_mac[mac]
            _dirty = True
    for ip, card in list(by_ip.items()):
        if _tie_or_drop(ip, card, now):
            del by_ip[ip]
            _dirty = True


def _tie_or_drop(ip: str, card: dict, now: float) -> bool:
    """True when the card kept by IP leaves that list: tied to its MAC (the newer of the two cards wins), or too old."""
    mac = _own_mac(ip)
    if not mac:
        return now - float(card.get("seen") or 0) > IP_TTL_S
    old = by_mac.get(mac)
    if not old or float(card.get("seen") or 0) >= float(old.get("seen") or 0):
        by_mac[mac] = card
    return True


async def stop() -> None:
    if _task:
        _task.cancel()
        with contextlib.suppress(asyncio.CancelledError, Exception):
            await _task
