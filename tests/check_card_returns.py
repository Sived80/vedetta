# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""Removed cards return by MAC; old orphaned MACs (behind a card that is gone) are listed without alerts."""
import asyncio
import os
import sys
import tempfile
from pathlib import Path

os.environ["VEDETTA_DATA_DIR"] = tempfile.mkdtemp()
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "vedetta"))
from app import newdevicewatch  # noqa: E402
from app.storage import devices_config, journal, newdevices, removed_cards  # noqa: E402
from app.storage.history import History  # noqa: E402

tmp = Path(tempfile.mkdtemp())
devices_config.CONFIG_DIR = tmp
devices_config.DEVICES_PATH = tmp / "devices.yaml"
removed_cards.PATH = tmp / "removed_cards.json"
h = History(tmp / "history.db")
h.meta_set(newdevices.BASELINE_KEY, "1")
clock = [0.0]
removed_cards._now = lambda: clock[0]


def later():
    """The device comes back after the wait of removed_cards.AWAY_S (check_remove_card_away.py)."""
    clock[0] += removed_cards.AWAY_S + 1
real_evaluate = newdevices.evaluate
newdevices.evaluate = lambda *args, **kw: real_evaluate(*args, hist=h, now=100, **kw)
newdevices.own_macs = lambda: set()
newdevicewatch.inventory_view.seen_now = lambda arp: arp
newdevicewatch.dhcp.seen = {}
newdevicewatch.blocklist.matches = lambda **kw: kw.get("mac") == "AA:BB:CC:00:00:34"
alerts, events, refreshed = [], [], []
async def refresh(device_id):
    refreshed.append(device_id)
watch = newdevicewatch.NewDeviceWatch(lambda: {}, events.append, lambda *a, **kw: alerts.append(a), refresh)
watch.own_ip = "127.0.0.1"


def arp(mac, ip):
    return {ip: {"mac": mac, "vendor": None}}


async def check(mac, ip):
    await watch.check(arp(mac, ip))
    await asyncio.sleep(0.05)


mac = "AA:BB:CC:00:00:31"
removed_cards.keep({"id": "camera", "ip": "10.0.0.31", "name": "Camera", "mac": mac, "type_user": "camera"}, {mac})
later()
asyncio.run(check(mac, "10.0.0.41"))
card = devices_config.load_devices()[0]
assert card["ip"] == "10.0.0.41" and card["id"] == "camera" and card["type_user"] == "camera"
assert removed_cards.find(mac) is None and refreshed == ["camera"] and not alerts and mac not in watch.macs
assert journal.entries("normal", 1)[0]["key"] == "journal.returned"
print("ok: removed card returns at its current address without a new-device alert")

blocked = "AA:BB:CC:00:00:32"
h.known_set(blocked, 2, "10.0.0.32", None, None, "known")
removed_cards.keep({"id": "second", "ip": "10.0.0.32", "name": "Second", "mac": blocked}, {blocked})
later()
asyncio.run(check(blocked, "10.0.0.41"))
assert removed_cards.find(blocked) is not None and "second" not in {c["id"] for c in devices_config.load_devices()}
assert blocked in watch.macs and not alerts
print("ok: refused restoration keeps the copy and lists the known MAC")

orphan = "AA:BB:CC:00:00:33"
h.known_set(orphan, 3, "10.0.0.33", None, "old camera", "known")
h.record_presence("lost-camera", "10.0.0.33", orphan, True, 3)    # it was behind a card, which is gone
asyncio.run(check(orphan, "10.0.0.43"))
assert orphan in watch.macs and not alerts
print("ok: orphan known MAC is listed without an alert")

asyncio.run(check(mac, "10.0.0.41"))
assert mac not in watch.macs
print("ok: configured MAC is not an orphan")

ignored = "AA:BB:CC:00:00:34"
h.known_set(ignored, 4, "10.0.0.34", None, None, "ignored")
asyncio.run(check(ignored, "10.0.0.44"))
assert ignored not in watch.macs
print("ok: ignored MAC stays out of the list")
print("ALL OK")
