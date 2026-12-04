# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""An air conditioner's Wi-Fi adapter (issue #95, invented names and addresses) declares the DNS-SD service _daikin._tcp, the one its maker's
local API publishes: it is an air conditioner, also when its name is only a serial number and its ports say nothing else.
    python tools/run_test.py check_daikin_service_kind.py"""
import os
import sys
import tempfile

os.environ.setdefault("VEDETTA_DATA_DIR", tempfile.mkdtemp())
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "vedetta"))
from app.ha import ha_data  # noqa: E402

adapter = {"id": "a1", "ip": "192.0.2.41", "mac": "02:00:5e:10:00:41", "name": "900000123", "vendor": "Acme Metering",
           "scanned_ports": [{"label": "7 · echo", "confirmed": True}, {"label": "80 · http", "confirmed": False}],
           "extra": {"mdns_services": "_daikin._tcp"}}
assert ha_data.effective_kind(adapter) == "aircon", (ha_data.effective_kind(adapter), ha_data.type_scores(adapter))
assert ha_data.infer_type(adapter) != "audio", ha_data.type_scores(adapter)
print("type", ha_data.infer_type(adapter))
print("ALL OK")
