# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""Everything Vedetta asks on the network reaches the Studio's record, not only the deep search (the Studio must show every event):
  1) the question every device gets at every cycle (its adapter): one "check" block, answered or not; the ping adapter is not counted twice;
  2) an nmap script that only starts nmap on 127.0.0.1 (SSDP, IGMP, DHCP search) is a question to the whole network, not to 127.0.0.1;
  3) SSDP: the search Vedetta sends, and the reading of each device's description;
  4) mDNS: the search Vedetta sends, with the devices that answered;
  5) the DNS question of the network roles.
Made-up addresses only; nothing leaves this machine (the network calls are replaced).
    python tests/check_studio_coverage.py"""
import asyncio
import os
import sys
import tempfile

os.environ.setdefault("VEDETTA_DATA_DIR", tempfile.mkdtemp())
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "vedetta"))
import httpx  # noqa: E402

from app import studio_events  # noqa: E402
from app.recognition import roles  # noqa: E402
from app.scan import discovery, latency, presence, probe, scan_mdns, scan_nmap  # noqa: E402
from app.scan.adapters import ADAPTERS  # noqa: E402

failed = 0


def check(cond, msg):
    global failed
    print(("ok: " if cond else "FAILED: ") + msg)
    failed += 0 if cond else 1


studio_events.use_setting(lambda: True)


def kinds():
    return [(e["kind"], e["proto"], e["ip"], e["result"]) for e in studio_events.since(0)]


# 1) the question of every cycle
async def answers(ip, port=80):
    return {"online": True, "mac": None}


async def silent(ip, port=80):
    return {"online": False, "mac": None}


async def no_arp(result, device, ip, arp_task, early=None):
    return result

presence.complete = no_arp
presence.start_ping = lambda device, ip: None
ADAPTERS["generic"] = answers
studio_events.clear()
asyncio.run(probe._probe_device_gather({"ip": "10.40.0.5", "port": 80, "adapter": "generic"}, None))
check(kinds() == [("check", "tcp", "10.40.0.5", "answered")], "the check of every cycle is recorded: %s" % kinds())
ADAPTERS["generic"] = silent
studio_events.clear()
asyncio.run(probe._probe_device_gather({"ip": "10.40.0.6", "port": 80, "adapter": "generic"}, None))
check(kinds() == [("check", "tcp", "10.40.0.6", "timeout")], "a device that does not answer: no answer: %s" % kinds())


async def fake_echo(ip, timeout):
    return 1.5

latency._PING = True
latency._icmp_ms = fake_echo
studio_events.clear()
asyncio.run(probe._probe_device_gather({"ip": "10.41.0.7", "port": 80, "adapter": "ping"}, None))
check([k[0] for k in kinds()] == ["ping"], "the ping adapter: its echo once, not a second check: %s" % kinds())

# 2) nmap on 127.0.0.1 = the whole network
target = getattr(scan_nmap, "_studio_target", lambda t: t)
check(target("127.0.0.1") == "" and target("10.40.0.5") == "10.40.0.5" and target("10.40.0.0/24") == "",
      "an nmap script started on 127.0.0.1 is a question to the whole network")


# 3) SSDP
class Found:
    found = {"10.40.0.8": {"http://10.40.0.8:1400/desc.xml"}}


async def fake_collect(factory, payload, dest, own_ip, timeout, label):
    return Found()

DESC = b"<root><device><deviceType>urn:schemas-upnp-org:device:ZonePlayer:1</deviceType><friendlyName>Kitchen</friendlyName></device></root>"
discovery._collect = fake_collect
studio_events.clear()
asyncio.run(discovery.ssdp_devices(http_transport=httpx.MockTransport(lambda req: httpx.Response(200, content=DESC))))
got = kinds()
check(("ssdp", "search", "", "found") in got, "the SSDP search Vedetta sends: %s" % got)
check(("web", "upnp", "10.40.0.8", "answered") in got, "the reading of the description: %s" % got)


# 4) mDNS
async def fake_browse(found):
    found.append(("_http._tcp.local.", "Plug", "10.40.0.9", ""))
    found.append(("_hap._tcp.local.", "Plug", "10.40.0.9", ""))
    return False

scan_mdns._browse_into = fake_browse
scan_mdns.mdns_listener.remember_scan = lambda found: None
studio_events.clear()
asyncio.run(scan_mdns.mdns_scan())
ev = studio_events.since(0)
check(len(ev) == 1 and ev[0]["kind"] == "mdns" and ev[0]["proto"] == "dns-sd" and ev[0]["ip"] == "" and ev[0].get("ips") == ["10.40.0.9"],
      "the mDNS search, with who answered: %s" % ev)


# 5) DNS of the roles
async def dns_ok(ip, timeout):
    return True

roles._answers_dns = dns_ok
studio_events.clear()
asyncio.run(roles.answers_dns("10.40.0.1"))
check(kinds() == [("dns", "dns", "10.40.0.1", "answered")], "the DNS question of the roles: %s" % kinds())

print("FAILED: %d" % failed if failed else "ALL OK")
sys.exit(1 if failed else 0)
