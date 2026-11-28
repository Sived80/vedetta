# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""The DNS-SD browsing (scan/mdns_browsing.py) has a ceiling on what the network can make it do: anyone on the segment can announce, so a device
that announces thousands of service types or instances, or the same instance over and over, must not grow the browsers and the readings in flight
without end (code review of 1.1.0, point 2). With the numbers of a real home nothing changes: every type is browsed and every instance read.
  1) at most MAX_TYPES service types are browsed; reaching the ceiling is logged once;
  2) an instance already being read is not read again until its reading ends (then it can be read again);
  3) at most MAX_READING readings are in flight at once; over the ceiling the announcement is skipped (the next one tries again), logged once;
  4) a home with 40 types and 150 instances (above the largest seen in the shared exports) is read in full.
    python tests/check_mdns_caps.py"""
import asyncio
import logging
import os
import sys
import types

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "vedetta"))
from app.scan import mdns_browsing  # noqa: E402
from app.scan.mdns_browsing import Browsing  # noqa: E402

failed = 0


def check(cond, msg):
    global failed
    print(("ok: " if cond else "FAILED: ") + msg)
    if not cond:
        failed += 1


class Logs(logging.Handler):
    def __init__(self):
        super().__init__()
        self.lines = []

    def emit(self, record):
        self.lines.append(record.getMessage())


made: list = []
gate = None          # the readings wait on it: they stay "in flight" until it is set


class FakeBrowser:
    def __init__(self, zc, stype, handlers=None):
        made.append(stype)


class FakeInfo:
    def __init__(self, stype, name):
        self.name, self.properties = name, {}

    async def async_request(self, zc, timeout):
        await gate.wait()
        return True

    def parsed_addresses(self, v4):
        return ["192.0.2.%d" % (hash(self.name) % 250 + 1)]


def browsing(found):
    zc = mdns_browsing._Zeroconf(azc=types.SimpleNamespace(zeroconf=object()), browser=FakeBrowser, info=FakeInfo, v4=None, removed="removed")
    return Browsing(zc, found.append, 3000, None)


def announce_type(b, name):
    b.on_type(zeroconf=None, service_type="_services._dns-sd._udp.local.", name=name, state_change="added")


def announce(b, stype, name, change="added"):
    b.on_instance(zeroconf=None, service_type=stype, name=name, state_change=change)


async def main():
    global gate
    logs = Logs()
    mdns_browsing.logger.addHandler(logs)
    max_types = getattr(mdns_browsing, "MAX_TYPES", None)
    max_reading = getattr(mdns_browsing, "MAX_READING", None)
    check(isinstance(max_types, int) and isinstance(max_reading, int), "the ceilings are named: MAX_TYPES=%s, MAX_READING=%s" % (max_types, max_reading))
    max_types, max_reading = max_types or 10**9, max_reading or 10**9

    # 1) thousands of service types
    gate, found = asyncio.Event(), []
    made.clear()
    b = browsing(found)
    for i in range(5000):
        announce_type(b, "_t%d._tcp.local." % i)
    check(len(made) <= 256 and len(made) == min(5000, max_types), "5000 announced types -> %d browsers (ceiling %s)" % (len(made), max_types))
    check(len(b.types) == len(made), "the types kept are the ones browsed: %d" % len(b.types))
    check(len(logs.lines) == 1, "the ceiling of the types is logged once: %r" % logs.lines[-3:])

    # 2) the same instance over and over
    logs.lines.clear()
    for _ in range(1000):
        announce(b, "_http._tcp.local.", "same._http._tcp.local.")
    await asyncio.sleep(0)
    check(len(b.tasks) == 1, "the same instance announced 1000 times -> %d reading(s) in flight" % len(b.tasks))
    gate.set()
    await asyncio.sleep(0.05)
    check(len(b.tasks) == 0 and len(found) == 1, "its reading ends once: %d in flight, %d found" % (len(b.tasks), len(found)))
    gate.clear()
    announce(b, "_http._tcp.local.", "same._http._tcp.local.")
    await asyncio.sleep(0)
    check(len(b.tasks) == 1, "after the end the same instance can be read again: %d in flight" % len(b.tasks))
    gate.set()
    await asyncio.sleep(0.05)

    # 3) thousands of different instances
    gate = asyncio.Event()
    logs.lines.clear()
    for i in range(5000):
        announce(b, "_http._tcp.local.", "dev%d._http._tcp.local." % i)
    await asyncio.sleep(0)
    check(len(b.tasks) <= 512 and len(b.tasks) == min(5000, max_reading), "5000 different instances -> %d readings in flight (ceiling %s)" % (len(b.tasks), max_reading))
    check(len(logs.lines) == 1, "the ceiling of the readings is logged once: %r" % logs.lines[-3:])
    gate.set()
    await asyncio.sleep(0.1)
    check(len(b.tasks) == 0, "once they end, nothing is left in flight: %d" % len(b.tasks))
    announce(b, "_http._tcp.local.", "dev4999._http._tcp.local.")
    await asyncio.sleep(0)
    check(len(b.tasks) == 1, "a skipped instance is read at its next announcement")
    await asyncio.sleep(0.05)
    announce(b, "_http._tcp.local.", "gone._http._tcp.local.", change="removed")
    check(len(b.tasks) == 0, "a removed instance starts no reading")
    await b.close()

    # 4) a real home, above the largest export (40 types, 62 mDNS cards): everything browsed and read
    gate, found = asyncio.Event(), []
    made.clear()
    logs.lines.clear()
    home = browsing(found)
    for i in range(40):
        announce_type(home, "_s%d._tcp.local." % i)
    for i in range(150):
        announce(home, "_s%d._tcp.local." % (i % 40), "dev%d._s%d._tcp.local." % (i, i % 40))
    await asyncio.sleep(0)
    check(len(made) == 40 and len(home.tasks) == 150, "a home: 40 types browsed, 150 readings: %d / %d" % (len(made), len(home.tasks)))
    gate.set()
    await asyncio.sleep(0.1)
    check(len(found) == 150 and not logs.lines, "a home: all 150 instances read, nothing logged: %d, %r" % (len(found), logs.lines))
    await home.close()


asyncio.run(main())
print("ALL OK" if not failed else "FAILED: %d" % failed)
sys.exit(1 if failed else 0)
