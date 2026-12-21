# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""The Home Assistant integration "Vedetta" (the two dashboard cards), brought by the app under the Supervisor:
- the key: made once, kept in /data (mode 600), the same after a restart; the header must carry exactly it (Bearer);
- the guards: under the Supervisor only 172.30.32.2 reaches the app; the paths of the integration also from localhost (Home Assistant runs
  on the host network) and only with the key; no other path opens with the key, and the key opens nothing from the network;
- the routes: /api/integration/cards and /check answer 401 without the key, the data with it; /check only asks for a check cycle;
- the copy into custom_components (done by ha/integration_install.py, shared with the app "Vedetta cards"; its own proofs are in
  check_integration_install.py): installed, same, updated, never over a folder of another integration, nothing without the configuration;
- the main app maps no folder of Home Assistant and still announces itself (discovery);
- the restart notice in the language of Home Assistant (6 languages), always the same id; the discovery message to the Supervisor;
- the integration itself: the version of its manifest is the version of the app, the texts of its form in the 6 languages with the
  same keys, every file compiles; the card data (networks with their counts, devices with their network, the entity of a shared device).
Invented addresses only.
    python tools/run_test.py check_integration_link.py"""
import asyncio
import json
import os
import py_compile
import stat
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("VEDETTA_DATA_DIR", tempfile.mkdtemp())
os.environ["VEDETTA_MODE"] = "addon"
os.environ.pop("VEDETTA_INGRESS_ONLY", None)
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "vedetta"))
from fastapi.testclient import TestClient  # noqa: E402

from app import i18n, integration_key, paths  # noqa: E402
from app.ha import card_data, integration_install, integration_link  # noqa: E402
from app.ingress import IngressMiddleware  # noqa: E402
from app.main import app  # noqa: E402
from app.state import state  # noqa: E402

failed = 0


def check(cond: bool, msg: str) -> None:
    global failed
    print(("ok: " if cond else "FAILED: ") + msg)
    failed += 0 if cond else 1


# ---- the key
integration_key.forget()
key = integration_key.key()
check(bool(key) and len(key) >= integration_key.MIN_LENGTH, "a key is made at the first start")
kf = paths.data_path(integration_key.KEY_FILE)
check(kf.read_text(encoding="utf-8").strip() == key, "it is kept in the data folder")
if os.name == "posix":
    check(stat.S_IMODE(kf.stat().st_mode) == 0o600, "readable only by the app (600)")
integration_key.forget()
check(integration_key.key() == key, "the same key after a restart")
check(integration_key.accepted("Bearer " + key) and integration_key.accepted("bearer  " + key + " "), "the right key is accepted")
check(not integration_key.accepted("Bearer " + key[:-1] + "x") and not integration_key.accepted(key) and not integration_key.accepted("") and not integration_key.accepted(None),
      "a wrong key, a key without Bearer, no header: refused")
kf.write_text("short\n", encoding="utf-8")
integration_key.forget()
check(integration_key.key() != "short" and len(integration_key.key()) >= integration_key.MIN_LENGTH, "a damaged key file: a new key")
key = integration_key.key()


# ---- the ingress guard (only 172.30.32.2 under the Supervisor)
async def through_ingress(peer: str, path: str, auth: str | None) -> int:
    sent = []

    async def inner(scope, receive, send):
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b""})

    async def send(msg):
        sent.append(msg)

    async def receive():
        return {"type": "http.request"}

    headers = [(b"authorization", auth.encode())] if auth else []
    await IngressMiddleware(inner)({"type": "http", "client": (peer, 1234), "headers": headers, "path": path, "method": "GET"}, receive, send)
    return sent[0]["status"]


os.environ["VEDETTA_INGRESS_ONLY"] = "1"
GOOD = "Bearer " + key
check(asyncio.run(through_ingress("127.0.0.1", "/api/integration/cards", GOOD)) == 200, "Home Assistant on localhost with the key: let in")
check(asyncio.run(through_ingress("::1", "/api/integration/cards", GOOD)) == 200, "also on ::1")
check(asyncio.run(through_ingress("127.0.0.1", "/api/integration/cards", None)) == 403, "localhost without the key: refused")
check(asyncio.run(through_ingress("127.0.0.1", "/api/integration/cards", "Bearer wrong-key-wrong-key-wrong-key")) == 403, "localhost with a wrong key: refused")
check(asyncio.run(through_ingress("127.0.0.1", "/api/ha/devices", GOOD)) == 403, "the key opens no other path")
check(asyncio.run(through_ingress("192.0.2.50", "/api/integration/cards", GOOD)) == 403, "from the network, even with the key: refused")
check(asyncio.run(through_ingress("172.30.32.2", "/api/ha/devices", None)) == 200, "the Supervisor still reaches everything")
os.environ.pop("VEDETTA_INGRESS_ONLY")

# ---- the routes (the network of the machine is invented: the test does not read the real one)
from app import netutil  # noqa: E402



async def fake_net():
    return "192.0.2.0/24", "192.0.2.5"


netutil.get_local_network = fake_net
web = TestClient(app, raise_server_exceptions=False)
check(web.get("/api/integration/cards").status_code == 401, "/cards without the key: 401")
check(web.get("/api/integration/cards", headers={"Authorization": "Bearer nope"}).status_code == 401, "/cards with a wrong key: 401")
r = web.get("/api/integration/cards?lang=de", headers={"Authorization": GOOD})
body = r.json() if r.status_code == 200 else {}
check(r.status_code == 200 and {"summary", "networks", "devices", "events", "icons", "type_icons", "version"} <= set(body), "/cards with the key: the data (%s)" % r.status_code)
check(body.get("icons", {}).get("lan", "").startswith("M") and body.get("type_icons", {}).get("camera") == "cctv", "the icons of the page come along")
woken = []
real = state.trigger
state.trigger = lambda force=False, reason="": woken.append(reason)
try:
    check(web.post("/api/integration/check").status_code == 401 and not woken, "/check without the key: 401, nothing started")
    check(web.post("/api/integration/check", headers={"Authorization": GOOD}).json() == {"ok": True} and woken == ["integration"], "/check with the key: one check cycle")
finally:
    state.trigger = real

# ---- the card data
nets = {"main": {"cidr": "192.0.2.0/24", "name": "Home"}, "networks": [{"cidr": "192.0.2.0/24", "name": "Home"}, {"cidr": "198.51.100.0/24", "name": "IoT"},
                                                                     {"cidr": "198.51.100.128/25", "name": "Cameras"}]}
devices = [{"id": "a", "name": "A", "ip": "192.0.2.10", "type": "pc", "online": True, "ha_share": True},
           {"id": "b", "name": "B", "ip": "198.51.100.20", "type": "iot", "online": False},
           {"id": "c", "name": "C", "ip": "198.51.100.200", "type": "camera", "online": True},
           {"id": "d", "name": "D", "ip": "203.0.113.5", "type": "generic", "online": True}]
roles = {"by_ip": {"192.0.2.1": {"gateway": True}}, "via": {"198.51.100.20": {"ip": "198.51.100.2"}}}
built = card_data.build(devices, {"total": 4, "new_devices": {"count": 1, "devices": [{"ip": "192.0.2.77", "vendor": "Example Corp", "first_seen": 1}]}}, nets, roles,
                        [{"kind": "presence", "name": "B", "online": False, "message": "offline", "ts": 2}], version="9.9.9", panel="/x_vedetta")
by = {d["id"]: d for d in built["devices"]}
check([n["cidr"] for n in built["networks"]] == ["192.0.2.0/24", "198.51.100.0/24", "198.51.100.128/25"] and built["networks"][0]["main"], "networks: the main one first, each once")
check(by["c"]["net"] == "198.51.100.128/25" and by["b"]["net"] == "198.51.100.0/24", "a device belongs to the narrowest network that holds it")
check(by["d"]["net"] == "192.0.2.0/24", "an address outside every network goes with the main one (as on the radar of the page)")
check([(n["online"], n["total"]) for n in built["networks"]] == [(2, 2), (0, 1), (1, 1)], "each network counts its devices and those online")
check(by["a"].get("uid") == "vedetta_a" and "uid" not in by["b"], "a device shared with Home Assistant carries the id of its entities")
check(built["gateway"] == "192.0.2.1" and built["via"] == {"198.51.100.20": "198.51.100.2"}, "the router of the house and the access points")
check(built["new_devices"][0]["name"] == "Example Corp" and built["events"][0]["name"] == "B" and built["events"][0]["online"] is False, "new devices and events")

# ---- the copy into custom_components
src = ROOT / "vedetta" / "integration" / "vedetta"
with tempfile.TemporaryDirectory() as tmp:
    cfg = Path(tmp)
    check(integration_install.install(src, cfg / "missing") == "no_config", "no mapped configuration: nothing")
    check(integration_install.install(src, cfg) == "installed", "first start: installed")
    dst = cfg / "custom_components" / "vedetta"
    check(integration_install.tree_digest(dst) == integration_install.tree_digest(src), "the copy is the integration of the image")
    check(integration_install.install(src, cfg) == "same", "the next start: the same, nothing written")
    (dst / "const.py").write_text("# older\n", encoding="utf-8")
    (dst / "__pycache__").mkdir()
    (dst / "__pycache__" / "x.pyc").write_bytes(b"0")
    check(integration_install.install(src, cfg) == "updated" and integration_install.tree_digest(dst) == integration_install.tree_digest(src), "another version: updated")
    check(not (dst / "__pycache__").exists(), "the old files are gone")
    check(sorted(p.name for p in (cfg / "custom_components").iterdir() if p.name != integration_install.LOCK_FILE) == ["vedetta"], "no temporary folder left behind")
    foreign = cfg / "custom_components" / "vedetta"
    (foreign / "manifest.json").write_text(json.dumps({"domain": "vedetta", "documentation": "https://example.invalid/other"}), encoding="utf-8")
    check(integration_install.install(src, cfg) == "foreign" and "example.invalid" in (foreign / "manifest.json").read_text(encoding="utf-8"),
          "a folder of another integration with the same name: left alone")

# ---- the notice and the discovery
texts = {lang: integration_link.notification(lang)["service_data"] for lang in ("en", "it", "de", "cs", "fr", "ru")}
check(len({t["message"] for t in texts.values()}) == 6 and all("integration." not in t["message"] for t in texts.values()), "the restart notice exists in the 6 languages")
check(all(integration_link.notification(lang)["service_data"]["notification_id"] == "vedetta_integration" for lang in texts), "always the same id: one notice, not a pile")
n = integration_link.notification("it")
check(n["domain"] == "persistent_notification" and n["service"] == "create" and "Riavvia" in n["service_data"]["message"], "a persistent notification of Home Assistant")
check(integration_link.discovery_body(8099, "k" * 30) == {"service": "vedetta", "config": {"host": "127.0.0.1", "port": 8099, "key": "k" * 30}},
      "the discovery: service vedetta, address, port and key")

sent = []


class FakeClient:
    def __init__(self, **kw):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False

    async def post(self, url, json=None, headers=None):
        sent.append((url, json, headers))
        return type("R", (), {"status_code": 200, "text": ""})()


import httpx  # noqa: E402

real_client = httpx.AsyncClient
httpx.AsyncClient = FakeClient
try:
    ok = asyncio.run(integration_link.announce(8099, key, "supervisor-token"))
finally:
    httpx.AsyncClient = real_client
check(ok and sent[0][0].endswith("/discovery") and sent[0][1]["service"] == "vedetta" and sent[0][2]["Authorization"] == "Bearer supervisor-token",
      "the discovery goes to the Supervisor with its token")
cfgyaml = (ROOT / "vedetta" / "config.yaml").read_text(encoding="utf-8")
check("discovery:\n  - vedetta" in cfgyaml and "homeassistant_config" not in cfgyaml, "config.yaml declares the discovery and maps no folder of Home Assistant")
check(integration_link.install is integration_install.install and not hasattr(integration_link, "tree_digest"), "the copy lives in the shared installer, not in the app's link module")
check("COPY integration /app/integration" in (ROOT / "vedetta" / "Dockerfile").read_text(encoding="utf-8"), "the image carries the integration")
check(integration_link.SOURCE == ROOT / "vedetta" / "integration" / "vedetta", "the app finds the integration where the image puts it")

# ---- the integration itself
manifest = json.loads((src / "manifest.json").read_text(encoding="utf-8"))
check(manifest["version"] == (ROOT / "vedetta" / "VERSION").read_text(encoding="utf-8").strip(), "the integration has the version of the app")
def png_size(path: Path) -> tuple[int, int] | str:
    """Width and height from the header of a PNG (no image library in the CI)."""
    try:
        head = path.read_bytes()[:24]
    except OSError as exc:
        return str(exc)
    return (int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big")) if head[:8] == b"\x89PNG\r\n\x1a\n" else "not a PNG"


sizes = {n: png_size(src / "brand" / n) for n in ("icon.png", "icon@2x.png", "logo.png", "logo@2x.png")}
check(sizes == {"icon.png": (256, 256), "icon@2x.png": (512, 512), "logo.png": (256, 256), "logo@2x.png": (512, 512)},
      "the icon of the integration in Home Assistant (brand/, 256 and 512 px): %s" % sizes)
check(manifest["domain"] == "vedetta" and manifest["config_flow"] and manifest["documentation"] == integration_install.OURS, "the manifest: domain, form, our documentation")


def keys(d, prefix=""):
    out = set()
    for k, v in d.items():
        out |= keys(v, prefix + k + ".") if isinstance(v, dict) else {prefix + k}
    return out


strings = json.loads((src / "strings.json").read_text(encoding="utf-8"))
langs = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in (src / "translations").glob("*.json")}
check(sorted(langs) == ["cs", "de", "en", "fr", "it", "ru"] and all(keys(t) == keys(strings) for t in langs.values()), "the same texts in every language")
check(langs["en"] == strings, "strings.json is the English one")
check(all("{addon}" in t["config"]["step"]["hassio_confirm"]["description"] for t in langs.values()), "the confirmation names the app in every language")
for f in sorted(src.glob("*.py")):
    try:
        py_compile.compile(str(f), cfile=os.path.join(tempfile.mkdtemp(), "x.pyc"), doraise=True)
        check(True, "compiles: " + f.name)
    except py_compile.PyCompileError as exc:
        check(False, "compiles: %s (%s)" % (f.name, exc))
check(i18n.translate("it", "integration.restart_title") != "integration.restart_title", "the server texts of the notice are loaded")

print("ALL OK" if not failed else "FAILED: %d" % failed)
sys.exit(1 if failed else 0)
