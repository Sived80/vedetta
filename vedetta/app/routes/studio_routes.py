# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""The Studio (alpha): the read-only record of what Vedetta really does on the network (studio_events.py), for the Studio page.
Only a GET: the Studio never changes anything. The record runs only while the setting "studio" is on."""
import time

from fastapi import APIRouter

from .. import studio_events
from ..storage import settings

router = APIRouter()
studio_events.use_setting(lambda: settings.load().get("studio"))


@router.get("/api/studio/events")
async def api_studio_events(after: int = 0):
    """The events newer than the id `after` (0 = all those kept), oldest first; "on" says whether the record is running; "now" is the clock
    of the record, so a phone whose clock is a few seconds off still plays every event at its time."""
    return {"on": studio_events.enabled(), "now": round(time.time(), 3), "events": studio_events.since(max(0, after))}
