# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""The notice for the old Home Assistant integration (1.3.0 sends no X-Vedetta-Integration-Version, an older one sends an older number):
- who is old: no header, or a version lower than the app's; the same version, a newer one, a header nobody can read: not old;
- one persistent notification of Home Assistant, always the same id, at most once per window (a poll every few seconds must cost
  one comparison, not a WebSocket); a new window sends it again;
- nothing in Docker (no Supervisor, the person copies the folder), a failing send (no token, Home Assistant refusing) is logged and never raised;
- the notice in the 6 languages, the words "Vedetta cards" and "start it once" in each;
- the route asks only after the key was accepted: a call without the key (401) does not reach it.
Invented values only.
    python tools/run_test.py check_integration_outdated.py"""
import asyncio
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("VEDETTA_DATA_DIR", tempfile.mkdtemp())
os.environ["VEDETTA_MODE"] = "addon"
os.environ.pop("VEDETTA_INGRESS_ONLY", None)
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "vedetta"))

failed = 0


def check(cond: bool, msg: str) -> None:
    global failed
    print(("ok: " if cond else "FAILED: ") + msg)
    failed += 0 if cond else 1


from fastapi.testclient import TestClient  # noqa: E402

from app import integration_key, netutil, runtime  # noqa: E402
from app.ha import ha_notify, integration_outdated  # noqa: E402
from app.main import app  # noqa: E402

HEADER = "X-Vedetta-Integration-Version"
LANGS = ("en", "it", "de", "cs", "fr", "ru")
out = integration_outdated

# ---- who is old
check(out.VERSION_HEADER == HEADER, "it reads the header the integration sends")
check(out.is_outdated(None, "1.3.1") and out.is_outdated("", "1.3.1"), "no header: the integration of 1.3.0")
check(out.is_outdated("1.3.0", "1.3.1") and out.is_outdated("1.2.9", "1.3.1") and out.is_outdated("1.3.9", "1.10.0"), "an older version: old (numbers, not text)")
check(not out.is_outdated("1.3.1", "1.3.1") and not out.is_outdated("1.4.0", "1.3.1") and not out.is_outdated(" 1.3.1 ", "1.3.1"), "the same or a newer one: not old")
check(not out.is_outdated("dev", "1.3.1") and not out.is_outdated("x.y", "1.3.1"), "a header nobody can read: not called old")
check(not out.is_outdated(None, "dev") and not out.is_outdated("1.0.0", ""), "an app version nobody can read (a development copy): nothing to compare")

# ---- the notice
texts = {lang: out.notification(lang)["service_data"] for lang in LANGS}
check(len({t["message"] for t in texts.values()}) == 6 and len({t["title"] for t in texts.values()}) == 6, "the notice exists in the 6 languages")
check(all("integration." not in t["message"] and "integration." not in t["title"] for t in texts.values()), "no key left untranslated")
check(all("Vedetta cards" in t["message"] for t in texts.values()), "it names the app that updates the integration in every language")
check(all(t["notification_id"] == out.NOTIFICATION_ID == "vedetta_integration_outdated" for t in texts.values()), "always the same id: one notice, not a pile")
first = out.notification("it")
check(first["type"] == "call_service" and first["domain"] == "persistent_notification" and first["service"] == "create", "a persistent notification of Home Assistant")
check("Avvia" in first["service_data"]["message"] or "avvia" in first["service_data"]["message"], "Italian: start it once")

# ---- the sending
sent: list = []
clock = [1000.0]
real_send, real_now = ha_notify.send, out._now


async def fake_send(cmds):
    sent.append(cmds)


async def failing_send(cmds):
    raise RuntimeError("Home Assistant says no")


def settle() -> None:
    async def wait():
        await asyncio.gather(*list(out._tasks))
    asyncio.run(wait())


async def poll(header, current="1.3.1"):
    out.note_request(header, current)
    await asyncio.sleep(0)


async def scenario():
    out.reset()
    await poll(None)
    await asyncio.gather(*list(out._tasks))
    check(len(sent) == 1 and sent[0][0]["service_data"]["notification_id"] == out.NOTIFICATION_ID, "the old integration polls: one notification")
    for _ in range(50):
        await poll(None)
        await poll("1.3.0")
    check(len(sent) == 1 and not out._tasks, "fifty more polls in the window: nothing more, no task")
    clock[0] += out.THROTTLE_S - 1
    await poll(None)
    check(len(sent) == 1, "just before the window ends: still quiet")
    clock[0] += 2
    await poll("1.3.0")
    await asyncio.gather(*list(out._tasks))
    check(len(sent) == 2, "a new window: the notice again (the person may have closed it)")
    out.reset()
    sent.clear()
    await poll("1.3.1")
    await poll("9.9.9")
    await poll("not a version")
    check(not sent and not out._tasks, "the current integration, or one nobody can read: nothing, and the window is not used up")
    await poll(None)
    await asyncio.gather(*list(out._tasks))
    check(len(sent) == 1, "the window was still free for the old one")


ha_notify.send, out._now = fake_send, lambda: clock[0]
try:
    asyncio.run(scenario())

    # Docker: nothing, the window stays free
    out.reset()
    sent.clear()
    os.environ["VEDETTA_MODE"] = "docker"
    check(runtime.is_docker(), "(Docker mode on)")

    async def docker_case():
        await poll(None)
        check(not sent and not out._tasks, "Docker: no notice")
    asyncio.run(docker_case())
    os.environ["VEDETTA_MODE"] = "addon"

    # a failing send is logged, never raised, and does not repeat at every poll
    ha_notify.send = failing_send
    out.reset()

    async def failing_case():
        await poll(None)
        await asyncio.gather(*list(out._tasks))
        check(True, "a refusal of Home Assistant raises nothing")
        await poll(None)
        check(not out._tasks, "and it is not tried again at the next poll")
    asyncio.run(failing_case())
finally:
    ha_notify.send, out._now = real_send, real_now
    out.reset()

# ---- the route: only after the key was accepted
async def fake_net():
    return "192.0.2.0/24", "192.0.2.5"


netutil.get_local_network = fake_net
asked: list = []
real_note = out.note_request
out.note_request = lambda header, current=None: asked.append(header)
try:
    web = TestClient(app, raise_server_exceptions=False)
    key = integration_key.key()
    good = {"Authorization": "Bearer " + key}
    check(web.get("/api/integration/cards", headers={HEADER: "1.3.0"}).status_code == 401 and not asked, "without the key (401): the notice is not even asked")
    check(web.get("/api/integration/cards", headers={"Authorization": "Bearer nope", HEADER: "1.3.0"}).status_code == 401 and not asked, "with a wrong key: the same")
    check(web.post("/api/integration/check").status_code == 401 and not asked, "/check without the key: nothing")
    r = web.get("/api/integration/cards", headers=good)
    check(r.status_code == 200 and asked == [None], "the old integration (no header), key accepted: asked with no version (%s)" % r.status_code)
    web.get("/api/integration/cards", headers={**good, HEADER: "1.3.0"})
    check(asked == [None, "1.3.0"], "an older one: asked with its version")
finally:
    out.note_request = real_note

print("ALL OK" if not failed else "FAILED: %d" % failed)
sys.exit(1 if failed else 0)
