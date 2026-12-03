# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""Copies of the cards the user ignored, so that «Restore» (Networks → Ignored devices) gives a card back as it was: its name, the choices made
by hand and, under the same id, its history. One list of copies per entry of the ignored list (blocklist id). A copy goes only on purpose:
taken by «Restore», dropped by «Forget» or by deleting its network (never by a write that finds its entry gone: two restores at once would
lose the second copy). Not exported (export_zip.KEPT_OUT, also the file being written): the copies hold names of devices no longer on the
dashboard, which the masking of the export would not know."""
import json
import threading

from ..atomic import write_atomic
from ..paths import data_path

PATH = data_path("ignored_cards.json")
TEMP_PREFIX = ".ignored-cards-"
_lock = threading.Lock()


def _read() -> dict:
    try:
        raw = json.loads(PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return raw if isinstance(raw, dict) else {}


def _write(copies: dict) -> None:
    kept = {k: v for k, v in copies.items() if v}
    write_atomic(PATH, lambda f: json.dump(kept, f, ensure_ascii=False, indent=2), TEMP_PREFIX)


def keep(item_id: str, card: dict) -> None:
    """Keep a copy of the card ignored through the entry item_id (an entry by name may ignore more than one card)."""
    with _lock:
        copies = _read()
        same = [c for c in _list(copies.get(item_id)) if c.get("id") != card.get("id")]
        copies[item_id] = same + [card]
        _write(copies)


def _list(value) -> list[dict]:
    """The copies of one entry as stored; nothing from a damaged entry."""
    return [c for c in value if isinstance(c, dict)] if isinstance(value, list) else []


def forget_where(drop) -> None:
    """The copies for which drop(copy) is true go (a network deleted with all it knew: also the cards ignored by name)."""
    with _lock:
        copies = _read()
        kept = {k: [c for c in _list(v) if not drop(c)] for k, v in copies.items()}
        if kept != copies:
            _write(kept)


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
        if item_id not in copies:
            return []
        taken = copies.pop(item_id)
        _write(copies)
        return _list(taken)
