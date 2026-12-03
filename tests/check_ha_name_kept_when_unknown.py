# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""A name taken from Home Assistant is stale only when Home Assistant says so: its registry was read and either no longer has the device
or has it with no usable name (#36). When the registry says nothing (the "Home Assistant data" function is off, or it was never read),
the name is kept: before, every name from HA was then called stale and the next check replaced it for good with whatever the network
announced (an interface name, a bare brand). All values are invented.
    python tests/check_ha_name_kept_when_unknown.py"""
import os
import sys
import tempfile

os.environ.setdefault("VEDETTA_DATA_DIR", tempfile.mkdtemp())
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "vedetta"))
from app.ha import ha_registry  # noqa: E402
from app.scan import probe  # noqa: E402
from app.scan.probe_names import NameState  # noqa: E402
from app.scan.probe_record import Facts  # noqa: E402

IP, MAC = "10.0.0.72", "00:1E:C2:00:00:72"


def facts(ha_card=None) -> Facts:
    device = {"id": "scan-10-0-0-72", "ip": IP, "name": "Kitchen plug", "name_source": "ha"}
    return Facts(device=device, ip=IP, port=80, result={"online": True}, mac=MAC, extra={}, scan_info={"mdns_name": "Plug"},
                 scanned_ports=[], identity_mac=MAC, dhcp_name="wlan0", dhcp_class=None, ha_card=ha_card, key=None)


def name_after(f: Facts):
    placeholder, ha_stale = probe._stale_name(f, "Kitchen plug")
    names = NameState("Kitchen plug", placeholder, ha_stale)
    probe.choose_automatic_name(f, names)
    probe.prefer_home_assistant_name(f, names)
    return ha_stale, names.base_name, names.auto_name


# the function is off: Home Assistant says nothing, the name stays and nothing is saved
ha_registry.active = lambda: True
ha_registry._state["at"] = 0.0
assert name_after(facts()) == (False, "Kitchen plug", None), "registry never read: nothing is known"
ha_registry.active = lambda: False
ha_registry._state["at"] = 1_800_000_000.0
assert name_after(facts()) == (False, "Kitchen plug", None), "function off: nothing is known"

# the registry was read and the device is not in it any more: stale, as before
ha_registry.active = lambda: True
stale, name, auto = name_after(facts())
assert stale and name != "Kitchen plug", (stale, name, auto)
# the registry has the device with no usable name (#36): stale, as before
assert probe._stale_name(facts({"name": "", "name_by_user": False, "entry_titles": []}), "Kitchen plug")[1]
# the registry still gives the name: not stale
assert not probe._stale_name(facts({"name": "Kitchen plug", "name_by_user": True}), "Kitchen plug")[1]
print("ALL OK")
