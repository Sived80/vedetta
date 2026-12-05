# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""A phone or a tablet that comes and goes on a rhythm (power saving: it answers for a few minutes, then is silent for a few minutes, again and again) is not
told offline and back every few minutes. After it has come back RETURNS_TO_LEARN times from a short silence, a silence as long as the ones it showed is held
online; a longer one is a real absence and goes offline, dated at the instant it was last seen, as always. A device with no such rhythm keeps the tolerance
of the settings, and so does a FIXED device on the same rhythm: a plug that keeps restarting is a fault the doctor must see (H05, lansim S16).
Cycles of 30 s on a made-up clock; the addresses and the MAC are made up."""
import asyncio
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "vedetta"))
from app import state as state_mod  # noqa: E402
from app import netutil, state_support  # noqa: E402
from app.scan import presence_confirm  # noqa: E402
from app.storage import devices_config  # noqa: E402
from app.storage.history import History  # noqa: E402

failed = []


def check(label, got, want):
    if got != want:
        failed.append("%s: got %r, expected %r" % (label, got, want))


tmp = Path(tempfile.mkdtemp())
H = History(tmp / "vedetta.db")
state_mod.history = H
devices_config.update_auto_name = lambda *a, **k: None
CLOCK = [1_000_000.0]
state_mod.time.time = lambda: CLOCK[0]
INTERVAL = 30


def fresh():
    st = state_mod.DeviceState()
    st._miss_limit = lambda: 3
    st._shadow = lambda *a: None
    return st


IPS = {"phone": 5, "tv": 6, "plug": 7}


def result(device_id, online):
    return {"id": device_id, "ip": "10.0.0.%d" % IPS[device_id], "online": online, "mac": "3e:00:00:00:0c:01" if device_id == "phone" else "3c:00:00:00:0c:%02d" % IPS[device_id],
            "name": device_id, "extra": {}, "is_mobile": device_id == "phone"}


def rows(device_id):
    return [(bool(o), ts) for o, ts in H._db.execute("select online, ts from presence_events where device_id=? order by id", (device_id,)).fetchall()]


async def drain(st):
    while st._bg:
        await asyncio.gather(*list(st._bg))


async def run(st, device_id, answering, seconds):
    """`seconds` of cycles, the device answering or not; returns whether the card was online at each cycle."""
    seen = []
    for _ in range(int(seconds // INTERVAL)):
        CLOCK[0] += INTERVAL
        config = {"id": device_id, "ip": result(device_id, True)["ip"], "name": device_id}
        st._apply(config, result(device_id, answering), {device_id: config})
        await drain(st)
        seen.append(st.devices[device_id]["online"])
    return seen


async def scenario():
    st = fresh()
    await run(st, "phone", True, 60)
    for _ in range(state_support.RETURNS_TO_LEARN):
        await run(st, "phone", False, 360)
        await run(st, "phone", True, 150)
    learned = len(rows("phone"))
    check("while it learns, each silence is an absence and a return", learned, 1 + 2 * state_support.RETURNS_TO_LEARN)
    online = []
    for _ in range(6):
        online += await run(st, "phone", False, 360)
        online += await run(st, "phone", True, 150)
    check("once learned, a silence like the ones it showed leaves no event", len(rows("phone")), learned)
    check("and the card stays online through it", all(online), True)
    netutil.last_network = "10.0.0.0/24"
    st._misses["phone"] = 2
    presence_confirm.time.time = lambda: st._last_seen["phone"] + 60
    check("a device held through its silence is not asked once more by ARP", presence_confirm._about_to_drop(st, {"id": "phone", "ip": "10.0.0.5"}, {"online": False}), False)
    presence_confirm.time.time = lambda: st._last_seen["phone"] + state_support.HOLD_MAX_S + 1
    check("past its silence it is, as before", presence_confirm._about_to_drop(st, {"id": "phone", "ip": "10.0.0.5"}, {"online": False}), True)
    state_mod.time.time = lambda: CLOCK[0]       # one time module for all: the made-up clock back for the rest
    st._misses["phone"] = 0
    last_answer = CLOCK[0]
    gone = await run(st, "phone", False, state_support.HOLD_MAX_S + 300)
    check("a longer silence is a real absence: offline in the end", gone[-1], False)
    check("one offline event, dated at the instant it last answered", rows("phone")[-1], (False, last_answer))
    check("never held longer than HOLD_MAX_S", sum(gone) * INTERVAL <= state_support.HOLD_MAX_S, True)

    steady = fresh()
    await run(steady, "tv", True, 600)
    left = await run(steady, "tv", False, 300)
    check("a device with no rhythm goes offline after the misses of the settings, as before", left[:4], [True, True, False, False])

    # a fixed device on the same rhythm is a fault the doctor must see (a plug that restarts, H05; lansim S16): never held
    plug = fresh()
    await run(plug, "plug", True, 60)
    for _ in range(state_support.RETURNS_TO_LEARN + 3):
        await run(plug, "plug", False, 360)
        await run(plug, "plug", True, 150)
    check("a fixed device with the same rhythm leaves every absence and return", len(rows("plug")), 1 + 2 * (state_support.RETURNS_TO_LEARN + 3))

    long_gaps = fresh()
    await run(long_gaps, "phone", True, 60)
    for _ in range(state_support.RETURNS_TO_LEARN + 2):
        await run(long_gaps, "phone", False, state_support.HOLD_MAX_S + 120)
        await run(long_gaps, "phone", True, 150)
    left = await run(long_gaps, "phone", False, 300)
    check("returns from silences longer than HOLD_MAX_S teach nothing", left[:4], [True, True, False, False])


asyncio.new_event_loop().run_until_complete(scenario())
if failed:
    print("FAILED:\n  " + "\n  ".join(failed))
    sys.exit(1)
print("OK: a device that comes and goes on a rhythm is held online through its usual silences")
