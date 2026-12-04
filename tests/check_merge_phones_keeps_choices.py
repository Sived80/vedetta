# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""Two cards of one phone merged: the card that stays takes the choices made by hand on the card that goes, where it has none of its own (shared
with Home Assistant, the bell, flagged, brand, type, family, kind, mobile). Before, they went with the deleted card: a phone shared with Home Assistant
on its new card left Home Assistant at the merge, and its bell stopped telling. A choice the kept card already has stays. The history moves too.
The real file of the cards, in the temporary data folder. All values are invented."""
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
NAME = "Telefono di Prova"


def merge_once():
    """The two cards of one phone, one check of the merge: the state."""
    devices_config.CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    devices_config._save({"devices": [
        {"id": "old", "ip": "10.9.8.30", "name": NAME, "brand_user": "Marca Vecchia", "watch": "1", "scan_info": {}},
        {"id": "new", "ip": "10.9.8.31", "name": NAME, "brand_user": "Marca Nuova", "ha_share": "1", "focus": "1", "focus_note": "da guardare",
         "mobile": True, "kind_user": "aircon", "scan_info": {}},
    ]})
    h = History(Path(tempfile.mkdtemp()) / "t.db")
    state_mod.history = identity_upkeep.history = h
    s = state_mod.DeviceState()
    s.emit_alert = lambda msg, key, **p: None
    s.trigger = lambda force=False, reason="": None
    s.devices = {}
    for did, ip, mac, online, spans in (("old", "10.9.8.30", "9a:11:22:33:44:31", False, [(30, 2)]), ("new", "10.9.8.31", "5e:11:22:33:44:32", True, [])):
        s.devices[did] = {"id": did, "ip": ip, "name": NAME, "online": online, "is_mobile": True, "mac": mac if online else None}
        s._last_mac[did] = mac
        for a, b in spans:
            h.record_presence(did, ip, mac, True, now - a * hour)
            h.record_presence(did, ip, mac, False, now - b * hour)
        if online:
            h.record_presence(did, ip, mac, True, now - 0.2 * hour)
    asyncio.run(s.merge_duplicate_phones())
    return s


s = merge_once()
cards = {c["id"]: c for c in devices_config.load_devices()}
assert set(cards) == {"old"} and set(s.devices) == {"old"}, ("merged into the older card", set(cards))
kept = cards["old"]
assert kept["ip"] == "10.9.8.31", "the kept card takes the address that answers"
assert kept.get("ha_share") == "1", "shared with Home Assistant on the card that went: still shared"
assert kept.get("focus") == "1" and kept.get("focus_note") == "da guardare", "flagged on the card that went: still flagged, with its note"
assert kept.get("mobile") is True, "the mobile choice of the card that went: kept"
assert kept.get("kind_user") == "aircon", "the kind (icon) chosen by hand on the card that went: kept"
assert kept.get("watch") == "1", "the kept card's own choice: still there"
assert kept.get("brand_user") == "Marca Vecchia", "a choice both cards have: the kept card's own wins"
# the kept card cannot take the address (refused by the file): nothing is merged, and the card that was to go is back as it was
refuse = devices_config.update_ip
devices_config.update_ip = lambda device_id, new_ip: None
s = merge_once()
cards = {c["id"]: c for c in devices_config.load_devices()}
devices_config.update_ip = refuse
assert set(cards) == {"old", "new"}, ("a merge that cannot finish leaves both cards", set(cards))
assert cards["new"].get("ha_share") == "1" and cards["new"].get("focus_note") == "da guardare", "the card that was to go keeps its choices"
assert set(s.devices) == {"old", "new"}, "and both stay on the page"
print("ALL OK")
