# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""A KNXnet/IP interface (issue #95, invented names and addresses; ISO/IEC 14543-3: port 3671, IANA "knx", nmap "efcp"; "KNX-IP Interface" in its
web title) is a smart home device, not generic: the standard port and the name of the standard, as for Modbus TCP.
    python tools/run_test.py check_knx_kind.py"""
import os
import sys
import tempfile

os.environ.setdefault("VEDETTA_DATA_DIR", tempfile.mkdtemp())
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "vedetta"))
from app.ha import ha_data  # noqa: E402


def port(label, confirmed=True):
    return {"label": label, "confirmed": confirmed}


# KNXnet/IP: the standard port and the name of the standard
knx = {"id": "k1", "ip": "192.0.2.33", "mac": "02:00:5e:10:00:33", "name": "192.0.2.33", "name_generated": True,
       "scanned_ports": [port("3671 · efcp"), port("8080 · http-proxy")],
       "extra": {"http_title": "Bus Room - KNX-IP Interface", "http_server": "DEFAULT IP PLATFORM"}}
assert ha_data.infer_type(knx) == "iot", ha_data.type_scores(knx)
# each clue alone still says smart home: the probed port, the word of the standard in the name
assert ha_data.infer_type({"id": "k2", "ip": "192.0.2.34", "scanned_ports": [port("3671 · efcp")]}) == "iot"
assert ha_data.infer_type({"id": "k3", "ip": "192.0.2.35", "name": "KNX bus hall"}) == "iot"
print("ALL OK")
