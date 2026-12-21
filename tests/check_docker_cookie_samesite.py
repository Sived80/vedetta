# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""Discussion #81 (1.3.1): the session cookie of Docker mode inside a frame of ANOTHER site (the dashboard "Webpage" of Home Assistant
on a different domain than Vedetta). SameSite=Lax cookies are not sent in such a frame, so the login never sticks.

VEDETTA_COOKIE_SAMESITE=none is an explicit option, off by default. It turns the session cookie into SameSite=None only when ALL of this holds:
the connection is recognised as HTTPS by the existing checks (the scheme of the request: X-Forwarded-Proto counts only from a trusted
proxy), the cookie is Secure (so VEDETTA_COOKIE_SECURE=false vetoes it), and VEDETTA_FRAME_ANCESTORS names at least one precise HTTPS origin.
Anything else stays Lax, exactly as before. The checks against requests of other sites are not touched: this test also proves that a
change from another site, with the session cookie, is still refused, and that the logout removes the cookie it set.
Invented addresses only (192.0.2.x, documentation range).
    python tools/run_test.py check_docker_cookie_samesite.py"""
import io
import os
import sys
import tempfile

os.environ.setdefault("VEDETTA_DATA_DIR", tempfile.mkdtemp())
os.environ["VEDETTA_MODE"] = "docker"
os.environ.pop("SUPERVISOR_TOKEN", None)
for name in ("VEDETTA_COOKIE_SAMESITE", "VEDETTA_COOKIE_SECURE", "VEDETTA_FRAME_ANCESTORS", "VEDETTA_TRUSTED_PROXIES", "VEDETTA_AUTH_HEADER"):
    os.environ.pop(name, None)
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "vedetta"))
from fastapi.testclient import TestClient  # noqa: E402
from app.main import app  # noqa: E402
from app.auth import store  # noqa: E402
from app.routes import auth_routes  # noqa: E402

failed = 0


def check(cond: bool, msg: str) -> None:
    global failed
    print(("ok: " if cond else "FAILED: ") + msg)
    failed += 0 if cond else 1


GOOD = "correct horse battery staple"
HTTPS_URL = "https://192.0.2.200:8765"
HTTP_URL = "http://192.0.2.200:8765"
HTTPS_ORIGIN = {"Origin": HTTPS_URL}
HTTP_ORIGIN = {"Origin": HTTP_URL}
SAME = {"Sec-Fetch-Site": "same-origin"}
API = {**SAME, "X-Vedetta-Request": "1"}
HA = "https://192.0.2.10:8123"
SESSION = ("__Host-vedetta_session", "vedetta_session")


def client(base_url: str = HTTPS_URL, **kw) -> TestClient:
    return TestClient(app, base_url=base_url, raise_server_exceptions=False, follow_redirects=False, **kw)


def configure(samesite: str | None = None, ancestors: str | None = HA, secure: str | None = None, proxies: str | None = None) -> None:
    for name, value in (("VEDETTA_COOKIE_SAMESITE", samesite), ("VEDETTA_FRAME_ANCESTORS", ancestors), ("VEDETTA_COOKIE_SECURE", secure),
                        ("VEDETTA_TRUSTED_PROXIES", proxies)):
        if value is None:
            os.environ.pop(name, None)
        else:
            os.environ[name] = value


def session_cookie(response) -> str:
    """The Set-Cookie line of the session (not of the language), "" when none."""
    for line in response.headers.get_list("set-cookie"):
        if line.startswith(SESSION) and "Max-Age=0" not in line and 'expires=Thu, 01 Jan 1970' not in line:
            return line
    return ""


def login(base_url: str = HTTPS_URL, headers: dict | None = None, **kw) -> str:
    """One login (a fresh client); the session cookie line it sets."""
    h = {"Origin": base_url, **(headers or {})}
    return session_cookie(client(base_url, **kw).post("/login", data={"password": GOOD}, headers=h))


def flags(line: str) -> set[str]:
    return {part.strip().lower() for part in line.split(";")[1:]}


def is_lax_plain(line: str, secure: bool) -> bool:
    f = flags(line)
    return "samesite=lax" in f and "httponly" in f and "path=/" in f and ("secure" in f) is secure and not any(x.startswith("samesite=n") for x in f)


def is_none_secure(line: str) -> bool:
    f = flags(line)
    return (line.startswith("__Host-vedetta_session=") and "samesite=none" in f and "secure" in f and "httponly" in f and "path=/" in f
            and not any(x.startswith("domain") for x in f))


# ---- 0) the first setup, with the option on, over HTTPS in a frame of Home Assistant: the cookie of the setup is the same kind
configure("none")
setup_code = auth_routes.setup_code.make().replace("-", "")
r = client().post("/setup", data={"code": setup_code, "password": GOOD, "confirm": GOOD}, headers=HTTPS_ORIGIN)
check(r.status_code == 303 and store.has_password(), "the first setup works (%s)" % r.status_code)
check(is_none_secure(session_cookie(r)), "option on + HTTPS + an HTTPS ancestor: the cookie of the setup is SameSite=None; Secure; __Host-: %s" % session_cookie(r))

# ---- 1) default: nothing changes (SameSite=Lax), over HTTPS and over HTTP, whatever the ancestors
configure(None, HA)
check(is_lax_plain(login(), secure=True) and login().startswith("__Host-vedetta_session="), "default over HTTPS: __Host-, Secure, SameSite=Lax: %s" % login())
check(is_lax_plain(login(HTTP_URL), secure=False) and login(HTTP_URL).startswith("vedetta_session="), "default over HTTP: Lax, no Secure: %s" % login(HTTP_URL))
configure(None, None)
check(is_lax_plain(login(), secure=True), "default, no ancestors: Lax")

# ---- 2) the option on, all the conditions met: SameSite=None; Secure; __Host-
configure("none", HA)
line = login()
check(is_none_secure(line), "option on + HTTPS + HTTPS ancestor: SameSite=None; Secure; HttpOnly; Path=/; no Domain: %s" % line)
configure("NONE ", HA + " http://192.0.2.11:8123")
check(is_none_secure(login()), "the value is read without case or spaces, a mix of http and https ancestors is enough")
configure("none", "http://192.0.2.11:8123 " + HA)
check(is_none_secure(login()), "the order of the ancestors does not matter")

# ---- 3) negatives, each one alone: the cookie stays Lax (and Secure only as before)
configure("none", HA)
check(is_lax_plain(login(HTTP_URL), secure=False), "option on, but the page is HTTP: Lax, never SameSite=None without Secure: %s" % login(HTTP_URL))
configure("none", None)
check(is_lax_plain(login(), secure=True), "option on, no ancestor at all: Lax")
configure("none", "http://192.0.2.11:8123")
check(is_lax_plain(login(), secure=True), "option on, only an HTTP ancestor: Lax")
configure("none", "*, https://*.example.com, javascript:alert(1), https://192.0.2.12/path, https://user@192.0.2.12, ftp://192.0.2.12")
check(is_lax_plain(login(), secure=True), "option on, only wildcards, paths, credentials or other schemes (all dropped as ancestors): Lax")
configure("none", HA, secure="false")
check(is_lax_plain(login(), secure=False) and "samesite=none" not in flags(login()), "VEDETTA_COOKIE_SECURE=false vetoes the option: Lax, no Secure: %s" % login())
configure("none", HA, secure="true")
check(is_none_secure(login()), "VEDETTA_COOKIE_SECURE=true with the option: still None; Secure")
for wrong in ("", "lax", "strict", "true", "1", "yes", "on", "nonee", "no ne", "auto"):
    configure(wrong, HA)
    check(is_lax_plain(login(), secure=True), "VEDETTA_COOKIE_SAMESITE=%r is not the option: Lax" % wrong)

# ---- 4) the HTTPS of a proxy: only X-Forwarded-Proto from a trusted proxy counts (forwarded.py), the option needs no more than that
configure("none", HA)
fwd = {"X-Forwarded-Proto": "https", "Origin": HTTPS_URL, "X-Forwarded-Host": "192.0.2.200:8765"}
r = client(HTTP_URL, client=("192.0.2.99", 50000)).post("/login", data={"password": GOOD}, headers={**SAME, **fwd})
check(r.status_code == 303 and is_lax_plain(session_cookie(r), secure=False),
      "X-Forwarded-Proto https from an address that is not a trusted proxy: ignored, Lax, no Secure: %s %s" % (r.status_code, session_cookie(r)))
configure("none", HA, proxies="192.0.2.99")
r = client(HTTP_URL, client=("192.0.2.99", 50000)).post("/login", data={"password": GOOD}, headers={**SAME, **fwd})
check(is_none_secure(session_cookie(r)), "the same header from a trusted proxy: HTTPS recognised, SameSite=None; Secure: %s" % session_cookie(r))
configure("none", HA, proxies="192.0.2.99")
r = client(HTTP_URL, client=("192.0.2.99", 50000)).post("/login", data={"password": GOOD}, headers={**SAME, "X-Forwarded-Proto": "http", "Origin": HTTP_URL})
check(is_lax_plain(session_cookie(r), secure=False), "a trusted proxy saying http: Lax")

# ---- 5) under the Supervisor there is no login at all
configure("none", HA)
os.environ["VEDETTA_MODE"] = "addon"
check(client().post("/login", data={"password": GOOD}, headers=HTTPS_ORIGIN).status_code == 404, "under the Supervisor /login is 404, the option does nothing")
os.environ["VEDETTA_MODE"] = "docker"

# ---- 6) with SameSite=None the checks against other sites are exactly the same ones
configure("none", HA)
web = client()
r = web.post("/login", data={"password": GOOD}, headers=HTTPS_ORIGIN)
check(is_none_secure(session_cookie(r)), "login for the checks below (SameSite=None)")
check(web.get("/api/ha/summary").status_code == 200 and web.get("/ha").status_code == 200, "the session works in the frame (page and API)")
page = client().get("/login")
check(page.status_code == 200 and "frame-ancestors 'self' %s;" % HA in page.headers.get("content-security-policy", "") and "x-frame-options" not in page.headers,
      "the login page itself may be shown in the frame of the configured origin, and only there: %s" % page.headers.get("content-security-policy", "")[-80:])
check('name="password"' in page.text and "<script" not in page.text, "the login form is plain HTML (no script to run in the frame)")
h = web.get("/ha").headers
check("frame-ancestors 'self' %s;" % HA in h.get("content-security-policy", "") and "x-frame-options" not in h, "the page is framed only by the configured origin: %s" % h.get("content-security-policy", "")[-80:])
check(web.post("/api/refresh", headers={"X-Vedetta-Request": "1", "Sec-Fetch-Site": "cross-site"}).status_code == 403, "a change from another site is refused even with the cookie")
check(web.post("/api/refresh", headers={"X-Vedetta-Request": "1", "Sec-Fetch-Site": "same-site"}).status_code == 403, "same-site (not same-origin) is refused too")
check(web.post("/api/refresh", headers={"X-Vedetta-Request": "1", "Origin": HA}).status_code == 403, "an Origin of the Home Assistant page is refused: the frame of Vedetta itself sends its own Origin")
check(web.post("/api/refresh", headers={"X-Vedetta-Request": "1", "Origin": "null"}).status_code == 403, "Origin null is refused")
check(web.post("/api/refresh", headers=SAME).status_code == 403, "a change without X-Vedetta-Request is refused")
check(web.post("/api/refresh", headers={"X-Vedetta-Request": "1"}).status_code == 403, "a change with no origin information at all is refused")
check(web.post("/api/refresh", headers=API).status_code == 200, "a change from the page of Vedetta itself goes through")
check(web.post("/login", data={"password": GOOD}, headers={"Origin": HA}).status_code == 403, "a login form from the page of Home Assistant is refused")
check(web.post("/logout", headers={"Origin": HA}).status_code == 403 and web.get("/api/ha/summary").status_code == 200,
      "a logout from another site is refused, the session stays")
check(client().get("/api/ha/summary").status_code == 401 and client().get("/ha").status_code == 303, "without the cookie the API answers 401 and the page leads to the login")
check(client().post("/api/refresh", headers=API).status_code == 401, "a change without the cookie is 401")
check(web.get("/setup").status_code == 404, "/setup stays gone after the first password")

# ---- 7) logout removes the cookie with the same attributes (a browser accepts it from a frame only with SameSite=None; Secure)
r = web.post("/logout", headers={**SAME, **HTTPS_ORIGIN})
gone = [line for line in r.headers.get_list("set-cookie") if line.startswith("__Host-vedetta_session=")]
check(r.status_code == 303 and r.headers["location"] == "/login", "logout leads to the login")
check(len(gone) == 1 and "max-age=0" in gone[0].lower() and "samesite=none" in flags(gone[0]) and "secure" in flags(gone[0]) and "path=/" in flags(gone[0]),
      "the logout removes the __Host- cookie with SameSite=None; Secure; Path=/: %s" % gone)
check(web.get("/api/ha/summary").status_code == 401, "and the session is closed on the server")
others = [line for line in r.headers.get_list("set-cookie") if line.startswith("vedetta_session=")]
check(all("samesite=none" not in flags(line) for line in others), "the plain-name cookie is never given SameSite=None (a browser would drop it without Secure): %s" % others)
configure(None, HA)
web = client()
web.post("/login", data={"password": GOOD}, headers=HTTPS_ORIGIN)
r = web.post("/logout", headers=SAME)
gone = [line for line in r.headers.get_list("set-cookie") if line.startswith("__Host-vedetta_session=")]
check(len(gone) == 1 and "samesite=lax" in flags(gone[0]) and "samesite=none" not in flags(gone[0]), "default: the logout removes it with SameSite=Lax as before: %s" % gone)
check(web.get("/api/ha/summary").status_code == 401, "default: the session is closed")

# ---- 8) a password set from the host still closes the sessions of a SameSite=None login
configure("none", HA)
web = client()
web.post("/login", data={"password": GOOD}, headers=HTTPS_ORIGIN)
check(web.get("/api/ha/summary").status_code == 200, "before: the session is open")
from app.auth import cli  # noqa: E402
sys.stdin = io.StringIO("another long passphrase for vedetta\n")
check(cli.main(["--stdin"]) == 0 and web.get("/api/ha/summary").status_code == 401, "vedetta-passwd closes the session of a SameSite=None login too")

if failed:
    print("%d FAILED" % failed)
    sys.exit(1)
print("ALL OK")
