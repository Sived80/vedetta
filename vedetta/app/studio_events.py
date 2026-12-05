# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""The Studio's record of what Vedetta really does on the network (alpha): one small event for each question Vedetta asks a device
and each message it hears, with the real times. The Studio page draws only these events: nothing is invented.

Rules:
  - a read-only tap: the places that talk to devices call note() AFTER their own work, with the times they already measured; note() never
    raises, never waits and changes nothing they return;
  - zero cost when the Studio is off: note() returns at once (the setting is read at most every few seconds, through a reader that a
    higher layer gives with use_setting(); this module imports nothing);
  - bounded: the last MAX_EVENTS events of the last MAX_AGE_S seconds, in memory only (lost at restart, never in an export).

An event: {"ts": send time (epoch s), "end": answer or give-up time, "kind": ping|arp|nmap|mdns|ssdp|dhcp|ha|internet|rtsp|onvif|web|api|snmp|upnp|wol, "proto": the protocol,
"ip": the address (or "" for the whole network), "dir": "out" (Vedetta asked) | "in" (the device spoke) | "pair" (asked and answered),
"ms": the measured time or None, "result": answered|timeout|found|none|heard, "label": a short text (what was asked, what came back), "ips": for a sweep, the addresses that answered}.
Granularity is honest: a ping is one question and its answer; a nmap run is ONE block with its duration and result (Vedetta does not see
its single packets)."""
import threading
import time
from collections import deque

MAX_EVENTS = 10000         # a few MB at most; on a busy network this is the last hour or so, not the whole day
MAX_AGE_S = 24 * 3600
SETTING_TTL_S = 5.0          # how long the read setting is trusted

_events: deque = deque(maxlen=MAX_EVENTS)
_lock = threading.Lock()
_reader = None               # callable() -> bool, given by the settings layer
_cache = {"on": False, "at": 0.0}
_seq = [0]


def use_setting(reader) -> None:
    """The function that says whether the Studio is on (the setting "studio"); read again at most every SETTING_TTL_S."""
    global _reader
    _reader = reader
    _cache["at"] = 0.0


def enabled(now: float | None = None) -> bool:
    if _reader is None:
        return False
    now = time.monotonic() if now is None else now
    if now - _cache["at"] >= SETTING_TTL_S:
        try:
            _cache["on"] = bool(_reader())
        except Exception:      # noqa: BLE001  a broken settings file must never break a probe: the Studio just stays quiet
            _cache["on"] = False
        _cache["at"] = now
    return _cache["on"]


def now() -> float:
    """The clock of the record (epoch seconds). Callers take their times from here, not from their own `time`: a test that replaces a
    module's clock then sees exactly the same calls with the Studio on or off."""
    return time.time()


def note(kind: str, proto: str, ip: str, *, ts: float | None = None, end: float | None = None, ms: float | None = None,
         result: str = "heard", direction: str = "pair", label: str = "", ips: list | None = None, took_s: float | None = None) -> None:
    """Record one event (epoch seconds). Without `ts` the event is stamped now; with `took_s` it is a block that ends now and lasted that
    long. A no-op when the Studio is off."""
    if not enabled():
        return
    if ts is None:
        end = now()
        ts = end - took_s if took_s is not None else end
    with _lock:
        _seq[0] += 1
        _events.append({"id": _seq[0], "ts": round(ts, 3), "end": round(end if end is not None else ts, 3), "kind": kind, "proto": proto,
                        "ip": ip or "", "dir": direction, "ms": None if ms is None else round(ms, 1), "result": result, "label": label[:120],
                        **({"ips": list(ips)[:1024]} if ips is not None else {})})


async def timed(kind: str, proto: str, ip: str, job, *, found=bool, ips_of=None, label: str = ""):
    """Await `job` (a coroutine) and return or raise exactly what it does; with the Studio on, record it as ONE block from the moment it
    started to the moment it ended. A question to one device is "answered" when `found(result)` is true and "timeout" (no answer) when it is
    not; a question to the whole network ("" for `ip`) is "found" or "none", with `ips_of(result)` the addresses that answered. A failing
    `found` or `ips_of` costs only the detail, never the result."""
    if not enabled():
        return await job
    sent = now()
    try:
        out = await job
    except BaseException:
        note(kind, proto, ip, ts=sent, end=now(), result="timeout" if ip else "none", label=label)
        raise
    end = now()
    try:
        ok, ips = bool(found(out)), (list(ips_of(out)) if ips_of else None)
    except Exception:          # noqa: BLE001  the record is a detail: a strange result never breaks the caller
        ok, ips = False, None
    if ip:
        note(kind, proto, ip, ts=sent, end=end, ms=(end - sent) * 1000 if ok else None, result="answered" if ok else "timeout", label=label)
    else:
        note(kind, proto, "", ts=sent, end=end, result="found" if ok else "none", label=label, ips=ips)
    return out


def since(after_id: int = 0, now: float | None = None) -> list[dict]:
    """The events newer than `after_id`, oldest first, without those older than MAX_AGE_S."""
    now = time.time() if now is None else now
    with _lock:
        while _events and now - _events[0]["ts"] > MAX_AGE_S:
            _events.popleft()
        return [dict(e) for e in _events if e["id"] > after_id]


def clear() -> None:
    """For the tests."""
    with _lock:
        _events.clear()
        _seq[0] = 0
