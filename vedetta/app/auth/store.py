# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""The password hash and the open sessions, on disk.

- /data/auth.json: {"password": "<scrypt$...>", "changed_at": <time>, "generation": <n>}; nothing else.
- /data/sessions.json: {"<sha256 of the session id>": {"created": t, "seen": t, "gen": n}}. The id itself lives only in the cookie of the
  browser: the file, a backup or an export of it cannot open a session (OWASP Session Management: store a digest).

Both files are written atomically, readable by their owner only (0600: mkstemp), and are never part of an export (export/: the
files it reads are named one by one, and the final check refuses a "scrypt$" text). A session ends after IDLE_S without a request
or ABSOLUTE_S after the login, at the logout, and for every session when the password changes. At most MAX_SESSIONS stay (the
oldest go first). A lock guards the in-memory copy: the requests of the page arrive in parallel.

Every change of the password raises the "generation" in auth.json, and a session is valid only with the generation it was born with,
whatever sessions.json says: the command that sets the password runs in another process, and the app could write the old sessions back
in the same instant (security review, 1.1.0). A login takes the generation BEFORE its scrypt check and gets its session only if the
generation is still the same (a change during the check makes it fail: code review of 1.1.0, which also found a session made in the same
whole second as the change alive). A re-hash of the same password (stronger parameters) keeps the generation and the sessions, and is
written only if nothing changed meanwhile. The files of 1.1.0 have no generation: theirs is 0, and their sessions keep the old rule
(made after "changed_at") until the next change. Two writers (the app, the command) are serialised by a lock file where the system has one."""
import hashlib
import json
import secrets
import os
import threading
import time
from contextlib import contextmanager

from ..atomic import write_atomic
from ..paths import DATA_DIR

AUTH_PATH = DATA_DIR / "auth.json"
SESSIONS_PATH = DATA_DIR / "sessions.json"
IDLE_S = 12 * 3600
ABSOLUTE_S = 30 * 24 * 3600
MAX_SESSIONS = 20
SEEN_WRITE_S = 300            # the time of the last request is written at most every 5 minutes (not at each request)
_lock = threading.RLock()
_sessions: dict[str, dict] | None = None


def _digest(session_id: str) -> str:
    return hashlib.sha256(session_id.encode("utf-8")).hexdigest()


def _read(path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _write(path, data: dict) -> None:
    write_atomic(path, lambda f: json.dump(data, f), "." + path.stem + "-")


# ---- the password

def _hash_of(data: dict) -> str | None:
    value = data.get("password")
    return value if isinstance(value, str) and value.startswith("scrypt$") else None


def _generation_of(data: dict) -> int:
    value = data.get("generation")
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else 0


def password_hash() -> str | None:
    """The stored form of the password; None before the first setup."""
    return _hash_of(_read(AUTH_PATH))


def credentials() -> tuple[str | None, int]:
    """The stored hash and its generation, read together (one read of the file): a login checks the first and opens its session with
    the second."""
    data = _read(AUTH_PATH)
    return _hash_of(data), _generation_of(data)


def has_password() -> bool:
    return password_hash() is not None


@contextmanager
def _writers():
    """The app and the command (another process) write auth.json one at a time: a lock file next to it (POSIX; without fcntl, as on a
    development machine, only the lock of this process)."""
    with _lock:
        try:
            import fcntl
        except ImportError:
            yield
            return
        AUTH_PATH.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(AUTH_PATH.parent / ".auth.lock", os.O_RDWR | os.O_CREAT, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            yield
        finally:
            os.close(fd)


def set_password_hash(stored: str, *, if_generation: int | None = None, same_password: bool = False) -> int | None:
    """Saves a password hash. A new password raises the generation and closes every session (the old password, or whoever knew it, is
    out); `same_password` (a re-hash) keeps both. With `if_generation` nothing is written unless the generation on disk is still that
    one. Returns the generation now stored, None when nothing was written."""
    global _changed_at, _generation
    with _writers():
        data = _read(AUTH_PATH)
        current = _generation_of(data)
        if if_generation is not None and current != if_generation:
            return None
        if same_password:
            gen, changed = current, data.get("changed_at") if isinstance(data.get("changed_at"), int) else 0
        else:
            gen, changed = current + 1, int(time.time())
        _write(AUTH_PATH, {"password": stored, "changed_at": changed, "generation": gen})
        _changed_at, _generation = changed, gen
        _forget_auth_stamp()
        if not same_password:
            drop_all()
        return gen


# ---- the sessions

def _stamp(path) -> tuple | None:
    """When a file last changed, and which file it is: the command that sets the password runs in another process (docker exec), and
    the sessions it closes must close here at once, not at the next restart. The inode counts too: every write of the app is atomic (a
    new file), so two of its writes inside one tick of the file clock are still told apart."""
    try:
        st = path.stat()
    except OSError:
        return None
    return (st.st_mtime_ns, st.st_ino, st.st_size)


_sessions_stamp: tuple | None = None
_auth_stamp: tuple | None = None
_auth_known = False
_changed_at = 0
_generation = 0


def _forget_auth_stamp() -> None:
    global _auth_stamp, _auth_known
    _auth_stamp, _auth_known = None, False


def _refresh_auth() -> None:
    """The generation and the time of the last change, read again whenever auth.json changed on disk (its own stamp: a write of the
    sessions never hides a change of the password)."""
    global _auth_stamp, _auth_known, _changed_at, _generation
    stamp = _stamp(AUTH_PATH)
    if _auth_known and stamp == _auth_stamp:
        return
    data = _read(AUTH_PATH)
    changed = data.get("changed_at")
    _changed_at = changed if isinstance(changed, int) else 0
    _generation = _generation_of(data)
    _auth_stamp, _auth_known = stamp, True


def _all() -> dict[str, dict]:
    global _sessions, _sessions_stamp
    _refresh_auth()
    stamp = _stamp(SESSIONS_PATH)
    if _sessions is None or stamp != _sessions_stamp:
        raw = _read(SESSIONS_PATH)
        _sessions = {k: v for k, v in raw.items() if isinstance(k, str) and len(k) == 64 and isinstance(v, dict)}
        _sessions_stamp = stamp
    return _sessions


def _born_now(row: dict) -> bool:
    """The session belongs to the current password: its generation is the current one; a session of 1.1.0 (no generation) only while
    the generation is still 0, and made after the last change of 1.1.0."""
    gen = row.get("gen")
    if gen is None:
        created = row.get("created", 0)
        return _generation == 0 and isinstance(created, (int, float)) and created >= _changed_at
    return isinstance(gen, int) and not isinstance(gen, bool) and gen == _generation


def _alive(row: dict, now: float) -> bool:
    created, seen = row.get("created", 0), row.get("seen", 0)
    return (isinstance(created, (int, float)) and isinstance(seen, (int, float)) and _born_now(row)
            and now - created < ABSOLUTE_S and now - seen < IDLE_S)


def generation() -> int:
    """The generation of the stored password (0 before the first change made by this version)."""
    with _lock:
        _refresh_auth()
        return _generation


def new_session(generation_seen: int) -> str | None:
    """A new session (a new id at every login: OWASP, against session fixation) for the password of `generation_seen`, the generation
    read before the password was checked. None, and no session, when the password changed meanwhile. Returns the id for the cookie."""
    session_id = secrets.token_urlsafe(32)
    now = int(time.time())
    with _lock:
        _forget_auth_stamp()                       # the file itself, not a stamp: a change in this very tick must not slip through
        rows = {k: v for k, v in _all().items() if _alive(v, now)}
        if generation_seen != _generation:
            return None
        rows[_digest(session_id)] = {"created": now, "seen": now, "gen": _generation}
        if len(rows) > MAX_SESSIONS:
            rows = dict(sorted(rows.items(), key=lambda kv: kv[1]["seen"])[-MAX_SESSIONS:])
        _replace(rows)
    return session_id


def valid(session_id: str | None) -> bool:
    """True for an open session; it also notes the time of this request (for the idle limit)."""
    if not session_id or len(session_id) > 128:
        return False
    key, now = _digest(session_id), int(time.time())
    with _lock:
        rows = _all()
        row = rows.get(key)
        if row is None:
            return False
        if not _alive(row, now):
            rows.pop(key, None)
            _replace(rows)
            return False
        if now - row["seen"] >= SEEN_WRITE_S:
            row["seen"] = now
            _replace(rows)
        return True


def drop(session_id: str | None) -> None:
    """The logout: this session is closed on the server, not only forgotten by the browser."""
    if not session_id:
        return
    with _lock:
        rows = _all()
        if rows.pop(_digest(session_id), None) is not None:
            _replace(rows)


def drop_all() -> None:
    with _lock:
        _replace({})


def _replace(rows: dict) -> None:
    global _sessions, _sessions_stamp
    _sessions = rows
    _write(SESSIONS_PATH, rows)
    _sessions_stamp = _stamp(SESSIONS_PATH)


def forget_cache() -> None:
    """Reads the files again at the next call (the command that changes the password runs in another process; the tests too)."""
    global _sessions
    with _lock:
        _sessions = None
        _forget_auth_stamp()
