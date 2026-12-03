# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""The gesture "this is a new device" (1.0 step P5, decision 2A) brings the card back online with the new device at once, also under the rule of
#97. After the gesture the old link is not used, and the new one is not usable for two judgements (young): meanwhile the card has no usable link
and the elimination of #97 compared the new MAC with the card's last MAC (the old device's), so the card stayed offline after the gesture (the
simulator's scenario S33). The MAC the user chose is the card's last MAC from the gesture on. All values are invented.
    python tests/check_presence_after_relink.py"""
import asyncio
import os
import sys
import tempfile
import time
from pathlib import Path

import yaml

os.environ.setdefault("VEDETTA_DATA_DIR", tempfile.mkdtemp())
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "vedetta"))
from app import linkview, macverdict, netutil, state as state_mod, state_cycle  # noqa: E402
from app.scan import latency, presence, probe  # noqa: E402
from app.storage import devices_config  # noqa: E402
from app.networks import registry as _routes  # noqa: E402
_routes.ROUTE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "no-route-file")   # the fake network, not this computer's routes

NET = "10.0.72.0/24"
IP = "10.0.72.20"
OLD, NEW = "00:1E:C2:00:72:01", "00:1B:63:00:72:02"
tmp = Path(tempfile.mkdtemp())
devices_config.DEVICES_PATH = tmp / "devices.yaml"
devices_config.DEVICES_PATH.write_text(yaml.safe_dump({"devices": [{"id": "printer", "ip": IP, "seq": 1, "name": "Printer"}]}), encoding="utf-8")
netutil.last_network = NET
macverdict.refresh({OLD: "normal", NEW: "normal"})
NETWORK = _routes.direct_networks([IP], NET).get(IP)


def row(mac, changed, source):
    return {"device_id": "printer", "seq": 1, "network": NETWORK, "mac": mac.lower(), "state": "linked", "reason": None, "source": source,
            "ip": IP, "since": changed, "changed": changed}


st = state_mod.DeviceState()
st._last_mac = {"printer": OLD.lower()}


async def fake_probe(config, arp_task):
    res = await presence.complete_with_arp({"online": False}, config, config["ip"], arp_task)
    return {"id": config["id"], **res}


async def no_latency(targets):
    return {}


def cycle(table):
    async def arp(max_age):
        t = time.time()
        st._view.mem = {ip: (t + 0.001, h) for ip, h in table.items()}
        return table

    async def nothing(*a):
        return None
    st._arp_by_ip = arp
    st._save_latency = nothing
    state_cycle._after_cycle = nothing
    asyncio.run(st.poll_once())
    return st.devices["printer"]


probe.probe_device = fake_probe
latency.measure_many = no_latency
st._miss_limit = lambda: 1
st._record_presence = lambda *a: None
st._shadow = lambda *a: None

now = time.time()
# the old printer is linked and its link is usable: the new one at the address is another device, the card is off
linkview.refresh({"printer": row(OLD, now - 3600, "rule")}, judged_at=now - 60)
assert state_cycle.probe_inputs(st, [{"id": "printer", "ip": IP, "seq": 1}])[0]["link"], "the old link should be usable here"
card = cycle({IP: {"mac": NEW}})
assert not card["online"], card
# the gesture: until the writer takes it, the card is online with the new printer
linkview.relink("printer", NEW.lower())
card = cycle({IP: {"mac": NEW}})
assert card["online"] and card["mac"].upper() == NEW, card
# the writer took it: the new link is young for two judgements, the card stays online with the new printer
linkview.refresh({"printer": row(NEW, time.time(), "user")}, judged_at=time.time(), done=["printer"])
st._last_mac["printer"] = OLD.lower()        # even when no cycle saw the new printer between the gesture and the judgement
card = cycle({IP: {"mac": NEW}})
assert card["online"] and card["mac"].upper() == NEW, card
# the old printer comes back at the address: it is not the card's device any more
card = cycle({IP: {"mac": OLD}})
assert not card["online"], card
print("ALL OK")
