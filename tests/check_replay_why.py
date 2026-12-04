# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""tools/replay_exports.py --why: the clues behind the group of a device, the strongest first, read from the real ha_type_evidence of the working copy; which
cards are asked for (part of the name, or the exact address). The device is made up."""
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
os.environ.setdefault("VEDETTA_DATA_DIR", tempfile.mkdtemp(prefix="replay-why-"))
import replay_exports as rx  # noqa: E402

failed = []


def check(label, got, want):
    if got != want:
        failed.append("%s: got %r, expected %r" % (label, got, want))


ha, evidence = rx.load_code(ROOT / "vedetta")
check("the clues come from the same load as the classifier", evidence is not None and hasattr(evidence, "type_evidence"), True)
device = {"id": "d1", "ip": "192.0.2.41", "name": "adapter-41", "extra": {"mdns_services": "_daikin._tcp"}, "scanned_ports": [], "ha_registry": None}
lines = rx.why(evidence, device, None)
check("one line per clue, never empty", bool(lines), True)
points = [int(line.split()[0]) for line in lines if line[:3].strip().isdigit()]
check("the strongest first", points, sorted(points, reverse=True))
check("a version without the list says so", rx.why(None, device, None), ["(this version has no list of clues)"])
check("asked by part of the name", rx._asked({"name": "Adapter-41", "ip": "192.0.2.41"}, ["adapter"]), True)
check("asked by the exact address only", (rx._asked({"name": "x", "ip": "192.0.2.41"}, ["192.0.2.41"]), rx._asked({"name": "x", "ip": "192.0.2.4"}, ["192.0.2.41"])), (True, False))
check("nothing asked", rx._asked({"name": "x", "ip": "192.0.2.41"}, []), False)

if failed:
    print("FAILED:\n  " + "\n  ".join(failed))
    sys.exit(1)
print("OK: the clues of --why")
