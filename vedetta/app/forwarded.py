# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""X-Forwarded-* in Docker mode, inside the app instead of uvicorn (discussion #81).

uvicorn's own --proxy-headers replaces the client address of the scope with the one of X-Forwarded-For before the app sees the request:
then nothing could tell any more which machine opened the connection, and the login through a proxy header (auth/header.py) and the
"only inside the container" of /healthz (access.py) need exactly that. So in Docker uvicorn starts with --no-proxy-headers
(docker-run.sh), and this middleware, the outermost one:
1. keeps the TCP peer as it arrived in scope["vedetta.peer"] (an IPv4 address mapped in IPv6 as the plain one);
2. then runs uvicorn's ProxyHeadersMiddleware with VEDETTA_TRUSTED_PROXIES, as --forwarded-allow-ips did: the scheme and the client
   address come from X-Forwarded-* only for those proxies, so the log, the wait after wrong passwords and the Secure cookie see the same
   as before.
Under the Supervisor it does nothing: run.sh starts uvicorn as before and ingress.py answers only the Supervisor."""
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

from . import runtime
from .auth import header

PEER = "vedetta.peer"


def peer(scope) -> str:
    """The address that opened the connection (Docker: kept before X-Forwarded-For; otherwise the client of the scope)."""
    return scope.get(PEER) or client(scope)


def client(scope) -> str:
    """The client address of the scope: after X-Forwarded-For of a trusted proxy, the browser behind it."""
    return (scope.get("client") or ("",))[0] or ""


class ForwardedMiddleware:
    def __init__(self, app) -> None:
        self.app = app
        self._forwarded: dict[str, ProxyHeadersMiddleware] = {}

    def _proxy_headers(self) -> ProxyHeadersMiddleware:
        """uvicorn's middleware for the trusted list of now (read again when the variable changes: the tests change it)."""
        text = header.trusted_text()
        if text not in self._forwarded:
            networks = header.trusted_networks()
            hosts = [str(n) for n in networks] if networks is not None else [w for w in text.replace(",", " ").split() if w]   # uvicorn's own reading for "*"
            self._forwarded = {text: ProxyHeadersMiddleware(self.app, trusted_hosts=hosts)}
        return self._forwarded[text]

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] not in ("http", "websocket") or not runtime.is_docker():
            await self.app(scope, receive, send)
            return
        if scope.get("client"):
            host, port = scope["client"]
            scope["client"] = (header.plain_address(host), port)      # ::ffff:192.0.2.5 compared as 192.0.2.5, here and in X-Forwarded-*
        scope[PEER] = client(scope)
        await self._proxy_headers()(scope, receive, send)
