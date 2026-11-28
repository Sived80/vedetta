# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""A repeater that rewrites the MAC of its clients (discussion #70): a device that joins through it is seen with a locally administered MAC
that keeps the last three bytes of its own (the part the maker gives each board), e.g. 3C:71:BF:12:34:56 -> 02:0C:43:12:34:56; back on the
main access point it has its own MAC again. Both MACs are one device: maclayer.translations says {the MAC seen last: the other one}, so
  - the new-device watch does not alert the translated MAC of a known device (it inherits its state, like a rotated private MAC);
  - the card follows the device back and forth (cardlink.successors moves its link to the MAC seen last).
Never a translation when: two universal MACs share the tail (which one?), the DHCP names or fingerprints of the two differ, or the
locally administered MAC has a tail no known MAC has (a phone's random MAC). In-memory history, invented values.
    python tests/check_mac_translation.py"""
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "vedetta"))
from app import cardlink, maclayer  # noqa: E402
from app.maclayer import Observation  # noqa: E402
from app.storage import newdevices  # noqa: E402
from app.storage.history import History  # noqa: E402

NOW = float(int(time.time()))        # the watch asks with the real clock (step 6)
OWN, VIA = "3C:71:BF:12:34:56", "02:0C:43:12:34:56"          # a plug on the access point, the same plug through the repeater
PHONE = "DA:11:22:AB:CD:EF"                                   # a phone's random MAC: a tail no known MAC has
PLUG = {"hostname": "plug-kitchen", "prl": "1,3,28,6,42"}
failed = 0


def check(cond: bool, msg: str) -> None:
    global failed
    print(("ok: " if cond else "FAILED: ") + msg)
    if not cond:
        failed += 1


def seen_arp(h: History, mac: str, ip: str, start: float, end: float) -> None:
    t = start
    while t <= end:
        h.observe([Observation(ip, mac, "arp", t)])
        t += 60


def translations(h, **kw):
    fn = getattr(maclayer, "translations", None)
    return fn(h, NOW, **kw) if fn else None


DHCP = {OWN.lower(): dict(PLUG), VIA.lower(): dict(PLUG)}

# 1. the plug moved from the access point to the repeater: the MAC seen last (VIA) is the plug
h = History(Path(":memory:"))
seen_arp(h, OWN, "192.168.1.20", NOW - 3 * 3600, NOW - 3600)
seen_arp(h, VIA, "192.168.1.31", NOW - 3500, NOW)
check(translations(h, dhcp_seen=DHCP) == {VIA: OWN}, "through the repeater: the translated MAC is the plug: %s" % translations(h, dhcp_seen=DHCP))

# 2. back on the access point: now its own MAC is the one seen last
seen_arp(h, OWN, "192.168.1.20", NOW - 600 + 1, NOW + 1)
got = maclayer.translations(h, NOW + 2, dhcp_seen=DHCP) if hasattr(maclayer, "translations") else None
check(got == {OWN: VIA}, "back on the access point: its own MAC again: %s" % got)

# 3. heard this very cycle only (not in the layer yet): counts as seen now
h = History(Path(":memory:"))
seen_arp(h, OWN, "192.168.1.20", NOW - 3 * 3600, NOW - 3600)
check(translations(h, only={VIA}, dhcp_seen=DHCP) == {VIA: OWN}, "a translated MAC heard just now is the plug")

# 4. never a translation: different DHCP names, two universal MACs with the tail, a random MAC with a tail nobody has
other = dict(PLUG, hostname="printer-office")
check(translations(h, only={VIA}, dhcp_seen={OWN.lower(): dict(PLUG), VIA.lower(): other}) == {}, "two different DHCP names: two devices")
h2 = History(Path(":memory:"))
seen_arp(h2, OWN, "192.168.1.20", NOW - 3 * 3600, NOW - 3600)
seen_arp(h2, "A4:CF:12:12:34:56", "192.168.1.21", NOW - 3 * 3600, NOW - 3600)
check(translations(h2, only={VIA}, dhcp_seen={}) == {}, "two universal MACs with the same tail: not sure which, no translation")
check(translations(h, only={PHONE}, dhcp_seen={}) == {}, "a phone's random MAC is no translation")

# 5. the new-device watch: the translated MAC of a known plug is not a new device
hist = History(Path(tempfile.mkdtemp()) / "t.db")
obs = lambda *pairs: {m: {"ip": ip, "vendor": None, "hostname": None} for ip, m in pairs}      # noqa: E731
newdevices.evaluate(obs(("192.168.1.20", OWN)), set(), set(), hist=hist)                         # the starting point: the plug is known
fresh, current = newdevices.evaluate(obs(("192.168.1.31", VIA)), set(), set(), hist=hist,
                                     predecessor=lambda macs: {m: OWN for m in macs if m == VIA})
check(fresh == [] and current == [], "the plug through the repeater is not alerted as new: %s" % [f["mac"] for f in fresh])

# 6. the watch asks the translations too (newdevicewatch._successors_of)
from app import newdevicewatch  # noqa: E402
h = History(Path(":memory:"))
seen_arp(h, OWN, "192.168.1.20", NOW - 3 * 3600, NOW - 3600)
orig_hist, orig_seen = newdevicewatch.history, newdevicewatch.dhcp.seen
newdevicewatch.history = h
newdevicewatch.dhcp.seen = DHCP
try:
    got = newdevicewatch._successors_of({VIA})
finally:
    newdevicewatch.history, newdevicewatch.dhcp.seen = orig_hist, orig_seen
check(got == {VIA: OWN}, "the new-device watch knows the translated MAC: %s" % got)

# 7. the card follows: its link passes to the MAC seen last, and back
links = {"scan-1": {"device_id": "scan-1", "mac": OWN, "network": "192.168.1.0/24", "seq": 1, "state": "linked"}}
cards = [{"id": "scan-1", "seq": 1, "ip": "192.168.1.20"}]
moved = cardlink.successors(links, {VIA: OWN}, cards, NOW)
check(moved["links"]["scan-1"]["mac"] == VIA, "the card's link passes to the translated MAC")
back = cardlink.successors(moved["links"], {OWN: VIA}, cards, NOW + 60)
check(back["links"]["scan-1"]["mac"] == OWN, "and back to its own MAC")

print("FAILED: %d" % failed if failed else "ALL OK")
sys.exit(1 if failed else 0)
