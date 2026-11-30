# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""A device that is only watched (touch_policy "none": a printing or industrial control port, or the user's «don't touch») never gets a deep
search, so nothing may count it as waiting for one (#86): the number would never go down.
1) /api/ha/devices and a live "device" event mark it deep_ok False (the badge and «To analyse» of the page leave it out), also while the main
   network is not known yet; 2) the night counts and searches only the devices it may ask; 3) never_analysed of both exports leaves it out.
Invented private addresses only.
    python tests/check_deep_no_touch.py"""
import asyncio
import os
import sys
import tempfile

os.environ.setdefault("VEDETTA_DATA_DIR", tempfile.mkdtemp())
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "vedetta"))
from app import maintenance, netutil  # noqa: E402
from app.ha import ha_data  # noqa: E402
from app.networks import registry  # noqa: E402
from app.routes import ha as ha_routes  # noqa: E402
from app.storage import devices_config  # noqa: E402


def port(label):
    return {"label": label, "confirmed": False}


CONFIG = [
    {"id": "printer", "ip": "10.40.0.11", "scan_info": {"ports": [port("9100 · jetdirect"), port("515 · printer")]}},
    {"id": "plc", "ip": "10.40.0.12", "scan_info": {"ports": [port("502")]}},
    {"id": "hands_off", "ip": "10.40.0.13", "no_touch": True},
    {"id": "nas", "ip": "10.40.0.14", "scan_info": {"ports": [port("80 · http")]}},
]
WATCHED = {"printer", "plc", "hands_off"}
devices_config.load_devices = lambda: [dict(d) for d in CONFIG]
ha_data.config_map = lambda: {d["id"]: d for d in CONFIG}
netutil.last_network = "10.40.0.0/24"


async def everything_allowed(ips, *a, **k):
    return list(ips)
registry.allowed = everything_allowed

# 1) the page
cards = [{"id": d["id"], "ip": d["ip"]} for d in CONFIG]
marked = {c["id"]: c.get("deep_ok") for c in ha_routes.with_deep(cards)}
assert marked == {"printer": False, "plc": False, "hands_off": False, "nas": True}, marked
live = ha_routes.localize({"type": "device", "device": {"id": "plc", "ip": "10.40.0.12", "name": "PLC"}}, ha_data.config_map())
assert live["device"].get("deep_ok") is False and live["device"].get("deep_why") == "watch", live      # the page says why, not "turn on Ports"
assert all("deep_why" not in c for c in ha_routes.with_deep(cards) if c["id"] == "nas")
netutil.last_network = None
marked = {c["id"]: c.get("deep_ok") for c in ha_routes.with_deep(cards)}
assert marked == {"printer": False, "plc": False, "hands_off": False, "nas": None}, marked
netutil.last_network = "10.40.0.0/24"

# 2) the night
stale = asyncio.run(maintenance._stale_local_devices())
assert [d["id"] for d in stale] == ["nas"], stale

# 3) the export (the same number in both)
assert maintenance.never_analysed() == 1, maintenance.never_analysed()
print("ok deep no touch")
