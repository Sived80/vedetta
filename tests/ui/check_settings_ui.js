// SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
// Settings in one window (1.1.1, issue #83): the ⋮ menu keeps the actions and one «Settings» entry; language, theme, view, the MAC on the
// cards, the speed with its line, the sleeping phones and the order of the groups live in a window built like the others (the X first in
// its head, then the title, a Close button at the foot). Every change applies at once, as it did in the menu, and the window stays open.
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
const CONTROLS = ["[data-theme]", "[data-view]", "[data-speed]", "[data-hold]", "[data-tilemac]", "#lang-btn", "[data-grouporder]"];

(async () => {
  await wait(800);
  const menu = q("#menu");
  q("#btn-menu").click();
  await wait(100);
  check(!menu.hidden && !!menu.querySelector("[data-settings]"), "il menu ha la voce «Impostazioni»");
  const left = CONTROLS.filter((s) => menu.querySelector(s));
  check(left.length === 0, "lingua, tema, vista, MAC, reattivita', telefoni e ordine non sono piu' nel menu: " + left.join(" "));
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
  check(menu.hidden && !!dlg && dlg.hasAttribute("open"), "la voce chiude il menu e apre la finestra «Impostazioni»");
  if (!dlg || !dlg.hasAttribute("open")) { console.log("FAILED: " + failed); process.exit(1); }
  const head = dlg.querySelector(".mi-header"), x = head && head.firstElementChild;
  check(!!x && x.tagName === "BUTTON" && !!x.querySelector("svg") && !!x.getAttribute("aria-label") && !!head.querySelector("h2"), "in alto a sinistra la X, poi il titolo (come le altre finestre)");
  const missing = CONTROLS.filter((s) => !dlg.querySelector(s));
  check(missing.length === 0, "nella finestra ci sono lingua, tema, vista, MAC, reattivita', telefoni e ordine dei gruppi: mancano " + missing.join(" "));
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

  dlg.querySelector("#lang-btn").click();
  await wait(50);
  const list = q(".sel-list");
  check(!!list && dlg.contains(list), "la lista delle lingue si apre dentro la finestra (sopra di essa, non sotto)");
  if (list) list.dispatchEvent(new win.KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
  await wait(30);
  check(!q(".sel-list") && dlg.hasAttribute("open"), "Esc chiude la lista, la finestra resta aperta");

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
  check(errors.length === 0, "nessun errore nella pagina: " + errors.join(" | "));
  console.log(failed ? "FAILED: " + failed : "ALL OK");
  process.exit(failed ? 1 : 0);
})();
