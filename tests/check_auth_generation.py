# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""1.1.1: a password change closes every session, also in the edge cases a code review found in 1.1.0 (each check failed before the fix):
a) a login whose scrypt check was running while the password changed (vedetta-passwd from the host) got a new session with the old
   password: now the session is tied to the "generation" of the password read before the check, and a change during it makes the login fail;
b) a session made in the same second as the change survived (the old rule compared whole seconds: created >= changed_at);
c) the command runs in another process: the generation it writes is seen by the app at once, even when the app writes its old sessions back;
d) a login that re-hashes the password (stronger parameters) while the password changed wrote the OLD password back over the new one;
e) a re-hash is not a change of password: the other open sessions stay open;
f) the files of 1.1.0 (no generation): their sessions stay valid until the next change, then they close.
Invented addresses only.
    python tools/run_test.py check_auth_generation.py"""
import json
import os
import subprocess
import sys
import tempfile
import time

os.environ.setdefault("VEDETTA_DATA_DIR", tempfile.mkdtemp())
os.environ["VEDETTA_MODE"] = "docker"
os.environ.pop("SUPERVISOR_TOKEN", None)
VEDETTA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "vedetta")
sys.path.insert(0, VEDETTA)
from fastapi.testclient import TestClient  # noqa: E402
from app.main import app  # noqa: E402
from app.auth import passwords, store  # noqa: E402
from app.routes import auth_routes  # noqa: E402

failed = 0


def check(cond: bool, msg: str) -> None:
    global failed
    print(("ok: " if cond else "FAILED: ") + msg)
    failed += 0 if cond else 1


OLD, NEW, THIRD = "correct horse battery staple", "another long passphrase here", "a third long passphrase now"
SAME = {"Sec-Fetch-Site": "same-origin"}
real_verify, real_rehash = passwords.verify, passwords.needs_rehash


def client(address="192.0.2.10") -> TestClient:
    return TestClient(app, raise_server_exceptions=False, follow_redirects=False, client=(address, 1), base_url="http://192.0.2.200:8765")


def fresh(password: str) -> None:
    """The password set from scratch, no throttle, no hooks."""
    passwords.verify, passwords.needs_rehash = real_verify, real_rehash
    auth_routes.throttle_login.__init__()
    auth_routes.throttle_setup.__init__()
    store.set_password_hash(passwords.hash_password(password))


def logged_in(web: TestClient, password: str):
    return web.post("/login", data={"password": password}, headers=SAME)


def is_open(web: TestClient) -> bool:
    return web.get("/api/ha/summary").status_code == 200


def start_of_a_second() -> None:
    """Waits for the first half of a second, so a login and a change that follow at once share the same whole second."""
    while time.time() % 1 > 0.3:
        time.sleep(0.02)


NEW_HASH = passwords.hash_password(NEW)

# ---- a) the password changes while the login checks the old one
fresh(OLD)
web = client()


def verify_then_reset(password, stored):
    ok = real_verify(password, stored)
    store.set_password_hash(NEW_HASH)            # vedetta-passwd, from the host, during the scrypt of this login
    return ok


passwords.verify = verify_then_reset
r = logged_in(web, OLD)
passwords.verify = real_verify
check(r.status_code != 303 and not r.cookies, "a login checked against the old password while it changed gets no session (%d)" % r.status_code)
check(not is_open(web), "and nothing is open with the old password")
check(real_verify(NEW, store.password_hash()), "the new password stays the one stored")

# ---- b) a session made in the same second as the change, with the old sessions written back by the app
fresh(OLD)
web = client()
passwords.verify = lambda password, stored: password == OLD     # instant: the login and the change fall in the same second
start_of_a_second()
logged_in(web, OLD)
saved = store.SESSIONS_PATH.read_text(encoding="utf-8")
store.set_password_hash(NEW_HASH)
second = int(time.time()) == int(json.loads(saved)[next(iter(json.loads(saved)))]["created"])
time.sleep(0.05)                                   # a later write (file times are coarse: the same tick would hide it)
store.SESSIONS_PATH.write_text(saved, encoding="utf-8")
passwords.verify = real_verify
check(second, "(the login and the change are in the same second)")
check(not is_open(web), "a session made in the same second as the change is closed")

# ---- c) the command in another process
fresh(OLD)
web = client()
start_of_a_second()
logged_in(web, OLD)
check(is_open(web), "a session is open before the command")
saved = store.SESSIONS_PATH.read_text(encoding="utf-8")
before = json.loads(store.AUTH_PATH.read_text(encoding="utf-8")).get("generation")
cmd = subprocess.run([sys.executable, "-m", "app.auth.cli", "--stdin"], input=NEW + "\n", capture_output=True, text=True, cwd=VEDETTA,
                     env={**os.environ}, timeout=120)
check(cmd.returncode == 0, "vedetta-passwd ran: %s" % (cmd.stdout.strip() or cmd.stderr.strip())[:120])
time.sleep(0.05)
store.SESSIONS_PATH.write_text(saved, encoding="utf-8")         # the app writes its old sessions back in the same instant
after = json.loads(store.AUTH_PATH.read_text(encoding="utf-8")).get("generation")
check(isinstance(before, int) and after == before + 1, "the command raised the generation by one: %r -> %r" % (before, after))
check(not is_open(web), "the session made in the same second as the command is closed in the app")
check(logged_in(client(), NEW).status_code == 303, "and the new password opens a session")

# ---- d) a re-hash during a change does not bring the old password back
fresh(OLD)
passwords.needs_rehash = lambda stored: True
passwords.verify = verify_then_reset
r = logged_in(client(), OLD)
passwords.verify, passwords.needs_rehash = real_verify, real_rehash
check(real_verify(NEW, store.password_hash()) and not real_verify(OLD, store.password_hash()),
      "a re-hash after a check that raced with a change does not write the old password back")

# ---- e) a re-hash keeps the other sessions open
fresh(OLD)
phone = client("192.0.2.11")
logged_in(phone, OLD)
check(is_open(phone), "a first session is open")
passwords.needs_rehash = lambda stored: stored == store.password_hash()      # once: the new hash no longer needs it
r = logged_in(client("192.0.2.12"), OLD)
passwords.needs_rehash = real_rehash
check(r.status_code == 303, "a login that re-hashes the password opens its session")
check(real_verify(OLD, store.password_hash()), "the password is the same after the re-hash")
check(is_open(phone), "and the other session stays open: a re-hash is not a change of password")

# ---- f) the files of 1.1.0, without a generation
fresh(OLD)
sid = "invented-session-id-of-version-1-1-0-for-this-check-only-123456"
now = int(time.time())
store.AUTH_PATH.write_text(json.dumps({"password": passwords.hash_password(OLD), "changed_at": now - 60}), encoding="utf-8")
store.SESSIONS_PATH.write_text(json.dumps({store._digest(sid): {"created": now - 30, "seen": now - 30}}), encoding="utf-8")
store.forget_cache()
check(store.valid(sid), "a session of 1.1.0 stays valid after the update")
row_old = json.loads(store.SESSIONS_PATH.read_text(encoding="utf-8"))
store.set_password_hash(passwords.hash_password(THIRD))
store.SESSIONS_PATH.write_text(json.dumps(row_old), encoding="utf-8")
check(not store.valid(sid), "and it closes at the next change of password, even written back")
older = "invented-session-id-made-before-the-last-change-in-1-1-0-abcdef"
store.AUTH_PATH.write_text(json.dumps({"password": passwords.hash_password(OLD), "changed_at": now}), encoding="utf-8")
store.SESSIONS_PATH.write_text(json.dumps({store._digest(older): {"created": now - 30, "seen": now - 30}}), encoding="utf-8")
store.forget_cache()
check(not store.valid(older), "a 1.1.0 session made before the last 1.1.0 change stays closed")

if failed:
    print("FAILED: %d" % failed)
    sys.exit(1)
print("ALL OK")
