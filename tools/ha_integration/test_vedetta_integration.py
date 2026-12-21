# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""The integration "Vedetta" inside a real Home Assistant (pytest-homeassistant-custom-component): not part of tools/run_tests.py, it needs
Home Assistant installed. Run it with tools/ha_integration/run.sh (see there). Invented addresses only.
- the discovery of the Supervisor (service "vedetta") opens the confirmation; Configure makes the entry, with no field to fill;
- a second discovery (the app on another port) updates the entry, it does not make a second one;
- the manual way (Docker): a wrong key and an address that does not answer are said in the form;
- Docker with the configuration mounted: link.json next to the integration (written by the app) offers Vedetta as discovered at the start
  of Home Assistant; Configure makes the entry with its address and key; a new address in link.json updates the entry;
- after the setup: the files of the cards are served by Home Assistant and loaded on every page; "vedetta/cards" gives the data with the
  entity of each shared device; "vedetta/check" asks the app for a check cycle; without an entry, a clear error;
- one entry per app of the Supervisor (the slug of the discovery), also while two flows are pending; an old entry of 1.3.0 is adopted only
  with the same key and the same kind; Docker (discovered or by hand) never meets an entry of an app; no secret in an id or in a log;
- the cards and the commands serve ONLY the single loaded entry: with two, an explicit refusal and no request to any app; "vedetta/check"
  is for administrators, reading the cards is for every user of Home Assistant;
