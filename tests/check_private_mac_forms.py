# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""The U/L bit of a MAC is read from its FIRST octet whatever the writing: colons, dashes, or twelve digits with no separator.
Before, twelve digits were read as one number (the bit of the last octet), and the DHCP copy did not split on dashes at all.
Made-up addresses only."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "vedetta"))
from app.recognition import vendor_lookup  # noqa: E402
from app.scan import dhcp  # noqa: E402

GLOBAL = ("02", "00")      # last octet with and without the bit 0x02: a global address stays global
for check in (vendor_lookup.is_private_mac, dhcp.is_private_mac):
    for last in GLOBAL:
        for mac in (f"90:BF:D9:00:00:{last}", f"90-BF-D9-00-00-{last}", f"90BFD90000{last}", f"90bfd90000{last}"):
            assert check(mac) is False, (check.__module__, mac)
    for mac in ("DA:A1:19:00:00:01", "DA-A1-19-00-00-01", "DAA119000001", "2:0:0:0:0:1"):
        assert check(mac) is True, (check.__module__, mac)
    for bad in (None, "", "not a mac", 42):
        assert check(bad) is False, (check.__module__, bad)

# the brand of the preview follows: the same address gives the same answer in every writing
assert vendor_lookup.lookup_registrant("90BFD9000002") == vendor_lookup.lookup_registrant("90:BF:D9:00:00:02")
print("ok private mac forms")
