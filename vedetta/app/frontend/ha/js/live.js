// SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
import { $, COMPACT, LANG, STREAM_STALE_MS, ago, api, dlg, reloadHost, setTypeOrder, t } from "./core.js";
import { S, setConn, snack } from "./core-ui.js";
import { setStarBadge, setUpdateDot } from "./core-menu.js";
import { renderLearning } from "./learning.js";
import { maybeHaHelp } from "./ha-help.js";
import { buildNetwork, netEl, networkBuilt, refreshDone, updateNetwork, updateScan } from "./filters.js";
import { emptyState, flash, groupsEl, layout, prepare, rebuildList, reconcile, updateTile } from "./tile.js";
import { newEl, renderNew } from "./new-devices.js";
import { netsChanged, netsRefresh } from "./ha-networks.js";
import { fetchHist, fetchLog, fetchLogSoon, histPush } from "./log.js";
import { closeMore, miHero } from "./more-info.js";
import { renderStudioCard } from "./studio-card.js";
import { miAttrs } from "./more-attrs.js";
import { updateMore } from "./more-graph.js";

// ---------------------------------------------------------- update
// Changes accumulate and are applied once per frame.
// Every card again, at the next frame: a choice that changes what each card shows (the MAC under the address).
export function redrawTiles() {
  S.devices.forEach(function (d, id) { S.dirty.ids.add(id); });
  schedule();
}
export function schedule() {
  if (S.flushQueued) return;
  S.flushQueued = true;
  requestAnimationFrame(flush);
}
function flush() {
  S.flushQueued = false;
  const dirty = S.dirty;
  if (!S.loaded) return;
  if (dirty.layout) { dirty.layout = false; layout(); dirty.ids.clear(); }
  else if (COMPACT && dirty.ids.size) { layout(); dirty.ids.clear(); }
  else { dirty.ids.forEach(updateTile); dirty.ids.clear(); }
  if (dirty.net) { dirty.net = false; updateNetwork(); updateScan(); }
  if (dirty.more) { dirty.more = false; updateMore(); }
}


// New devices detected on the network (card and notifications) are shown only when the
// card panel is already populated, and a few seconds later: first the dashboard, then
// the news. After a manual search they appear immediately (S.scanDone).
var NEW_DELAY_MS = 10000;
function armNew() {
  if (S.newReady || S.newTimer || !S.list.length) return;
  S.newTimer = setTimeout(function () {
    S.newReady = true;
    renderNew();
    S.dirty.net = true;
    schedule();
  }, NEW_DELAY_MS);
}
function onDevice(ev) {
  const d = prepare(ev.device), prev = S.devices.get(d.id);
  S.devices.set(d.id, d);
  if (S.refreshing) S.changedSince++;
  const structural = !prev || prev.type !== d.type || prev.family !== d.family || prev.icon !== d.icon || prev.name !== d.name || prev.ip !== d.ip || prev.is_mobile !== d.is_mobile || prev.scanned_at !== d.scanned_at || prev.deep_empty_at !== d.deep_empty_at || prev.twin_of !== d.twin_of;
  // New device or category, icon, name, IP changed: the internal list (from which the
  // groups are made) is rebuilt, otherwise the card stays in the old group.
  if (structural) rebuildList();
  if (prev && prev.online !== d.online) {
    flash(d.id, d.online ? "on" : "off");
    histPush(d.id, d.online);
    fetchLogSoon();
  }
  const f = S.filter;
  if (structural || prev.online !== d.online || f.status !== "all" || f.type || f.q || COMPACT) S.dirty.layout = true;
  S.dirty.ids.add(d.id);
  S.dirty.net = true;
  if (S.open === d.id) S.dirty.more = true;
  schedule();
  armNew();
}
function onRemoved(ev) {
  S.devices.delete(ev.id);
  S.tiles.delete(ev.id);
  S.hist.delete(ev.id);
  rebuildList();
  if (S.open === ev.id) closeMore();
  S.dirty.layout = true;
  S.dirty.net = true;
  schedule();
}
export function onPoll(ev) {
  S.poll.known = true;
  S.poll.interval = ev.interval_ms || 30000;
  S.poll.nextAt = Date.now() + (ev.next_in_ms == null ? S.poll.interval : ev.next_in_ms);
  S.poll.paused = !!ev.paused;
  S.poll.pausedAt = ev.paused_in_ms == null ? null : Date.now() + ev.paused_in_ms;
  S.poll.pausedTotal = ev.paused_total_ms || null;
  refreshDone();
  updateScan();
}
function onActivity(ev) {
  const prev = S.activity.rescanning;
  S.activity.search = !!ev.search;
  S.activity.rescanning = new Set(ev.rescanning || []);
  prev.forEach(function (id) { S.dirty.ids.add(id); });
  S.activity.rescanning.forEach(function (id) { S.dirty.ids.add(id); });
  S.dirty.net = true;
  schedule();
}
function onNewDevices(ev) {
  const before = S.newDevices;
  const count = ev.count || 0;
  if ((S.scanDone || S.newReady) && before.init && count > before.count) {
    var known = {};
    before.devices.forEach(function (d) { known[d.mac || d.ip] = true; });      // a device behind the router may have no MAC: its address
    var fresh = (ev.devices || []).filter(function (d) { return !known[d.mac || d.ip]; })[0] || {};
    snack(t("js.ha.new.toast", { label: fresh.hostname || fresh.brand || fresh.vendor || fresh.ip || "?" }), {
      kind: "warning", ms: 7000,
      action: { text: t("js.ha.toast.view"), fn: function () { if (newEl.scrollIntoView) newEl.scrollIntoView({ behavior: "smooth", block: "nearest" }); } }
    });
  }
  S.newDevices = { count: count, devices: ev.devices || [], init: true };
  renderNew();
  // A device that has just appeared: its card is open (renderNew) and is brought on screen.
  if (before.init && count > before.count && !newEl.hidden && newEl.scrollIntoView) newEl.scrollIntoView({ behavior: "smooth", block: "nearest" });
  S.dirty.net = true;
  schedule();
}
// The state of each card (identified, settling, under analysis): the badge of the tile and the line of the open card follow it.
function onAnalysis(ev) {
  S.analysis = ev.cards || {};
  S.tiles.forEach(function (el, id) { updateTile(id); });
  if (S.open && dlg.open && S.mi.view === "main") { var od = S.devices.get(S.open); if (od) { miHero(od); miAttrs(od); } }
}
var ALERT_TOAST = { "alert.ip_conflict": true, "alert.dhcp_multiple": true };
function onAlert(ev) {
  if (S.log.open) fetchLogSoon();
  if (ev.message && ALERT_TOAST[ev.key]) snack(ev.message, { kind: "warning", ms: 7000 });
}

