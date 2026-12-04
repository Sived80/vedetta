# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""Two things the virtual LAN showed (tools/lansim/run_observe.py, O1) on the first version of "Remove device":
- every device on at the first start (the starting point: known, never a card) went into the list of new devices, the router and the repeater too.
  Only a known MAC that was once behind a card that is gone is listed (the card lost before "Remove" existed); the others stay where they were,
  in the list of "Scan network".
- "Remove" on a device that is on brought the card back at the next round. The copy comes back only when its device returns after an absence of
  removed_cards.AWAY_S; while it stays on, the card stays removed and the device is not listed as new. Only a device heard in the round counts as seen:
  the inventory also lists devices that went quiet a while ago, and with those a device that had left never looked away (O1, step 5).
The MACs, names and addresses are made up."""
import asyncio
import os
import sys
import tempfile
from pathlib import Path

os.environ["VEDETTA_DATA_DIR"] = tempfile.mkdtemp()
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "vedetta"))
from app import newdevicewatch  # noqa: E402
from app.storage import devices_config, newdevices, removed_cards  # noqa: E402
from app.storage.history import History  # noqa: E402

tmp = Path(tempfile.mkdtemp())
devices_config.CONFIG_DIR = tmp
devices_config.DEVICES_PATH = tmp / "devices.yaml"
removed_cards.PATH = tmp / "removed_cards.json"
h = History(tmp / "history.db")
h.meta_set(newdevices.BASELINE_KEY, "1")
real_evaluate = newdevices.evaluate
newdevices.evaluate = lambda *args, **kw: real_evaluate(*args, hist=h, now=100, **kw)
newdevices.own_macs = lambda: set()
newdevicewatch.inventory_view.seen_now = lambda arp: arp
newdevicewatch.dhcp.seen = {}
newdevicewatch.blocklist.matches = lambda **kw: False
clock = [1000.0]
removed_cards._now = lambda: clock[0]
watch = newdevicewatch.NewDeviceWatch(lambda: {}, lambda e: None, lambda *a, **kw: None, None)
watch.own_ip = "127.0.0.1"
failed = []


def check(label, got, want):
    if got != want:
        failed.append("%s: got %r, expected %r" % (label, got, want))


def round_with(*macs):
    asyncio.run(watch.check({"10.0.0.%d" % (50 + i): {"mac": m, "vendor": None} for i, m in enumerate(macs)}))


ROUTER, TV, LOST = "AA:BB:CC:00:01:01", "AA:BB:CC:00:01:02", "AA:BB:CC:00:01:03"
for mac in (ROUTER, TV, LOST):
    h.known_set(mac, 1, None, None, None, "known")         # the starting point: known, no alert
h.record_presence("gone-card", "10.0.0.52", LOST, True, 50)  # LOST was behind a card that no longer exists
round_with(ROUTER, TV, LOST)
check("a device of the starting point is not listed as new", ROUTER in watch.macs or TV in watch.macs, False)
check("a known MAC whose card is gone is listed", LOST in watch.macs, True)

PRINTER = "AA:BB:CC:00:01:04"
h.known_set(PRINTER, 1, None, None, None, "known")
removed_cards.keep({"id": "printer", "ip": "10.0.0.60", "name": "Printer", "mac": PRINTER}, {PRINTER})
clock[0] += 60
round_with(PRINTER)
check("removed while on: the card does not come back at the next round", [c["id"] for c in devices_config.load_devices()], [])
check("nor is it listed as new", PRINTER in watch.macs, False)
check("the copy is kept", (removed_cards.find(PRINTER) or {}).get("id"), "printer")
clock[0] += removed_cards.AWAY_S - 1
round_with(PRINTER)
check("still on, seen a little later: still removed", [c["id"] for c in devices_config.load_devices()], [])
# it leaves: the inventory still lists it for a while (a device that went quiet), but nobody hears it; that is no sighting
newdevicewatch.inventory_view.seen_now = lambda arp: {**arp, "10.0.0.60": {"mac": PRINTER, "vendor": None}}
for _ in range(4):
    clock[0] += removed_cards.AWAY_S / 3
    round_with()
check("away, still in the inventory: the card does not come back yet", [c["id"] for c in devices_config.load_devices()], [])
newdevicewatch.inventory_view.seen_now = lambda arp: arp
round_with(PRINTER)                                         # heard again after more than AWAY_S
check("back after an absence: the card returns", [c["id"] for c in devices_config.load_devices()], ["printer"])
check("the copy is used once", removed_cards.find(PRINTER), None)
check("the card that returns has no field of the copy's own", "seen_at" in (devices_config.load_devices() or [{}])[0], False)

if failed:
    print("FAILED:\n  " + "\n  ".join(failed))
    sys.exit(1)
print("ALL OK")
