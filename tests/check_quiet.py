# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""1.3 (decision B): quiet time of a watched card. A pause (1 hour, 8 hours, or until it is back) and one fixed window (days, from-to, in
the time zone of Home Assistant; it may cross midnight: the day is the one it starts). While quiet, a "down" is not sent and not lost: it
waits, and if the card is still away when the quiet ends, it goes out after the usual delay counted from the end. A card back meanwhile
gives nothing. "Until it is back" ends by itself when the card returns. The quiet cards are not "gone silent" in the summary of the night,
and are not taken into a "network down". Saved with the card (route, 400 on a wrong value), carried to the page. Made-up values only.
    python tests/check_quiet.py"""
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import yaml
from fastapi import FastAPI
from fastapi.testclient import TestClient

os.environ.setdefault("VEDETTA_DATA_DIR", tempfile.mkdtemp())
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "vedetta"))
from app import paths, quiet, sentinel_view  # noqa: E402
from app import sentinel as S  # noqa: E402
from app.analysis import digest  # noqa: E402
from app.ha import ha_data  # noqa: E402
from app.routes import device_routes, ha as ha_routes  # noqa: E402
from app.state import state  # noqa: E402
from app.storage import devices_config  # noqa: E402

UTC = timezone.utc


def at(day, hhmm):
    """A time on a made-up week: day 0 = Monday 2026-12-07, in UTC (the zone the tests give)."""
    h, m = map(int, hhmm.split(":"))
    return datetime(2026, 12, 7 + day, h, m, tzinfo=UTC)


NIGHT = {"days": [0, 1, 2, 3, 4], "from": "23:00", "to": "07:00"}      # Monday to Friday nights
LUNCH = {"days": [5], "from": "12:00", "to": "14:00"}                   # Saturday

# 1) the window
assert quiet.in_hours(NIGHT, at(0, "23:30")) and quiet.in_hours(NIGHT, at(1, "06:59")), "Monday night, to Tuesday morning"
assert not quiet.in_hours(NIGHT, at(1, "07:00")) and not quiet.in_hours(NIGHT, at(0, "22:59"))
assert quiet.in_hours(NIGHT, at(5, "06:00")), "Friday night ends on Saturday morning"
assert not quiet.in_hours(NIGHT, at(5, "23:30")) and not quiet.in_hours(NIGHT, at(0, "06:00")), "no Saturday night; Monday morning is Sunday's night"
assert quiet.in_hours(LUNCH, at(5, "13:00")) and not quiet.in_hours(LUNCH, at(5, "14:00")) and not quiet.in_hours(LUNCH, at(6, "13:00"))

# 2) what may be saved
assert quiet.hours_from(NIGHT) == NIGHT and quiet.hours_from(None) is None
assert quiet.hours_from({"days": [4, 0, 4], "from": "7:05", "to": "08:00"}) == {"days": [0, 4], "from": "07:05", "to": "08:00"}
for bad in ({"days": [], "from": "23:00", "to": "07:00"}, {"days": [7], "from": "23:00", "to": "07:00"}, {"days": [1], "from": "23:00", "to": "23:00"},
            {"days": [1], "from": "25:00", "to": "07:00"}, {"days": [1], "from": "23:00"}, {"days": "1", "from": "1:00", "to": "2:00"}, "night"):
    try:
        quiet.hours_from(bad)
        raise AssertionError(bad)
    except ValueError:
        pass
assert quiet.until_from(3600, 1000.0) == 4600.0 and quiet.until_from(8 * 3600, 0.0) == 28800.0 and quiet.until_from("back", 0.0) == "back"
assert quiet.until_from(None, 5.0) is None
for bad in (5, 7200, -3600, "soon", True):
    try:
        quiet.until_from(bad, 0.0)
        raise AssertionError(bad)
    except ValueError:
        pass
now = at(2, "10:00").timestamp()
assert quiet.active({"quiet_until": now + 60}, now, at(2, "10:00")) and not quiet.active({"quiet_until": now - 1}, now, at(2, "10:00"))
assert quiet.active({"quiet_until": "back"}, now, at(2, "10:00")) and quiet.active({"quiet_hours": NIGHT}, 0, at(2, "23:10"))
assert not quiet.active({}, now, at(2, "23:10")) and not quiet.active({"quiet_hours": "garbage"}, now, at(2, "23:10"))


# 3) the Sentinel
def run(off, back, hours=NIGHT, until=None):
    """A watched NAS offline at `off`, back at `back` (or never); the alerts sent, as (kind, time)."""
    s, cfg, sent, offline = S.Sentinel(), {"quiet_hours": hours, "quiet_until": until}, [], False
    t, end = off - 60, (back or off) + 10 * 3600
    while t <= end:
        if not offline and off <= t and (back is None or t < back):
            offline = True
            s.presence("nas", False, t, watched=True, label="NAS", ip="10.0.9.9")
        elif offline and back is not None and t >= back:
            offline = False
            s.presence("nas", True, t, watched=True, label="NAS", ip="10.0.9.9")
        local = datetime.fromtimestamp(t, UTC)
        ready = s.due(t, lambda c: offline, lambda c: False, quiet=lambda c: quiet.active(cfg, t, local))
        s.mark_sent(ready, t)
        sent += [(e["kind"], datetime.fromtimestamp(t, UTC).strftime("%a %H:%M")) for e in ready]
        t += 60
    return sent


assert run(at(0, "23:10").timestamp(), at(1, "06:50").timestamp()) == [], "off and back inside the night: nothing"
assert run(at(0, "22:00").timestamp(), at(0, "22:30").timestamp()) == [("down", "Mon 22:05"), ("back", "Mon 22:30")], "before the night: as always"
assert run(at(0, "23:30").timestamp(), None) == [("down", "Tue 07:05")], "still away when the night ends: the down after the usual delay"
assert run(at(0, "23:30").timestamp(), at(1, "07:03").timestamp()) == [], "back within the delay after the night: nothing"
assert run(at(2, "10:00").timestamp(), at(2, "16:00").timestamp(), hours=None, until="back") == [], "until it is back"
eight = at(2, "10:00").timestamp() + 8 * 3600
assert run(at(2, "10:00").timestamp(), None, hours=None, until=eight) == [("down", "Wed 18:05")], "8 hours, then the usual alert"

# a quiet card is not taken into a network down
s = S.Sentinel()
for c in ("a", "b", "c"):
    s.presence(c, False, 0.0, watched=True, label=c, ip=c)
ready = s.due(400.0, lambda c: True, lambda c: False, network_of=lambda c: ("n", "Lab"), network_out=lambda n: True, quiet=lambda c: c == "c")
assert [e["kind"] for e in ready] == ["net_down"] and ready[0]["params"]["count"] == 2, ready

# 4) the route, the page, "until it is back" ending by itself
tmp = Path(tempfile.mkdtemp())
paths.DATA_DIR = tmp
devices_config.DEVICES_PATH = tmp / "devices.yaml"
devices_config.CONFIG_DIR = tmp
(tmp / "devices.yaml").write_text(yaml.safe_dump({"devices": [{"id": "d1", "ip": "10.0.9.9", "adapter": "ping", "name": "NAS", "watch": "1"}]}), encoding="utf-8")
state.devices.clear()
state.devices["d1"] = {"id": "d1", "ip": "10.0.9.9", "name": "NAS", "extra": {}, "scanned_ports": [], "online": False, "last_seen": 1.0}


async def no_refresh(device_id, force=False):
    return None


state.refresh_device = no_refresh
app = FastAPI()
app.include_router(device_routes.router)
client = TestClient(app)


def card():
    return next(d for d in devices_config.load_devices() if d["id"] == "d1")


assert client.post("/api/devices/d1/override", json={"quiet_hours": NIGHT}).status_code == 200 and card()["quiet_hours"] == NIGHT
assert client.post("/api/devices/d1/override", json={"quiet_hours": {"days": [1], "from": "9", "to": "10"}}).status_code == 400
assert card()["quiet_hours"] == NIGHT, "a wrong value changes nothing"
assert client.post("/api/devices/d1/override", json={"quiet_for": 3600}).status_code == 200
assert abs(card()["quiet_until"] - (__import__("time").time() + 3600)) < 30, card()
assert client.post("/api/devices/d1/override", json={"quiet_for": 7}).status_code == 400
assert client.post("/api/devices/d1/override", json={"quiet_for": "back"}).status_code == 200 and card()["quiet_until"] == "back"
page = ha_data.compact_device(state.devices["d1"], card())
assert page.get("quiet_until") == "back" and page.get("quiet_hours") == NIGHT, page
assert "quiet_hours" not in ha_data.compact_device(state.devices["d1"], {"id": "d1"})
sentinel_view._sentinel = S.Sentinel()
sentinel_view.on_presence({"id": "d1", "ip": "10.0.9.9", "name": "NAS"}, True, 100.0)
assert "quiet_until" not in card() and card()["quiet_hours"] == NIGHT, "back: the pause ends, the window stays"
assert client.post("/api/devices/d1/override", json={"quiet_hours": None}).status_code == 200 and "quiet_hours" not in card()

# the summary of the night: a card quiet now is not "gone silent"
client.post("/api/devices/d1/override", json={"quiet_for": "back"})
ha_routes.history.first_presence = lambda ids: {i: 0.0 for i in ids}
ha_routes.history.returns_after = lambda *a: []
ha_routes.history.first_event_ts = lambda: 0.0
ha_routes.registry.may_add = lambda ip: True
assert ha_routes._digest(12, {"d1": {**state.devices["d1"], "last_seen": __import__("time").time() - 30 * 3600}})["silent"] == []
client.post("/api/devices/d1/override", json={"quiet_for": None})
assert ha_routes._digest(12, {"d1": {**state.devices["d1"], "last_seen": __import__("time").time() - 30 * 3600}})["silent"] == ["d1"]
assert digest is not None
print("ALL OK")
