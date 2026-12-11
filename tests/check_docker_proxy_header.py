# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""Docker mode, the login through a reverse proxy (VEDETTA_AUTH_HEADER, discussion #81):
- the header of a trusted proxy (VEDETTA_TRUSTED_PROXIES, the TCP peer as it arrived) opens the page and the API, request by request, with
  no session cookie; the page then has no «Sign out»; Host, Origin and X-Vedetta-Request are still asked for every change;
- the same header from another address, also one that writes the proxy's address in X-Forwarded-For, is absent: the normal login answers
  (401 / the login page, nothing that tells the mode), and the log says it once per address;
- no header, an empty one, one written twice, one too long: the normal login, which still works with the password;
- VEDETTA_AUTH_USERS: only the users listed (case does not matter);
- the start-up guard (`python -m app.auth.header`, run by docker-run.sh): no start with the header on and neither VEDETTA_TRUSTED_PROXIES
  written nor a loopback bind, with "*" or a name in the list, with a header name that is not one; while the configuration is wrong the
  header never counts;
- X-Forwarded-* is read inside the app now (forwarded.py, uvicorn runs with --no-proxy-headers): a trusted proxy's X-Forwarded-For still
  gives the client address (the wait after wrong passwords is per client), and /healthz still answers only the container itself, whatever
  X-Forwarded-For says;
