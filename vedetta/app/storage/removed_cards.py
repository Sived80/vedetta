# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""Copies of removed cards, indexed by the MACs that can bring them back. The original id keeps their history."""
import json
import threading

from ..atomic import write_atomic
from ..paths import data_path

PATH = data_path("removed_cards.json")
TEMP_PREFIX = ".removed-cards-"
_lock = threading.Lock()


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
        data.update({mac: card for mac in macs})
        _write(data)


def find(mac: str) -> dict | None:
    with _lock:
        card = _read().get(mac)
        if isinstance(card, dict):
            return dict(card)
    return None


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
