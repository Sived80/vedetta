# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""A Zigbee coordinator on the LAN (issue #95, invented names and addresses) declares the DNS-SD service _zigbee-coordinator._tcp: it is a hub
(group router), also when its name says "dongle" (a word of the streaming sticks) and its network card is a chip of an IoT platform.
    python tools/run_test.py check_zigbee_coordinator_kind.py"""
import os
import sys
import tempfile

os.environ.setdefault("VEDETTA_DATA_DIR", tempfile.mkdtemp())
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "vedetta"))
from app.ha import ha_data  # noqa: E402


def port(label, confirmed=True):
    return {"label": label, "confirmed": confirmed}


# 1) the declared Zigbee coordinator service beats the word "dongle"
coordinator = {"id": "z1", "ip": "192.0.2.31", "mac": "02:00:5e:10:00:31", "name": "Acmezig Dongle-M_1A2B", "vendor": "Espressif Inc.",
               "scanned_ports": [port("80 · http"), port("6638 · unknown", False)],
               "extra": {"mdns_services": "_http._tcp, _zigbee-coordinator._tcp", "http_title": "Acmezig Dongle-M"}}
assert ha_data.infer_type(coordinator) == "router", ha_data.type_scores(coordinator)
assert ha_data.effective_kind(coordinator) == "hub", ha_data.effective_kind(coordinator)
# the word alone still says streaming: only the declared service changes the answer
stick = {"id": "s1", "ip": "192.0.2.32", "name": "Living Room Streaming Dongle"}
assert ha_data.infer_type(stick) == "media", ha_data.type_scores(stick)
print("ALL OK")
