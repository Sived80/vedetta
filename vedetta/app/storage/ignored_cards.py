# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""Copies of the cards the user ignored, so that «Restore» (Networks → Ignored devices) gives a card back as it was: its name, the choices made
by hand and, under the same id, its history. One list of copies per entry of the ignored list (blocklist id); a copy whose entry is gone is
dropped at the next write. Not exported (export_zip.KEPT_OUT): the copies hold names of devices no longer on the dashboard, which the masking of
the export would not know."""
import json
import threading

from ..atomic import write_atomic
from ..paths import data_path
from . import blocklist

PATH = data_path("ignored_cards.json")
_lock = threading.Lock()


def _read() -> dict:
    try:
        raw = json.loads(PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return raw if isinstance(raw, dict) else {}


def _write(copies: dict) -> None:
    live = {i["id"] for i in blocklist.list_items()}
    kept = {k: v for k, v in copies.items() if k in live and v}
    write_atomic(PATH, lambda f: json.dump(kept, f, ensure_ascii=False, indent=2), ".ignored-cards-")


def keep(item_id: str, card: dict) -> None:
    """Keep a copy of the card ignored through the entry item_id (an entry by name may ignore more than one card)."""
    with _lock:
        copies = _read()
        same = [c for c in copies.get(item_id, []) if isinstance(c, dict) and c.get("id") != card.get("id")]
        copies[item_id] = same + [card]
        _write(copies)


def forget_many(item_ids) -> None:
    """The copies of these entries go (a network deleted with all it knew)."""
    wanted = set(item_ids)
    with _lock:
        copies = _read()
        if wanted & copies.keys():
            _write({k: v for k, v in copies.items() if k not in wanted})


def take(item_id: str) -> list[dict]:
    """The copies kept for the entry, taken out of the file (the entry is being restored)."""
    with _lock:
        copies = _read()
        taken = copies.pop(item_id, None)
        if taken is None:
            return []
        _write(copies)
        return [c for c in taken if isinstance(c, dict)]
