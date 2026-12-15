# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""Asked straight at its MAC (#125): a laptop in Wi-Fi power saving sleeps through the broadcast ARP of the sweeps but answers a request sent
to its own MAC. So the check before offline (scan/presence_confirm.py) also asks a card about to drop straight at the MAC it knows (the
broadcast stays), and an offline card with a known MAC (its link, its last MAC, else the last MAC that answered ARP at its address) is looked
for the same way, at most once every RECHECK_S. Only an answer counts: a device really gone stays offline. Not a device that sleeps on
battery (#122), never behind the router, never another card's MAC, at most MAX_PER_CYCLE a cycle. arp-scan and the neighbour table are
fakes: no packet. Invented values only (192.0.2.x, 02:00:...)."""
import asyncio
import os
import sys
import tempfile
import time

os.environ.setdefault("VEDETTA_DATA_DIR", tempfile.mkdtemp())
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "vedetta"))
from app import maclayer, netutil  # noqa: E402
from app.scan import presence_confirm as C, scan_arp  # noqa: E402
from app.storage.history import history  # noqa: E402

netutil.last_network = "192.0.2.0/24"
FAILED = []
calls = []
DOZING: dict = {}          # ip -> MAC that answers only a request sent straight to it
AWAKE: dict = {}           # ip -> MAC that answers a broadcast too


def check(label, ok, got=None):
    print(("ok   " if ok else "FAIL ") + label + ("" if ok else f"  -> {got!r}"))
    if not ok:
        FAILED.append(label)


async def fake_arp_scan(targets=None, timeout=None, interval_ms=None, dest_mac=None):
    calls.append((list(targets or []), dest_mac))
    out = []
    for ip in targets or []:
        mac = AWAKE.get(ip) or (DOZING.get(ip) if dest_mac and DOZING.get(ip) == dest_mac.lower() else None)
        if mac and (dest_mac is None or dest_mac.lower() == mac):
            out.append({"ip": ip, "mac": mac.upper(), "vendor": None})
    return out


async def no_neighbours(net=None):
    return []

real_arp_scan = scan_arp.arp_scan
scan_arp.arp_scan, scan_arp.neighbors = fake_arp_scan, no_neighbours


class State:
    def __init__(self, seen, misses=None):
        self.devices = seen
        self._misses = misses or {}

    @staticmethod
    def _miss_limit():
        return 3


def card(i, ip, link=None, last_mac=None, others=()):
    return {"id": i, "ip": ip, "link": link, "last_mac": last_mac, "links_of_others": frozenset(others)}


def run(cards, seen, misses=None):
    calls.clear()
    results = [{"online": False} for _ in cards]
    asyncio.run(C.confirm_before_offline(State(seen, misses), cards, results))
    return results


def direct_to(mac):
    return [c for c in calls if c[1] == mac]


LAPTOP_IP, LAPTOP_MAC = "192.0.2.40", "02:00:00:00:00:40"

# 1) online, about to drop, dozing: it answers only straight at its MAC -> stays online, with that MAC
DOZING[LAPTOP_IP] = LAPTOP_MAC
out = run([card("laptop", LAPTOP_IP, link=LAPTOP_MAC)], {"laptop": {"online": True}}, {"laptop": 2})
check("about to drop, dozing: asked straight at its MAC, stays online", out[0].get("online") is True, (out, calls))
check("about to drop, dozing: the MAC is the one that answered", (out[0].get("mac") or "").lower() == LAPTOP_MAC, out)
check("about to drop: the broadcast is still asked, as before", any(c == ([LAPTOP_IP], None) for c in calls), calls)

# 2) a card that never went online and has no MAC of its own: the last MAC that answered ARP at its address
C._looked_for.clear()
NEW_IP, NEW_MAC = "192.0.2.41", "02:00:00:00:00:41"
history.observe([maclayer.Observation(NEW_IP, NEW_MAC.upper(), "arp", time.time() - 3600)])
DOZING[NEW_IP] = NEW_MAC
out = run([card("new", NEW_IP)], {"new": {"online": False}})
check("offline, never online: looked for at the MAC that answered at its address", direct_to(NEW_MAC.upper()) or direct_to(NEW_MAC), calls)
check("offline, never online, dozing: found online", out[0].get("online") is True, out)

# 3) looked for at most once every RECHECK_S
out = run([card("new", NEW_IP)], {"new": {"online": False}})
check("looked for again right after: not asked", calls == [], calls)
C._looked_for["new"] -= C.RECHECK_S
run([card("new", NEW_IP)], {"new": {"online": False}})
check("after RECHECK_S: asked again", len(calls) == 1, calls)

# 4) really gone: nothing answers, it stays offline
C._looked_for.clear()
GONE_IP, GONE_MAC = "192.0.2.42", "02:00:00:00:00:42"
out = run([card("gone", GONE_IP, link=GONE_MAC)], {"gone": {"online": False}})
check("switched off: asked at its MAC, stays offline", direct_to(GONE_MAC) and out[0].get("online") is False, (out, calls))
out = run([card("gone2", GONE_IP, link=GONE_MAC)], {"gone2": {"online": True}}, {"gone2": 2})
check("switched off, about to drop: goes offline", out[0].get("online") is False, out)

# 5) the MAC that answered at the address is another card's link: not asked at it
C._looked_for.clear()
OTHER_IP, OTHER_MAC = "192.0.2.43", "02:00:00:00:00:43"
history.observe([maclayer.Observation(OTHER_IP, OTHER_MAC.upper(), "arp", time.time() - 60)])
DOZING[OTHER_IP] = OTHER_MAC
out = run([card("o", OTHER_IP, others=[OTHER_MAC])], {"o": {"online": False}})
check("another card's MAC: not asked at it", calls == [] and out[0].get("online") is False, (out, calls))

# 6) a device that sleeps on battery (#122): never asked straight at its MAC, and not looked for while offline
C._looked_for.clear()
SENSOR_IP, SENSOR_MAC = "192.0.2.44", "02:00:00:00:00:44"
DOZING[SENSOR_IP] = SENSOR_MAC
out = run([card("s", SENSOR_IP, link=SENSOR_MAC)], {"s": {"online": False, "battery": "yes"}})
check("battery, offline: not looked for", calls == [], calls)
out = run([card("s", SENSOR_IP, link=SENSOR_MAC)], {"s": {"online": True, "battery": "yes"}}, {"s": 2})
check("battery, about to drop: only the broadcast, as before", calls == [([SENSOR_IP], None)], calls)
out = run([card("p", "192.0.2.45", link="02:00:00:00:00:45")], {"p": {"online": False, "battery": "yes", "is_mobile": True}})
check("a phone on battery is still looked for", direct_to("02:00:00:00:00:45"), calls)

# 7) behind the router ARP does not reach: never asked
C._looked_for.clear()
run([card("r", "10.9.0.5", link="02:00:00:00:00:46")], {"r": {"online": False}})
check("behind the router: not asked", calls == [], calls)

# 8) bounded: at most MAX_PER_CYCLE cards a cycle
C._looked_for.clear()
many = [card("m%d" % n, "192.0.2.%d" % (100 + n), link="02:00:00:00:01:%02x" % n) for n in range(C.MAX_PER_CYCLE + 10)]
run(many, {c["id"]: {"online": False} for c in many})
check("many offline: at most MAX_PER_CYCLE asked", len(calls) == C.MAX_PER_CYCLE, len(calls))
run(many, {c["id"]: {"online": False} for c in many})
check("the next cycle asks the others", len(calls) == 10, len(calls))

# 9) arp-scan: --destaddr with the MAC; anything but a device MAC is refused before a process starts
started = []


class Proc:
    returncode = 0

    async def communicate(self, data=None):
        return b"", b""


async def fake_exec(*args, **kw):
    started.append(args)
    return Proc()

real_exec = asyncio.create_subprocess_exec
scan_arp.asyncio.create_subprocess_exec = fake_exec
scan_arp.registry.main_interface = lambda: "eth0"
asyncio.run(real_arp_scan([LAPTOP_IP], timeout=1, dest_mac="02-00-00-00-00-40"))
check("arp-scan: --destaddr with the MAC", "--destaddr=02:00:00:00:00:40" in started[-1], started)
for bad in ("ff:ff:ff:ff:ff:ff", "01:00:5e:00:00:01", "00:00:00:00:00:00", "--help", "02:00:00:00:00:40 -x"):
    try:
        asyncio.run(real_arp_scan([LAPTOP_IP], timeout=1, dest_mac=bad))
        check("arp-scan: %r refused" % bad, False, started[-1])
    except ValueError:
        check("arp-scan: %r refused" % bad, True)
try:
    asyncio.run(real_arp_scan(None, timeout=1, dest_mac=LAPTOP_MAC))
    check("arp-scan: a direct request needs targets", False)
except ValueError:
    check("arp-scan: a direct request needs targets", True)
check("arp-scan: no process for a refused request", len(started) == 1, started)
scan_arp.asyncio.create_subprocess_exec = real_exec

if FAILED:
    sys.exit(f"{len(FAILED)} FAILED")
print("ALL OK")
