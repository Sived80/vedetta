// SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
import { $, COMPACT, I, LANG, ago, api, debounce, esc, fmtClock, icon, nowSec, popupMaxHeight, t, typeIcon, typeLabel } from "./core.js";
import { S } from "./core-ui.js";
import { closePopups, menuGroup, pill } from "./core-menu.js";
import { renderHbar } from "./tile.js";
import { openMore } from "./more-info.js";
import { stp_eventLabel } from "./studio-panel.js";

// --------------------------------------------------------------- log
var logEl = $("card-log");
function dayLabel(ts) {
  const d = new Date(ts * 1000), n = new Date();
  const key = function (x) { return x.getFullYear() * 400 + x.getMonth() * 32 + x.getDate(); };
  const y = new Date(n.getTime() - 86400000);
  if (key(d) === key(n)) return t("js.ha.day.today");
  if (key(d) === key(y)) return t("js.ha.day.yesterday");
  return d.toLocaleDateString(LANG, { weekday: "long", day: "numeric", month: "long" });
}
var LOG_LEVELS = ["min", "normal", "detail"];
// The Engine room (setting "studio", decision of 05/12) takes the place of the Log: its Live tab IS this log, and at the Detailed level the log also
// lists the live work of Vedetta (the questions it asks and their answers, studio_events.py), in time order. The window of the Engine room shows
// the same rows (logListHtml). With the setting off the card is the Log of before.
var ER_TABS = ["live", "radar", "flow"];
var WORK_MAX = 300;          // the newest events of the work shown in the log (the record keeps more)
function workShown() { return !!S.studio && S.log.level === "detail"; }
function workResult(e) {
  if (e.result === "timeout") return t("js.ha.studio.no_answer", { s: ((e.end || e.ts) - e.ts).toFixed(1) + " s" });
  return e.ms !== null && e.ms !== undefined ? e.ms + " ms" : "";
}
function workRow(e, names, fresh) {
  const d = e.ip ? names[e.ip] : null;
  const who = d ? d.name || e.ip : e.ip || (e.ips ? e.ips.length + " ↩" : "—");
  const res = workResult(e);
  return '<div class="log-row svc work st-row st-r-' + esc(e.result || "heard") + fresh + (d ? " rp" : "") + '"' + (d ? ' data-id="' + esc(d.id) + '" role="button" tabindex="0"' : "") + ">" +
    '<span class="log-ic svc">' + icon("radar") + "</span>" +
    '<span class="log-text"><span class="log-msg"><b>' + esc(stp_eventLabel(e)) + "</b> " + esc(who) + '</span><span class="log-ago" data-ts="' + e.ts + '">' + esc(ago(e.ts)) +
    "</span></span>" + '<span class="log-time">' + esc(fmtClock(e.ts)) + (res ? " · " + esc(res) : "") + "</span></div>";
}
function seenIds() {
  return new Set(S.log.events.map(function (e) { return e.id; }).concat((S.log.work || []).map(function (w) { return "w" + w.id; })));
}
function erTabs() {
  return '<div class="er-tabs" role="group">' + ER_TABS.map(function (k) {
    return '<button type="button" class="pill md rp" data-er-tab="' + k + '" aria-pressed="' + (k === "live") + '">' + esc(t("js.ha.studio.tab_" + k)) + "</button>";
  }).join("") + "</div>";
}
// The rows of the log as html: its events (searched) and, at the Detailed level of the Engine room, its live work; newest first.
export function logListHtml() {
  let html = "", lastDay = "";
  const all = S.log.events, prev = S.log.ids;
  // Search: on text, name and IP (lowercase), without reloading from the server.
  const q = (S.log.q || "").trim().toLowerCase();
  const names = {};
  (S.list || []).forEach(function (d) { if (d.ip) names[d.ip] = d; });
  let ev = q ? all.filter(function (e) {
    return [e.message, e.name, e.ip, typeLabel(e.type)].join(" ").toLowerCase().indexOf(q) >= 0;
  }) : all;
  if (workShown()) {
    const work = (S.log.work || []).map(function (w) { return { kind: "work", id: "w" + w.id, ts: w.ts, w: w }; }).filter(function (x) {
      const d = x.w.ip ? names[x.w.ip] : null;
      return !q || [stp_eventLabel(x.w), x.w.ip, d && d.name].join(" ").toLowerCase().indexOf(q) >= 0;
    });
    ev = ev.concat(work).sort(function (a, b) { return b.ts - a.ts; });
  }
  // Only consecutive state changes of the same device are grouped.
  const IPV4 = /^\d{1,3}(\.\d{1,3}){3}$/;
  const groups = [];
  ev.forEach(function (e) {
    const last = groups[groups.length - 1];
    const single = e.kind === "event" || e.kind === "work";
    const key = single ? e.id : (e.device_id || e.name);
    if (!single && last && last.key === key && dayLabel(last.e.ts) === dayLabel(e.ts)) last.n++;
    else groups.push({ key: key, e: e, n: 1 });
  });
  groups.forEach(function (g) {
    const e = g.e, day = dayLabel(e.ts);
    if (day !== lastDay) { lastDay = day; html += '<div class="log-day">' + esc(day) + "</div>"; }
    const fresh = prev && !prev.has(e.id) ? " fresh" : "";
    if (e.kind === "work") { html += workRow(e.w, names, fresh); return; }
    if (e.kind === "event") {
      var tone = e.icon === "alert" ? " warn" : "";
      html += '<div class="log-row svc' + fresh + '"><span class="log-ic svc' + tone + '">' + icon(e.icon || "history") + "</span>" +
        '<span class="log-text"><span class="log-msg">' + esc(e.message) + '</span><span class="log-ago" data-ts="' + e.ts + '">' + esc(ago(e.ts)) +
        "</span></span>" + '<span class="log-time">' + esc(fmtClock(e.ts)) + "</span></div>";
      return;
    }
    const cls = e.online ? "on" : "off";
    const name = IPV4.test(e.name || "") && e.type && e.type !== "generic" ? typeLabel(e.type) + " " + e.name : e.name;
    const msg = g.n > 1 ? t("js.ha.log.flap", { n: g.n, state: t(e.online ? "js.ha.state.online" : "js.ha.state.offline") }) : e.message;
    html += '<' + (e.known ? 'button type="button"' : 'div') + ' class="log-row' + (e.known ? " rp" : "") + fresh + '"' + (e.known ? ' data-id="' + esc(e.device_id) + '"' : "") + ">" +
      '<span class="log-ic ' + cls + '">' + icon(e.dev_icon && I.paths[e.dev_icon] ? e.dev_icon : typeIcon(e.type)) + "</span>" +
      '<span class="log-text"><span class="log-msg"><b>' + esc(name) + "</b> " + esc(msg) + '</span><span class="log-ago" data-ts="' + e.ts + '">' + esc(ago(e.ts)) + "</span></span>" +
      '<span class="log-time">' + esc(fmtClock(e.ts)) + "</span></" + (e.known ? "button" : "div") + ">";
  });
  if (!ev.length) {
    html = q
      ? '<div class="log-empty">' + icon("magnify") + "<div><b>" + esc(t("js.ha.log.nomatch")) + "</b></div></div>"
      : '<div class="log-empty">' + icon("history") + "<div><b>" + esc(t("js.ha.log.empty")) + "</b><span>" + esc(t("js.ha.log.empty_hint")) + "</span></div></div>";
  }
  return html;
}
function renderLog(onlyRows) {
  if (COMPACT) { logEl.hidden = true; return; }
  logEl.hidden = false;
  const all = S.log.events, html = logListHtml();
  if (onlyRows && S.log.open && $("log-rows")) {
    // While typing only the list is updated: the field does not lose the cursor.
    $("log-rows").innerHTML = html;
    var subEl = logEl.querySelector(".ch-sub");
    if (subEl) subEl.textContent = t("js.ha.log.level_" + S.log.level) + " · " + t("js.ha.log.today", { n: all.filter(function (e) { return dayLabel(e.ts) === dayLabel(Date.now() / 1000); }).length });
    S.log.ids = seenIds();
    return;
  }
  const more = all.length >= S.log.limit && S.log.limit < 200
    ? '<div class="card-actions"><button type="button" class="btn text rp" id="log-more">' + esc(t("js.ha.log.more")) + "</button></div>" : "";
  const today = dayLabel(Date.now() / 1000);
  const nToday = all.filter(function (e) { return dayLabel(e.ts) === today; }).length;
  const sub = t("js.ha.log.level_" + S.log.level) + " · " + t("js.ha.log.today", { n: nToday });
  logEl.innerHTML = '<div class="card-header log-head rp" id="log-toggle" role="button" tabindex="0" aria-expanded="' + S.log.open + '">' +
    '<div class="ch-text"><div class="ch-title">' + esc(t(S.studio ? "js.ha.studio.title" : "js.ha.log.title")) + '</div><div class="ch-sub">' + esc(sub) + "</div></div>" +
    '<span class="log-chev">' + icon("chevron-down") + "</span></div>" +
    (S.log.open && S.studio ? erTabs() : "") +
    (S.log.open ? '<div class="log-search"><label class="search">' + icon("magnify", "search-icon") +
      '<input type="search" id="log-q" autocomplete="off" placeholder="' + esc(t("js.ha.log.search")) + '" value="' + esc(S.log.q) + '"></label>' +
      // Log level: next to the search, in a column with the title arrow
      '<button type="button" class="icon-btn touch rp" id="log-level-btn" aria-haspopup="true" aria-expanded="false" title="' + esc(t("js.ha.log.level")) +
      '" aria-label="' + esc(t("js.ha.log.level")) + '">' + icon("format-list-bulleted-type") + "</button></div>" +
      '<div class="log-list" id="log-rows">' + html + "</div>" + more : "");
  logEl.classList.toggle("is-open", S.log.open);
  S.log.ids = seenIds();
}
// Log level menu: same buttons as the dashboard menu.
export var logMenuEl = $("log-menu");
function buildLogMenu() {
  logMenuEl.innerHTML = menuGroup(t("js.ha.log.level"), LOG_LEVELS.map(function (l) {
    return pill("md", "loglevel", l, l === S.log.level, t("js.ha.log.level_" + l));
  }).join("")) + '<div class="menu-hint">' + esc(t("js.ha.log.hint_" + S.log.level)) + "</div>";
}
export function toggleLogMenu(open) {
  if (open === undefined) open = logMenuEl.hidden;
  const btn = $("log-level-btn");
  if (open && btn) {
    closePopups("log");
    buildLogMenu();
    var r = btn.getBoundingClientRect();
    logMenuEl.style.top = Math.round(r.bottom + 4) + "px";
    logMenuEl.style.maxHeight = popupMaxHeight(Math.round(r.bottom + 4)) + "px";
    logMenuEl.style.left = "auto";
    logMenuEl.style.right = Math.max(8, Math.round(window.innerWidth - r.right)) + "px";
  }
  logMenuEl.hidden = !open;
  if (btn) btn.setAttribute("aria-expanded", String(open));
}
// The level of the log, from its menu here or from the pills of the Engine room window: the same choice, remembered in this browser.
export function setLogLevel(level) {
  if (LOG_LEVELS.indexOf(level) < 0) return Promise.resolve();
  S.log.level = level;
  try { localStorage.setItem("vedetta-ha-loglevel", S.log.level); } catch (err) { /* ignore */ }
  return fetchLog();
}
export function logLevelPills(attr) {        // plain pills, like the tabs (pill() of the menus makes full-width rows)
  return LOG_LEVELS.map(function (l) {
    return '<button type="button" class="pill md rp" data-' + attr + '="' + l + '" aria-pressed="' + (l === S.log.level) + '">' + esc(t("js.ha.log.level_" + l)) + "</button>";
  }).join("");
}
logMenuEl.addEventListener("click", function (e) {
  const item = e.target.closest("[data-loglevel]");
  if (!item) return;
  toggleLogMenu(false);
  S.log.open = true;
  setLogLevel(item.dataset.loglevel);
});
document.addEventListener("click", function (e) {
  if (!logMenuEl.hidden && !e.target.closest("#log-menu") && !e.target.closest("#log-level-btn")) toggleLogMenu(false);
});
document.addEventListener("keydown", function (e) {
  if (e.key === "Escape" && !logMenuEl.hidden) toggleLogMenu(false);
});
window.addEventListener("resize", function () { if (!logMenuEl.hidden) toggleLogMenu(false); });
logEl.addEventListener("click", function (e) {
  if (e.target.closest("#log-level-btn")) { e.stopPropagation(); toggleLogMenu(); return; }
  const tab = e.target.closest("[data-er-tab]");
  if (tab) {          // Radar and Flow open the window of the Engine room on that tab (studio.js listens); Live is this card
    if (tab.dataset.erTab !== "live") document.dispatchEvent(new CustomEvent("vedetta:engine-room", { detail: { tab: tab.dataset.erTab } }));
    return;
  }
  if (e.target.closest("#log-toggle")) { S.log.open = !S.log.open; if (!S.log.open) S.log.q = ""; renderLog(); return; }
  if (e.target.closest("#log-more")) {
    S.log.limit = Math.min(200, S.log.limit + 30);
    fetchLog();
    return;
  }
  const row = e.target.closest("[data-id]");
  if (row) openMore(row.dataset.id);
});
logEl.addEventListener("input", function (e) {
  if (e.target.id !== "log-q") return;
  S.log.q = e.target.value;
  renderLog(true);
});
logEl.addEventListener("keydown", function (e) {
  if ((e.key === "Enter" || e.key === " ") && e.target.id === "log-toggle") { e.preventDefault(); S.log.open = !S.log.open; renderLog(); }
});
// The live work of Vedetta, for the Detailed level of the Engine room: the newest events of its record (a GET; nothing when it is off).
function fetchWork() {
  if (!workShown()) { S.log.work = []; return Promise.resolve(); }
  return api("/api/studio/events?after=0").then(function (r) { S.log.work = (r.events || []).slice(-WORK_MAX); }).catch(function () { S.log.work = []; });
}
setInterval(function () { if (S.log.open && workShown() && !document.hidden) fetchWork().then(function () { renderLog(!!$("log-rows")); }); }, 5000);
export function fetchLog() {
  return Promise.all([api("/api/ha/logbook?limit=" + S.log.limit + "&level=" + S.log.level), fetchWork()]).then(function (res) {
    const r = res[0];
    S.log.events = r.events || [];
    // With the log open only the rows are updated: search and scroll stay.
    renderLog(S.log.open && !!$("log-rows"));
  }).catch(function () { /* the log is secondary: retry at the next change */ });
}
export var fetchLogSoon = debounce(fetchLog, 1500);

export function fetchHist() {
  return api("/api/ha/history?hours=24").then(function (r) {
    Object.keys(r.devices || {}).forEach(function (id) { S.hist.set(id, r.devices[id]); });
    S.tiles.forEach(function (el, id) { renderHbar(id); });
  }).catch(function () { /* without history the bars stay empty */ });
}
// A live state change extends/closes the last segment without requesting anything.
export function histPush(id, online) {
  let h = S.hist.get(id), now = Math.floor(nowSec());
  if (!h) { h = { from: now - 86400, to: now, segments: [], online_pct: null }; S.hist.set(id, h); }
  const last = h.segments[h.segments.length - 1];
  if (last) last.to = now;
  h.segments.push({ from: now, to: now, online: online });
  h.to = now;
}

