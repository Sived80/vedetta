# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""The integration of Home Assistant with Vedetta in Docker (no Supervisor): the page is on a port of the network, the key is the secret
VEDETTA_INTEGRATION_KEY. Home Assistant has no session and sends no Origin:
- with the key: /api/integration/cards and /check answer (no session, no same-origin, no X-Vedetta-Request needed);
- without it, with a wrong one, or with a key shorter than 24 characters set on the host: 401;
- the key opens nothing else (the rest of the API still wants the session);
- nothing is announced (no Supervisor); without the configuration of Home Assistant mounted at /homeassistant nothing is copied;
- with it mounted, the integration is copied there with link.json next to it (the address of Vedetta and the key): the integration offers
  Vedetta as discovered, as with the app; without a key set on the host, the key is made once and kept in /data.
Invented addresses only (192.0.2.x).
    python tools/run_test.py check_integration_docker.py"""
import os
import sys
import tempfile

os.environ.setdefault("VEDETTA_DATA_DIR", tempfile.mkdtemp())
os.environ["VEDETTA_MODE"] = "docker"
os.environ.pop("SUPERVISOR_TOKEN", None)
KEY = "docker-key-0123456789-abcdefghij"
os.environ["VEDETTA_INTEGRATION_KEY"] = KEY
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "vedetta"))
from fastapi.testclient import TestClient  # noqa: E402

from app import integration_key, netutil  # noqa: E402
from app.ha import integration_install, integration_link  # noqa: E402
from app.main import app  # noqa: E402
from app.state import state  # noqa: E402

failed = 0


def check(cond: bool, msg: str) -> None:
    global failed
    print(("ok: " if cond else "FAILED: ") + msg)
    failed += 0 if cond else 1


async def fake_net():
    return "192.0.2.0/24", "192.0.2.5"


netutil.get_local_network = fake_net
state.trigger = lambda force=False, reason="": None
web = TestClient(app, raise_server_exceptions=False, follow_redirects=False, base_url="http://192.0.2.200:8765")
GOOD = {"Authorization": "Bearer " + KEY}

check(web.get("/api/integration/cards").status_code == 401, "no key: 401")
check(web.get("/api/integration/cards", headers={"Authorization": "Bearer " + KEY[:-1]}).status_code == 401, "a wrong key: 401")
r = web.get("/api/integration/cards", headers=GOOD)
check(r.status_code == 200 and "devices" in r.json(), "the key, no session: the data (%s)" % r.status_code)
check(r.json().get("panel") is None, "in Docker there is no page in the sidebar of Home Assistant")
check(web.post("/api/integration/check", headers=GOOD).status_code == 200, "a POST from Home Assistant (no Origin, no X-Vedetta-Request): accepted with the key")
check(web.get("/api/ha/devices", headers=GOOD).status_code == 401, "the key opens nothing else")
check(web.post("/api/refresh", headers=GOOD).status_code in (401, 403), "not even a POST elsewhere")
os.environ["VEDETTA_INTEGRATION_KEY"] = "short-key"
check(integration_key.key() is None and web.get("/api/integration/cards", headers={"Authorization": "Bearer short-key"}).status_code == 401,
      "a key shorter than 24 characters is refused")
os.environ.pop("VEDETTA_INTEGRATION_KEY")
check(web.get("/api/integration/cards", headers=GOOD).status_code == 401, "no key set on the host: the integration cannot get in")
import json  # noqa: E402
from pathlib import Path  # noqa: E402
integration_link.HA_CONFIG = Path(tempfile.mkdtemp()) / "not-mounted"
integration_link.start()
check(integration_link._task is None, "Docker without the configuration of Home Assistant: nothing copied, nothing announced")

cfg = Path(tempfile.mkdtemp())
check(integration_link.docker_link(config=cfg, own="192.0.2.5", port="8765") == "installed", "the configuration mounted: the integration is copied")
dst = cfg / "custom_components" / "vedetta"
link = json.loads((dst / "link.json").read_text(encoding="utf-8")) if (dst / "link.json").is_file() else {}
made = integration_key.key()
check(link.get("url") == "http://192.0.2.5:8765" and link.get("key") == made and len(made or "") >= 24, "link.json: the address of Vedetta and the key made once: %r" % link)
check(web.get("/api/integration/cards", headers={"Authorization": "Bearer %s" % made}).status_code == 200, "that key opens the paths of the cards")
check(integration_install.tree_digest(dst) == integration_install.tree_digest(integration_link.SOURCE), "link.json is not part of the integration: the copy is still the same")
check(integration_link.docker_link(config=cfg, own="192.0.2.5", port="8765") == "same" and (dst / "link.json").is_file(), "the next start: nothing to copy, the link stays")
integration_link.docker_link(config=cfg, own="192.0.2.6", port="8765")
check(json.loads((dst / "link.json").read_text(encoding="utf-8"))["url"] == "http://192.0.2.6:8765", "a new address of Vedetta: the link follows it")
os.environ["VEDETTA_INTEGRATION_KEY"] = KEY
integration_link.docker_link(config=cfg, own="192.0.2.6", port="8765")
check(json.loads((dst / "link.json").read_text(encoding="utf-8"))["key"] == KEY, "a key set on the host is the one written")
os.environ.pop("VEDETTA_INTEGRATION_KEY")

print("ALL OK" if not failed else "FAILED: %d" % failed)
sys.exit(1 if failed else 0)
