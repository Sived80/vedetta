# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""The finer kind of a card (data/device_kinds.json: thermostat, air conditioner, plug...) gives its icon; a person can choose it by hand
(kind_user), so that five air conditioners recognised in five ways show one icon. The kind chosen wins for the icon, the family (unless a
family was chosen too) and the MQTT "kind"; a kind of another group, or one no longer in the table, is not used. Every kind has a name on
the page in every language. Invented values only."""
import json
import os
import sys
from pathlib import Path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "vedetta"))
from app.ha import ha_data, passive_view  # noqa: E402
from app.storage import devices_config, passive_store  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent / "vedetta" / "app"

thermo = {"id": "c1", "ip": "192.0.2.30", "name": "Termostato", "mac": "02:00:00:00:00:30", "online": True, "extra": {}}
module = {"id": "c2", "ip": "192.0.2.31", "name": "Shelly1", "mac": "02:00:00:00:00:31", "online": True, "extra": {"api_source": "shelly"}}
router = {"id": "r1", "ip": "192.0.2.1", "name": "Router", "mac": "02:00:00:00:00:01", "online": True, "extra": {}, "brand": "Netgear"}

# automatic: the kinds the cards are recognised as (the starting point of the request: one icon per way of recognising)
auto = ha_data.compact_device(thermo)
assert auto["type"] == "iot" and auto["kind"] == "thermostat" and auto["icon"] == "thermostat" and auto["kind_user"] is None, auto
plain = ha_data.compact_device(module)
assert plain["type"] == "iot" and plain["kind"] is None and plain["icon"] is None and plain["family"] == "other", plain
print("ok: without a choice the card shows the kind it is recognised as (or none)")

# chosen by hand: the icon, the kind and the family follow it
cfg = {"kind_user": "aircon"}
for dev in (thermo, module):
    card = ha_data.compact_device(dev, cfg)
    assert card["kind"] == "aircon" and card["kind_user"] == "aircon" and card["icon"] == "air-conditioner" and card["family"] == "climate", card
    assert ha_data.device_facts(dev, cfg)["kind"] == "aircon"                     # what Home Assistant reads as the MQTT "kind"
print("ok: an air conditioner chosen by hand gives the icon, the kind and the family of an air conditioner")

# a family chosen by hand stays
card = ha_data.compact_device(module, {"kind_user": "aircon", "family_user": "appliance"})
assert card["icon"] == "air-conditioner" and card["family"] == "appliance", card
card = ha_data.compact_device(module, {"kind_user": "plug", "type_user": "climate"})     # a smart home type of the debug build with 16 groups
assert card["icon"] == "power-plug" and card["family"] == "lights", card
print("ok: a family chosen by hand is kept")

# a kind of another group, or one that is not in the table: not used, the card shows what is recognised
for bad in ("laptop", "no-such-kind"):
    card = ha_data.compact_device(thermo, {"kind_user": bad})
    assert card["kind"] == "thermostat" and card["icon"] == "thermostat" and card["kind_user"] is None, (bad, card)
card = ha_data.compact_device(router, {"kind_user": "aircon"})
assert card["type"] == "router" and card["icon"] != "air-conditioner" and card["kind_user"] is None, card
print("ok: a kind of another group (or unknown) is not used")

# the group chosen by hand, then a kind of that group
card = ha_data.compact_device(router, {"type_user": "iot", "kind_user": "aircon"})
assert card["type"] == "iot" and card["icon"] == "air-conditioner", card
print("ok: the kind follows the group chosen by hand")

# the catalog the page reads: every kind once, with the merged group (the climate kinds are smart home) and the icon
catalog = ha_data.kind_catalog()
ids = [k["id"] for k in catalog]
assert len(ids) == len(set(ids)) and set(ids) == ha_data.kind_ids(), ids
ac = [k for k in catalog if k["id"] == "aircon"][0]
assert ac == {"id": "aircon", "group": "iot", "family": "climate", "icon": "air-conditioner"}, ac
print("ok: the catalog of kinds:", len(ids))

# the choice is a saved override like the brand and the type, and goes with the other choices of the card
assert "kind_user" in devices_config.OVERRIDE_FIELDS and "kind_user" in getattr(devices_config, "CHOICE_FIELDS", devices_config.OVERRIDE_FIELDS)   # CHOICE_FIELDS: 1.1.3
assert "kind" in passive_store.EDIT_KEYS
print("ok: kind_user is saved with the other choices")

# a card only Home Assistant sees: the same choice
pv = passive_view.compact("02:00:00:00:00:50", {"row": {"ip": "192.0.2.50", "name": "Termostato", "online": True}, "edit": {"type": "iot", "kind": "aircon"}})
assert pv["kind_user"] == "aircon" and pv["icon"] == "air-conditioner", pv
print("ok: the same choice on a card seen through Home Assistant")

# the routes check the value
src = [(ROOT / "routes" / f).read_text(encoding="utf-8") for f in ("device_routes.py", "passive_routes.py")]
assert all("check_choice(key, value)" in t for t in src), "both override routes use the same check"
assert "ha_data.kind_ids()" in (ROOT / "routes" / "choices.py").read_text(encoding="utf-8"), "the check refuses an unknown kind"

# every kind has a name on the page, in every language
for lang_dir in sorted((ROOT / "locales").iterdir()):
    table = json.loads((lang_dir / "ha.json").read_text(encoding="utf-8"))
    missing = [i for i in ids if not table.get("js.ha.kind." + i)]
    assert not missing, (lang_dir.name, missing)
    for key in ("js.ha.attr.kind", "js.ha.act.edit_kind", "js.ha.kind.none", "js.ha.kind.search", "js.ha.kind.nomatch"):
        assert table.get(key), (lang_dir.name, key)
print("ok: every kind has a name in every language")
print("ALL OK")
