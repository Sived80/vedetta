# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""A card follows the MAC of its device to another address (#97), linked or not. Before, only a linked card did (1.0 step P5), and with short DHCP
leases few cards ever got linked: a tablet and a phone that swapped addresses swapped cards. A card without a usable link now follows its last MAC
when the verdict calls that MAC one device (normal, private or in a conflict: not lent, virtual or on two addresses), no other card had that MAC
last, and the MAC answered alone at one other address in this cycle. All values are invented.
    python tests/check_presence_follow_mac.py"""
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
TABLET, PHONE, LAMP, REPEATER = "00:1B:63:00:71:01", "00:1B:63:00:71:02", "00:1E:C2:00:71:03", "00:1D:0F:00:71:04"
tmp = Path(tempfile.mkdtemp())
devices_config.DEVICES_PATH = tmp / "devices.yaml"
CARDS = [{"id": "tablet", "ip": "10.0.71.11", "seq": 1, "name": "Tablet"}, {"id": "phone", "ip": "10.0.71.12", "seq": 2, "name": "Phone"},
         {"id": "lamp", "ip": "10.0.71.13", "seq": 3, "name": "Lamp"}, {"id": "lamp2", "ip": "10.0.71.14", "seq": 4, "name": "Lamp 2"}]
devices_config.DEVICES_PATH.write_text(yaml.safe_dump({"devices": CARDS}), encoding="utf-8")
netutil.last_network = NET
macverdict.refresh({TABLET: "normal", PHONE: "normal", LAMP: "normal", REPEATER: "lender"})
linkview.refresh({}, judged_at=time.time() - 60)          # no card is linked

st = state_mod.DeviceState()
st._last_mac = {"tablet": TABLET.lower(), "phone": PHONE.lower(), "lamp": LAMP.lower(), "lamp2": LAMP.lower()}
MOVES: dict = {}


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

    async def after(state, arp_view, moves):
        MOVES.clear()
        MOVES.update(moves)
    st._arp_by_ip = arp
    st._save_latency = nothing
    state_cycle._after_cycle = after
    asyncio.run(st.poll_once())


probe.probe_device = fake_probe
latency.measure_many = no_latency
st._miss_limit = lambda: 1
st._record_presence = lambda *a: None
st._shadow = lambda *a: None

# both at their addresses
cycle({"10.0.71.11": {"mac": TABLET}, "10.0.71.12": {"mac": PHONE}})
assert st.devices["tablet"]["online"] and st.devices["phone"]["online"]
# #97: the tablet is off, the phone got the tablet's address: the tablet's card is off, the phone's card follows the phone there
cycle({"10.0.71.11": {"mac": PHONE}})
assert not st.devices["tablet"]["online"], st.devices["tablet"]
assert st.devices["phone"]["online"] and st.devices["phone"]["mac"].upper() == PHONE, st.devices["phone"]
assert MOVES == {"phone": "10.0.71.11"}, MOVES
# a MAC two cards had last (an old duplicate): nobody follows it
cycle({"10.0.71.20": {"mac": LAMP}})
assert "lamp" not in MOVES and "lamp2" not in MOVES, MOVES
# a MAC the verdict calls lent: nobody follows it
st._last_mac["tablet"] = REPEATER.lower()
cycle({"10.0.71.21": {"mac": REPEATER}})
assert "tablet" not in MOVES, MOVES
# #97: a phone in a conflict (a tablet came back with the address it held) is still one device: its card follows it to its next address
macverdict.refresh({TABLET: "conflict", PHONE: "conflict", LAMP: "normal", REPEATER: "lender"})
cycle({"10.0.71.30": {"mac": PHONE}})
assert MOVES.get("phone") == "10.0.71.30", MOVES
print("ALL OK")
