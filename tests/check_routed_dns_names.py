# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""#120 (1.3, decision A): the devices behind the router that answer the ping get the name the configured DNS gives their address (a PTR
question to the resolver, never a packet to the device), also on a network that allows only presence.
- scan/ptr: the first label of the answer ("cam-garage" of "cam-garage.home.lan"); one question a day per address (a miss: one an hour);
  a slow, failing or empty answer is no name and never an error;
- the sweep asks only the addresses that answered, after the ping (the ping alone says who is there); the new device carries the DNS name;
  a name heard by mDNS wins over it;
- a card's automatic name can come from DNS (source "dns", below DHCP, above NetBIOS); a name chosen by hand is never touched.
Fake resolver and fake ping, temporary data folder, invented private addresses only.
    python tests/check_routed_dns_names.py"""
import asyncio
import os
import sys
import tempfile
import types

DATA = tempfile.mkdtemp()
os.environ["VEDETTA_DATA_DIR"] = DATA
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "vedetta"))
from app import netutil, newdevicewatch, routedwatch  # noqa: E402
from app.networks import registry  # noqa: E402
from app.recognition import naming  # noqa: E402
from app.scan import latency, mdns_listener, probe_names, ptr  # noqa: E402
from app.storage import network_store  # noqa: E402
from app.storage.history import history  # noqa: E402

DNS = {"10.0.60.2": "cam-garage.home.lan", "10.0.60.5": "printer-office.home.lan.", "10.0.60.6": "10.0.60.6"}
ASKED: list = []
SLOW = {"10.0.60.9"}


async def fake_resolve(ip):
    ASKED.append(ip)
    if ip in SLOW:
        await asyncio.sleep(10)
    if ip == "10.0.60.13":
        raise OSError("resolver down")
    return DNS.get(ip)


ptr.resolve = fake_resolve
ptr.TIMEOUT_S = 0.2

# 1) the module alone
assert ptr.host_label("cam-garage.home.lan") == "cam-garage" and ptr.host_label("printer-office.home.lan.") == "printer-office"
assert ptr.host_label("10.0.60.6") is None and ptr.host_label("") is None and ptr.host_label(None) is None
assert ptr.host_label("6.60.0.10.in-addr.arpa") is None
got = asyncio.run(ptr.lookup(["10.0.60.2", "10.0.60.9", "10.0.60.13", "10.0.60.4"], now=1000.0))
assert got == {"10.0.60.2": "cam-garage"}, got
assert ptr.name_of("10.0.60.2") == "cam-garage" and ptr.name_of("10.0.60.9") is None
ASKED.clear()
asyncio.run(ptr.lookup(["10.0.60.2", "10.0.60.4"], now=1000.0 + 1800))
assert ASKED == [], "a fresh answer, and a fresh miss, are not asked again"
asyncio.run(ptr.lookup(["10.0.60.2", "10.0.60.4"], now=1000.0 + ptr.MISS_TTL_S + 1))
assert ASKED == ["10.0.60.4"], ASKED
ASKED.clear()
asyncio.run(ptr.lookup(["10.0.60.2"], now=1000.0 + ptr.TTL_S + 1))
assert ASKED == ["10.0.60.2"], ASKED
ptr.forget()

# 2) the sweep of a network that allows only presence
registry.ROUTE_FILE = os.path.join(DATA, "no-route-file")
netutil.last_network = "10.0.50.0/24"
MAIN = registry.main_network("10.0.50.0/24")
network_store.add({"id": "iot", "cidr": "10.0.60.0/28", "via": ["routed"], "state": "confirmed", "touch": "presence"}, MAIN)
ANSWER = {"10.0.60.2", "10.0.60.3"}
PINGED: list = []


async def fake_icmp(ip, timeout):
    PINGED.append(ip)
    return 1.0 if ip in ANSWER else None


class FakeState:
    def __init__(self):
        self.alerts, self.lists = [], []

    def emit_alert(self, message, key, **params):
        self.alerts.append((message, key, params))

    def set_new_devices(self, devices):
        self.lists.append(devices)

    def paused_remaining(self):
        return None


latency.icmp_ms = fake_icmp
fake = routedwatch.state = FakeState()
newdevicewatch.settings.alerts_enabled = lambda: True
mdns_listener.by_ip["10.0.60.3"] = {"ip": "10.0.60.3", "name": "Kitchen speaker"}

ASKED.clear()
asyncio.run(routedwatch.sweep())
assert sorted(ASKED) == ["10.0.60.2", "10.0.60.3"], ("only who answered the ping is asked", ASKED)
rows = {r["ip"]: r for r in history.routed_rows("iot")}
assert rows["10.0.60.2"]["host"] == "cam-garage" and rows["10.0.60.3"]["host"] == "Kitchen speaker", rows
ANSWER.add("10.0.60.5")
ASKED.clear()
asyncio.run(routedwatch.sweep())
assert ASKED == ["10.0.60.5"], ("the others were asked today already", ASKED)
assert fake.alerts[-1][1] == "alert.new_device" and fake.alerts[-1][2].get("label") == "printer-office", fake.alerts
ANSWER.discard("10.0.60.2")
asyncio.run(routedwatch.sweep())
assert "10.0.60.2" not in {r["ip"] for r in history.routed_rows("iot") if r["last_seen"] == max(x["last_seen"] for x in history.routed_rows("iot"))}, \
    "the name never makes a device answer"

# 3) the automatic name of a card
f = types.SimpleNamespace(ip="10.0.60.2", dhcp_name=None, scan_info={})
cands = probe_names._name_candidates(f)
assert ("dns", "cam-garage") in cands, cands
assert naming.PRIORITY["dhcp"] > naming.PRIORITY["dns"] > naming.PRIORITY["netbios"], naming.PRIORITY
assert naming.pick([("dns", "cam-garage"), ("mdns", "Garage camera")]) == ("Garage camera", "mdns")
assert naming.pick([("dns", "cam-garage"), ("netbios", "CAMG")]) == ("cam-garage", "dns")

# 4) the Networks panel: a card of the network named by DNS turns its Name function on, "by the router's DNS"
from app.networks import panel  # noqa: E402
net = next(n for n in registry.scope_of("10.0.50.0/24").networks if n.id == "iot")


def name_cap(source):
    seen = panel.Seen(cards=(("c1", "10.0.60.2", source),), last={}, host={}, trackers=(), mdns=(), own_ip=None, iface=None, now=0.0)
    return panel.describe(net, seen, net.name, False, answers=True)["caps"]["name"]


assert name_cap("dns") == {"state": "on", "source": "router", "by": "router_dns"}, name_cap("dns")
assert name_cap(None)["state"] == "how", name_cap(None)
print("ALL OK")
