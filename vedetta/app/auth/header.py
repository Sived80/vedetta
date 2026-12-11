# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""The login of a reverse proxy in front of Vedetta (Docker mode, off by default, discussion #81): a forward-auth service (Authelia,
Authentik, oauth2-proxy, tinyauth...) logs the person in and the proxy passes the user name in a header. Vedetta believes the header only
when it comes from a trusted proxy.

- VEDETTA_AUTH_HEADER: the name of the header (Remote-User, X-authentik-username...); empty = off.
- VEDETTA_TRUSTED_PROXIES: the addresses or networks of the proxies (default 127.0.0.1). The header counts only when the TCP peer of the
  connection is one of them: the peer as it arrived, before X-Forwarded-For (forwarded.py keeps it in the scope).
- VEDETTA_AUTH_USERS: optional, the user names allowed (spaces or commas, case does not matter: casefold); empty = everyone the proxy lets
  through.

Start-up guard (problem()): with the header on, VEDETTA_TRUSTED_PROXIES must be written on purpose or Vedetta must listen on loopback only
(VEDETTA_BIND); "*" is refused (anyone could write the header). docker-run.sh also sets VEDETTA_PEER_KEPT=1: it starts uvicorn with
--no-proxy-headers, so the peer forwarded.py keeps is the real one; a start of one's own without it is refused. docker-run.sh runs `python -m app.auth.header` and does not start the app
on a problem; user() also answers None while there is one, so a wrong configuration never opens the page.

