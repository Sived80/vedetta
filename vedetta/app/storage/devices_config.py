# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""The list of monitored devices, saved in devices.yaml: load, add, update, set by hand (override), change of address, automatic name, scan info, remove."""
from ..atomic import write_atomic

import functools
import threading

import yaml

from ..applog import logger
from ..paths import DATA_DIR as CONFIG_DIR
from ..recognition import naming
DEVICES_PATH = CONFIG_DIR / "devices.yaml"

# devices.yaml is read several times in every cycle of the service: the C parser of libyaml when this PyYAML has it (about ten times faster, the same result: tests/check_yaml_loader.py), else the pure-Python one
_LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)


def _read_yaml(text: str):
    return yaml.load(text, Loader=_LOADER)  # noqa: S506  _LOADER is CSafeLoader or SafeLoader


_LOCK = threading.RLock()   # one lock for every read - modify - write of devices.yaml: the file is replaced atomically but the SEQUENCE was not (two changes that read the same old file lost one)


def _locked(function):
    """The whole sequence of a modifying function (read, change, save) runs under the lock; reentrant, so a function may call another."""
    @functools.wraps(function)
    def run(*args, **kwargs):
        with _LOCK:
            return function(*args, **kwargs)
    return run


def _edit_card(device_id: str, change) -> dict | None:
    """Read the file, find the card, let `change(card)` modify it; the file is saved when `change` returns anything but False. The card, or None when there is no such card or the change refused."""
    if not DEVICES_PATH.exists():
        return None
    data = _read_yaml(DEVICES_PATH.read_text(encoding="utf-8")) or {}
    for d in data.get("devices", []):
        if d["id"] == device_id:
            if change(d) is False:
                return None
            _save(data)
            return d
    return None


def _save(data: dict) -> None:
    """Atomic write: temporary file in the same folder + os.replace.
    A crash or an interruption mid-write leaves the previous file
    intact instead of a truncated YAML that would lose all the
    devices."""
    write_atomic(DEVICES_PATH, lambda f: yaml.safe_dump(data, f, allow_unicode=True, sort_keys=False), ".devices-", folder=CONFIG_DIR)


def load_devices() -> list[dict]:
    if not DEVICES_PATH.exists():
        return []
    data = _read_yaml(DEVICES_PATH.read_text(encoding="utf-8")) or {}
    return data.get("devices", [])


@_locked
def add_devices(new_devices: list[dict]) -> list[dict]:
    """Add devices found with the scanner, avoiding duplicates by IP or id."""
    data = _load_data()
    existing = data.setdefault("devices", [])
    existing_ips = {d["ip"] for d in existing}
    existing_ids = {d["id"] for d in existing}

    added = []
    for nd in new_devices:
        if nd["ip"] in existing_ips:
            continue
        entry = _new_entry(nd, _unique_device_id(nd, existing_ids))
        entry["seq"] = _take_seq(data)
        existing.append(entry)
        existing_ids.add(entry["id"])
        existing_ips.add(nd["ip"])
        added.append(entry)

    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    _save(data)
    return added


def _take_seq(data: dict) -> int:
    """The next card number: progressive, never reused (the counter is kept in the file, so removing the highest card does not give its number back)."""
    highest = max((d.get("seq") or 0 for d in data.get("devices", [])), default=0)
    number = max(data.get("next_seq") or 1, highest + 1)
    data["next_seq"] = number + 1
    return number


@_locked
def ensure_seq() -> int:
    """Gives a number to the cards that have none (files of older versions), in the order of the file; how many were numbered. Nothing is written when all have one."""
    data = _load_data()
    missing = [d for d in data.get("devices", []) if d.get("seq") is None]
    for entry in missing:
        entry["seq"] = _take_seq(data)
    if missing:
        _save(data)
    return len(missing)


def ensure_seq_safely() -> int:
    """ensure_seq for the start of the service: a copy of the old file is kept before it is rewritten with the numbers, and a file that cannot be read or written is told in the log and never stops the start."""
    try:
        with _LOCK:
            if DEVICES_PATH.exists() and any(d.get("seq") is None for d in _load_data().get("devices", [])):
                backup = DEVICES_PATH.with_name(DEVICES_PATH.name + ".bak")
                backup.write_bytes(DEVICES_PATH.read_bytes())
            return ensure_seq()
    except Exception:  # noqa: BLE001  (the start of the service must not fail for a file that is damaged: told in the log)
        logger.exception("Numerazione delle schede non riuscita (devices.yaml non leggibile?)")
        return 0


def _load_data() -> dict:
    """The content of devices.yaml (empty dictionary if the file is missing or empty)."""
    if not DEVICES_PATH.exists():
        return {}
    return _read_yaml(DEVICES_PATH.read_text(encoding="utf-8")) or {}


