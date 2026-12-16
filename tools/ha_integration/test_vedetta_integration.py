# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""The integration "Vedetta" inside a real Home Assistant (pytest-homeassistant-custom-component): not part of tools/run_tests.py, it needs
Home Assistant installed. Run it with tools/ha_integration/run.sh (see there). Invented addresses only.
- the discovery of the Supervisor (service "vedetta") opens the confirmation; Configure makes the entry, with no field to fill;
- a second discovery (the app on another port) updates the entry, it does not make a second one;
- the manual way (Docker): a wrong key and an address that does not answer are said in the form;
- Docker with the configuration mounted: link.json next to the integration (written by the app) offers Vedetta as discovered at the start
  of Home Assistant; Configure makes the entry with its address and key; a new address in link.json updates the entry;
- after the setup: the files of the cards are served by Home Assistant and loaded on every page; "vedetta/cards" gives the data with the
  entity of each shared device; "vedetta/check" asks the app for a check cycle; without an entry, a clear error."""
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
CARDS = {"version": "1.2.3", "panel": "/local_vedetta", "summary": {"total": 1}, "networks": [], "devices": [
    {"id": "pc", "name": "PC", "ip": "192.0.2.10", "type": "pc", "online": True, "uid": "vedetta_pc"},
    {"id": "tv", "name": "TV", "ip": "192.0.2.11", "type": "media", "online": False}], "events": [], "icons": {}, "type_icons": {}}


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    yield


def discovery(port: int = 8099) -> HassioServiceInfo:
    return HassioServiceInfo(config={"host": "127.0.0.1", "port": port, "key": KEY}, name="Vedetta", slug="local_vedetta", uuid="1234")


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
    assert any(u.startswith("/vedetta_static/vedetta-cards.js?v=") for u in urls), urls
    client = await hass_client()
    for name in ("vedetta-cards.js", "vedetta-radar.js", "vedetta-overview.js", "vedetta-store.js", "vedetta-texts.js", "studio-layout.js"):
        reply = await client.get("/vedetta_static/" + name)
        assert reply.status == 200, name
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