A header that does not count (another peer, written twice, empty, too long, a user not in the list) is treated as absent: the normal login
answers, no page tells that the mode exists; the log says it once per peer or user. No session is made from the header: it is checked at
every request, so a logout or a removed user at the proxy ends the access at once. The password login and vedetta-passwd stay."""
import ipaddress
import logging
import os
import re
import sys
import threading

MAX_VALUE = 256
MAX_TOLD = 256
LOOPBACK_NAMES = {"localhost"}
_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,63}")
_VALUE = re.compile(r"[^\x00-\x1f\x7f-\x9f]+")         # no control character, C1 included (the value is read as latin-1)
# Headers with a meaning of their own here or in the proxy chain, or that every browser sends and a proxy passes on: never the user name.
_RESERVED = {"host", "cookie", "origin", "referer", "authorization", "forwarded", "x-real-ip", "x-ingress-path", "x-remote-user-id",
             "x-vedetta-request", "user-agent", "connection", "upgrade", "te", "range", "cache-control", "pragma", "priority", "purpose",
             "dnt", "via", "x-requested-with", "upgrade-insecure-requests", "true-client-ip", "cf-connecting-ip", "cf-ipcountry", "cf-ray",
             "cf-visitor"}
_RESERVED_PREFIXES = ("sec-", "accept", "content-", "x-forwarded-", "if-", "proxy-")
_FORWARD_AUTH = {"x-forwarded-user", "x-forwarded-preferred-username", "x-forwarded-email"}     # oauth2-proxy --pass-user-headers
# The logger of the app by its name, not through applog: `python -m app.auth.header` runs before the app and must not open its log file.
logger = logging.getLogger("dashboard")
_told: dict[str, set[str]] = {}          # kind of line ("peer", "value", "user") -> the keys already told
_told_lock = threading.Lock()


def _words(name: str) -> list[str]:
    return [w.strip() for w in os.environ.get(name, "").replace(",", " ").split() if w.strip()]


def header_name() -> str:
    """The name of the header, lower case; "" when the mode is off."""
    return os.environ.get("VEDETTA_AUTH_HEADER", "").strip().lower()


def trusted_text() -> str:
    """VEDETTA_TRUSTED_PROXIES as written, or the default (the host itself)."""
    return os.environ.get("VEDETTA_TRUSTED_PROXIES", "").strip() or "127.0.0.1"


def trusted_networks() -> list | None:
    """The trusted proxies as networks; None when an entry is not an address or network ("*" and names included). One reading for the
    header and for X-Forwarded-* (forwarded.py), so "192.0.2.5/24" means 192.0.2.0/24 for both."""
    out = []
    for word in trusted_text().replace(",", " ").split():
        try:
            out.append(ipaddress.ip_network(word, strict=False))
        except ValueError:
            return None
    return out


def plain_address(value: str) -> str:
    """An IPv4 address mapped in IPv6 (::ffff:192.0.2.5, what a dual-stack bind like VEDETTA_BIND=:: shows) as the plain IPv4 one."""
    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        return value
    mapped = getattr(address, "ipv4_mapped", None)
    return str(mapped) if mapped else value


def _loopback_bind() -> bool:
    """VEDETTA_BIND names only this host (unset = every interface, as docker-run.sh starts it)."""
    bind = os.environ.get("VEDETTA_BIND", "").strip().lower()
    if bind in LOOPBACK_NAMES:
        return True
    try:
        return ipaddress.ip_address(bind.strip("[]")).is_loopback
    except ValueError:
        return False


def _usable_name(name: str) -> bool:
    """A header name a proxy can set for the user: a plain token, not one with a meaning of its own (_RESERVED, _RESERVED_PREFIXES)."""
    return bool(_NAME.fullmatch(name)) and name not in _RESERVED and (not name.startswith(_RESERVED_PREFIXES) or name in _FORWARD_AUTH)


def problem() -> str | None:
    """Why the header mode cannot start (a line for the log), or None (also when the mode is off)."""
    name = header_name()
    if not name:
        return None
    if os.environ.get("VEDETTA_PEER_KEPT") != "1":
        return ("VEDETTA_AUTH_HEADER needs the start of docker-run.sh (uvicorn with --no-proxy-headers, VEDETTA_PEER_KEPT=1): with a start "
                "of its own uvicorn may take the client from X-Forwarded-For before Vedetta sees who connected")
    if not _usable_name(name):
        return "VEDETTA_AUTH_HEADER is not a usable header name: %r" % name[:64]
    networks = trusted_networks()
    if networks is None or any(net.prefixlen == 0 for net in networks):
        return "VEDETTA_TRUSTED_PROXIES must list addresses or networks (no '*', no names, no 0.0.0.0/0) when VEDETTA_AUTH_HEADER is set"
    if not os.environ.get("VEDETTA_TRUSTED_PROXIES", "").strip() and not _loopback_bind():
        return ("VEDETTA_AUTH_HEADER is set, but VEDETTA_TRUSTED_PROXIES is not and Vedetta listens on the network: write the address of "
                "the reverse proxy in VEDETTA_TRUSTED_PROXIES, or set VEDETTA_BIND=127.0.0.1 for a proxy on the same host")
    return None


def _trusted(peer: str) -> bool:
    try:
        address = ipaddress.ip_address(plain_address(peer))
    except ValueError:
        return False
    return any(address in net for net in trusted_networks() or [])


def _text(raw: bytes) -> str:
    """The value of the header: UTF-8, as proxies send a name like "jörg"; latin-1 only for bytes that are not UTF-8."""
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("latin-1")


def _allowed(user: str) -> bool:
    allowed = {w.casefold() for w in _words("VEDETTA_AUTH_USERS")}
    return not allowed or user.casefold() in allowed


def _tell(kind: str, key: str, text: str, *args) -> None:
    """A line in the log once per key of a kind (a peer, a user): a stranger who sends the header again and again does not fill the log.
    Each kind keeps at most MAX_TOLD keys, and says once when it stops: many strangers never silence the lines about the real proxy."""
    with _told_lock:
        told = _told.setdefault(kind, set())
        if key in told or len(told) > MAX_TOLD:
            return
        told.add(key)
        full = len(told) > MAX_TOLD
    if full:
        logger.warning("Header login: %d different %s lines already, the next ones are not logged until a restart", MAX_TOLD, kind)
        return
    logger.warning(text, *args)


def _value(values: list) -> str | None:
    """The one value of the header, or None when it is written twice, empty, too long or has a control character."""
    value = _text(values[0]).strip() if len(values) == 1 else ""
    return value if value and len(value) <= MAX_VALUE and _VALUE.fullmatch(value) else None


def user(scope, peer: str) -> str | None:
    """The user name the trusted proxy sent with this request, or None (no header, or one that does not count: see the module text)."""
    name = header_name()
    if not name or scope.get("type") != "http":
        return None
    wanted = name.encode("latin-1")
    values = [v for k, v in scope.get("headers", []) if k == wanted]
    if not values:
        return None
    if problem():
        return None
    if not _trusted(peer):
        _tell("peer", peer, "Header %s from %s ignored: not a trusted proxy (VEDETTA_TRUSTED_PROXIES)", name, peer)
        return None
    value = _value(values)
    if value is None:
        _tell("value", peer, "Header %s from %s ignored: written twice, empty, too long or with control characters", name, peer)
        return None
    if not _allowed(value):
        _tell("user", value.casefold(), "A user from the proxy ignored: not in VEDETTA_AUTH_USERS")    # never the name (code scanning #9)
        return None
    return value


def main() -> int:
    """`python -m app.auth.header`: the start-up guard of docker-run.sh. Prints one line for the log; 1 = do not start."""
    found = problem()
    if found:
        print(found)
        return 1
    if header_name():
        # how many, never which: the log goes into the exports and the values are in the configuration (code scanning #9, #10)
        users, proxies = len(_words("VEDETTA_AUTH_USERS")), len(trusted_networks() or [])
        print("Login through the reverse proxy: header %s, %d trusted %s%s" % (
            header_name(), proxies, "proxy" if proxies == 1 else "proxies", ", %d users allowed" % users if users else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
