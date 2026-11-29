// SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
// The Settings window (1.1.1, issue #83): what used to fill the ⋮ menu — language, theme, view, the MAC on the cards, the speed with the
// line that says when a device is called offline, the sleeping phones and the order of the groups — in one window built like the others
// (the X first in its head, then the title, a Close button at the foot). Every change applies at once with the same calls as before and the
// window stays open: it is redrawn and the focus goes back to the control that was used.
import { $, LANG, LANG_KEY, ROOT, api, esc, goLang, icon, t } from "./core.js";
import { S, raiseSnacks, snacksEl } from "./core-ui.js";
import { closeSelect, menuGroup, pill, span, themedSelect } from "./core-menu.js";
import { openOrder } from "./group-order.js";
import { redrawTiles } from "./live.js";

var setDlg = $("settingsdlg");

// "Responsiveness": a single choice for the user; the combination of check interval and offline threshold is decided here (values accepted
// by the server).
var SPEEDS = [
  { id: "fast", poll: 10, miss: 2 },
  { id: "normal", poll: 30, miss: 3 },
  { id: "saver", poll: 60, miss: 5 }
];
function everyLabel(secs) { return secs < 60 ? secs + " s" : Math.round(secs / 60) + " min"; }      // how often: 10 s, 30 s, 1 min

// The language: one choice among those the server offers (window.VEDETTA_LANGS = [[code, name in its own language], ...]).
function langName(code) {
  const hit = (window.VEDETTA_LANGS || []).find(function (l) { return l[0] === code; });
  return hit ? hit[1] : code;
}
function pickLang(code) {
  const auto = code === "auto";
  if (auto ? window.VEDETTA_LANG_AUTO : (code === LANG && !window.VEDETTA_LANG_AUTO)) return;
  try { if (auto) localStorage.removeItem(LANG_KEY); else localStorage.setItem(LANG_KEY, code); } catch (err) { /* ignore */ }
  api("/api/lang/" + encodeURIComponent(code), { method: "POST" }).catch(function () {}).then(function () { goLang(auto ? "" : code); });
}
function langGroup() {
  return '<div class="menu-group"><div class="menu-label">' + esc(t("js.ha.menu.language")) + '</div><button type="button" class="sel-btn rp" id="lang-btn" aria-haspopup="listbox" aria-expanded="false" aria-label="' +
    esc(t("js.ha.menu.language")) + '">' + icon("earth", "sel-ic") + '<span class="sel-val">' +
    esc((window.VEDETTA_LANG_AUTO ? t("js.ha.menu.lang_auto") + " · " : "") + langName(LANG)) + "</span>" + icon("chevron-down", "sel-chev") + "</button></div>";
}
// A switch of the page (.rv-switch with the .al-* row, as in Alerts).
function switchRow(attr, on, label, hint) {
  return '<div class="al-row menu-switch"><div class="al-txt"><div class="al-lbl">' + esc(label) + '</div><div class="al-hint">' + esc(hint) +
    '</div></div><button type="button" class="rv-switch' + (on ? " on" : "") + '" data-' + attr + '="1" role="switch" aria-checked="' + on +
    '" aria-label="' + esc(label) + '"></button></div>';
}
// The chosen speed is the one that matches what the server runs; right after a choice the server has not told the new interval yet, so the
// choice made here stands in until it does (otherwise no button would look chosen).
function currentSpeed(pollNow) {
  return SPEEDS.filter(function (s) { return s.poll === pollNow && s.miss === S.missLimit; })[0] ||
    SPEEDS.filter(function (s) { return s.id === S.speedId; })[0] || null;
}
function speedGroup() {
  const pollNow = Math.round((S.poll.interval || 30000) / 1000), cur = currentSpeed(pollNow);
  const pills = SPEEDS.map(function (s) {
    return '<button type="button" class="menu-item pill md speed rp" data-speed="' + s.id + '" aria-pressed="' + (s === cur) + '">' +
      '<span class="pill-main">' + esc(t("js.ha.menu.speed_" + s.id)) + '</span><span class="pill-sub">' + esc(everyLabel(s.poll)) + "</span></button>";
  }).join("");
  const secs = cur ? cur.poll * cur.miss : pollNow * S.missLimit;
  return menuGroup(t("js.ha.menu.speed"), pills) + '<div class="menu-hint">' + esc(t("js.ha.menu.speed_hint", { t: span(secs) })) + "</div>";
}
function renderSettings() {
  const theme = ROOT.getAttribute("data-theme") || "auto";
  const view = ROOT.getAttribute("data-view") === "list" ? "list" : "tiles";
  setDlg.innerHTML = '<div class="mi"><div class="mi-header"><button type="button" class="icon-btn touch rp" data-set-close="1" aria-label="' + esc(t("js.ha.more.close")) + '">' +
    icon("close") + '</button><div class="mi-titles"><h2 class="mi-title" id="settingsdlg-title">' + esc(t("js.ha.settings.title")) + "</h2></div></div>" +
    '<div class="mi-body set-body">' +
    langGroup() +
    menuGroup(t("js.ha.menu.theme"), ["auto", "light", "dark"].map(function (v) { return pill("md", "theme", v, v === theme, t("js.ha.menu.theme_" + v)); }).join("")) +
    menuGroup(t("js.ha.menu.view"), ["tiles", "list"].map(function (v) { return pill("md", "view", v, v === view, t("js.ha.menu.view_" + v)); }).join("")) +
    switchRow("tilemac", !!S.tileMac, t("js.ha.menu.tile_mac"), t("js.ha.menu.tile_mac_hint")) +
    speedGroup() +
    switchRow("hold", !!S.phoneHold, t("js.ha.menu.phone_hold"), t("js.ha.menu.phone_hold_hint")) +
    '<button type="button" class="menu-item menu-link rp" data-grouporder="1">' + esc(t("js.ha.order.menu")) + icon("format-list-numbered") + "</button>" +
    "</div>" +
    '<div class="mi-actions"><button type="button" class="btn filled rp" data-set-close="1">' + esc(t("js.ha.more.close")) + "</button></div></div>";
}
// Redrawn after a change; the focus goes back to the same control (found again by its selector).
function redraw(sel) {
  renderSettings();
  const el = sel && setDlg.querySelector(sel);
  if (el) el.focus();
}
function closeSettings() {
  closeSelect(false);
  if (setDlg.open && typeof setDlg.close === "function") setDlg.close(); else setDlg.removeAttribute("open");
}
export function openSettings() {
  renderSettings();
  if (!setDlg.open) {
    if (typeof setDlg.showModal === "function") setDlg.showModal(); else setDlg.setAttribute("open", "");
    if (snacksEl.children.length) raiseSnacks();
  }
  const first = setDlg.querySelector("#lang-btn");
  if (first) first.focus();
}
function setSetting(json) { api("/api/settings", { method: "POST", json: json }).catch(function () {}); }

