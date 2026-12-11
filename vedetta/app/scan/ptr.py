# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""The name the configured DNS gives an address (#120): an ordinary reverse question (PTR) to the resolver of the host, never a packet to the
device. Used for the devices behind the router that answered the ping, also on a network that allows only presence: the ping says who is
there, this only gives a name. The first label of the answer is kept ("cam-garage" of "cam-garage.home.lan": the domain is the network's,
not the device's). One question a day per address (an address without a name: one an hour); a slow, failing or empty answer is no name, never
an error and never a reason to think the device is away. Kept in memory only: after a restart the names are asked again."""
import asyncio
import ipaddress
import socket
import time

TTL_S = 86400          # a name found is asked again after a day
MISS_TTL_S = 3600      # an address without a name, after an hour
TIMEOUT_S = 2.0        # a resolver slower than this gives no name
PARALLEL = 8           # questions at the same time
_cache: dict[str, tuple[str | None, float]] = {}


async def resolve(ip: str) -> str | None:
    """The name the resolver of the host gives the address (getnameinfo: /etc/hosts, then DNS), or None."""
    host, _ = await asyncio.get_running_loop().getnameinfo((ip, 0), socket.NI_NAMEREQD)
    return host


def host_label(name) -> str | None:
    """The first label of a DNS name, or None when there is none (an address given back as its own name, a reverse zone name)."""
    if not isinstance(name, str):
        return None
    name = name.strip().rstrip(".")
    if not name or name.lower().endswith(".arpa"):
        return None
    try:
        ipaddress.ip_address(name)
        return None
    except ValueError:
        pass
    label = name.split(".", 1)[0].strip()
    return label or None


async def lookup(ips, now: float | None = None) -> dict[str, str]:
    """Asks the addresses whose answer is not fresh (at most PARALLEL at a time), then gives {address: name} of `ips` that have a name."""
    now = time.time() if now is None else now
    due = [ip for ip in dict.fromkeys(ips) if not _fresh(ip, now)]
    gate = asyncio.Semaphore(PARALLEL)

    async def one(ip):
        async with gate:
            _cache[ip] = (await _ask(ip), now)

    await asyncio.gather(*(one(ip) for ip in due))
    return {ip: name for ip in ips if (name := name_of(ip))}


async def _ask(ip: str) -> str | None:
    try:
        return host_label(await asyncio.wait_for(resolve(ip), TIMEOUT_S))
    except (OSError, asyncio.TimeoutError, UnicodeError, ValueError):
        return None


def _fresh(ip: str, now: float) -> bool:
    name, at = _cache.get(ip, (None, None))
    return at is not None and now - at < (TTL_S if name else MISS_TTL_S)


def name_of(ip) -> str | None:
    """The name last found for the address, or None."""
    return (_cache.get(ip) or (None, 0))[0]


def forget() -> None:
    _cache.clear()
