# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""The MAC chosen with the gesture "this is a new device" belongs to that card only: the same card number (seq) and a link not released. Ids come
from the address and are used again: a new card at an address whose old card had the gesture inherited the old chosen MAC until the next judgement
deleted the row, so the new device's card took the old device and moved to its address. After two cards of one phone are merged, the released
link of the kept card says nothing either. All values are invented.
    python tests/check_link_chosen_same_card.py"""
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

NET = "10.0.71.0/24"
OLD, NEW = "00:1B:63:00:71:02", "00:1E:C2:00:71:09"
CARD = "scan-10-0-71-50"
tmp = Path(tempfile.mkdtemp())
devices_config.DEVICES_PATH = tmp / "devices.yaml"
devices_config.DEVICES_PATH.write_text(yaml.safe_dump({"devices": [{"id": CARD, "ip": "10.0.71.50", "seq": 7, "name": "10.0.71.50"}]}), encoding="utf-8")
netutil.last_network = NET
macverdict.refresh({OLD: "normal", NEW: "normal"})
t0 = time.time()
USER_ROW = {"device_id": CARD, "seq": 3, "network": "main", "mac": OLD.lower(), "state": "linked", "reason": None, "source": "user",
            "ip": "10.0.71.50", "since": t0 - 9999, "changed": t0 - 9999}
linkview.refresh({CARD: USER_ROW}, judged_at=t0 - 60)      # the row of the old card number 3, with the gesture

# the unit: only the same card number, never a released link
assert linkview.chosen(CARD, 3) == OLD.lower(), "the card of the gesture: its chosen MAC"
assert linkview.chosen(CARD, 7) is None, "another card with the same id: nothing chosen"
linkview.release(CARD)
assert linkview.chosen(CARD, 3) is None, "a released link: nothing chosen"
linkview._released.clear()
linkview._requests.clear()

# the cycle: the new card (number 7) keeps the device that answers at its address and does not move to the old device
st = state_mod.DeviceState()
MOVES: dict = {}


async def fake_probe(config, arp_task):
    res = await presence.complete_with_arp({"online": False}, config, config["ip"], arp_task)
    return {"id": config["id"], **res}


async def no_latency(targets):
    return {}


async def arp(max_age):
    table = {"10.0.71.50": {"mac": NEW}, "10.0.71.60": {"mac": OLD}}
    t = time.time()
    st._view.mem = {ip: (t + 0.001, h) for ip, h in table.items()}
    return table


async def nothing(*a):
    return None


async def after(state, arp_view, moves):
    MOVES.update(moves)


probe.probe_device = fake_probe
latency.measure_many = no_latency
st._arp_by_ip = arp
st._save_latency = nothing
state_cycle._after_cycle = after
st._miss_limit = lambda: 1
st._record_presence = lambda *a: None
st._shadow = lambda *a: None
asyncio.run(st.poll_once())
card = st.devices[CARD]
assert card.get("online") and (card.get("mac") or "").lower() == NEW.lower(), ("the new card has the device at its address", card.get("mac"))
assert MOVES == {}, ("the new card does not move to the old device", MOVES)
print("ALL OK")
