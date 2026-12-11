// SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
// 1.3 (decision B): the quiet time of a watched card. Off, the bell turns monitoring on; on, it opens the quiet view: a pause (1 hour, 8 hours,
// until it is back), the days and hours of every week, and "Stop monitoring". What is chosen reaches the server; while paused the bell sleeps.
// Needs jsdom (see check_evidence_ui.js).
// from the vedetta/ folder:  node ../tests/ui/check_quiet_ui.js [it|en]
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
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
let failed = 0;
function check(cond, msg) { if (cond) console.log("ok:", msg); else { failed++; console.log("FAILED:", msg); } }

const errors = [], posts = [];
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
      if (url.includes("/override")) { posts.push(JSON.parse(opts.body)); b = { ok: true }; }
      else if (url.startsWith("/api/ha/devices") && !url.includes("/debug") && !url.includes("/evidence")) b = data.devices;
      else if (url.startsWith("/api/ha/summary")) b = data.summary;
      else if (url.includes("/evidence")) b = { name: { basis: "unknown", certainty: 0, rejected: [] }, brand: { basis: "none", certainty: 0, rejected: [] }, group: { basis: "none", certainty: 0, rejected: [], clues: [], value: "generic" } };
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
const flagBtn = () => q("#more .mi-flag");
const ev = (type, target) => target.dispatchEvent(new win.Event(type, { bubbles: true, cancelable: true }));

(async () => {
  await wait(800);
  const bell = () => q("#more .mi-watch");
  const iconIs = (el, name) => !!el && !!el.querySelector("path") && el.querySelector("path").getAttribute("d") === win.VedettaIcons.paths[name];
  q('.tile[data-id="d2"]').click();
  await wait(400);
  check(iconIs(bell(), "bell-outline") && bell().getAttribute("aria-pressed") === "false", "bell off");
  bell().click();
  await wait(300);
  check(posts.length === 1 && posts[0].watch === true && iconIs(bell(), "bell-ring"), "first tap: monitoring on (as before)");
  check(bell().getAttribute("title") === (IT ? "Metti in pausa o smetti di monitorare" : "Pause or stop monitoring"), "on, its name says what it opens");
  bell().click();
  await wait(100);
  check(posts.length === 1 && !!q("#more .qt"), "on, a tap opens the quiet view and turns nothing off");
  const pauses = Array.from(doc.querySelectorAll('#more [data-act="quiet-for"]')).map((b) => b.textContent.trim());
  check(pauses.join("|") === (IT ? "1 ora|8 ore|Finché non torna" : "1 hour|8 hours|Until it is back"), "the three pauses");
  check(doc.querySelectorAll("#more [data-qday]").length === 7 && doc.querySelectorAll("#more [data-qday].on").length === 7 && q("#qt-from").value === "23:00" && q("#qt-to").value === "07:00",
        "seven days, every day 23:00-07:00 proposed");
  q('#more [data-act="quiet-for"][data-v="3600"]').click();
  await wait(300);
  check(posts[posts.length - 1].quiet_for === 3600, "1 hour: the server gets the pause");
  const now = q("#more .qt-now");
  check(!!now && (IT ? /In pausa fino alle/ : /Paused until/).test(now.textContent), "the view says until when");
  // the days and hours of every week
  q('#more [data-qday="5"]').click();
  q('#more [data-qday="6"]').click();
  q("#qt-from").value = "22:30";
  q('#more [data-act="quiet-hours"]').click();
  await wait(300);
  const h = posts[posts.length - 1].quiet_hours;
  check(!!h && h.days.join(",") === "0,1,2,3,4" && h.from === "22:30" && h.to === "07:00", "hours: Monday to Friday, 22:30-07:00");
  check(!!q('#more [data-act="quiet-hours-off"]'), "hours saved, they can be removed");
  // a wrong window is not sent
  const sent = posts.length;
  doc.querySelectorAll("#more [data-qday].on").forEach((b) => b.click());
  q('#more [data-act="quiet-hours"]').click();
  await wait(200);
  check(posts.length === sent, "no day: nothing sent");
  // back to the card: the bell sleeps
  q('#more [data-act="back"]').click();
  await wait(100);
  check(iconIs(bell(), "bell-sleep"), "paused, the bell sleeps");
  bell().click();
  await wait(100);
  q('#more .qt-now [data-act="quiet-for"]').click();
  await wait(300);
  check(posts[posts.length - 1].quiet_for === null, "end pause: the server removes it");
  q('#more [data-act="watch-off"]').click();
  await wait(300);
  check(posts[posts.length - 1].watch === false && !q("#more .qt") && iconIs(bell(), "bell-outline"), "stop monitoring: bell off, back to the card");
  const w = win.innerWidth;
  check(errors.length === 0, "no error in the page" + (errors.length ? ": " + errors.join(" | ") : ""));
  console.log(failed ? "FAILED: " + failed : "ALL OK" + (w ? "" : ""));
  process.exit(failed ? 1 : 0);
})();