def _unique_device_id(nd: dict, existing_ids: set) -> str:
    """The id of the new device (or one made from its address), with -2, -3... added until it is not taken."""
    device_id = nd.get("id") or f"scan-{nd['ip'].replace('.', '-')}"
    base_id = device_id
    n = 2
    while device_id in existing_ids:
        device_id = f"{base_id}-{n}"
        n += 1
    return device_id


def _new_entry(nd: dict, device_id: str) -> dict:
    """The entry saved for a found device: optional fields only when they are filled."""
    entry = {"id": device_id, "ip": nd["ip"], "port": nd.get("port", 80), "adapter": nd.get("adapter", "generic")}
    for key in ("name", "scan_info", "name_source"):
        if nd.get(key):
            entry[key] = nd[key]
    return entry


@_locked
def update_device(device_id: str, new_name: str, new_port: int | None = None, mobile: bool | None = None) -> dict | None:
    """mobile=None lets the name heuristic decide (see probe.py); True/False
    is an explicit user choice, which always beats the heuristic and stays
    valid even if the name changes later (unlike a recognition
    based only on keywords in the name, which is lost as soon as the device has
    a generic name/IP instead of one with "iPhone"/"Pixel"/etc.)."""
    def change(d: dict) -> None:
        # chosen by hand: scans no longer touch it. Saving the name the card already shows counts too (the user confirmed an automatic
        # name, from Home Assistant or the network): left automatic, the next check could replace it. Only the bare address is not a choice.
        if new_name != d.get("ip"):
            d["name_source"] = "user"
        else:
            d.pop("name_source", None)   # back to the address: the next check may name it again
        d["name"] = new_name
        if new_port is not None:
            d["port"] = new_port
        if mobile is None:
            d.pop("mobile", None)
        else:
            d["mobile"] = mobile
    return _edit_card(device_id, change)


OVERRIDE_FIELDS = ("brand_user", "type_user", "family_user", "kind_user", "wol_ok", "ha_share", "focus", "focus_note", "watch", "note", "web_url", "no_touch",
                   "quiet_until", "quiet_hours")   # watch: "tell me if it disappears" (sentinel_view); no_touch: "only watch it" (scan/touch_policy, #118); kind_user: the finer kind (its icon) chosen by hand; quiet_*: the quiet time of a watched card (quiet.py)
FOCUS_MAX = 5           # devices that can be flagged for the report at the same time
FOCUS_NOTE_MAX = 500
NOTE_MAX = 500          # the free note of a card (#88): the room, the connection, an ID printed on the device
WEB_URL_MAX = 300       # the web address of a card written by hand (#104): a reverse proxy, a page on another port


@_locked
def set_override(device_id: str, field: str, value: str | None) -> dict | None:
    """Brand or type chosen by hand by the user: they stay until set back to automatic
    (value=None) and no scan changes them."""
    if field not in OVERRIDE_FIELDS:
        return None

    def change(d: dict) -> None:
        if value:
            d[field] = value
        else:
            d.pop(field, None)
    return _edit_card(device_id, change)


# The choices made by hand on a card: the overrides and the mobile choice (update_device).
CHOICE_FIELDS = OVERRIDE_FIELDS + ("mobile",)


def choices_of(card: dict) -> dict:
    """The choices made by hand on a card (CHOICE_FIELDS)."""
    return {k: v for k, v in card.items() if k in CHOICE_FIELDS}


@_locked
def inherit_choices(device_id: str, choices: dict) -> dict | None:
    """The card takes the choices made by hand on another card of the same device (two cards of one phone merged), only those it has none of:
    its own stay. The card, or None when nothing was missing or there is no such card."""
    def change(d: dict):
        missing = {k: v for k, v in choices.items() if k in CHOICE_FIELDS and k not in d}
        if not missing:
            return False
        d.update(missing)
    return _edit_card(device_id, change)


@_locked
def restore_card(card: dict) -> dict | None:
    """Put back a card that was ignored, as it was (its id keeps its history). None when its id or its address is taken by a card now: a copy
    is never forced in."""
    data = _load_data()
    devices = data.setdefault("devices", [])
    if not card.get("id") or not card.get("ip") or any(d["id"] == card["id"] or d.get("ip") == card["ip"] for d in devices):
        return None
    devices.append(dict(card))
    _save(data)
    return card


@_locked
def update_ip(device_id: str, new_ip: str) -> str | None:
    """Move the device to a new IP (same appliance that changed address).
    Returns the old IP, None if the device does not exist or the IP already belongs to another."""
    if not DEVICES_PATH.exists():
        return None
    data = _read_yaml(DEVICES_PATH.read_text(encoding="utf-8")) or {}
    devices = data.get("devices", [])
    if any(d.get("ip") == new_ip for d in devices):
        return None
    for d in devices:
        if d["id"] == device_id:
            old = d["ip"]
            d["ip"] = new_ip
            if d.get("name") == old:  # the name was the IP itself
                d["name"] = new_ip
            _save(data)
            return old
    return None


