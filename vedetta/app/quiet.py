# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""Quiet time of a watched card (1.3, decision B): while it lasts, the card going away sends no "down" (sentinel: it waits, and goes out
after the usual delay if the card is still away when the quiet ends) and is not "gone silent" in the summary of the night.

Two choices saved with the card (devices.yaml): `quiet_until` a pause, an instant or "back" (until the card is back: sentinel_view ends it),
and `quiet_hours` one fixed window {"days": [0..6, Monday = 0], "from": "HH:MM", "to": "HH:MM"} in the time zone of Home Assistant. A window
whose end is before its start crosses midnight, and belongs to the day it starts (Friday 23:00-07:00 ends on Saturday morning). Pure."""
import re
from datetime import datetime

BACK = "back"
PAUSES_S = (3600, 8 * 3600)          # the pauses the card offers: 1 hour, 8 hours (and "until it is back")
_HHMM = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)$")


def until_from(value, now: float):
    """The `quiet_until` to save for what the page sent: a pause of PAUSES_S seconds from now, "back", or None (no pause). ValueError otherwise."""
    if value is None:
        return None
    if value == BACK:
        return BACK
    if isinstance(value, int) and not isinstance(value, bool) and value in PAUSES_S:
        return float(now + value)
    raise ValueError("pause")


def hours_from(value) -> dict | None:
    """The `quiet_hours` to save: the days sorted and once each, the times as HH:MM; None removes it. ValueError on anything else."""
    if value is None:
        return None
    if not isinstance(value, dict) or not isinstance(value.get("days"), list):
        raise ValueError("hours")
    days = sorted({d for d in value["days"] if isinstance(d, int) and not isinstance(d, bool) and 0 <= d <= 6})
    start, end = _minutes(value.get("from")), _minutes(value.get("to"))
    if not days or len(days) != len(set(value["days"])) or start == end:
        raise ValueError("hours")
    return {"days": days, "from": _hhmm(start), "to": _hhmm(end)}


def _minutes(text) -> int:
    match = _HHMM.match(text) if isinstance(text, str) else None
    if not match:
        raise ValueError("time")
    return int(match.group(1)) * 60 + int(match.group(2))


def _hhmm(minutes: int) -> str:
    return "%02d:%02d" % divmod(minutes, 60)


def in_hours(hours: dict, local: datetime) -> bool:
    """`local` (a time in the zone of Home Assistant) falls in the window; a window crossing midnight counts for the day it starts."""
    try:
        start, end, days = _minutes(hours["from"]), _minutes(hours["to"]), set(hours["days"])
    except (KeyError, TypeError, ValueError):
        return False
    now, today = local.hour * 60 + local.minute, local.weekday()
    if start < end:
        return today in days and start <= now < end
    return (today in days and now >= start) or ((today - 1) % 7 in days and now < end)


def active(card: dict, now: float, local: datetime) -> bool:
    """The card is quiet now: a pause not over yet, or inside its window."""
    until = card.get("quiet_until")
    if until == BACK or (isinstance(until, (int, float)) and not isinstance(until, bool) and now < until):
        return True
    hours = card.get("quiet_hours")
    return isinstance(hours, dict) and in_hours(hours, local)
