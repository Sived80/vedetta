// SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
// The focus in the pop-up menus of the page (app menu, pause, deep search, levels of the Log): opened from the keyboard, the focus goes to
// the first choice; Esc closes the menu and gives the focus back to its button; the arrows move among the choices (Down, Up, Home, End,
// round at the ends). In the Live view of the Flows a row that has the focus keeps it when new exchanges arrive (the list is redrawn every second).
// Needs jsdom (see check_evidence_ui.js).   from the vedetta/ folder:  node ../tests/ui/check_menu_focus_ui.js [it|en]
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
const DEVS = data.devices.devices.filter((d) => d.ip);
let nextId = 1;
function ev() { const now = Date.now() / 1000; const i = nextId++; return { id: i, ts: now - 3, end: now - 2.9, kind: "ping", proto: "icmp", ip: DEVS[i % DEVS.length].ip, dir: "pair", ms: 2 + i, result: "answered", label: "" }; }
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
    win.fetch = (url) => {
      const ok = (b) => Promise.resolve({ ok: true, status: 200, headers: { get: () => null }, blob: () => Promise.resolve(new win.Blob([""])), json: () => Promise.resolve(b), text: () => Promise.resolve(JSON.stringify(b)) });
      let b = {};
      if (url.startsWith("/api/settings")) b = { studio: true, miss_limit: 3 };
      else if (url.startsWith("/api/studio/events")) b = { on: true, now: Date.now() / 1000, events: /after=0(&|$)/.test(url) ? [ev(), ev(), ev()] : [ev()] };
      else if (url.startsWith("/api/networks")) b = { main: { id: "main", cidr: "0.0.0.0/0", name: "LAN" }, networks: [] };
      else if (url.startsWith("/api/ha/devices")) b = data.devices;
      else if (url.startsWith("/api/ha/summary")) b = data.summary;
      else if (url.startsWith("/api/ha/logbook")) b = data.logbook;
      else if (url.startsWith("/api/ha/history?")) b = data.history_all;
      return ok(b);
    };
    win.EventSource = class { constructor() { setTimeout(() => this.onopen && this.onopen(), 5); } addEventListener() {} close() {} };
    win.requestAnimationFrame = (f) => setTimeout(() => f(win.performance.now()), 16);
  },
});
const win = dom.window, doc = win.document;
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
let failed = 0;
function check(cond, msg) { if (cond) console.log("ok:", msg); else { failed++; console.log("FAILED:", msg); } }
const key = (k, el) => (el || doc.activeElement || doc.body).dispatchEvent(new win.KeyboardEvent("keydown", { key: k, bubbles: true, cancelable: true }));
const act = () => doc.activeElement;

(async () => {
  await wait(900);
  // ---- the levels of the Log
  doc.querySelector("#log-toggle").click();
  await wait(200);
  const lvlBtn = doc.getElementById("log-level-btn");
  lvlBtn.focus();
  lvlBtn.click();
  await wait(80);
  const logMenu = doc.getElementById("log-menu");
  check(!logMenu.hidden && logMenu.contains(act()), "levels of the Log: the focus goes into the menu (" + (act() && act().outerHTML.slice(0, 60)) + ")");
  key("Escape");
  await wait(40);
  check(logMenu.hidden && act() === lvlBtn, "Esc closes it and gives the focus back to its button");
  // ---- the deep search
  const deepBtn = doc.getElementById("btn-deepmenu");
  if (deepBtn) {
    deepBtn.focus();
    deepBtn.click();
    await wait(80);
    const deepMenu = doc.getElementById("deep-menu");
    check(!deepMenu.hidden && deepMenu.contains(act()), "deep search: the focus goes into the menu");
    key("Escape");
    await wait(40);
    check(deepMenu.hidden && act() === deepBtn, "Esc closes it and gives the focus back to its button");
  } else check(false, "the button of the deep search");
  // ---- the arrows in the app menu
  const menuBtn = doc.getElementById("btn-menu"), menu = doc.getElementById("menu");
  menuBtn.focus();
  menuBtn.click();
  await wait(80);
  const items = Array.from(menu.querySelectorAll(".menu-item")).filter((x) => !x.disabled && !x.hidden);
  check(items.length > 2 && act() === items[0], "app menu: the focus on the first choice");
  key("ArrowDown");
  check(act() === items[1], "Down: the next choice");
  key("ArrowUp");
  check(act() === items[0], "Up: back to the first");
  key("ArrowUp");
  check(act() === items[items.length - 1], "Up on the first: round to the last");
  key("Home");
  check(act() === items[0], "Home: the first");
  key("End");
  check(act() === items[items.length - 1], "End: the last");
  key("Escape");
  await wait(40);
  check(menu.hidden && act() === menuBtn, "Esc closes it and gives the focus back to its button");
  // ---- Live of the Flows: the focused row keeps the focus while the list grows
  doc.dispatchEvent(new win.CustomEvent("vedetta:engine-room", { detail: { tab: "live" } }));
  await wait(600);
  const row = doc.querySelector("#st-body .st-ev[data-st-dev]");
  if (row) {
    const id = row.dataset.stEv;
    row.focus();
    await wait(2300);
    check(!!act() && act().classList.contains("st-ev") && act().dataset.stEv === id && doc.querySelectorAll("#st-body .st-ev").length > 3,
      "Live: new rows arrived and the focused row still has the focus (" + id + " -> " + (act() && act().dataset.stEv) + ")");
  } else check(false, "a row of Live");
  check(errors.length === 0, "no error in the page" + (errors.length ? ": " + errors.join(" | ").slice(0, 300) : ""));
  fs.rmSync(out, { recursive: true, force: true });
  console.log(failed ? "FAILED: " + failed : "ALL OK");
  process.exit(failed ? 1 : 0);
})();