@_locked
def set_ips(changes: dict[str, tuple[str, str]]) -> dict[str, str] | None:
    """The moves of one cycle in one write (1.0 step P5): card id -> (address now, new address). Every change is applied at once and the addresses
    must be unique at the end (an exchange of two cards, or a chain, is a permutation); the name follows when it was the address. Refused as a
    whole (None, nothing written) when a card is gone, its address is not the one given (the file changed meanwhile) or an address would be on
    two cards. Returns card id -> old address."""
    if not changes or not DEVICES_PATH.exists():
        return None
    data = _read_yaml(DEVICES_PATH.read_text(encoding="utf-8")) or {}
    if not _move_all(data.get("devices", []), changes):
        return None
    _save(data)
    return {device_id: old for device_id, (old, _) in changes.items()}


def _move_all(devices: list[dict], changes: dict[str, tuple[str, str]]) -> bool:
    """Every change applied to the cards in memory; False when a card is gone, its address is not the one given, or an address ends on two cards."""
    cards = {d["id"]: d for d in devices}
    if any(cards.get(device_id, {}).get("ip") != old for device_id, (old, _) in changes.items()):
        return False
    for device_id, (old, new) in changes.items():
        cards[device_id]["ip"] = new
        if cards[device_id].get("name") == old:  # the name was the IP itself
            cards[device_id]["name"] = new
    ips = [d.get("ip") for d in devices]
    return len(ips) == len(set(ips))


@_locked
def update_auto_name(device_id: str, name: str, source: str, force: bool = False, mac: str | None = None) -> bool:
    """Replace an automatic name with a better one (see naming.is_better); the
    check is redone here on the file, so as not to override a rename made in the meantime.
    `mac` is the MAC behind the card when the name was found: it is kept as `name_mac` when the device itself announced the name (see name_owner)."""
    def change(d: dict) -> bool | None:
        if (not force and not naming.is_better(d, source, name)) or d.get("name") == name or d.get("name_source") == "user":
            return False
        d["name"], d["name_source"] = name, source
        if mac and source in naming.ANNOUNCED_SOURCES:
            d["name_mac"] = mac.lower()
        else:
            d.pop("name_mac", None)
    return _edit_card(device_id, change) is not None


_HEARD_NAMES = ("mdns_name", "upnp_name", "api_name", "netbios_name", "onvif_name", "http_title")


def _heard(d: dict, name: str) -> bool:
    """The name is one the deep search recorded from the device itself (scan_info): an automatic name, not one chosen by hand."""
    scan = d.get("scan_info") or {}
    return any(scan.get(key) == name for key in _HEARD_NAMES)


@_locked
def set_twin_name(device_id: str, name: str) -> bool:
    """The name of a twin card (twins.py): the main card's name and the network. Never over a name chosen by hand, here or in Home Assistant,
    nor over a name with no origin that is not a placeholder (presumed chosen by hand, as naming.is_better says) unless the deep search heard
    that very name from the device (an old version saved it with no origin: an app's mDNS service on Home Assistant's own address, 26/11)."""
    def change(d: dict) -> bool | None:
        source, current = d.get("name_source"), d.get("name")
        unsourced_hand = (source not in naming.PRIORITY and source != "twin" and current and current != d.get("ip")
                          and not naming.is_placeholder(current) and not _heard(d, current))
        if source in ("user", "ha", "ha_user") or unsourced_hand or (current == name and source == "twin"):
            return False
        d["name"], d["name_source"] = name, "twin"
        d.pop("name_mac", None)
    return _edit_card(device_id, change) is not None


@_locked
def release_twin_name(device_id: str, ip: str) -> bool:
    """A card that is no longer a twin gives its twin name back: the address until the next check finds it a name of its own."""
    def change(d: dict) -> bool | None:
        if d.get("name_source") != "twin":
            return False
        d["name"] = ip
        d.pop("name_source", None)
    return _edit_card(device_id, change) is not None


@_locked
def set_name_mac(device_id: str, mac: str) -> bool:
    """The MAC that announces the automatic name of the card (kept apart from the name: it changes only when another MAC announces the same name)."""
    def change(d: dict) -> bool | None:
        if d.get("name_source") == "user" or d.get("name_mac") == mac.lower():
            return False
        d["name_mac"] = mac.lower()
    return _edit_card(device_id, change) is not None


@_locked
def update_scan_info(device_id: str, scan_info: dict) -> dict | None:
    """Save the result of the last deep scan (operating system,
    services, page title) so it stays available without having to rescan
    on every dashboard load."""
    def change(d: dict) -> None:
        if scan_info:
            d["scan_info"] = scan_info
        else:
            d.pop("scan_info", None)
    return _edit_card(device_id, change)


@_locked
def remove_device(device_id: str) -> bool:
    if not DEVICES_PATH.exists():
        return False
    data = _read_yaml(DEVICES_PATH.read_text(encoding="utf-8")) or {}
    devices = data.get("devices", [])
    remaining = [d for d in devices if d["id"] != device_id]
    if len(remaining) == len(devices):
        return False
    data["devices"] = remaining
    _save(data)
    return True
