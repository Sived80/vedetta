// SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
import { $, I, TYPE_DEFAULT, api, dlg, esc, familiesOf, familyIcon, familyLabel, icon, t, typeIcon, typeLabel } from "./core.js";
import { S, snack } from "./core-ui.js";
import { closePopups } from "./core-menu.js";
import { SKIP_DEEP_KEY, deepOneBusy, runDeep, skipDeepConfirm } from "./deep.js";
import { closeMore, miHeader, renderMore } from "./more-info.js";
import { loadGraph } from "./more-graph.js";
import { relinkTaken } from "./more-attrs.js";
import { schedule } from "./live.js";
import { pauseOf, readHours } from "./more-quiet.js";

export function renderRename(d) {
  const mode = d.mobile_mode || "auto";
  dlg.innerHTML = '<div class="mi">' + miHeader(null, t("js.ha.rename.title"), true) +
    '<form class="mi-body" id="rename-form" autocomplete="off">' +
    '<label class="field"><input id="rn-name" type="text" maxlength="80" required placeholder=" " value="' + esc(d.name) + '"><span class="field-label">' + esc(t("js.ha.rename.name")) + "</span></label>" +
    // "Is it a phone?" is worked out from what is learnt by probing: a device only Home Assistant sees has none of it, the type is chosen in its own row.
    (d.passive ? "" : '<div class="field-group"><div class="field-caption">' + esc(t("js.ha.rename.mobile")) + '</div><div class="seg wide" role="radiogroup" id="rn-mode">' +
    ["auto", "yes", "no"].map(function (m) {
      return '<button type="button" role="radio" class="rp" data-mode="' + m + '" aria-checked="' + (m === mode) + '" aria-pressed="' + (m === mode) + '">' + esc(t("js.ha.rename.mode_" + m)) + "</button>";
    }).join("") + '</div><div class="field-hint">' + esc(t("js.ha.rename.mobile_hint")) + "</div></div>") +
    // A name chosen by hand (also by saving this window only for "Mobile device") can go back to the automatic one (#100).
    '<div class="mi-actions">' + (!d.passive && d.name_source === "user" ? '<button type="button" class="btn text rp rn-auto" data-act="rename-auto">' +
    esc(t("js.ha.rename.auto_name")) + "</button>" : "") + '<button type="button" class="btn text rp" data-act="back">' + esc(t("js.ha.cancel")) + '</button>' +
    '<button type="submit" class="btn filled rp">' + esc(t("js.ha.save")) + "</button></div></form></div>";
  const input = $("rn-name");
  if (input) { input.focus(); input.select(); }
}
// Flag the device for the report: its card, history and this note go in the export for analysis.
export function renderFocus(d) {
  dlg.innerHTML = '<div class="mi">' + miHeader(null, t("js.ha.focus.title"), true) +
    '<form class="mi-body" id="focus-form" autocomplete="off">' +
    '<label class="field"><textarea id="fc-note" rows="4" maxlength="500" placeholder=" ">' + esc(d.focus_note || "") + '</textarea><span class="field-label">' + esc(t("js.ha.focus.label")) + "</span></label>" +
    '<div class="field-hint">' + esc(t("js.ha.focus.hint")) + "</div>" +
    '<div class="mi-actions"><button type="button" class="btn text rp" data-act="back">' + esc(t("js.ha.cancel")) + "</button>" +
    (d.focus ? '<button type="button" class="btn outlined rp" data-act="focus-off">' + esc(t("js.ha.focus.remove")) + "</button>" : "") +
    '<button type="submit" class="btn filled rp">' + esc(t("js.ha.focus.save")) + "</button></div></form></div>";
  const input = $("fc-note");
  if (input) input.focus();
}
// The free note of the card (#88): for the person (the room, the connection, an ID printed on it); the search finds it, the export for the developer leaves it out.
export function renderNote(d) {
  dlg.innerHTML = '<div class="mi">' + miHeader(null, t("js.ha.note.title"), true) +
    '<form class="mi-body" id="note-form" autocomplete="off">' +
    '<label class="field"><textarea id="nt-note" rows="5" maxlength="500" placeholder=" ">' + esc(d.note || "") + '</textarea><span class="field-label">' + esc(t("js.ha.note.label")) + "</span></label>" +
    '<div class="field-hint">' + esc(t("js.ha.note.hint")) + "</div>" +
    '<div class="mi-actions"><button type="button" class="btn text rp" data-act="back">' + esc(t("js.ha.cancel")) + "</button>" +
    (d.note ? '<button type="button" class="btn outlined rp" data-act="note-off">' + esc(t("js.ha.note.remove")) + "</button>" : "") +
    '<button type="submit" class="btn filled rp">' + esc(t("js.ha.note.save")) + "</button></div></form></div>";
  const input = $("nt-note");
  if (input) input.focus();
}
// The web address written by hand (#104): a reverse proxy, a page on another port; only http or https (the server refuses the rest too).
var WEB_URL_RE = /^https?:\/\/[^\s<>"'`]+$/i;
export function renderWeb(d) {
  dlg.innerHTML = '<div class="mi">' + miHeader(null, t("js.ha.web.title"), true) +
    '<form class="mi-body" id="web-form" autocomplete="off" novalidate>' +
    '<label class="field"><input type="url" id="wu-url" maxlength="300" placeholder=" " value="' + esc(d.web_url || "") + '"><span class="field-label">' + esc(t("js.ha.web.label")) + "</span></label>" +
    '<div class="field-error" hidden>' + esc(t("js.ha.web.invalid")) + "</div>" +
    '<div class="field-hint">' + esc(t("js.ha.web.hint")) + "</div>" +
    '<div class="mi-actions"><button type="button" class="btn text rp" data-act="back">' + esc(t("js.ha.cancel")) + "</button>" +
    (d.web_url ? '<button type="button" class="btn outlined rp" data-act="web-off">' + esc(t("js.ha.web.remove")) + "</button>" : "") +
    '<button type="submit" class="btn filled rp">' + esc(t("js.ha.web.save")) + "</button></div></form></div>";
  const input = $("wu-url");
  if (input) input.focus();
}
export function renderBrandEdit(d) {
  dlg.innerHTML = '<div class="mi">' + miHeader(null, t("js.ha.brand.title"), true) +
    '<form class="mi-body" id="brand-form" autocomplete="off">' +
    '<label class="field"><input id="br-name" type="text" maxlength="40" placeholder=" " value="' + esc(d.brand_user || d.brand || "") + '"><span class="field-label">' + esc(t("js.ha.brand.label")) + "</span></label>" +
    '<div class="field-hint">' + esc(t("js.ha.brand.hint")) + "</div>" +
    '<div class="mi-actions"><button type="button" class="btn text rp" data-act="back">' + esc(t("js.ha.cancel")) + '</button>' +
    '<button type="submit" class="btn filled rp">' + esc(t("js.ha.save")) + "</button></div></form></div>";
  const input = $("br-name");
  if (input) { input.focus(); input.select(); }
}
// Manual choice of brand or type: stays until switching back to automatic.
function showOverride(d, body) {
  // the choice is shown at once (the server sends the card again when it has re-read the device); no full reload, which
  // rebuilt every tile and played all their animations again
  const family = d.family;
  if ("kind" in body) {            // a kind chosen: its icon, and its family unless one was chosen by hand; Auto waits for the server to say the kind
    const k = kindRow(body.kind);
    d.kind_user = body.kind || null;
    if (k) { d.kind = k.id; d.icon = k.icon; if (!d.family_user && k.family && familiesOf(d.type)) d.family = k.family; }
    body = Object.assign({}, body);
    delete body.kind;
    S.dirty.layout = true;
  }
  Object.assign(d, body);
  if ("family" in body) {          // the family chosen moves the card under its subtitle at once; Auto keeps it where it is until the server says
    d.family_user = body.family;
    d.family = body.family || family;
    S.dirty.layout = true;
  }
  S.dirty.ids.add(d.id);
  S.dirty.more = true;
  S.dirty.net = true;
  schedule();
}
// A switch of the card (the bell, the share) changes at the touch, before the server answers (it took up to a second on a small
// Home Assistant: the card looked slow); if the save fails it goes back as it was.
// One save at a time (19/11 review: a quick double tap on the bell or «Share» sent two requests that could cross): each waits for the one before.
var overrideChain = Promise.resolve();
function saveOverride(d, body, atOnce) {
  const before = {};
  Object.keys(body).forEach(function (k) { before[k] = d[k]; });
  if (atOnce) showOverride(d, body);
  const run = function () {
    return api("/api/devices/" + encodeURIComponent(d.id) + "/override", { method: "POST", json: body }).then(function () {
      if (!atOnce) showOverride(d, body);
      return true;
    }).catch(function () {
      if (atOnce) showOverride(d, before);
      snack(t("js.ha.toast.error"), { kind: "error" });
      return false;
    });
  };
  const done = overrideChain.then(run);
  overrideChain = done;
  return done;
}
// Type dropdown menu (Auto + the ten groups) and, for a smart home or printer card, the family one (Auto + the families of its group): inside the dialog (it is
// modal), with the same rules as the other menus (closes with Esc, click outside and scroll; opening one closes the others).
var typeMenu = null;
// Where a menu of a card row opens: below its button, or above it when there is more room above (a row low in the card, on a phone: the
// last items of a menu opened downwards were past the bottom of the screen, #133).
function placeMenu(m, btn) {
  const r = btn.getBoundingClientRect(), below = window.innerHeight - r.bottom - 16, above = r.top - 16;
  if (below >= 320 || below >= above) {
    m.style.top = Math.round(r.bottom + 4) + "px";
    m.style.maxHeight = Math.max(200, below) + "px";
  } else {
    m.style.top = "auto";                              // .menu has a top of its own
    m.style.bottom = Math.round(window.innerHeight - r.top + 4) + "px";
    m.style.maxHeight = Math.max(200, above) + "px";
  }
  m.style.right = Math.max(8, Math.round(window.innerWidth - r.right)) + "px";
}
function closeTypeMenu() {
  if (typeMenu) { typeMenu.remove(); typeMenu = null; }
}
var PICKERS = {
  type: { keys: function () { return TYPE_DEFAULT; }, user: "type_user", label: typeLabel, icon: function (k) { return I.typeIcon[k]; } },
  family: { keys: function (d) { return familiesOf(d.type) || []; }, user: "family_user", label: familyLabel, icon: familyIcon },
};
function openTypeMenu(btn, d, what) {
  if (typeMenu) { closeTypeMenu(); return; }
  closePopups();
  const p = PICKERS[what];
  const m = document.createElement("div");
  m.className = "menu type-menu"; m.setAttribute("role", "menu");
  const cur = d[p.user] || "";
  const items = [["", t("js.ha.type.auto")]].concat(p.keys(d).map(function (k) { return [k, p.label(k)]; }));
  m.innerHTML = items.map(function (it) {
    return '<button type="button" class="menu-item rp" role="menuitemradio" data-' + what + '="' + esc(it[0]) + '" aria-checked="' + (it[0] === cur) + '">' +
      (it[0] ? icon(p.icon(it[0])) : icon("auto-fix")) + "<span>" + esc(it[1]) + "</span></button>";
  }).join("");
  placeMenu(m, btn);
  dlg.appendChild(m);
  typeMenu = m;
  m.addEventListener("click", function (e) {
    const b = e.target.closest("[data-" + what + "]");
    if (!b) return;
    closeTypeMenu();
    const body = {};
    body[what] = b.getAttribute("data-" + what) || null;
    saveOverride(d, body);
  });
}
// The finer kind of a card (its icon): a menu of the kinds of the card's group (GET /api/ha/kinds, read once), those of its family first. Most
// groups have three to six; the smart home group has some sixty, so its menu has a search field that narrows them by name as you type.
var KINDS = null;
var KIND_SEARCH_MIN = 10;         // more kinds than this in the card's group: the menu has a search field
function kindCatalog() {
  if (!KINDS) KINDS = api("/api/ha/kinds").then(function (r) { return (r && r.kinds) || []; }).catch(function (err) { KINDS = null; throw err; });
  return KINDS;
}
var kindList = [];
function kindRow(id) { return id ? kindList.filter(function (k) { return k.id === id; })[0] || null : null; }
function fold(s) { return String(s || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, ""); }
function openKindMenu(btn, d) {
  if (typeMenu) { closeTypeMenu(); return; }
  closePopups();
  let m = null;
  kindCatalog().then(function (all) {
    kindList = all;
    if (S.open !== d.id || typeMenu) return;           // the card was closed, or another menu opened, while the list came
    const fam = familiesOf(d.type) ? d.family : null;
    const mine = all.filter(function (k) { return k.group === d.type; });
    const items = mine.filter(function (k) { return k.family === fam; }).concat(mine.filter(function (k) { return k.family !== fam; }));
    const cur = d.kind_user || "";
    m = document.createElement("div");
    m.className = "menu type-menu kind-menu"; m.setAttribute("role", "menu");
    // the search field only where the list is long (the smart home group: some sixty kinds); the other groups have a handful
    m.innerHTML = (items.length > KIND_SEARCH_MIN ? '<label class="search kind-search">' + icon("magnify", "search-icon") + '<input type="search" autocomplete="off" spellcheck="false" placeholder="' +
      esc(t("js.ha.kind.search")) + '" aria-label="' + esc(t("js.ha.kind.search")) + '"></label>' : "") + '<div class="kind-list">' +
      [["", t("js.ha.type.auto"), "auto-fix"]].concat(items.map(function (k) { return [k.id, t("js.ha.kind." + k.id), I.paths[k.icon] ? k.icon : typeIcon(d.type)]; })).map(function (it) {
        return '<button type="button" class="menu-item rp" role="menuitemradio" data-kind="' + esc(it[0]) + '" data-find="' + esc(fold(it[1] + " " + it[0])) +
          '" aria-checked="' + (it[0] === cur) + '">' + icon(it[2]) + "<span>" + esc(it[1]) + "</span></button>";
      }).join("") + '</div><div class="kind-none" hidden>' + esc(t("js.ha.kind.nomatch")) + "</div>";
    // the row can be low in the card, out of sight: it is brought into view first, and the menu is opened once the scroll is over (a scroll
    // closes the menus); it opens upwards when there is more room above than below
    const box = btn.getBoundingClientRect(), body = btn.closest(".mi-body"), view = body ? body.getBoundingClientRect() : { top: 0, bottom: window.innerHeight };
    if (btn.scrollIntoView && (box.top < Math.max(0, view.top) || box.bottom > Math.min(window.innerHeight, view.bottom))) {
      btn.scrollIntoView({ block: "nearest" });
      setTimeout(function () { if (S.open === d.id && !typeMenu) place(); }, 120);
    } else place();
  }).catch(function () { snack(t("js.ha.toast.error"), { kind: "error" }); });
  function place() {
    placeMenu(m, btn);
    dlg.appendChild(m);
    typeMenu = m;
    const input = m.querySelector("input");
    if (!input) { const sel = m.querySelector('[aria-checked="true"]') || m.querySelector("[data-kind]"); if (sel) sel.focus(); }
    if (input) input.addEventListener("input", function () {
      const words = fold(input.value).split(/\s+/).filter(Boolean);
      let shown = 0;
      Array.prototype.forEach.call(m.querySelectorAll("[data-kind]"), function (b) {
        const hit = !b.dataset.kind ? !words.length : words.every(function (w) { return b.dataset.find.indexOf(w) >= 0; });
        b.hidden = !hit;
        if (hit) shown++;
      });
      m.querySelector(".kind-none").hidden = shown > 0;
    });
    if (input) input.addEventListener("keydown", function (e) {
      if (e.key !== "Enter") return;
      e.preventDefault();
      const only = Array.prototype.filter.call(m.querySelectorAll("[data-kind]"), function (b) { return !b.hidden; });
      if (only.length === 1) only[0].click();          // one kind left: Enter chooses it
    });
    m.addEventListener("click", function (e) {
      const b = e.target.closest("[data-kind]");
      if (!b) return;
      closeTypeMenu();
      saveOverride(d, { kind: b.getAttribute("data-kind") || null });
    });
    if (input) input.focus();
  }
}
// Menu of the three dots in the header of the card: "Customize card" (the edit icons show or hide), "Remove device" and "Ignore device". Same rules as the type menu.
var cardMenu = null;
function closeCardMenu() {
  if (cardMenu) { cardMenu.remove(); cardMenu = null; }
  const b = dlg.querySelector('[data-act="card-menu"]');
  if (b) b.setAttribute("aria-expanded", "false");
}
function openCardMenu(btn) {
  if (cardMenu) { const wasOpen = cardMenu.isConnected; closeCardMenu(); if (wasOpen) return; }      // (a redraw of the card may have removed it already)
  closeTypeMenu();
  closePopups();
  const m = document.createElement("div");
  m.className = "menu type-menu card-menu"; m.setAttribute("role", "menu");
  m.innerHTML = '<button type="button" class="menu-item rp" role="menuitemcheckbox" data-act="edit-toggle" aria-checked="' + !!S.mi.edit + '">' + icon("pencil") +
    "<span>" + esc(t("js.ha.act.edit_toggle")) + '</span><span class="menu-check">' + icon("check") + "</span></button>" +
    '<button type="button" class="menu-item rp" role="menuitem" data-act="ignore">' + icon("eye-off") + "<span>" + esc(t("js.ha.act.ignore")) + "</span></button>" +
    ((S.devices.get(S.open) || {}).passive ? "" : '<button type="button" class="menu-item rp" role="menuitem" data-act="remove">' + icon("delete-outline") + "<span>" + esc(t("js.ha.remove.button")) + "</span></button>");
  const r = btn.getBoundingClientRect();
  m.style.top = Math.round(r.bottom + 4) + "px";
  m.style.right = Math.max(8, Math.round(window.innerWidth - r.right)) + "px";
  m.style.maxHeight = Math.max(160, window.innerHeight - r.bottom - 16) + "px";
  dlg.appendChild(m);
  cardMenu = m;
  btn.setAttribute("aria-expanded", "true");
  m.addEventListener("click", function () { closeCardMenu(); });      // the choice itself is done by the click handler of the card (data-act)
  const first = m.querySelector(".menu-item");
  if (first) first.focus();
}
document.addEventListener("click", function (e) {
  if (cardMenu && !e.target.closest(".card-menu") && !e.target.closest('[data-act="card-menu"]')) closeCardMenu();
});
document.addEventListener("keydown", function (e) { if (e.key === "Escape" && cardMenu) { closeCardMenu(); } });
document.addEventListener("click", function (e) {
  if (typeMenu && !e.target.closest(".type-menu") && !e.target.closest('[data-act="type-menu"], [data-act="family-menu"], [data-act="kind-menu"]')) closeTypeMenu();
});
document.addEventListener("keydown", function (e) { if (e.key === "Escape" && typeMenu) { closeTypeMenu(); } });
window.addEventListener("scroll", function (e) { if (typeMenu && !typeMenu.contains(e.target)) closeTypeMenu(); }, true);
export function renderDeep(d) {
  dlg.innerHTML = '<div class="mi">' + miHeader(null, t("js.ha.deep.title"), true) +
    '<div class="mi-body"><div class="confirm"><span class="confirm-ic info">' + icon("magnify") + "</span><p>" + esc(t("js.ha.deep.one_text", { name: d.name })) + "</p></div>" +
    '<label class="fl-row"><span class="fl-text"><b>' + esc(t("js.ha.deep.skip")) + '</b></span><input type="checkbox" class="fl-sw" id="deep-skip"></label></div>' +
    '<div class="mi-actions"><button type="button" class="btn text rp" data-act="back">' + esc(t("js.ha.cancel")) + "</button>" +
    '<button type="button" class="btn filled rp" data-act="deep-confirm">' + esc(t("js.ha.deep.start")) + "</button></div></div>";
}
// Removing a shared card from Home Assistant takes its entities away there: the automations and dashboards that use them stop working. Asked first.
export function renderUnshare(d) {
  dlg.innerHTML = '<div class="mi">' + miHeader(null, t("js.ha.share.remove_title", { name: d.name }), true) +
    '<div class="mi-body"><div class="confirm"><span class="confirm-ic">' + icon("home-assistant") + "</span><p>" + esc(t("js.ha.share.remove_text")) + "</p></div></div>" +
    '<div class="mi-actions"><button type="button" class="btn text rp" data-act="back">' + esc(t("js.ha.cancel")) + "</button>" +
    '<button type="button" class="btn filled danger rp" data-act="unshare-confirm">' + esc(t("js.ha.share.remove")) + "</button></div></div>";
}
export function renderIgnore(d) {
  // a card shared with Home Assistant leaves it too: its automations must not stop working by surprise
  // a card only Home Assistant sees is only taken off the page (passive_routes): it is added again from Networks seen by Home Assistant
  const text = d.passive ? t("js.ha.ignore.text_passive") : t("js.ha.ignore.text") + (d.ha_share ? " " + t("js.ha.ignore.shared") : "");
  dlg.innerHTML = '<div class="mi">' + miHeader(null, t("js.ha.ignore.title", { name: d.name }), true) +
    '<div class="mi-body"><div class="confirm"><span class="confirm-ic">' + icon("eye-off") + "</span><p>" + esc(text) + "</p></div></div>" +
    '<div class="mi-actions"><button type="button" class="btn text rp" data-act="back">' + esc(t("js.ha.cancel")) + "</button>" +
    '<button type="button" class="btn filled danger rp" data-act="ignore-confirm">' + esc(t("js.ha.act.ignore")) + "</button></div></div>";
}

export function renderRemove(d) {
  dlg.innerHTML = '<div class="mi">' + miHeader(null, t("js.ha.remove.title", { name: d.name }), true) +
    '<div class="mi-body"><div class="confirm"><span class="confirm-ic">' + icon("delete-outline") + "</span><p>" + esc(t("js.ha.remove.text")) + "</p></div>" +
    '<label class="fl-row"><span class="fl-text"><b>' + esc(t("js.ha.remove.forget")) + '</b><span class="field-hint">' + esc(t("js.ha.remove.forget_hint")) + '</span></span><input type="checkbox" class="fl-sw" id="remove-forget"></label></div>' +
    '<div class="mi-actions"><button type="button" class="btn text rp" data-act="back">' + esc(t("js.ha.cancel")) + "</button>" +
    '<button type="button" class="btn filled danger rp" data-act="remove-confirm">' + esc(t("js.ha.remove.confirm")) + "</button></div></div>";
}

function copyText(text) {
  function fallback() {
    // With a modal dialog open the rest of the page is "inert": the support
    // field must be inside the dialog, otherwise it cannot be selected and
    // the copy fails silently (happens on HTTP, where the clipboard API is missing).
    const host = document.querySelector("dialog[open]") || document.body;
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.setAttribute("aria-hidden", "true");
    ta.style.cssText = "position:fixed;top:0;left:0;width:1px;height:1px;opacity:0;font-size:16px";
    host.appendChild(ta);
    ta.focus();
    ta.select();
    try { ta.setSelectionRange(0, text.length); } catch (err) { /* ignore */ }
    let ok = false;
    try { ok = document.execCommand("copy"); } catch (err) { ok = false; }
    host.removeChild(ta);
    return ok;
  }
  if (navigator.clipboard && window.isSecureContext) {
    return navigator.clipboard.writeText(text).then(function () { return true; }, function () { return fallback(); });
  }
  return Promise.resolve(fallback());
}

export function relinkDevice(id, btn) {
  if (btn) btn.disabled = true;
  api("/api/devices/" + encodeURIComponent(id) + "/relink", { method: "POST" }).then(function () {
    snack(t("js.ha.relink.done"), { kind: "success" });
    relinkTaken(id);
    if (btn) btn.remove();
  }).catch(function () {
    snack(t("js.ha.relink.failed"), { kind: "error" });
    if (btn) btn.disabled = false;
  });
}

export function wakeDevice(id) {
  const d = S.devices.get(id);
  if (!d) return;
  api("/api/devices/" + encodeURIComponent(id) + "/wake", { method: "POST" }).then(function () {
    snack(t("js.ha.toast.wake_sent", { name: d.name }), { kind: "success" });
  }).catch(function (err) {
    snack(err.message && err.message.indexOf("HTTP") !== 0 ? err.message : t("js.ha.toast.wake_failed"), { kind: "error" });
  });
}

// Opening an external page (the device's web interface, classic
// dashboard): a link with target="_blank" inside the iframe of the HA mobile app
// may be ignored. It is opened with window.open from a user gesture; if the
// browser blocks it, the address is copied and a notice is shown.
export function openExternal(url) {
  let w = null;
  try { w = window.open(url, "_blank"); } catch (err) { w = null; }
  if (w) { try { w.opener = null; } catch (err) { /* ignore */ } return; }
  function copyFallback() {
    copyText(url).then(function (ok) {
      snack(t("js.ha.toast.open_blocked"), { kind: ok ? "success" : "error", ms: 4500 });
    });
  }
  // In the HA mobile app the iframe cannot open windows: the upper level
  // (the app) is asked to navigate, which opens an external address in the default
  // browser. If the page does not go to the background within a moment, it did not
  // succeed and the fallback is copying the address.
  const inApp = window.top !== window && /home\s?assistant/i.test(navigator.userAgent || "");
  if (!inApp) { copyFallback(); return; }
  let left = false;
  function onHide() { if (document.hidden) left = true; }
  document.addEventListener("visibilitychange", onHide);
  try { window.open(url, "_top"); } catch (err) { /* ignore */ }
  setTimeout(function () {
    document.removeEventListener("visibilitychange", onHide);
    if (!left) copyFallback();
  }, 900);
}
document.addEventListener("click", function (e) {
  const a = e.target.closest ? e.target.closest('a[target="_blank"]') : null;
  if (!a || e.defaultPrevented || e.ctrlKey || e.metaKey || e.shiftKey) return;
  e.preventDefault();
  openExternal(a.href);
});

dlg.addEventListener("click", function (e) {
  const copy = e.target.closest("[data-copy]");
  if (copy) {
    copyText(copy.dataset.copy).then(function (ok) {
      snack(ok ? t("js.ha.toast.mac_copied") : t("js.ha.toast.copy_failed"), { kind: ok ? "success" : "error", ms: 2200 });
    });
    return;
  }
  const range = e.target.closest("[data-range]");
  if (range) {
    S.mi.range = parseInt(range.dataset.range, 10);
    dlg.querySelectorAll("[data-range]").forEach(function (b) { b.setAttribute("aria-pressed", String(b === range)); });
    loadGraph();
    return;
  }
  const mode = e.target.closest("[data-mode]");
  if (mode) {
    dlg.querySelectorAll("[data-mode]").forEach(function (b) {
      b.setAttribute("aria-checked", String(b === mode));
      b.setAttribute("aria-pressed", String(b === mode));
    });
    return;
  }
  const qday = e.target.closest("[data-qday]");
  if (qday) { const on = !qday.classList.contains("on"); qday.classList.toggle("on", on); qday.setAttribute("aria-pressed", String(on)); return; }
  const act = e.target.closest("[data-act]");
  if (!act) return;
  const d = S.devices.get(S.open);
  switch (act.dataset.act) {
    case "close": closeMore(); break;
    case "back": S.mi.view = "main"; renderMore(); break;
    case "edit-toggle":
      S.mi.edit = !S.mi.edit;
      dlg.classList.toggle("edit-on", S.mi.edit);
      break;
    case "card-menu": openCardMenu(act); break;
    case "rename": S.mi.view = "rename"; renderMore(); break;
    case "brand-edit": S.mi.view = "brand"; renderMore(); break;
    case "focus": S.mi.view = "focus"; renderMore(); break;
    case "note": S.mi.view = "note"; renderMore(); break;
    case "web": S.mi.view = "web"; renderMore(); break;
    case "web-off": if (d) saveOverride(d, { web_url: null }).then(function () { S.mi.view = "main"; renderMore(); }); break;
    case "note-off": if (d) saveOverride(d, { note: null }).then(function () { S.mi.view = "main"; renderMore(); }); break;
    case "focus-off": if (d) saveOverride(d, { focus: false }).then(function () { S.mi.view = "main"; renderMore(); snack(t("js.ha.focus.removed"), { kind: "success" }); }); break;
    case "type-menu": if (d) openTypeMenu(act, d, "type"); break;
    case "family-menu": if (d) openTypeMenu(act, d, "family"); break;
    case "kind-menu": if (d) openKindMenu(act, d); break;
    case "ignore": S.mi.view = "ignore"; renderMore(); break;
    case "remove": S.mi.view = "remove"; renderMore(); break;
    case "deep":
      if (d && deepOneBusy(d.id)) break;
      // Once the search has started, return to the dashboard: progress is visible on the card.
      if (d && skipDeepConfirm()) { runDeep([d.id]); closeMore(); break; }
      S.mi.view = "deep"; renderMore(); break;
    case "deep-confirm":
      if (d) {
        var skip = $("deep-skip");
        if (skip && skip.checked) { try { localStorage.setItem(SKIP_DEEP_KEY, "1"); } catch (err) { /* ignore */ } }
        runDeep([d.id]);
      }
      S.mi.view = "main"; closeMore(); break;
    case "wake": if (d) wakeDevice(d.id); break;
    case "relink": if (d) relinkDevice(d.id, act); break;
    case "rename-auto": if (d) renameAuto(d, act); break;
    case "notouch": if (d) { const off = !d.no_touch; saveOverride(d, { no_touch: off }, true).then(function (saved) { if (saved) snack(t(off ? "js.ha.notouch.added" : "js.ha.notouch.removed"), { kind: "success" }); }); } break;
    case "watch":       // the bell of a watched card opens its quiet time (1.3: pause, fixed hours, stop watching); off, it turns it on
      if (d && d.watch) { S.mi.view = "quiet"; renderMore(); break; }
      if (d) saveOverride(d, { watch: true }, true).then(function (saved) { if (saved) watchSaid(true); });
      break;
    case "watch-off": if (d) saveOverride(d, { watch: false }, true).then(function (saved) { S.mi.view = "main"; renderMore(); if (saved) watchSaid(false); }); break;
    case "quiet-for": if (d) { const p = pauseOf(act.dataset.v); saveQuiet(d, p.body, p.local); } break;
    case "quiet-hours":
      if (d) { const h = readHours(); if (h) saveQuiet(d, { quiet_hours: h }, { quiet_hours: h }); else snack(t("js.ha.quiet.bad"), { kind: "warning" }); }
      break;
    case "quiet-hours-off": if (d) saveQuiet(d, { quiet_hours: null }, { quiet_hours: null }); break;
    case "share":
      if (d && d.ha_share) { S.mi.view = "unshare"; renderMore(); break; }
      if (d) saveOverride(d, { ha_share: true }, true).then(function (saved) { if (saved) snack(t("js.ha.share.added"), { kind: "success" }); });
      break;
    case "unshare-confirm":
      S.mi.view = "main";
      renderMore();                // the confirmation goes at once: a second tap while saving finds no button to save again
      if (d) saveOverride(d, { ha_share: false }, true).then(function (saved) { renderMore(); if (saved) snack(t("js.ha.share.removed"), { kind: "success" }); });
      break;
    case "ignore-confirm": if (d) ignoreDevice(d, act); break;
    case "remove-confirm": if (d) removeDevice(d, act); break;
  }
});
// The quiet time saved: the card shows it at once (the server sends the card again later), the view is drawn again.
function saveQuiet(d, body, local) {
  api("/api/devices/" + encodeURIComponent(d.id) + "/override", { method: "POST", json: body }).then(function () {
    Object.keys(local).forEach(function (k) { if (local[k] === null) delete d[k]; else d[k] = local[k]; });
    S.dirty.layout = true;
    renderMore();
    snack(t("js.ha.quiet.saved"), { kind: "success" });
  }, function () { snack(t("js.ha.toast.error"), { kind: "error" }); });
}
// The bell on: it promises an alert only when someone gets the alerts (a recipient in Alerts, or the events on); after the install nobody
// does, and the notice says where to choose (19/11 review). If the settings cannot be read, the usual notice.
function watchSaid(watch) {
  if (!watch) { snack(t("js.ha.watch.removed"), { kind: "success" }); return; }
  api("/api/sentinel").then(function (c) { return !(c && (c.ha_events || (c.notify_order || []).length)); }, function () { return false; })
    .then(function (nobody) { snack(t(nobody ? "js.ha.watch.added_nobody" : "js.ha.watch.added"), { kind: nobody ? "warning" : "success" }); });
}
dlg.addEventListener("submit", function (e) {
  e.preventDefault();
  const d = S.devices.get(S.open);
  if (!d) return;
  if (e.target.id === "focus-form") {
    var flagged = 0;
    S.devices.forEach(function (x) { if (x.focus && x.id !== d.id) flagged++; });
    if (flagged >= 5) { snack(t("js.ha.focus.too_many"), { kind: "warning" }); return; }
    var submitF = e.target.querySelector('[type="submit"]');
    if (submitF) submitF.disabled = true;
    saveOverride(d, { focus: true, focus_note: $("fc-note").value.trim() || null }).then(function () { S.mi.view = "main"; renderMore(); snack(t("js.ha.focus.saved"), { kind: "success" }); });
    return;
  }
  if (e.target.id === "web-form") {
    var url = $("wu-url").value.trim(), err = e.target.querySelector(".field-error");
    if (url && !WEB_URL_RE.test(url)) { if (err) err.hidden = false; return; }
    var submitW = e.target.querySelector('[type="submit"]');
    if (submitW) submitW.disabled = true;
    saveOverride(d, { web_url: url || null }).then(function () { S.mi.view = "main"; renderMore(); });
    return;
  }
  if (e.target.id === "note-form") {
    var submitN = e.target.querySelector('[type="submit"]');
    if (submitN) submitN.disabled = true;
    saveOverride(d, { note: $("nt-note").value.trim() || null }).then(function () { S.mi.view = "main"; renderMore(); });
    return;
  }
  if (e.target.id === "brand-form") {
    var submitB = e.target.querySelector('[type="submit"]');
    if (submitB) submitB.disabled = true;
    saveOverride(d, { brand: $("br-name").value.trim() || null }).then(function () { S.mi.view = "main"; renderMore(); });
    return;
  }
  const name = $("rn-name").value.trim();
  if (!name) return;
  const selected = dlg.querySelector('[data-mode][aria-checked="true"]');
  const m = selected ? selected.dataset.mode : "auto";
  const body = { name: name };
  if (m === "yes") body.mobile = true;
  else if (m === "no") body.mobile = false; // "auto": missing field = the heuristic decides again
  const submit = e.target.querySelector('[type="submit"]');
  if (submit) submit.disabled = true;
  api("/api/devices/" + encodeURIComponent(d.id) + "/rename", { method: "POST", json: body }).then(function () {

    S.mi.view = "main";
    renderMore();
  }).catch(function (err) {
    if (submit) submit.disabled = false;
    snack(err.message && err.message.indexOf("HTTP") !== 0 ? err.message : t("js.ha.toast.save_failed"), { kind: "error" });
  });
});
// The address saved as the name gives the card back to the automatic names (devices_config.update_device); the mobile choice stays.
function renameAuto(d, btn) {
  btn.disabled = true;
  const body = { name: d.ip };
  if (d.mobile_mode === "yes") body.mobile = true;
  else if (d.mobile_mode === "no") body.mobile = false;
  api("/api/devices/" + encodeURIComponent(d.id) + "/rename", { method: "POST", json: body }).then(function () {
    snack(t("js.ha.rename.auto_done"), { kind: "success" });
    S.mi.view = "main";
    renderMore();
  }).catch(function (err) {
    btn.disabled = false;
    snack(err.message && err.message.indexOf("HTTP") !== 0 ? err.message : t("js.ha.toast.save_failed"), { kind: "error" });
  });
}
function ignoreDevice(d, btn) {
  btn.disabled = true;
  api("/api/devices/" + encodeURIComponent(d.id) + "?ignore=true", { method: "DELETE" }).then(function () {

    closeMore();
  }).catch(function () {
    btn.disabled = false;
    snack(t("js.ha.toast.ignore_failed"), { kind: "error" });
  });
}
function removeDevice(d, btn) {
  const box = $("remove-forget"), forget = !!(box && box.checked);
  btn.disabled = true;
  api("/api/devices/" + encodeURIComponent(d.id) + "?forget=" + forget, { method: "DELETE" }).then(function () {
    closeMore();
  }).catch(function () {
    btn.disabled = false;
    snack(t("js.ha.remove.failed"), { kind: "error" });
  });
}

