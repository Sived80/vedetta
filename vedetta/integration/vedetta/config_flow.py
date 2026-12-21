# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""How Vedetta is added to Home Assistant.

- With the app (Supervisor): the app announces itself (discovery "vedetta": address, port, key); Home Assistant shows Vedetta among the
  discovered integrations and the person only confirms. A new announcement (another port after a restart of the app) updates the entry.
- Vedetta in Docker with the configuration of Home Assistant mounted: it writes link.json next to this integration, read at the start of
  Home Assistant (__init__.py): Vedetta is offered as discovered and the person only confirms; a new address updates the entry.
- Vedetta in Docker without that: the person writes its address and the key set in VEDETTA_INTEGRATION_KEY.
One entry per app of the Supervisor (unique id "app_" + its slug) and one for Docker (DOCKER_ID): neither meets the other, and no id holds a
secret or an address. An entry of 1.3.0 (unique id "vedetta") is adopted by the announcement of its app only when it is certainly the same:
the same kind and the same key that is not empty; anything else is left alone.
Before an entry is made the app is asked once: a wrong key or an address that does not answer is said in the form."""
from __future__ import annotations

import secrets
from typing import Any
from urllib.parse import urlsplit

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import VedettaAuthError, VedettaClient, VedettaError
from .const import APP_ID_PREFIX, CONF_HOST, CONF_KEY, CONF_PORT, CONF_URL, DOCKER_ID, DOMAIN

try:
    from homeassistant.helpers.service_info.hassio import HassioServiceInfo
except ImportError:          # Home Assistant before 2025.1
    from homeassistant.components.hassio import HassioServiceInfo


def url_of(data: dict) -> str:
    """The address of the app in an entry: written by hand (Docker) or made from the announcement."""
    return data.get(CONF_URL) or "http://%s:%s" % (data[CONF_HOST], data[CONF_PORT])


def normalize_url(raw: Any) -> str | None:
    """One spelling per address: scheme and host in lower case, no credentials, query, fragment or trailing slash, http:// when no scheme
    is given. None when it is not an http(s) address with a host."""
    text = raw.strip() if isinstance(raw, str) else ""
    if not text:
        return None
    if "://" not in text:
        text = "http://" + text
    try:
        parts = urlsplit(text)
        host, port = parts.hostname, parts.port
    except ValueError:
        return None
    if parts.scheme.lower() not in ("http", "https") or not host:
        return None
    netloc = "[%s]" % host if ":" in host else host
    if port:
        netloc += ":%d" % port
    return "%s://%s%s" % (parts.scheme.lower(), netloc, parts.path.rstrip("/"))


def _same_key(a: Any, b: Any) -> bool:
    return isinstance(a, str) and isinstance(b, str) and bool(a) and secrets.compare_digest(a.encode(), b.encode())


class VedettaConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self._found: dict[str, Any] = {}
        self._addon = "Vedetta"

    async def _try(self, url: str, key: str) -> str | None:
        """None when the app answers with this key, else the error of the form."""
        try:
            await VedettaClient(async_get_clientsession(self.hass), url, key).cards()
        except VedettaAuthError:
            return "invalid_auth"
        except VedettaError:
            return "cannot_connect"
        return None

    def _adopt_old_entry(self, docker: bool, key: Any, unique_id: str) -> None:
        """An entry of 1.3.0 has the unique id DOMAIN whatever it is. It gets the id of this app (or of Docker) only when it is the same kind
        and has the same key that is not empty; else it stays as it is. Never when this id is taken already."""
        if any(e.unique_id == unique_id for e in self._async_current_entries(include_ignore=True)):
            return
        for entry in self._async_current_entries(include_ignore=False):
            if entry.unique_id == DOMAIN and bool(entry.data.get(CONF_URL)) == docker and _same_key(entry.data.get(CONF_KEY), key):
                self.hass.config_entries.async_update_entry(entry, unique_id=unique_id)
                return

    async def async_step_hassio(self, discovery_info: HassioServiceInfo) -> ConfigFlowResult:
        config = discovery_info.config or {}
        found = {CONF_HOST: config.get("host"), CONF_PORT: config.get("port"), CONF_KEY: config.get("key")}
        slug = discovery_info.slug
        if not slug or not isinstance(slug, str) or not all(found.values()):
            return self.async_abort(reason="cannot_connect")
        self._found = found
        self._addon = discovery_info.name or "Vedetta"
        unique_id = APP_ID_PREFIX + slug
        self._adopt_old_entry(False, found[CONF_KEY], unique_id)
        await self.async_set_unique_id(unique_id)
        self._abort_if_unique_id_configured(updates=self._found)
        self.context["title_placeholders"] = {"name": self._addon}
        return await self.async_step_hassio_confirm()

    async def async_step_hassio_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            error = await self._try(url_of(self._found), self._found[CONF_KEY] or "")
            if error is None:
                return self.async_create_entry(title=self._addon, data=self._found)
            errors["base"] = error
        return self.async_show_form(step_id="hassio_confirm", description_placeholders={"addon": self._addon}, errors=errors)

    async def async_step_integration_discovery(self, discovery_info: dict[str, Any]) -> ConfigFlowResult:
        url, key = normalize_url(discovery_info.get(CONF_URL)), discovery_info.get(CONF_KEY)
        if not url or not key:
            return self.async_abort(reason="cannot_connect")
        self._found = {CONF_URL: url, CONF_KEY: key}
        self._adopt_old_entry(True, key, DOCKER_ID)
        await self.async_set_unique_id(DOCKER_ID)
        self._abort_if_unique_id_configured(updates=self._found)
        self.context["title_placeholders"] = {"name": "Vedetta"}
        return await self.async_step_docker_confirm()

    async def async_step_docker_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            error = await self._try(self._found[CONF_URL], self._found[CONF_KEY])
            if error is None:
                return self.async_create_entry(title="Vedetta", data=self._found)
            errors["base"] = error
        return self.async_show_form(step_id="docker_confirm", description_placeholders={"url": self._found[CONF_URL]}, errors=errors)

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        await self.async_set_unique_id(DOCKER_ID, raise_on_progress=False)
        self._abort_if_unique_id_configured()
        if any(e.unique_id == DOMAIN and e.data.get(CONF_URL) for e in self._async_current_entries(include_ignore=False)):
            return self.async_abort(reason="already_configured")      # the Docker entry of 1.3.0: one Docker is enough
        errors: dict[str, str] = {}
        if user_input is not None:
            url, key = normalize_url(user_input[CONF_URL]), user_input[CONF_KEY].strip()
            error = await self._try(url, key) if url else "cannot_connect"
            if error is None and url:
                return self.async_create_entry(title="Vedetta", data={CONF_URL: url, CONF_KEY: key})
            errors["base"] = error or "cannot_connect"
        schema = vol.Schema({vol.Required(CONF_URL, default=(user_input or {}).get(CONF_URL, "")): str, vol.Required(CONF_KEY): str})
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)
