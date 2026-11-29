# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""A robot vacuum or mower with a camera is a vacuum or mower, not a camera (issue #84).

A robot vacuum in Home Assistant through an integration that is not in our table has a camera entity (its map or live view) next to its
vacuum entity. The camera entity alone made the device a camera, and the vacuum entity was never read. Now a kind of
data/ha_entity_kinds.json marked "camera_is_feature" (vacuum, lawn_mower) wins over a camera entity of the same device; a real camera
(camera + switch + media player) and a doorbell (camera + binary sensor) stay cameras. Names are neutral, so only the entities decide."""
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("VEDETTA_DATA_DIR", tempfile.mkdtemp())
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "vedetta"))
from app.ha import ha_data  # noqa: E402

failed = 0


def check(cond: bool, msg: str) -> None:
    global failed
    print(("ok: " if cond else "FAILED: ") + msg)
    if not cond:
        failed += 1


def device(classes: list, domains=("custom_robot",)) -> dict:
    ent_domains = sorted({c.split(".")[0] for c in classes})
    reg = {"name": "Unit 7", "name_by_user": True, "manufacturer": None, "model": None, "area": None, "domains": list(domains), "entry_titles": [],
           "observer_titles": [], "sw_version": None, "entity_names": [], "entity_domains": ent_domains, "entity_classes": sorted(classes)}
    return {"id": "k1", "ip": "192.0.2.71", "name": "Unit 7", "mac": "02:00:00:00:00:71", "online": True, "extra": {}, "ha_registry": reg}


def seen(dev: dict) -> tuple:
    return ha_data.effective_type(dev, {}), ha_data.effective_kind(dev, {}), ha_data.compact_device(dev, {})["family"]


VACUUM = ["binary_sensor", "button", "camera", "number", "select", "sensor", "sensor.battery", "switch", "time", "vacuum"]
got = seen(device(VACUUM))
check(got == ("iot", "vacuum", "appliance"), "a robot vacuum with a camera entity is a vacuum (smart home, appliances): %s" % (got,))
got = seen(device([c if c != "vacuum" else "lawn_mower" for c in VACUUM]))
check(got == ("iot", "mower", "appliance"), "a robot mower with a camera entity is a mower: %s" % (got,))
got = seen(device(["vacuum", "sensor.battery", "button"]))
check(got == ("iot", "vacuum", "appliance"), "a robot vacuum without a camera stays a vacuum: %s" % (got,))
got = seen(device(["camera", "switch", "media_player"]))
check(got[0] == "camera", "a camera with a switch and a speaker stays a camera: %s" % (got,))
got = seen(device(["camera", "binary_sensor.motion", "binary_sensor.occupancy"]))
check(got[0] == "camera", "a doorbell (camera + binary sensors) stays a camera: %s" % (got,))
got = seen(device(["camera"]))
check(got[0] == "camera", "a camera entity alone still says camera: %s" % (got,))

print("FAILED: %d" % failed if failed else "ALL OK")
sys.exit(1 if failed else 0)
