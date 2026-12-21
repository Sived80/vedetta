# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""Entry point of the service: creates the FastAPI app, starts and stops the background work in the lifespan, and mounts the routes that live in routes/.
A route is the outermost layer: nothing imports this module except the tests (that is why the names of the routes are also reachable here)."""
import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from .storage import devices_config, journal, settings as settings_store
from .storage.history import history
from .ha import analysis_view, health_view, ha_notify, ha_registry, ha_tz, ha_update, integration_link, passive_service
from .scan import mdns_listener, dhcp, host_load, internet, scanner
from . import cardlink_cycle, external, i18n, lifecycle, maclayer, paths, routedwatch, sentinel_view
from .state_support import _process_info
from .recognition import roles
from .applog import logger
from .ingress import IngressMiddleware, template_context
from .access import AccessMiddleware
from .forwarded import ForwardedMiddleware
from .maintenance import nightly_loop
from .assets import static_version
from .frontend_serving import mount_frontend
from .routes import flows as routes_flows
from .routes.bodies import json_dict
from .routes import brands as routes_brands, export_routes as routes_export, ignored as routes_ignored, ha as routes_ha, mqtt as routes_mqtt, passive_routes as routes_passive
from .routes import network_routes as routes_network, auth_routes as routes_auth, studio_routes as routes_studio, integration_routes as routes_integration
from .ha.mqtt_ha import service as mqtt_service
from .state import state
from .sse import SSE_HEADERS, _sse, watch_stop_signals  # noqa: F401
from .routes.scan_routes import SCAN_INFO_KEYS, _quick_scan, _run_quick_scan, api_scan_cancel, api_scan_deep, api_scan_quick  # noqa: F401
from .routes import scan_routes as routes_scan_routes
from .routes.device_routes import _bg, _bg_tasks, _watch_wake, api_device_delete, api_device_override, api_device_presence, api_device_rename, api_device_wake, api_devices_add, api_devices_rescan  # noqa: F401
from .routes import device_routes as routes_device_routes
from .routes.settings_routes import api_new_devices, api_new_devices_ignore, api_new_devices_ignored, api_new_devices_unignore, api_set_lang, api_settings_get, api_settings_set  # noqa: F401
from .routes import settings_routes as routes_settings_routes

BASE_DIR = Path(__file__).resolve().parent


def _journal_damaged_settings() -> None:
    """A damaged settings.json found at start-up goes in the journal too, not only in the log: the person sees that the settings were reset."""
    damaged = settings_store.damaged()
    if damaged:
        key = "journal.settings_damaged" if damaged.get("copy") else "journal.settings_damaged_kept"
        journal.add("normal", key, icon="alert", copy=damaged.get("copy") or "")


@asynccontextmanager
async def lifespan(_: FastAPI):
    await asyncio.to_thread(devices_config.ensure_seq_safely)   # the cards of an older file get their number, once (a copy of the old file is kept)
    heartbeat = lifecycle.start(paths.data_path("run.json"), lambda: _process_info().get("rss_mb"), logger.info,
                                on_begin=history.service_run_begin, on_beat=history.service_run_beat)   # how the previous run ended, and the record of this one
    await state.load_history()
    state.start()
    asyncio.create_task(ha_tz.refresh(force=True))   # the user's time zone, from Home Assistant
    nightly = asyncio.create_task(nightly_loop())
    dhcp_transport = await dhcp.start()
    ha_registry.start()  # Home Assistant registry (read-only; empty outside HA)
    passive_service.start(on_change=state.emit_event)  # the clients Home Assistant sees on other networks (off until the user turns it on)
    ha_update.start()  # is there a newer version of this add-on? (asks the Supervisor for its own card; nothing outside HA)
    integration_link.start()  # the integration of the two cards: copied into Home Assistant and announced to the Supervisor (nothing in Docker)
    await asyncio.to_thread(maclayer.load_verdict, history)   # the single MAC verdict of the last run, before the listeners ask it
    await asyncio.to_thread(cardlink_cycle.load, history)   # the card -> MAC links of the last run, read by the cycle (linkview) until the first judgement
    maclayer.after_verdict(cardlink_cycle.update)   # the card -> MAC links, judged after the verdict of each cycle
    mdns_listener.start(state)  # Bonjour names: memory and continuous listening
    await mqtt_service.start(state)  # MQTT publishing towards HA (off if not configured)
    roles.start(state, on_change=state.emit_event, on_alert=state.emit_alert,
                dhcp_discover=scanner.dhcp_discover, internet_check=internet.check if external.any_internet_check() else None)  # who does what: gateway, DHCP, DNS, repeaters
    analysis_view.start(on_change=state.emit_event)   # the state of each card: identified, settling or under analysis (read-only)
    host_load.start()   # the pressure of the system (kernel PSI): a traffic light for the heavy background scans, and one line of the log each hour
    health_view.start(on_change=state.emit_event)   # network health: judged in shadow (only counted in the log) unless VEDETTA_HEALTH=off
    routedwatch.start()   # the ping sweep of the networks behind the router, every 15 minutes (step P11)
    sentinel_view.add_sender(ha_notify.sender)   # the Sentinel's messages reach Home Assistant: events and the chosen notify service
    _journal_damaged_settings()
    routes_auth.announce_setup()   # Docker with no password yet: the one-time code of the first setup, in the log
    watch_stop_signals()   # SIGTERM ends the live streams of the page at once, so the stop below runs
    logger.info("Service started")
    yield
    dhcp.stop(dhcp_transport)   # closes the listener and writes the DHCP memory not yet saved
    nightly.cancel()
    await ha_registry.stop()
    await passive_service.stop()
    await ha_update.stop()
    await integration_link.stop()
    await mdns_listener.stop()
    await analysis_view.stop()
    await health_view.stop()
    await host_load.stop()
    await routedwatch.stop()
    await roles.stop()
    await mqtt_service.stop()
    await state.stop()
    await lifecycle.stop(heartbeat, paths.data_path("run.json"))


app = FastAPI(title="Vedetta", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)   # no automatic API pages: nobody needs them
for _routes in (routes_brands, routes_ignored, routes_flows, routes_ha, routes_export, routes_mqtt, routes_passive, routes_scan_routes,
                routes_device_routes, routes_settings_routes, routes_network, routes_auth, routes_studio, routes_integration):      # in this order: the first route that matches answers
    app.include_router(_routes.router)


mount_frontend(app, BASE_DIR / "static")
app.add_middleware(IngressMiddleware)  # ingress prefix -> request.state.base; optional 403 outside the Supervisor
app.add_middleware(AccessMiddleware)  # Docker: the login of the owner on every request
app.add_middleware(ForwardedMiddleware)  # Docker: keeps the TCP peer, then X-Forwarded-* of the trusted proxies (outermost: it runs first)
templates = Jinja2Templates(directory=BASE_DIR / "templates", context_processors=[template_context])  # `base` in the templates


templates.env.globals["static_version"] = static_version


templates.env.globals["t"] = i18n.t
templates.env.globals["t_or"] = i18n.t_or


@app.get("/")
async def root(request: Request):
    """The page is /ha (ingress_entry): the root redirects there."""
    return RedirectResponse((getattr(request.state, "base", "") or "") + "/ha")


@app.get("/healthz")
async def healthz():
    """Health check for the watch loop of run.sh: 200 while the loop of the checks turns, 503 when it is stuck (a probe that never
    ends): the web server answering is not enough, the service must be doing its work. After three 503 in a row run.sh stops the
    service and the Supervisor starts it again."""
    health = state.health()
    return health if health["ok"] else JSONResponse(health, status_code=503)


@app.post("/api/refresh")
async def api_refresh():
    state.trigger(force=True)
    return {"ok": True}


@app.post("/api/pause")
async def api_pause(request: Request):
    """Pause the periodic check: {"minutes": N}; 0 = until resumed."""
    body = await json_dict(request)
    minutes = body.get("minutes", 0)
    if type(minutes) is not int or not 0 <= minutes <= 7 * 24 * 60:
        raise HTTPException(400, i18n.t("error.invalid_value", field="minutes"))
    state.pause(minutes)
    journal.add("normal", "journal.paused" if minutes else "journal.paused_forever", icon="power", minutes=minutes)
    return state.poll_info()


@app.delete("/api/pause")
async def api_resume():
    state.resume()
    journal.add("normal", "journal.resumed", icon="power")
    return state.poll_info()
