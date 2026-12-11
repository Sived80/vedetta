# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""#122: the response time is measured every cycle (ICMP, then ARP, or a TCP connect), and every question wakes the radio of a device that
sleeps to save its battery (a doorbell, a sensor): it went from weeks to a day or two. A fixed device known to run on battery is no longer
measured; a phone or a laptop (battery too, but mobile) still is, and so is any device whose battery is unknown. Values are made up."""
import os
import sys
import tempfile

os.environ.setdefault("VEDETTA_DATA_DIR", tempfile.mkdtemp())
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "vedetta"))
from app import state_cycle  # noqa: E402


def card(i, **kw):
    return {"id": i, "ip": "10.0.7." + i[1:], "adapter": "generic", **kw}


cards = [card("d1"), card("d2"), card("d3"), card("d4"), card("d5", no_touch="on")]
seen = {"d1": {"battery": "yes", "is_mobile": False},      # a doorbell: never measured
        "d2": {"battery": "yes", "is_mobile": True},       # a phone: measured
        "d3": {"battery": "no", "is_mobile": False},       # mains: measured
        "d4": {},                                          # not known yet: measured
        "d5": {"battery": "no"}}                           # "don't touch": never
got = [t[0] for t in state_cycle.latency_targets(cards, seen)]
assert got == ["d2", "d3", "d4"], got
assert [t[0] for t in state_cycle.latency_targets(cards)] == ["d1", "d2", "d3", "d4"], "without the cards seen, only the touch policy decides"
print("ALL OK")
