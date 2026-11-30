# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""Night-time maintenance of the service: at night (the hour follows the Home Assistant time zone) it runs the deep search again on the devices that were never analysed or not
for a long time, and refreshes the table of manufacturer prefixes. nightly_loop is the background task, run_nightly is one pass."""
import asyncio
import os
import time
from datetime import datetime

from .storage import devices_config
from .ha import ha_tz
from .scan import pipeline, touch_policy
from .applog import logger
from .storage.history import history
from .networks import registry
from .scan.rescan import rescan_device
from .recognition import oui_update

NIGHT_HOUR = 3    # local time of Home Assistant (ha_tz), unless the night_hour option says another


def night_hour() -> int:
    """The hour of the nightly maintenance: the night_hour option (0-23), else NIGHT_HOUR."""
    raw = os.environ.get("VEDETTA_NIGHT_HOUR", "").strip()
    return int(raw) if raw.isdigit() and int(raw) < 24 else NIGHT_HOUR
STALE_DAYS = 7


def last_deep_attempt(device: dict) -> float:
    """When the deep search last ran on the device: a real result (scanned_at) or an attempt that found nothing."""
    info = device.get("scan_info") or {}
    return max(info.get("scanned_at", 0) or 0, info.get("deep_empty_at", 0) or 0)


def never_analysed() -> int | None:
    """How many devices that may be searched never had a deep search (None when it cannot be told); one only watched never will (#86).
    The number of both exports."""
    try:
        return sum(1 for d in touch_policy.touchable(devices_config.load_devices()) if not last_deep_attempt(d))
    except Exception:
        return None


async def run_nightly() -> None:
    """Rescan devices with data older than STALE_DAYS (or never
    scanned), one at a time so as not to compete for the container's CPU."""
    stale = await _stale_local_devices()
    logger.info("Manutenzione notturna: %d dispositivi da sottoporre alla ricerca approfondita", len(stale))

    if stale:
        await _rescan_stale(stale)

    removed = await asyncio.to_thread(history.prune)
    logger.info("Manutenzione notturna completata (%d eventi vecchi rimossi dallo storico)", removed)
    forgotten = await asyncio.to_thread(history.known_prune)
    if forgotten:
        logger.info("Manutenzione notturna: %d MAC privati senza scheda e assenti da 30 giorni dimenticati", forgotten)

    await _update_mac_prefixes()


async def _stale_local_devices() -> list[dict]:
    """The configured devices whose last deep search is older than STALE_DAYS and that are on the local network."""
    cutoff = time.time() - STALE_DAYS * 86400
    stale = [
        d for d in touch_policy.touchable(devices_config.load_devices())     # one that is only watched is never searched (#86)
        if last_deep_attempt(d) < cutoff
    ]
    local = set(await registry.allowed([d["ip"] for d in stale])) if stale else set()
    return [d for d in stale if d["ip"] in local]


async def _rescan_stale(stale: list[dict]) -> None:
    """Deep search of each device, one at a time; a failure on one device does not stop the others."""
    # Batch functions of the deep profile (mDNS, SSDP...) run only once.
    batch = await pipeline.prepare_batch("deep", [d["ip"] for d in touch_policy.touchable(stale)])    # no unicast query to a device that must not be touched
    for device in stale:
        try:
            await rescan_device(device, batch)
        except Exception:
            logger.exception("Manutenzione notturna: scansione fallita per %s", device["ip"])


async def _update_mac_prefixes() -> None:
    """MAC prefix database: if automatic update is enabled, every 30 days."""
    try:
        if await asyncio.to_thread(oui_update.auto_update_enabled) and await asyncio.to_thread(oui_update.is_due):
            await asyncio.to_thread(oui_update.update)
    except Exception as exc:
        logger.warning("Manutenzione notturna: aggiornamento prefissi MAC non riuscito (%s)", exc)


def is_night(now: datetime) -> bool:
    return now.hour == night_hour()


async def nightly_loop() -> None:
    while True:
        await asyncio.sleep(60)
        try:
            await ha_tz.refresh()
            now = ha_tz.now()
            if not is_night(now):
                continue
            today = now.date().isoformat()
            if await asyncio.to_thread(history.meta_get, "last_nightly") == today:
                continue
            # Marked before starting: a restart during the night does not redo it.
            await asyncio.to_thread(history.meta_set, "last_nightly", today)
            await run_nightly()
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Manutenzione notturna fallita")
