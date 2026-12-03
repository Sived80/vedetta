# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""A card without a usable link never follows a MAC that is the usable link of another card (#97). After a restart, before the first judgement,
a card takes whoever answers at its address: with addresses handed around, a card can get the MAC of another device as its last MAC. When that
device's own card is linked to the MAC, the first card must not follow it: before, it went online with that MAC and pushed the linked card away
(the takeover of #97 again), or, when the MAC answered at the first card's address, both stayed put and the linked card never followed its MAC.
All values are invented.
    python tests/check_presence_follow_link_of_other.py"""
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
M = "00:1B:63:00:71:02"
tmp = Path(tempfile.mkdtemp())
devices_config.DEVICES_PATH = tmp / "devices.yaml"
netutil.last_network = NET
macverdict.refresh({M: "normal"})
MOVES: dict = {}


async def fake_probe(config, arp_task):
    res = await presence.complete_with_arp({"online": False}, config, config["ip"], arp_task)
    return {"id": config["id"], **res}


async def no_latency(targets):
    return {}


probe.probe_device = fake_probe
latency.measure_many = no_latency


def run(table):
    """The card "stale" (no link, last MAC M) and the card "dev" linked to M; one cycle with this ARP table: the state."""
    devices_config.DEVICES_PATH.write_text(yaml.safe_dump({"devices": [{"id": "stale", "ip": "10.0.71.11", "seq": 1, "name": "Old card"},
                                                                       {"id": "dev", "ip": "10.0.71.12", "seq": 2, "name": "Device"}]}), encoding="utf-8")
    t0 = time.time()
    linkview.refresh({"dev": {"device_id": "dev", "seq": 2, "network": "main", "mac": M.lower(), "state": "linked", "reason": None, "source": "rule",
                              "ip": "10.0.71.12", "since": t0 - 9999, "changed": t0 - 9999}}, judged_at=t0 - 60)
    st = state_mod.DeviceState()
    st._last_mac = {"stale": M.lower()}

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
    st._miss_limit = lambda: 1
    st._record_presence = lambda *a: None
    st._shadow = lambda *a: None
    asyncio.run(st.poll_once())
    return st


# the linked device answers at its own address: it is its card's, the other card stays offline and nothing moves
st = run({"10.0.71.12": {"mac": M}})
assert st.devices["dev"].get("online") and st.devices["dev"].get("mac", "").lower() == M.lower(), "the linked card has its device"
assert not st.devices["stale"].get("online"), "the card without a link does not take a MAC linked to another card"
assert MOVES == {}, ("nothing moves", MOVES)

# the linked device answers at the other card's address: the linked card follows it, the other card stays offline
st = run({"10.0.71.11": {"mac": M}})
assert not st.devices["stale"].get("online"), "the card without a link is not online with another card's MAC"
assert MOVES == {"dev": "10.0.71.11"}, ("the linked card follows its MAC", MOVES)
print("ALL OK")
