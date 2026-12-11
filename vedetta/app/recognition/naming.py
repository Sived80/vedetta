# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""Device names. Principles shared with the other projects (NetAlertX, Home
Assistant, Pi-hole): each source proposes a name, useless names are discarded, among
the remaining ones the most reliable source wins, a hand-chosen name is never
touched and, if nothing is found, the IP address remains.

The name is saved together with its source ("name_source"): "user" = chosen by the user
(never overwritten); the others are automatic sources, and a later scan
may replace the name only with one from a more reliable source."""
import re
from . import brands

# Higher = more reliable. "adapter": name given by the device itself via its
# open API (Shelly); "mdns": name published by the device (service with a
# user-chosen name or .local hostname); "upnp": friendlyName; "dhcp":
# hostname announced to the router; "dns": the name the DNS gives the address (scan/ptr, #120: devices behind the router);
# "netbios": Windows/Samba name; "nmap": reverse DNS asked by nmap during a deep search.
# "onvif": name declared via ONVIF (often generic, e.g. "IPCAM"), hence last.
# "tls": host name in the device's certificate (local network names only, see cn_host).
# "weak": system placeholder name ("Android_MGDZ1OUL"): better than the IP, worse than any other.
ANNOUNCED_SOURCES = ("dhcp", "mdns")       # the sources in which the device itself says its name: the card then remembers which MAC said it (name_mac)
PRIORITY = {"adapter": 90, "mdns": 70, "upnp": 65, "dhcp": 55, "dns": 50, "netbios": 45, "nmap": 40, "tls": 38, "onvif": 35, "web": 30,
            "ha": 68, "ha_user": 95, "weak": 20}

# Generic platform word + random code: a system's default hostname, not the device's name.
_PLACEHOLDER_RE = re.compile(r"^(android|iphone|ipad|galaxy|tablet|phone|device|esp|espressif|wlan|wifi|smart|unknown)[-_ ]?"
                             r"(?=[0-9a-z]*\d)[0-9a-z]{5,}$", re.IGNORECASE)

_LOCAL_CN = (".local", ".lan", ".home", ".fritz.box", ".localdomain", ".internal", ".home.arpa", ".homenet")


# Page titles that are not a name (login screens, errors, welcome pages).
_GENERIC_TITLES = {"login", "log in", "sign in", "signin", "welcome", "index", "home", "default", "error", "dashboard",
                   "admin", "web interface", "webui", "web ui", "authentication", "authorization required", "status",
                   "configuration", "setup", "main menu", "untitled", "document", "page", "it works", "test page"}
_TITLE_NOISE = re.compile(r"not found|forbidden|unauthori[sz]ed|bad request|welcome to|index of|^\d{3}\b|error|default web|apache|nginx",
                          re.IGNORECASE)
# (?<!\s): the match starts only at the first space of a run, so a title of thousands of spaces costs one pass, not one per space (check_regex_time)
_TITLE_SUFFIX = re.compile(r"(?<!\s)\s+(main menu|configuration|web ?(ui|interface|gui)|login|home|index|status|setup)$", re.IGNORECASE)


_GENERIC_FIRST = {"login", "log", "sign", "signin", "welcome", "error", "index", "unauthorized", "forbidden", "requested", "authentication"}


def title_name(title: str | None) -> str | None:
    """Name from the title of the device's web page ("Termostato - Main Menu" ->
    "Termostato", "pve - Proxmox Virtual Environment" -> "pve"). None for generic titles
    ("Login", "404 Not Found"): the title is a weak source, valid only if it looks like a name."""
    if not title:
        return None
    text = " ".join(str(title).split())
    from ..formatters import is_useless_title, should_show_title  # late import: formatters imports i18n
    if is_useless_title(text) or not should_show_title(text):
        return None  # nmap placeholder ("Site doesn't have a title"), login, HTTP errors
    cand = _title_candidate(text)
    return None if _is_generic_title(cand) else cand


def _title_candidate(text: str) -> str:
    """The first part of a page title, without the trailing "Main Menu", "Login", ... words."""
    cand = re.split(r"\s+[-|–—:]\s+|\s*\|\s*", text)[0].strip()
    return _TITLE_SUFFIX.sub("", cand).strip()


def _is_generic_title(cand: str) -> bool:
    """A candidate that is not a name: a program's title with its version, empty, too long, a generic word, an error text, a path or a
    phrase that starts with a generic word ("Login Requested resource...")."""
    if re.search(r"\bv?\d+(\.\d+){1,3}$", cand):
        return True   # "software 1.47.45": the title of a program, not the appliance's name
    if not cand or len(cand) > 40 or cand.lower() in _GENERIC_TITLES or _TITLE_NOISE.search(cand):
        return True
    first = re.split(r"[\s_]+", cand.lower())[0]
    return "/" in cand or first in _GENERIC_TITLES or first in _GENERIC_FIRST


def cn_host(subject: str | None) -> str | None:
    """Host name from a certificate's subject ("commonName=pve.local/O=..."), only if
    it is a local network name (a single word or with a .local/.lan/... suffix): an
    internet domain (tplinkwifi.net) or a wildcard certificate (*.example.com) is not the
    device's name."""
    m = re.search(r"commonName=([^/,]+)", subject or "")
    if not m:
        return None
    cn = m.group(1).strip().lower()
    if not cn or cn.startswith("*") or _IP_RE.match(cn):
        return None
    if "." in cn and not cn.endswith(_LOCAL_CN):
        return None
    return cn


