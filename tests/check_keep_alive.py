# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""keep-alive.sh starts Vedetta again in the same container when /healthz stops answering. Before, run.sh stopped the app and left the
restart to the watchdog of the Supervisor: with the watchdog off (the default of the debug copy, and of many installs) a host that froze
for a few minutes left Vedetta stopped until someone started it by hand.
- a server that hangs (/healthz fails three times in a row) is stopped and started again, with one line in the log;
- a server that ends by itself ends the script with its exit code, as before (the Supervisor or Docker see it);
- SIGTERM (the container stopping) stops the server and the script;
- run.sh and docker-run.sh both start uvicorn through it.
    python tests/check_keep_alive.py"""
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "vedetta"
SCRIPT = APP / "keep-alive.sh"
failed = 0


def check(ok, what):
    global failed
    if not ok:
        failed += 1
        print("FAIL: " + what)


# ---- 1) the start scripts use it
check(SCRIPT.exists(), "vedetta/keep-alive.sh exists")
for name in ("run.sh", "docker-run.sh"):
    text = (APP / name).read_text(encoding="utf-8")
    check("exec /keep-alive.sh /opt/venv/bin/python -m uvicorn" in text, "%s starts uvicorn through keep-alive.sh" % name)
    check('kill "$$"' not in text, "%s no longer stops the whole app when /healthz does not answer" % name)
docker = (APP / "Dockerfile").read_text(encoding="utf-8")
check("keep-alive.sh" in docker.split("COPY run.sh", 1)[-1].split("\n", 1)[0] and "/keep-alive.sh" in docker,
      "the Dockerfile copies keep-alive.sh next to run.sh and makes it executable")

SH = shutil.which("sh")
CURL = shutil.which("curl")
if not SCRIPT.exists() or not SH or not CURL:
    print("%d FAILED" % (failed or 1))
    sys.exit(1)
# Windows (Git sh): the restart and the exit code are checked the same way; SIGTERM to the script cannot be sent there (the CI on Linux
# and WSL check it).
POSIX = os.name != "nt"

FAKE = r'''
import http.server, os, signal, sys
work = sys.argv[1]
with open(os.path.join(work, "starts"), "a") as f:
    f.write("%d\n" % os.getpid())
if os.environ.get("FAKE_EXIT"):
    sys.exit(int(os.environ["FAKE_EXIT"]))
if os.environ.get("FAKE_DEAF"):
    signal.signal(signal.SIGTERM, signal.SIG_IGN)        # a hung event loop does not end on SIGTERM either
hang = os.path.join(work, "hang")
if os.path.exists(hang):
    os.remove(hang)                                      # a new start answers again

class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(503 if os.path.exists(hang) else 200)
        self.end_headers()
    def log_message(self, *a):
        pass

http.server.HTTPServer(("127.0.0.1", int(os.environ["VEDETTA_PORT"])), H).serve_forever()
'''


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def starts(work):
    p = work / "starts"
    return [int(x) for x in p.read_text().split()] if p.exists() else []


def until(cond, seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(0.1)
    return False


def alive(pid):
    """The server is a child of the script, not of this test: a zombie waiting for the script counts as gone."""
    if not POSIX:
        import ctypes
        k = ctypes.windll.kernel32
        h = k.OpenProcess(0x1000, False, pid)          # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        code = ctypes.c_ulong()
        k.GetExitCodeProcess(h, ctypes.byref(code))
        k.CloseHandle(h)
        return code.value == 259                          # STILL_ACTIVE
    try:
        return Path("/proc/%d/stat" % pid).read_text().rsplit(")", 1)[1].split()[0] != "Z"
    except OSError:
        return False


def end_all(pids):
    for pid in pids:
        try:
            os.kill(pid, signal.SIGKILL if POSIX else signal.SIGTERM)    # on Windows os.kill ends the process
        except OSError:
            pass


def start(work, **extra):
    env = {**os.environ, "VEDETTA_PORT": str(free_port()), "VEDETTA_WATCH_GRACE": "1", "VEDETTA_WATCH_EVERY": "1",
           "VEDETTA_WATCH_FAILS": "2", "VEDETTA_WATCH_KILL_AFTER": "2", **extra}
    fake = work / "fake.py"
    fake.write_text(FAKE)
    return subprocess.Popen([SH, str(SCRIPT), sys.executable, str(fake), str(work)], env=env,  # noqa: S603
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)


with tempfile.TemporaryDirectory() as tmp:
    # ---- 2) a hang: stopped and started again, in the same script
    work = Path(tmp) / "hang"
    work.mkdir()
    proc = start(work)
    check(until(lambda: len(starts(work)) == 1, 10), "the server starts")
    time.sleep(1.5)
    check(len(starts(work)) == 1 and proc.poll() is None, "a server that answers is left alone")
    first = starts(work)[0]
    (work / "hang").write_text("")
    check(until(lambda: len(starts(work)) == 2, 15), "a server whose /healthz fails is started again")
    check(not alive(first), "the hung server is gone")
    check(proc.poll() is None, "the script keeps running")
    # ---- 3) SIGTERM: everything ends
    if POSIX:
        proc.send_signal(signal.SIGTERM)
    else:
        end_all(starts(work))
        proc.terminate()
    try:
        out, _ = proc.communicate(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
        out, _ = proc.communicate()
        check(False, "SIGTERM ends the script")
    check(out.count("Vedetta does not answer: started again") == 1, "one line in the log for the restart: %r" % out)
    check(not alive(starts(work)[-1]), "SIGTERM ends the server too")

    # ---- 4) a server that does not end on SIGTERM is killed
    work = Path(tmp) / "deaf"
    work.mkdir()
    proc = start(work, FAKE_DEAF="1")
    check(until(lambda: len(starts(work)) == 1, 10), "the deaf server starts")
    first = starts(work)[0]
    (work / "hang").write_text("")
    check(until(lambda: len(starts(work)) == 2, 20), "a hung server that ignores SIGTERM is killed and started again")
    check(not alive(first), "and it is gone")
    end_all(starts(work))                                # a deaf server would keep the script waiting for it after SIGTERM
    proc.send_signal(signal.SIGTERM) if POSIX else proc.terminate()
    try:
        proc.communicate(timeout=30)                     # 30 s: the suite runs in parallel, and a loaded Windows is slow to end processes
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.communicate(timeout=10)
        check(False, "the script ends once its server is gone")

    # ---- 5) a server that ends by itself: the script ends with its code, no restart
    work = Path(tmp) / "exit"
    work.mkdir()
    proc = start(work, FAKE_EXIT="3")
    try:
        proc.communicate(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.communicate()
    check(proc.returncode == 3, "a server that exits with 3 ends the script with 3 (%s)" % proc.returncode)
    check(len(starts(work)) == 1, "and it is not started again")

if failed:
    print("%d FAILED" % failed)
    sys.exit(1)
print("check_keep_alive: ok")
