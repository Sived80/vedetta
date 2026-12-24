// SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
import { $, FAMILY_MIN, REDUCED, api, esc, familiesOf, familyIcon, familyLabel, familyOf, icon, t } from "./core.js";
import { S, animateNumber, renderLive, snack } from "./core-ui.js";
import { openFamily } from "./group-fold.js";
import { isPending, syncDeepBusy, updateDeepBadge } from "./deep.js";
import { mountHealth } from "./health-card.js";
import { newEl, newWaitingCount, renderNew } from "./new-devices.js";
import { netsEl } from "./ha-networks.js";
import { schedule } from "./live.js";
import { bindGauge, gaugeHTML, paintCycle, paintGauge, paintNewDot } from "./net-gauge.js";
import { logoHTML, movingIcon } from "./net-icons.js";
import { mountTile, onSharedFilter, paintTile, sampleCycle, tileHTMLShell } from "./net-rotator.js";

// ------------------------------------------------------------ filters
// Chosen from the badges of the "Network" card (All, Online, Offline, Mobile), from the segments of its circle (type), from the MQTT tile (shared
// with Home Assistant), from the chips «Flagged» and «To analyse» (mark) and from the legend of the brands (#90, #93). They all combine.
const CARD_MARKS = { focus: function (d) { return !!d.focus; }, pending: isPending };
export function matches(d) {
  const f = S.filter;
  if (f.status === "online" && !d.online) return false;
  if (f.status === "offline" && d.online) return false;
  if (f.status === "mobile" && !d.is_mobile) return false;
  if (f.type && d.type !== f.type) return false;
  if (f.family && familyOf(d) !== f.family) return false;
  if (f.shared && !d.ha_share) return false;
  if (f.mark && !CARD_MARKS[f.mark](d)) return false;
  if (f.brand && d.brand !== f.brand) return false;
  if (f.q && d._hay.indexOf(f.q) < 0) return false;
  return true;
}
function counts() {
  const c = { total: S.list.length, online: 0, offline: 0, mobile: 0, types: {} };
  S.list.forEach(function (d) {
    if (d.online) c.online++; else c.offline++;
    if (d.is_mobile) c.mobile++;
    c.types[d.type] = (c.types[d.type] || 0) + 1;
  });
  return c;
}
function setFilter(kind, value) {
  if (kind === "status") { S.filter.status = value; if (value === "all") { S.filter.shared = false; S.filter.mark = null; } }      // "All" shows all again
  else if (kind === "shared") S.filter.shared = !S.filter.shared;
  else if (kind === "mark") S.filter.mark = S.filter.mark === value ? null : value;
  else if (kind === "brand") S.filter.brand = S.filter.brand === value ? null : value;
  else if (kind === "family") {
    S.filter.family = S.filter.family === value ? null : value;
    if (S.filter.family && S.filter.type) openFamily(S.filter.type, S.filter.family);      // chosen on purpose: its cards show even if folded
  }
  else if (value !== "_other") { S.filter.type = S.filter.type === value ? null : value; S.filter.family = null; }      // «Others» of the ring is not a group
  S.dirty.layout = true;
  S.dirty.net = true;
  schedule();
}

// ---------------------------------------------------------- "Network" card
export var netEl = $("card-network");
var FALLBACK_VERSION = "1.3.2";
export function versionText() { return "v" + String(window.VEDETTA_VERSION || S.version || FALLBACK_VERSION).replace(/^v/i, ""); }

