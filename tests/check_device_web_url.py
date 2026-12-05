# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""The web address of a card written by hand (#104: a reverse proxy, a page on another port): only http or https, at most WEB_URL_MAX characters,
an empty one removes it, anything else (javascript:, a bare word) is refused with 400 and changes nothing. The card carries it to the page
(the «open web interface» button uses it); the export «for me» keeps it; the export for the developer never has it (a domain names its
owner): not on the cards, not in the file of the cards, not on a flagged card. Addresses and names are made up."""
import io
import json
import os
import sys
import tempfile
import zipfile
from pathlib import Path

import yaml
from fastapi import FastAPI
from fastapi.testclient import TestClient

os.environ.setdefault("VEDETTA_DATA_DIR", tempfile.mkdtemp())
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "vedetta"))
from app import paths  # noqa: E402
from app.export import export_engine as E, inventory  # noqa: E402
from app.ha import ha_data, ha_registry  # noqa: E402
from app.routes import device_routes  # noqa: E402
from app.scan import dhcp, mdns_listener  # noqa: E402
from app.state import state  # noqa: E402
from app.storage import devices_config  # noqa: E402
from app.storage import history as history_mod  # noqa: E402
from app.storage.history import History  # noqa: E402

failed = []


def check(label, got, want):
    if got != want:
        failed.append("%s: got %r, expected %r" % (label, got, want))


tmp = Path(tempfile.mkdtemp())
paths.DATA_DIR = tmp
devices_config.DEVICES_PATH = tmp / "devices.yaml"
devices_config.CONFIG_DIR = tmp
(tmp / "devices.yaml").write_text(yaml.safe_dump({"devices": [{"id": "d1", "ip": "192.168.77.21", "adapter": "ping", "name": "Plug one"}]}), encoding="utf-8")
H = History(tmp / "vedetta.db")
history_mod.history = H
device_routes.history = H
state.devices.clear()
state.devices["d1"] = {"id": "d1", "ip": "192.168.77.21", "mac": "3c:22:fb:00:00:31", "name": "Plug one", "extra": {}, "scanned_ports": [], "online": True}
dhcp.seen.clear(); mdns_listener.by_mac.clear(); mdns_listener.by_ip.clear()
ha_registry._state["by_mac"] = {}; ha_registry._state["by_ip"] = {}


async def no_refresh(device_id, force=False):
    return None


state.refresh_device = no_refresh
app = FastAPI()
app.include_router(device_routes.router)
client = TestClient(app)

# --- saving
URL = "https://vedetta-qx7.example.net/ui"
def saved():
    return next(d for d in devices_config.load_devices() if d["id"] == "d1")


for bad in ("javascript:alert(1)", "ftp://192.168.77.21", "printer page", "https://" + "a" * devices_config.WEB_URL_MAX, "https://exa mple.net"):
    r = client.post("/api/devices/d1/override", json={"web_url": bad})
    check("refused: " + bad[:30], (r.status_code, "web_url" in saved()), (400, False))
r = client.post("/api/devices/d1/override", json={"web_url": "  " + URL + "  "})
check("an https address is saved, trimmed", (r.status_code, saved().get("web_url")), (200, URL))
client.post("/api/devices/d1/override", json={"web_url": "http://192.168.77.21:8080"})
check("http with a port too", saved().get("web_url"), "http://192.168.77.21:8080")
client.post("/api/devices/d1/override", json={"web_url": ""})
check("empty removes it", "web_url" in saved(), False)
client.post("/api/devices/d1/override", json={"web_url": URL})
check("the card carries it to the page", ha_data.compact_device(state.devices["d1"], saved()).get("web_url"), URL)


def files_of(blob):
    z = zipfile.ZipFile(io.BytesIO(blob))
    return {n: z.read(n).decode("utf-8", "replace") for n in z.namelist() if not n.endswith(".db")}


devices_config.set_override("d1", "focus", "1")              # flagged for the report too: its card goes in focus.json
me = files_of(E.build("me", None, None))
check("export for me: in the file of the cards", "vedetta-qx7" in me.get("data/devices.yaml", ""), True)
check("export for me: on the card", "vedetta-qx7" in me.get("state/devices_compact.json", ""), True)
dev = files_of(E.build("dev", None, None))
leaks = sorted(n for n, text in dev.items() if "vedetta-qx7" in text)
check("export for the developer: the address nowhere, also for a flagged card", leaks, [])
check("the flagged card is in the export", any(n.endswith("focus.json") for n in dev), True)
check("export for the developer: the file of the cards is still there", "data/devices.yaml" in dev, True)

if failed:
    print("FAILED:\n  " + "\n  ".join(failed))
    sys.exit(1)
print("ALL OK")
