# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""A free note on every card (#88): the room, the connection, an ID printed on the device. Saved with the card (at most NOTE_MAX characters,
an empty note removes it), shown to the page (the card carries it, the search finds it), in the inventory the person exports and in the
export «for me»; never in the export for the developer, neither in the cards nor in the file of the cards. Names, addresses and the note are
made up."""
import io
import json
import os
import sys
import tempfile
import zipfile
from pathlib import Path

import yaml
from fastapi import FastAPI
from fastapi.testclient import TestClient

os.environ.setdefault("VEDETTA_DATA_DIR", tempfile.mkdtemp())
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "vedetta"))
from app import paths  # noqa: E402
from app.export import export_engine as E, inventory  # noqa: E402
from app.ha import ha_data, ha_registry  # noqa: E402
from app.routes import device_routes  # noqa: E402
from app.scan import dhcp, mdns_listener  # noqa: E402
from app.state import state  # noqa: E402
from app.storage import devices_config  # noqa: E402
from app.storage import history as history_mod  # noqa: E402
from app.storage.history import History  # noqa: E402

failed = []


def check(label, got, want):
    if got != want:
        failed.append("%s: got %r, expected %r" % (label, got, want))


NOTE = "garage shelf, Wi-Fi, label QX7-UNIQUE-91"
tmp = Path(tempfile.mkdtemp())
paths.DATA_DIR = tmp
devices_config.DEVICES_PATH = tmp / "devices.yaml"
devices_config.CONFIG_DIR = tmp
(tmp / "devices.yaml").write_text(yaml.safe_dump({"devices": [{"id": "d1", "ip": "192.168.77.21", "adapter": "ping", "name": "Plug one"}]}), encoding="utf-8")
H = History(tmp / "vedetta.db")
history_mod.history = H
device_routes.history = H
state.devices.clear()
state.devices["d1"] = {"id": "d1", "ip": "192.168.77.21", "mac": "3c:22:fb:00:00:31", "name": "Plug one", "extra": {}, "scanned_ports": [], "online": True}
dhcp.seen.clear(); mdns_listener.by_mac.clear(); mdns_listener.by_ip.clear()
ha_registry._state["by_mac"] = {}; ha_registry._state["by_ip"] = {}


async def no_refresh(device_id, force=False):
    return None


state.refresh_device = no_refresh
app = FastAPI()
app.include_router(device_routes.router)
client = TestClient(app)

# --- saving
r = client.post("/api/devices/d1/override", json={"note": "x" * (devices_config.NOTE_MAX + 50)})
check("a long note is saved", r.status_code, 200)
check("cut at NOTE_MAX characters", len(next(d for d in devices_config.load_devices() if d["id"] == "d1").get("note") or ""), devices_config.NOTE_MAX)
client.post("/api/devices/d1/override", json={"note": "   "})
check("an empty note removes it", "note" in next(d for d in devices_config.load_devices() if d["id"] == "d1"), False)
client.post("/api/devices/d1/override", json={"note": "  " + NOTE + "  "})
saved = next(d for d in devices_config.load_devices() if d["id"] == "d1")
check("the note saved, trimmed", saved.get("note"), NOTE)
check("the card carries it to the page", ha_data.compact_device(state.devices["d1"], saved).get("note"), NOTE)

# --- the inventory of the person
table = inventory.rows([{**ha_data.compact_device(state.devices["d1"], saved)}], {}, 0)
check("the inventory has a column for the note", "note" in inventory.COLUMNS, True)
check("and the note in it", table[0].get("note"), NOTE)
check("in the CSV too", NOTE in inventory.to_csv(table), True)


def files_of(blob):
    z = zipfile.ZipFile(io.BytesIO(blob))
    return {n: z.read(n).decode("utf-8", "replace") for n in z.namelist() if not n.endswith(".db")}


devices_config.set_override("d1", "focus", "1")              # flagged for the report too: its card goes in focus.json
me = files_of(E.build("me", None, None))
check("export for me: in the file of the cards", NOTE in me.get("data/devices.yaml", ""), True)
check("export for me: on the card", NOTE in me.get("state/devices_compact.json", ""), True)
dev = files_of(E.build("dev", None, None))
leaks = sorted(n for n, text in dev.items() if "QX7-UNIQUE-91" in text or "garage shelf" in text)
check("export for the developer: the note nowhere, also for a flagged card", leaks, [])
check("the flagged card is in the export", any(n.endswith("focus.json") for n in dev), True)
check("export for the developer: the file of the cards is still there", "data/devices.yaml" in dev, True)

if failed:
    print("FAILED:\n  " + "\n  ".join(failed))
    sys.exit(1)
print("ALL OK")