// Search, real-time status and settings: nodes created only once (with their
// handlers) and moved into the network card. If the card is rebuilt (resync
// after a service restart or a roles change) they must be put in a safe place first, otherwise they
// would vanish with the old content and the buttons would stop responding.
var NET_PARTS = null;
var BADGES = ["all", "online", "offline", "mobile"];
function headerHTML() {
  return '<div class="card-header"><div class="ch-title">' + logoHTML() + '<span id="net-title">Vedetta<sup id="net-ver">' + esc(versionText()) + "</sup></span></div>" +
    '<div class="card-tools" id="card-tools">' +
    '<button type="button" class="icon-btn touch rp" id="btn-refresh" title="' + esc(t("js.ha.refresh")) + '" aria-label="' + esc(t("js.ha.refresh")) + '">' +
    movingIcon("refresh", "spin-g") + "</button></div></div>";
}
function scanButtonsHTML() {
  return '<div class="split"><button type="button" class="btn outlined rp" id="btn-scan">' + icon("magnify") + "<span>" + esc(t("js.ha.scan")) + "</span></button>" +
    '<button type="button" class="btn outlined rp split-more" id="btn-deepmenu" aria-haspopup="true" aria-expanded="false" aria-label="' + esc(t("js.ha.deep.title")) + '">' + icon("chevron-down") + "</button></div>";
}
function badgesHTML() {
  return BADGES.map(function (k) {
    return '<button type="button" class="badge rp touch" data-badge="' + k + '">' + esc(t("js.ha.badge." + k)) + " <em>0</em></button>";
  }).join("");
}
// The card is built once; a resync of the data (coming back to the page, a dropped stream) only repaints it, so what is open or pressed in it stays where it is.
export function networkBuilt() { return !!($("gauge") && $("btn-scan") && $("badges")); }
export function buildNetwork() {
  if (!NET_PARTS) NET_PARTS = { live: $("live"), wrap: document.querySelector(".menu-wrap"), search: $("search-box") };
  const stash = document.createDocumentFragment();
  [NET_PARTS.live, NET_PARTS.wrap, NET_PARTS.search].forEach(function (n) { if (n) stash.appendChild(n); });
  netEl.innerHTML = headerHTML() +
    '<div class="card-content">' +
    '<div class="search-row" id="search-row"></div>' +
    '<div class="hero-row"><div class="gauge-col"><div class="gauge" id="gauge" role="group">' + gaugeHTML() + '</div><div class="gauge-side">' + scanButtonsHTML() + '</div></div>' +
    '<div class="tile-col" id="tile-col">' + tileHTMLShell() + '</div></div>' +
    '<div class="fam-chips" id="fam-chips" role="group" hidden></div>' +           // under the ring that chooses the smart home group
    '<div class="fam-chips" id="mark-chips" role="group" hidden></div>' +          // «Flagged» and «To analyse»: only while some device is one of them
    '<div class="badges" id="badges">' + badgesHTML() + '</div>' +
    '<div class="brands" id="brands"></div></div>';
  // The devices to add open between the badges and the brands (the panel survives the rebuild of the card).
  netEl.querySelector(".card-content").insertBefore(newEl, $("brands"));
  netEl.querySelector(".card-content").appendChild(netsEl);                    // the networks seen by Home Assistant (menu entry) open at the foot of the card
  // Search, real-time status and settings live inside this card: the already created
  // nodes (with their handlers) are moved here from the hidden container.
  const tools = $("card-tools");
  tools.insertBefore(NET_PARTS.live, tools.firstChild);
  tools.appendChild(NET_PARTS.wrap);
  $("search-row").appendChild(NET_PARTS.search);
  const holder = $("toolbar");
  if (holder) holder.remove();
  $("btn-refresh").addEventListener("click", doRefresh);
  $("btn-scan").addEventListener("click", doScan);
  $("newdot").addEventListener("click", showNewDevices);
  bindGauge($("gauge"), function (type) { setFilter("type", type); });
  $("badges").addEventListener("click", function (e) {
    const b = e.target.closest(".badge");
    if (b) setFilter("status", S.filter.status === b.dataset.badge ? "all" : b.dataset.badge);
  });
  $("fam-chips").addEventListener("click", function (e) {
    const chip = e.target.closest("[data-family]");
    if (chip) setFilter("family", chip.dataset.family);
  });
  $("mark-chips").addEventListener("click", function (e) {
    const chip = e.target.closest("[data-mark]");
    if (chip) setFilter("mark", chip.dataset.mark);
  });
  onSharedFilter(function () { setFilter("shared"); });
  mountTile();
  mountHealth();                                       // a second screen with the network health
  // Brands: the list opens on hover (CSS) and, on touch screens, with a tap on the block (.expanded). A brand of the open list filters the cards,
  // a second click clears it; «Other» shows the remaining brands, so one of them can be chosen too (#93).
  $("brands").addEventListener("click", function (e) {
    const row = e.target.closest("[data-brand]");
    if (!row) { this.classList.toggle("expanded"); return; }
    if (row.hasAttribute("data-rest")) { brandsAll = !brandsAll; renderBrands(); return; }
    setFilter("brand", row.dataset.brand);
  });
  $("brands").addEventListener("keydown", function (e) {
    if ((e.key === "Enter" || e.key === " ") && e.target.hasAttribute && e.target.hasAttribute("data-brand")) { e.preventDefault(); e.target.click(); }
  });
}

// The "+N" dot leads to the card of the new devices.
function showNewDevices() {
  const card = newEl;
  if (!card.hidden && card.scrollIntoView) card.scrollIntoView({ behavior: REDUCED ? "auto" : "smooth", block: "nearest" });
}

