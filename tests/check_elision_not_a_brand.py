# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""An elided article or preposition (Italian "dell'", "l'", "un'", French "d'", "qu'") is not a word of the name: "Stampante dell'ufficio" (the
office printer) read "dell" as the maker of computers and became a PC, 5 points against 3. The brand of a real Dell still counts (its name or
its maker), and a name written with the apostrophe of a possessive ("Anna's printer") keeps its words.
    python tests/check_elision_not_a_brand.py"""
import os
import sys
import tempfile

os.environ["VEDETTA_DATA_DIR"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "vedetta"))
from app.ha import ha_data  # noqa: E402
from app.ha.ha_type_text import _blob, fold  # noqa: E402


def card(name: str) -> dict:
    return {"name": name, "ip": "192.168.77.20", "extra": {}, "scanned_ports": []}


for name in ("Stampante dell'ufficio", "Stampante dell’ufficio", "Luce dell'ingresso", "Presa dell'orto"):
    scores = ha_data.type_scores(card(name))
    assert "pc" not in scores, (name, scores)
    assert "dell" not in _blob(card(name))[1], name
assert ha_data.infer_type(card("Stampante dell'ufficio")) == "printer"
assert "l" not in _blob(card("Lampada dell'atrio e l'ingresso"))[1]
assert fold("Imprimante d'Anna") .split() == ["imprimante", "anna"], fold("Imprimante d'Anna")

assert "anna" in _blob(card("Anna's printer"))[1]                                  # a possessive keeps the name before the apostrophe
assert "pc" in ha_data.type_scores({**card("Dell-1"), "brand": "Dell"})             # a real Dell is still a clue of a computer
print("ALL OK")
