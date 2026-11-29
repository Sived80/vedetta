// SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
// Vedetta in Home Assistant style (/ha). Vanilla JavaScript, no libraries.
// Data: /api/ha/devices, /api/ha/summary, /api/ha/logbook, /api/ha/history
// and the SSE stream /api/ha/events (JSON, with revision and automatic resume).
// Actions: the existing endpoints (refresh, wake, rename, delete, scan).
export const I = window.VedettaIcons;
export const LANG = window.VEDETTA_LANG || "en";
export const BASE = window.VEDETTA_BASE || ""; // HA ingress prefix (empty at the root)
export const DOCKER = window.VEDETTA_DOCKER === true; // a container of its own: the page has a login (logout in the menu) and updates with docker compose
export const PROXY_LOGIN = window.VEDETTA_PROXY_LOGIN === true; // Docker, signed in by a reverse proxy: no session here, so no «Sign out» either
export const params = new URLSearchParams(location.search);
export const ROOT = document.documentElement;
export const COMPACT = ROOT.getAttribute("data-compact") === "1";
export const COMPACT_LIMIT = parseInt(document.getElementById("root").dataset.limit, 10) || 6;
export let REDUCED = false;
(function () {
  if (!window.matchMedia) return;
  const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
  REDUCED = !!mq.matches;
  const on = function (e) { REDUCED = !!e.matches; };
  if (mq.addEventListener) mq.addEventListener("change", on); else if (mq.addListener) mq.addListener(on);
})();
// Narrow layout: Home Assistant shows its top bar (narrow) at 870px of the browser window, but the page lives in an iframe next to a
// docked sidebar, so its own width says nothing about it. Inside ingress the host tells: html.is-narrow follows it (data-narrow-host
// switches the CSS media query off). Outside Home Assistant the media query is the source.
(function () {
  const NARROW_QUERY = "(max-width: 870px)";
  const setNarrow = function (on) { ROOT.classList.toggle("is-narrow", !!on); };
  if (window.matchMedia) {
    const mq = window.matchMedia(NARROW_QUERY);
    const sync = function () { if (!ROOT.hasAttribute("data-narrow-host")) setNarrow(mq.matches); };
    sync();
    if (mq.addEventListener) mq.addEventListener("change", sync); else if (mq.addListener) mq.addListener(sync);
  }
  if (window.parent === window) return;
  window.addEventListener("message", function (e) {
    const d = e.data;
    if (e.source !== window.parent || !d || d.type !== "home-assistant/properties" || typeof d.narrow !== "boolean") return;
    ROOT.setAttribute("data-narrow-host", "");
    setNarrow(d.narrow);
  });
  try { window.parent.postMessage({ type: "home-assistant/subscribe-properties" }, "*"); } catch (err) { /* ignore */ }
})();
// The ten groups in their default order (device_groups.TYPE_ORDER on the server: the groups Home Assistant sees).
export const TYPE_DEFAULT = ["router", "server", "pc", "phone", "media", "audio", "iot", "printer", "camera", "generic"];
// Inside the smart home group, the families in the order the page shows them (device_groups.FAMILIES on the server: the summaries of the
// Home dashboard of Home Assistant, gates and doors apart, then appliances); "other" takes the rest.
export const FAMILIES = ["lights", "climate", "security", "access", "energy", "appliance", "other"];
// Inside the printer group (1.1.1): the printers of paper, with the scanners, and the 3D printers (device_groups.PRINTER_FAMILIES).
export const PRINTER_FAMILIES = ["printers", "printer3d"];
// The groups whose cards are shown under the subtitles of their families (device_groups.GROUP_FAMILIES on the server), and how many of
// their families must have devices before the subtitles show: the smart home group always, the printers only when both are there (a lone
// «Printers» under «Printers» says nothing).
export const GROUP_FAMILIES = { iot: FAMILIES, printer: PRINTER_FAMILIES };
export const FAMILY_MIN = { iot: 1, printer: 2 };
// The order the page shows the groups in: the person's (setting group_order, the same on every device) or the default one. Changed in place
// (setTypeOrder), so every module that imported it sees the new order.
export const TYPE_ORDER = TYPE_DEFAULT.slice();
// The order the server gave: the unknown groups and the repeats left out, the missing ones after in the default order ([] = the default).
// True when the order changed.
export function setTypeOrder(list) {
  // the names of the default list, never the strings given (they may come from an attribute of the page: code scanning #8)
  const known = [];
  (Array.isArray(list) ? list : []).forEach(function (g) {
    const i = TYPE_DEFAULT.indexOf(g);
    if (i >= 0 && known.indexOf(TYPE_DEFAULT[i]) < 0) known.push(TYPE_DEFAULT[i]);
  });
  const next = known.concat(TYPE_DEFAULT.filter(function (g) { return known.indexOf(g) < 0; }));
  if (next.join() === TYPE_ORDER.join()) return false;
  TYPE_ORDER.splice.apply(TYPE_ORDER, [0, TYPE_ORDER.length].concat(next));
  return true;
}
export const POLL_WATCHDOG_MS = 90000;
// The server sends a ping every 15 s on a quiet stream: with nothing for this long the stream is dead.
export const STREAM_STALE_MS = 40000;

