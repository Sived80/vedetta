# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""What the two Home Assistant cards of Vedetta show (the overview and the radar), in one answer: the same facts the page of the app uses,
cut to what a card needs. Pure: the route (routes/integration_routes.py) gathers the inputs, this only shapes them.

- devices: one row per card of the page (the compact device of ha_data): name, address, type and icon, online or when last seen, followed
  ("watch"), phone, latency, and `uid` when the card is shared with Home Assistant (the integration finds its entity from it);
- networks: the main network and the other networks, in the order of the page (the radar gives each one its colour by this order);
- gateway and via: the router of the house and which access point each device goes through (the roles), for the inner hubs of the radar;
- new_devices, events: the devices waiting for a decision, the journal of the page (already translated);
- icons: the 24-unit paths of the icons used (the radar draws them inside the SVG; the overview uses the icons of Home Assistant)."""
import ipaddress
import re
from pathlib import Path

from .mqtt_payloads import slug

ICONS_JS = Path(__file__).resolve().parent.parent / "static" / "ha" / "icons.js"
_PATH_RE = re.compile(r'^\s*"([a-z0-9-]+)":\s*"([MmLlHhVvCcSsQqTtAaZz0-9 ,.\-]+)",?\s*$', re.M)
_TYPE_RE = re.compile(r'^\s*([a-z0-9_]+):\s*"([a-z0-9-]+)",?\s*$', re.M)
_EXTRA_ICONS = ("lan", "router-wireless", "access-point", "earth", "devices")
_icons: tuple[dict, dict] | None = None


def _block(text: str, name: str) -> str:
    """The body of `var <name> = { ... };` in the icon file."""
    start = text.find("var " + name)
    return text[start:text.find("};", start)] if start >= 0 else ""


def read_icons(source: Path) -> tuple[dict, dict]:
    text = source.read_text(encoding="utf-8")
    return dict(_PATH_RE.findall(_block(text, "PATHS"))), dict(_TYPE_RE.findall(_block(text, "TYPE_ICON")))


def icon_tables() -> tuple[dict, dict]:
    """(PATHS, TYPE_ICON) of the icon file of the page, read once: the cards draw exactly the icons of the page."""
    global _icons
    if _icons is None:
        _icons = read_icons(ICONS_JS)
    return _icons


def device_row(d: dict) -> dict:
    """One device of the page, for the cards."""
    row = {"id": d["id"], "name": d.get("name") or d.get("ip"), "ip": d.get("ip"), "type": d.get("type") or "generic", "icon": d.get("icon"),
           "online": bool(d.get("online")), "last_seen": d.get("last_seen"), "watch": bool(d.get("watch")), "mobile": bool(d.get("is_mobile")),
           "latency_ms": d.get("latency_ms")}
    if d.get("ha_share"):
        row["uid"] = "vedetta_" + slug(d["id"])
    return row


def new_device_row(n: dict) -> dict:
    return {"ip": n.get("ip"), "name": n.get("hostname") or n.get("brand") or n.get("vendor") or n.get("ip"), "brand": n.get("brand") or n.get("vendor"),
            "first_seen": n.get("first_seen")}


def network_rows(nets: dict) -> list[dict]:
    """The networks of /api/networks: the main one first, then the others, each once."""
    rows, seen = [], set()
    for i, n in enumerate([nets.get("main")] + list(nets.get("networks") or [])):
        if n and n.get("cidr") and n["cidr"] not in seen:
            seen.add(n["cidr"])
            rows.append({"cidr": n["cidr"], "name": n.get("name") or n["cidr"], "main": i == 0})
    return rows


def _holds(cidr: str, ip: str | None) -> int:
    """The prefix length of `cidr` when it holds `ip`, else -1."""
    try:
        net, addr = ipaddress.ip_network(cidr, strict=False), ipaddress.ip_address(ip or "")
    except ValueError:
        return -1
    return net.prefixlen if addr.version == net.version and addr in net else -1


def network_of(ip: str | None, networks: list[dict]) -> str | None:
    """The network of an address: the narrowest one that holds it, else the main one (as the radar of the page does)."""
    width, best = max(((_holds(n["cidr"], ip), n["cidr"]) for n in networks), default=(-1, None))
    return best if width >= 0 else next((n["cidr"] for n in networks if n["main"]), None)


def with_counts(networks: list[dict], rows: list[dict]) -> list[dict]:
    """Each device gets its network; each network how many devices it has and how many are online."""
    for r in rows:
        r["net"] = network_of(r["ip"], networks)
    return [{**n, "total": sum(1 for r in rows if r["net"] == n["cidr"]), "online": sum(1 for r in rows if r["net"] == n["cidr"] and r["online"])}
            for n in networks]


def event_row(e: dict) -> dict:
    """One line of the journal; a change online/offline keeps the device (the card writes "name: online")."""
    row = {"ts": e.get("ts"), "icon": e.get("icon"), "message": e.get("message"), "kind": e.get("kind")}
    if e.get("kind") == "presence":
        row.update(name=e.get("name"), online=bool(e.get("online")))
    return row


def roles_view(roles: dict) -> tuple[str | None, dict]:
    """The address of the router of the house and, for each device that goes through an access point, the address of that access point."""
    gateway = next((ip for ip, r in (roles.get("by_ip") or {}).items() if (r or {}).get("gateway")), None)
    via = {ip: v["ip"] for ip, v in (roles.get("via") or {}).items() if isinstance(v, dict) and v.get("ip")}
    return gateway, via


def used_icons(paths: dict, types: dict, rows: list[dict]) -> dict:
    """Only the paths the cards can draw: the icons of the types, of the devices, and of the radar itself."""
    used = set(types.values()) | {r["icon"] for r in rows if r["icon"]} | set(_EXTRA_ICONS)
    return {name: paths[name] for name in sorted(used) if name in paths}


def summary_row(summary: dict) -> dict:
    nd = summary.get("new_devices") or {}
    return {"total": summary.get("total", 0), "online": summary.get("online", 0), "offline": summary.get("offline", 0),
            "mobile_online": summary.get("mobile_online", 0), "latency_avg_ms": summary.get("latency_avg_ms"),
            "new": nd.get("count", 0), "searching": bool((summary.get("activity") or {}).get("search"))}


def build(devices: list[dict], summary: dict, nets: dict, roles: dict, events: list[dict], *, version: str, panel: str | None) -> dict:
    paths, types = icon_tables()
    rows = [device_row(d) for d in devices if d.get("ip")]
    networks = with_counts(network_rows(nets), rows)
    gateway, via = roles_view(roles)
    nd = summary.get("new_devices") or {}
    return {
        "version": version,
        "panel": panel,
        "summary": summary_row(summary),
        "networks": networks,
        "gateway": gateway,
        "via": via,
        "devices": rows,
        "new_devices": [new_device_row(n) for n in (nd.get("devices") or [])[:20]],
        "events": [event_row(e) for e in events[:30]],
        "type_icons": types,
        "icons": used_icons(paths, types, rows),
    }