// ------------------------------------------------------- real-time stream
// The stream is open and spoke recently (an event or a ping): no need to reopen it.
// Reopening a healthy stream drops it while data flows, and Supervisor logs every such drop as an error (#55).
export function streamAlive() {
  return !!S.es && S.es.readyState !== 2 && Date.now() - S.conn.last < STREAM_STALE_MS;
}
export function connect() {
  clearTimeout(S.retryTimer);
  if (S.es) { S.es.close(); S.es = null; }
  const es = new EventSource("/api/ha/events?rev=" + S.rev + "&lang=" + encodeURIComponent(LANG));
  S.es = es;
  S.conn.last = Date.now();
  function on(name, fn) {
    es.addEventListener(name, function (e) {
      S.conn.last = Date.now();
      let ev;
      try { ev = JSON.parse(e.data); } catch (err) { return; }
      if (typeof ev.rev === "number" && ev.rev > S.rev) S.rev = ev.rev;
      fn(ev);
    });
  }
  on("device", onDevice);
  on("removed", onRemoved);
  on("poll", onPoll);
  on("activity", onActivity);
  on("alert", onAlert);
  on("new_devices", onNewDevices);
  on("analysis", onAnalysis);
  // The heartbeat of a quiet stream: it only says the stream is alive (on() keeps the time).
  on("ping", function () {});
  // The clients Home Assistant sees (adopted or to adopt) changed: the cards come again with the devices.
  on("passive", function () { netsChanged(); });
  // The link with the MQTT broker (configured? connected?): the Home Assistant tile follows it as it changes, without waiting for a full reload.
  on("mqtt", function (ev) { S.mqtt = { active: !!ev.active, connected: !!ev.connected }; S.dirty.net = true; schedule(); });
  on("roles", function (ev) {
    // UPnP roles, names and types decide category, icon and name: if they change the groups are redone.
    function sig(r) { return JSON.stringify([r.by_ip || {}, r.names || {}, r.types || {}]); }
    const changed = sig(ev) !== sig(S.roles);
    S.roles = { by_ip: ev.by_ip || {}, via: ev.via || {}, names: ev.names || {}, types: ev.types || {}, dhcp: ev.dhcp || [], internet: ev.internet || null, network: ev.network || null };
    S.tiles.forEach(function (el, id) { updateTile(id); });
    // The role also decides the category (e.g. gateway -> network equipment): the
    // devices are reloaded to redo the groups.
    if (changed && S.loaded) load({ silent: true });
    if (S.open && dlg.open && S.mi.view === "main") { var od = S.devices.get(S.open); if (od) miAttrs(od); }
  });
  es.onopen = function () {
    const wasDown = !S.conn.ok && S.conn.everOk;
    S.conn.retryAt = 3000;
    setConn(true);
    // After a drop (or a service restart, which resets the revisions) everything is
    // resynced: devices, categories, icons.
    if (wasDown) { if (S.loaded) load({ silent: true }); fetchLog(); fetchHist(); }
  };
  es.onerror = function () {
    // Reopens with the last seen revision: the server sends only the difference.
    es.close();
    if (S.es === es) S.es = null;
    setConn(false);
    S.retryTimer = setTimeout(connect, S.conn.retryAt);
    S.conn.retryAt = Math.min(15000, Math.round(S.conn.retryAt * 1.6));
  };
}