// ---------------------------------------------------------------- language
// The server decides the language: the choice of the logged-in Home Assistant user (kept on the server), the language of Home
// Assistant, the browser's. VEDETTA_LANG_AUTO says that nobody picked it. Where the server cannot tell who is looking (no user id), the
// last choice made in this browser is restored (the cookie often does not travel inside an iframe). Only a choice is remembered here,
// never the language that was simply worked out: that one must be free to follow Home Assistant.
export const LANG_KEY = "dash-lang-choice";
function langAvailable(code) {
  return (window.VEDETTA_LANGS || []).some(function (l) { return l[0] === code; });
}
export function goLang(code) {
  const next = new URLSearchParams(location.search);
  if (code) next.set("lang", code); else next.delete("lang");
  location.replace(location.pathname + (next.toString() ? "?" + next.toString() : ""));
}
// set when the page is going to the language the visitor chose: nothing else must start
export let redirecting = false;
try {
  localStorage.removeItem("dash-lang");   // the key of the versions before: it held the language shown, not a choice
  if (params.has("lang")) {
    localStorage.setItem(LANG_KEY, LANG);
  } else if (window.VEDETTA_LANG_AUTO) {
    var savedLang = localStorage.getItem(LANG_KEY);
    if (savedLang && savedLang !== LANG && langAvailable(savedLang)) {
      goLang(savedLang);
      redirecting = true;
    }
  }
} catch (err) { /* storage not available: stay on the server's language */ }

// plural:start (checked on its own by tests/ui/check_plural_ui.js)
// The plural forms of the texts, as each language counts (19/11 review: Czech says «3 zprávy» but «5 zpráv»): a text with a count {n}
// is looked for as «key_one», «key_few», «key_many» or «key_other» (the category of the language, Intl.PluralRules), then as «key».
export function pluralOf(n, lang) {
  try {
    return new Intl.PluralRules(lang || "en").select(n);
  } catch (err) {
    return n === 1 ? "one" : "other";
  }
}
export function pluralText(table, key, vars, lang) {
  let text;
  if (vars && typeof vars.n === "number") {
    text = table[key + "_" + pluralOf(vars.n, lang)];
    if (text === undefined && vars.n === 1) text = table[key + "_one"];
  }
  return text === undefined ? table[key] : text;
}
// plural:end

export function t(key, vars) {
  const text = pluralText(window.VEDETTA_I18N || {}, key, vars, LANG);
  if (text === undefined) return key;
  if (!vars) return text;
  return text.replace(/\{(\w+)\}/g, function (m, name) {
    return Object.prototype.hasOwnProperty.call(vars, name) ? String(vars[name]) : m;
  });
}

// --------------------------------------------------------------- utilities
export function $(id) { return document.getElementById(id); }
export function esc(s) {
  return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
    return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
  });
}
export function icon(name, cls) { return I.svg(name, cls); }
// The height of the part of the window that can be seen: an on-screen keyboard or a short app window make it smaller than innerHeight
// (visualViewport says so where it exists). A popup menu that opens at `top` is never taller than what is left of it, so it scrolls itself.
export function visibleHeight() {
  const v = window.visualViewport, inner = window.innerHeight || 0;
  return Math.round(v && v.height ? (inner ? Math.min(inner, v.height) : v.height) : inner);
}
export function popupMaxHeight(top) { return Math.max(160, visibleHeight() - top - 16); }
export function typeIcon(type) { return I.typeIcon[type] || I.typeIcon.generic; }
// Device icon: the best-fitting one chosen by the server (MDI name) if we know it,
// otherwise the one for its category.
export function devIcon(d) {
  return d && d.icon && I.paths[d.icon] ? d.icon : typeIcon(d && d.type);
}
// A web interface can be opened only if the scan found one (web port or page title).
// ---- Brand logos. The server sends d.logo (file id) and d.logo_color for the brand the device shows now; nothing is
// stored, so a brand changed by hand or by a new clue changes the logo at the next update, and no logo means none shown.
export function logoVar(d) { return 'url("' + BASE + "/static/ha/logos/" + encodeURIComponent(d.logo) + '.svg")'; }
// Colour of the small logo in the list: very dark brand colours (Apple, Sony) would disappear on a dark theme.
export function logoTint(d) {
  const m = /^#([0-9a-f]{6})$/i.exec(d.logo_color || "");
  if (!m) return "var(--primary-text-color)";
  const n = parseInt(m[1], 16), lum = (0.2126 * (n >> 16) + 0.7152 * ((n >> 8) & 255) + 0.0722 * (n & 255)) / 255;
  // a colour that would vanish on one of the themes (near black on dark, near white on light) is drawn in the text colour of the theme
  return lum < 0.28 || lum > 0.85 ? "var(--primary-text-color)" : "#" + m[1];
}

