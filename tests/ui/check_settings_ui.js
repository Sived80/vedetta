// SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
// Settings (1.1.1, issue #83, second layout asked by the user on 29/11): the ⋮ menu has a title («Settings»), the language right under it,
// a «General» entry and the actions; theme, view, the MAC on the cards, the speed with its line, the sleeping phones, the order of the groups
// and the networks Home Assistant sees live in the «General settings» window, built like the others (the X first in its head, then the title,
// a Close button at the foot), in three sections with the same heading in capitals (Appearance, Checks, Organise). Every change applies at
// once, as it did in the menu, and the window stays open.
// The popup menus are not inside the side column any more (WebKit cut the menu at its edge, #83) and the menu is never taller than the part
// of the window that can be seen (visualViewport).
// Needs jsdom (see check_evidence_ui.js).   from the vedetta/ folder:  node ../tests/ui/check_settings_ui.js [it|en]
const fs = require("fs");
const os = require("os");
const path = require("path");
const { spawnSync } = require("child_process");

let JSDOM, VirtualConsole;
try {
  ({ JSDOM, VirtualConsole } = require("jsdom"));
} catch (e) {
  console.log("SKIP: jsdom is not installed (run `npm install` in tests/ui to enable this check)");
  process.exit(0);
}

const lang = process.argv[2] || "it";
const out = fs.mkdtempSync(path.join(os.tmpdir(), "vedetta-ui-"));
const built = spawnSync(process.env.PYTHON || "python", [path.join(__dirname, "build_page.py"), out, lang], { cwd: path.join(__dirname, "..", "..", "vedetta"), encoding: "utf8" });
if (built.status !== 0) { console.log("build_page.py failed:\n" + built.stdout + built.stderr); process.exit(1); }
const html = fs.readFileSync(path.join(out, "page.html"), "utf8");
const data = JSON.parse(fs.readFileSync(path.join(out, "data.json"), "utf8"));
const SERVER = { alerts: true, poll_interval: 30, miss_limit: 3, phone_hold_ha: true, tile_mac: false };
const VISIBLE = 500;                    // the part of the window that can be seen (an on-screen keyboard, a short app window)

const posted = [];
const errors = [];
const vc = new VirtualConsole();
vc.on("jsdomError", (e) => errors.push("jsdomError: " + ((e.detail && e.detail.stack) || e.message)));
vc.on("error", (e) => errors.push("console.error: " + e));
const dom = new JSDOM(html, {
  runScripts: "dangerously", pretendToBeVisual: true, virtualConsole: vc, url: "http://localhost/ha?lang=" + lang,
  beforeParse(win) {
    win.HTMLDialogElement.prototype.showModal = function () { this.setAttribute("open", ""); };
    win.HTMLDialogElement.prototype.close = function () { this.removeAttribute("open"); };
    win.matchMedia = () => ({ matches: false, addListener() {}, addEventListener() {} });
    win.HTMLElement.prototype.scrollIntoView = function () {};
    Object.defineProperty(win, "visualViewport", { value: { height: VISIBLE, width: 1024, offsetTop: 0, addEventListener() {} }, configurable: true });
    win.fetch = (url, opts) => {
      const post = opts && opts.method === "POST" && url.startsWith("/api/settings");
      if (post) { posted.push(JSON.parse(opts.body)); Object.assign(SERVER, JSON.parse(opts.body)); }
      const ok = (b) => Promise.resolve({ ok: true, status: 200, headers: { get: () => null }, blob: () => Promise.resolve(new win.Blob([""])), json: () => Promise.resolve(b), text: () => Promise.resolve(JSON.stringify(b)) });
      let b = {};
      if (url.startsWith("/api/settings")) b = Object.assign({}, SERVER);
      else if (url.startsWith("/api/ha/devices") && !url.includes("/debug")) b = data.devices;
      else if (url.startsWith("/api/ha/summary")) b = data.summary;
      else if (url.startsWith("/api/ha/logbook")) b = data.logbook;
      else if (url.startsWith("/api/ha/history?")) b = data.history_all;
      return ok(b);
    };
    win.EventSource = class { constructor() { setTimeout(() => this.onopen && this.onopen(), 5); } addEventListener() {} close() {} };
    win.requestAnimationFrame = (f) => setTimeout(() => f(win.performance.now()), 0);
  },
});
const win = dom.window, doc = win.document;
const q = (s) => doc.querySelector(s);
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
let failed = 0;
function check(cond, msg) { if (cond) console.log("ok:", msg); else { failed++; console.log("FAILED:", msg); } }
const CONTROLS = ["[data-theme]", "[data-view]", "[data-speed]", "[data-hold]", "[data-tilemac]", "[data-grouporder]", "[data-nets]"];
const LABEL = (k) => (win.VEDETTA_I18N || {})[k];

