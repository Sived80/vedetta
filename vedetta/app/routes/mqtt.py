# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""Status and configuration API for MQTT publishing (GET/POST /api/mqtt).
The password is accepted on write but is never returned."""
from fastapi import APIRouter, Depends, HTTPException, Request

from .. import i18n
from ..storage import settings
from .bodies import json_dict, request_language
from ..ha.mqtt_ha import service

router = APIRouter(dependencies=[Depends(request_language)])

# short name in the request body -> settings.json key
_FIELDS = {"enabled": "mqtt_enabled", "host": "mqtt_host", "port": "mqtt_port",
           "user": "mqtt_user", "password": "mqtt_password"}


@router.get("/api/mqtt")
async def api_mqtt_get():
    return service.status()


@router.post("/api/mqtt")
async def api_mqtt_set(request: Request):
    body = await json_dict(request)
    # password absent or null = the saved one is kept; "" = cleared
    changes = {full: body[short] for short, full in _FIELDS.items()
               if short in body and not (short == "password" and body[short] is None)}
    try:
        settings.mqtt_update(changes)
    except ValueError as exc:
        raise HTTPException(400, i18n.t("error.invalid_value", field=str(exc)))
    except OSError:
        raise HTTPException(500, i18n.t("error.save_failed"))
    await service.reconfigure()
    return service.status()
