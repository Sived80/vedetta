# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""#118: a deleted card no longer makes its MAC "known". The devices that Home Assistant sees are offered for adoption unless Vedetta already has
them; the last MAC of a card that was deleted (now, or before a restart, its history kept) kept its device out of the candidates for ever.
And "ignore" together with "forget" forgets too (the card's history is dropped, its entry in the ignored list stays)."""
import asyncio
import os
import sys
import tempfile
from pathlib import Path

os.environ["VEDETTA_DATA_DIR"] = tempfile.mkdtemp()
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "vedetta"))
from app.routes import device_routes, passive_routes  # noqa: E402
from app.state import state  # noqa: E402
from app.storage import devices_config, removed_cards  # noqa: E402
from app.storage.history import History  # noqa: E402

tmp = Path(tempfile.mkdtemp())
devices_config.CONFIG_DIR = tmp
devices_config.DEVICES_PATH = tmp / "devices.yaml"
removed_cards.PATH = tmp / "removed_cards.json"
h = History(tmp / "history.db")
device_routes.history = h
ignored_calls = []


async def remember_ignored(device_id):
    ignored_calls.append(device_id)

device_routes._remember_ignored = remember_ignored
M1, M2, M3 = "AA:BB:CC:00:01:18", "AA:BB:CC:00:01:19", "AA:BB:CC:00:01:20"


def add(card_id, ip, mac):
    card = {"id": card_id, "ip": ip, "name": card_id, "mac": mac}
    devices_config.restore_card(card)
    state.devices[card_id] = dict(card)
    state._last_mac[card_id] = mac
    h.record_presence(card_id, ip, mac, True, 20)


def known_macs():
    return passive_routes._known()[0]


# 1) a card that exists: its MAC is known (not offered again)
add("doorbell", "10.0.0.31", M1)
assert M1 in known_macs()

# 2) deleted (history kept): no longer known, so Home Assistant's tracker of it can be adopted
asyncio.run(device_routes.api_device_delete("doorbell"))
assert M1 not in known_macs(), "a deleted card keeps its MAC known"

# 3) after a restart the last MACs come back from the history, the deleted card's too: only the cards that exist count
state._last_mac["gone-before-restart"] = M2
assert M2 not in known_macs(), "a MAC of a card deleted before the restart is still known"

# 4) ignore and forget together: the card goes to the ignored list AND its history is forgotten
add("camera", "10.0.0.32", M3)
asyncio.run(device_routes.api_device_delete("camera", ignore=True, forget=True))
assert ignored_calls == ["camera"], ignored_calls
assert h.last_mac("camera") is None, "ignore skipped forget"
assert M3 not in known_macs()
print("ALL OK")
