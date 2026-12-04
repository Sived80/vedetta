# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""«Ignore» then «Restore» gives the card back as it was: the same id (so its history comes back), the name chosen by hand, the choices (shared
with Home Assistant, the bell). Before, «Ignore» deleted the card and «Restore» only took the device out of the ignored list: an average user who
ignored a card by mistake lost its name and choices, though the confirmation said it could be restored. When the address was taken by another
card meanwhile, the copy is not forced in (the device comes back as a new device, as before). The copies are never exported: they hold names of
devices no longer on the dashboard, which the masking would not know. All values are invented."""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "vedetta"))
from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from app.ha.mqtt_ha import service as mqtt_service  # noqa: E402
from app.routes import device_routes, ignored as routes_ignored  # noqa: E402
from app.state import state  # noqa: E402
from app.storage import blocklist, devices_config, journal  # noqa: E402
from app.storage.history import History  # noqa: E402
from app.export import export_gather, export_zip  # noqa: E402

tmp = Path(tempfile.mkdtemp())
devices_config.DEVICES_PATH = tmp / "devices.yaml"
devices_config.CONFIG_DIR = tmp
blocklist.PATH = tmp / "ignored.json"
blocklist._cache.update(stamp=None, items=[])
journal.PATH = tmp / "journal.jsonl"
try:
    from app.storage import ignored_cards  # noqa: E402
    ignored_cards.PATH = tmp / "ignored_cards.json"
except ImportError:
    ignored_cards = None
H = History(tmp / "vedetta.db")
device_routes.history = routes_ignored.history = H
refreshed = []


async def fake_refresh(device_id, force=False):
    refreshed.append(device_id)


async def fake_check(arp=None):
    pass


state.refresh_device, state.check_new_devices = fake_refresh, fake_check
mqtt_service.refresh = lambda: None
app = FastAPI()
app.include_router(device_routes.router)
app.include_router(routes_ignored.router)
c = TestClient(app)


def card(ip, mac, name):
    d = devices_config.add_devices([{"ip": ip, "adapter": "generic"}])[0]
    assert c.post(f"/api/devices/{d['id']}/rename", json={"name": name}).status_code == 200
    assert c.post(f"/api/devices/{d['id']}/override", json={"ha_share": True, "watch": True, "kind": "light"}).status_code == 200
    state.devices[d["id"]] = {"id": d["id"], "ip": ip, "name": name, "mac": mac}
    return d["id"]


def ignore(did):
    assert c.delete(f"/api/devices/{did}?ignore=true").json() == {"ok": True}
    return c.get("/api/ignored").json()["items"][-1]["id"]


cards = lambda: {d["id"]: d for d in devices_config.load_devices()}    # noqa: E731

# ignored by mistake, restored: the card is back as it was
lamp = card("10.0.0.7", "AA:BB:CC:00:00:07", "Lampada Studio")
item = ignore(lamp)
assert lamp not in cards(), "ignored: off the dashboard"
assert c.delete(f"/api/ignored/{item}").status_code == 200
back = cards().get(lamp)
assert back is not None, "restored: the card is back, with its id (its history comes back with it)"
assert back["name"] == "Lampada Studio" and back.get("name_source") == "user", "the name chosen by hand"
assert back.get("ha_share") == "1" and back.get("watch") == "1", "shared with Home Assistant, the bell"
assert back.get("kind_user") == "light", "the kind (icon) chosen by hand"
assert lamp in refreshed, "read again at once"
assert not blocklist.matches(mac="AA:BB:CC:00:00:07", ip="10.0.0.7", name=None), "out of the ignored list"

# the address was taken meanwhile: the copy is not forced in, nothing breaks
cam = card("10.0.0.8", "AA:BB:CC:00:00:08", "Camera Garage")
item = ignore(cam)
devices_config.add_devices([{"ip": "10.0.0.8", "adapter": "generic"}])
assert c.delete(f"/api/ignored/{item}").status_code == 200
at = [d for d in cards().values() if d["ip"] == "10.0.0.8"]
assert len(at) == 1 and at[0].get("name") != "Camera Garage" and not at[0].get("ha_share"), "one card per address: the one there now, not overwritten"
assert not ignored_cards.PATH.exists() or "Camera Garage" not in ignored_cards.PATH.read_text(encoding="utf-8"), "the copy is not kept for ever"

# «Forget» forgets the copy too: a restore afterwards brings nothing back
note = card("10.0.0.9", "AA:BB:CC:00:00:09", "Portatile Ospite")
item = ignore(note)
assert c.post("/api/ignored/forget", json={"id": item}).status_code == 200
assert "Portatile Ospite" not in (ignored_cards.PATH.read_text(encoding="utf-8") if ignored_cards.PATH.exists() else ""), "forgotten: no copy left"
assert note not in cards(), "and the card stays away"

# a network deleted with all it knew: the copies of its ignored cards go at once
desk = card("10.0.0.10", "AA:BB:CC:00:00:10", "Scrivania Ufficio")
item = ignore(desk)
assert "Scrivania Ufficio" in ignored_cards.PATH.read_text(encoding="utf-8"), "a copy is kept while the device is ignored"
ignored_cards.forget_many([item])
assert "Scrivania Ufficio" not in ignored_cards.PATH.read_text(encoding="utf-8"), "forget_many: the copy goes"

# a card the state does not know yet (right after a restart) is ignored all the same, with its copy
fresh = card("10.0.0.14", "AA:BB:CC:00:00:14", "Lettore Cantina")
state.devices.pop(fresh)
item = ignore(fresh)
assert blocklist.matches(mac=None, ip="10.0.0.14", name="Lettore Cantina"), "in the ignored list"
assert c.delete(f"/api/ignored/{item}").status_code == 200 and fresh in cards(), "and restored as it was"

# two restores at once (the panel finishes every pending row when it is left): the second copy must not be lost on the way
one = card("10.0.0.11", "AA:BB:CC:00:00:11", "Stampante Sala")
two = card("10.0.0.12", "AA:BB:CC:00:00:12", "Tablet Cucina")
item_one, item_two = ignore(one), ignore(two)
blocklist.remove(item_one)
blocklist.remove(item_two)                 # both entries are gone before either copy is taken
assert [c["id"] for c in ignored_cards.take(item_one)] == [one], "the first copy"
assert [c["id"] for c in ignored_cards.take(item_two)] == [two], "the second copy is still there"

# a restore answers at once and is not undone by a check that fails afterwards
three = card("10.0.0.13", "AA:BB:CC:00:00:13", "Sensore Garage")
item = ignore(three)


async def failing_refresh(device_id, force=False):
    raise RuntimeError("the check failed")


state.refresh_device = failing_refresh
r = c.delete(f"/api/ignored/{item}")
assert r.status_code == 200 and three in cards(), ("restored, and said so", r.status_code)
state.refresh_device = fake_refresh

# deleting a network drops the copies of its cards, also of a card ignored by name (a phone with a private MAC)
ignored_cards.keep("byname", {"id": "scan-10-0-5-20", "ip": "10.0.5.20", "name": "Telefono Ospite"})
ignored_cards.keep("byname", {"id": "scan-10-0-0-21", "ip": "10.0.0.21", "name": "Telefono Casa"})
ignored_cards.forget_where(lambda copy: copy.get("ip", "").startswith("10.0.5."))
text = ignored_cards.PATH.read_text(encoding="utf-8")
assert "Telefono Ospite" not in text and "Telefono Casa" in text, "only the copies inside the network go"

# a damaged file of copies does not break a restore
ignored_cards.PATH.write_text('{"broken": 5}', encoding="utf-8")
assert ignored_cards.take("broken") == [], "a damaged entry gives nothing back"

# never exported, nor its temporary file, nor counted in the size of an export
f = tmp / "ignored_cards.json"
f.write_text("{}", encoding="utf-8")
part = tmp / ".ignored-cards-k3j2.tmp"
part.write_text("{}", encoding="utf-8")
assert export_zip._skip_data_file(f) and export_gather._is_skipped_data_file(f), "the copies of the ignored cards are not exported"
assert export_zip._skip_data_file(part) and export_gather._is_skipped_data_file(part), "nor the file being written"
from app.export import export_estimate  # noqa: E402
f.write_text("x" * 5000, encoding="utf-8")
assert export_estimate._settings_files_size(tmp) < 5000, "the copies do not count in the size of an export"
print("ALL OK")
