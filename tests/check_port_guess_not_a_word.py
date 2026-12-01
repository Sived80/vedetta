# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""The name of a port that nmap did not probe is its guess from the port number (its table of services), not something the device said: it is
no word of the text the type is read from. A real export: an air conditioning adapter with port 7 open was labelled "7 · echo" (the echo
protocol, RFC 862) and became "Audio" because "echo" is also a smart speaker. The port number still counts (ports have their own table), and
the name of a port nmap really probed (a product it read) is still a word.
    python tests/check_port_guess_not_a_word.py"""
import os
import sys
import tempfile

os.environ["VEDETTA_DATA_DIR"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "vedetta"))
from app.ha import ha_data  # noqa: E402
from app.ha.ha_type_text import _blob  # noqa: E402

adapter = {"name": "Adapter-7", "ip": "192.168.77.40", "extra": {},
           "scanned_ports": [{"label": "7 · echo", "confirmed": False}, {"label": "80 · http", "confirmed": False}]}
text, tokens, ports = _blob(adapter)
assert "echo" not in tokens and "echo" not in text, text
assert ports == {7, 80}, ports
assert ha_data.infer_type(adapter) == "generic", ha_data.infer_type(adapter)

probed = {**adapter, "scanned_ports": [{"label": "8080 · Echo Dot web server", "confirmed": True}]}
assert "echo" in _blob(probed)[1], "the name of a probed port is still a word"
print("ALL OK")