// The button only appears where a page for people really answers. web_open: true/false once the open ports have been
// requested; null for devices analysed before that check existed (old rule until the next deep search).
export function canOpen(d) {
  if (d.web_url || d.title || d.web_open === true) return true;       // web_url: the address written by hand (#104)
  if (d.web_open === false) return false;
  return (d.ports || []).some(function (p) { return p.category === "web"; });
}
// Wake-on-LAN: the packet gets no reply, so it cannot be known in advance whether the device
// accepts it. It is offered only where it makes sense: device off, MAC known and real (not "private" like those
// of phones), not mobile and of a type that usually supports it (PC, server, TV/media); or
// when a previous wake-up has already worked (the server remembers it in wol_ok).
var WAKE_TYPES = ["pc", "server", "media"];
function macIsLocal(mac) { const b = parseInt(String(mac || "").slice(0, 2), 16); return isNaN(b) || (b & 2) === 2; }
export function canWake(d) {
  return !d.online && !!d.mac && !d.is_mobile && !macIsLocal(d.mac) && (!!d.wol_ok || WAKE_TYPES.indexOf(d.type) >= 0);
}
export function typeLabel(type) { return t("js.ha.type1." + (I.typeIcon[type] ? type : "generic")); }
export function typePlural(type) { return t("js.ha.type." + (I.typeIcon[type] ? type : "generic")); }
export function familiesOf(type) { return GROUP_FAMILIES[type] || null; }
export function familyOf(d) {
  const own = familiesOf(d && d.type);
  if (own && own !== FAMILIES) return own.indexOf(d.family) >= 0 ? d.family : own[0];      // a printer with no family: the printers
  return FAMILIES.indexOf(d && d.family) >= 0 ? d.family : "other";
}
export function familyLabel(family) { return t("js.ha.family." + (FAMILIES.indexOf(family) >= 0 || PRINTER_FAMILIES.indexOf(family) >= 0 ? family : "other")); }
export function familyIcon(family) { return I.familyIcon[family] || I.familyIcon.other; }
export function nowSec() { return Date.now() / 1000; }

