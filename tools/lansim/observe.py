# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""What Vedetta believes about every device of a run, in one table, so that a change is judged by what it does and not by reading its code.

One row per MAC: the address, the card that shows it (name, type, online), the state Vedetta keeps for the MAC (known_macs: known, new, ignored...), whether it is in
the list of new devices (the "+N" of the page), how many new-device alerts it raised and how many times it went online or offline (presence_events). The same run on two versions of the code gives two tables; `changes` says
what differs, row by row. The parts here need no network (tests/check_lansim_observe.py); `take` reads a running Vedetta (its API, its database read-only, its journal).
"""
import os
import sqlite3

from tools.lansim.routed import alerts_by_ip

COLUMNS = ("ip", "card", "type", "online", "known", "listed", "alerts", "changes")


def _mac(value) -> str:
    return str(value or "").strip().lower().replace("-", ":")


def table(cards: list, new_rows: list, known: dict, alerts: dict, macs_by_ip: dict, presence: dict | None = None) -> dict:
    """{mac: row}. cards: /api/ha/devices; new_rows: /api/new-devices; known: {mac: status} of known_macs; alerts: {address: new-device alerts};
    macs_by_ip: what the scenario knows, {address: MAC} (a card is the device whose MAC the scenario put at its address, else the MAC the card shows);
    presence: {mac: online/offline events} of presence_events."""
    truth = {ip: _mac(m) for ip, m in macs_by_ip.items()}
    rows: dict = {}

    def row(mac: str) -> dict:
        return rows.setdefault(mac, {"ip": None, "card": None, "type": None, "online": None, "known": None, "listed": False, "alerts": 0, "changes": 0})

    for ip, mac in truth.items():
        row(mac)["ip"] = ip
    for card in cards or ():
        mac = truth.get(card.get("ip")) or _mac(card.get("mac"))
        if not mac:
            continue
        r = row(mac)
        r.update(ip=r["ip"] or card.get("ip"), card=card.get("name") or card.get("ip") or "?", type=card.get("type"), online=card.get("online"))
    for entry in new_rows or ():
        mac = _mac(entry.get("mac")) or truth.get(entry.get("ip"))
        if mac:
            r = row(mac)
            r.update(listed=True, ip=r["ip"] or entry.get("ip"))
    for mac, status in (known or {}).items():
        if _mac(mac) in rows:
            row(_mac(mac))["known"] = status
    for r in rows.values():
        r["alerts"] = (alerts or {}).get(r["ip"], 0) if r["ip"] else 0
    for mac, count in (presence or {}).items():
        if _mac(mac) in rows:
            row(_mac(mac))["changes"] = count
    return rows


def changes(before: dict, after: dict, labels: dict | None = None) -> list[str]:
    """One line per MAC and column that differ between two tables (of two steps, or of two versions at the same step)."""
    labels = {_mac(k): v for k, v in (labels or {}).items()}
    out = []
    for mac in sorted(set(before) | set(after)):
        a, b = before.get(mac), after.get(mac)
        if a is None or b is None:
            out.append("%s: %s" % (labels.get(mac, mac), "appears" if a is None else "gone from the table"))
            continue
        for col in COLUMNS:
            if a.get(col) != b.get(col):
                out.append("%s %s: %s -> %s" % (labels.get(mac, mac), col, _show(a.get(col)), _show(b.get(col))))
    return out


def _show(value) -> str:
    return "-" if value is None else "yes" if value is True else "no" if value is False else str(value)


def render(rows: dict, labels: dict | None = None) -> str:
    """The table as text, one line per MAC, the scenario's names first."""
    labels = {_mac(k): v for k, v in (labels or {}).items()}
    lines = ["%-14s %-12s %-14s %-10s %-7s %-8s %-7s %-7s %s" % ("device", "ip", "card", "type", "online", "known", "listed", "alerts", "changes")]
    for mac in sorted(rows, key=lambda m: (m not in labels, labels.get(m, m))):
        r = rows[mac]
        lines.append("%-14s %-12s %-14s %-10s %-7s %-8s %-7s %-7s %s" % (labels.get(mac, mac)[:14], _show(r["ip"]), _show(r["card"])[:14], _show(r["type"])[:10],
                                                                         _show(r["online"]), _show(r["known"]), _show(r["listed"]), r["alerts"], r.get("changes", 0)))
    return "\n".join(lines)


def known_from_db(data_dir: str) -> dict:
    """{mac: status} of known_macs, the database opened read-only (empty when it is not there yet)."""
    path = os.path.join(data_dir, "vedetta.db")
    if not os.path.exists(path):
        return {}
    db = sqlite3.connect("file:%s?mode=ro" % path, uri=True)
    try:
        return {_mac(m): s for m, s in db.execute("SELECT mac, status FROM known_macs")}
    except sqlite3.Error:
        return {}
    finally:
        db.close()


def presence_from_db(data_dir: str) -> dict:
    """{mac: online/offline events} of presence_events, the database opened read-only (empty when it is not there yet)."""
    path = os.path.join(data_dir, "vedetta.db")
    if not os.path.exists(path):
        return {}
    db = sqlite3.connect("file:%s?mode=ro" % path, uri=True)
    try:
        return {_mac(m): n for m, n in db.execute("SELECT lower(mac), COUNT(*) FROM presence_events WHERE mac IS NOT NULL GROUP BY lower(mac)")}
    except sqlite3.Error:
        return {}
    finally:
        db.close()


def alerts_from_journal(data_dir: str) -> dict:
    """{address: new-device alerts} of the journal of the run."""
    try:
        with open(os.path.join(data_dir, "journal.jsonl"), encoding="utf-8") as f:
            return alerts_by_ip(f)
    except OSError:
        return {}


def take(vedetta, macs_by_ip: dict) -> dict:
    """The table of a running Vedetta (tools.lansim.vedetta_proc.VedettaProcess) now."""
    return table(vedetta.cards(), vedetta.get("/api/new-devices"), known_from_db(vedetta.data), alerts_from_journal(vedetta.data), macs_by_ip,
                 presence_from_db(vedetta.data))

