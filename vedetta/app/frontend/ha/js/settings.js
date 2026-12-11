// SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
// The General settings window (1.1.1, issue #83): what used to fill the ⋮ menu, in one window built like the others (the X first in its
// head, then the title, a Close button at the foot). Three sections with the same heading: Appearance (theme, view, the MAC on the cards),
// Checks (the speed with the line that says when a device is called offline, the sleeping phones) and Organise (the order of the groups,
// the networks Home Assistant sees). The language stays in the menu, first under its title. Every change applies at once with the same
// calls as before and the window stays open: it is redrawn and the focus goes back to the control that was used.
import { $, ROOT, api, esc, icon, t } from "./core.js";
import { S, raiseSnacks, snacksEl } from "./core-ui.js";
import { closeSelect, pill, span } from "./core-menu.js";
import { openOrder } from "./group-order.js";
import { netsCount, openNets } from "./ha-networks.js";
import { redrawTiles } from "./live.js";
import { renderStudioCard } from "./studio-card.js";

var setDlg = $("settingsdlg");

// "Responsiveness": a single choice for the user; the combination of check interval and offline threshold is decided here (values accepted
// by the server).
var SPEEDS = [
  { id: "fast", poll: 10, miss: 2 },
  { id: "normal", poll: 30, miss: 3 },
  { id: "saver", poll: 60, miss: 5 }
];
function everyLabel(secs) { return secs < 60 ? secs + " s" : Math.round(secs / 60) + " min"; }      // how often: 10 s, 30 s, 1 min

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
// A group of buttons inside a section: its name in the same weight as the name of a switch (only the section headings are in capitals).
function subGroup(label, buttons) {
  return '<div class="set-group"><div class="set-lbl">' + esc(label) + '</div><div class="menu-pills">' + buttons + "</div></div>";
}
// A row that opens another window: its name, a count when there is one, the icon on the right.
function linkRow(attr, label, extra, ic) {
  return '<button type="button" class="set-link rp" data-' + attr + '="1"><span class="set-lbl">' + esc(label) + (extra || "") + "</span>" + icon(ic) + "</button>";
}
function section(title, rows) {
  return '<section class="set-sec"><h3 class="set-head">' + esc(title) + "</h3>" + rows + "</section>";
}
// The number of clients Home Assistant sees that can be adopted, after the name of the row, only when there are some.
function netsCountHtml() {
  const n = netsCount();
  return n > 0 ? ' <span class="menu-count">' + n + "</span>" : "";
}
function speedGroup() {
  const pollNow = Math.round((S.poll.interval || 30000) / 1000), cur = currentSpeed(pollNow);
  const pills = SPEEDS.map(function (s) {
    return '<button type="button" class="menu-item pill md speed rp" data-speed="' + s.id + '" aria-pressed="' + (s === cur) + '">' +
      '<span class="pill-main">' + esc(t("js.ha.menu.speed_" + s.id)) + '</span><span class="pill-sub">' + esc(everyLabel(s.poll)) + "</span></button>";
  }).join("");
  const secs = cur ? cur.poll * cur.miss : pollNow * S.missLimit;
  return subGroup(t("js.ha.menu.speed"), pills) + '<div class="menu-hint">' + esc(t("js.ha.menu.speed_hint", { t: span(secs) })) + "</div>";
}
// The theme of Home Assistant (boot.js, D#111): offered only inside Home Assistant, used as it is.
const HA_THEME = window.VedettaHaTheme;
function themeGroup() {
  const theme = HA_THEME ? HA_THEME.choice() : ROOT.getAttribute("data-theme") || "auto";
  const choices = ["auto", "light", "dark"].concat(HA_THEME && HA_THEME.available() ? ["ha"] : []);
  return subGroup(t("js.ha.menu.theme"), choices.map(function (v) { return pill("md", "theme", v, v === theme, t("js.ha.menu.theme_" + v)); }).join(""));
}
function renderSettings() {
  const view = ROOT.getAttribute("data-view") === "list" ? "list" : "tiles";
  setDlg.innerHTML = '<div class="mi"><div class="mi-header"><button type="button" class="icon-btn touch rp" data-set-close="1" aria-label="' + esc(t("js.ha.more.close")) + '">' +
    icon("close") + '</button><div class="mi-titles"><h2 class="mi-title" id="settingsdlg-title">' + esc(t("js.ha.settings.general_title")) + "</h2></div></div>" +
    '<div class="mi-body set-body">' +
    section(t("js.ha.settings.sec_look"),
      themeGroup() +
      subGroup(t("js.ha.menu.view"), ["tiles", "list"].map(function (v) { return pill("md", "view", v, v === view, t("js.ha.menu.view_" + v)); }).join("")) +
      switchRow("tilemac", !!S.tileMac, t("js.ha.menu.tile_mac"), t("js.ha.menu.tile_mac_hint"))) +
    section(t("js.ha.settings.sec_checks"),
      speedGroup() +
      switchRow("hold", !!S.phoneHold, t("js.ha.menu.phone_hold"), t("js.ha.menu.phone_hold_hint"))) +
    section(t("js.ha.settings.sec_organise"),
      linkRow("grouporder", t("js.ha.order.menu"), "", "format-list-numbered") +
      linkRow("nets", t("js.ha.nets.menu"), netsCountHtml(), "lan") +
      switchRow("studio", !!S.studio, t("js.ha.studio.title"), t("js.ha.studio.hint"))) +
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
  const first = setDlg.querySelector(".pill[aria-pressed='true']") || setDlg.querySelector("[data-set-close]");
  if (first) first.focus();
}
function setSetting(json) { api("/api/settings", { method: "POST", json: json }).catch(function () {}); }

setDlg.addEventListener("click", function (e) {
  if (e.target === setDlg || e.target.closest("[data-set-close]")) return closeSettings();
  if (e.target.closest("[data-grouporder]")) { closeSettings(); openOrder(); return; }      // one window at a time, like the menu entries
  if (e.target.closest("[data-nets]")) { closeSettings(); openNets(); return; }
  if (e.target.closest("[data-tilemac]")) {
    S.tileMac = !S.tileMac;
    setSetting({ tile_mac: S.tileMac });
    redrawTiles();
    return redraw("[data-tilemac]");
  }
  if (e.target.closest("[data-studio]")) {
    S.studio = !S.studio;
    setSetting({ studio: S.studio });
    renderStudioCard();
    return redraw("[data-studio]");
  }
  if (e.target.closest("[data-hold]")) {
    S.phoneHold = !S.phoneHold;
    setSetting({ phone_hold_ha: S.phoneHold });
    return redraw("[data-hold]");
  }
  const item = e.target.closest(".menu-item");
  if (!item) return;
  if (item.dataset.theme) {
    if (HA_THEME) HA_THEME.set(item.dataset.theme);
    else ROOT.setAttribute("data-theme", item.dataset.theme);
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
