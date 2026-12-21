# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""The refusals of the API are in the language of the request (0001E): every error the page shows (the `detail` of a 4xx/5xx) is the
sentence of the viewer's language (?lang=), the status codes and the machine codes stay as they are, and no raw exception text leaks.
Two parts: simulated requests that provoke each refusal in all six languages, and a scan of the sources of the routes that refuses
a fixed sentence written in the code. Values invented.
    python tests/check_api_error_languages.py"""
import ast
import os
import sys
import tempfile
from pathlib import Path

os.environ["VEDETTA_DATA_DIR"] = tempfile.mkdtemp()      # never the real folder of the developer
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")      # the sentences in Czech and Russian, on any console
ROOT = Path(__file__).resolve().parent.parent / "vedetta" / "app"
sys.path.insert(0, str(ROOT.parent))
os.environ.pop("VEDETTA_LANGUAGE", None)
from fastapi.testclient import TestClient  # noqa: E402
from app import i18n, main  # noqa: E402
from app.export import network_survey  # noqa: E402
from app.storage import devices_config  # noqa: E402

LANGS = ("en", "it", "de", "cs", "fr", "ru")
client = TestClient(main.app)
failed = 0


def check(cond, msg):
    global failed
    print(("ok: " if cond else "FAILED: ") + msg)
    failed += 0 if cond else 1


# (label, method, path, json body, status, translation key, parameters of the sentence)
CASES = [
    ("rename unknown device", "post", "/api/devices/nodev/rename", {"name": "Lamp"}, 404, "error.device_not_found", {}),
    ("override unknown device", "post", "/api/devices/nodev/override", {"watch": True}, 404, "error.device_not_found", {}),
    ("override bad type", "post", "/api/devices/nodev/override", {"type": "zz-not-a-type"}, 400, "error.choice.type", {}),
    ("override bad family", "post", "/api/devices/nodev/override", {"family": "zz-not-a-family"}, 400, "error.choice.family", {}),
    ("override bad kind", "post", "/api/devices/nodev/override", {"kind": "zz-not-a-kind"}, 400, "error.choice.kind", {}),
    ("override bad web address", "post", "/api/devices/nodev/override", {"web_url": "javascript:alert(1)"}, 400, "error.invalid_web_url", {}),
    ("override bad quiet time", "post", "/api/devices/nodev/override", {"quiet_for": "nonsense"}, 400, "error.invalid_quiet", {}),
    ("wake unknown device", "post", "/api/devices/nodev/wake", None, 404, "error.device_not_found", {}),
    ("delete unknown device", "delete", "/api/devices/nodev", None, 404, "error.device_not_found", {}),
    ("relink offer unknown device", "get", "/api/devices/nodev/relink", None, 404, "error.device_not_found", {}),
    ("relink unknown device", "post", "/api/devices/nodev/relink", None, 404, "error.device_not_found", {}),
    ("presence unknown device", "get", "/api/devices/nodev/presence", None, 404, "error.device_not_found", {}),
    ("unknown language", "post", "/api/lang/xx", None, 404, "error.unknown_language", {}),
    ("settings bad value", "post", "/api/settings", {"poll_interval": "soon"}, 400, "error.invalid_value", {"field": "poll_interval"}),
    ("sentinel bad service", "post", "/api/sentinel/test", {"service": 12345}, 400, "error.invalid_value", {"field": "service"}),
    ("pause bad minutes", "post", "/api/pause", {"minutes": "ten"}, 400, "error.invalid_value", {"field": "minutes"}),
    ("unignore unknown MAC", "post", "/api/new-devices/unignore", {"mac": "02:00:00:00:00:99"}, 404, "error.mac_not_ignored", {}),
    ("ignore bad list", "post", "/api/new-devices/ignore", {"macs": "02:00:00:00:00:99"}, 400, "error.invalid_mac_list", {}),
    ("mqtt bad value", "post", "/api/mqtt", {"port": "none"}, 400, "error.invalid_value", {"field": "mqtt_port"}),
    ("networks enabled not a boolean", "post", "/api/ha/networks/enabled", {"enabled": "yes"}, 400, "error.enabled_bool", {}),
    ("networks read while off", "post", "/api/ha/networks/read", None, 409, "error.function_off", {}),
    ("networks adopt bad list", "post", "/api/ha/networks/adopt", {"macs": "x"}, 400, "error.macs_list", {}),
    ("networks remove bad list", "post", "/api/ha/networks/remove", {"macs": "x"}, 400, "error.macs_list_or_all", {}),
    ("passive device unknown", "post", "/api/devices/ha-020000000099/rename", {"name": "Lamp"}, 404, "error.device_not_found", {}),
    ("health hidden bad lists", "post", "/api/ha/health/hidden", {"hide": "a", "show": []}, 400, "error.hide_show_lists", {}),
    ("recurrence unknown device", "get", "/api/ha/recurrence/nodev", None, 404, "error.device_not_found", {}),
    ("quality unknown device", "get", "/api/ha/quality/nodev", None, 404, "error.device_not_found", {}),
    ("identity unknown device", "get", "/api/ha/identity/nodev", None, 404, "error.device_not_found", {}),
    ("debug unknown device", "get", "/api/ha/devices/nodev/debug", None, 404, "error.device_not_found", {}),
    ("evidence unknown device", "get", "/api/ha/devices/nodev/evidence", None, 404, "error.device_not_found", {}),
    ("inventory bad format", "get", "/api/ha/inventory?format=xml", None, 400, "error.invalid_value", {"field": "format"}),
    ("export job unknown", "get", "/api/export/jobs/nojob", None, 404, "error.export_not_found", {}),
    ("export job file unknown", "post", "/api/export/jobs/nojob/file", None, 404, "error.export_not_found", {}),
    ("export bad destination", "post", "/api/export/jobs", {"dest": "elsewhere", "all": True}, 422, "error.export_dest", {}),
    ("export survey not a boolean", "post", "/api/export/jobs", {"dest": "dev", "all": True, "survey": "maybe"}, 422, "error.survey_bool", {}),
    ("export survey for me", "post", "/api/export/jobs", {"dest": "me", "all": True, "survey": True}, 422, "error.survey_dev_only", {}),
    ("export period not numbers", "post", "/api/export/jobs", {"dest": "me", "from_day": "x"}, 422, "error.period_numbers", {}),
    ("export period out of range", "post", "/api/export/jobs", {"dest": "me", "from_day": 1, "to_day": 5}, 422, "error.period_range", {}),
    ("integration without key", "get", "/api/integration/cards", None, 401, "error.integration_key", {}),
]


def call(method, path, body, lang):
    sep = "&" if "?" in path else "?"
    kw = {} if body is None else {"json": body}
    return getattr(client, method)(path + sep + "lang=" + lang, **kw)


def detail_of(response):
    try:
        detail = response.json().get("detail")
    except ValueError:
        return None
    return detail if isinstance(detail, str) else None


for label, method, path, body, status, key, params in CASES:
    seen = {}
    for lang in LANGS:
        r = call(method, path, body, lang)
        want = i18n.translate(lang, key, **params)
        got = detail_of(r)
        ok = r.status_code == status and got == want and want != key
        check(ok, f"{label} [{lang}]: {status}" + ("" if ok else f" (got {r.status_code} {got!r}, want {want!r})"))
        seen[lang] = got
    check(len(set(seen.values())) == len(LANGS), f"{label}: six languages, six sentences")

# a refusal never carries the text of an internal exception, only the name of the setting for the sentence
r = call("post", "/api/settings", {"poll_interval": "soon"}, "en")
check("Traceback" not in r.text and "ValueError" not in r.text, "settings bad value: no exception text")

# the focus limit and the "not offered" gesture (state faked: no real device)
real_load = devices_config.load_devices
devices_config.load_devices = lambda: [{"id": f"d{i}", "focus": "1"} for i in range(devices_config.FOCUS_MAX)]
devices_config.set_override = lambda *a, **k: {"id": "dx"}
main.state.devices["dx"] = {"id": "dx", "online": False, "name": "Lamp"}
for lang in LANGS:
    r = call("post", "/api/devices/dx/override", {"focus": True}, lang)
    check(r.status_code == 409 and detail_of(r) == i18n.translate(lang, "error.too_many_flagged"), f"focus limit [{lang}]")
    r = call("post", "/api/devices/dx/relink", None, lang)
    check(r.status_code == 409 and detail_of(r) == i18n.translate(lang, "error.not_offered"), f"relink not offered [{lang}]")
devices_config.load_devices = real_load
main.state.devices.pop("dx", None)

# the network survey: off by default, so its check refuses in the language of the request
if not network_survey.ENABLED:
    for lang in LANGS:
        r = call("post", "/api/export/survey/check", None, lang)
        check(r.status_code == 404 and detail_of(r) == i18n.translate(lang, "error.survey_off"), f"survey off [{lang}]")

# the machine codes of the export stay as they are (the page reads them, they are not sentences)
src_export = (ROOT / "routes" / "export_routes.py").read_text(encoding="utf-8")
check(all(f'"error": "{code}"' in src_export for code in ("masking_failed", "export_failed", "encryption_unavailable")),
      "export: the machine codes of the answers are kept")

# every key used is in all six languages with the same placeholders (check_languages.py also does it for the whole table)
KEYS = {c[5] for c in CASES} | {"error.too_many_flagged", "error.not_offered", "error.survey_off", "error.save_failed", "error.send_failed",
                                "error.delete_failed", "error.nothing_to_decide", "error.export_running", "error.file_not_ready"}
for key in sorted(KEYS):
    texts = {lang: i18n.translate(lang, key, field="F") for lang in LANGS}
    check(all(t != key for t in texts.values()) and len(set(texts.values())) == len(LANGS), f"{key}: six translations")


# ---- no sentence written in the code: every HTTPException of the routes takes its text from i18n
def _is_translated(node: ast.expr) -> bool:
    """A call of i18n.t / i18n.translate."""
    return (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in ("t", "translate")
            and isinstance(node.func.value, ast.Name) and node.func.value.id == "i18n")


def _sentence_of(detail: ast.expr) -> ast.expr:
    """The text of a refusal: the detail itself, or the "message" of {"code": .., "message": ..} (the code is a machine key, not a sentence)."""
    if isinstance(detail, ast.Dict):
        for key, value in zip(detail.keys, detail.values):
            if isinstance(key, ast.Constant) and key.value == "message":
                return value
    return detail


def fixed_sentences(path: Path) -> list[str]:
    """Where an HTTPException of the file gets a detail that is not a call of i18n (a literal, an f-string, a variable)."""
    found = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Call) and getattr(node.func, "id", getattr(node.func, "attr", "")) == "HTTPException":
            detail = node.args[1] if len(node.args) > 1 else next((k.value for k in node.keywords if k.arg == "detail"), None)
            if detail is not None and not _is_translated(_sentence_of(detail)):      # no detail = a bare status: nothing to read
                found.append(f"{path.name}:{node.lineno}")
    return found


files = sorted((ROOT / "routes").glob("*.py")) + [ROOT / "main.py"]
left = [f for p in files for f in fixed_sentences(p)]
check(not left, "no HTTPException with a sentence written in the code" + ("" if not left else ": " + ", ".join(left)))

# the refusals of choices.py hold keys of the table, not sentences
check("Tipo non valido" not in (ROOT / "routes" / "choices.py").read_text(encoding="utf-8"), "choices.py: no sentence written in the code")

print("FAILED: %d" % failed if failed else "all ok")
sys.exit(1 if failed else 0)
