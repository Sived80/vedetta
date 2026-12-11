# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""#118: "Don't touch" chosen on a card. The touch policy always knew the choice (no_touch "on": only watched, never asked anything), but nothing
could set it: a camera could only be kept untouched by deleting it and adopting it again from Home Assistant. Now the card's button saves it,
the page gets it back, and the device is no longer asked (no check of its port, no deep search); off = back to automatic. Values are made up."""
import os
import sys
import tempfile
from pathlib import Path

import yaml
from fastapi import FastAPI
from fastapi.testclient import TestClient

os.environ.setdefault("VEDETTA_DATA_DIR", tempfile.mkdtemp())
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "vedetta"))
from app.ha import ha_data  # noqa: E402
from app.routes import device_routes  # noqa: E402
from app.scan import touch_policy  # noqa: E402
from app.state import state  # noqa: E402
from app.storage import devices_config  # noqa: E402

tmp = Path(tempfile.mkdtemp())
devices_config.DEVICES_PATH = tmp / "devices.yaml"
devices_config.CONFIG_DIR = tmp
(tmp / "devices.yaml").write_text(yaml.safe_dump({"devices": [{"id": "cam", "ip": "10.0.0.41", "adapter": "generic", "name": "Yard camera"}]}),
                                  encoding="utf-8")
state.devices.clear()
state.devices["cam"] = {"id": "cam", "ip": "10.0.0.41", "mac": "02:00:00:00:01:41", "name": "Yard camera", "extra": {}, "scanned_ports": [], "online": True}


async def no_refresh(device_id, force=False):
    return None


state.refresh_device = no_refresh
app = FastAPI()
app.include_router(device_routes.router)
client = TestClient(app)


def saved():
    return next(d for d in devices_config.load_devices() if d["id"] == "cam")


assert touch_policy.may_touch(saved()) and "no_touch" not in ha_data.compact_device(state.devices["cam"], saved())

# on: saved, sent to the page, and the device is only watched
assert client.post("/api/devices/cam/override", json={"no_touch": True}).status_code == 200
assert saved().get("no_touch") == "on", saved()
assert ha_data.compact_device(state.devices["cam"], saved()).get("no_touch") is True
assert touch_policy.touch_level(saved()) == touch_policy.NONE and not touch_policy.touchable([saved()])

# off: back to automatic (not "off", which would take an automatic protection away)
assert client.post("/api/devices/cam/override", json={"no_touch": False}).status_code == 200
assert "no_touch" not in saved() and touch_policy.may_touch(saved())
assert "no_touch" not in ha_data.compact_device(state.devices["cam"], saved())
print("ALL OK")