function paintBadges(c) {
  const values = { all: c.total, online: c.online, offline: c.offline, mobile: c.mobile };
  Array.prototype.forEach.call($("badges").children, function (b) {
    const k = b.dataset.badge;
    animateNumber(b.querySelector("em"), values[k]);
    b.classList.toggle("on", S.filter.status === k);
    b.setAttribute("aria-pressed", String(S.filter.status === k));
  });
}
export function updateNetwork() {
  if (!$("gauge")) return;
  const c = counts();
  updateDeepBadge();
  paintGauge(c);
  paintNewDot();
  paintBadges(c);
  paintFamilyChips();
  paintMarkChips();
  paintTile(false);
  renderBrands();
}

// The smart home group chosen in the ring: a chip for each of its families that has devices, to narrow the list further.
function paintFamilyChips() {
  const el = $("fam-chips");
  if (!el) return;
  const n = {};
  const group = S.filter.type, own = familiesOf(group);
  if (own) S.list.forEach(function (d) { if (d.type === group) n[familyOf(d)] = (n[familyOf(d)] || 0) + 1; });
  const present = own ? own.filter(function (f) { return n[f]; }) : [];
  el.hidden = !present.length || present.length < (FAMILY_MIN[group] || 1);
  const sig = present.map(function (f) { return f + n[f] + (S.filter.family === f ? "*" : ""); }).join();
  if (el._sig === sig) return;
  el._sig = sig;
  el.setAttribute("aria-label", t("js.ha.type." + group));
  el.innerHTML = present.map(function (f) {
    const on = S.filter.family === f;
    return '<button type="button" class="chip rp' + (on ? " on" : "") + '" data-family="' + f + '" aria-pressed="' + on + '">' + icon(familyIcon(f)) +
      '<span class="chip-l">' + esc(familyLabel(f)) + "</span> <em>" + n[f] + "</em></button>";
  }).join("");
}

var BRAND_COLORS = 8;
// Short and honest text for those without a known brand: what is really known, i.e.
// the MAC manufacturer and its role (chip, board, virtual machine).
export function chipText(d) {
  if (d.brand) return d.brand;
  if (d.vendor_role === "private") return t("js.ha.chip.private");
  if (!d.vendor) return "";
  const role = d.vendor_role === "component" || d.vendor_role === "virtual" || d.vendor_role === "dual" ? d.vendor_role : "brand";
  return t("js.ha.chip." + role, { vendor: d.vendor });
}
// MAC manufacturers of devices without a brand (tooltip of the "Unknown" entry).
export function batteryTitle(d) {
  return t("js.ha.battery.yes") + (d.battery_source ? " · " + t("js.ha.battery.src_" + d.battery_source) : "");
}
// «Flagged» (for the report) and «To analyse» (never searched in depth): a chip each, only while some device is one of them, or while it is
// chosen (it can always be turned off).
function paintMarkChips() {
  const el = $("mark-chips");
  if (!el) return;
  const n = { focus: 0, pending: 0 };
  S.list.forEach(function (d) { if (CARD_MARKS.focus(d)) n.focus++; if (CARD_MARKS.pending(d)) n.pending++; });
  const shown = [["focus", "flag", "js.ha.badge.flagged"], ["pending", "magnify", "js.ha.tile.to_analyze"]].filter(function (m) { return n[m[0]] || S.filter.mark === m[0]; });
  el.hidden = !shown.length;
  const sig = shown.map(function (m) { return m[0] + n[m[0]] + (S.filter.mark === m[0] ? "*" : ""); }).join();
  if (el._sig === sig) return;
  el._sig = sig;
  el.innerHTML = shown.map(function (m) {
    const on = S.filter.mark === m[0];
    return '<button type="button" class="chip rp' + (on ? " on" : "") + '" data-mark="' + m[0] + '" aria-pressed="' + on + '">' + icon(m[1]) +
      '<span class="chip-l">' + esc(t(m[2])) + "</span> <em>" + n[m[0]] + "</em></button>";
  }).join("");
}

