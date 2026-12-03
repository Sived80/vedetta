# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""Two cards of the same name with private MACs are one phone only when nothing says they are two kinds of device (#97, a home with a phone, a
tablet and a laptop of one person, all with rotating private MACs): when both cards know their group, or their type inside it, and these differ,
they stay two cards. A wrong merge deletes a card and its history; a merge not done leaves only an offline card. All values are invented."""
import asyncio
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "vedetta"))
from app import identity_upkeep  # noqa: E402
from app.ha import ha_data  # noqa: E402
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


KINDS = {}
ha_data.config_map = lambda: {}
ha_data.effective_type = lambda d, cfg=None: KINDS.get(d["id"], ("generic", None))[0]
ha_data.effective_kind = lambda d, cfg=None, group=None: KINDS.get(d["id"], ("generic", None))[1]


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



def kinds(old, new):
    KINDS.clear()
    KINDS.update({"old": old, "new": new})
    return run("9a:11:22:33:44:01", "5e:11:22:33:44:02")


assert kinds(("phone", "smartphone"), ("phone", "tablet")) == {"old", "new"}, "a smartphone and a tablet of one name: two devices"
assert kinds(("phone", "smartphone"), ("pc", "laptop")) == {"old", "new"}, "a phone and a laptop of one name: two devices"
assert kinds(("phone", None), ("pc", None)) == {"old", "new"}, "two groups, no type known: two devices"
# what does not contradict keeps the merge: the same type, or one card that does not know it yet (a new card knows little)
assert kinds(("phone", "smartphone"), ("phone", "smartphone")) == {"old"}, "the same type: one phone"
assert kinds(("phone", "smartphone"), ("generic", None)) == {"old"}, "the new card does not know its type yet: one phone"
assert kinds(("phone", "tablet"), ("phone", None)) == {"old"}, "the same group, one type unknown: one phone"
print("ALL OK")
