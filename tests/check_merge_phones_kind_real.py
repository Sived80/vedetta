# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""The kind rule of the phone merge with the real reading of the kinds (ha_data), not stand-ins: two mobile cards of one name with private MACs
are two devices when the user said what one of them is (a laptop) and it is not what the other is; with nothing chosen and nothing that tells
them apart, they stay one phone. Mobile cards are mostly in the "phone" group whatever they are, so in real data the rule speaks mostly
through a type chosen by hand. The real file of the cards, in the temporary data folder. All values are invented.
    python tests/check_merge_phones_kind_real.py"""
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
NAME = "Dispositivo di Prova"


def merge_once(new_choice: dict) -> set:
    """The two cards of one name, one check of the merge: the cards left."""
    devices_config.CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    devices_config._save({"devices": [
        {"id": "old", "ip": "10.9.8.40", "name": NAME, "scan_info": {}},
        {"id": "new", "ip": "10.9.8.41", "name": NAME, "scan_info": {}, **new_choice},
    ]})
    h = History(Path(tempfile.mkdtemp()) / "t.db")
    state_mod.history = identity_upkeep.history = h
    s = state_mod.DeviceState()
    s.emit_alert = lambda msg, key, **p: None
    s.trigger = lambda force=False, reason="": None
    s.devices = {}
    for did, ip, mac, online, spans in (("old", "10.9.8.40", "9a:11:22:33:44:41", False, [(30, 2)]), ("new", "10.9.8.41", "5e:11:22:33:44:42", True, [])):
        s.devices[did] = {"id": did, "ip": ip, "name": NAME, "online": online, "is_mobile": True, "mac": mac if online else None}
        s._last_mac[did] = mac
        for a, b in spans:
            h.record_presence(did, ip, mac, True, now - a * hour)
            h.record_presence(did, ip, mac, False, now - b * hour)
        if online:
            h.record_presence(did, ip, mac, True, now - 0.2 * hour)
    asyncio.run(s.merge_duplicate_phones())
    return {c["id"] for c in devices_config.load_devices()}


assert merge_once({}) == {"old"}, "nothing tells them apart: one phone, merged"
assert merge_once({"type_user": "pc"}) == {"old", "new"}, "the user said the new card is a computer: two devices, nothing merged"
print("ALL OK")
