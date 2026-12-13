# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""The Detailed level of the Log in the language of the viewer (#107, #121): the raw trace of the service is in English for whoever
troubleshoots (log page, exports), so no viewer gets it on the page; in every language, Italian included, the Detailed level lists the work
of Vedetta from its journal (network roles, DHCP, searches, analyses...), whose sentences are translated when they are read. The Normal
level is the same for everyone. Values invented.
    python tests/check_logbook_lang.py"""
import os
import sys
import tempfile

os.environ["VEDETTA_DATA_DIR"] = tempfile.mkdtemp()      # never the real folder of the developer
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")      # the sentences in Czech and Russian, on any console
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "vedetta"))
from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from app import applog  # noqa: E402
from app.ha import ha_data  # noqa: E402
from app.routes import ha as ha_routes  # noqa: E402
from app.storage import journal  # noqa: E402

RAW = "Network roles: 10.9.8.1=gateway/dhcp/dns; through a repeater: -"
applog.get_entries = lambda: [{"ts": 1000.0, "level": "INFO", "message": RAW}]
ha_data.recent_presence = lambda n: []
journal.add("detail", "journal.quick", icon="magnify", seen=49, new=3)
journal.add("normal", "journal.cancelled", icon="close-circle", n=2)

app = FastAPI()
app.include_router(ha_routes.router)
client = TestClient(app)
failed = 0


def check(cond, msg):
    global failed
    print(("ok: " if cond else "FAILED: ") + msg)
    failed += 0 if cond else 1


def events(lang, level):
    r = client.get("/api/ha/logbook", params={"level": level, "limit": 30, "lang": lang})
    return r.json()["events"]


for lang in ("en", "it", "de", "fr", "cs", "ru"):
    ev = events(lang, "detail")
    msgs = [e["message"] for e in ev]
    check(RAW not in msgs, lang + ": no raw line of the service at the Detailed level")
    quick = [m for m in msgs if "49" in m]
    check(len(quick) == 1 and [e for e in ev if "49" in e["message"]][0]["id"].startswith("j"),
          lang + ": the quick search comes from the journal, translated: " + (quick[0] if quick else "-"))
    check(any("2" in m for m in msgs if m not in quick), lang + ": and the normal entries too")
for lang in ("en", "it"):
    check([e["message"] for e in events(lang, "normal")] and RAW not in [e["message"] for e in events(lang, "normal")], lang + ": Normal never has the raw trace")
print("ALL OK" if not failed else "FAILED: %d" % failed)
sys.exit(1 if failed else 0)
