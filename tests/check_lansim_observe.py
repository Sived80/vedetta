# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""The table of tools/lansim/observe.py, without a network: one row per MAC built from the cards, the list of new devices, known_macs and the alerts of a run;
the differences between two tables; the text. The MACs, names and addresses are made up."""
import os
import sqlite3
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from tools.lansim import observe  # noqa: E402

failed = []


def check(label, got, want):
    if got != want:
        failed.append("%s: got %r, expected %r" % (label, got, want))


TV, PRINTER, LAPTOP, GUEST = "3c:00:00:00:0b:01", "3c:00:00:00:0b:02", "3c:00:00:00:0b:03", "3c:00:00:00:0b:05"
MACS = {"10.9.0.50": TV, "10.9.0.51": PRINTER.upper(), "10.9.0.52": LAPTOP}
cards = [{"id": "d1", "ip": "10.9.0.50", "name": "Tv sala", "type": "tv", "online": True},
         {"id": "d9", "ip": "10.9.0.60", "name": "Other", "type": "pc", "online": False, "mac": "3C-00-00-00-0B-09"}]
new_rows = [{"mac": LAPTOP.upper(), "ip": "10.9.0.52"}, {"mac": GUEST, "ip": "10.9.0.54"}, {"ip": "10.0.20.11"}]
known = {TV.upper(): "known", PRINTER: "known", LAPTOP: "new", GUEST: "new"}
rows = observe.table(cards, new_rows, known, {"10.9.0.54": 1}, MACS)

check("the card is the device the scenario put at its address", rows[TV]["card"], "Tv sala")
check("its type and state", (rows[TV]["type"], rows[TV]["online"], rows[TV]["listed"]), ("tv", True, False))
check("MACs are compared in lower case", rows[PRINTER]["known"], "known")
check("a device with no card and not listed is still a row: it is what nobody sees", (rows[PRINTER]["card"], rows[PRINTER]["listed"]), (None, False))
check("listed in +N", rows[LAPTOP]["listed"], True)
check("a device the scenario did not place, listed, takes the address of the list", rows[GUEST]["ip"], "10.9.0.54")
check("its alerts", rows[GUEST]["alerts"], 1)
check("a card outside the scenario is a row by the MAC it shows", rows["3c:00:00:00:0b:09"]["card"], "Other")
check("a row of the list without a MAC and outside the scenario is not a row", any(r["ip"] == "10.0.20.11" for r in rows.values()), False)
check("known_macs of a MAC that is no row adds none", "aa:bb" in rows, False)
check("no presence read: no changes counted", rows[TV]["changes"], 0)
flaps = observe.table(cards, new_rows, known, {"10.9.0.54": 1}, MACS, {"d1": 6, "d77": 2})
check("the online/offline changes of a device, by its card", flaps[TV]["changes"], 6)
check("changes of a card that is no row add none", any(r["changes"] == 2 for r in flaps.values()), False)
check("a different number of changes is a difference", observe.changes(rows, flaps, {TV: "tv"}), ["tv changes: 0 -> 6"])

later = observe.table(cards[:1], new_rows[:1] + [{"mac": PRINTER, "ip": "10.9.0.51"}], {**known, PRINTER: "new"}, {"10.9.0.54": 1}, MACS)
lines = observe.changes(rows, later, {PRINTER: "printer"})
check("the printer listed again and new", [line for line in lines if line.startswith("printer")], ["printer known: known -> new", "printer listed: no -> yes"])
check("a MAC no longer in the table is said once", [line for line in lines if GUEST in line], [GUEST + ": gone from the table"])
check("and one that appears", observe.changes({}, {TV: rows[TV]}, {TV: "tv"}), ["tv: appears"])
check("no difference between a table and itself", observe.changes(rows, rows), [])

text = observe.render(rows, {TV: "tv", PRINTER: "printer"})
check("the text has a header and one line per row", len(text.splitlines()), 1 + len(rows))
check("the scenario's names come first", text.splitlines()[1].split()[0], "printer")

with tempfile.TemporaryDirectory() as data:
    check("no database yet: no state", observe.known_from_db(data), {})
    db = sqlite3.connect(os.path.join(data, "vedetta.db"))
    db.execute("CREATE TABLE known_macs (mac TEXT PRIMARY KEY, first_seen REAL, ip TEXT, vendor TEXT, hostname TEXT, status TEXT NOT NULL)")
    db.execute("INSERT INTO known_macs VALUES (?, 0, '10.9.0.50', '', '', 'known')", (TV.upper(),))
    db.commit()
    db.close()
    check("known_macs read from the database", observe.known_from_db(data), {TV: "known"})
    check("no presence table yet: no changes", observe.presence_from_db(data), {})
    db = sqlite3.connect(os.path.join(data, "vedetta.db"))
    db.execute("CREATE TABLE presence_events (id INTEGER PRIMARY KEY AUTOINCREMENT, device_id TEXT NOT NULL, ip TEXT, mac TEXT, online INTEGER NOT NULL, ts REAL NOT NULL)")
    db.executemany("INSERT INTO presence_events (device_id, ip, mac, online, ts) VALUES ('d1', '10.9.0.50', ?, ?, ?)", [(TV.upper(), 1, 1), (TV, 0, 2), (None, 1, 3)])
    db.commit()
    db.close()
    check("presence changes read from the database, by card (an offline event carries no MAC and counts)", observe.presence_from_db(data), {"d1": 3})
    with open(os.path.join(data, "journal.jsonl"), "w", encoding="utf-8") as f:
        f.write('{"key": "alert.new_device", "params": {"ip": "10.9.0.54"}}\nnot json\n{"key": "journal.added", "params": {"ip": "10.9.0.50"}}\n')
    check("new-device alerts read from the journal", observe.alerts_from_journal(data), {"10.9.0.54": 1})

if failed:
    print("FAILED:\n  " + "\n  ".join(failed))
    sys.exit(1)
print("OK: the observation table of the virtual LAN")
