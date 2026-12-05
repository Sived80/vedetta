# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""What the page shows of the devices that Home Assistant sees ("passive" devices): the cards in the same compact format as the devices Vedetta scans, and the list of the ones that can be adopted.

Pure (they take what passive_store keeps): no network, no disk. A passive device has no ports, no response time and no analysis: those fields are empty, and `passive` tells the page which parts of the
card to leave out. Name, type and brand come from Home Assistant, unless the user chose them: then the choice wins."""
import contextlib
import ipaddress
import time

from .. import i18n
from ..device_groups import chosen_family
from ..recognition import brand_logo
from ..recognition.vendor_lookup import resolve_vendor_info
from ..storage import passive_store
from . import ha_data

SOURCE = "ha"


def _name(row: dict, edit: dict, mac: str) -> str:
    return edit.get("name") or row.get("name") or row.get("host") or row.get("ip") or mac.upper()


def _brand(mac: str, row: dict, edit: dict) -> tuple[dict, str | None, str | None]:
    """(vendor facts, brand shown, where it comes from): the user's choice, else the product brand the MAC and the host name say."""
    info = resolve_vendor_info(mac, None, [row["host"]] if row.get("host") else [])
    if edit.get("brand"):
        return info, edit["brand"], "user"
    return info, info["brand"], "mac" if info["brand"] else None


def _choices(edit: dict) -> dict:
    """What the user chose, as the configuration of a scanned card says it."""
    return {"type_user": edit.get("type"), "family_user": edit.get("family"), "kind_user": edit.get("kind")}


def compact(mac: str, item: dict) -> dict:
    """One adopted device in the compact format of ha_data.compact_device (same keys), plus passive=True."""
    row, edit = item["row"], item.get("edit") or {}
    info, brand, brand_source = _brand(mac, row, edit)
    name = _name(row, edit, mac)
    device = {"id": passive_store.id_of(mac), "name": name, "ip": row.get("ip"), "mac": mac.upper(), "brand": brand, "vendor": info["vendor"], "vendor_role": info["vendor_role"]}
    kind = ha_data.effective_type(device, _choices(edit))
    family = ha_data.effective_family(device, _choices(edit), kind)
    online = bool(row.get("online"))
    logo = brand_logo.logo_for(brand)
    return {
        "id": device["id"], "name": name, "ip": row.get("ip") or "", "port": None, "mac": device["mac"],
        "vendor": info["vendor"], "vendor_role": info["vendor_role"], "brand": brand, "brand_source": brand_source,
        "brand_confidence": None, "brand_evidence": None, "brand_declared": None,
        **ha_data._logo_fields(logo),
        "battery": None, "battery_source": None,
        "type": kind, "icon": ha_data.icon_for(device, None, kind, _choices(edit)),
        "kind": ha_data.effective_kind(device, _choices(edit), kind), "kind_user": (ha_data.chosen_kind_row(_choices(edit), kind) or {}).get("id"),
        "family": family, "family_user": chosen_family(edit.get("family"), family, kind), "is_mobile": False, "mobile_mode": "auto",
        "name_source": "user" if edit.get("name") else SOURCE, "wol_ok": False, "ha_share": False,
        "type_user": edit.get("type"), "brand_user": edit.get("brand"), "focus": False, "focus_note": None, "note": None, "web_url": None,
        "online": online, "last_seen": None if online else item.get("online_at"), "uptime": None, "signal": None,
        "latency_ms": None, "latency_color": None, "ports": [], "url": None, "title": None, "scanned_at": None,
        "web_open": None, "deep_empty_at": None,
        "attrs": [{"key": "seen_by", "label": i18n.t_or("extra.seen_by", "Seen through"), "value": i18n.t_or("extra.seen_by_ha", "Home Assistant")}],
        "passive": True, "name_user": edit.get("name"), "host_name": row.get("host"),
    }


