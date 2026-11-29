// SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
// The start of the /ha page (issue #48): the data the server wrote in <script type="application/json" id="vedetta-boot"> (a block of data, never
// run, so no Content-Security-Policy of a reverse proxy can stop it) becomes the window.VEDETTA_* names the page reads; then the theme and the
// view chosen before are applied before the first paint (no flash). A file of the app: allowed by any "script-src 'self'".
(function () {
  var haTheme = window.VedettaHaTheme = haThemeApi(document.documentElement);
  var boot = {};
  try {
    var el = document.getElementById("vedetta-boot");
    boot = JSON.parse((el && el.textContent) || "{}") || {};
  } catch (err) {}
  window.VEDETTA_BASE = boot.base || "";
  window.VEDETTA_LANG = boot.lang || "en";
  window.VEDETTA_LANG_AUTO = boot.lang_auto !== false;
  window.VEDETTA_I18N = boot.i18n || {};
  window.VEDETTA_LANGS = boot.langs || [];
  window.VEDETTA_DOCKER = boot.docker === true;     // a container of its own (Docker): login, logout, updates with docker compose
  window.VEDETTA_PROXY_LOGIN = boot.proxy_login === true;   // Docker, signed in by a reverse proxy (VEDETTA_AUTH_HEADER): the logout is the proxy's
  // Theme before the first paint: the ?theme= parameter already written by the server wins; without it, the last choice made in the menu
  // (inside Home Assistant, nothing chosen: the theme of Home Assistant, D#111).
  try {
    if (!new URLSearchParams(location.search).has("theme")) haTheme.set(haTheme.choice(), true);
  } catch (err) {}
  try {
    if (localStorage.getItem("vedetta-ha-view") === "list") document.documentElement.setAttribute("data-view", "list");
  } catch (err) {}      // apart from the theme: one failing never takes the other with it
})();

// The theme of Home Assistant (1.3, D#111). The page of the panel lives on the address of Home Assistant, so it can read the colours of the
// active theme from the page around it (the theme each person chose in their profile, on that device) and use them as they are: backgrounds,
// cards (as the cards of a dashboard: --ha-card-background first, see-through ones included), text, main colour, dividers, corners, and the
// picture a "glass" theme puts behind everything. It follows
// a change at once. Windows and menus get the tint of the cards made solid (--ha-solid-surface): in Home Assistant a window covers what is
// under it with a scrim, here it covers the page. The page's own colours that the theme does not give are the dark or light ones, as its
// cards are. Choices: "ha" (offered and the default inside Home Assistant), "auto", "light", "dark"; saved in this browser.
function haThemeApi(root) {
  var VARS = ["--primary-background-color", "--secondary-background-color", "--card-background-color", "--primary-text-color", "--secondary-text-color",
    "--disabled-text-color", "--text-primary-color", "--primary-color", "--dark-primary-color", "--light-primary-color", "--accent-color", "--divider-color",
    "--state-icon-color", "--ha-card-border-radius", "--ha-card-border-width"];
  var KEY = "vedetta-ha-theme", OWN = ["--ha-solid-surface", "--ha-page-background"];
  var applied = [], watcher = null;

  function host() {
    try {
      var p = window.parent;
      return p && p !== window && p.document && p.document.documentElement ? p : null;
    } catch (err) { return null; }     // another origin: not inside the panel of Home Assistant
  }
  function stored() { try { return localStorage.getItem(KEY); } catch (err) { return null; } }
  function rgba(text) {
    var m = /^#([0-9a-f]{3,8})$/i.exec(text || "");
    if (m) {
      var h = m[1].length < 6 ? m[1].split("").map(function (c) { return c + c; }).join("") : m[1];
      return [0, 2, 4].map(function (i) { return parseInt(h.substr(i, 2), 16); }).concat(h.length === 8 ? parseInt(h.substr(6, 2), 16) / 255 : 1);
    }
    m = /^rgba?\(([^)]+)\)$/i.exec(text || "");
    if (!m) return null;
    var p = m[1].split(/[\s,\/]+/).filter(Boolean).map(parseFloat);
    return p.length >= 3 ? [p[0], p[1], p[2], p.length > 3 ? p[3] : 1] : null;
  }
  function over(top, under) { return [0, 1, 2].map(function (i) { return top[i] * top[3] + under[i] * (1 - top[3]); }).concat(1); }
  function lum(c) {
    var l = c.slice(0, 3).map(function (v) { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); });
    return 0.2126 * l[0] + 0.7152 * l[1] + 0.0722 * l[2];
  }
  function css(c) { return "rgb(" + c.slice(0, 3).map(Math.round).join(", ") + ")"; }
  function clear() {
    applied.forEach(function (n) { root.style.removeProperty(n); });
    applied = [];
    root.removeAttribute("data-ha-theme");
    root.removeAttribute("data-ha-bg");
  }
  function put(name, value) { root.style.setProperty(name, value); applied.push(name); }
  function apply() {
    var p = host();
    clear();
    if (!p) return;
    var cs = p.getComputedStyle(p.document.documentElement);
    var page = rgba(cs.getPropertyValue("--primary-background-color").trim()) || [255, 255, 255, 1];
    var c = rgba(cs.getPropertyValue("--card-background-color").trim()), solid = c ? over(c, over(page, [255, 255, 255, 1])) : over(page, [255, 255, 255, 1]);
    VARS.forEach(function (n) { var v = cs.getPropertyValue(n).trim(); if (v) put(n, v); });
    var dash = cs.getPropertyValue("--ha-card-background").trim();
    if (dash) put("--card-background-color", dash);       // the cards of a dashboard use this first (ha-card): the glass of a glass theme
    put(OWN[0], css(solid));
    var picture = cs.getPropertyValue("--lovelace-background").trim();
    if (picture) { put(OWN[1], picture); root.setAttribute("data-ha-bg", ""); }
    root.setAttribute("data-ha-theme", "");
    root.setAttribute("data-theme", lum(solid) < 0.18 ? "dark" : "light");
  }
  function watch(on) {
    var p = host();
    if (watcher) { watcher.disconnect(); watcher = null; }
    if (!on || !p || !p.MutationObserver) return;
    watcher = new p.MutationObserver(apply);
    watcher.observe(p.document.documentElement, { attributes: true, attributeFilter: ["style", "class"] });
  }
  return {
    available: function () { return !!host(); },
    choice: function () {
      var s = stored();
      if (s === "ha" && !host()) s = null;
      return s === "light" || s === "dark" || s === "auto" || s === "ha" ? s : (host() ? "ha" : "auto");
    },
    // Applies a choice; `atStart` does not save it (the default is not a choice made by the person).
    set: function (choice, atStart) {
      if (!atStart) { try { localStorage.setItem(KEY, choice); } catch (err) { /* private mode */ } }
      if (choice === "ha") { apply(); watch(true); return; }
      watch(false);
      clear();
      if (choice === "light" || choice === "dark") root.setAttribute("data-theme", choice); else root.removeAttribute("data-theme");
    },
  };
}
