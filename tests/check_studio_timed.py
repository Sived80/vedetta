# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""The Studio's block record (studio_events.timed): it only listens.
  - the job's result comes back unchanged, and its exception is raised unchanged;
  - a question to one device: "answered" with the measured ms, or "timeout" with no ms when found() is false or the job fails;
  - a question to the whole network: "found"/"none" with the addresses that answered;
  - a found() that fails costs only the detail;
  - Studio off: nothing recorded, the job still runs;
  - the places that talk to devices go through it (RTSP, local API, web, WS-Discovery, SNMP, UPnP, mDNS names)."""
import asyncio
import os
import sys

ROOT = os.path.join(os.path.dirname(__file__), "..", "vedetta")
sys.path.insert(0, ROOT)
from app import studio_events  # noqa: E402

failed = 0


def check(cond, msg):
    global failed
    print(("ok: " if cond else "FAILED: ") + msg)
    if not cond:
        failed += 1


switch = {"on": True}
studio_events.use_setting(lambda: switch["on"])


async def value(v):
    await asyncio.sleep(0.01)
    return v


async def broken():
    await asyncio.sleep(0.01)
    raise OSError("unreachable")


studio_events.clear()
out = asyncio.run(studio_events.timed("rtsp", "rtsp", "10.1.2.3", value({"server": "x"})))
ev = studio_events.since(0)
check(out == {"server": "x"}, "the result comes back unchanged")
check(len(ev) == 1 and ev[0]["result"] == "answered" and ev[0]["ms"] and ev[0]["ms"] > 0 and ev[0]["end"] >= ev[0]["ts"],
      "one device that answers: answered, with the measured ms")

studio_events.clear()
asyncio.run(studio_events.timed("rtsp", "rtsp", "10.1.2.3", value({})))
ev = studio_events.since(0)
check(len(ev) == 1 and ev[0]["result"] == "timeout" and ev[0]["ms"] is None, "an empty answer: no answer, no ms")

studio_events.clear()
raised = None
try:
    asyncio.run(studio_events.timed("api", "http", "10.1.2.4", broken()))
except OSError as exc:
    raised = exc
ev = studio_events.since(0)
check(isinstance(raised, OSError) and str(raised) == "unreachable", "the job's exception is raised unchanged")
check(len(ev) == 1 and ev[0]["result"] == "timeout", "a failing job is recorded as no answer")

studio_events.clear()
asyncio.run(studio_events.timed("onvif", "ws-discovery", "", value({"10.0.0.5": {}, "10.0.0.6": {}}), ips_of=lambda r: list(r)))
ev = studio_events.since(0)
check(len(ev) == 1 and ev[0]["result"] == "found" and ev[0]["ips"] == ["10.0.0.5", "10.0.0.6"] and ev[0]["ip"] == "",
      "a question to the whole network: found, with who answered")

studio_events.clear()
out = asyncio.run(studio_events.timed("web", "http", "10.1.2.5", value(None), found=lambda _: 1 / 0))
ev = studio_events.since(0)
check(out is None and len(ev) == 1 and ev[0]["result"] == "timeout", "a failing found() costs only the detail")

switch["on"] = False
studio_events._cache["at"] = 0.0
studio_events.clear()
out = asyncio.run(studio_events.timed("rtsp", "rtsp", "10.1.2.3", value(7)))
check(out == 7 and studio_events.since(0) == [], "Studio off: nothing recorded, the job still runs")

SITES = {"scan/pipeline_probes.py": ['timed("rtsp"', 'timed("api"', 'timed("web"'], "scan/pipeline_plan.py": ['timed("onvif"'],
         "scan/router_arp.py": ['timed("snmp", "arp"', 'timed("snmp", "own"'], "scan/internet.py": ['timed("upnp"'],
         "scan/scan_mdns.py": ['timed("mdns", "ptr"'], "routes/device_routes.py": ['note("wol"']}
for path, marks in SITES.items():
    with open(os.path.join(ROOT, "app", path), encoding="utf-8") as f:
        text = f.read()
    check(all(m in text for m in marks), path + ": goes through the Studio record")

print("FAILED: %d" % failed if failed else "ALL OK")
sys.exit(1 if failed else 0)
