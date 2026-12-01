# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""A host with two interfaces on one network (cable and Wi-Fi, two addresses): Linux answers ARP for every address of the host on every interface
("ARP flux"), so each address gets two answers, and which one comes first changes from sweep to sweep. Both MACs answer at two addresses, so the
single MAC layer calls them multi_address and the card has no usable link: before this check the card took the first answer every cycle and its MAC
changed every half minute (a real export: over a thousand changes of the MAC in one day). The card keeps the MAC it had when that MAC is among the
answers, and takes the first answer only when its MAC is not there (or it never had one).
    python tests/check_presence_two_interfaces.py"""
import asyncio
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "vedetta"))
from app.scan.presence import complete_with_arp  # noqa: E402

WIRED, WIFI, OTHER = "AA:BB:CC:00:00:01", "AA:BB:CD:00:00:02", "AA:BB:CE:00:00:03"


def view(arp: dict):
    async def task():
        return arp
    return task()


def mac_of(card: dict, arp: dict) -> str | None:
    return asyncio.run(complete_with_arp({"online": False}, card, "192.168.77.31", view(arp))).get("mac")


card = {"id": "scan-192-168-77-31", "ip": "192.168.77.31", "link": None, "last_mac": WIFI.lower()}

# 1) the first answer changes from sweep to sweep: the card keeps the MAC it had, in either order
assert mac_of(card, {"192.168.77.31": {"mac": WIFI, "also": [WIRED]}}).upper() == WIFI
assert mac_of(card, {"192.168.77.31": {"mac": WIRED, "also": [WIFI]}}).upper() == WIFI, "the card must keep its MAC when it is the second answer"

# 2) its MAC is not among the answers: the first answer, as before
assert mac_of(card, {"192.168.77.31": {"mac": OTHER, "also": [WIRED]}}) == OTHER
assert mac_of(card, {"192.168.77.31": {"mac": OTHER}}) == OTHER

# 3) a card that never had a MAC takes the first answer
assert mac_of({**card, "last_mac": None}, {"192.168.77.31": {"mac": WIRED, "also": [WIFI]}}) == WIRED

print("presence with two interfaces: ok")
