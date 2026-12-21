// SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
// The data of the cards, shared: every card on the screen reads the same answer of Home Assistant (WebSocket "vedetta/cards"), asked
// again every POLL_MS while a card is on the screen and the page is visible. Nothing is asked while no card is shown.
import { langOf } from "./vedetta-texts.js";

export const POLL_MS = 30000;
const store = { data: null, error: null, at: 0, lang: "", cards: new Set(), timer: null, busy: null };

function hassOf() {
  for (const card of store.cards) if (card._hass) return card._hass;
  return null;
}

function tell() {
  store.cards.forEach(function (card) { card.vedettaChanged(); });
}

export function load(force) {
  const hass = hassOf();
  if (!hass) return Promise.resolve();
  const lang = langOf(hass);
  if (store.busy && !force) return store.busy;
  store.busy = hass.callWS({ type: "vedetta/cards", lang: lang }).then(function (data) {
    store.data = data;
    store.error = null;
    store.at = Date.now();
    store.lang = lang;
  }, function (err) {
    store.error = (err && err.code) || "unreachable";
    // Those two say the data on the screen belongs to nothing that answers now: it must not stay visible.
    if (store.error === "multiple_entries" || store.error === "not_configured") store.data = null;
  }).then(function () {
    store.busy = null;
    tell();
  });
  return store.busy;
}

export function isAdmin(hass) {
  return !!(hass && hass.user && hass.user.is_admin);
}

// "vedetta/check" is for administrators: Home Assistant refuses the others, and the button is not shown to them.
export function check() {
  const hass = hassOf();
  if (!hass || !isAdmin(hass)) return Promise.resolve();
  return hass.callWS({ type: "vedetta/check" }).then(function () { setTimeout(function () { load(true); }, 4000); });
}

export function join(card) {
  store.cards.add(card);
  if (!store.timer) {
    store.timer = setInterval(function () { if (!document.hidden) load(false); }, POLL_MS);
  }
  if (!store.data || Date.now() - store.at > POLL_MS || store.lang !== langOf(card._hass)) load(false);
  else card.vedettaChanged();
}

export function leave(card) {
  store.cards.delete(card);
  if (!store.cards.size && store.timer) {
    clearInterval(store.timer);
    store.timer = null;
  }
}

export function snapshot() {
  return { data: store.data, error: store.error, at: store.at };
}

// For the tests: back to an empty store.
export function reset() {
  if (store.timer) clearInterval(store.timer);
  Object.assign(store, { data: null, error: null, at: 0, lang: "", cards: new Set(), timer: null, busy: null });
}

// ---- small helpers shared by both cards
export function esc(value) {
  return String(value === null || value === undefined ? "" : value).replace(/[&<>"']/g, function (c) {
    return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
  });
}

export function epoch(value) {
  if (!value) return 0;
  return typeof value === "number" ? (value < 1e12 ? value * 1000 : value) : Date.parse(value) || 0;
}

// online; seen in the last day; not seen (as the radar of the page)
export function statusOf(d) {
  if (d.online) return "on";
  const seen = epoch(d.last_seen);
  return seen && Date.now() - seen < 86400000 ? "recent" : "off";
}

export function ago(lang, value) {
  const ms = epoch(value);
  if (!ms) return "";
  const s = Math.max(0, (Date.now() - ms) / 1000), rtf = new Intl.RelativeTimeFormat(lang, { numeric: "auto", style: "short" });
  if (s < 3600) return rtf.format(-Math.max(1, Math.round(s / 60)), "minute");
  if (s < 86400) return rtf.format(-Math.round(s / 3600), "hour");
  return rtf.format(-Math.round(s / 86400), "day");
}

export function clock(lang, value) {
  const ms = epoch(value);
  if (!ms) return "";
  const same = new Date(ms).toDateString() === new Date().toDateString();
  return new Intl.DateTimeFormat(lang, same ? { hour: "2-digit", minute: "2-digit" } : { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }).format(ms);
}

// The page of Vedetta in the sidebar, opened inside Home Assistant (no new tab).
export function openPanel(panel) {
  if (!panel) return;
  history.pushState(null, "", panel);
  window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: false } }));
}

export function moreInfo(node, entityId) {
  node.dispatchEvent(new CustomEvent("hass-more-info", { detail: { entityId: entityId }, bubbles: true, composed: true }));
}

export function iconOf(data, d) {
  return "mdi:" + (d.icon || (data && data.type_icons && data.type_icons[d.type]) || "devices");
}