(async () => {
  await wait(800);
  const menu = q("#menu");
  q("#btn-menu").click();
  await wait(100);
  const first = menu.firstElementChild, title = menu.querySelector(".menu-title");
  check(!!title && first === title && title.tagName !== "BUTTON" && title.textContent.trim().length > 0, "il menu comincia con il suo titolo (non un pulsante): " + (title && title.textContent));
  const lb = menu.querySelector("#lang-btn");
  check(!!lb && title && title.nextElementSibling && title.nextElementSibling.contains(lb), "subito sotto il titolo c'e' la lingua, che si trova al volo");
  check(!menu.hidden && !!menu.querySelector("[data-settings]") && menu.querySelector("[data-settings]").textContent.trim() !== title.textContent.trim(),
    "il menu ha la voce «Generali» (diversa dal titolo)");
  const left = CONTROLS.filter((s) => menu.querySelector(s));
  check(left.length === 0, "tema, vista, MAC, reattivita', telefoni, ordine e reti viste da HA non sono nel menu: " + left.join(" "));
  lb.click();
  await wait(50);
  check(!!q(".sel-list") && !menu.hidden, "la lingua apre la sua lista e il menu resta aperto");
  if (q(".sel-list")) q(".sel-list").dispatchEvent(new win.KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
  await wait(30);
  check(!!menu.querySelector("[data-flows]") && !!menu.querySelector("[data-alerts]") && !!menu.querySelector("[data-netpanel]") && !!menu.querySelector("[data-export]"),
    "le azioni restano nel menu (metodi di ricerca, avvisi, reti, esporta)");
  const inSide = ["#menu", "#pause-menu", "#deep-menu", "#log-menu"].filter((s) => q(s) && q(s).closest(".col-side"));
  check(inSide.length === 0, "nessun menu a comparsa sta dentro la colonna laterale (WebKit lo tagliava al suo bordo, #83): " + inSide.join(" "));
  const top = parseInt(menu.style.top, 10), maxH = parseInt(menu.style.maxHeight, 10);
  check(maxH > 0 && top + maxH <= VISIBLE, "il menu non e' piu' alto della parte di finestra che si vede: top " + top + " + " + maxH + " <= " + VISIBLE);

  const entry = menu.querySelector("[data-settings]");
  if (!entry) { console.log("FAILED: " + failed); process.exit(1); }
  entry.click();
  await wait(150);
  const dlg = q("#settingsdlg");
  check(menu.hidden && !!dlg && dlg.hasAttribute("open"), "la voce chiude il menu e apre la finestra");
  if (!dlg || !dlg.hasAttribute("open")) { console.log("FAILED: " + failed); process.exit(1); }
  const head = dlg.querySelector(".mi-header"), x = head && head.firstElementChild;
  check(!!x && x.tagName === "BUTTON" && !!x.querySelector("svg") && !!x.getAttribute("aria-label") && !!head.querySelector("h2"), "in alto a sinistra la X, poi il titolo (come le altre finestre)");
  check(!!head.querySelector("h2") && head.querySelector("h2").textContent.trim() !== title.textContent.trim() && head.querySelector("h2").textContent.trim().length > 0,
    "il titolo della finestra e' «Impostazioni generali»: " + (head.querySelector("h2") && head.querySelector("h2").textContent));
  const missing = CONTROLS.filter((s) => !dlg.querySelector(s));
  check(missing.length === 0, "nella finestra ci sono tema, vista, MAC, reattivita', telefoni, ordine dei gruppi e reti viste da HA: mancano " + missing.join(" "));
  check(!dlg.querySelector("#lang-btn"), "la lingua non e' nella finestra (sta nel menu)");
  const secs = Array.from(dlg.querySelectorAll(".set-sec"));
  const heads = secs.map((s) => s.querySelector(".set-head"));
  check(secs.length === 3 && heads.every((h) => h && h.tagName === "H3" && h.className === "set-head" && h.textContent.trim()), "tre sezioni, ognuna con il suo titolo nello stesso stile (.set-head, in maiuscolo dal CSS)");
  const has = (i, sels) => secs[i] && sels.every((s) => secs[i].querySelector(s));
  check(has(0, ["[data-theme]", "[data-view]", "[data-tilemac]"]) && has(1, ["[data-speed]", "[data-hold]"]) && has(2, ["[data-grouporder]", "[data-nets]"]),
    "Aspetto: tema, vista, MAC · Controlli: reattivita', telefoni · Organizza: ordine dei gruppi, reti viste da HA");
  const caps = dlg.querySelectorAll(".set-body .menu-label, .set-body .set-head");
  check(caps.length === 3 && !dlg.querySelector(".set-body .menu-label") && dlg.querySelectorAll(".set-body .set-group .set-lbl").length === 3,
    "solo i tre titoli delle sezioni sono in maiuscolo: tema, vista e reattivita' hanno un'etichetta normale (.set-lbl), come i nomi degli interruttori");
  check(dlg.querySelectorAll("[data-theme]").length === 3 && dlg.querySelectorAll("[data-view]").length === 2 && dlg.querySelectorAll("[data-speed]").length === 3,
    "tre temi, due viste, tre velocita'");
  check(!!dlg.querySelector(".mi-actions .btn.filled"), "in fondo il pulsante «Chiudi»");

  dlg.querySelector('[data-theme="dark"]').click();
  await wait(50);
  check(doc.documentElement.getAttribute("data-theme") === "dark" && win.localStorage.getItem("vedetta-ha-theme") === "dark" && dlg.hasAttribute("open"),
    "il tema si applica subito, si ricorda e la finestra resta aperta");
  check(dlg.querySelector('[data-theme="dark"]').getAttribute("aria-pressed") === "true", "e il tasto scelto e' acceso");
  dlg.querySelector('[data-view="list"]').click();
  await wait(50);
  check(doc.documentElement.getAttribute("data-view") === "list" && dlg.hasAttribute("open"), "la vista elenco si applica subito, la finestra resta aperta");
  dlg.querySelector('[data-view="tiles"]').click();
  await wait(50);
  dlg.querySelector("[data-tilemac]").click();
  await wait(80);
  check(posted.some((p) => p.tile_mac === true) && dlg.querySelector("[data-tilemac]").getAttribute("aria-checked") === "true" && dlg.hasAttribute("open"),
    "il MAC sulle card si accende, va al server e la finestra resta aperta");
  dlg.querySelector('[data-speed="fast"]').click();
  await wait(80);
  check(posted.some((p) => p.poll_interval === 10 && p.miss_limit === 2) && /20 s/.test(dlg.querySelector(".menu-hint").textContent) && dlg.hasAttribute("open"),
    "la reattivita' va al server, la riga sotto dice il nuovo tempo, la finestra resta aperta");
  dlg.querySelector("[data-hold]").click();
  await wait(80);
  check(posted.some((p) => p.phone_hold_ha === false) && dlg.hasAttribute("open"), "i telefoni a riposo si spengono e la finestra resta aperta");

  dlg.querySelector(".mi-header button").click();
  await wait(50);
  check(!dlg.hasAttribute("open"), "la X chiude la finestra");
  q("#btn-menu").click();
  await wait(80);
  q("#menu [data-settings]").click();
  await wait(100);
  dlg.querySelector("[data-grouporder]").click();
  await wait(150);
  check(!dlg.hasAttribute("open") && q("#orderdlg").hasAttribute("open"), "«Ordine dei gruppi» chiude le impostazioni e apre la sua finestra");
  q("#orderdlg").removeAttribute("open");
  q("#btn-menu").click();
  await wait(80);
  q("#menu [data-settings]").click();
  await wait(100);
  dlg.querySelector("[data-nets]").click();
  await wait(150);
  check(!dlg.hasAttribute("open") && !!q("#card-nets") && !q("#card-nets").hidden, "«Reti viste da Home Assistant» chiude le impostazioni e apre il suo riquadro");
  check(errors.length === 0, "nessun errore nella pagina: " + errors.join(" | "));
  console.log(failed ? "FAILED: " + failed : "ALL OK");
  process.exit(failed ? 1 : 0);
})();
