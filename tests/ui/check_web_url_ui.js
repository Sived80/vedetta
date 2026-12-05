// SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
// The web address of a card written by hand (#104): without one its row is only in the edit mode; the pencil opens a window with the address,
// Save sends {web_url} only for an http or https address (anything else is said in the window and not sent), Remove sends {web_url: null};
// with one the row shows it, the card has its «open web interface» button even when Vedetta saw no page, and the button opens that address.
// Needs jsdom (see check_evidence_ui.js).   from the vedetta/ folder:  node ../tests/ui/check_web_url_ui.js [it|en]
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
const URL = "https://vedetta-qx7.example.net/ui";
const d3 = data.devices.devices.find((d) => d.id === "d3");
Object.assign(d3, { web_url: URL, title: null, web_open: null, ports: [], online: true });      // d3 has an address of its own and no page seen; d2 has none
const opened = [];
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
    win.open = (u) => { opened.push(u); return {}; };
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
const noteRow = () => { const b = q('#more [data-act="web"]'); return b ? b.closest(".attr") : null; };
const shown = (el) => !!el && win.getComputedStyle(el).display !== "none";
const cssDir = path.join(__dirname, "..", "..", "vedetta", "app", "frontend", "ha", "css");
const css = fs.readdirSync(cssDir).filter((f) => f.endsWith(".css")).sort().map((f) => fs.readFileSync(path.join(cssDir, f), "utf8")).join("");
// jsdom does not apply the layers of the style sheet: the row of an empty note is hidden by this rule outside the edit mode
const RULE = /#more:not\(\.edit-on\) \.attr\.(note-empty|web-empty)[^{]*\{\s*display:\s*none;?\s*\}/;
const rowHidden = () => !!noteRow() && noteRow().classList.contains("web-empty") && !q("#more").classList.contains("edit-on") && RULE.test(css);
const rowShown = () => !!noteRow() && (!noteRow().classList.contains("web-empty") || q("#more").classList.contains("edit-on"));

(async () => {
  await wait(800);
  check(win.getComputedStyle(q('.tile[data-id="d3"] .tile-open')).display !== "none", "a card with an address of its own has the open button, though no page was seen");
  q('.tile[data-id="d3"] .tile-open').click();
  await wait(100);
  check(opened[opened.length - 1] === URL, "and the button opens that address (" + opened[opened.length - 1] + ")");
  q('.tile[data-id="d2"]').click();
  await wait(400);
  check(rowHidden(), "no address: the row is there but hidden outside the edit mode");
  q('#more [data-act="card-menu"]').click();
  await wait(100);
  q('#more .card-menu [data-act="edit-toggle"]').click();
  await wait(100);
  check(rowShown(), "in the edit mode the row of the address shows");
  q('#more [data-act="web"]').click();
  await wait(200);
  const input = q("#wu-url");
  check(!!input && input.getAttribute("maxlength") === "300", "a window with the address, at most 300 characters");
  input.value = "javascript:alert(1)";
  q("#web-form").dispatchEvent(new win.Event("submit", { bubbles: true, cancelable: true }));
  await wait(200);
  check(posts.length === 0 && !!q("#web-form .field-error") && !q("#web-form .field-error").hidden, "not http or https: said in the window, nothing sent");
  input.value = "  http://192.0.2.31:8080  ";
  q("#web-form").dispatchEvent(new win.Event("submit", { bubbles: true, cancelable: true }));
  await wait(300);
  check(JSON.stringify(posts[posts.length - 1]) === JSON.stringify({ web_url: "http://192.0.2.31:8080" }), "Save sends the address, trimmed: " + JSON.stringify(posts[posts.length - 1]));
  q("#more").close();
  await wait(100);
  q('.tile[data-id="d3"]').click();
  await wait(400);
  check(rowShown() && noteRow().querySelector(".attr-val").textContent.includes(URL), "with an address the row shows it");
  q('#more [data-act="card-menu"]').click();
  await wait(100);
  q('#more .card-menu [data-act="edit-toggle"]').click();
  await wait(100);
  q('#more [data-act="web"]').click();
  await wait(200);
  check(q("#wu-url").value === URL, "the window opens with the address");
  q('#more [data-act="web-off"]').click();
  await wait(300);
  check(JSON.stringify(posts[posts.length - 1]) === JSON.stringify({ web_url: null }), "Remove sends {web_url: null}");
  check(errors.length === 0, "no errors in the page" + (errors.length ? ": " + errors.join(" | ").slice(0, 300) : ""));
  fs.rmSync(out, { recursive: true, force: true });
  process.exit(failed ? 1 : 0);
})();
