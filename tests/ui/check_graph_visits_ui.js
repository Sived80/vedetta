// SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
// The history of the device sheet counts what is unusual for the device (#104): the outages of a device that is online most of the time, the times it was seen
// for one that is offline most of the time (a sleep sensor that joins the network for a few minutes a night). Needs jsdom (npm install in this folder).
//   from the vedetta/ folder:  node ../tests/ui/check_graph_visits_ui.js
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
data.devices.devices.forEach((d) => { d.latency_ms = 12; });      // the devices of the test have no response time: one is needed to see its row
const cssDir = path.join(__dirname, "..", "..", "vedetta", "app", "frontend", "ha", "css");   // ha.css as the app serves it: its parts in order
const css = fs.readdirSync(cssDir).filter((f) => f.endsWith(".css")).sort().map((f) => fs.readFileSync(path.join(cssDir, f), "utf8")).join("");
const IT = lang === "it";

const H = 3600, TO = 1800000000, FROM = TO - 24 * H;
const seg = (a, b, online) => ({ from: FROM + a, to: FROM + b, online });
// d1: seen three times for a few minutes in 24 h (online 0.6 %), and once more for a single check: online and offline at the same instant leave no online
// segment, only two offline ones that touch (storage/history_presence._segments_from_events)
data.history_all.devices.d1 = { from: FROM, to: TO, online_pct: 0.6, segments: [seg(0, 3 * H, false), seg(3 * H, 6 * H, false), seg(6 * H, 6 * H + 180, true), seg(6 * H + 180, 14 * H, false),
  seg(14 * H, 14 * H + 180, true), seg(14 * H + 180, 22 * H, false), seg(22 * H, 22 * H + 180, true), seg(22 * H + 180, 24 * H, false)] };
// d2: online but for two short outages
data.history_all.devices.d2 = { from: FROM, to: TO, online_pct: 98.6, segments: [seg(0, 5 * H, true), seg(5 * H, 5 * H + 600, false), seg(5 * H + 600, 15 * H, true),
  seg(15 * H, 15 * H + 600, false), seg(15 * H + 600, 24 * H, true)] };
const errors = [];
const vc = new VirtualConsole();
vc.on("jsdomError", (e) => errors.push("jsdomError: " + ((e.detail && e.detail.stack) || e.message)));
vc.on("error", (e) => errors.push("console.error: " + e));
const dom = new JSDOM(html, {
  runScripts: "dangerously", pretendToBeVisual: true, virtualConsole: vc, url: "http://localhost/ha?lang=" + lang,
  beforeParse(win) {
    win.HTMLDialogElement.prototype.showModal = function () { this.setAttribute("open", ""); };
    win.HTMLDialogElement.prototype.close = function () { this.removeAttribute("open"); this.dispatchEvent(new win.Event("close")); };
    win.matchMedia = () => ({ matches: false, addListener() {}, addEventListener() {} });
    win.fetch = (url) => {
      let body = {};
      if (url.startsWith("/api/ha/devices") && !url.includes("/debug")) body = data.devices;
      else if (url.startsWith("/api/ha/summary")) body = data.summary;
      else if (url.startsWith("/api/ha/logbook")) body = data.logbook;
      else if (url.startsWith("/api/ha/history?")) body = data.history_all;
      else if (url.startsWith("/api/ha/history/")) { const id = url.split("/")[4].split("?")[0]; body = Object.assign({ device_id: id }, data.history_all.devices[id]); }
      return Promise.resolve({ ok: true, status: 200, headers: { get: () => null }, blob: () => Promise.resolve(new win.Blob([""])), json: () => Promise.resolve(body) });
    };
    win.EventSource = class { constructor() { setTimeout(() => this.onopen && this.onopen(), 5); } addEventListener() {} close() {} };
    win.requestAnimationFrame = (f) => setTimeout(() => f(win.performance.now()), 0);
  },
});
const win = dom.window, doc = win.document;
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const q = (s) => doc.querySelector(s);
let failed = 0;
function check(cond, msg) { if (cond) console.log("ok:", msg); else { failed++; console.log("FAILED:", msg); } }
const stat = () => { const s = q("#mi-graph .stat"); return s ? [s.querySelector(".stat-v").textContent, s.querySelector(".stat-l").textContent] : null; };

(async () => {
  await wait(800);
  q('.tile[data-id="d1"]').click();
  await wait(600);
  const seen = stat();
  check(!!seen && seen[0] === "4", "a device offline most of the time: the number is the times it was seen, a visit of a single check too (" + JSON.stringify(seen) + ")");
  check(!!seen && (IT ? /presenz/i.test(seen[1]) : /appearance/i.test(seen[1])) && !/interruz|outage/i.test(seen[1]), "and the label says so, not outages (" + JSON.stringify(seen) + ")");
  q("#more").close();
  await wait(200);
  q('.tile[data-id="d2"]').click();
  await wait(600);
  const outages = stat();
  check(!!outages && outages[0] === "2" && (IT ? /interruzion/i.test(outages[1]) : /outage/i.test(outages[1])), "a device online most of the time: still its outages (" + JSON.stringify(outages) + ")");
  check(errors.length === 0, "no errors in the page" + (errors.length ? ": " + errors.join(" | ").slice(0, 400) : ""));
  fs.rmSync(out, { recursive: true, force: true });
  process.exit(failed ? 1 : 0);
})();
