# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""A test run by tools/run_tests.py (or tools/run_test.py) leaves nothing in the temporary folder of the computer: the folders a test makes for itself with
tempfile go into a temporary folder of that test (TMP, TEMP, TMPDIR), removed with its data folder when it ends. Before, every tempfile.mkdtemp() of every test
stayed in the system's temporary folder: after some weeks, more than a million entries, and making one folder there took a fifth of a second."""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import run_tests  # noqa: E402

failed = []


def check(label, got, want):
    if got != want:
        failed.append("%s: got %r, expected %r" % (label, got, want))


MAKES_TEMP = ("import os, tempfile; d = tempfile.mkdtemp(); open(os.path.join(d, 'x'), 'w').write('1'); tempfile.NamedTemporaryFile(delete=False).close();"
              "print(os.environ['VEDETTA_DATA_DIR'])")

outer = tempfile.mkdtemp(prefix="vedetta-check-temp-")
saved = {k: os.environ.get(k) for k in ("TMP", "TEMP", "TMPDIR")}
try:
    for k in saved:
        os.environ[k] = outer
    tempfile.tempdir = None             # the runner's own folders go where the computer's temporary folder is now
    name, code, tail, _ = run_tests.run_one("makes-temp", [sys.executable, "-c", MAKES_TEMP])
    check("the test ran", (code, tail), (0, ""))
    check("run_tests: nothing left in the temporary folder of the computer", sorted(os.listdir(outer)), [])

    code = subprocess.run([sys.executable, "-B", str(ROOT / "tools" / "run_test.py"), "helper_makes_temp.py"], cwd=ROOT, env={**os.environ},
                          capture_output=True, text=True).returncode
    check("run_test: the helper ran", code, 0)
    check("run_test: nothing left in the temporary folder of the computer", sorted(os.listdir(outer)), [])
finally:
    for k, v in saved.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v
    tempfile.tempdir = None
    shutil.rmtree(outer, ignore_errors=True)

if failed:
    print("FAILED:\n  " + "\n  ".join(failed))
    sys.exit(1)
print("OK: a test leaves nothing in the temporary folder of the computer")
