# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""The DNS-SD browsing shared by the search (scan_mdns) and by the continuous listener (mdns_listener): a browser that asks for the service types, one for every type seen, and the reading
(SRV, TXT, A) of every instance that is announced. What differs is given by the caller: where a reading goes, how long the request of one instance may take, until when new types are accepted."""
import asyncio
import contextlib
import re
import time
from typing import NamedTuple

from ..applog import logger
from . import mdns_parse

try:        # zeroconf may be missing: then there is no browsing at all (see open)
    from zeroconf import DNSOutgoing, DNSQuestion
except ImportError:
    DNSOutgoing = DNSQuestion = None

_QUERY_FLAGS, _TYPE_PTR, _CLASS_IN = 0x0000, 12, 1          # a standard query, a PTR record, class IN (RFC 1035)
# A DNS-SD service type: _name._tcp or _name._udp in .local. (RFC 6763 section 7; the name is a DNS label, longer than RFC 6335's 15 in the wild).
_SERVICE_TYPE_RE = re.compile(r"_[A-Za-z0-9][A-Za-z0-9_-]{0,62}\._(?:tcp|udp)\.local\.")
# Ceilings on what the network can make the browsing do (anyone on the segment can announce). The largest home among the shared exports
# announced 40 service types and had 62 mDNS cards: both ceilings leave room many times over, so a real home never meets them.
MAX_TYPES = 256          # service types browsed, each with its own browser
MAX_READING = 256        # instance readings in flight at once; each one ends within the info timeout (3 s), so the room comes back fast


def valid_service_type(name) -> bool:
    """True for a well formed service type ("_http._tcp.local."). What the network announces is data from outside: a malformed type ("local.", ".")
    would make zeroconf raise inside the event loop."""
    return isinstance(name, str) and _SERVICE_TYPE_RE.fullmatch(name) is not None


class TypesQuestion:
    """When to ask the network again for its service types. zeroconf asks only in its first ~14 s, so a type that appears later would never be
    browsed: the question is repeated, at intervals that double up to one hour (RFC 6762 section 5.2)."""
    FIRST_S = 60.0
    MAX_S = 3600.0

    def __init__(self, now: float) -> None:
        self.gap = self.FIRST_S
        self.next = now + self.FIRST_S

    def due(self, now: float) -> bool:
        return now >= self.next

    def asked(self, now: float) -> None:
        self.next = now + self.gap
        self.gap = min(self.gap * 2, self.MAX_S)


class _Zeroconf(NamedTuple):
    """The pieces of zeroconf that the browsing uses, imported and created together (zeroconf may be missing): the object, the classes of the browser and of the service info, IPv4 only, the "removed" state."""
    azc: object
    browser: type
    info: type
    v4: object
    removed: object


class Browsing:
    def __init__(self, zc: _Zeroconf, on_found, info_timeout: int, types_window: float | None):
        self.zc, self._on_found, self._info_timeout, self._types_window = zc, on_found, info_timeout, types_window
        self._t0 = time.monotonic()
        self.browsers: list = []
        self.types: set[str] = set()
        self.tasks: set[asyncio.Task] = set()
        self.reading: set[tuple[str, str]] = set()      # the (type, instance) being read now: an announcement of one of them starts nothing
        self._told: set[str] = set()                    # the ceilings already logged (once each)

    @classmethod
    def open(cls, on_found, info_timeout: int, types_window: float | None = None):
        """`on_found((type without .local., instance, address, txt))` is called for every IPv4 address of an instance; `types_window` (seconds) closes the acceptance of new types."""
        from zeroconf import IPVersion, ServiceStateChange  # late: zeroconf may be missing
        from zeroconf.asyncio import AsyncServiceBrowser, AsyncServiceInfo, AsyncZeroconf

        azc = AsyncZeroconf(ip_version=IPVersion.V4Only)
        return cls(_Zeroconf(azc, AsyncServiceBrowser, AsyncServiceInfo, IPVersion.V4Only, ServiceStateChange.Removed), on_found, info_timeout, types_window)

    def start(self) -> None:
        self.browsers.append(self.zc.browser(self.zc.azc.zeroconf, mdns_parse._MDNS_META_TYPE, handlers=[self.on_type]))

    def on_type(self, zeroconf, service_type, name, state_change) -> None:
        # for the meta-query `name` is the announced service type (e.g. _hap._tcp.local.)
        if state_change is self.zc.removed or name in self.types or not valid_service_type(name):
            return
        if self._types_window is not None and time.monotonic() - self._t0 > self._types_window:
            return
        if len(self.types) >= MAX_TYPES:
            self._tell("types", "mDNS: %d tipi di servizio già seguiti, i nuovi sono ignorati", MAX_TYPES)
            return
        self.types.add(name)
        self.browsers.append(self.zc.browser(self.zc.azc.zeroconf, name, handlers=[self.on_instance]))

    def ask_types(self) -> None:
        """One multicast question for the service types (the meta-query of RFC 6763 section 9), through the zeroconf already open: the answers
        reach the browser of the types started by start(). Never stops the caller."""
        if DNSOutgoing is None:
            return
        try:
            out = DNSOutgoing(_QUERY_FLAGS)
            out.add_question(DNSQuestion(mdns_parse._MDNS_META_TYPE, _TYPE_PTR, _CLASS_IN))
            self.zc.azc.zeroconf.async_send(out)
        except Exception:
            logger.debug("Domanda dei tipi mDNS non inviata", exc_info=True)

    def on_instance(self, zeroconf, service_type, name, state_change) -> None:
        key = (service_type, name)
        if state_change is self.zc.removed or key in self.reading:
            return
        if len(self.reading) >= MAX_READING:      # skipped, not queued: a queue would hold what the ceiling is for; the next announcement tries again
            self._tell("reading", "mDNS: %d letture in corso, gli annunci in più sono saltati", MAX_READING)
            return
        self.reading.add(key)
        task = asyncio.ensure_future(self.read_instance(service_type, name))
        self.tasks.add(task)
        task.add_done_callback(lambda done: (self.tasks.discard(done), self.reading.discard(key)))

    def _tell(self, ceiling: str, message: str, value: int) -> None:
        """A ceiling reached, in the log once per browsing."""
        if ceiling not in self._told:
            self._told.add(ceiling)
            logger.warning(message, value)

    async def read_instance(self, stype: str, name: str) -> None:
        info = self.zc.info(stype, name)
        try:
            if not await info.async_request(self.zc.azc.zeroconf, self._info_timeout):
                return
        except Exception:
            return
        suffix = "." + stype
        instance = name.removesuffix(suffix)
        txt = mdns_parse._props_to_txt(info.properties)
        short = stype.removesuffix(".local.")
        for address in info.parsed_addresses(self.zc.v4):
            self._on_found((short, instance, address, txt))

    async def close(self) -> None:
        for browser in self.browsers:
            with contextlib.suppress(Exception):
                await browser.async_cancel()
        for task in list(self.tasks):
            task.cancel()
        with contextlib.suppress(Exception):
            await self.zc.azc.async_close()