var BRAND_OTHER = "\u0000other";
var brandsAll = false;        // «Other» opened: every brand has its own row
function brandLabel(name) { return name === BRAND_OTHER ? t("js.ha.brands.other") : name; }
function brandItem(r, cls, on) {
  const tip = brandLabel(r.name) + ": " + r.n;
  return '<li role="button" tabindex="0" data-brand="' + (r.name === BRAND_OTHER ? '" data-rest="1' : esc(r.name)) + '"' + (on ? ' class="on"' : "") + ' aria-pressed="' + on + '" title="' + esc(tip) + '">' +
    '<span class="dot ' + cls + '"></span><span class="b-name">' + esc(brandLabel(r.name)) + '</span><span class="b-n">' + r.n + "</span></li>";
}
function renderBrands() {
  const el = $("brands");
  if (!el) return;
  const map = {};
  S.list.forEach(function (d) {
    // Brand of the PRODUCT, never the network card manufacturer (an
    // Espressif chip is not a brand). Those without a known brand do not appear.
    if (!d.brand) return;
    map[d.brand] = (map[d.brand] || 0) + 1;
  });
  const rows = Object.keys(map).map(function (k) { return { name: k, n: map[k] }; });
  rows.sort(function (a, b) { return b.n - a.n || a.name.localeCompare(b.name); });
  const shown = rows.slice(0, BRAND_COLORS), restRows = rows.slice(BRAND_COLORS);
  const rest = restRows.reduce(function (s, r) { return s + r.n; }, 0);
  if (rest) shown.push({ name: BRAND_OTHER, n: rest });
  const picked = S.filter.brand;
  const open = rest > 0 && (brandsAll || restRows.some(function (r) { return r.name === picked; }));      // the chosen brand is always in sight
  const sig = JSON.stringify([shown, open ? restRows : 0, picked]);
  if (el._sig === sig) return;
  el._sig = sig;
  el.classList.toggle("picked", !!picked);
  if (!rows.length) { el.innerHTML = ""; return; }
  let bar = "", legend = "";
  shown.forEach(function (r, i) {
    const cls = r.name === BRAND_OTHER ? "c-other" : "c" + (i + 1);
    bar += '<i class="' + cls + '" style="flex-grow:' + r.n + '" title="' + esc(brandLabel(r.name) + ": " + r.n) + '"></i>';
    legend += brandItem(r, cls, r.name === BRAND_OTHER ? open : r.name === picked);
  });
  if (open) restRows.forEach(function (r) { legend += brandItem(r, "c-other", r.name === picked); });
  el.innerHTML = '<div class="brands-title">' + esc(t("js.ha.brands.title")) + '</div><div class="brand-bar">' + bar + '</div><ul class="brands-list' + (open ? " all" : "") + '">' + legend + "</ul>";
}

// Search state: the circle's ring (see net-gauge.js), the real-time pill and the buttons.
export function updateScan() {
  const scanBtn = $("btn-scan");
  if (!scanBtn) return;
  syncDeepBusy();
  if (sampleCycle()) paintTile(false);
  paintCycle();
  renderLive();
  $("btn-refresh").classList.toggle("spinning", S.refreshing);
  const scanning = S.activity.search || S.scanBusy;
  scanBtn.disabled = scanning;
  scanBtn.classList.toggle("busy", scanning);
  document.querySelectorAll(".empty-ic.scan").forEach(function (b) {
    b.disabled = scanning;
    b.classList.toggle("busy", scanning);
  });
}

function doRefresh() {
  if (S.refreshing) return;
  S.refreshing = true;
  S.refreshStart = Date.now();
  S.changedSince = 0;
  S.poll.nextAt = Date.now();
  updateScan();
  api("/api/refresh", { method: "POST" }).catch(function () {
    S.refreshing = false;
    updateScan();
    snack(t("js.ha.toast.refresh_failed"), { kind: "error" });
  });
  setTimeout(function () { if (S.refreshing) { S.refreshing = false; updateScan(); } }, 15000);
}
export function refreshDone() {
  if (!S.refreshing) return;
  const wait = Math.max(0, 700 - (Date.now() - S.refreshStart));
  const changed = S.changedSince;
  setTimeout(function () {
    if (!S.refreshing) return;
    S.refreshing = false;
    updateScan();
    if (changed) snack(t("js.ha.toast.refresh_changes", { n: changed }), { kind: "success", ms: 3200 });
  }, wait);
}

export function doScan() {
  if (S.scanBusy || S.activity.search) return;
  S.scanBusy = true;
  updateScan();
  // the networks behind the router are pinged in the same request (a /22 and the router's table take more than the usual 25 s)
  api("/api/scan/quick", { method: "POST", timeout: 90000 }).then(function (list) {
    // An address appears only once in the acquisition list.
    const once = {};
    S.found = (Array.isArray(list) ? list : []).filter(function (h) {
      if (!h.ip || once[h.ip]) return false;
      once[h.ip] = true;
      return true;
    });
    S.scanned = true;
    S.scanDone = true;
    S.dismissedNew = {};      // a search the user asks for shows again what the app had seen by itself
    try { localStorage.setItem("vedetta-ha-scanned", "1"); } catch (err) { /* ignore */ }
    renderNew();
    // #105: the message counts what the card shows; the search also lists a device it saw earlier that is silent now, which the card leaves out
    const n = newWaitingCount();
    snack(n === 0 ? t("js.ha.toast.scan_none") : t("js.ha.toast.scan_found", { n: n }), { kind: "success" });
    // No scrolling: the card opens where it is, under the network card, and pushes the rest down (see renderNew).
  }).catch(function () {
    snack(t("js.ha.toast.scan_failed"), { kind: "error" });
  }).then(function () {
    S.scanBusy = false;
    updateScan();
  });
}
