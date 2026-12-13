# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""A device heard on the network that answers no ARP (#125: an iPad and a MacBook asked DHCP and announced Bonjour from their address for hours,
and never answered an ARP request, so they were never listed and a card made for them would always be offline). What this proves, on one real
DeviceState whose network is faked (invented values only):
  - "heard" = an address a MAC asked by DHCP within DHCP_BIND_S, whose last sign of life (a DHCP request of that MAC, or a Bonjour announcement at
    that address) is at most HOLD_S old;
  - such a device is listed among the new devices (with heard_only, the page says it does not answer ARP); a DHCP request alone, a Bonjour
    announcement alone, or an address someone answers ARP at, is not;
  - a card that never had a MAC and is heard stays online, held ("heard"), present in the history, and says so in one line; it goes offline when
    the signs stop for longer than HOLD_S;
  - a card that has a MAC (it answered ARP before) is never held this way: the usual rule decides, as before.
No packet leaves."""
import asyncio
import os
import sys
import tempfile
import time
from pathlib import Path

import yaml

os.environ["VEDETTA_DATA_DIR"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "vedetta"))
from app import netutil, state as state_mod  # noqa: E402
from app.ha import ha_data  # noqa: E402
from app.scan import dhcp, latency, mdns_listener, presence, probe  # noqa: E402
from app.storage import devices_config, newdevices  # noqa: E402
from app.networks import registry as _routes  # noqa: E402
_routes.ROUTE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "no-route-file")

try:
    from app import heard_hold  # noqa: E402
except ImportError:          # before the change: the module does not exist, every check below must still run (and fail)
    heard_hold = None

failed = 0


def check(cond, msg):
    global failed
    print(("ok: " if cond else "FAILED: ") + msg)
    failed += 0 if cond else 1


NET = "192.0.2.0/24"
M_TABLET, M_PRINTER, M_OTHER = "3e:5a:10:22:7b:01", "a4:cf:12:00:40:02", "a4:cf:12:00:40:03"
TABLET_IP, PRINTER_IP = "192.0.2.40", "192.0.2.41"
tmp = Path(tempfile.mkdtemp())
devices_config.DEVICES_PATH = tmp / "devices.yaml"
CARDS = [{"id": "tablet", "ip": TABLET_IP, "seq": 1, "name": "Tablet"}, {"id": "printer", "ip": PRINTER_IP, "seq": 2, "name": "Printer"}]
devices_config.DEVICES_PATH.write_text(yaml.safe_dump({"devices": CARDS}), encoding="utf-8")
netutil.last_network = NET


async def fake_net():
    netutil.last_network, netutil.last_own = NET, "192.0.2.1"
    return NET, "192.0.2.1"


netutil.get_local_network = fake_net
ANSWERS: dict = {}        # address -> MAC that answers ARP in this cycle


async def fake_probe(config, arp_task):
    res = await presence.complete_with_arp({"online": False}, config, config["ip"], arp_task)
    known = M_PRINTER if config["id"] == "printer" else None          # the printer answered once: its MAC is known; the tablet never did
    return {"id": config["id"], **res, "is_mobile": config["id"] == "tablet", "mac_known": known, "extra": {}}


async def no_latency(targets):
    return {}


st = state_mod.DeviceState()
RECORDED: list = []


async def arp(max_age):
    t = time.time()
    st._view.mem = {ip: (t + 0.001, {"mac": m}) for ip, m in ANSWERS.items()}
    return {ip: {"mac": m} for ip, m in ANSWERS.items()}


async def nothing(*a):
    return None

probe.probe_device = fake_probe
latency.measure_many = no_latency
st._arp_by_ip = arp
st._save_latency = nothing
st._miss_limit = lambda: 1
st._record_presence = lambda result, online, ts: RECORDED.append((result["id"], online))
st._shadow = lambda *a: None

HOLD = getattr(heard_hold, "HOLD_S", 1200)
BIND = getattr(heard_hold, "DHCP_BIND_S", 86400)


def heard(dhcp_age=None, mdns_age=None, mac=M_TABLET, ip=TABLET_IP):
    """The network as Vedetta's listeners left it: a DHCP request of `mac` for `ip` `dhcp_age` seconds ago, a Bonjour announcement at `ip`."""
    now = time.time()
    dhcp.seen.clear()
    mdns_listener.by_ip.clear()
    mdns_listener.by_mac.clear()
    if dhcp_age is not None:
        dhcp.seen[mac] = {"hostname": "Tablet-7b01", "ip": ip, "ip_from": "requested", "seen": int(now - dhcp_age), "ip_ts": int(now - dhcp_age)}
    if mdns_age is not None:
        mdns_listener.by_ip[ip] = {"name": "Tablet-7b01", "ip": ip, "services": ["_companion-link._tcp"], "seen": now - mdns_age}


