// SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
// The radar of the Studio after the first look on the debug app (30/11):
//   - a ring only where something sits on it (no ring for an inner level nobody uses);
//   - a device with a problem has a ring around it: amber seen in the last day, red not seen;
//   - every network has its own colour (the palette of the home page), its hub and its lines;
//   - an address with no card (the ping sweep of a network behind the router) still shows its dot, as far as the hub of its network;
//   - a tap opens a window of Vedetta (X, name, address), its X and Esc close it; «Lines» off hides the rings too;
//   - the new kinds have their names in Live: the periodic check, the mDNS search, the DNS question;
//   - on a phone: a dot stays big enough to be seen (at least 5 px), and the events play at the clock of the server even when the phone's
//     clock is a minute off (here the server is 90 s ahead).
// Needs jsdom (see check_evidence_ui.js). Made-up addresses only.   from the vedetta/ folder:  node ../tests/ui/check_studio_view_ui.js [it|en]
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
const IT = lang === "it";
const out = fs.mkdtempSync(path.join(os.tmpdir(), "vedetta-ui-"));
const built = spawnSync(process.env.PYTHON || "python", [path.join(__dirname, "build_page.py"), out, lang], { cwd: path.join(__dirname, "..", "..", "vedetta"), encoding: "utf8" });
if (built.status !== 0) { console.log("build_page.py failed:\n" + built.stdout + built.stderr); process.exit(1); }
const html = fs.readFileSync(path.join(out, "page.html"), "utf8");
const data = JSON.parse(fs.readFileSync(path.join(out, "data.json"), "utf8"));
const D = data.devices.devices;
// the first device on the main network, online; the second on a network behind the router, not seen for days; the third seen an hour ago
D[0].ip = "10.40.0.5"; D[0].online = true;
D[1].ip = "10.60.0.5"; D[1].online = false; D[1].last_seen = Date.now() / 1000 - 5 * 86400;
D[2].ip = "10.40.0.7"; D[2].online = false; D[2].last_seen = Date.now() / 1000 - 3600;
const NETS = { main: { id: "main", cidr: "10.40.0.0/24", name: "LAN" }, networks: [{ id: "n60", cidr: "10.60.0.0/24", name: "IoT", via: ["routed"] }] };
const SERVER = { alerts: true, poll_interval: 30, miss_limit: 3, phone_hold_ha: true, tile_mac: false, studio: true };
const SKEW = 90;                                  // the server's clock is 90 s ahead of this "phone"
function events() {
  const now = Date.now() / 1000 + SKEW;
  return [
    { id: 1, ts: now - 2.9, end: now - 2.8, kind: "ping", proto: "icmp", ip: "10.60.0.77", dir: "pair", ms: 2.1, result: "answered", label: "" },   // no card
    { id: 2, ts: now - 3.4, end: now - 3.3, kind: "check", proto: "tcp", ip: D[0].ip, dir: "pair", ms: 1.2, result: "answered", label: "" },
    { id: 3, ts: now - 3.6, end: now - 3.5, kind: "mdns", proto: "dns-sd", ip: "", dir: "pair", ms: null, result: "found", label: "", ips: [D[0].ip] },
    { id: 4, ts: now - 3.8, end: now - 3.7, kind: "dns", proto: "dns", ip: D[0].ip, dir: "pair", ms: 0.9, result: "answered", label: "" },
  ];
}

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
    // a phone: the radar is 360 px wide on the screen
    win.Element.prototype.getBoundingClientRect = function () { const w = this.classList && this.classList.contains("st-radar") ? 360 : 100; return { left: 0, top: 0, right: w, bottom: w, width: w, height: w, x: 0, y: 0 }; };
    win.fetch = (url) => {
      const ok = (b) => Promise.resolve({ ok: true, status: 200, headers: { get: () => null }, blob: () => Promise.resolve(new win.Blob([""])), json: () => Promise.resolve(b), text: () => Promise.resolve(JSON.stringify(b)) });
      let b = {};
      if (url.startsWith("/api/settings")) b = Object.assign({}, SERVER);
      else if (url.startsWith("/api/studio/events")) b = { on: true, now: Date.now() / 1000 + SKEW, events: /after=0(&|$)/.test(url) ? events() : [] };
      else if (url.startsWith("/api/networks")) b = NETS;
      else if (url.includes("/debug")) b = { type: { evidence: [] } };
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
const doc = dom.window.document;
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
let failed = 0;
function check(cond, msg) { if (cond) console.log("ok:", msg); else { failed++; console.log("FAILED:", msg); } }

(async () => {
  await wait(800);
  doc.getElementById("btn-menu").click();
  await wait(80);
  doc.querySelector("#menu [data-studio-open]").click();
  await wait(300);
  const dlg = doc.getElementById("studiodlg");
  check(dlg.hasAttribute("open"), "the Studio opens");

  // rings: the network level and the devices; no ring for the inner level nobody uses
  const rings = dlg.querySelectorAll(".st-ring");
  check(rings.length === 2, "two rings (networks, devices), not an empty third one: " + rings.length);

  // problems
  const node = (d) => dlg.querySelector('.st-dev[data-st-dev="' + d.id + '"]');
  check(node(D[0]) && !node(D[0]).querySelector(".st-halo"), "an online device: no ring around it");
  check(node(D[1]) && node(D[1]).classList.contains("st-off") && !!node(D[1]).querySelector(".st-halo"), "not seen for days: a ring around it (red, .st-off)");
  check(node(D[2]) && node(D[2]).classList.contains("st-recent") && !!node(D[2]).querySelector(".st-halo"), "seen an hour ago: a ring around it (amber, .st-recent)");
  check(dlg.querySelectorAll(".st-legend .st-lg-ring").length === 2, "the legend says what the two rings mean");

  // a colour per network
  const hub = (cidr) => dlg.querySelector('.st-hub[data-st-hub="' + cidr + '"]');
  check(hub("10.40.0.0/24") && hub("10.40.0.0/24").classList.contains("c1"), "the main network: the first colour");
  check(hub("10.60.0.0/24") && hub("10.60.0.0/24").classList.contains("c2"), "the network behind the router: the second colour");
  check(dlg.querySelectorAll(".st-leaf.c2").length >= 1, "its lines in its colour");

  // a dot for an address with no card, along the way to the hub of its network
  await wait(400);
  const dots = dlg.querySelectorAll("#st-lines circle.st-dot.st-s-ping");
  check(dots.length >= 1, "the ping of an address with no card still shows its dot, at the clock of the server");
  const vb = dlg.querySelector("svg.st-radar").getAttribute("viewBox").split(" ").map(Number), r = dots.length ? +dots[0].getAttribute("r") : 0;
  check(r * 360 / vb[2] >= 4.9, "on a 360 px radar a dot is still at least 5 px: r=" + r + " on " + vb[2] + " units");

  // the window of a device: a window of Vedetta (X first, the name as title, the address under it); its X and Esc close it, not the Studio
  node(D[0]).dispatchEvent(new dom.window.MouseEvent("click", { bubbles: true }));
  await wait(80);
  const win = dlg.querySelector("#st-pop");
  const head = win && win.querySelector(".mi-header");
  check(!win.hidden && head && head.firstElementChild.hasAttribute("data-st-pop-close"), "a tap opens a window with its X first");
  check(win.querySelector(".mi-title").textContent === (D[0].name || D[0].ip) && win.querySelector(".mi-sub").textContent === D[0].ip, "its title is the name, the address under it");
  win.querySelector("[data-st-pop-close]").click();
  await wait(40);
  check(dlg.querySelector("#st-pop").hidden && dlg.hasAttribute("open") && !dlg.querySelector(".st-dev.st-sel"), "its X closes the window, the Studio stays");
  node(D[0]).dispatchEvent(new dom.window.MouseEvent("click", { bubbles: true }));
  await wait(60);
  dlg.dispatchEvent(new dom.window.KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
  await wait(40);
  check(dlg.querySelector("#st-pop").hidden && dlg.hasAttribute("open"), "Esc closes the window first, the Studio stays open");

  // «Lines» off: the rings go too
  dlg.querySelector("[data-st-lines]").click();
  await wait(40);
  const ringsHidden = Array.from(dlg.querySelectorAll(".st-ring")).every((r) => r.closest("[hidden]"));
  check(dlg.querySelectorAll(".st-ring").length > 0 && ringsHidden, "«Lines» off hides the rings as well as the lines");
  dlg.querySelector("[data-st-lines]").click();
  await wait(40);
  check(Array.from(dlg.querySelectorAll(".st-ring")).every((r) => !r.closest("[hidden]")), "and on again shows them");

  // the names of the new kinds in Live
  dlg.querySelector('[data-st-tab="live"]').click();
  await wait(200);
  dlg.querySelector('[data-st-level="detail"]').click();          // Live is the log: the work of Vedetta is at its Detailed level
  await wait(300);
  const live = dlg.querySelector(".st-log").textContent;
  check(live.includes(IT ? "Controllo periodico" : "Periodic check"), "Live: the periodic check has its name");
  check(live.includes(IT ? "Ricerca mDNS" : "mDNS search"), "Live: the mDNS search has its name");
  check(live.includes(IT ? "Domanda DNS" : "DNS question"), "Live: the DNS question has its name");

  check(errors.length === 0, "no error in the page: " + errors.join(" | ").slice(0, 300));
  console.log(failed ? "FAILED: " + failed : "ALL OK");
  process.exit(failed ? 1 : 0);
})();
