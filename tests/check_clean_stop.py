# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""Stopping the app with the page open must still close Vedetta properly (the lifespan shutdown: DHCP memory, cards, run.json).
The page keeps a live stream open (/api/ha/events). Without a limit uvicorn waits for it to close ("Waiting for connections to
close") and the container is killed first: the Supervisor of Home Assistant gave it about five seconds (s6 sends SIGTERM, waits
S6_KILL_GRACETIME, 3 s by default, then SIGKILL), and the next start said "Previous run stopped WITHOUT a clean shutdown".
- uvicorn, started with the arguments of run.sh and of docker-run.sh, closes an open stream and runs the lifespan shutdown within
  a few seconds of SIGTERM;
- SIGTERM ends the streams of the page by themselves (app/sse.py): no "Exception in ASGI application" in the log of the app;
- every live stream of the routes goes through until_stopping, and the lifespan watches the stop signals;
- the image leaves s6 and the Supervisor enough time for that shutdown.
    python tests/check_clean_stop.py"""
import os
import re
import shlex
import signal
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "vedetta"
BUDGET_S = 3.0          # from SIGTERM to the end of the lifespan shutdown (s6 kills after 3 s by default)
failed = 0


def check(ok, what):
    global failed
    if not ok:
        failed += 1
        print("FAIL: " + what)


FAKE = r'''
import asyncio, os, sys
sys.path.insert(0, os.environ["CLEAN_STOP_APP"])
from app.sse import until_stopping, watch_stop_signals
from contextlib import asynccontextmanager
from starlette.applications import Starlette
from starlette.responses import StreamingResponse
from starlette.routing import Route

MARK = os.environ["CLEAN_STOP_MARK"]

@asynccontextmanager
async def lifespan(app):
    watch_stop_signals()                # as main.py does
    yield
    with open(MARK, "w") as f:          # what Vedetta does last: lifecycle.stop writes "clean" in run.json
        f.write("clean")

async def events():
    while True:                         # like /api/ha/events: a stream that ends only when the page goes away
        yield "event: ping\ndata: x\n\n"
        await asyncio.sleep(0.2)

async def stream(request):
    return StreamingResponse(until_stopping(events()), media_type="text/event-stream")

app = Starlette(routes=[Route("/events", stream)], lifespan=lifespan)
'''


def uvicorn_args(script: str) -> list[str]:
    """The arguments the script gives to uvicorn after the app, with its variables filled in by the test."""
    text = (APP / script).read_text(encoding="utf-8")
    match = re.search(r"-m uvicorn app\.main:app((?:[^\n]*\\\n)*[^\n]*)", text)
    if not match:
        return []
    return shlex.split(match.group(1).replace("\\\n", " "))


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def fill(args: list[str], port: int) -> list[str]:
    out, previous = [], None
    for arg in args:
        if previous == "--host":
            arg = "127.0.0.1"
        elif previous == "--port":
            arg = str(port)
        elif previous == "--log-level":
            arg = "warning"
        out.append(arg)
        previous = arg if arg.startswith("--") else None
    return out


def until(cond, seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(0.05)
    return False


def open_stream(port):
    """An open stream, as the page keeps it: the request is sent and the first event read."""
    sock = socket.create_connection(("127.0.0.1", port), timeout=5)
    sock.sendall(b"GET /events HTTP/1.1\r\nHost: localhost\r\nAccept: text/event-stream\r\n\r\n")
    data = b""
    while b"event: ping" not in data:
        chunk = sock.recv(4096)
        if not chunk:
            break
        data += chunk
    return sock, b"event: ping" in data


def stop_with_stream_open(script: str, work: Path) -> tuple[float | None, str]:
    """Seconds from SIGTERM to the lifespan shutdown (None when it does not come within 10 s), and the log of uvicorn."""
    port = free_port()
    mark = work / ("clean-" + script)
    (work / "fakeapp.py").write_text(FAKE, encoding="utf-8")
    cmd = [sys.executable, "-m", "uvicorn", "fakeapp:app", "--app-dir", str(work)] + fill(uvicorn_args(script), port)
    env = {**os.environ, "CLEAN_STOP_MARK": str(mark), "CLEAN_STOP_APP": str(APP)}
    log = work / ("log-" + script)
    kwargs = {} if os.name != "nt" else {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
    proc = subprocess.Popen(cmd, env=env, stdout=log.open("w"), stderr=subprocess.STDOUT, **kwargs)  # noqa: S603
    sock = None
    try:
        if not until(lambda: _answers(port), 20):
            check(False, "%s: the test server starts" % script)
            return None, ""
        sock, ok = open_stream(port)
        check(ok, "%s: the stream is open before the stop" % script)
        began = time.monotonic()
        proc.send_signal(signal.SIGTERM if os.name != "nt" else signal.CTRL_BREAK_EVENT)
        took = time.monotonic() - began if until(mark.exists, 10) else None
        proc.wait(timeout=10) if took is not None else None
        return took, log.read_text(encoding="utf-8", errors="replace")
    finally:
        if sock:
            sock.close()
        if proc.poll() is None:
            proc.kill()
        proc.wait(timeout=10)


def _answers(port):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.5):
            return True
    except OSError:
        return False


# ---- 1) the image leaves time for the shutdown: s6 waits S6_KILL_GRACETIME after SIGTERM, the Supervisor `timeout` seconds
docker = (APP / "Dockerfile").read_text(encoding="utf-8")
grace = re.search(r"S6_KILL_GRACETIME=(\d+)", docker)
check(grace and int(grace.group(1)) >= 10000, "the Dockerfile gives s6 at least 10 s after SIGTERM (S6_KILL_GRACETIME)")
config = (APP / "config.yaml").read_text(encoding="utf-8")
timeout = re.search(r"^timeout:\s*(\d+)", config, re.M)
check(timeout and grace and int(timeout.group(1)) * 1000 > int(grace.group(1)),
      "the Supervisor waits longer than s6 before it kills the app (config.yaml timeout)")

# ---- 2) every live stream ends when the service stops
routes = APP / "app" / "routes"
for path in sorted(routes.glob("*.py")):
    for line in path.read_text(encoding="utf-8").splitlines():
        if "StreamingResponse(" in line and "text/event-stream" in line:
            check("StreamingResponse(until_stopping(" in line, "%s: the live stream ends when Vedetta stops: %s" % (path.name, line.strip()))
main = (APP / "app" / "main.py").read_text(encoding="utf-8")
lifespan = main.split("async def lifespan", 1)[-1]
check("watch_stop_signals()" in lifespan.split("yield", 1)[0], "the lifespan start watches the stop signals")

# ---- 3) with a stream open, SIGTERM still ends in a lifespan shutdown, quickly
with tempfile.TemporaryDirectory() as tmp:
    for name in ("run.sh", "docker-run.sh"):
        check(uvicorn_args(name), "%s starts uvicorn with app.main:app" % name)
        took, log = stop_with_stream_open(name, Path(tmp))
        check(took is not None and took <= BUDGET_S,
              "%s: with a stream open the lifespan shutdown comes within %.0f s of SIGTERM (%s)"
              % (name, BUDGET_S, "never" if took is None else "%.1f s" % took))
        check("ERROR" not in log and "Traceback" not in log, "%s: the stop leaves no error in the log of the app: %r" % (name, log[-600:]))

if failed:
    print("%d FAILED" % failed)
    sys.exit(1)
print("check_clean_stop: ok")
