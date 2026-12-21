# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""A deep search of a device the app does not know as a camera yet takes the calm profile (no all-ports scan, no service detection) when the batch already holds
WS-Discovery evidence that this address is a NetworkVideoTransmitter, as for a card already known as a camera. No network: the batch is made up and the scan is a stub."""
import asyncio
import os
import sys
import tempfile
from types import SimpleNamespace

os.environ["VEDETTA_DATA_DIR"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "vedetta"))
from app.scan import flows, pipeline, rescan, touch_policy as tp  # noqa: E402

IP, OTHER = "10.0.0.7", "10.0.0.8"
STEPS = list(flows.STEP_IDS)
RISKY = {s.id for s in flows.STEPS if s.risk == "risky"}
CALM = [s for s in STEPS if s not in RISKY]
CAMERA = {"types": ["NetworkVideoTransmitter"]}
assert RISKY and CALM != STEPS


def device(**extra) -> dict:
    return {"id": "d1", "ip": IP, "adapter": "generic", "port": 80, "scan_info": {"ports": [{"label": "80 · http", "confirmed": True}]}, **extra}


ran: list = []


async def stub_run_deep(ip, batch, slow):
    ran.append((ip, list(batch.steps), slow))
    return {}


pipeline.run_deep = stub_run_deep
rescan.devices_config = SimpleNamespace(update_scan_info=lambda *a, **k: None)   # an empty result writes only the «deep search was done» mark


def steps_of(card: dict, wsd: dict | None) -> list:
    del ran[:]
    batch = pipeline.Batch(steps=list(STEPS), wsd_info=wsd if wsd is not None else {})
    asyncio.run(rescan.rescan_device(card, batch))
    assert len(ran) == 1, ran
    return ran[0][1]


# the card carries no camera clue: by itself it is a normal device
assert tp.touch_level(device()) == tp.NORMAL
assert steps_of(device(), {}) == STEPS, "no evidence: the profile as it is"
# the batch says this address is a camera: calm, as the card of a known camera
assert steps_of(device(), {IP: CAMERA}) == CALM
assert steps_of(device(), {IP: {"types": ["Device", "NetworkVideoTransmitter"]}}) == CALM
known = device(type="camera")
assert tp.touch_level(known) == tp.CALM and steps_of(known, {}) == CALM and steps_of(known, {IP: CAMERA}) == CALM
# evidence of another address, or a WS-Discovery answer that is not a camera, changes nothing
assert steps_of(device(), {OTHER: CAMERA}) == STEPS
assert steps_of(device(), {IP: {"types": ["Device", "Printer"]}}) == STEPS
assert steps_of(device(), {IP: {"types": []}}) == STEPS and steps_of(device(), {IP: {}}) == STEPS
# the slow flag still goes through, and a card that is only watched is still not asked at all
del ran[:]
asyncio.run(rescan.rescan_device(device(scan_info={"slow_scan": True, "ports": []}), pipeline.Batch(steps=list(STEPS), wsd_info={IP: CAMERA})))
assert ran and ran[0][1] == CALM and ran[0][2] is True, ran
del ran[:]
assert asyncio.run(rescan.rescan_device(device(no_touch="on"), pipeline.Batch(steps=list(STEPS), wsd_info={IP: CAMERA}))) == {} and not ran
# the batch the caller made is not changed (it is shared by the devices of one search)
shared = pipeline.Batch(steps=list(STEPS), wsd_info={IP: CAMERA})
del ran[:]
asyncio.run(rescan.rescan_device(device(), shared))
assert shared.steps == STEPS

# the path that adds a device (associative profile): its default steps hold no risky one, but a profile set by hand may, and then the same evidence calms it
assert not RISKY & set(flows.DEFAULT_FLOWS[flows.ASSOCIATIVE])
seen: list = []


async def stub_scan_host(ip, batch, slow=False):
    seen.append(list(batch.steps))
    return {"ip": ip, "mac": None, "hostname": None, "ports": [], "adapter": None, "adapter_extra": {}}


pipeline.scan_host = stub_scan_host


def added_steps(wsd: dict) -> list:
    del seen[:]
    asyncio.run(pipeline.run_associative(IP, None, pipeline.Batch(steps=list(STEPS), wsd_info=wsd)))
    return seen[0]


assert added_steps({}) == STEPS and added_steps({OTHER: CAMERA}) == STEPS
assert added_steps({IP: CAMERA}) == CALM
print("ALL OK")