_DOMAIN_SUFFIXES = (".local", ".lan", ".home", ".fritz.box", ".localdomain", ".internal", ".home.arpa", ".homenet")
_ESCAPE_RE = re.compile(r"\\(\d{3}|.)")
_IP_RE = re.compile(r"^(ip[-_ ]?)?\d{1,3}([.\-_]\d{1,3}){3}$", re.IGNORECASE)
_MAC_RE = re.compile(r"^([0-9a-f]{2}[:\-]?){5}[0-9a-f]{2}$", re.IGNORECASE)
_TOKEN_RE = re.compile(r"[^0-9A-Za-z]+")
_GENERIC = {"localhost", "unknown", "unnamed", "default", "device", "host", "none", "null", "n/a", "-", "*"}
# A name a device announces for a service, not for itself (an Echo announces "Spotify Connect"): not a device name.
_GENERIC |= {"spotify connect"}
# What mDNS adds when two devices announce the same name: "none-2" (host name), "Spotify Connect (2)", "Speaker #4".
_CONFLICT_SUFFIX_RE = re.compile(r"(?:-\d{1,2}| \(\d{1,2}\)| #\d{1,2})$")


_EMBEDDED_IP_RE = re.compile(r"[(\[]?\b\d{1,3}(?:\.\d{1,3}){3}\b[)\]]?")


def clean_name(raw: str | None) -> str | None:
    """Normalized name, or None if it is not a usable name."""
    if not raw:
        return None
    name = " ".join(_unescape(str(raw)).split())
    # An IP inside the name ("AFTMM@ES(192.168.1.5)") is not part of the name: it is removed.
    name = _EMBEDDED_IP_RE.sub("", name).strip(" -_@:,")
    name = _after_at_sign(name)
    if name is None:
        return None
    name = _without_domain_suffix(name)
    if _is_service_type(name.lower()):
        return None
    # The generated code must be looked for before cutting off the domain, otherwise
    # "amzn.dmgr.05837F86..." would be reduced to an apparently valid "amzn".
    if any(_looks_generated(t) for t in _TOKEN_RE.split(name) if t):
        return None
    name = _host_part(name)
    return None if (not name or _is_generic(name) or name.startswith("(") or bool(_IP_RE.match(name) or _MAC_RE.match(name))) else name


# The generic names without spaces, dashes, underscores and dots: "SpotifyConnect" and "Spotify-Connect" are "spotify connect" too (#85).
# Only the entries with letters or digits: "-" and "*" match only themselves.
_SEPARATORS_RE = re.compile(r"[\s\-_.]+")
_GENERIC_COMPACT = {c for c in (_SEPARATORS_RE.sub("", g) for g in _GENERIC) if c}


def _is_generic(name: str) -> bool:
    """A name that says nothing about the device, however it is written, also with the number mDNS adds to it ("none-2", "SpotifyConnect #3")."""
    low = name.lower()
    if low in _GENERIC:
        return True
    bare = _CONFLICT_SUFFIX_RE.sub("", low)
    return bare in _GENERIC or _SEPARATORS_RE.sub("", bare) in _GENERIC_COMPACT


def _unescape(text: str) -> str:
    """DNS-SD escape sequences: \\032 = space (decimal), \\. = dot."""
    def repl(m: re.Match) -> str:
        g = m.group(1)
        return chr(int(g)) if g.isdigit() and len(g) == 3 else g
    return _ESCAPE_RE.sub(repl, text)


def _looks_generated(token: str) -> bool:
    """Part of a name that looks like a generated code (long hexadecimal): id, hash,
    random suffixes. A short number ("14", "S23") is not one."""
    if not re.fullmatch(r"[0-9a-fA-F]+", token) or len(token) < 8:
        return False
    has_digit = any(c.isdigit() for c in token)
    has_letter = any(c.isalpha() for c in token)
    return len(token) >= 12 or (has_digit and has_letter)


def _without_domain_suffix(name: str) -> str:
    low = name.lower()
    for suffix in _DOMAIN_SUFFIXES:
        if low.endswith(suffix):
            name, low = name[: -len(suffix)], low[: -len(suffix)]
    return name


def _is_service_type(low: str) -> bool:
    """A DNS-SD service type ("_airplay._tcp"), not a name."""
    return low.startswith("_") or "._tcp" in low or "._udp" in low or low.endswith(".arpa")


def _host_part(name: str) -> str:
    """Fully qualified domain name: only the host counts."""
    if " " not in name and "." in name and not _IP_RE.match(name):
        name = name.split(".", 1)[0]
    return name.strip(" ._-")


