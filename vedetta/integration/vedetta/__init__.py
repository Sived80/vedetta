# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""Vedetta for Home Assistant: the two dashboard cards (overview and radar) of the Vedetta app.

The integration only reads: the cards ask Home Assistant over its WebSocket (vedetta/cards, vedetta/check), with the login and the
permissions of Home Assistant; Home Assistant asks the app with the key of the integration. The JavaScript of the cards is served by Home
Assistant itself and loaded on every dashboard, so both cards are in the card picker with no resource to add by hand.
"vedetta/check" asks the app for one check cycle now, the same as the button "Scan now": it never commands a device."""
from __future__ import annotations

import logging
import re
from pathlib import Path

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import SOURCE_INTEGRATION_DISCOVERY, ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import VedettaAuthError, VedettaClient, VedettaError
from .config_flow import normalize_url, url_of
from .const import CARDS_JS, CONF_KEY, DOMAIN, LINK_FILE, STATIC_URL

_LOGGER = logging.getLogger(__name__)
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
FRONTEND = Path(__file__).parent / "frontend"


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Once per start of Home Assistant: the files of the cards and the two WebSocket commands."""
    version = await hass.async_add_executor_job(_version)
    hass.data[DOMAIN] = {"version": version}
    base = "%s/%s" % (STATIC_URL, version)
    await hass.http.async_register_static_paths([StaticPathConfig(base, str(FRONTEND), False)])
    add_extra_js_url(hass, "%s/%s" % (base, CARDS_JS))
    websocket_api.async_register_command(hass, ws_cards)
    websocket_api.async_register_command(hass, ws_check)
    link = await hass.async_add_executor_job(_docker_link)
    if link:
        hass.async_create_task(hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_INTEGRATION_DISCOVERY}, data=link))
    return True


def _docker_link() -> dict | None:
    """Vedetta in Docker with the configuration of Home Assistant mounted writes link.json next to this integration (its address on the LAN
    and the key): it is offered as discovered, or a configured entry follows a new address. None when there is none or it is not readable."""
    import json
    try:
        data = json.loads((Path(__file__).parent / LINK_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    url, key = normalize_url(data.get("url")), data.get("key")
    return {"url": url, "key": key} if url and isinstance(key, str) and key else None


def _version() -> str:
    """The version of the manifest, as one safe piece of a path and of a header ("0" when it cannot be read)."""
    import json
    try:
        raw = json.loads((Path(__file__).parent / "manifest.json").read_text(encoding="utf-8")).get("version", "0")
    except (OSError, ValueError):
        raw = "0"
    return re.sub(r"[^A-Za-z0-9._-]", "", str(raw))[:40] or "0"


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    version = (hass.data.get(DOMAIN) or {}).get("version", "")
    entry.runtime_data = VedettaClient(async_get_clientsession(hass), url_of(entry.data), entry.data[CONF_KEY], version)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    return True


@callback
def _selected(hass: HomeAssistant) -> tuple[VedettaClient | None, str | None]:
    """(client, None) for the one loaded entry; (None, "not_configured") with none; (None, "multiple_entries") with several: the cards then
    show only the refusal, and no app is asked, because there is no way to tell which one the person means."""
    loaded = [e for e in hass.config_entries.async_entries(DOMAIN) if e.state is ConfigEntryState.LOADED]
    if not loaded:
        return None, "not_configured"
    if len(loaded) > 1:
        return None, "multiple_entries"
    return loaded[0].runtime_data, None


_REFUSALS = {
    "not_configured": "Vedetta is not configured",
    "multiple_entries": "More than one Vedetta entry is active: disable all but one in Settings > Devices & services",
}


def with_entities(hass: HomeAssistant, data: dict) -> dict:
    """Each device shared with Home Assistant gets the id of its tracker entity (the cards open its more-info on a tap)."""
    registry = er.async_get(hass)
    devices = []
    for d in data.get("devices") or []:
        uid = d.get("uid")
        entity_id = registry.async_get_entity_id("device_tracker", "mqtt", uid + "_tracker") if uid else None
        devices.append({**d, "entity_id": entity_id} if entity_id else d)
    return {**data, "devices": devices}


@websocket_api.websocket_command({vol.Required("type"): "vedetta/cards", vol.Optional("lang"): str})
@websocket_api.async_response
async def ws_cards(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict) -> None:
    client, refusal = _selected(hass)
    if client is None:
        connection.send_error(msg["id"], refusal, _REFUSALS[refusal])
        return
    try:
        data = await client.cards(msg.get("lang") or hass.config.language or "")
    except VedettaAuthError:
        connection.send_error(msg["id"], "invalid_auth", "Vedetta refused the key")
        return
    except VedettaError as exc:
        connection.send_error(msg["id"], "unreachable", "Vedetta does not answer (%s)" % exc)
        return
    connection.send_result(msg["id"], with_entities(hass, data))


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): "vedetta/check"})
@websocket_api.async_response
async def ws_check(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict) -> None:
    client, refusal = _selected(hass)
    if client is None:
        connection.send_error(msg["id"], refusal, _REFUSALS[refusal])
        return
    try:
        await client.check()
    except VedettaError as exc:
        connection.send_error(msg["id"], "unreachable", "Vedetta does not answer (%s)" % exc)
        return
    connection.send_result(msg["id"], {"ok": True})
