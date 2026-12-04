# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""Removing keeps a recognisable card; forgetting drops its history but never changes ignored MACs."""
import asyncio
import os
import sys
import tempfile
from pathlib import Path

os.environ["VEDETTA_DATA_DIR"] = tempfile.mkdtemp()
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "vedetta"))
from app.routes import device_routes  # noqa: E402
from app.state import state  # noqa: E402
from app.storage import devices_config, removed_cards  # noqa: E402
from app.storage.history import History  # noqa: E402

tmp = Path(tempfile.mkdtemp())
devices_config.CONFIG_DIR = tmp
devices_config.DEVICES_PATH = tmp / "devices.yaml"
removed_cards.PATH = tmp / "removed_cards.json"
h = History(tmp / "history.db")
device_routes.history = h
mac = "AA:BB:CC:00:00:21"
linked = "AA:BB:CC:00:00:25"
ignored = "AA:BB:CC:00:00:22"
h.known_set(mac, 10, "10.0.0.21", "Vendor", "camera", "known")
h.known_set(ignored, 11, "10.0.0.22", None, None, "ignored")


def add(card):
    devices_config.restore_card(card)
    state.devices[card["id"]] = dict(card)


add({"id": "camera", "ip": "10.0.0.21", "name": "Camera", "mac": mac, "type_user": "camera"})
real_linked_macs = device_routes.inventory_view.linked_macs
device_routes.inventory_view.linked_macs = lambda cards: {linked}
h.record_presence("camera", "10.0.0.21", mac, True, 20)
h.save_scan("camera", 20, {"ports": [80]})
asyncio.run(device_routes.api_device_delete("camera"))
copy = removed_cards.find(mac)
assert copy and copy["id"] == "camera" and copy["type_user"] == "camera"
assert removed_cards.find(linked) == copy
assert h.presence_segments("camera", 0, 30)["segments"]
device_routes.inventory_view.linked_macs = real_linked_macs
print("ok: removal keeps the card and history")

add({"id": "camera", "ip": "10.0.0.21", "name": "Camera", "mac": mac})
asyncio.run(device_routes.api_device_delete("camera", forget=True))
assert removed_cards.find(mac) is None
assert removed_cards.find(linked) is None
assert h.last_mac("camera") is None
assert not h.device_focus("camera", 0)["scans"]
row = h.known_all()[mac]
assert (row["status"], row["first_seen"], row["ip"], row["vendor"], row["hostname"]) == ("new", 10, "10.0.0.21", "Vendor", "camera")
assert h.known_all()[ignored]["status"] == "ignored"
print("ok: forget clears the copy and card history, preserves known details and ignored rows")

add({"id": "bare", "ip": "10.0.0.23", "name": "Bare"})
asyncio.run(device_routes.api_device_delete("bare"))
assert removed_cards.find(mac) is None and not removed_cards.PATH.read_text().count('"bare"')
print("ok: a card without a MAC leaves no copy")

add({"id": "ignore", "ip": "10.0.0.24", "name": "Ignored", "mac": ignored})
called = []
async def remember(device_id):
    called.append(device_id)
device_routes._remember_ignored = remember
asyncio.run(device_routes.api_device_delete("ignore", ignore=True, forget=True))
assert called == ["ignore"] and h.known_all()[ignored]["status"] == "ignored" and removed_cards.find(ignored) is None
print("ok: ignore wins over forget")
print("ALL OK")
