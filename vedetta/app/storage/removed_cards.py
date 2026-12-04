# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""Copies of removed cards, indexed by the MACs that can bring them back. The original id keeps their history."""
import json
import threading
import time

from ..atomic import write_atomic
from ..paths import data_path

PATH = data_path("removed_cards.json")
TEMP_PREFIX = ".removed-cards-"
_lock = threading.Lock()
# A removed card comes back when its device RETURNS: seen again after it was not seen for this long. A device that stays on keeps its card removed
# (seen every sweep, at most a few minutes apart); without the wait "Remove" on a device that is on gave the card back at the next round.
AWAY_S = 600
SEEN = "seen_at"          # the copy's own field: when its device was last seen since the card was removed
_now = time.time


def _read() -> dict:
    try:
        data = json.loads(PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _write(data: dict) -> None:
    write_atomic(PATH, lambda f: json.dump(data, f, ensure_ascii=False, indent=2), TEMP_PREFIX)


def keep(card: dict, macs: set[str]) -> None:
    """One copy may be found by either the card's MAC or its linked MAC."""
    if not macs:
        return
    with _lock:
        data = _read()
        data = {mac: copy for mac, copy in data.items() if not isinstance(copy, dict) or copy.get("id") != card["id"]}
        data.update({mac: {**card, SEEN: _now()} for mac in macs})
        _write(data)


def find(mac: str) -> dict | None:
    with _lock:
        card = _read().get(mac)
        if isinstance(card, dict):
            return {k: v for k, v in card.items() if k != SEEN}
    return None


def away(mac: str) -> bool:
    """Seen now: True when its device had not been seen for AWAY_S (it left and came back: its card may return); otherwise the sighting is recorded
    and the card stays removed. A copy written before the wait existed counts as away."""
    with _lock:
        data = _read()
        card = data.get(mac)
        if not isinstance(card, dict):
            return False
        now, last = _now(), card.get(SEEN)
        if not isinstance(last, (int, float)) or now - last >= AWAY_S:
            return True
        for copy in data.values():
            if isinstance(copy, dict) and copy.get("id") == card.get("id"):
                copy[SEEN] = now
        _write(data)
    return False


def drop(device_id: str) -> None:
    with _lock:
        data = _read()
        kept = {mac: card for mac, card in data.items() if not isinstance(card, dict) or card.get("id") != device_id}
        if kept != data:
            _write(kept)


def forget_where(drop) -> None:
    """Remove copies in a network the user deleted, including each of their MAC keys."""
    with _lock:
        data = _read()
        kept = {mac: card for mac, card in data.items() if not isinstance(card, dict) or not drop(card)}
        if kept != data:
            _write(kept)
