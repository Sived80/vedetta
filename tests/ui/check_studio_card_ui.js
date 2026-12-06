// SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
// Flows (beta, setting "studio", 06/12): the Log on the home page is the Log again (its title, no tabs, no work of Vedetta at the Detailed
// level); a card «Flows» above it opens on three tiles (Radar, Flow, Live), each with a small picture of its view, all three open the same
// full-screen window on their view. The window is clean: X, title, a live light, the tabs Radar · Flow · Live (always in the same place, the
// same buttons whatever the view), Lines and Fit on the radar; no subtitle, no numbers, no time bar, no + and −. The legend has three
// separate blocks (services, exchanges, devices). Live lists the exchanges, newest first, with the colour of their service. The Flow is a
// graph like the radar: every node can be tapped and shows where its lines come from and where they go.
// Needs jsdom (see check_evidence_ui.js).   from the vedetta/ folder:  node ../tests/ui/check_studio_card_ui.js [it|en|ru]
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
const L = JSON.parse(fs.readFileSync(path.join(__dirname, "..", "..", "vedetta", "app", "locales", lang, "ha.json"), "utf8"));
const DEVS = data.devices.devices.filter((d) => d.ip);
const SERVER = { alerts: true, poll_interval: 30, miss_limit: 3, phone_hold_ha: true, tile_mac: false, studio: true };
function events() {
  const now = Date.now() / 1000;
  return [
    { id: 1, ts: now - 9.0, end: now - 8.0, kind: "ping", proto: "icmp", ip: DEVS[1].ip, dir: "pair", ms: null, result: "timeout", label: "" },
    { id: 2, ts: now - 6.3, end: now - 6.2, kind: "ping", proto: "icmp", ip: DEVS[0].ip, dir: "pair", ms: 3.2, result: "answered", label: "" },
    { id: 3, ts: now - 3.3, end: now - 3.2, kind: "mdns", proto: "_googlecast._tcp", ip: DEVS[0].ip, dir: "in", ms: null, result: "heard", label: "" },
  ];
}
const calls = [];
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
      const ok = (b) => Promise.resolve({ ok: true, status: 200, headers: { get: () => null }, blob: () => Promise.resolve(new win.Blob([""])), json: () => Promise.resolve(b), text: () => Promise.resolve(JSON.stringify(b)) });
      let b = {};
      if (url.startsWith("/api/settings")) b = Object.assign({}, SERVER);
      else if (url.startsWith("/api/studio/events")) b = { on: true, now: Date.now() / 1000, events: /after=0(&|$)/.test(url) ? events() : [] };
      else if (url.startsWith("/api/networks")) b = { main: { id: "main", cidr: "0.0.0.0/0", name: "LAN" }, networks: [] };
      else if (url.includes("/debug")) b = { type: { evidence: [{ group: "media", family: "svc:_googlecast._tcp", pts: 8, counted: true, source: "mDNS _googlecast._tcp" },
        { group: "media", family: "port:8009", pts: 4, counted: true, source: "porta 8009" }, { group: "media", family: "words", pts: 3, counted: true, source: "parola: tv" },
        { group: "media", family: "words", pts: 2, counted: true, source: "parola nel testo" }, { group: "media", family: "gateway", pts: 2, counted: true, source: "router di casa" },
        { group: "media", family: "model", pts: 2, counted: true, source: "modello dichiarato" }, { group: "media", family: "ha_entities", pts: 2, counted: true, source: "entita HA media_player" },
        { group: "media", family: "purpose", pts: 2, counted: true, source: "scopo: tv" }, { group: "media", family: "nmap_class", pts: 2, counted: true, source: "nmap: media" }] } };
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
const TABS = ["radar", "flow", "live"];
const cssDir = path.join(__dirname, "..", "..", "vedetta", "app", "frontend", "ha", "css");
const CSS = fs.readdirSync(cssDir).filter((f) => f.endsWith(".css")).sort().map((f) => fs.readFileSync(path.join(cssDir, f), "utf8")).join("\n");