- the whole module graph of the cards is served under a path with the version of the manifest, and the version goes to the app in a header."""
import json
import posixpath
import re
from pathlib import Path

import pytest
from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component

try:
    from homeassistant.helpers.service_info.hassio import HassioServiceInfo
except ImportError:
    from homeassistant.components.hassio import HassioServiceInfo
from pytest_homeassistant_custom_component.common import MockConfigEntry

DOMAIN = "vedetta"
KEY = "key-0123456789-0123456789-abcdef"
KEY_B = "other-9876543210-9876543210-zyxwvu"
CARDS = {"version": "1.2.3", "panel": "/local_vedetta", "summary": {"total": 1}, "networks": [], "devices": [
    {"id": "pc", "name": "PC", "ip": "192.0.2.10", "type": "pc", "online": True, "uid": "vedetta_pc"},
    {"id": "tv", "name": "TV", "ip": "192.0.2.11", "type": "media", "online": False}], "events": [], "icons": {}, "type_icons": {}}


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    yield


def discovery(port: int = 8099, slug: str = "local_vedetta", key: str = KEY) -> HassioServiceInfo:
    return HassioServiceInfo(config={"host": "127.0.0.1", "port": port, "key": key}, name="Vedetta", slug=slug, uuid="1234")


async def test_discovery_then_configure(hass: HomeAssistant, aioclient_mock) -> None:
    aioclient_mock.get("http://127.0.0.1:8099/api/integration/cards", json=CARDS)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_HASSIO}, data=discovery())
    assert result["type"] is FlowResultType.FORM and result["step_id"] == "hassio_confirm"
    assert result["description_placeholders"] == {"addon": "Vedetta"}
    flows = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert len(flows) == 1 and flows[0]["context"]["title_placeholders"] == {"name": "Vedetta"}      # what "Discovered" shows
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY and result["title"] == "Vedetta"
    assert result["data"] == {"host": "127.0.0.1", "port": 8099, "key": KEY}
    assert aioclient_mock.mock_calls[0][3]["Authorization"] == "Bearer " + KEY


async def test_discovery_app_not_answering(hass: HomeAssistant, aioclient_mock) -> None:
    aioclient_mock.get("http://127.0.0.1:8099/api/integration/cards", status=401)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_HASSIO}, data=discovery())
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.FORM and result["errors"] == {"base": "invalid_auth"}


async def test_new_port_updates_the_entry(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(domain=DOMAIN, unique_id=DOMAIN, data={"host": "127.0.0.1", "port": 8099, "key": KEY})
    entry.add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_HASSIO}, data=discovery(8111))
    assert result["type"] is FlowResultType.ABORT and result["reason"] == "already_configured"
    assert entry.data["port"] == 8111 and len(hass.config_entries.async_entries(DOMAIN)) == 1


async def test_manual_docker(hass: HomeAssistant, aioclient_mock) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert result["type"] is FlowResultType.FORM and result["step_id"] == "user"
    aioclient_mock.get("http://192.0.2.20:8765/api/integration/cards", status=401)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"url": "192.0.2.20:8765/", "key": "wrong"})
    assert result["errors"] == {"base": "invalid_auth"}
    aioclient_mock.clear_requests()
    aioclient_mock.get("http://192.0.2.20:8765/api/integration/cards", exc=TimeoutError())
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"url": "192.0.2.20:8765", "key": KEY})
    assert result["errors"] == {"base": "cannot_connect"}
    aioclient_mock.clear_requests()
    aioclient_mock.get("http://192.0.2.20:8765/api/integration/cards", json=CARDS)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"url": "http://192.0.2.20:8765", "key": " " + KEY + " "})
    assert result["type"] is FlowResultType.CREATE_ENTRY and result["data"] == {"url": "http://192.0.2.20:8765", "key": KEY}


def _write_link(url: str) -> "Path":
    from pathlib import Path
    import json
    import custom_components.vedetta as integration
    path = Path(integration.__file__).parent / "link.json"
    path.write_text(json.dumps({"url": url, "key": KEY}), encoding="utf-8")
    return path


async def test_docker_link_is_discovered(hass: HomeAssistant, aioclient_mock) -> None:
    link = _write_link("http://192.0.2.20:8765")
    try:
        assert await async_setup_component(hass, "http", {})
        assert await async_setup_component(hass, DOMAIN, {})
        await hass.async_block_till_done()
        flows = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
        assert len(flows) == 1 and flows[0]["context"]["source"] == config_entries.SOURCE_INTEGRATION_DISCOVERY, flows
        assert flows[0]["step_id"] == "docker_confirm" and flows[0]["context"]["title_placeholders"] == {"name": "Vedetta"}
        aioclient_mock.get("http://192.0.2.20:8765/api/integration/cards", json=CARDS)
        result = await hass.config_entries.flow.async_configure(flows[0]["flow_id"], {})
        assert result["type"] is FlowResultType.CREATE_ENTRY and result["data"] == {"url": "http://192.0.2.20:8765", "key": KEY}
    finally:
        link.unlink()


async def test_docker_link_new_address_updates_the_entry(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(domain=DOMAIN, unique_id=DOMAIN, data={"url": "http://192.0.2.20:8765", "key": KEY})
    entry.add_to_hass(hass)
    link = _write_link("http://192.0.2.21:8765")
    try:
        assert await async_setup_component(hass, "http", {})
        assert await async_setup_component(hass, DOMAIN, {})
        await hass.async_block_till_done()
        assert entry.data["url"] == "http://192.0.2.21:8765" and len(hass.config_entries.async_entries(DOMAIN)) == 1
        assert not hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    finally:
        link.unlink()


async def test_cards_and_check(hass: HomeAssistant, aioclient_mock, hass_ws_client, hass_client) -> None:
    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(domain=DOMAIN, unique_id=DOMAIN, data={"host": "127.0.0.1", "port": 8099, "key": KEY})
    entry.add_to_hass(hass)
    er.async_get(hass).async_get_or_create("device_tracker", "mqtt", "vedetta_pc_tracker", suggested_object_id="vedetta_pc")
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is config_entries.ConfigEntryState.LOADED

    urls = hass.data["frontend_extra_module_url"].urls
    assert any(u == "/vedetta_static/%s/vedetta-cards.js" % _manifest_version() for u in urls), urls
    aioclient_mock.get("http://127.0.0.1:8099/api/integration/cards", json=CARDS)
    aioclient_mock.post("http://127.0.0.1:8099/api/integration/check", json={"ok": True})
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": "vedetta/cards", "lang": "it"})
    msg = await ws.receive_json()
    assert msg["success"], msg
    devices = {d["id"]: d for d in msg["result"]["devices"]}
    assert devices["pc"]["entity_id"] == "device_tracker.vedetta_pc" and "entity_id" not in devices["tv"]
    assert str(aioclient_mock.mock_calls[-1][1]).endswith("/api/integration/cards?lang=it")
    await ws.send_json({"id": 2, "type": "vedetta/check"})
    msg = await ws.receive_json()
    assert msg["success"] and any(c[0] == "POST" for c in aioclient_mock.mock_calls)


async def test_not_configured(hass: HomeAssistant, hass_ws_client) -> None:
    assert await async_setup_component(hass, "http", {})
    assert await async_setup_component(hass, DOMAIN, {})
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": "vedetta/cards"})
    msg = await ws.receive_json()
    assert not msg["success"] and msg["error"]["code"] == "not_configured"


async def test_app_down(hass: HomeAssistant, aioclient_mock, hass_ws_client) -> None:
    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(domain=DOMAIN, unique_id=DOMAIN, data={"host": "127.0.0.1", "port": 8099, "key": KEY})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    aioclient_mock.get("http://127.0.0.1:8099/api/integration/cards", status=500)
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": "vedetta/cards"})
    msg = await ws.receive_json()
    assert not msg["success"] and msg["error"]["code"] == "unreachable"


# ---- one entry per app of the Supervisor
def _manifest_version() -> str:
    import custom_components.vedetta as integration
    return json.loads((Path(integration.__file__).parent / "manifest.json").read_text(encoding="utf-8"))["version"]


async def _add_app(hass: HomeAssistant, aioclient_mock, port: int, slug: str, key: str):
    """Discovery of an app + Configure, the way a person does it; the entry is loaded."""
    aioclient_mock.get("http://127.0.0.1:%d/api/integration/cards" % port, json=CARDS)
    aioclient_mock.post("http://127.0.0.1:%d/api/integration/check" % port, json={"ok": True})
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_HASSIO}, data=discovery(port, slug, key))
    assert result["type"] is FlowResultType.FORM, result
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY, result
    await hass.async_block_till_done()
    return result["result"]


async def test_two_apps_two_entries_even_while_pending(hass: HomeAssistant, aioclient_mock) -> None:
    assert await async_setup_component(hass, "http", {})
    aioclient_mock.get("http://127.0.0.1:8099/api/integration/cards", json=CARDS)
    aioclient_mock.get("http://127.0.0.1:8100/api/integration/cards", json=CARDS)
    first = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_HASSIO}, data=discovery(8099, "local_vedetta", KEY))
    second = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_HASSIO}, data=discovery(8100, "5a1b2c3d_vedetta", KEY_B))
    assert first["type"] is FlowResultType.FORM and second["type"] is FlowResultType.FORM, (first, second)
    assert first["flow_id"] != second["flow_id"] and len(hass.config_entries.flow.async_progress_by_handler(DOMAIN)) == 2
    for flow in (first, second):
        assert (await hass.config_entries.flow.async_configure(flow["flow_id"], {}))["type"] is FlowResultType.CREATE_ENTRY
    entries = hass.config_entries.async_entries(DOMAIN)
    assert len(entries) == 2 and len({e.unique_id for e in entries}) == 2 and all(e.unique_id and e.unique_id != DOMAIN for e in entries)
    assert {(e.data["port"], e.data["key"]) for e in entries} == {(8099, KEY), (8100, KEY_B)}
    assert all(KEY not in e.unique_id and KEY_B not in e.unique_id for e in entries), "no secret in an id"


async def test_rediscovery_updates_its_own_app_only(hass: HomeAssistant, aioclient_mock) -> None:
    assert await async_setup_component(hass, "http", {})
    one = await _add_app(hass, aioclient_mock, 8099, "local_vedetta", KEY)
    two = await _add_app(hass, aioclient_mock, 8100, "5a1b2c3d_vedetta", KEY_B)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_HASSIO}, data=discovery(8222, "5a1b2c3d_vedetta", "new-key-0123456789-0123456789-qwerty"))
    assert result["type"] is FlowResultType.ABORT and result["reason"] == "already_configured"
    await hass.async_block_till_done()
    assert (two.data["port"], two.data["key"]) == (8222, "new-key-0123456789-0123456789-qwerty")
    assert (one.data["port"], one.data["key"]) == (8099, KEY), "the other app is left alone"
    assert len(hass.config_entries.async_entries(DOMAIN)) == 2


async def test_old_entry_with_the_same_key_is_adopted_not_duplicated(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(domain=DOMAIN, unique_id=DOMAIN, data={"host": "127.0.0.1", "port": 8099, "key": KEY})
    entry.add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_HASSIO}, data=discovery(8111, "local_vedetta", KEY))
    assert result["type"] is FlowResultType.ABORT and result["reason"] == "already_configured"
    assert len(hass.config_entries.async_entries(DOMAIN)) == 1 and entry.data["port"] == 8111
    assert entry.unique_id != DOMAIN and KEY not in entry.unique_id, "the entry now belongs to its app"
    # the second app (another slug, another key) is a second entry, the adopted one is not stolen
    other = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_HASSIO}, data=discovery(8100, "5a1b2c3d_vedetta", KEY_B))
    assert other["type"] is FlowResultType.FORM and entry.data["port"] == 8111 and entry.data["key"] == KEY


@pytest.mark.parametrize("data", [
    {"host": "127.0.0.1", "port": 8099, "key": KEY_B},          # another key: not attributable
    {"host": "127.0.0.1", "port": 8099, "key": ""},             # no key at all
    {"url": "http://192.0.2.20:8765", "key": KEY},              # the same key but Docker: another kind
])
async def test_old_entry_not_attributable_is_left_alone(hass: HomeAssistant, data: dict) -> None:
    entry = MockConfigEntry(domain=DOMAIN, unique_id=DOMAIN, data=dict(data))
    entry.add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_HASSIO}, data=discovery(8099, "local_vedetta", KEY))
    assert result["type"] is FlowResultType.FORM and result["step_id"] == "hassio_confirm", result
    assert entry.unique_id == DOMAIN and dict(entry.data) == data and len(hass.config_entries.async_entries(DOMAIN)) == 1


async def test_docker_discovery_does_not_touch_an_app_entry(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(domain=DOMAIN, unique_id=DOMAIN, data={"host": "127.0.0.1", "port": 8099, "key": KEY})
    entry.add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_INTEGRATION_DISCOVERY}, data={"url": "http://192.0.2.20:8765", "key": KEY_B})
    assert result["type"] is FlowResultType.FORM and result["step_id"] == "docker_confirm", result
    assert dict(entry.data) == {"host": "127.0.0.1", "port": 8099, "key": KEY}, "no address of Docker written into the app's entry"
    # the manual way is open too: an app is no reason to refuse Docker
    manual = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert manual["type"] is FlowResultType.FORM and manual["step_id"] == "user", manual


async def test_docker_entry_made_twice_is_one(hass: HomeAssistant, aioclient_mock) -> None:
    aioclient_mock.get("http://192.0.2.20:8765/api/integration/cards", json=CARDS)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"url": "192.0.2.20:8765", "key": KEY})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    again = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert again["type"] is FlowResultType.ABORT and again["reason"] == "already_configured"
    found = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_INTEGRATION_DISCOVERY}, data={"url": "HTTP://192.0.2.20:8765/", "key": KEY})
    assert found["type"] is FlowResultType.ABORT and found["reason"] == "already_configured"
    assert len(hass.config_entries.async_entries(DOMAIN)) == 1


async def test_manual_docker_while_discovered_is_not_blocked(hass: HomeAssistant, aioclient_mock) -> None:
    aioclient_mock.get("http://192.0.2.20:8765/api/integration/cards", json=CARDS)
    found = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_INTEGRATION_DISCOVERY}, data={"url": "http://192.0.2.20:8765", "key": KEY})
    assert found["type"] is FlowResultType.FORM
    manual = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert manual["type"] is FlowResultType.FORM and manual["step_id"] == "user", manual
    done = await hass.config_entries.flow.async_configure(manual["flow_id"], {"url": "192.0.2.20:8765", "key": KEY})
    assert done["type"] is FlowResultType.CREATE_ENTRY
    assert not hass.config_entries.flow.async_progress_by_handler(DOMAIN), "the discovery of the same Docker is over"


@pytest.mark.parametrize("given,expected", [
    ("HTTP://192.0.2.20:8765/", "http://192.0.2.20:8765"),
    ("  192.0.2.20:8765// ", "http://192.0.2.20:8765"),
    ("http://someone:s3cret-pw@192.0.2.20:8765/", "http://192.0.2.20:8765"),
    ("https://Vedetta.Example.Test/sub/", "https://vedetta.example.test/sub"),
])
async def test_addresses_are_normalized_and_have_no_credentials(hass: HomeAssistant, aioclient_mock, caplog, given: str, expected: str) -> None:
    aioclient_mock.get(expected + "/api/integration/cards", json=CARDS)
    found = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_INTEGRATION_DISCOVERY}, data={"url": given, "key": KEY})
    assert found["type"] is FlowResultType.FORM, found
    done = await hass.config_entries.flow.async_configure(found["flow_id"], {})
    assert done["type"] is FlowResultType.CREATE_ENTRY and done["data"] == {"url": expected, "key": KEY}, done
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    assert entry.unique_id and KEY not in entry.unique_id and "s3cret" not in entry.unique_id and "192.0.2" not in entry.unique_id
    assert KEY not in caplog.text and "s3cret" not in caplog.text


async def test_manual_address_without_a_host_is_a_form_error(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"url": "http://", "key": KEY})
    assert result["type"] is FlowResultType.FORM and result["errors"] == {"base": "cannot_connect"}


# ---- which entry the cards and the commands serve
async def test_two_loaded_entries_are_refused_and_nobody_is_asked(hass: HomeAssistant, aioclient_mock, hass_ws_client) -> None:
    assert await async_setup_component(hass, "http", {})
    await _add_app(hass, aioclient_mock, 8099, "local_vedetta", KEY)
    await _add_app(hass, aioclient_mock, 8100, "5a1b2c3d_vedetta", KEY_B)
    aioclient_mock.mock_calls.clear()
    ws = await hass_ws_client(hass)
    for i, kind in enumerate(("vedetta/cards", "vedetta/check"), 1):
        await ws.send_json({"id": i, "type": kind})
        msg = await ws.receive_json()
        assert not msg["success"] and msg["error"]["code"] == "multiple_entries", msg
        assert "disable" in msg["error"]["message"].lower() and KEY not in msg["error"]["message"]
    assert aioclient_mock.mock_calls == [], "with two entries no app is contacted"


async def test_the_single_loaded_entry_is_served(hass: HomeAssistant, aioclient_mock, hass_ws_client) -> None:
    from homeassistant.config_entries import ConfigEntryDisabler
    assert await async_setup_component(hass, "http", {})
    one = await _add_app(hass, aioclient_mock, 8099, "local_vedetta", KEY)
    two = await _add_app(hass, aioclient_mock, 8100, "5a1b2c3d_vedetta", KEY_B)
    await hass.config_entries.async_set_disabled_by(one.entry_id, ConfigEntryDisabler.USER)
    await hass.async_block_till_done()
    aioclient_mock.mock_calls.clear()
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": "vedetta/cards"})
    msg = await ws.receive_json()
    assert msg["success"], msg
    assert [str(c[1]).split("?")[0] for c in aioclient_mock.mock_calls] == ["http://127.0.0.1:8100/api/integration/cards"]
    assert aioclient_mock.mock_calls[0][3]["Authorization"] == "Bearer " + KEY_B and two.state is config_entries.ConfigEntryState.LOADED


async def test_a_user_who_is_not_an_administrator_reads_but_does_not_check(
        hass: HomeAssistant, aioclient_mock, hass_ws_client, hass_read_only_access_token) -> None:
    assert await async_setup_component(hass, "http", {})
    await _add_app(hass, aioclient_mock, 8099, "local_vedetta", KEY)
    aioclient_mock.mock_calls.clear()
    ws = await hass_ws_client(hass, hass_read_only_access_token)
    await ws.send_json({"id": 1, "type": "vedetta/cards"})
    assert (await ws.receive_json())["success"]
    await ws.send_json({"id": 2, "type": "vedetta/check"})
    msg = await ws.receive_json()
    assert not msg["success"] and msg["error"]["code"] == "unauthorized", msg
    assert not any(c[0] == "POST" for c in aioclient_mock.mock_calls), "the app was not asked for a check"
    admin = await hass_ws_client(hass)
    await admin.send_json({"id": 1, "type": "vedetta/check"})
    assert (await admin.receive_json())["success"] and any(c[0] == "POST" for c in aioclient_mock.mock_calls)


# ---- the files of the cards, and the version sent to the app
async def test_the_whole_module_graph_is_served_under_the_versioned_path(hass: HomeAssistant, hass_client) -> None:
    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(domain=DOMAIN, unique_id=DOMAIN, data={"host": "127.0.0.1", "port": 8099, "key": KEY})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    base = "/vedetta_static/%s/" % _manifest_version()
    start = [u for u in hass.data["frontend_extra_module_url"].urls if "vedetta" in u]
    assert start == [base + "vedetta-cards.js"], start
    client = await hass_client()
    seen, todo = set(), list(start)
    while todo:
        url = todo.pop()
        if url in seen:
            continue
        seen.add(url)
        reply = await client.get(url)
        assert reply.status == 200, url
        code = await reply.text()
        assert not re.search(r"""(?:from|import)\s*\(?\s*["'](?![./])""", code), "only relative imports: " + url
        for rel in re.findall(r"""(?:from|import)\s*\(?\s*["'](\.[^"']+)["']""", code):
            todo.append(posixpath.normpath(posixpath.join(posixpath.dirname(url), rel)))
    on_disk = {"vedetta-cards.js", "vedetta-overview.js", "vedetta-radar.js", "vedetta-store.js", "vedetta-texts.js", "studio-layout.js"}
    assert {posixpath.basename(u) for u in seen} == on_disk and all(u.startswith(base) for u in seen), seen
    assert (await client.get("/vedetta_static/vedetta-cards.js")).status == 404, "no second, unversioned copy"


async def test_the_version_goes_to_the_app_and_nothing_secret_with_it(hass: HomeAssistant, aioclient_mock, hass_ws_client) -> None:
    assert await async_setup_component(hass, "http", {})
    await _add_app(hass, aioclient_mock, 8099, "local_vedetta", KEY)
    aioclient_mock.mock_calls.clear()
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": "vedetta/cards", "lang": "it"})
    assert (await ws.receive_json())["success"]
    await ws.send_json({"id": 2, "type": "vedetta/check"})
    assert (await ws.receive_json())["success"]
    assert [c[0] for c in aioclient_mock.mock_calls] == ["GET", "POST"]
    for _, url, _, headers in aioclient_mock.mock_calls:
        assert headers["X-Vedetta-Integration-Version"] == _manifest_version()
        assert headers["Authorization"] == "Bearer " + KEY
        assert set(headers) == {"Authorization", "X-Vedetta-Integration-Version"}, "nothing else is sent"
        assert KEY not in headers["X-Vedetta-Integration-Version"] and "127.0.0.1" not in headers["X-Vedetta-Integration-Version"]
        assert "version" not in str(url).lower() and KEY not in str(url)


async def test_a_client_without_a_version_sends_only_the_key(hass: HomeAssistant, aioclient_mock) -> None:
    """What 1.3.0 did: an app that is asked with no version header is asked exactly as before."""
    from custom_components.vedetta.api import VedettaClient
    from homeassistant.helpers.aiohttp_client import async_get_clientsession
    aioclient_mock.get("http://127.0.0.1:8099/api/integration/cards", json=CARDS)
    await VedettaClient(async_get_clientsession(hass), "http://127.0.0.1:8099", KEY).cards()
    assert aioclient_mock.mock_calls[0][3] == {"Authorization": "Bearer " + KEY}
