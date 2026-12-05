// SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
// The Engine room takes the place of the Log on the home page (decision of 05/12): with the setting "studio" on, the card is titled Engine room (beta)
// and, open, has three tabs: Live (the log itself: search, levels, days) and Radar and Flow, which open the window of the Engine room on that tab.
// At the Detailed level the log also lists the live work of Vedetta (the events of the Engine room, the questions it asks), in time order;
// at the lower levels it does not. The window's Live tab lists the same log. With the setting off the card is the Log of before.
// Needs jsdom (see check_evidence_ui.js).   from the vedetta/ folder:  node ../tests/ui/check_engine_room_home_ui.js [it|en]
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
const SERVER = { alerts: true, poll_interval: 30, miss_limit: 3, phone_hold_ha: true, tile_mac: false, studio: false };
// Invented events, made when the Studio first asks for them, at the pace of the live view (it runs 3 s behind the clock).
function events() {
  const now = Date.now() / 1000;
  return [
    { id: 1, ts: now - 3.0, end: now - 2.0, kind: "ping", proto: "icmp", ip: DEVS[1].ip, dir: "pair", ms: null, result: "timeout", label: "" },
    { id: 2, ts: now - 3.3, end: now - 3.2, kind: "ping", proto: "icmp", ip: DEVS[0].ip, dir: "pair", ms: 3.2, result: "answered", label: "" },
    { id: 3, ts: now - 3.3, end: now + 1.5, kind: "internet", proto: "dns", ip: "198.51.100.53", dir: "pair", ms: 4800, result: "answered", label: "" },
  ];
}

function page(studioOn) {
  const SRV = Object.assign({}, SERVER, { studio: studioOn });
  const now = Date.now() / 1000;
  const LOG = { events: [
    { id: 11, device_id: DEVS[0].id, name: "Tv sala", ip: DEVS[0].ip, type: "media", dev_icon: null, known: true, online: false, ts: now - 600, message: IT ? "è offline" : "is offline" },
    { id: "j7", kind: "event", level: "normal", ts: now - 1200, icon: "plus-circle", message: IT ? "Aggiunto: Stampante" : "Added: Printer" },
  ] };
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
      win.fetch = (url, opts) => {
        const ok = (b) => Promise.resolve({ ok: true, status: 200, headers: { get: () => null }, blob: () => Promise.resolve(new win.Blob([""])), json: () => Promise.resolve(b), text: () => Promise.resolve(JSON.stringify(b)) });
        let b = {};
        if (url.startsWith("/api/settings")) b = Object.assign({}, SRV);
        else if (url.startsWith("/api/studio/events")) b = { on: studioOn, now: Date.now() / 1000, events: /after=0(&|$)/.test(url) ? events() : [] };
        else if (url.startsWith("/api/networks")) b = { main: { id: "main", cidr: "0.0.0.0/0", name: "LAN" }, networks: [] };
        else if (url.startsWith("/api/ha/devices")) b = data.devices;
        else if (url.startsWith("/api/ha/summary")) b = data.summary;
        else if (url.startsWith("/api/ha/logbook")) b = LOG;
        else if (url.startsWith("/api/ha/history?")) b = data.history_all;
        return ok(b);
      };
      win.EventSource = class { constructor() { setTimeout(() => this.onopen && this.onopen(), 5); } addEventListener() {} close() {} };
      win.requestAnimationFrame = (f) => setTimeout(() => f(win.performance.now()), 16);
    },
  });
  return { dom, doc: dom.window.document, errors };
}
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const IT = lang === "it";
let failed = 0;
function check(cond, msg) { if (cond) console.log("ok:", msg); else { failed++; console.log("FAILED:", msg); } }
const text = (el) => (el ? el.textContent.replace(/\s+/g, " ").trim() : "");

(async () => {
  // --- the setting on: the Engine room in place of the Log
  let { doc, errors } = page(true);
  await wait(900);
  const card = () => doc.getElementById("card-log");
  check(/Sala macchine|Engine room/.test(text(card().querySelector(".ch-title"))) && /beta/i.test(text(card().querySelector(".ch-title"))), "the card is the Engine room (beta): " + text(card().querySelector(".ch-title")));
  doc.getElementById("log-toggle").click();
  await wait(300);
  const tabs = Array.from(card().querySelectorAll("[data-er-tab]")).map((b) => b.dataset.erTab);
  check(JSON.stringify(tabs) === JSON.stringify(["live", "radar", "flow"]), "open, three tabs: Live, Radar, Flow (" + tabs.join(",") + ")");
  check(card().querySelector('[data-er-tab="live"]').getAttribute("aria-pressed") === "true", "Live is the tab shown in the card");
  check(!!doc.getElementById("log-q") && !!doc.getElementById("log-level-btn"), "Live is the log: its search and its levels");
  check(/Tv sala/.test(text(doc.getElementById("log-rows"))), "the log events are there");
  check(!card().querySelector(".log-row.work"), "at the Normal level no live work of Vedetta");
  doc.getElementById("log-level-btn").click();
  await wait(100);
  doc.querySelector('#log-menu [data-loglevel="detail"]').click();
  await wait(600);
  const work = Array.from(card().querySelectorAll(".log-row.work"));
  check(work.length >= 2, "at the Detailed level the questions Vedetta asks are in the log too (" + work.length + ")");
  const rows = Array.from(card().querySelectorAll("#log-rows .log-row"));
  const times = rows.map((r) => Number((r.querySelector("[data-ts]") || {}).dataset ? r.querySelector("[data-ts]").dataset.ts : 0));
  check(times.every((v, i) => i === 0 || times[i - 1] >= v), "in time order, the newest first");
  card().querySelector('[data-er-tab="radar"]').click();
  await wait(500);
  const dlg = doc.getElementById("studiodlg");
  check(dlg.hasAttribute("open"), "Radar opens the window of the Engine room");
  check(dlg.querySelector('[data-st-tab="radar"]').getAttribute("aria-pressed") === "true", "on the Radar tab");
  dlg.querySelector('[data-st-tab="live"]').click();
  await wait(500);
  check(/Tv sala/.test(text(doc.getElementById("st-body"))), "the window's Live tab is the same log");
  check(errors.length === 0, "no errors in the page" + (errors.length ? ": " + errors.join(" | ").slice(0, 400) : ""));

  // --- the setting off: the Log of before
  ({ doc, errors } = page(false));
  await wait(900);
  check(/^(Registro|Log|Logbook)$/.test(text(doc.getElementById("card-log").querySelector(".ch-title"))), "off: the card is the Log (" + text(doc.getElementById("card-log").querySelector(".ch-title")) + ")");
  doc.getElementById("log-toggle").click();
  await wait(300);
  check(!doc.getElementById("card-log").querySelector("[data-er-tab]"), "off: no tabs");
  check(errors.length === 0, "no errors in the page with the Engine room off");
  fs.rmSync(out, { recursive: true, force: true });
  process.exit(failed ? 1 : 0);
})();