- off by default, and under the Supervisor none of this exists.
Invented addresses only (192.0.2.x, documentation range).
    python tools/run_test.py check_docker_proxy_header.py"""
import logging
import os
import subprocess
import sys
import tempfile

os.environ.setdefault("VEDETTA_DATA_DIR", tempfile.mkdtemp())
os.environ["VEDETTA_MODE"] = "docker"
os.environ.pop("SUPERVISOR_TOKEN", None)
for name in ("VEDETTA_AUTH_HEADER", "VEDETTA_TRUSTED_PROXIES", "VEDETTA_AUTH_USERS", "VEDETTA_BIND"):
    os.environ.pop(name, None)
os.environ["VEDETTA_PEER_KEPT"] = "1"         # what docker-run.sh sets (uvicorn with --no-proxy-headers)
APP_DIR = os.path.join(os.path.dirname(__file__), "..", "vedetta")
sys.path.insert(0, APP_DIR)
from fastapi.testclient import TestClient  # noqa: E402
from app.main import app  # noqa: E402
from app.auth import header, passwords, store  # noqa: E402
from app.routes import auth_routes  # noqa: E402

failed = 0


def check(cond: bool, msg: str) -> None:
    global failed
    print(("ok: " if cond else "FAILED: ") + msg)
    failed += 0 if cond else 1


class Lines(logging.Handler):
    def __init__(self) -> None:
        super().__init__()
        self.lines: list[str] = []

    def emit(self, record) -> None:
        self.lines.append(record.getMessage())


log = Lines()
logging.getLogger("dashboard").addHandler(log)

BASE = "http://192.0.2.200:8765"
PROXY = "192.0.2.5"
STRANGER = "192.0.2.66"
SAME = {"Sec-Fetch-Site": "same-origin"}
API = {**SAME, "X-Vedetta-Request": "1"}
GOOD = "correct horse battery staple"
store.set_password_hash(passwords.hash_password(GOOD))


def client(peer: str) -> TestClient:
    return TestClient(app, base_url=BASE, raise_server_exceptions=False, follow_redirects=False, client=(peer, 40000))


def guard(**env) -> tuple[int, str]:
    """`python -m app.auth.header` (the start-up guard of docker-run.sh) with these variables only."""
    clean = {k: v for k, v in os.environ.items() if not k.startswith("VEDETTA_AUTH") and k not in ("VEDETTA_TRUSTED_PROXIES", "VEDETTA_BIND")}
    clean["VEDETTA_PEER_KEPT"] = "1"
    proc = subprocess.run([sys.executable, "-m", "app.auth.header"], cwd=APP_DIR, env={**clean, **env}, capture_output=True, text=True, timeout=60)
    return proc.returncode, proc.stdout.strip()


proxy, stranger = client(PROXY), client(STRANGER)
ALICE = {"Remote-User": "alice"}

# ---- 1) off by default: the header means nothing
check(proxy.get("/api/ha/summary", headers=ALICE).status_code == 401, "without VEDETTA_AUTH_HEADER the header opens nothing")
check(guard() == (0, ""), "and the guard lets Vedetta start, silent")

# ---- 2) the header of the trusted proxy
os.environ["VEDETTA_AUTH_HEADER"] = "Remote-User"
os.environ["VEDETTA_TRUSTED_PROXIES"] = PROXY
r = proxy.get("/api/ha/summary", headers=ALICE)
check(r.status_code == 200, "the header of the trusted proxy opens the API (%s)" % r.status_code)
check("set-cookie" not in r.headers and not proxy.cookies, "and makes no session: it is checked at every request")
page = proxy.get("/ha", headers=ALICE)
check(page.status_code == 200 and '"proxy_login": true' in page.text, "the page opens and knows the login is the proxy's (no «Sign out»)")
check(proxy.get("/api/ha/summary").status_code == 401, "the next request without the header is closed again (a logout at the proxy counts at once)")
check(proxy.get("/api/ha/summary", headers={"remote-user": "alice"}).status_code == 200, "the name of the header is not case-sensitive")
check(proxy.post("/api/refresh", headers={**ALICE, **API}).status_code == 200, "a change from the page goes through")
check(proxy.post("/api/refresh", headers={**ALICE, "X-Vedetta-Request": "1"}).status_code == 403, "a change without origin is still refused")
check(proxy.post("/api/refresh", headers={**ALICE, **SAME}).status_code == 403, "a change without X-Vedetta-Request is still refused")
check(proxy.post("/api/refresh", headers={**ALICE, "X-Vedetta-Request": "1", "Sec-Fetch-Site": "cross-site"}).status_code == 403, "a change from another site is still refused")
check(proxy.get("/api/ha/summary", headers={**ALICE, "Host": "evil.example"}).status_code == 400, "a foreign Host is still refused")
os.environ["VEDETTA_TRUSTED_PROXIES"] = "192.0.2.0/28"
check(proxy.get("/api/ha/summary", headers=ALICE).status_code == 200, "a network in VEDETTA_TRUSTED_PROXIES counts too")
os.environ["VEDETTA_TRUSTED_PROXIES"] = PROXY

# ---- 3) the same header from another address
log.lines.clear()
r = stranger.get("/api/ha/summary", headers=ALICE)
check(r.status_code == 401 and r.json() == {"detail": "login required"}, "from another address the header is absent: the usual 401")
r = stranger.get("/ha", headers=ALICE)
check(r.status_code == 303 and r.headers["location"] == "/login", "and the page leads to the login, as without the header")
check(stranger.get("/api/ha/summary", headers={**ALICE, "X-Forwarded-For": PROXY}).status_code == 401,
      "writing the proxy's address in X-Forwarded-For does not help: the TCP peer counts")
check(stranger.post("/api/refresh", headers={**ALICE, **API}).status_code == 401, "nor for a change")
told = [line for line in log.lines if STRANGER in line]
check(len(told) == 1 and "not a trusted proxy" in told[0], "the log says it once for that address (%d lines)" % len(told))

# ---- 4) no header, or one that does not count: the normal login, which still works
check(proxy.get("/api/ha/summary").status_code == 401, "no header: 401")
check(proxy.get("/api/ha/summary", headers={"Remote-User": "  "}).status_code == 401, "an empty header: 401")
check(proxy.get("/api/ha/summary", headers=[("Remote-User", "alice"), ("Remote-User", "bob")]).status_code == 401, "a header written twice: 401")
check(proxy.get("/api/ha/summary", headers={"Remote-User": "a" * 300}).status_code == 401, "a header too long: 401")
web = client("192.0.2.30")
r = web.post("/login", data={"password": GOOD}, headers={"Origin": BASE})
check(r.status_code == 303 and web.get("/api/ha/summary").status_code == 200, "the password login still works next to the header")
page = web.get("/ha")
check('"proxy_login": false' in page.text, "and its page keeps «Sign out»")

# ---- 5) VEDETTA_AUTH_USERS
os.environ["VEDETTA_AUTH_USERS"] = "alice, Carol"
check(proxy.get("/api/ha/summary", headers=ALICE).status_code == 200, "a user in the list gets in")
check(proxy.get("/api/ha/summary", headers={"Remote-User": "carol"}).status_code == 200, "case does not matter")
log.lines.clear()
check(proxy.get("/api/ha/summary", headers={"Remote-User": "bob"}).status_code == 401, "a user not in the list does not")
check(proxy.get("/api/ha/summary", headers={"Remote-User": "bob"}).status_code == 401
      and len([x for x in log.lines if "A user from the proxy ignored" in x]) == 1 and not any("bob" in x for x in log.lines),
      "the log says it once for that user, without the name (code scanning #9: the log goes into the exports)")
os.environ.pop("VEDETTA_AUTH_USERS")

# ---- 6) the start-up guard
code, line = guard(VEDETTA_AUTH_HEADER="Remote-User")
check(code == 1 and "VEDETTA_TRUSTED_PROXIES" in line, "header on, no proxy list, listening on the network: no start (%s)" % line[:60])
check(guard(VEDETTA_AUTH_HEADER="Remote-User", VEDETTA_BIND="0.0.0.0")[0] == 1, "the same with VEDETTA_BIND=0.0.0.0 written")
code, line = guard(VEDETTA_AUTH_HEADER="Remote-User", VEDETTA_TRUSTED_PROXIES=PROXY)
check(code == 0 and "Remote-User".lower() in line and "1 trusted proxy" in line and PROXY not in line,
      "with the proxy written: start, and one line says how, counting the proxies, not listing them (code scanning #10) (%s)" % line)
check(guard(VEDETTA_AUTH_HEADER="Remote-User", VEDETTA_BIND="127.0.0.1")[0] == 0, "listening on loopback only: start")
check(guard(VEDETTA_AUTH_HEADER="Remote-User", VEDETTA_TRUSTED_PROXIES="*")[0] == 1, "'*' as proxy list: no start")
check(guard(VEDETTA_AUTH_HEADER="Remote-User", VEDETTA_TRUSTED_PROXIES="proxy.lan")[0] == 1, "a name in the list: no start")
check(guard(VEDETTA_AUTH_HEADER="Remote User", VEDETTA_TRUSTED_PROXIES=PROXY)[0] == 1, "a header name with a space: no start")
check(guard(VEDETTA_AUTH_HEADER="Cookie", VEDETTA_TRUSTED_PROXIES=PROXY)[0] == 1, "a header with a meaning of its own (Cookie): no start")
check(guard(VEDETTA_AUTH_HEADER="X-Forwarded-For", VEDETTA_TRUSTED_PROXIES=PROXY)[0] == 1, "nor X-Forwarded-For")
os.environ["VEDETTA_TRUSTED_PROXIES"] = "*"
check(header.problem() is not None and client("127.0.0.1").get("/api/ha/summary", headers=ALICE).status_code == 401,
      "while the configuration is wrong the header never counts, even from the host itself")
os.environ.pop("VEDETTA_TRUSTED_PROXIES")
check(client("127.0.0.1").get("/api/ha/summary", headers=ALICE).status_code == 401, "nor with no proxy list on a network bind")
os.environ["VEDETTA_BIND"] = "127.0.0.1"
check(client("127.0.0.1").get("/api/ha/summary", headers=ALICE).status_code == 200, "on a loopback bind the host itself is the proxy")
check(client(STRANGER).get("/api/ha/summary", headers=ALICE).status_code == 401, "and nobody else")
os.environ.pop("VEDETTA_BIND")
os.environ["VEDETTA_TRUSTED_PROXIES"] = PROXY

# ---- 7) X-Forwarded-* inside the app: the client address of a trusted proxy, /healthz on the peer
check(proxy.get("/healthz", headers={"X-Forwarded-For": "127.0.0.1"}).status_code == 404, "/healthz: X-Forwarded-For 127.0.0.1 from the proxy is not the container")
check(client("127.0.0.1").get("/healthz").status_code in (200, 503), "the container itself still gets it")
auth_routes.throttle_login.succeeded("192.0.2.91")
auth_routes.throttle_login.succeeded("192.0.2.92")
for i in range(5):
    proxy.post("/login", data={"password": "wrong password number %d" % i}, headers={"Origin": BASE, "X-Forwarded-For": "192.0.2.91"})
waits = proxy.post("/login", data={"password": "wrong password number 6"}, headers={"Origin": BASE, "X-Forwarded-For": "192.0.2.91"}).status_code
other = proxy.post("/login", data={"password": "wrong password number 7"}, headers={"Origin": BASE, "X-Forwarded-For": "192.0.2.92"}).status_code
check(waits == 429 and other == 401, "behind the proxy the wait is counted per client of X-Forwarded-For, as before (%s, %s)" % (waits, other))
auth_routes.throttle_login.succeeded("192.0.2.91")
https = proxy.post("/login", data={"password": GOOD}, headers={"Origin": "https://192.0.2.200:8765", "X-Forwarded-Proto": "https"})
check("__Host-vedetta_session=" in https.headers.get("set-cookie", ""), "X-Forwarded-Proto https from the proxy still gives the Secure cookie")
spoof = stranger.post("/login", data={"password": GOOD}, headers={"Origin": "https://192.0.2.200:8765", "X-Forwarded-Proto": "https"})
check("__Host-" not in spoof.headers.get("set-cookie", "x"), "from anyone else X-Forwarded-Proto is not believed")

os.environ.pop("VEDETTA_TRUSTED_PROXIES")
r = client("127.0.0.1").get("/healthz", headers={"X-Forwarded-For": "203.0.113.9"})
check(r.status_code == 404, "/healthz through a proxy on the host itself (peer 127.0.0.1, a browser in X-Forwarded-For) is not the container (%s)" % r.status_code)
os.environ["VEDETTA_TRUSTED_PROXIES"] = PROXY
check(proxy.get("/healthz").status_code == 404, "nor the proxy itself")

# ---- 8) one reading of VEDETTA_TRUSTED_PROXIES, IPv4 mapped in IPv6, the edges of the value and of the log
os.environ["VEDETTA_TRUSTED_PROXIES"] = "192.0.2.5/24"
check(proxy.get("/api/ha/summary", headers=ALICE).status_code == 200, "192.0.2.5/24 is the network 192.0.2.0/24 for the header")
r = proxy.post("/login", data={"password": GOOD}, headers={"Origin": "https://192.0.2.200:8765", "X-Forwarded-Proto": "https"})
check(r.status_code == 303 and "__Host-vedetta_session=" in r.headers.get("set-cookie", ""), "and the same for X-Forwarded-Proto (a login behind HTTPS works)")
os.environ["VEDETTA_TRUSTED_PROXIES"] = PROXY
check(client("::ffff:" + PROXY).get("/api/ha/summary", headers=ALICE).status_code == 200, "the proxy seen as ::ffff:192.0.2.5 (a dual-stack bind) is the proxy")
check(client("::ffff:127.0.0.1").get("/healthz").status_code in (200, 503), "and ::ffff:127.0.0.1 is the container for /healthz")
check(proxy.get("/api/ha/summary", headers={"Remote-User": b"al\x85ice"}).status_code == 401, "a C1 control character in the value: absent")
os.environ["VEDETTA_AUTH_USERS"] = "alice"
log.lines.clear()
for i in range(300):
    client("2001:db8::%x" % (i + 1)).get("/api/ha/summary", headers=ALICE)
check(proxy.get("/api/ha/summary", headers={"Remote-User": "mallory"}).status_code == 401
      and any("A user from the proxy ignored" in x for x in log.lines) and not any("mallory" in x for x in log.lines),
      "300 strangers do not silence the line about a user of the real proxy (said without the name)")
strangers = len([x for x in log.lines if "not a trusted proxy" in x])
check(header.MAX_TOLD - 5 <= strangers <= header.MAX_TOLD and len([x for x in log.lines if "not logged until a restart" in x]) == 1,
      "the lines about strangers stop at %d (%d in this run), and say so once" % (header.MAX_TOLD, strangers))
os.environ.pop("VEDETTA_AUTH_USERS")
for name in ("User-Agent", "Accept-Language", "Content-Type", "X-Forwarded-Port", "Via", "CF-Connecting-IP"):
    check(guard(VEDETTA_AUTH_HEADER=name, VEDETTA_TRUSTED_PROXIES=PROXY)[0] == 1, "a header every request may carry (%s): no start" % name)
for name in ("Remote-User", "X-authentik-username", "X-Auth-Request-User", "X-Forwarded-User", "Cf-Access-Authenticated-User-Email"):
    check(guard(VEDETTA_AUTH_HEADER=name, VEDETTA_TRUSTED_PROXIES=PROXY)[0] == 0, "the header of a forward-auth service (%s): start" % name)
check(guard(VEDETTA_AUTH_HEADER="Remote-User", VEDETTA_TRUSTED_PROXIES="0.0.0.0/0")[0] == 1, "0.0.0.0/0 as proxy list: no start")
check(guard(VEDETTA_AUTH_HEADER="Remote-User", VEDETTA_TRUSTED_PROXIES="::/0")[0] == 1, "nor ::/0")

# ---- 8b) user names beyond ASCII: the proxy sends UTF-8
os.environ["VEDETTA_AUTH_USERS"] = "jörg"
check(proxy.get("/api/ha/summary", headers={"Remote-User": "jörg".encode("utf-8")}).status_code == 200, "a user name with an umlaut, sent as UTF-8, is in the list")
check(proxy.get("/api/ha/summary", headers={"Remote-User": "JÖRG".encode("utf-8")}).status_code == 200, "case does not matter there either")
# the test client re-encodes every header as UTF-8, so the fallback is checked on the function itself
check(header._text(b"j\xf6rg") == "j\xf6rg" and header._text("j\xf6rg".encode("utf-8")) == "j\xf6rg", "bytes that are not UTF-8 are read as latin-1")
os.environ.pop("VEDETTA_AUTH_USERS")

# ---- 9) docker-run.sh: uvicorn must not apply X-Forwarded-* itself, or the peer would already be the address of X-Forwarded-For
code, line = guard(VEDETTA_AUTH_HEADER="Remote-User", VEDETTA_TRUSTED_PROXIES=PROXY, VEDETTA_PEER_KEPT="")
check(code == 1 and "docker-run.sh" in line, "a start of one's own (no VEDETTA_PEER_KEPT): no start (%s)" % line[:60])
os.environ.pop("VEDETTA_PEER_KEPT")
check(proxy.get("/api/ha/summary", headers=ALICE).status_code == 401, "and without it the header never counts at runtime")
os.environ["VEDETTA_PEER_KEPT"] = "1"
run = open(os.path.join(APP_DIR, "docker-run.sh"), encoding="utf-8").read()
check("--no-proxy-headers" in run and " --proxy-headers" not in run and "--forwarded-allow-ips" not in run, "docker-run.sh starts uvicorn with --no-proxy-headers")
check("python -m app.auth.header" in run and "export VEDETTA_PEER_KEPT=1" in run, "and runs the start-up guard before it, with VEDETTA_PEER_KEPT")

# ---- 10) under the Supervisor none of this exists
os.environ["VEDETTA_MODE"] = "addon"
check('"proxy_login": false' in proxy.get("/ha", headers=ALICE).text, "under the Supervisor the header is not a login (Home Assistant does it)")
os.environ["VEDETTA_MODE"] = "docker"

if failed:
    print("%d FAILED" % failed)
    sys.exit(1)
print("ALL OK")
