# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""A row of the new devices whose MAC the presence history saw behind a card that still exists, while that card answers now with another MAC,
is probably an old MAC of that card: a laptop or a phone that changed its private MAC (#97, case 2, a trace of a laptop added again as a new
device). The row says so and names the card; the page leaves it out of «Add all». mark() is pure; mark_rows() asks the history, the cards and
the MACs the cards answer with now."""
from .applog import logger
from .storage import devices_config
from .storage.history import history


def _up(mac) -> str:
    return str(mac or "").strip().upper().replace("-", ":")


def mark(rows: list[dict], owners: dict[str, str], cards: dict[str, dict], current: dict[str, str]) -> list[dict]:
    """rows: {ip, mac, ...}; owners: MAC (upper case) -> card id the history saw it behind; cards: id -> card; current: id -> the MAC the card
    answers with now. A row gets "old_mac_of": {id, name} when its MAC was behind a card that exists and now answers with another MAC."""
    for row in rows:
        mac = _up(row.get("mac"))
        cid = owners.get(mac) if mac else None
        card = cards.get(cid) if cid else None
        now_mac = _up(current.get(cid)) if card else ""
        if card and now_mac and now_mac != mac:
            row["old_mac_of"] = {"id": cid, "name": card.get("name") or card.get("ip") or cid}
    return rows


def mark_rows(rows: list[dict], state) -> list[dict]:
    """The rows marked against the presence history and the cards of now (state: DeviceState, for the MAC each card answers with).
    A hint only: whatever goes wrong here, the rows go back as they came (the search must not fail for it)."""
    macs = [r.get("mac") for r in rows if r.get("mac")]
    if not macs:
        return rows
    try:
        cards = {c["id"]: c for c in devices_config.load_devices() if isinstance(c, dict) and c.get("id")}
        current = {cid: (state.devices.get(cid) or {}).get("mac") or state._last_mac.get(cid) for cid in cards}
        return mark(rows, history.mac_owners(macs), cards, current)
    except Exception as exc:                 # noqa: BLE001  told in the log, the list stays as it was
        logger.warning("Vecchi MAC delle schede non letti: %r", exc)
        return rows