def compact_all(data: dict) -> list[dict]:
    """The adopted devices of a snapshot of the store, in address order."""
    cards = [compact(mac, item) for mac, item in data["adopted"].items()]
    return sorted(cards, key=lambda c: (ip_key(c["ip"]), c["mac"]))


def ip_key(ip: str | None) -> int:
    """Numeric order of an address; the ones without one go last."""
    try:
        return int(ipaddress.IPv4Address(ip))
    except (ValueError, TypeError):
        return 1 << 40


STALE_S = 30 * 86400      # a tracker away for longer than this is an old one (a device sold, a guest of last year): not offered (Discussion #16)


def stale(row: dict, now: float) -> bool:
    return row.get("online") is False and bool(row.get("since")) and now - row["since"] > STALE_S


def candidates(data: dict, known_macs: set, known_ips: set, local: str | None = None, now: float | None = None) -> list[dict]:
    """The clients Home Assistant sees that can be adopted: not adopted yet, not away for more than STALE_S, and not a device Vedetta already has (by MAC or by address).
    Each row says whether it is on a network where Vedetta has devices (`same_net`), so the page can name the ones that are not. `local`: the network Vedetta is on (see _net)."""
    own = {_net(ip, local) for ip in known_ips} - {None}
    now = time.time() if now is None else now
    out = []
    for mac, row in data["candidates"].items():
        if mac in data["adopted"] or mac.upper() in known_macs or (row.get("ip") and row["ip"] in known_ips) or stale(row, now):
            continue
        out.append({**row, "id": passive_store.id_of(mac), "net": _net(row.get("ip"), local), "same_net": _net(row.get("ip"), local) in own,
                    "type": _guess_type(mac, row)})
    return sorted(out, key=lambda r: (_net_order(data, r, local), ip_key(r["ip"]), r["mac"]))


def _guess_type(mac: str, row: dict) -> str:
    """The group the card will be in, from what Home Assistant says (the same rules as for any card)."""
    info, brand, _ = _brand(mac, row, {})
    device = {"id": passive_store.id_of(mac), "name": _name(row, {}, mac), "ip": row.get("ip"), "mac": mac.upper(), "brand": brand, "vendor": info["vendor"], "vendor_role": info["vendor_role"]}
    return ha_data.effective_type(device, {})


def evidence(item: dict) -> dict:
    """The certainty of name, brand and type of an adopted device: all of it comes from Home Assistant (100) unless the user chose it by hand (100 too, said so)."""
    edit = item.get("edit") or {}
    return {key: {"certainty": 100, "basis": "manual" if edit.get(field) else "ha_source", "value": None, "rejected": [], "clues": []}
            for key, field in (("name", "name"), ("brand", "brand"), ("group", "type"))}


def _net(ip: str | None, local: str | None = None) -> str | None:
    """The network the client is on, as far as the address says: the local network of Vedetta when the address is inside it ("10.20.0.0/22", it may be wider than a /24),
    otherwise the /24 of the address ("192.0.2.0/24": the size of a VLAN is not in the data)."""
    try:
        address = ipaddress.ip_address(ip) if ip else None
    except ValueError:
        return None
    network = _network(local)
    if address is None:
        return None
    return str(network if network and address in network else ipaddress.ip_network(ip + "/24", strict=False))


def _network(local: str | None) -> ipaddress.IPv4Network | ipaddress.IPv6Network | None:
    """The local network as netutil read it, None when there is none or it cannot be read."""
    with contextlib.suppress(ValueError, TypeError):
        return ipaddress.ip_network(local, strict=False)
    return None


def _net_order(data: dict, row: dict, local: str | None = None) -> int:
    """The networks in the order Home Assistant lists them (the first client of each decides), the ones without an address last."""
    order: list = []
    for r in data["candidates"].values():
        n = _net(r.get("ip"), local)
        if n and n not in order:
            order.append(n)
    return order.index(row["net"]) if row["net"] in order else len(order)