(async () => {
  await wait(900);
  // ---- the home page: the Log is the Log, the card Flows is above it
  const card = doc.getElementById("card-studio"), log = doc.getElementById("card-log");
  check(!!card && !card.hidden, "the card Flows is on the home page");
  if (!card) { console.log("FAILED: no card, nothing else to check"); process.exit(1); }
  check(!!log && card.compareDocumentPosition(log) === dom.window.Node.DOCUMENT_POSITION_FOLLOWING, "above the Log");
  check(card.textContent.includes(L["js.ha.studio.title"]), "its title: " + L["js.ha.studio.title"]);
  check(!/Sala macchine|Engine room|Maschinenraum|Salle des machines|Strojovna|Машинное/.test(doc.body.innerHTML + JSON.stringify(L)), "the old name is nowhere in the page");
  log.querySelector("#log-toggle").click();
  await wait(200);
  check(log.querySelector(".ch-title").textContent === L["js.ha.log.title"], "the Log has its own title again");
  check(!log.querySelector("[data-er-tab]"), "no tabs in the Log");
  log.querySelector("#log-level-btn").click();
  await wait(60);
  doc.querySelector('#log-menu [data-loglevel="detail"]').click();
  await wait(400);
  check(!log.querySelector(".log-row.work") && !calls.some((c) => c.includes("/api/studio/events")), "Detailed level: the Log lists its events only, it never asks for the work of Vedetta");
  check(!card.querySelector("[data-sc-open]"), "closed, the card has only its head");
  card.querySelector("#studio-toggle").click();
  await wait(100);
  const tiles = Array.from(card.querySelectorAll("[data-sc-open]"));
  check(tiles.map((x) => x.dataset.scOpen).join() === TABS.join(), "open: three tiles, Radar, Flow, Live: " + tiles.map((x) => x.dataset.scOpen).join());
  check(tiles.length === 3 && tiles.every((x) => !!x.querySelector("svg.sc-art")), "each tile has a small picture of its view");
  check(tiles.length === 3 && tiles.every((x, i) => x.textContent.includes(L["js.ha.studio.tab_" + TABS[i]])), "and its name");
  // ---- every tile opens the same window, on its view
  const dlg = doc.getElementById("studiodlg");
  for (const k of TABS) {
    if (!card.querySelector("[data-sc-open]")) { card.querySelector("#studio-toggle").click(); await wait(80); }
    const tile = card.querySelector('[data-sc-open="' + k + '"]');
    if (!tile) { check(false, "the tile " + k); continue; }
    tile.click();
    await wait(250);
    const on = dlg.querySelector('[data-st-tab][aria-pressed="true"]');
    check(dlg.hasAttribute("open") && !!on && on.dataset.stTab === k, "the tile " + k + " opens the window on " + k);
    check(!card.querySelector("[data-sc-open]") && card.querySelector("#studio-toggle").getAttribute("aria-expanded") === "false", "and the card closes again");
    dlg.querySelector("[data-st-close]").click();
    await wait(30);
  }
  check(!Object.keys(dom.window.localStorage).some((k) => /studio-card/.test(k)), "the card does not remember being open: it always starts closed");
  doc.dispatchEvent(new dom.window.CustomEvent("vedetta:engine-room", { detail: { tab: "radar" } }));
  await wait(300);
  // ---- a clean window
  check(Array.from(dlg.querySelectorAll("[data-st-tab]")).map((x) => x.dataset.stTab).join() === TABS.join(), "the tabs: Radar, Flow, Live, in this order");
  check(!!dlg.querySelector(".mi-header .mi-title") && !dlg.querySelector(".mi-sub:not(#st-pop .mi-sub)"), "a title, no subtitle");
  check(!!dlg.querySelector(".st-live .live-dot"), "the live light of Vedetta");
  check(!dlg.querySelector("#st-kpis, .st-kpi"), "no numbers on top");
  check(!dlg.querySelector("#st-slider, #st-clock, [data-st-live]"), "no time bar: always live");
  check(!dlg.querySelector('[data-st-zoom="in"], [data-st-zoom="out"]'), "no + and −");
  check(!!dlg.querySelector('[data-st-zoom="fit"]') && !!dlg.querySelector("[data-st-lines]"), "Lines and Fit");
  // the head on top on the left, as in every window of Vedetta (X, title, live light); the tabs and the tools in the column on the right
  const st0 = dlg.querySelector(".st"), head = st0 && st0.firstElementChild;
  check(!!head && head.classList.contains("st-head") && !!head.querySelector("[data-st-close]") && !!head.querySelector(".mi-title") && !!head.querySelector(".st-live"),
    "X, title and the live light together, first in the window");
  check(!dlg.querySelector(".st-left") && !!dlg.querySelector(".st-right .st-tabs") && !!dlg.querySelector(".st-right .st-tools") && !!dlg.querySelector(".st-right .st-legend"),
    "no column on the left: tabs, tools and legend in the column on the right");
  const tabEls = Array.from(dlg.querySelectorAll("[data-st-tab]")), tools = dlg.querySelector(".st-tools");
  // ---- the tabs never move
  for (const k of ["flow", "live", "radar"]) {
    dlg.querySelector('[data-st-tab="' + k + '"]').click();
    await wait(300);
    const now = Array.from(dlg.querySelectorAll("[data-st-tab]"));
    check(now.length === 3 && now.every((x, i) => x === tabEls[i]) && dlg.querySelector(".st-tools") === tools && !!tools && !tools.hidden,
      "on " + k + " the same tab buttons and the same tools box, never taken away (only made invisible)");
    check(!!tools && tools.classList.contains("st-off") === (k === "live"), "the tools are in use on the radar and the Flow, not in Live (" + k + ")");
  }
  // ---- the legend: three blocks
  const secs = Array.from(dlg.querySelectorAll(".st-legend .st-lg-sec")).map((s) => s.dataset.sec);
  check(secs.join() === "svc,ex,dev", "the legend: three separate blocks, services, exchanges, devices: " + secs.join());
  check(dlg.querySelectorAll('.st-lg-sec[data-sec="svc"] .st-lg-svc').length >= 2 && dlg.querySelectorAll('.st-lg-sec[data-sec="dev"] .st-lg-svc').length === 0, "the services only in their block");
  check(dlg.querySelectorAll('.st-lg-sec[data-sec="ex"] svg.st-lg-ex').length === 3, "the three shapes of an exchange, each drawn as it moves");
  check(dlg.querySelectorAll('.st-lg-sec[data-sec="dev"] .st-lg-dev').length >= 1, "the groups in the block of the devices");
  // ---- Live: the exchanges
  dlg.querySelector('[data-st-tab="live"]').click();
  await wait(1300);
  const rows = Array.from(dlg.querySelectorAll(".st-ev"));
  check(rows.length === 3 && rows[0].classList.contains("st-s-mdns") && rows[2].classList.contains("st-r-timeout"), "Live: the exchanges, newest first, with the colour of their service: " + rows.map((r) => r.className).join(" | "));
  check(rows.some((r) => r.textContent.includes("3.2 ms")), "with the time of the answer");
  check(!dlg.querySelector("[data-st-level]"), "no levels of the log in Live");
  const evRule = (CSS.match(/\.st-ev\s*\{[^}]*\}/) || [""])[0];
  check(!!evRule && !/box-shadow|border-left|color-mix\(in srgb, var\(--svc\)/.test(evRule), "a row has no coloured edge or tint: the dot is its only colour (" + evRule.slice(0, 120) + ")");
  // ---- Flow: a graph, every node can be tapped, a tap shows the way in and out
  dlg.querySelector('[data-st-tab="flow"]').click();
  await wait(900);
  const nodes = Array.from(dlg.querySelectorAll(".st-flow [data-st-node]"));
  check(nodes.length >= 4 && new Set(nodes.map((n) => n.dataset.col)).size >= 3, "Flow: nodes in columns: " + nodes.length);
  check(!!dlg.querySelector(".st-flow .st-flowing"), "the lines move");
  const col = (c) => nodes.filter((n) => n.dataset.col === String(c)).map((n) => n.getAttribute("aria-label").split(" · ")[0]);
  const SRC = ["src_vedetta", "src_announce", "src_ha"].map((k) => L["js.ha.studio." + k]);
  check(col(0).length > 0 && col(0).every((x) => SRC.includes(x)), "three sources at most, Vedetta, the announcements, Home Assistant: " + col(0).join(", "));
  check(!col(0).some((x) => col(1).includes(x)), "no name both as a source and as a clue: " + col(1).join(", "));
  const devText = Array.from(dlg.querySelectorAll('.st-flow [data-col="3"] text')).map((x) => x.textContent);
  check(devText.length > 0 && devText.every((x) => !x.endsWith("…")), "the names of the devices are whole");
  const fsvg = dlg.querySelector("svg.st-flow");
  const box = (c) => { const r = dlg.querySelector('.st-flow .st-fn[data-col="' + c + '"] rect'); return r ? { x: +r.getAttribute("x"), w: +r.getAttribute("width") } : null; };
  const gaps = [0, 1].map((c) => box(c) && box(c + 1) ? box(c + 1).x - (box(c).x + box(c).w) : 0);
  check(gaps.every((g) => g >= 120), "the columns far apart, the curves soft: " + gaps.map((g) => g.toFixed(0)).join(", "));
  const vb0 = fsvg.getAttribute("viewBox");
  fsvg.dispatchEvent(new dom.window.KeyboardEvent("keydown", { key: "+", bubbles: true }));
  await wait(30);
  const vb1 = fsvg.getAttribute("viewBox");
  check(vb1 !== vb0 && +vb1.split(" ")[2] < +vb0.split(" ")[2], "the Flow zooms like the radar: " + vb0 + " -> " + vb1);
  dlg.querySelector('[data-st-zoom="fit"]').click();
  await wait(30);
  const vb2 = fsvg.getAttribute("viewBox");
  check(+vb2.split(" ")[2] >= +vb0.split(" ")[2] && !fsvg.classList.contains("st-zoomed") && !dlg.querySelector(".st-tools").classList.contains("st-off"), "and Centre shows all of it: " + vb2);
  const clue = nodes.find((n) => n.dataset.col === "1");
  if (clue) {
    clue.dispatchEvent(new dom.window.MouseEvent("click", { bubbles: true }));
    await wait(100);
    const lit = Array.from(dlg.querySelectorAll(".st-flow .st-link.st-sel")), litNodes = Array.from(dlg.querySelectorAll(".st-flow [data-st-node].st-sel"));
    check(dlg.querySelector("#st-body").classList.contains("st-has-sel") && lit.length >= 2, "a tap on a clue lights its lines: " + lit.length);
    check(new Set(litNodes.map((n) => n.dataset.col)).size === new Set(nodes.map((n) => n.dataset.col)).size, "and the nodes before and after it, in every column");
    clue.dispatchEvent(new dom.window.MouseEvent("click", { bubbles: true }));
    await wait(60);
    check(!dlg.querySelector(".st-flow .st-sel"), "a second tap brings back the whole flow");
  } else check(false, "a clue to tap");
  // the clues in the pop-up of a device, in the language of the page (#107): never the words of the server, which are Italian
  const devNode = nodes.find((n) => n.dataset.col === "3");
  devNode.dispatchEvent(new dom.window.MouseEvent("click", { bubbles: true }));
  await wait(400);
  const clueText = (dlg.querySelector("#st-clues") || { textContent: "" }).textContent;
  check(clueText.length > 0 && !/porta |parola|router di casa|modello dichiarato|entita HA|scopo:|nmap: /.test(clueText) || lang === "it",
    "the clues of a device in the language of the page: " + clueText.slice(0, 160));
  check(lang !== "en" || /port 8009/.test(clueText), "port 8009 in English");
  devNode.dispatchEvent(new dom.window.MouseEvent("click", { bubbles: true }));
  await wait(60);
  const mine = calls.filter((c) => c.includes("/api/studio") || c.includes("/debug") || c.includes("/api/networks"));
  check(mine.every((c) => c.startsWith("GET ")), "it only reads");
  dlg.querySelector("[data-st-close]").click();
  check(errors.length === 0, "no error in the page: " + errors.join(" | ").slice(0, 400));
  fs.rmSync(out, { recursive: true, force: true });
  console.log(failed ? "FAILED: " + failed : "ALL OK");
  process.exit(failed ? 1 : 0);
})();