def _after_at_sign(name: str) -> str | None:
    """"<id>@<name>" (AirPlay/Whisperplay service instance): only the part after the at sign counts,
    and only if it is long enough to be a name ("ES" is not)."""
    if "@" not in name:
        return name
    name = name.split("@", 1)[1].strip(" -_@:,")
    return name if len(name) >= 4 else None


# A name that says WHAT the device is (a known brand and a model number: "Xiaomi-14", "Galaxy-S23") is worth more than an
# opaque label from a more reliable source (the instance name of an Alexa service, "expiscor"): it can overtake the next
# source, never a name chosen by hand and never a model-like name of a better source.
MODEL_BONUS = 20


# Recognition by keyword in the name, not by MAC vendor: the
# vendor lookup is unreliable for phones (randomized MACs, see
# iPhone-di-Caio) and ambiguous anyway (Apple/Samsung also make laptops, TVs,
# monitors - not just phones). The device name (often auto-resolved
# via mDNS: "iPhone-di-Caio", "Xiaomi - MI14 di Sempronio") is the most
# direct signal actually available. The words are in data/brands.json (mobile_name_words).
# "android" is not in the list: it is the operating system, not the device type (it also runs on
# TVs, sticks and boxes). It counts as a weak hint (see _MOBILE_NAME_WEAK).
def model_like(name: str | None) -> bool:
    if not name or not any(c.isdigit() for c in name):
        return False
    low = name.lower()
    return bool(brands.known_brand(name)) or any(k in low for k in brands.mobile_name_words())


def rank(source: str, name: str | None) -> int:
    return PRIORITY.get(source, 0) + (MODEL_BONUS if model_like(name) else 0)


def pick(candidates: list[tuple[str, str | None]]) -> tuple[str | None, str | None]:
    """Best (name, source) among the candidates [(source, raw_name)], or (None, None)."""
    best: tuple[int, str, str] | None = None
    for given, raw in candidates:
        name = clean_name(raw)
        if not name:
            continue
        source = "weak" if is_placeholder(name) else given
        score = rank(source, name)
        if best is None or score > best[0]:
            best = (score, name, source)
    return (best[1], best[2]) if best else (None, None)


# Technical name generated by an integration ("shelly1-8CAAB50000A2", "plug_4A3F21"): abbreviation + hexadecimal code.
_TECHNICAL_RE = re.compile(r"^[a-z][a-z0-9]*[-_][0-9a-f]{6,12}$", re.IGNORECASE)
_PLATFORM_WORDS = {"android", "iphone", "ipad", "ipod", "tablet", "phone", "device", "smartphone"}
# The kernel name of a network interface (Linux and BSD: eth0, wlan0, en0, enp3s0, wlp2s0, br-lan...): some devices send it as their host name.
_INTERFACE_RE = re.compile(r"^(?:(?:eth|wlan|wwan|usb|bond|br|en|eno|ens|wlo|end)\d+|(?:enp|wlp)\d+s\d+(?:f\d+)?|(?:enx|wlx)[0-9a-f]{12}|lo|br-lan)$",
                           re.IGNORECASE)


def is_placeholder(name: str | None) -> bool:
    """Default system name: a bare platform word ("Android", "iPhone"), one with a random code ("Android_MGDZ1OUL") or the name of a
    network interface ("wlan0"). It is not a chosen name: it yields to any other."""
    if not name:
        return False
    # Also a saved name that would not pass cleaning today (e.g. a service instance "ABC@ES").
    return name.strip().lower() in _PLATFORM_WORDS or bool(_INTERFACE_RE.match(name.strip())) or bool(_PLACEHOLDER_RE.match(name)) or bool(_TECHNICAL_RE.match(name.strip())) or (clean_name(name) is None and not _IP_RE.match(name.strip()))


def upgrade(device: dict, candidates: list[tuple[str, str | None]]) -> tuple[str, str] | None:
    """A better automatic name among the candidates than the saved one, or None. The same ranking as pick() and is_better():
    so a rule that improves the choice of names reaches the devices already named at the next check, not only at the next deep
    search. Never over a name chosen by hand (here or in Home Assistant)."""
    if device.get("name_source") not in PRIORITY or device.get("name_source") in ("ha", "ha_user"):
        return None
    name, source = pick(candidates)
    if name and name != device.get("name") and is_better(device, source, name):
        return name, source
    return None


def is_better(device: dict, new_source: str, new_name: str | None = None) -> bool:
    """True if an automatic name from the given source may replace the device's
    one: never over a user-chosen name (or one whose origin is unknown
    and which differs from the IP), yes if the name is still the IP or comes from
    a less reliable source."""
    name = device.get("name")
    if not name or name == device.get("ip"):
        return True
    source = device.get("name_source")
    if source == "user" or (source not in PRIORITY and not is_placeholder(name)):
        return False  # chosen by hand, or a previous name without origin: presumed chosen by hand
    if is_placeholder(name):
        source = "weak"  # saved as "mdns" before placeholders were given little weight
    return rank(new_source, new_name) > rank(source, name)
