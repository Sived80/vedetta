// SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
// #105: «Scan complete: 1 new device found» while the card of the new devices showed nothing, at every search. The search lists a device it saw
// hours ago that is silent now; the card leaves out a device not heard for 15 minutes (asleep), the message counted it. The message counts what
// the card shows. Addresses, MACs and names are made up.
// Needs jsdom (see check_evidence_ui.js).   from the vedetta/ folder:  node ../tests/ui/check_scan_toast_ui.js [it|en]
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
const TEXT = JSON.parse(fs.readFileSync(path.join(__dirname, "..", "..", "vedetta", "app", "locales", lang, "ha.json"), "utf8"));
const say = (key, n) => {
  const form = n === undefined ? key : (TEXT[key + "_" + new Intl.PluralRules(lang).select(n)] !== undefined ? key + "_" + new Intl.PluralRules(lang).select(n) : key);
  return String(TEXT[form]).replace("{n}", n);
};
const HOSTS = [];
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
      if (url === "/api/scan/quick") b = HOSTS.slice();
      else if (url.startsWith("/api/new-devices")) b = { devices: [] };
      else if (url.startsWith("/api/ha/devices") && !url.includes("/debug")) b = data.devices;
      else if (url.startsWith("/api/ha/summary")) b = data.summary;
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
const snacks = () => Array.from(doc.querySelectorAll("#snacks > *")).map((s) => s.textContent.replace(/\s+/g, " ").trim());
const rows = () => Array.from(doc.querySelectorAll("#card-new .nd-row")).map((r) => r.dataset.ip);
const now = () => Date.now() / 1000;

(async () => {
  await wait(800);
  // a device seen three hours ago, silent since: the search still lists it, the card does not show it
  HOSTS.push({ ip: "192.0.2.169", mac: "02:00:5e:10:01:69", hostname: "localhost", last_seen: now() - 3 * 3600 });
  q("#btn-scan").click();
  await wait(400);
  check(rows().length === 0, "the silent device is not in the card (" + rows().join(",") + ")");
  check(snacks().some((s) => s.includes(say("js.ha.toast.scan_none"))) && !snacks().some((s) => s.includes(say("js.ha.toast.scan_found", 1))),
    "so the message says no new device (" + snacks().join(" | ") + ")");
  // a device that answers now: in the card, and counted
  HOSTS.push({ ip: "192.0.2.170", mac: "3c:22:fb:00:01:70", hostname: "printer", last_seen: now() });
  doc.querySelectorAll("#snacks > *").forEach((s) => s.remove());
  q("#btn-scan").click();
  await wait(400);
  check(JSON.stringify(rows()) === JSON.stringify(["192.0.2.170"]), "the device that answers is in the card (" + rows().join(",") + ")");
  check(snacks().some((s) => s.includes(say("js.ha.toast.scan_found", 1))), "and the message counts one, the one shown (" + snacks().join(" | ") + ")");
  check(errors.length === 0, "no errors in the page" + (errors.length ? ": " + errors.join(" | ").slice(0, 300) : ""));
  fs.rmSync(out, { recursive: true, force: true });
  process.exit(failed ? 1 : 0);
})();
