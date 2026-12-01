# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""The router answers for a client it reaches another way (proxy ARP, RFC 1027): a VPN client given an address of the house network answers ARP
with the router's MAC. That address is not the router: before this check it scored "router of the house" (10 points) and took the router's brand
from the MAC prefix, so a VPN client showed up as a second router (a real export). The router's MAC still makes a twin of the router on ANOTHER
network (a VLAN behind it, check_gateway_twin.py).
    python tests/check_gateway_proxy_arp.py"""
import os
import sys
import tempfile

os.environ["VEDETTA_DATA_DIR"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "vedetta"))
from app import netutil  # noqa: E402
from app.recognition import roles  # noqa: E402
from app.ha import ha_type_evidence as T  # noqa: E402
from app.scan import probe  # noqa: E402

GW_MAC = "02:5A:11:11:22:33"
roles._rt.roles = {"by_ip": {"192.168.77.1": {"gateway": "route", "dns": "dns"}}, "via": {}, "names": {}, "types": {}, "dhcp": [],
                   "gateway_mac": GW_MAC}
netutil.last_network = "192.168.77.0/24"

# 1) the router itself, and its twin on a VLAN: as before
assert roles.is_gateway("192.168.77.1", GW_MAC) and roles.is_gateway("192.168.77.1", None)
assert roles.is_gateway("192.168.20.1", GW_MAC)
assert not roles.answered_by_router("192.168.20.1", GW_MAC) and not roles.answered_by_router("192.168.77.1", GW_MAC)

# 2) another address of the router's own network with the router's MAC: a client the router answers for, not the router
assert roles.answered_by_router("192.168.77.66", GW_MAC.lower())
assert not roles.is_gateway("192.168.77.66", GW_MAC), "an address the router answers for is not the router"
vpn = {"ip": "192.168.77.66", "mac": GW_MAC, "name": "192.168.77.66", "extra": {}}
assert not any(e["family"] == "gateway" for e in T.type_evidence(vpn, "generic", None))

# 3) the MAC says nothing of that device: no brand, no DHCP and no Home Assistant entry looked up with it
assert probe._identity_mac(GW_MAC, {}, "192.168.77.66") is None
assert probe._identity_mac(None, {"last_mac": GW_MAC}, "192.168.77.66") is None
assert probe._identity_mac(GW_MAC, {}, "192.168.77.1") == GW_MAC
assert probe._identity_mac("02:5A:11:11:22:99", {}, "192.168.77.66") == "02:5A:11:11:22:99"

# 4) the network unknown (before the first reading): the rule of before
netutil.last_network = None
assert not roles.answered_by_router("192.168.77.66", GW_MAC) and roles.is_gateway("192.168.77.66", GW_MAC)
print("ALL OK")