// ------------------------------------------------------------ startup
var loadTimer = null;
export function load(opts) {
  opts = opts || {};
  clearTimeout(loadTimer);
  return Promise.all([api("/api/ha/summary"), api("/api/ha/devices")]).then(function (res) {
    const sum = res[0], dev = res[1];
    if (!dev.ready && S.loadTries < 8) {
      // The first check cycle has not finished yet: stay on the skeleton.
      S.loadTries++;
      loadTimer = setTimeout(load, 1500);
      return;
    }
    S.devices.clear();
    S.tiles.clear();
    (dev.devices || []).forEach(function (d) { S.devices.set(d.id, prepare(d)); });
    rebuildList();
    S.rev = dev.rev || 0;
    S.analysis = dev.analysis || {};
    if (sum.poll && sum.poll.interval_ms) {
      S.poll = { known: true, interval: sum.poll.interval_ms, nextAt: Date.now() + (sum.poll.next_in_ms || 0),
        paused: !!sum.poll.paused, pausedAt: sum.poll.paused_in_ms == null ? null : Date.now() + sum.poll.paused_in_ms,
        pausedTotal: sum.poll.paused_total_ms || null };
    }
    S.mqtt = sum.mqtt || null;
    S.external = sum.external || null;      // which of the functions that reach the internet are on (add-on options)
    S.haLink = sum.ha_link || null;         // Docker: whether Home Assistant is connected (null under the Supervisor)
    S.version = sum.version || "";
    if (!S.starMenu) { S.starHint = !!sum.star_hint; setStarBadge(); }
    S.update = sum.update || null;
    setUpdateDot();
    renderLearning(sum.learning_until);
    S.activity.search = !!(sum.activity && sum.activity.search);
    S.activity.rescanning = new Set((sum.activity && sum.activity.rescanning) || []);
    if (sum.roles) S.roles = sum.roles;
    const nd = sum.new_devices || {};
    S.newDevices = { count: nd.count || 0, devices: nd.devices || [], init: false };
    S.loaded = true;
    netsRefresh();      // the number next to the menu entry of the networks Home Assistant sees
    netEl.hidden = false;
    if (!(opts.silent && networkBuilt())) buildNetwork();
    renderNew();
    layout();
    armNew();
    updateNetwork();
    updateScan();
    maybeHaHelp();      // Docker, first summary: how to connect Home Assistant, if it is not (and the person did not hide it)
    fetchLog();
    fetchHist();
    api("/api/settings").then(function (s) {
      if (s && s.miss_limit) S.missLimit = s.miss_limit;
      if (s && typeof s.phone_hold_ha === "boolean") S.phoneHold = s.phone_hold_ha;
      if (s && typeof s.studio === "boolean") S.studio = s.studio;
      renderStudioCard();
      if (s && typeof s.tile_mac === "boolean" && s.tile_mac !== S.tileMac) { S.tileMac = s.tile_mac; redrawTiles(); }
      if (s && Array.isArray(s.group_order) && setTypeOrder(s.group_order)) { S.dirty.layout = true; schedule(); }     // the order of the groups chosen in the menu
    }).catch(function () {});
    S.loadFails = 0;
    // A resync (roles, networks, return to the app) keeps a stream that is alive: it already sends every change.
    if (!streamAlive()) connect();
  }).catch(function (err) {
    S.loadFails = (S.loadFails || 0) + 1;
    S.lastErr = err || null;
    const expired = !!err && (err.status === 401 || err.status === 403);
    // Silent resync (return to the app, roles): the dashboard stays as it is.
    if (opts.silent && S.loaded) {
      if (expired) reloadHost();
      return;
    }
    S.loaded = false;
    const skeleton = $("skeleton-tiles");
    if (skeleton) skeleton.remove();
    netEl.hidden = true;
    reconcile(groupsEl, [emptyState("error")]);
    if (expired) reloadHost();  // only once a minute: then the button remains
  });
}

// What needs refreshing as time passes ("seen 5 min ago", 24 h bars).
export function tick() {
  if (!S.loaded) return;
  S.tiles.forEach(function (el, id) { updateTile(id); });
  document.querySelectorAll(".log-ago").forEach(function (el) { el.textContent = ago(parseFloat(el.dataset.ts)); });
  if (S.open && dlg.open && S.mi.view === "main") { var d = S.devices.get(S.open); if (d) { miHero(d); miAttrs(d); } }
  if (COMPACT) layout();
}
