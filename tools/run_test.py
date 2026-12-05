# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""Runs ONE test by hand with its own temporary data folder (VEDETTA_DATA_DIR), the way tools/run_tests.py runs all of them: a test started with plain `python tests/check_x.py` and no folder writes into
vedetta/config, the folder of the developer. Usage:  python tools/run_test.py check_lifecycle.py"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

from run_tests import test_folders

ROOT = Path(__file__).resolve().parent.parent

if len(sys.argv) != 2:
    sys.exit("usage: python tools/run_test.py check_name.py")
base, folders = test_folders()      # its data folder and its own temporary folder, removed at the end (tools/run_tests.py)
try:
    code = subprocess.run([sys.executable, "-B", str(ROOT / "tests" / sys.argv[1])], cwd=ROOT / "vedetta", env={"VEDETTA_MODE": "addon", **os.environ, **folders}).returncode      # as under the Supervisor unless the caller says docker
finally:
    shutil.rmtree(base, ignore_errors=True)
sys.exit(code)
