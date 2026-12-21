# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""The routes of the Home Assistant integration "Vedetta" (the two dashboard cards): GET /api/integration/cards and POST
/api/integration/check. Both need the key of the integration (integration_key.py); the middlewares let them through only with it, and
each route checks it again (a route must not rely on the order of the middlewares).

/cards gives the overview and the radar in one answer (ha/card_data.py), in the language the card asks (`lang`, the language of the
person in Home Assistant). /check starts one check cycle now, the same as the button "Scan now" of MQTT: it only asks the network,
it never commands a device."""
import asyncio

from fastapi import APIRouter, Depends, HTTPException, Request

from .. import i18n, integration_key, runtime
from .bodies import request_language
from ..ha import card_data, ha_data, ha_update, integration_outdated
from ..ha.mqtt_payloads import version
from ..recognition import roles
from ..state import state
from .ha import api_ha_logbook, with_deep
from .network_routes import api_networks

router = APIRouter(dependencies=[Depends(request_language)])


def _guard(request: Request) -> None:
    if not integration_key.accepted(request.headers.get("authorization")):
        raise HTTPException(401, i18n.t("error.integration_key"))


def _panel() -> str | None:
    """The page of Vedetta in the sidebar of Home Assistant (the app's slug), for the links of the cards; None in Docker."""
    slug = None if runtime.is_docker() else ha_update.app_slug()
    return "/" + slug if slug else None


@router.get(integration_key.PREFIX + "cards")
async def api_integration_cards(request: Request):
    _guard(request)
    integration_outdated.note_request(request.headers.get(integration_outdated.VERSION_HEADER), version())     # an old integration: one notice
    i18n.use_request(request)        # ?lang= of the card first, then as for the page
    devices = with_deep(ha_data.compact_all(state.sorted_devices()))
    summary = ha_data.build_summary(state.sorted_devices(), state.poll_info(), state.activity_info(), await state.new_devices_event(), state.rev)
    nets = await api_networks(request)
    log = await api_ha_logbook(request, limit=30, level="normal")
    return await asyncio.to_thread(card_data.build, devices, summary, nets, roles.page_view(), log.get("events") or [],
                                   version=version(), panel=_panel())


@router.post(integration_key.PREFIX + "check")
async def api_integration_check(request: Request):
    _guard(request)
    state.trigger(reason="integration")
    return {"ok": True}
