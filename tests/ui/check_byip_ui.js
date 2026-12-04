// SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
// The button at the end of the search bar shows every card in one list by IP address, without groups; a second tap gives the groups back.
// The choice is remembered in this browser (localStorage) and the page starts with it.
// Needs jsdom (see check_evidence_ui.js).   from the vedetta/ folder:  node ../tests/ui/check_byip_ui.js [it|en]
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

const errors = [];
const vc = new VirtualConsole();
vc.on("jsdomError", (e) => errors.push("jsdomError: " + ((e.detail && e.detail.stack) || e.message)));
vc.on("error", (e) => errors.push("console.error: " + e));
const calls = [];
function page(byIp) {
  return new JSDOM(html, {
    runScripts: "dangerously", pretendToBeVisual: true, virtualConsole: vc, url: "http://localhost/ha?lang=" + lang,
    beforeParse(win) {
      try { win.localStorage.setItem("vedetta-ha-byip", byIp ? "1" : "0"); } catch (e) {}
      win.addEventListener("unhandledrejection", (ev) => errors.push("rejection: " + (ev.reason && ev.reason.stack || ev.reason)));
      win.HTMLDialogElement.prototype.showModal = function () { this.setAttribute("open", ""); };
      win.HTMLDialogElement.prototype.close = function () { this.removeAttribute("open"); };
      win.matchMedia = () => ({ matches: false, addListener() {}, addEventListener() {} });
      win.HTMLElement.prototype.scrollIntoView = function () {};
      win.TextDecoder = require("util").TextDecoder;
      win.fetch = (url) => {
        const ok = (b) => Promise.resolve({ ok: true, status: 200, headers: { get: () => null }, json: () => Promise.resolve(b), text: () => Promise.resolve(JSON.stringify(b)) });
        let b = {};
        if (url.startsWith("/api/ha/devices") && !url.includes("/debug")) b = data.devices;
        else if (url.startsWith("/api/ha/summary")) b = data.summary;
        else if (url.startsWith("/api/ha/logbook")) b = data.logbook;
        else if (url.startsWith("/api/ha/history?")) b = data.history_all;
        else if (url.startsWith("/api/new-devices")) b = [];
        return ok(b);
      };
      win.EventSource = class {
        constructor() { this.l = {}; setTimeout(() => this.onopen && this.onopen(), 5); }
        addEventListener(n, f) { this.l[n] = f; } close() {}
      };
      win.requestAnimationFrame = (f) => setTimeout(() => f(win.performance.now()), 0);
    },
  });
}
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
let failed = 0;
function check(cond, msg) { if (cond) console.log("ok:", msg); else { failed++; console.log("FAILED:", msg); } }
const ipKey = (ip) => ip.split(".").reduce((n, p) => n * 256 + Number(p), 0);
(async () => {
  let dom = page(false), win = dom.window, doc = win.document;
  await wait(2500);
  const groups = () => Array.from(doc.querySelectorAll(".col-main .group"));
  const ids = (g) => Array.from(g.querySelectorAll(".tile")).map((el) => el.dataset.id);
  const btn = doc.getElementById("btn-byip");
  check(!!btn && !!btn.querySelector("svg") && !!btn.getAttribute("aria-label"), "the search bar has the button, with its icon and its label");
  check(btn.getAttribute("aria-pressed") === "false", "the button starts off");
  const before = groups();
  const shown = [].concat(...before.map(ids));
  check(before.length >= 2 && shown.length >= 3, "the board starts in groups");
  btn.click();
  await wait(60);
  const flat = groups();
  check(flat.length === 1 && flat[0].dataset.type === "_byip", "one tap: a single list, no groups");
  check(btn.getAttribute("aria-pressed") === "true", "the button shows it is on");
  const list = ids(flat[0]);
  check(list.length === shown.length && shown.every((id) => list.includes(id)), "the list holds every card of the groups, once");
  const devs = new Map((data.devices.devices || []).map((d) => [d.id, d]));
  const ips = list.map((id) => devs.get(id)).filter((d) => d && !d.twin_of).map((d) => ipKey(d.ip));
  check(ips.length >= 3 && ips.every((v, i) => i === 0 || ips[i - 1] <= v), "the cards go by IP address");
  check(flat[0].querySelector(".hd-count").textContent === String(list.length), "the heading counts the cards");
  check(win.localStorage.getItem("vedetta-ha-byip") === "1", "the choice is remembered");
  btn.click();
  await wait(60);
  check(groups().length === before.length && groups().every((g) => g.dataset.type !== "_byip"), "a second tap gives the groups back");
  check(win.localStorage.getItem("vedetta-ha-byip") === "0", "and that is remembered too");
  win.close();
  dom = page(true); win = dom.window; doc = win.document;
  await wait(2500);
  const again = Array.from(doc.querySelectorAll(".col-main .group"));
  check(again.length === 1 && again[0].dataset.type === "_byip" && doc.getElementById("btn-byip").getAttribute("aria-pressed") === "true", "a page opened later starts with the list by IP");
  check(errors.length === 0, "no error on the page" + (errors.length ? ": " + errors[0] : ""));
  console.log(failed ? "FAILED: " + failed : "ALL OK");
  process.exit(failed ? 1 : 0);
})();
