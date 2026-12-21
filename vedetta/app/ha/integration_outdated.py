# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""The notice for an old Home Assistant integration "Vedetta" (the two dashboard cards), under the Supervisor.

Since the app no longer writes the configuration of Home Assistant, the integration is updated by the separate app "Vedetta cards", which
the person must start once. Whoever updated Vedetta but not that app keeps the old integration, and nothing tells them. The integration
says which version it is in the header X-Vedetta-Integration-Version of every call (the one of 1.3.0 sends none): note_request() sees it
on a call that already passed the key (never before) and, when the integration is older than the app, asks Home Assistant for ONE
persistent notification with a fixed id ("update Vedetta cards, start it once, restart Home Assistant").
Cheap by design: the cards poll every few seconds, so the first thing note_request() does is a comparison of two numbers (Docker, then
the clock window); the WebSocket is used at most once per THROTTLE_S, in the background, and a failure is logged, never raised. A
version nobody can read (a development copy, an odd header) is not called old. In Docker nothing is sent: there is no Supervisor, the
folder is copied by the person or by the app itself (DOCKER.md).
Nothing here commands a device: it only asks Home Assistant to show a message."""
import asyncio
import re
import time

from .. import i18n, runtime
from ..applog import logger
from . import ha_notify

VERSION_HEADER = "X-Vedetta-Integration-Version"          # what the integration sends (integration/vedetta/const.py)
NOTIFICATION_ID = "vedetta_integration_outdated"
THROTTLE_S = 24 * 3600
_now = time.monotonic
_last: float | None = None
_tasks: set = set()


def _numbers(version: str | None) -> tuple | None:
    """The leading numbers of a version ("1.3.0" -> (1, 3, 0)), None when there are none."""
    match = re.match(r"\s*(\d+(?:\.\d+)*)", version or "")
    return tuple(int(n) for n in match.group(1).split(".")) if match else None


def is_outdated(header: str | None, current: str | None) -> bool:
    """Pure: True when the integration (its header, None when it sends none) is older than the app. A value nobody can read gives False,
    except a missing header: that is the integration of 1.3.0."""
    app = _numbers(current)
    if app is None:
        return False
    if not (header or "").strip():
        return True
    seen = _numbers(header)
    return seen is not None and seen < app


def notification(lang: str | None) -> dict:
    """The persistent notification of Home Assistant (a fixed id: the next one replaces this one)."""
    tr = lambda key: i18n.translate(i18n.normalize(lang), key)      # noqa: E731
    return {"type": "call_service", "domain": "persistent_notification", "service": "create",
            "service_data": {"notification_id": NOTIFICATION_ID, "title": tr("integration.outdated_title"), "message": tr("integration.outdated_message")}}


def note_request(header: str | None, current: str | None) -> None:
    """Called for a call of the integration that passed the key, with its version header and the version of the app. Sync and cheap; the
    sending (at most once per THROTTLE_S) runs in the background."""
    global _last
    if runtime.is_docker():
        return
    now = _now()
    if _last is not None and now - _last < THROTTLE_S:
        return
    if not is_outdated(header, current):
        return
    _last = now
    task = asyncio.create_task(_send())
    _tasks.add(task)
    task.add_done_callback(_tasks.discard)


async def _send() -> None:
    try:
        await ha_notify.send([notification(i18n.system_language())])
    except Exception as exc:          # Home Assistant busy or refusing: the log keeps the reason, the next window asks again
        logger.warning("Home Assistant integration is old: the notice was not sent (%s: %s)", type(exc).__name__, exc)


def reset() -> None:
    """For the tests: forget the window."""
    global _last
    _last = None
