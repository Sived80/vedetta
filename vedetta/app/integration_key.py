# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""The key of the Home Assistant integration "Vedetta" (the two dashboard cards).

The integration runs inside Home Assistant and reads the data of the cards from this app over HTTP, on the paths under PREFIX. Those paths
need this key in the header `Authorization: Bearer <key>`; nothing else opens them, and the rest of the app keeps its own rules.
- Under the Supervisor the key is made once (a random secret, the file integration_key in /data, mode 600) and given to Home Assistant
  through the discovery of the Supervisor (ha/integration_link.py): the person only presses Configure.
- In Docker the key is the secret "integration_key" (VEDETTA_INTEGRATION_KEY_FILE, /run/secrets/integration_key or
  VEDETTA_INTEGRATION_KEY) when one is set; a secret too short is refused (None: the paths answer 401). Without one the key is made once in
  /data, as under the Supervisor: with the configuration of Home Assistant mounted, ha/integration_link.py hands it over in link.json.
The comparison takes the same time whatever the key sent (secrets.compare_digest)."""
import os
import secrets
import threading

from . import paths, runtime
from .atomic import write_atomic

PREFIX = "/api/integration/"
KEY_FILE = "integration_key"
MIN_LENGTH = 24                     # a key written by hand in Docker: shorter than this is refused (a guessable key opens the data)
_lock = threading.Lock()
_cached: str | None = None


def key() -> str | None:
    """The key, or None (Docker without a key, or a key too short)."""
    global _cached
    if runtime.is_docker():
        value = runtime.secret(KEY_FILE)
        if value:
            return value if len(value) >= MIN_LENGTH else None
    with _lock:
        if _cached is None:
            _cached = _load_or_make()
        return _cached


def _load_or_make() -> str:
    path = paths.data_path(KEY_FILE)
    try:
        value = path.read_text(encoding="utf-8").strip()
        if len(value) >= MIN_LENGTH:
            return value
    except (OSError, UnicodeDecodeError):
        pass
    value = secrets.token_urlsafe(32)
    write_atomic(path, lambda f: f.write(value + "\n"), ".integration_key-")
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return value


def accepted(authorization: str | None) -> bool:
    """The header Authorization carries the key."""
    expected = key()
    if not expected or not authorization:
        return False
    scheme, _, given = authorization.strip().partition(" ")
    return scheme.lower() == "bearer" and secrets.compare_digest(given.strip().encode(), expected.encode())


def header_of(scope) -> str:
    """The header Authorization of an ASGI request."""
    for name, value in scope.get("headers", []):
        if name == b"authorization":
            return value.decode("latin-1")
    return ""


def is_integration_path(path: str) -> bool:
    return path.startswith(PREFIX)


def forget() -> None:
    """For the tests: the next key() reads the file again."""
    global _cached
    with _lock:
        _cached = None
