# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""The hint "a secret file keeps it out of `docker inspect`" is for Docker only. In the Home Assistant app run.sh hands the password of the
MQTT service over as a variable (there is no other way, and nobody can choose one), so the hint was a false warning at every start of
every app with MQTT (#125 export). Now: a secret taken from a variable is told only in Docker; an unreadable secret file is still told
everywhere. All values invented."""
import os
import sys
import tempfile

os.environ["VEDETTA_DATA_DIR"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "vedetta"))
from app import runtime  # noqa: E402

failed = 0


def check(cond: bool, msg: str) -> None:
    global failed
    print(("ok: " if cond else "FAILED: ") + msg)
    if not cond:
        failed += 1


def taken(mode: str) -> tuple[str | None, list]:
    """The secret and what was said about it, in the given mode, from a plain variable."""
    os.environ["VEDETTA_MODE"] = mode
    os.environ["VEDETTA_MQTT_PASSWORD"] = "pw-invented-1"
    os.environ.pop("VEDETTA_MQTT_PASSWORD_FILE", None)
    runtime._warned.clear()
    said: list = []
    return runtime.secret("mqtt_password", said.append), said


value, said = taken("addon")
check(value == "pw-invented-1", "the app still gets the password from the variable")
check(said == [], "the app says nothing about `docker inspect`: %s" % said)

value, said = taken("docker")
check(value == "pw-invented-1" and len(said) == 1 and "docker inspect" in said[0], "Docker still gets the hint")

os.environ["VEDETTA_MODE"] = "addon"
runtime._warned.clear()
folder = tempfile.mkdtemp()
os.environ["VEDETTA_MQTT_PASSWORD_FILE"] = folder       # a folder: reading it fails, like a file that cannot be read
said = []
runtime.secret("mqtt_password", said.append)
check(not any("docker inspect" in s for s in said), "no Docker hint in the app either when the file is missing")

print("FAILED: %d" % failed if failed else "ALL OK")
sys.exit(1 if failed else 0)