export function ago(ts) {
  const s = Math.max(0, nowSec() - ts);
  if (s < 60) return t("js.ha.ago.now");
  if (s < 3600) return t("js.ha.ago.minutes", { n: Math.floor(s / 60) });
  if (s < 86400) return t("js.ha.ago.hours", { n: Math.floor(s / 3600) });
  return t("js.ha.ago.days", { n: Math.floor(s / 86400) });
}
export function fmtUptime(sec) {
  if (sec == null) return "";
  sec = Math.floor(sec);
  const d = Math.floor(sec / 86400), h = Math.floor((sec % 86400) / 3600), m = Math.floor((sec % 3600) / 60);
  if (d > 0) return t("js.ha.uptime.days", { d: d, h: h });
  if (h > 0) return t("js.ha.uptime.hours", { h: h, m: m });
  if (sec >= 60) return t("js.ha.uptime.minutes", { m: m });
  return t("js.ha.uptime.seconds", { n: sec });
}
export function fmtClock(ts) {
  return new Date(ts * 1000).toLocaleTimeString(LANG, { hour: "2-digit", minute: "2-digit" });
}
function fmtDay(ts) {
  return new Date(ts * 1000).toLocaleDateString(LANG, { weekday: "short", day: "numeric", month: "short" });
}
export function fmtStamp(ts, withDay) {
  return (withDay ? fmtDay(ts) + " " : "") + fmtClock(ts);
}
export function ipKey(ip) {
  const p = String(ip || "").split(".");
  return ((+p[0] || 0) * 16777216) + ((+p[1] || 0) * 65536) + ((+p[2] || 0) * 256) + (+p[3] || 0);
}
const IPV4 = /^\d+\.\d+\.\d+\.\d+$/;
// The local network around the gateway `gwIp`: the one the server read ("10.20.0.0/22", it may be wider than a /24) or, without it (an older server, a reading that failed), the /24 of the
// gateway as before; also when the network read does not hold the gateway. Its label, how many addresses a device can take, and whether an address is inside it. null without a gateway address.
function block(ip, bits) {
  const size = Math.pow(2, 32 - bits), base = Math.floor(ipKey(ip) / size) * size;
  const label = [16777216, 65536, 256, 1].map(function (d) { return Math.floor(base / d) % 256; }).join(".") + "/" + bits;
  return { label: label, hosts: size - 2, has: function (other) { return IPV4.test(other || "") && Math.floor(ipKey(other) / size) * size === base; } };
}
export function subnetOf(cidr, gwIp) {
  if (!IPV4.test(gwIp || "")) return null;
  const m = /^(\d+\.\d+\.\d+\.\d+)\/(\d+)$/.exec(cidr || ""), read = m && +m[2] >= 8 && +m[2] <= 30 ? block(m[1], +m[2]) : null;
  return read && read.has(gwIp) ? read : block(gwIp, 24);
}
// The short words of the state of analysis of a card (info = S.analysis[id]), or "" when it is identified.
export function analysisText(info) { return info ? t("js.ha.an.short." + info.state) : ""; }
export function stateText(d) {
  if (d.online) {
    var ms = d.latency_ms;
    if (d.uptime != null) {
      return ms != null ? t("js.ha.state.online_for_ms", { uptime: fmtUptime(d.uptime), ms: ms }) : t("js.ha.state.online_for", { uptime: fmtUptime(d.uptime) });
    }
    return ms != null ? t("js.ha.state.online_ms", { ms: ms }) : t("js.ha.state.online");
  }
  return d.last_seen ? t("js.ha.state.offline_seen", { ago: ago(d.last_seen) }) : t("js.ha.state.offline");
}
export function debounce(fn, ms) {
  let timer = null;
  return function () {
    const args = arguments;
    clearTimeout(timer);
    timer = setTimeout(function () { fn.apply(null, args); }, ms);
  };
}

// JSON calls: the language travels in the X-Lang header and, for GETs,
// also in the URL. An HTTP error becomes an exception with the server's text.
export function api(path, opts) {
  opts = opts || {};
  const method = opts.method || "GET";
  let url = path;
  if (method === "GET") url += (path.indexOf("?") < 0 ? "?" : "&") + "lang=" + encodeURIComponent(LANG);
  const headers = { "X-Lang": LANG, "X-Vedetta-Request": "1" };      // Docker: a change must come from this page (access.py), a form of another site cannot send it
  let body;
  if (opts.json !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(opts.json);
  }
  // Maximum time: after a mobile app standby a request can stay suspended forever.
  const ctrl = window.AbortController ? new AbortController() : null;
  const timer = setTimeout(function () { if (ctrl) ctrl.abort(); }, opts.timeout || 25000);
  return fetch(url, { method: method, headers: headers, body: body, cache: "no-store", signal: ctrl ? ctrl.signal : undefined }).then(function (r) {
    clearTimeout(timer);
    if (!r.ok) {
      return r.json().catch(function () { return {}; }).then(function (b) {
        const err = new Error(typeof b.detail === "string" ? b.detail : "HTTP " + r.status);
        err.status = r.status;
        err.detail = b.detail;           // a refusal with a code says it here ({code, message}: the networks panel shows the message)
        throw err;
      });
    }
    return r.json().catch(function () { return {}; });
  }, function (err) { clearTimeout(timer); throw err; });
}

// The Home Assistant session (ingress) can expire while the app is in the background:
// requests fail with 401/403 and retrying is useless. The page is on the same
// domain as Home Assistant: the whole page is reloaded, which renews the session.
export function reloadHost(force) {
  const key = "vedetta-ha-reloaded", now = Date.now();
  if (!force) {
    try {
      if (now - (+sessionStorage.getItem(key) || 0) < 60000) return;  // no reload loops
      sessionStorage.setItem(key, String(now));
    } catch (err) { /* ignore */ }
  }
  try { window.top.location.reload(); } catch (err) { location.reload(); }
}
// The "More info" sheet: its parts and the debug mode all use it.
export var dlg = $("more");
