# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""The routes of the cards: add the devices found, check one again (presence, deep search), choose by hand (name, brand, type, the switches
of the card), wake one (Wake-on-LAN), delete, ignore or forget one."""
import asyncio
import ipaddress
import re
import time

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse

from .. import cardlink_cycle, i18n, inventory_view, quiet, studio_events
from ..applog import logger
from ..ha.mqtt_ha import service as mqtt_service
from ..networks import registry
from ..recognition import naming
from ..scan import pipeline, scan_common, scanner, touch_policy, wol
from ..scan.rescan import rescan_device
from ..sse import SSE_HEADERS, _sse, until_stopping
from ..state import state
from ..storage import blocklist, devices_config, ignored_cards, journal, newdevices, removed_cards
from ..storage.history import history
from .bodies import json_dict, list_field, request_language
from .choices import check_choice
from .scan_routes import SCAN_INFO_KEYS


router = APIRouter(dependencies=[Depends(request_language)])


@router.post("/api/devices/add")
async def api_devices_add(request: Request):
    """The cards made, and every candidate left out with its reason (SKIP_REASONS), in the order sent: the page says what it did not add and why."""
    body = await json_dict(request)
    candidates = list_field(body, "devices", dict)
    refusals = [_refusal(c) for c in candidates]
    to_add = [_entry_of(c) for c, why in zip(candidates, refusals) if not why]
    try:
        added = devices_config.add_devices(to_add)
    except Exception:
        logger.exception("Error adding devices: %s", [c.get("ip") for c in to_add])
        raise HTTPException(500, i18n.t("error.save_failed"))
    skipped = _skipped(candidates, refusals, added)
    if added:
        await _settle_added(added)
    if skipped:
        logger.info("Not added %d devices: %s", len(skipped), ", ".join("%s (%s)" % (s["ip"], s["reason"]) for s in skipped))
    return {"added": added, "skipped": skipped}


def _skipped(candidates: list[dict], refusals: list, added: list[dict]) -> list[dict]:
    """{ip, reason} for every candidate that did not become a card, in the order sent; one that could be added and was not had its address taken
    by a card already there, or by the same address earlier in the list ("exists")."""
    made = {d["ip"] for d in added}
    out = []
    for c, why in zip(candidates, refusals):
        if not why and c["ip"] in made:
            made.discard(c["ip"])
            continue
        out.append({"ip": c["ip"] if isinstance(c.get("ip"), str) else "", "reason": why or "exists"})
    return out


SKIP_REASONS = ("exists", "invalid", "off_limits")


def _refusal(c: dict) -> str | None:
    """Why a candidate may not become a card: "invalid" (not an IPv4 address), "off_limits" (an address that may not be touched, K9a); None if it may."""
    if not scanner.is_valid_ipv4(c.get("ip", "")):
        return "invalid"
    return None if registry.may_add(c["ip"]) else "off_limits"


def _new_device_entry(c: dict) -> dict | None:
    """The entry to add for one candidate of the search: only the allowed fields, cleaned; None if its address is not valid or may not be touched."""
    return None if _refusal(c) else _entry_of(c)


def _entry_of(c: dict) -> dict:
    """The entry of a candidate that may be added (_refusal said None)."""
    entry = {"ip": c["ip"], "adapter": c.get("adapter") if c.get("adapter") in ("shelly_gen1", "generic") else "generic"}
    if c.get("name"):
        entry["name"] = str(c["name"])[:80]
    if c.get("name_source") in ("user", *naming.PRIORITY):
        entry["name_source"] = c["name_source"]
    port = scan_common.valid_port(c.get("port"))     # a bad or no-talk port is left out: the default stays
    if port:
        entry["port"] = port
    keep = _kept_scan_info(c.get("scan_info"))
    if keep:
        entry["scan_info"] = keep
    return entry


def _kept_scan_info(info) -> dict:
    """What the search has already learned about the device (server and web title): short texts for these keys, and whether the device is slow (a
    boolean: the next search skips the all-ports pilot test, which takes 14-16 s on a small device)."""
    if not isinstance(info, dict):
        return {}
    kept = {k: str(info[k])[:200] for k in SCAN_INFO_KEYS if info.get(k)}
    if info.get("slow_scan"):
        kept["slow_scan"] = True
    if ports := _kept_ports(info.get("ports")):
        kept["ports"] = ports
    return kept


_PORT_CATEGORIES = {"media", "print", "vpn", "mail", "web", "remote", "iot", "infra", "file", "db", "other"}   # as scan_format writes them
_MAX_KEPT_PORTS = 100


def _kept_ports(ports) -> list[dict]:
    """The ports the search saw, in the shape scan_format writes them (the list comes back from the page: only a port number, a short label and booleans are taken, a bad entry is dropped).
    `scanned_at` is not kept with them: it means that the deep search read the ports and services, and that search still runs."""
    if not isinstance(ports, list):
        return []
    kept = []
    for p in ports:
        if not isinstance(p, dict) or scan_common.port_number(p) is None:
            continue
        item = {"label": str(p["label"])[:80], "confirmed": bool(p.get("confirmed")), "category": p.get("category") if p.get("category") in _PORT_CATEGORIES else "other"}
        if "web_ui" in p:
            item.update(web_ui=bool(p["web_ui"]), web_scheme="https" if p.get("web_scheme") == "https" else "http")
        kept.append(item)
        if len(kept) == _MAX_KEPT_PORTS:
            break
    return kept


async def _settle_added(added: list[dict]) -> None:
    """The new cards: log, journal, read each one at once and tell the new-devices watch (a just-added 'new' MAC becomes 'known')."""
    logger.info("Added %d devices: %s", len(added), ", ".join(d["ip"] for d in added))
    for d in added:
        journal.add("normal", "journal.added", icon="plus-circle", name=d.get("name") or d["ip"], ip=d["ip"])
    await asyncio.gather(*(state.refresh_device(d["id"]) for d in added))
    await state.check_new_devices()


@router.post("/api/devices/{device_id}/wake")
async def api_device_wake(device_id: str):
    """Wake-on-LAN: magic packet in broadcast (ports 9 and 7)."""
    device = next((d for d in devices_config.load_devices() if d["id"] == device_id), None)
    if device is None:
        raise HTTPException(404, i18n.t("error.device_not_found"))
    mac = await _wake_mac(device_id, device)
    if not wol.is_valid_mac(mac):
        raise HTTPException(400, i18n.t("error.no_mac"))
    sent = await asyncio.to_thread(wol.send, mac, await _broadcast_targets())
    if not sent:
        raise HTTPException(500, i18n.t("error.send_failed"))
    logger.info("Wake-on-LAN sent to %s (%s)", device.get("name") or device["ip"], mac)
    studio_events.note("wol", "wol", device.get("ip") or "", result="sent", direction="out")   # one packet, no answer by design
    # The packet gets no reply: we check whether the device turns on within 2 minutes and, if so,
    # we remember that wake-up works (wol_ok), so the button stays offered for that device.
    asyncio.create_task(_watch_wake(device_id))
    return {"sent": True}


async def _wake_mac(device_id: str, device: dict) -> str | None:
    """The MAC to wake. A powered-off device no longer shows it to the probe: fall back to the last MAC seen in the history, then to the one known for its IP."""
    mac = (state.devices.get(device_id) or {}).get("mac") or device.get("mac")
    if not wol.is_valid_mac(mac):
        mac = await asyncio.to_thread(history.last_mac, device_id)
    if not wol.is_valid_mac(mac):
        known = await asyncio.to_thread(history.known_all)
        mac = next((m for m, r in known.items() if r["ip"] == device["ip"]), None)
    return mac


async def _broadcast_targets() -> list[str]:
    targets = ["255.255.255.255"]
    try:
        subnet, _ = await registry.main()
        targets.append(str(ipaddress.ip_network(subnet).broadcast_address))
    except Exception:  # noqa: S110  the plain broadcast address is still there
        pass
    return targets


async def _watch_wake(device_id: str) -> None:
    try:
        for _ in range(24):
            await asyncio.sleep(5)
            if (state.devices.get(device_id) or {}).get("online"):
                await asyncio.to_thread(devices_config.set_override, device_id, "wol_ok", "1")
                logger.info("Wake-on-LAN worked on %s: wake remembered", device_id)
                return
    except Exception:
        logger.exception("Wake check failed for %s", device_id)


@router.post("/api/devices/{device_id}/rename")
async def api_device_rename(device_id: str, request: Request):
    body = await json_dict(request)
    name = str(body.get("name", "")).strip()[:80]
    if not name:
        raise HTTPException(400, i18n.t("error.invalid_name"))
    port = body.get("port")
    if port is not None:
        port = scan_common.valid_port(port)
        if port is None:
            raise HTTPException(400, i18n.t("error.invalid_port"))
    # mobile: true/false = explicit user choice, absent/null = goes back
    # to being decided by the name (see probe.py).
    mobile = body.get("mobile")
    mobile = bool(mobile) if isinstance(mobile, bool) else None
    try:
        updated = devices_config.update_device(device_id, name, port, mobile)
    except Exception:
        logger.exception("Error renaming %s", device_id)
        raise HTTPException(500, i18n.t("error.save_failed"))
    if not updated:
        raise HTTPException(404, i18n.t("error.device_not_found"))
    logger.info("Renamed %s -> \"%s\" (port %s)", device_id, name, updated.get("port"))
    await state.refresh_device(device_id)
    return updated


_bg_tasks: set = set()


@router.post("/api/devices/{device_id}/override")
async def api_device_override(device_id: str, request: Request):
    """Brand and/or type chosen by hand ("brand", "type"); null = back to automatic."""
    body = await json_dict(request)
    updated = _set_switches(device_id, body)
    if "focus" in body:
        updated = _set_focus(device_id, body) or updated
    updated = _set_texts(device_id, body) or updated
    updated = _set_quiet(device_id, body) or updated
    updated = _set_brand_type(device_id, body) or updated
    if not updated:
        raise HTTPException(404, i18n.t("error.device_not_found"))
    logger.info("Manual choice on %s: %s", device_id, _logged(body))
    # The device is read again behind the answer (a probe over the network takes seconds): the page already shows the choice,
    # and the card is sent again to it (event) as soon as the reading is done.
    _bg(state.refresh_device(device_id))
    return {"ok": True}


def _bg(coro) -> None:
    """Runs a coroutine behind the answer, keeping it alive and logging its failure."""
    task = asyncio.create_task(coro)
    _bg_tasks.add(task)

    def done(t):
        _bg_tasks.discard(t)
        if not t.cancelled() and t.exception():
            logger.error("Background update failed: %s", t.exception())
    task.add_done_callback(done)


_WEB_URL = re.compile(r"https?://[^\s<>\"'`]+", re.IGNORECASE)


def _web_url(value) -> str | None:
    """Only an http or https address, without spaces or quotes, at most WEB_URL_MAX characters (never javascript: or a file: on the button
    that opens it); empty = none. Anything else: 400, nothing changed."""
    text = str(value or "").strip()
    if not text:
        return None
    if len(text) > devices_config.WEB_URL_MAX or not _WEB_URL.fullmatch(text):
        raise HTTPException(400, i18n.t("error.invalid_web_url"))
    return text


# The on/off choices of a card: the field and what "on" is saved as (off = no field)
#   ha_share: share with Home Assistant; watch: "tell me if it disappears" (sentinel_view);
#   no_touch: "don't touch" (#118), only watched, never asked anything (scan/touch_policy); off = back to automatic
_SWITCHES = (("ha_share", "1"), ("watch", "1"), ("no_touch", "on"))


def _set_switches(device_id: str, body: dict):
    updated = None
    for field, on in _SWITCHES:
        if field in body:
            updated = devices_config.set_override(device_id, field, on if body[field] is True else None) or updated
    if "ha_share" in body:
        mqtt_service.refresh()
    return updated


def _set_focus(device_id: str, body: dict):
    """"Device under examination": its card, history and a note go in the export for analysis. Returns what set_override returned (truthy = found)."""
    if body["focus"] is not True:
        updated = devices_config.set_override(device_id, "focus", None)
        devices_config.set_override(device_id, "focus_note", None)
        return updated
    others = [d for d in devices_config.load_devices() if d.get("focus") and d["id"] != device_id]
    if len(others) >= devices_config.FOCUS_MAX:
        raise HTTPException(409, i18n.t("error.too_many_flagged"))
    note = str(body.get("focus_note") or "").strip()[:devices_config.FOCUS_NOTE_MAX] or None
    updated = devices_config.set_override(device_id, "focus", "1")
    devices_config.set_override(device_id, "focus_note", note)
    return updated


def _set_texts(device_id: str, body: dict):
    """The web address written by hand (#104; empty = back to the one Vedetta found) and the free note of the card (#88; empty = no note)."""
    updated = None
    if "web_url" in body:
        updated = devices_config.set_override(device_id, "web_url", _web_url(body.get("web_url")))
    if "note" in body:
        note = str(body.get("note") or "").strip()[:devices_config.NOTE_MAX] or None
        updated = devices_config.set_override(device_id, "note", note) or updated
    return updated


def _set_quiet(device_id: str, body: dict):
    """The quiet time of a watched card (1.3, quiet.py): "quiet_for" a pause (seconds of quiet.PAUSES_S, "back", null = none) and "quiet_hours"
    its fixed window (null = none). A wrong value: 400, nothing changed."""
    try:
        until = quiet.until_from(body["quiet_for"], time.time()) if "quiet_for" in body else None
        hours = quiet.hours_from(body["quiet_hours"]) if "quiet_hours" in body else None
    except ValueError:
        raise HTTPException(400, i18n.t("error.invalid_quiet"))
    updated = devices_config.set_override(device_id, "quiet_until", until) if "quiet_for" in body else None
    if "quiet_hours" in body:
        updated = devices_config.set_override(device_id, "quiet_hours", hours) or updated
    return updated


def _logged(body: dict) -> dict:
    """What the log tells of a choice: never the note or the address, only that they changed."""
    return ({k: body[k] for k in ("brand", "type", "family", "kind", "ha_share", "focus", "watch", "no_touch", "quiet_for", "quiet_hours") if k in body}
            | {k: "…" for k in ("note", "web_url") if k in body})


def _set_brand_type(device_id: str, body: dict):
    """Brand, type, family (inside the smart home or printer group) and/or finer kind (its icon) chosen by hand; empty = back to automatic. Returns True when the device was
    found by any of the changes."""
    updated = None
    for key, field in (("brand", "brand_user"), ("type", "type_user"), ("family", "family_user"), ("kind", "kind_user")):
        if key not in body:
            continue
        value = str(body[key]).strip()[:40] if body[key] else None
        check_choice(key, value)
        updated = devices_config.set_override(device_id, field, value) or updated
    return updated


@router.delete("/api/devices/{device_id}")
async def api_device_delete(device_id: str, ignore: bool = False, forget: bool = False):
    gone = state.devices.get(device_id) or {}
    card = _configured_card(device_id)
    macs = _card_macs(device_id, card, gone)
    if ignore:
        await _remember_ignored(device_id)
    elif not forget:
        await asyncio.to_thread(removed_cards.keep, card, macs)
    _delete_config(device_id)
    if forget:       # with ignore too (#118): the entry of the ignored list stays, the card's history goes
        await asyncio.to_thread(_forget_card, device_id, macs)
    logger.info("Deleted %s", device_id)
    journal.add("normal", "journal.ignored" if ignore else "journal.removed", icon="eye-off" if ignore else "close-circle",
                name=gone.get("name") or gone.get("ip") or device_id, ip=gone.get("ip") or "-")
    state.remove(device_id)
    return {"ok": True}


def _configured_card(device_id: str) -> dict:
    card = next((d for d in devices_config.load_devices() if d["id"] == device_id), None)
    if not card:
        raise HTTPException(404, i18n.t("error.device_not_found"))
    return card


def _delete_config(device_id: str) -> None:
    try:
        removed = devices_config.remove_device(device_id)
    except Exception:
        logger.exception("Error deleting %s", device_id)
        raise HTTPException(500, i18n.t("error.delete_failed"))
    if not removed:
        raise HTTPException(404, i18n.t("error.device_not_found"))


def _card_macs(device_id: str, card: dict, gone: dict) -> set[str]:
    """The MAC on the card and the MAC linked to it both identify the copy."""
    macs = {m for m in (newdevices.normalize_mac(card.get("mac")), newdevices.normalize_mac(gone.get("mac")),
                        newdevices.normalize_mac(state._last_mac.get(device_id))) if m}
    return macs | inventory_view.linked_macs([card])


def _forget_card(device_id: str, macs: set[str]) -> None:
    """Forget the saved card and its history, while keeping ignored MAC rows untouched."""
    removed_cards.drop(device_id)
    history.purge_devices([device_id])
    rows = history.known_all()
    for mac in macs:
        row = rows.get(mac)
        if row and row["status"] == "known":
            history.known_set(mac, row["first_seen"], row["ip"], row["vendor"], row["hostname"], "new")


async def _remember_ignored(device_id: str) -> None:
    """Before deleting it: what we know about the device is needed to recognize it later."""
    known = state.devices.get(device_id) or next((d for d in devices_config.load_devices() if d["id"] == device_id), None) or {}   # not read yet (a restart)
    name = None if known.get("name") == known.get("ip") else known.get("name")
    mac = known.get("mac") or state._last_mac.get(device_id)
    if known.get("ip"):
        await asyncio.to_thread(blocklist.add_host, known["ip"], mac, name, f"{known.get('name') or known['ip']} · {known['ip']}")
        await asyncio.to_thread(_keep_copy, device_id, blocklist.choose(known["ip"], mac, name))


def _keep_copy(device_id: str, entry: tuple[str, str]) -> None:
    """A copy of the card goes with its entry of the ignored list: «Restore» gives the card back as it was (its name, its choices, its history)."""
    item_id = blocklist.find(*entry)
    if not item_id:
        return
    card = next((d for d in devices_config.load_devices() if d["id"] == device_id), None)
    if card:
        ignored_cards.keep(item_id, card)


@router.post("/api/devices/rescan")
async def api_devices_rescan(request: Request):
    """Re-run a deep scan (services, web page title) on the
    devices chosen by the user. Slow on purpose: it must be launched by hand,
    not on every automatic refresh. Streaming (SSE): one event per completed
    device, to show the real progress in the pop-up."""
    body = await json_dict(request)
    ids = set(list_field(body, "ids", str))
    devices = await _local_devices_of(ids)
    logger.info("Deep search started on %d devices: %s", len(devices), ", ".join(d["ip"] for d in devices))
    state.rescan_started([d["id"] for d in devices])
    batch = await _prepare_batch_or_release(devices)
    tasks = _start_rescans(devices, batch)
    return StreamingResponse(until_stopping(_rescan_stream(devices, tasks)), media_type="text/event-stream", headers=SSE_HEADERS)


async def _local_devices_of(ids: set) -> list[dict]:
    """The chosen devices that are on the local network."""
    devices = [d for d in devices_config.load_devices() if d["id"] in ids]
    local_ips = set(await registry.allowed([d["ip"] for d in devices]))
    return [d for d in devices if d["ip"] in local_ips]


async def _prepare_batch_or_release(devices: list[dict]):
    """The deep profile's batch functions (mDNS, SSDP: a single broadcast for the whole LAN) must be run only once, not repeated for every device."""
    try:
        return await pipeline.prepare_batch("deep", [d["ip"] for d in touch_policy.touchable(devices)])
    except Exception:
        for d in devices:
            state.rescan_finished(d["id"])
        raise


def _start_rescans(devices: list[dict], batch) -> list:
    """One task per device. They are created here and not in the generator: if the browser changes page the stream is interrupted but the scans carry on to the end."""
    async def rescan_one(d: dict) -> dict:
        try:
            await rescan_device(d, batch)
        except Exception:
            logger.exception("%s (%s) scan failed", d["ip"], d.get("name") or d["ip"])
        finally:
            state.rescan_finished(d["id"])
        return d

    tasks = [asyncio.create_task(rescan_one(d)) for d in devices]
    for task in tasks:
        state.track(task)
    return tasks


async def _rescan_stream(devices: list[dict], tasks: list):
    total = len(devices)
    yield _sse({"type": "total", "total": total})
    done = 0
    for task in asyncio.as_completed(tasks):
        d = await task
        done += 1
        yield _sse({"type": "progress", "done": done, "total": total, "name": d.get("name") or d["ip"], "id": d["id"]})
    logger.info("Deep search completed (%d devices)", total)
    yield _sse({"type": "complete", "rescanned": total})


@router.get("/api/devices/{device_id}/relink")
async def api_device_relink_offer(device_id: str):
    """Whether the card offers the gesture "this is a new device" (1.0 step P5): linked, offline, and one other device answers its address."""
    device = state.devices.get(device_id)
    if device is None:
        raise HTTPException(404, i18n.t("error.device_not_found"))
    return {"offer": _relink_offered(device_id, device)}


@router.post("/api/devices/{device_id}/relink")
async def api_device_relink(device_id: str):
    """The gesture "this is a new device": the card follows the device that now answers its address; id, name and history stay."""
    device = state.devices.get(device_id)
    if device is None:
        raise HTTPException(404, i18n.t("error.device_not_found"))
    if not _relink_offered(device_id, device) or not cardlink_cycle.relink(device_id):
        raise HTTPException(409, i18n.t("error.not_offered"))
    logger.info("Card %s: link moved to the new device (user action)", device_id)
    state.trigger(reason="relink")
    return {"ok": True}


def _relink_offered(device_id: str, device: dict) -> bool:
    return not device.get("online") and cardlink_cycle.relink_offer(device_id) is not None


@router.get("/api/devices/{device_id}/presence")
async def api_device_presence(device_id: str):
    device = state.devices.get(device_id)
    if device is None:
        raise HTTPException(404, i18n.t("error.device_not_found"))
    now = time.time()
    day, week = await asyncio.gather(
        asyncio.to_thread(history.presence_segments, device_id, now - 86400, now),
        asyncio.to_thread(history.presence_segments, device_id, now - 7 * 86400, now),
    )
    return {
        "name": device["name"],
        "online": device["online"],
        "last_seen": device.get("last_seen"),
        "windows": {"24h": day, "7d": week},
    }
