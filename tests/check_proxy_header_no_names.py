# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""The login through a reverse proxy never writes a user name, nor the list of its proxies, in a log (code scanning #9, #10): the log of the app goes into the exports, and
the masking knows the names of the devices and the emails, not the user names of a proxy. The start-up line says how many users are
allowed, and a refused user is told without the name. Made-up names only.
    python tests/check_proxy_header_no_names.py"""
import io
import logging
import os
import sys
from contextlib import redirect_stdout

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "vedetta"))
from app.auth import header  # noqa: E402

os.environ.update({"VEDETTA_AUTH_HEADER": "Remote-User", "VEDETTA_TRUSTED_PROXIES": "127.0.0.1, 198.51.100.7", "VEDETTA_PEER_KEPT": "1",
                   "VEDETTA_AUTH_USERS": "zelda.quarry, yorick-unique"})
out = io.StringIO()
with redirect_stdout(out):
    assert header.main() == 0
line = out.getvalue()
assert "zelda" not in line and "yorick" not in line and "2 users" in line, line
assert "198.51.100.7" not in line and "2 trusted proxies" in line, ("the addresses stay in the configuration (code scanning #10)", line)

logged = []


class Grab(logging.Handler):
    def emit(self, record):
        logged.append(record.getMessage())


header.logger.addHandler(Grab())
scope = {"type": "http", "headers": [(b"remote-user", b"xavier.stranger")]}
assert header.user(scope, "127.0.0.1") is None
assert logged and not any("xavier" in m for m in logged), logged
print("ALL OK")
