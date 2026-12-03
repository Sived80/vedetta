# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""The name of a network interface is not the name of a device: some devices send "wlan0" or "eth0" as their DHCP host name, and a card took
it as its name (#100: a name from Home Assistant became "wlan0"). The kernel names of Linux and BSD interfaces (eth0, wlan0, en0, enp3s0,
wlp2s0, br0, lo, br-lan) are default names like "Android": any other name wins, and alone they leave the card to brand and type.
    python tests/check_interface_name_not_a_name.py"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "vedetta"))
from app.recognition import naming  # noqa: E402

for name in ("wlan0", "WLAN1", "eth0", "eth1", "en0", "eno1", "ens18", "enp3s0", "wlp2s0", "wwan0", "usb0", "br0", "br-lan", "bond0", "lo",
             "wlo1", "end0", "enp0s31f6", "enx00e04c680a1b", "wlx7cdd90a1b2c3"):
    assert naming.is_placeholder(name), name
for name in ("Kitchen plug", "Ethan", "Lorenzo", "Brother", "Enzo", "eth", "Wlan Kitchen", "Living room TV", "en", "lounge", "Brlan"):
    assert not naming.is_placeholder(name), name
# a placeholder yields: a name heard from the device itself wins over the interface name
assert naming.pick([("dhcp", "wlan0"), ("mdns", "Kitchen plug")])[0] == "Kitchen plug"
assert naming.pick([("mdns", "Kitchen plug"), ("dhcp", "wlan0")])[0] == "Kitchen plug"
print("ALL OK")
