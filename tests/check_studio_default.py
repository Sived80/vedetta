# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""The Engine room (setting "studio") is on by default and records from the start of Vedetta; on a computer below the minimum Home Assistant
recommends (2 GB of memory, 2 processors) it starts off. A choice the person saved is kept either way. The memory and the processors are
made up here (hardware.py reads /proc/meminfo and the processor count)."""
import json
import os
import sys
import tempfile
from pathlib import Path

os.environ["VEDETTA_DATA_DIR"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "vedetta"))
from app import hardware  # noqa: E402
from app.storage import settings  # noqa: E402

failed = []


def check(label, got, want):
    if got != want:
        failed.append("%s: got %r, expected %r" % (label, got, want))


GIB = 1024 ** 3


def machine(memory, cpus):
    hardware.memory_bytes = lambda: memory
    hardware.processors = lambda: cpus


def saved(data):
    path = Path(settings.SETTINGS_PATH)
    if data is None:
        path.unlink(missing_ok=True)
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data), encoding="utf-8")


machine(4 * GIB, 4)
saved(None)
check("enough memory and processors, nothing saved: on", settings.load()["studio"], True)
saved({"alerts": True})
check("a settings file without the key (any 1.1 install): on", settings.load()["studio"], True)

machine(1 * GIB, 4)
check("1 GB of memory: off", settings.load()["studio"], False)
machine(4 * GIB, 1)
check("one processor: off", settings.load()["studio"], False)
machine(None, None)
check("nothing can be read (not Linux, a closed container): on, as a normal computer", settings.load()["studio"], True)
check("the reading itself never raises", hardware.poor(), False)

machine(1 * GIB, 1)
saved({"studio": True})
check("a poor computer, but the person turned it on: on", settings.load()["studio"], True)
machine(8 * GIB, 8)
saved({"studio": False})
check("a rich computer, but the person turned it off: off", settings.load()["studio"], False)

machine(1 * GIB, 4)
saved(None)
settings.update({"alerts": False})
check("saving another setting on a poor computer keeps it off", settings.load()["studio"], False)

machine(1900 * 1024 ** 2, 2)
check("the memory a 2 GB board reports (a little under 2 GiB) is not poor", hardware.poor(), False)

if failed:
    print("FAILED:\n  " + "\n  ".join(failed))
    sys.exit(1)
print("ALL OK")
