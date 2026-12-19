# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""sse: moved out of main.py (see tools/split_module.py)."""
import asyncio
import json
import signal
import threading
import weakref


def _sse(payload: dict) -> str:
    return f"data: {json.dumps(payload)}\n\n"


# Without these headers some browsers/proxies may buffer the response
# instead of delivering it a piece at a time, defeating the streaming.
SSE_HEADERS = {"Cache-Control": "no-cache", "Connection": "keep-alive", "X-Accel-Buffering": "no"}

KEEPALIVE = ": keepalive\n\n"      # an SSE comment: the browser's reader skips it (only "data: " lines are events)


async def with_keepalive(stream, every: float):
    """The items of the async generator `stream`, with a KEEPALIVE line whenever the next one takes longer than `every` seconds: a silent stream is
    kept open through proxies, and the page can tell a slow search from a lost connection. Closing this generator closes `stream` too."""
    pending: list = []          # the task reading the next item, for the cleanup
    try:
        async for item in _paced(stream, every, pending):
            yield item
    finally:
        await _stop(pending, stream)


async def _paced(stream, every: float, pending: list):
    while True:
        if not pending:
            pending.append(asyncio.ensure_future(anext(stream)))
        done, _ = await asyncio.wait(pending, timeout=every)
        if not done:
            yield KEEPALIVE
            continue
        task = pending.pop()
        if isinstance(task.exception(), StopAsyncIteration):
            return
        yield task.result()


async def _stop(pending: list, stream) -> None:
    """The read still waiting is cancelled (the search stream sees its own cancellation), then the stream is closed."""
    for task in pending:
        task.cancel()
    await asyncio.gather(*pending, return_exceptions=True)
    await stream.aclose()


# Stopping with the page open: its live streams never end by themselves, and uvicorn waits for them before the lifespan shutdown (where
# Vedetta saves and writes "clean" in run.json). SIGTERM marks the service as stopping and every stream wrapped in until_stopping ends at
# once, with a proper end of the response; --timeout-graceful-shutdown (run.sh, docker-run.sh) only remains for a request that hangs.
_stopping = {"on": False}
_events: "weakref.WeakKeyDictionary[asyncio.AbstractEventLoop, asyncio.Event]" = weakref.WeakKeyDictionary()   # one per event loop (tests run many)
_STOP_SIGNALS = tuple(getattr(signal, name) for name in ("SIGTERM", "SIGINT", "SIGBREAK") if hasattr(signal, name))


def mark_stopping() -> None:
    _stopping["on"] = True
    for event in list(_events.values()):
        event.set()


def is_stopping() -> bool:
    return _stopping["on"]


def _event() -> asyncio.Event:
    loop = asyncio.get_running_loop()
    event = _events.get(loop)
    if event is None:
        event = _events[loop] = asyncio.Event()
    if _stopping["on"]:
        event.set()
    return event


def watch_stop_signals() -> None:
    """Called in the lifespan start, inside uvicorn's own signal handling: each stop signal first marks the service as stopping, then goes
    on to the handler uvicorn set. Outside the main thread (a test client) signals cannot be watched, and nothing changes."""
    _stopping["on"] = False         # a new start (tests start and stop the app many times in one process)
    if threading.current_thread() is not threading.main_thread():
        return
    loop = asyncio.get_running_loop()
    for sig in _STOP_SIGNALS:
        previous = signal.getsignal(sig)
        if callable(previous):
            signal.signal(sig, _chained(loop, previous))


def _chained(loop, previous):
    def handler(sig, frame):
        loop.call_soon_threadsafe(mark_stopping)
        previous(sig, frame)
    return handler


async def until_stopping(stream):
    """The items of the async generator `stream` until the service starts stopping: then the response ends, as when the page goes away."""
    pending: list = []
    stop = asyncio.ensure_future(_event().wait())
    try:
        async for item in _until(stream, stop, pending):
            yield item
    finally:
        stop.cancel()
        await _stop(pending, stream)


async def _until(stream, stop, pending: list):
    while not stop.done():
        if not pending:
            pending.append(asyncio.ensure_future(anext(stream)))
        await asyncio.wait([pending[0], stop], return_when=asyncio.FIRST_COMPLETED)
        if not pending[0].done():
            return
        task = pending.pop()
        if isinstance(task.exception(), StopAsyncIteration):
            return
        yield task.result()