setDlg.addEventListener("click", function (e) {
  if (e.target === setDlg || e.target.closest("[data-set-close]")) return closeSettings();
  const lb = e.target.closest("#lang-btn");
  if (lb) {
    themedSelect(lb, [["auto", t("js.ha.menu.lang_auto")]].concat((window.VEDETTA_LANGS || []).map(function (l) { return [l[0], l[1]]; })),
      window.VEDETTA_LANG_AUTO ? "auto" : LANG, pickLang);
    return;
  }
  if (e.target.closest("[data-grouporder]")) { closeSettings(); openOrder(); return; }      // one window at a time, like the menu entries
  if (e.target.closest("[data-tilemac]")) {
    S.tileMac = !S.tileMac;
    setSetting({ tile_mac: S.tileMac });
    redrawTiles();
    return redraw("[data-tilemac]");
  }
  if (e.target.closest("[data-hold]")) {
    S.phoneHold = !S.phoneHold;
    setSetting({ phone_hold_ha: S.phoneHold });
    return redraw("[data-hold]");
  }
  const item = e.target.closest(".menu-item");
  if (!item) return;
  if (item.dataset.theme) {
    ROOT.setAttribute("data-theme", item.dataset.theme);
    try { localStorage.setItem("vedetta-ha-theme", item.dataset.theme); } catch (err) { /* ignore */ }
    redraw('[data-theme="' + item.dataset.theme + '"]');
  } else if (item.dataset.view) {
    // Same elements, different layout (CSS): updates, filters and windows do not change.
    if (item.dataset.view === "list") ROOT.setAttribute("data-view", "list"); else ROOT.removeAttribute("data-view");
    try { localStorage.setItem("vedetta-ha-view", item.dataset.view); } catch (err) { /* ignore */ }
    redraw('[data-view="' + item.dataset.view + '"]');
  } else if (item.dataset.speed) {
    const sp = SPEEDS.filter(function (s) { return s.id === item.dataset.speed; })[0];
    if (sp) {
      S.missLimit = sp.miss;
      S.speedId = sp.id;
      setSetting({ poll_interval: sp.poll, miss_limit: sp.miss });
    }
    redraw('[data-speed="' + item.dataset.speed + '"]');      // the chosen button lights up at once and the line under it says the new time
  }
});
setDlg.addEventListener("close", function () { closeSelect(false); });
