// SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
// The Studio (alpha, setting "studio"): off by default, a switch in General → Organise turns it on and the ⋮ menu gets its entry; the window
// has the X first in its head and three tabs. It only READS (every call it makes is a GET) and it draws only real events, as dots of the
// colour of their service on devices of the colour of their group; the measured times are in the pop-ups and in Live, never on the radar.
// A ping without answer stays red; the Internet has its pop-up; the Live tab lists the same events; the Flow tab is built from the points
// Vedetta counted for each device.
// Needs jsdom (see check_evidence_ui.js).   from the vedetta/ folder:  node ../tests/ui/check_studio_ui.js [it|en|ru]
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
const STRINGS = JSON.parse(fs.readFileSync(path.join(__dirname, "..", "..", "vedetta", "app", "locales", lang, "ha.json"), "utf8"));
const T = (k) => STRINGS[k] || k;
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

const calls = [];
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
    win.fetch = (url, opts) => {
      const method = (opts && opts.method) || "GET";
      calls.push(method + " " + url);
      if (method === "POST" && url.startsWith("/api/settings")) { posted.push(JSON.parse(opts.body)); Object.assign(SERVER, JSON.parse(opts.body)); }
      const ok = (b) => Promise.resolve({ ok: true, status: 200, headers: { get: () => null }, blob: () => Promise.resolve(new win.Blob([""])), json: () => Promise.resolve(b), text: () => Promise.resolve(JSON.stringify(b)) });
      let b = {};
      if (url.startsWith("/api/settings")) b = Object.assign({}, SERVER);
      else if (url.startsWith("/api/studio/events")) b = { on: true, events: /after=0(&|$)/.test(url) ? events() : [] };
      else if (url.startsWith("/api/networks")) b = { main: { id: "main", cidr: "0.0.0.0/0", name: "LAN" }, networks: [] };
      // #95: a device without a single clue (DEVS[1]) and one whose type was chosen by hand (DEVS[2]) must be in the Flow too
      else if (url.includes("/debug")) b = url.includes(encodeURIComponent(DEVS[1].id) + "/") ? { type: { manual: null, evidence: [] } }
        : url.includes(encodeURIComponent(DEVS[2].id) + "/") ? { type: { manual: "printer", evidence: [] } }
        : { type: { evidence: [{ group: "media", family: "svc:_googlecast._tcp", pts: 8, counted: true }, { group: "media", family: "port:8009", pts: 4, counted: true }] } };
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
  const menuBtn = doc.getElementById("btn-menu"), menu = () => doc.getElementById("menu");
  menuBtn.click();
  await wait(80);
  check(!menu().querySelector("[data-studio-open]"), "Studio off (the default): no entry in the menu");
  menu().querySelector("[data-settings]").click();
  await wait(80);
  const set = doc.getElementById("settingsdlg"), sw = () => set.querySelector("[data-studio]");
  check(!!sw() && sw().getAttribute("aria-checked") === "false", "General → Organise has the Studio switch, off");
  sw().click();
  await wait(80);
  check(posted.length === 1 && posted[0].studio === true && Object.keys(posted[0]).length === 1, "the switch posts {studio: true}: " + JSON.stringify(posted));
  set.querySelector("[data-set-close]").click();
  menuBtn.click();
  await wait(80);
  const entry = menu().querySelector("[data-studio-open]");
  check(!!entry, "Studio on: the menu has its entry");
  const before = calls.length;
  entry.click();
  await wait(150);
  const dlg = doc.getElementById("studiodlg");
  check(dlg.hasAttribute("open"), "the Studio window opens");
  const head = dlg.querySelector(".mi-header");
  check(!!head && head.firstElementChild && head.firstElementChild.hasAttribute("data-st-close"), "the X first in its head, like every window");
  check(dlg.querySelectorAll("[data-st-tab]").length === 3, "three tabs: Flow, Radar, Live");
  const nodes = dlg.querySelectorAll(".st-dev");
  check(nodes.length === DEVS.length, "the radar has one node per device: " + nodes.length + "/" + DEVS.length);
  // A tap on a dot selects the device inside the Studio: the card of the device does not open, the dot and its panel show it.
  const pick = nodes[0], picked = DEVS.find((d) => d.id === pick.dataset.stDev);
  pick.dispatchEvent(new dom.window.MouseEvent("click", { bubbles: true }));
  await wait(120);
  check(!doc.getElementById("more").hasAttribute("open") && dlg.hasAttribute("open"), "a tap on a dot does not open the card, the Studio stays open");
  check(pick.classList.contains("st-sel"), "the tapped dot is selected");
  const pop = dlg.querySelector("#st-pop");
  check(!!pop && !pop.hidden && picked && pop.textContent.includes(picked.ip) && pop.textContent.includes(picked.name || picked.ip), "a pop-up shows the device: name and address from Vedetta");
  check(!dlg.querySelector("#st-side") && dlg.querySelectorAll(".st-dev-row").length === 0, "no list of devices on the side");
  pop.dispatchEvent(new dom.window.MouseEvent("click", { bubbles: true }));
  await wait(30);
  check(!dlg.querySelector("#st-pop").hidden && pick.classList.contains("st-sel"), "a tap inside the pop-up keeps it");
  dlg.querySelector("svg.st-radar").dispatchEvent(new dom.window.MouseEvent("click", { bubbles: true }));
  await wait(30);
  check(dlg.querySelector("#st-pop").hidden && !dlg.querySelector(".st-sel") && !dlg.querySelector(".st-has-sel"), "a tap anywhere else in the window goes back to the whole view");
  // Colours: a device has the colour of its group (as in the ring of the home page), a dot the colour of the service it uses.
  const groupsHere = Array.from(new Set(DEVS.map((d) => d.type)));
  check(Array.from(nodes).every((n) => { const d = DEVS.find((x) => x.id === n.dataset.stDev); return d && n.classList.contains("gc-" + d.type); }), "every device has the colour of its group");
  const legend = dlg.querySelector(".st-legend");
  check(!!legend && legend.querySelectorAll("svg.st-lg-ex").length === 3, "the legend has the three shapes of an exchange: asks, comes back, no answer");
  check(legend.querySelectorAll(".st-lg-dev").length >= 1 && legend.querySelectorAll(".st-lg-dev").length <= groupsHere.length + 2, "the legend has the groups that are here");
  check(!!legend.querySelector(".st-lg-alert"), "the legend says what the alert badge means");
  const alerts = DEVS.filter((d) => d.watch && !d.online).length;
  check(dlg.querySelectorAll(".st-alert").length === alerts, "an alert badge on each watched device that is offline: " + alerts);
  check(dlg.querySelector(".st-router") && dlg.querySelector(".st-router").classList.contains("st-clear"), "the router in the middle is transparent");
  const names = Array.from(dlg.querySelectorAll(".st-dname"));
  check(names.length > 0 && names.every((x) => /rotate\(/.test(x.getAttribute("transform") || "")), "the names follow the radius of the circle");
  const svgKids = Array.from(dlg.querySelector("svg.st-radar").children), dotsAt = svgKids.findIndex((x) => x.id === "st-lines"), devAt = svgKids.findIndex((x) => x.classList && x.classList.contains("st-dev"));
  check(dotsAt >= 0 && devAt > dotsAt, "the dots travel under the icons");
  check(dlg.querySelectorAll(".st-infra:not(.st-router)").length === 0, "no device in the middle ring unless Vedetta knows who passes through it");
  dlg.dispatchEvent(new dom.window.MouseEvent("click", { bubbles: true }));
  await wait(50);
  check(dlg.hasAttribute("open"), "a click outside the content does not close the window (a window, not a pop-up)");
  const svg = dlg.querySelector("svg.st-radar"), vb0 = svg.getAttribute("viewBox");
  check(+vb0.split(" ")[2] < 1000, "a few devices: a small radar (" + vb0 + ")");
  svg.focus();
  svg.dispatchEvent(new dom.window.KeyboardEvent("keydown", { key: "+", bubbles: true }));
  await wait(30);
  check(svg.getAttribute("viewBox") !== vb0, "the key + still zooms in (no button for it): " + vb0 + " -> " + svg.getAttribute("viewBox"));
  dlg.querySelector('[data-st-zoom="fit"]').click();
  await wait(30);
  check(svg.getAttribute("viewBox") === vb0, "Centre brings the whole radar back");
  await wait(250);
  check(!dlg.querySelector("[data-st-shape]") && dlg.querySelectorAll(".st-ring").length > 0, "rings only: no choice of another shape");
  check(!!dlg.querySelector(".st-router") && !!dlg.querySelector(".st-vedetta"), "the router is in the middle and Vedetta talks to it");
  check(dlg.querySelectorAll("line.st-ev").length === 0, "an exchange is never a line, only a dot that goes and comes back");
  check(!dlg.querySelector(".st-ms"), "no time written next to the devices: it is in the pop-up and in Live");
  check(!!dlg.querySelector("circle.st-dot.st-s-ping"), "a ping is a dot of the colour of the ping");
  check(!!dlg.querySelector("circle.st-dot.st-miss"), "a ping without answer: a red dot");
  check(!!dlg.querySelector("circle.st-dot.st-s-net"), "the question for the public address is a dot of the colour of the Internet");
  check(Array.from(legend.querySelectorAll(".st-lg-svc")).length >= 2, "the legend lists the services seen: " + legend.querySelectorAll(".st-lg-svc").length);
  const inet = dlg.querySelector(".st-internet");
  check(!!inet && inet.hasAttribute("data-st-inet"), "the Internet can be tapped");
  inet.dispatchEvent(new dom.window.MouseEvent("click", { bubbles: true }));
  await wait(60);
  const ipop = dlg.querySelector("#st-pop");
  check(!ipop.hidden && ipop.textContent.includes("4800 ms"), "the Internet has its pop-up, with the last answer: 4800 ms");
  dlg.querySelector("svg.st-radar").dispatchEvent(new dom.window.MouseEvent("click", { bubbles: true }));
  await wait(30);
  const spokes = dlg.querySelector("#st-spokes"), lineBtn = dlg.querySelector("[data-st-lines]");
  check(!!spokes && !spokes.hasAttribute("hidden") && !!lineBtn && lineBtn.getAttribute("aria-pressed") === "true", "the dashed lines are there, with a button to hide them");
  lineBtn.click();
  await wait(30);
  check(dlg.querySelector("#st-spokes").hasAttribute("hidden") && dlg.querySelector("[data-st-lines]").getAttribute("aria-pressed") === "false", "one tap hides the lines");
  dlg.querySelector("[data-st-lines]").click();
  await wait(30);
  check(!dlg.querySelector("#st-spokes").hasAttribute("hidden"), "another tap shows them again");
  dlg.querySelector('[data-st-tab="live"]').click();
  await wait(300);
  const rows = Array.from(dlg.querySelectorAll(".st-ev"));
  check(rows.length === 3 && rows.some((r) => r.classList.contains("st-r-timeout")) && rows.some((r) => r.textContent.includes("3.2 ms")),
    "Live: the three exchanges, with their times");
  // the service picked in the legend is only ever one of the known services (code scanning #8): a button that names another one picks nothing
  const odd = dom.window.document.createElement("button");
  odd.setAttribute("data-st-svc", "<img src=x>");
  dlg.querySelector("#st-legend").appendChild(odd);
  odd.dispatchEvent(new dom.window.MouseEvent("click", { bubbles: true }));
  await wait(300);
  check(dlg.querySelectorAll(".st-ev").length === 3, "an unknown service in the legend picks nothing: Live still shows the three exchanges");
  dlg.querySelector('[data-st-tab="flow"]').click();
  await wait(500);
  check(dlg.querySelectorAll(".st-flow .st-link").length >= 3, "Flow: links from the points Vedetta counted");
  const inFlow = new Set(Array.from(dlg.querySelectorAll(".st-flow .st-fdev")).map((n) => n.getAttribute("data-ip")));
  check(DEVS.every((d) => inFlow.has(d.ip)), "Flow: every device is there, also one without clues and one chosen by hand (#95)");
  const labels = Array.from(dlg.querySelectorAll(".st-flow .st-fn")).map((n) => n.getAttribute("aria-label") || "");
  check(labels.some((l) => l.startsWith(T("js.ha.studio.src_you"))) && labels.some((l) => l.startsWith(T("js.ha.studio.p_manual"))) && labels.some((l) => l.startsWith(T("js.ha.studio.p_none"))),
    "Flow: the choice by hand comes from 'you', the device without clues has its own node");
  const mine = calls.slice(before);
  check(mine.length > 0 && mine.every((c) => c.startsWith("GET ")), "the Studio only reads: every call is a GET (" + mine.filter((c) => !c.startsWith("GET ")).join(", ") + ")");
  dlg.dispatchEvent(new dom.window.KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
  await wait(30);
  check(!dlg.hasAttribute("open"), "Esc closes it");
  entry.click();
  await wait(150);
  dlg.querySelector("[data-st-close]").click();
  check(!dlg.hasAttribute("open"), "the X closes it");
  check(errors.length === 0, "no error in the page: " + errors.join(" | "));
  console.log(failed ? "FAILED: " + failed : "ALL OK");
  process.exit(failed ? 1 : 0);
})();
