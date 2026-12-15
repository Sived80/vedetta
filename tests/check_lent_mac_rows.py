# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""#127: devices behind a repeater that lends them its own MAC (MAC translation, many to one) are each a row of the "Scan network" button.
- a MAC the single verdict calls lent is one row per address, marked "lent", with no DHCP name taken by its MAC (that name is the repeater's);
- any other MAC is still one row, whatever the number of its addresses (a server with two addresses is one device);
- an address of a card without a link is still the card's, also behind a repeater;
- the searches name a device by the DHCP name of its MAC; at a lent MAC only at the address that asked for that name (the repeater's own).
Pure; documentation addresses and locally administered MACs.
    python tests/check_lent_mac_rows.py"""
import os
import sys
import tempfile

os.environ["VEDETTA_DATA_DIR"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "vedetta"))
from app import inventory_view, macverdict  # noqa: E402

LENT, SERVER = "02:00:00:00:27:01", "02:00:00:00:27:02"
inventory_view.linkview.row = lambda cid: None
macverdict.refresh({LENT: "lender", SERVER: "multi_address"})
FRESH = [{"ip": "192.0.2.3", "mac": LENT, "hostname": None},        # the repeater itself
         {"ip": "192.0.2.81", "mac": LENT.replace(":", "-"), "hostname": None},
         {"ip": "192.0.2.82", "mac": LENT.upper(), "hostname": None},
         {"ip": "192.0.2.83", "mac": LENT, "hostname": None},
         {"ip": "192.0.2.10", "mac": SERVER, "hostname": "srv"},
         {"ip": "192.0.2.11", "mac": SERVER, "hostname": "srv"}]
failed = 0


def check(cond, msg):
    global failed
    print(("ok: " if cond else "FAILED: ") + msg)
    failed += 0 if cond else 1


rows = inventory_view.listable(FRESH, [], 1000.0, [])
check([r["ip"] for r in rows] == ["192.0.2.3", "192.0.2.81", "192.0.2.82", "192.0.2.83", "192.0.2.10"],
      "every address of a lent MAC is a row; the server with two addresses is one: %s" % [r["ip"] for r in rows])
check(all(r.get("lent") is True for r in rows[:4]) and not rows[4].get("lent"), "the rows of the lent MAC say so, the others do not")
rows = inventory_view.listable(FRESH, [{"id": "c9", "ip": "192.0.2.82"}], 1000.0, [])
check("192.0.2.82" not in [r["ip"] for r in rows] and "192.0.2.81" in [r["ip"] for r in rows], "a card at one address behind the repeater hides that address only")

named = inventory_view.button_rows(inventory_view.listable(FRESH, [], 1000.0, []), {LENT.upper(): "repeater-name", SERVER.upper(): "srv-dhcp"})
check([r["hostname"] for r in named] == [None, None, None, None, "srv"], "a lent row takes no DHCP name by its MAC: %s" % [r["hostname"] for r in named])
check(all(r["already_added"] is False and "last_seen" in r for r in named) and [r.get("lent", False) for r in named] == [True] * 4 + [False],
      "the rows of the button keep the mark and the time")
named = inventory_view.button_rows([{"ip": "192.0.2.12", "mac": "02:00:00:00:27:03", "hostname": None, "last_seen": 1.0}], {"02:00:00:00:27:03": "tv"})
check(named[0]["hostname"] == "tv", "any other row still takes the DHCP name of its MAC")

from app.scan import dhcp, pipeline  # noqa: E402
dhcp.seen.clear()
dhcp.seen.update({LENT: {"hostname": "repeater-name", "ip": "192.0.2.3"}, "02:00:00:00:27:03": {"hostname": "tv", "ip": "192.0.2.50"}})
check(pipeline._dhcp_hostname(LENT.upper(), "192.0.2.82") is None, "a device behind the repeater does not take the repeater's DHCP name")
check(pipeline._dhcp_hostname(LENT, "192.0.2.3") == "repeater-name", "the repeater keeps its own")
check(pipeline._dhcp_hostname("02:00:00:00:27:03", "192.0.2.12") == "tv", "any other MAC keeps its DHCP name, whatever its address now")

macverdict.refresh({})
check(pipeline._dhcp_hostname(LENT, "192.0.2.82") == "repeater-name", "before the verdict calls the MAC lent, as before")
rows = inventory_view.listable(FRESH, [], 1000.0, [])
check(len(rows) == 2, "before the verdict calls the MAC lent it is one row, as before (%d)" % len(rows))
print("FAILED: %d" % failed if failed else "check_lent_mac_rows: ALL OK")
sys.exit(1 if failed else 0)