def cycle(answers=None):
    ANSWERS.clear()
    ANSWERS.update(answers or {})
    RECORDED.clear()
    asyncio.run(st.poll_once())


def tablet():
    return st.devices["tablet"]


def sightings(answers=None):
    return heard_hold.sightings(answers or {}) if heard_hold else {}


# --- the list of new devices
heard(dhcp_age=60, mdns_age=30)
seen = sightings()
check(M_TABLET.upper() in seen and seen[M_TABLET.upper()]["ip"] == TABLET_IP, "DHCP + Bonjour at the address, no ARP: heard (%r)" % seen)
heard(dhcp_age=60)
check(not sightings(), "a DHCP request alone is not enough to be listed")
heard(mdns_age=30)
check(not sightings(), "a Bonjour announcement alone is not enough to be listed")
heard(dhcp_age=60, mdns_age=30)
check(not sightings({TABLET_IP: {"mac": M_OTHER}}), "an address someone answers ARP at: the answer is the truth, nothing heard")
heard(dhcp_age=HOLD + 60, mdns_age=HOLD + 60)
check(not sightings(), "signs older than the hold: not heard any more")
heard(dhcp_age=BIND + 60, mdns_age=30)
check(not sightings(), "an address asked by DHCP longer ago than DHCP_BIND_S: Bonjour alone does not bring it back")

if hasattr(newdevices, "note_heard"):
    newdevices.note_heard({M_TABLET.upper()})
row = {"mac": M_TABLET.upper(), "ip": TABLET_IP, "status": "new", "vendor": None, "hostname": "Tablet-7b01", "first_seen": time.time()}
newdevices.history.known_set(row["mac"], row["first_seen"], row["ip"], None, row["hostname"], "new")
listed = [r for r in newdevices.list_new() if r["mac"] == M_TABLET.upper()]
check(listed and listed[0].get("heard_only") is True, "the list of new devices says it answers no ARP: %r" % listed)

# --- the card
heard(dhcp_age=60, mdns_age=30)
cycle()
check(tablet()["online"], "a card that never had a MAC, heard now: online")
check(tablet().get("presence_held") == "heard", "held because heard: %r" % tablet().get("presence_held"))
check(("tablet", True) in RECORDED and ("tablet", False) not in RECORDED, "present in the history, no drop: %r" % RECORDED)
attr = [a for a in ha_data.compact_device(tablet())["attrs"] if a["key"] == "presence_held"]
check(len(attr) == 1 and attr[0]["value"] and attr[0]["value"] != "extra.presence_held_heard", "the card tells it in one line: %r" % attr)
check(not st.devices["printer"]["online"], "the printer (silent) is offline")

heard(dhcp_age=2 * 3600 if 2 * 3600 < BIND else BIND // 2, mdns_age=60)
cycle()
check(tablet()["online"] and tablet().get("presence_held") == "heard", "Bonjour keeps it while the address is still its DHCP address")

heard(dhcp_age=HOLD + 120, mdns_age=HOLD + 60)
cycle()
check(not tablet()["online"] and ("tablet", False) in RECORDED, "no sign for longer than the hold: offline")

heard(dhcp_age=60, mdns_age=30, ip=PRINTER_IP, mac=M_OTHER)
cycle()
check(not st.devices["printer"]["online"] and not st.devices["printer"].get("presence_held"),
      "a card with a MAC is never held this way, even when its address is heard")

heard(dhcp_age=60, mdns_age=30)
cycle({TABLET_IP: M_TABLET})
check(tablet()["online"] and not tablet().get("presence_held"), "it answers ARP at last: online by itself, not held")

print("FAILED: %d" % failed if failed else "ALL OK")
sys.exit(1 if failed else 0)
