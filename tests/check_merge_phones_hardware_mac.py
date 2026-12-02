# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""Two cards of the same name are one phone only when what tells their MACs apart is privacy: a phone that rotates its private MAC. Two different
burnt-in (global) MACs are two devices, whatever their names say (#97: a tablet and a phone that swapped addresses, a bike computer that got the
address of a phone): the merge would delete the card of one of them, and a card shared with Home Assistant would follow the other device.
All values are invented."""
import asyncio
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "vedetta"))
from app import identity_upkeep  # noqa: E402
from app import state as state_mod  # noqa: E402
from app.storage import devices_config  # noqa: E402
from app.storage.history import History  # noqa: E402

now = time.time()
hour = 3600
configs = []


def fake_remove(device_id):
    before = len(configs)
    configs[:] = [c for c in configs if c["id"] != device_id]
    return len(configs) != before


def fake_update_ip(device_id, new_ip):
    c = next(c for c in configs if c["id"] == device_id)
    old, c["ip"] = c["ip"], new_ip
    return old


devices_config.load_devices = lambda: [dict(c) for c in configs]
devices_config.remove_device = fake_remove
devices_config.update_ip = fake_update_ip
devices_config.update_scan_info = lambda i, s: True


def run(old_mac, new_mac, name="Pixel di Prova"):
    """An old card offline with old_mac (its last MAC), a new card online with new_mac, the same name, never online together: the ids left."""
    h = History(Path(tempfile.mkdtemp()) / "t.db")
    state_mod.history = identity_upkeep.history = h
    configs.clear()
    s = state_mod.DeviceState()
    s.emit_alert = lambda msg, key, **p: None
    s.trigger = lambda force=False, reason="": None
    s.devices = {}
    for did, ip, mac, online, spans in (("old", "10.9.8.20", old_mac, False, [(30, 2)]), ("new", "10.9.8.21", new_mac, True, [])):
        configs.append({"id": did, "ip": ip, "name": name, "scan_info": {}})
        s.devices[did] = {"id": did, "ip": ip, "name": name, "online": online, "is_mobile": True, "mac": mac if online else None}
        if mac:
            s._last_mac[did] = mac
        for a, b in spans:
            h.record_presence(did, ip, mac, True, now - a * hour)
            h.record_presence(did, ip, mac, False, now - b * hour)
        if online:
            h.record_presence(did, ip, mac, True, now - 0.2 * hour)
    asyncio.run(s.merge_duplicate_phones())
    return set(s.devices)


# the phone that rotates its private MAC: still merged
assert run("9a:11:22:33:44:01", "5e:11:22:33:44:02") == {"old"}, "two private MACs: one phone, merged"
# the same MAC behind both cards: one device, merged
assert run("00:1b:63:00:00:01", "00:1b:63:00:00:01") == {"old"}, "the same MAC: one device, merged"
# MACs not known (an old card without history): as before
assert run(None, None) == {"old"}, "no MAC known: the rule of before"
# what is not a device's MAC (all zeros, multicast, unreadable) says nothing of identity: the rule of before
assert run("9a:11:22:33:44:01", "00:00:00:00:00:00") == {"old"} and run("01:00:5e:00:00:01", "9a:11:22:33:44:01") == {"old"}, "not a device MAC"

# #97: a bike computer (burnt-in MAC) that got the address and then the name of a phone with a private MAC: two devices
assert run("ca:11:22:33:44:03", "00:1c:b3:00:00:04", "Bici di Prova") == {"old", "new"}, "a private MAC and a burnt-in one: two devices"
# #97: a tablet and a phone of one maker, both with burnt-in MACs: two devices
assert run("00:1b:63:00:00:05", "00:1b:63:00:00:06", "Tablet di Prova") == {"old", "new"}, "two burnt-in MACs: two devices"
# a burnt-in MAC on the old card, a private one on the new: also two (nothing says the old one was ever a private MAC of the same phone)
assert run("00:1b:63:00:00:07", "9a:11:22:33:44:08") == {"old", "new"}, "a burnt-in MAC and a private one: two devices"
print("ALL OK")
