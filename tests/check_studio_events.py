# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""The Studio's record (studio_events.py): only true events, with the times the probe measured, and nothing at all while the Studio is off.
  - a ping that is answered: one event, sent before its answer, with the measured ms and "answered";
  - a ping without answer (and no ARP answer either): one event with "timeout" and no ms;
  - the probe returns the same value with the Studio on or off (the record only listens);
  - Studio off: no event, whatever the probes do;
  - the route gives the events newer than an id, and says whether the record runs;
  - a nmap run has a code for what it does (one block, never fake packets)."""
import asyncio
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "vedetta"))
from app import studio_events  # noqa: E402
from app.routes import studio_routes  # noqa: E402
from app.scan import latency, scan_nmap  # noqa: E402

failed = 0


def check(cond, msg):
    global failed
    print(("ok: " if cond else "FAILED: ") + msg)
    if not cond:
        failed += 1


switch = {"on": True}
studio_events.use_setting(lambda: switch["on"])


async def answered(ip, timeout):
    await asyncio.sleep(0.01)
    return 3.2


async def silent(ip, timeout=1.0):
    await asyncio.sleep(0.01)
    return None


latency._PING = "/bin/ping"
studio_events.clear()
before = time.time()
latency._icmp_ms, latency._arp_ms = answered, silent
got = asyncio.run(latency.measure("10.9.8.7"))
evs = studio_events.since(0)
check(got == 3.2 and len(evs) == 1, "an answered ping: one event (%s)" % evs)
e = evs[0] if evs else {}
check(e.get("kind") == "ping" and e.get("proto") == "icmp" and e.get("ip") == "10.9.8.7" and e.get("result") == "answered" and e.get("ms") == 3.2,
      "kind, protocol, address, result and the measured ms")
check(before - 0.01 <= e.get("ts", 0) < e.get("end", 0) <= time.time() + 0.01, "sent before its answer, both real times")

latency._icmp_ms = silent
got = asyncio.run(latency.measure("10.9.8.6"))
e = studio_events.since(evs[-1]["id"] if evs else 0)
check(got is None and len(e) == 1 and e[0]["result"] == "timeout" and e[0]["ms"] is None, "no answer: one event, timeout, no ms (%s)" % e)

switch["on"] = False
studio_events._cache["at"] = 0.0
latency._icmp_ms = answered
n = len(studio_events.since(0))
got_off = asyncio.run(latency.measure("10.9.8.7"))
check(got_off == got_off and got_off == 3.2 and len(studio_events.since(0)) == n, "Studio off: the probe answers the same, nothing is recorded")
check(asyncio.run(latency.icmp_ms("10.9.8.7", 1.0)) == 3.2 and len(studio_events.since(0)) == n, "the ping adapter too")

switch["on"] = True
studio_events._cache["at"] = 0.0
out = asyncio.run(studio_routes.api_studio_events(after=0))
check(out["on"] is True and [x["ip"] for x in out["events"]] == ["10.9.8.7", "10.9.8.6"], "the route: the events in order, and the record is on")
check(asyncio.run(studio_routes.api_studio_events(after=out["events"][-1]["id"]))["events"] == [], "after the last id: nothing")

check(scan_nmap._nmap_code(["-sV", "-p", "80", "10.0.0.1"]) == "services" and scan_nmap._nmap_code(["-p-", "10.0.0.1"]) == "ports"
      and scan_nmap._nmap_code(["--script", "ssl-cert,ssh-hostkey", "10.0.0.1"]) == "tls", "a nmap run has a code for what it does")

studio_events.clear()
studio_events._events.extend({"id": i, "ts": time.time() - studio_events.MAX_AGE_S - 10, "end": 0} for i in range(1, 4))
check(studio_events.since(0) == [], "events older than a day are dropped")

print("FAILED: %d" % failed if failed else "ALL OK")
sys.exit(1 if failed else 0)
