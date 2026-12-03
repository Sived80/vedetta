// SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
// A name chosen by hand can go back to the automatic one from the Rename window (#100): saving the window, also only to change "Mobile
// device", makes the name the user's, and the only way back was to type the address. The button is there only for a name chosen by hand;
// it saves the address as the name (the server then drops the choice) and keeps the mobile choice. Needs jsdom (see check_evidence_ui.js).
// from the vedetta/ folder:  node ../tests/ui/check_rename_auto_ui.js [it|en]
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
const TEXTS = JSON.parse(fs.readFileSync(path.join(__dirname, "..", "..", "vedetta", "app", "locales", lang, "ha.json"), "utf8"));
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
let failed = 0;
function check(cond, msg) { if (cond) console.log("ok:", msg); else { failed++; console.log("FAILED:", msg); } }

const mine = data.devices.devices.find((d) => !d.passive), other = data.devices.devices.find((d) => !d.passive && d.id !== mine.id);
mine.name_source = "user"; mine.mobile_mode = "yes";
other.name_source = "mdns";
const errors = [], sent = [];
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
      if (url.endsWith("/rename") && opts && opts.method === "POST") { sent.push({ url: url, body: JSON.parse(opts.body) }); b = { ok: true }; }
      else if (url.includes("/relink")) b = { offer: false };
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
const closeCard = () => { const c = q('#more [data-act="close"]'); if (c) c.click(); };
const autoBtn = () => q('#more [data-act="rename-auto"]');

(async () => {
  await wait(800);
  // an automatic name: no button
  q('.tile[data-id="' + other.id + '"]').click();
  await wait(300);
  q('#more [data-act="rename"]').click();
  await wait(100);
  check(!!q("#rn-name") && !autoBtn(), "an automatic name: no button to make it automatic");
  closeCard();
  await wait(100);
  // a name chosen by hand: the button, in the page's language
  q('.tile[data-id="' + mine.id + '"]').click();
  await wait(300);
  q('#more [data-act="rename"]').click();
  await wait(100);
  check(!!autoBtn() && autoBtn().textContent.trim() === TEXTS["js.ha.rename.auto_name"], "a name chosen by hand: the button, in " + lang);
  autoBtn().click();
  await wait(300);
  check(sent.length === 1 && sent[0].url === "/api/devices/" + encodeURIComponent(mine.id) + "/rename", "it saves once");
  check(sent.length === 1 && sent[0].body.name === mine.ip && sent[0].body.mobile === true, "the address as the name, the mobile choice kept");
  const snacks = Array.from(doc.querySelectorAll(".snack .snack-text")).map((n) => n.textContent);
  check(snacks.includes(TEXTS["js.ha.rename.auto_done"]) && !q("#rn-name"), "it says what happens and goes back to the card");
  check(errors.length === 0, "no page errors" + (errors.length ? ": " + errors.join(" | ") : ""));
  console.log(failed ? "FAILED: " + failed : "ALL OK");
  process.exit(failed ? 1 : 0);
})();
