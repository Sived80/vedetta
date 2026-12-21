# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""The client of the Vedetta app: two calls, both with the key of the integration (the app refuses everything else).
GET /api/integration/cards: the data of the cards, in the language asked. POST /api/integration/check: one check cycle now.
Both carry the installed version of the integration in a header, so the app can tell an old integration; with no version only the key is sent."""
from __future__ import annotations

import asyncio
import time

import aiohttp

from .const import CACHE_S, TIMEOUT_S, VERSION_HEADER


class VedettaError(Exception):
    """The app cannot be reached or answered with an error."""


class VedettaAuthError(VedettaError):
    """The app refused the key."""


class VedettaClient:
    def __init__(self, session: aiohttp.ClientSession, base_url: str, key: str, version: str = "") -> None:
        self._session = session
        self._base = base_url.rstrip("/")
        self._headers = {"Authorization": "Bearer " + key}
        if version:
            self._headers[VERSION_HEADER] = version
        self._cache: dict[str, tuple[float, dict]] = {}
        self._lock = asyncio.Lock()

    @property
    def base_url(self) -> str:
        return self._base

    async def _request(self, method: str, path: str, params: dict | None = None) -> dict:
        try:
            async with asyncio.timeout(TIMEOUT_S):
                async with self._session.request(method, self._base + path, params=params,
                                                 headers=self._headers) as reply:
                    if reply.status == 401:
                        raise VedettaAuthError("key refused")
                    if reply.status >= 400:
                        raise VedettaError("HTTP %s" % reply.status)
                    return await reply.json()
        except (aiohttp.ClientError, TimeoutError) as exc:
            raise VedettaError(str(exc) or type(exc).__name__) from exc

    async def cards(self, lang: str = "") -> dict:
        """The data of the cards; one answer kept CACHE_S seconds per language (several cards, one request)."""
        async with self._lock:
            hit = self._cache.get(lang)
            if hit and time.monotonic() - hit[0] < CACHE_S:
                return hit[1]
            data = await self._request("GET", "/api/integration/cards", {"lang": lang} if lang else None)
            self._cache[lang] = (time.monotonic(), data)
            return data

    async def check(self) -> None:
        self._cache.clear()
        await self._request("POST", "/api/integration/check")
