# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""A device in the list of new devices whose MAC the presence history saw behind a card that still exists, while that card answers now with
another MAC, is probably an old MAC of that card (a laptop or a phone that changed its private MAC; #97, case 2): the row says so and names
the card. A MAC never seen behind a card, a card that no longer exists, or the card's own MAC are left alone. MACs and names are made up."""
import os
import sys
import tempfile

os.environ.setdefault("VEDETTA_DATA_DIR", tempfile.mkdtemp())
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "vedetta"))
from app import old_macs  # noqa: E402

failed = []


def check(label, got, want):
    if got != want:
        failed.append("%s: got %r, expected %r" % (label, got, want))


OLD, NEW, STRANGER, GONE = "02:00:5e:10:00:25", "02:00:5e:10:00:16", "3c:22:fb:00:00:44", "02:00:5e:10:00:77"
rows = [{"ip": "192.0.2.48", "mac": OLD}, {"ip": "192.0.2.50", "mac": STRANGER}, {"ip": "192.0.2.51", "mac": GONE}, {"ip": "192.0.2.52", "mac": None},
        {"ip": "192.0.2.99", "mac": NEW.upper()}]
owners = {OLD.upper(): "c1", GONE.upper(): "c9", NEW.upper(): "c1"}           # what the presence history says (upper case, as it stores them)
cards = {"c1": {"id": "c1", "name": "Laptop of the kitchen", "ip": "192.0.2.99"}}
current = {"c1": NEW}

marked = old_macs.mark([dict(r) for r in rows], owners, cards, current)
by_ip = {r["ip"]: r.get("old_mac_of") for r in marked}
check("an old MAC of a card that answers now with another one", by_ip["192.0.2.48"], {"id": "c1", "name": "Laptop of the kitchen"})
check("a MAC never behind a card", by_ip["192.0.2.50"], None)
check("a MAC behind a card that no longer exists", by_ip["192.0.2.51"], None)
check("a row without a MAC", by_ip["192.0.2.52"], None)
check("the card's own MAC is not an old one", by_ip["192.0.2.99"], None)
check("a card without a name is told by its address", old_macs.mark([{"ip": "x", "mac": OLD}], owners, {"c1": {"id": "c1", "ip": "192.0.2.99"}}, current)[0]["old_mac_of"],
      {"id": "c1", "name": "192.0.2.99"})
check("a card whose MAC is not known now: not said (nothing to compare)", old_macs.mark([{"ip": "x", "mac": OLD}], owners, cards, {})[0].get("old_mac_of"), None)

if failed:
    print("FAILED:\n  " + "\n  ".join(failed))
    sys.exit(1)
print("ALL OK")
