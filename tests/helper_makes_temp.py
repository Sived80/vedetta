# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""Not a test: tests/check_run_tests_cleans_temp.py runs it through tools/run_test.py. It makes a temporary folder and a temporary file and leaves them."""
import os
import tempfile

folder = tempfile.mkdtemp()
with open(os.path.join(folder, "x"), "w", encoding="utf-8") as f:
    f.write("1")
tempfile.NamedTemporaryFile(delete=False).close()
