# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""An answer that is only the router's MAC at another address of its own network (proxy ARP, RFC 1027: the router answers for a client it
reaches another way, e.g. a VPN client) says nothing of the device there: it must not make a card online (scan/presence.complete_with_arp, and so
the cycle's completion and the check before offline), nor give the card the router's MAC. A direct positive probe, the router itself, any other
reliable MAC (also in a double answer), the same MAC on a VLAN behind the router, a card that is only watched: as before.
Fixtures are invented (192.0.2.x, 198.51.100.x, 02:00:...); the ARP view, the arp-scan and the neighbour table are fakes: no packet.
    python tests/check_presence_router_proxy_answer.py"""
import asyncio
import os
import sys
import tempfile

os.environ.setdefault("VEDETTA_DATA_DIR", tempfile.mkdtemp())
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "vedetta"))
from app import netutil  # noqa: E402
from app.recognition import roles  # noqa: E402
from app.scan import presence, presence_confirm as C, scan_arp, touch_policy  # noqa: E402

GATEWAY, GW_MAC = "192.0.2.1", "02:00:00:00:00:01"
PROXIED = "192.0.2.50"                     # an address of the house the router answers for
REAL_MAC = "02:00:00:00:00:50"
OTHER_MAC = "02:00:00:00:00:51"
VLAN_IP = "198.51.100.20"
FAILED = []

roles._rt.roles = {"by_ip": {GATEWAY: {"gateway": "route"}}, "via": {}, "names": {}, "types": {}, "dhcp": [], "gateway_mac": GW_MAC}
netutil.last_network = "192.0.2.0/24"
netutil.last_own = None


def check(label, ok, got=None):
    print(("ok   " if ok else "FAIL ") + label + ("" if ok else f"  -> {got!r}"))
    if not ok:
        FAILED.append(label)


def card(**extra):
    return {"id": "x", "ip": PROXIED, "link": None, "last_mac": None, "links_of_others": frozenset(), **extra}


def host(mac, *also, ip=PROXIED):
    h = {"ip": ip, "mac": mac, "vendor": None}
    if also:
        h["also"] = list(also)
    return h


def arp_complete(result, device, answer, ip=PROXIED):
    async def view():
        return {ip: answer} if answer else {}
    return asyncio.run(presence.complete_with_arp(dict(result), device, ip, view()))


off, on = {"online": False}, {"online": True}

# the premise: the router's MAC at another address of its network is the router answering for somebody
check("premise: the router's MAC at another address is an answer of the router", roles.answered_by_router(PROXIED, GW_MAC))
check("premise: the router itself and its MAC on a VLAN are not", not roles.answered_by_router(GATEWAY, GW_MAC)
      and not roles.answered_by_router(VLAN_IP, GW_MAC))

# 1) the bug: the direct check found nobody, ARP shows only the router's MAC at the address -> not online, no MAC taken
for label, answer in (("upper case", host(GW_MAC)), ("lower case", host(GW_MAC.lower())), ("dashes", host(GW_MAC.replace(":", "-")))):
    out = arp_complete(off, card(), answer)
    check(f"only the router's MAC ({label}) does not make the card online", not out.get("online") and not out.get("mac"), out)
out = arp_complete(off, card(last_mac=REAL_MAC), host(GW_MAC))
check("a card that had a MAC of its own stays offline on the router's answer alone", not out.get("online") and not out.get("mac"), out)
out = arp_complete(off, card(), host(GW_MAC, GW_MAC.lower()))
check("a double answer that is the router twice is still only the router", not out.get("online"), out)

# 2) a direct positive probe stays online, and the router's MAC is not given to the card
out = arp_complete({"online": True, "latency_ms": 3}, card(), host(GW_MAC))
check("the card answered the probe itself: online, no MAC taken from the router's answer", out.get("online") and not out.get("mac")
      and out.get("latency_ms") == 3, out)

# 3) the router itself (the address of the gateway), also with its MAC unknown to the card: online with its MAC
out = arp_complete(off, card(ip=GATEWAY), host(GW_MAC, ip=GATEWAY), ip=GATEWAY)
check("the router at its own address is online with its MAC", out.get("online") and out.get("mac") == GW_MAC, out)

# 4) any other reliable MAC: online with it, also when the answer is doubled
out = arp_complete(off, card(), host(REAL_MAC))
check("a MAC that is not the router's makes the card online", out.get("online") and out.get("mac") == REAL_MAC, out)
out = arp_complete(off, card(), host(REAL_MAC, OTHER_MAC))
check("a double answer of two reliable MACs: online with the first", out.get("online") and out.get("mac") == REAL_MAC, out)
out = arp_complete(off, card(), host(GW_MAC, REAL_MAC))
check("the router first, a reliable MAC after it: online with the reliable one", out.get("online") and out.get("mac") == REAL_MAC, out)
out = arp_complete(off, card(), host(REAL_MAC, GW_MAC))
check("a reliable MAC first, the router after it: online with the reliable one", out.get("online") and out.get("mac") == REAL_MAC, out)
out = arp_complete(off, card(last_mac=REAL_MAC), host(OTHER_MAC, REAL_MAC))
check("a host with two interfaces keeps the MAC it had", out.get("online") and out.get("mac") == REAL_MAC, out)
out = arp_complete(off, card(link=REAL_MAC), host(REAL_MAC))
check("a linked card is online by its own MAC", out.get("online") and out.get("mac") == REAL_MAC, out)

# 5) LAN / VLAN: the same MAC behind the router (another network) is the router's twin there, not an answer of the router for a client
vlan_card = card(ip=VLAN_IP)
out = arp_complete(off, vlan_card, host(GW_MAC, ip=VLAN_IP), ip=VLAN_IP)
check("the router's MAC at an address of a VLAN is as before (online)", out.get("online") and out.get("mac") == GW_MAC, out)
netutil.last_network = None
out = arp_complete(off, card(), host(GW_MAC))
check("the network not known yet: the rule of before", out.get("online"), out)
netutil.last_network = "192.0.2.0/24"

# 6) the machine the app runs on answers by itself, whatever ARP says
netutil.last_own = PROXIED
out = arp_complete(off, card(), None)
check("this computer's own address stays online", out.get("online"), out)
netutil.last_own = None

# 7) no answer at all, and no ARP view: as before
check("nobody answers: offline", not arp_complete(off, card(), None).get("online"))
check("no ARP view: the result as it is", asyncio.run(presence.complete_with_arp(dict(off), card(), PROXIED, None)) == off)

# 8) a card that is only watched (paused network: nothing is asked, ARP alone says if it is there)
watched = card(**{touch_policy.OFF_LIMITS: True})
check("premise: the card may not be touched", not touch_policy.may_touch(watched))
check("watched card: the router's answer alone does not make it online", not arp_complete(off, watched, host(GW_MAC)).get("online"))
out = arp_complete(off, watched, host(REAL_MAC))
check("watched card: a reliable MAC makes it online", out.get("online") and out.get("mac") == REAL_MAC, out)


# 9) the whole completion of the cycle (presence.complete), on the main network
def whole(answer, device=None):
    async def view():
        return {PROXIED: answer} if answer else {}
    return asyncio.run(presence.complete(dict(off), device or card(), PROXIED, view()))


check("complete(): the router's answer alone leaves the card offline", not whole(host(GW_MAC)).get("online"))
check("complete(): a reliable MAC puts it online", whole(host(REAL_MAC)).get("online"))

# 10) the check before offline: direct arp-scan negative, the neighbour table shows only the router's MAC
ANSWER: dict = {}
NEIGH: list = []


async def fake_arp_scan(targets=None, timeout=None, interval_ms=None, dest_mac=None):
    return [h for ip, h in ANSWER.items() if ip in (targets or [])]


async def fake_neighbors(net=None):
    return list(NEIGH)

scan_arp.arp_scan, scan_arp.neighbors = fake_arp_scan, fake_neighbors


class State:
    def __init__(self, cards, misses):
        self.devices = {c["id"]: {"id": c["id"], "ip": c["ip"], "online": True} for c in cards}
        self._misses = misses

    @staticmethod
    def _miss_limit():
        return 3


def confirm(cards):
    st = State(cards, {c["id"]: 2 for c in cards})
    out = [dict(off) for _ in cards]
    asyncio.run(C.confirm_before_offline(st, cards, out))
    return out


NEIGH[:] = [host(GW_MAC)]
out = confirm([card(id="a", last_mac=REAL_MAC)])
check("before offline: the neighbour table with only the router's MAC does not hold the card online", not out[0]["online"], out)
NEIGH[:] = [host(GW_MAC)]
ANSWER[PROXIED] = host(GW_MAC)
out = confirm([card(id="b", last_mac=REAL_MAC)])
check("before offline: an arp-scan answer that is only the router's MAC does not hold it either", not out[0]["online"], out)
ANSWER.clear()
NEIGH[:] = [host(REAL_MAC)]
out = confirm([card(id="c", last_mac=REAL_MAC)])
check("before offline: the neighbour table with its own MAC keeps it online", out[0]["online"] and out[0]["mac"] == REAL_MAC, out)
NEIGH[:] = [host(GW_MAC, REAL_MAC)]
out = confirm([card(id="d", last_mac=REAL_MAC)])
check("before offline: a double answer with its own MAC after the router's keeps it online", out[0]["online"] and out[0]["mac"] == REAL_MAC, out)

if FAILED:
    print(f"\n{len(FAILED)} FAILED")
    sys.exit(1)
print("ALL OK")
