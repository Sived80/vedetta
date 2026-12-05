// SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
// #97 case 2: a row of the new devices whose MAC was seen behind a card that still exists says «Probably an old MAC of <card>», and «Add all»
// leaves it out (it can still be added by its own +). Addresses, MACs and names are made up.
// Needs jsdom (see check_evidence_ui.js).   from the vedetta/ folder:  node ../tests/ui/check_old_mac_ui.js [it|en]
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
const now = () => Date.now() / 1000;
const HOSTS = [
  { ip: "192.0.2.48", mac: "02:00:5e:10:00:25", hostname: "", last_seen: now(), old_mac_of: { id: "d1", name: "Kitchen laptop" } },
  { ip: "192.0.2.70", mac: "3c:22:fb:00:01:70", hostname: "printer", last_seen: now() },
];
const deep = [];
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
      if (url === "/api/scan/deep") { deep.push(JSON.parse(opts.body)); return new Promise(() => {}); }      // the analysis never ends here: only what was asked counts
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
const sub = (ip) => { const r = q('#card-new .nd-row[data-ip="' + ip + '"] .nd-sub'); return r ? r.textContent.replace(/\s+/g, " ").trim() : null; };

(async () => {
  await wait(800);
  q("#btn-scan").click();
  await wait(400);
  const said = String(TEXT["js.ha.new.old_mac"] || "?").replace("{name}", "Kitchen laptop");
  check(sub("192.0.2.48") !== null && sub("192.0.2.48").includes(said), "the row says it is probably an old MAC of the card (" + sub("192.0.2.48") + ")");
  check(sub("192.0.2.70") !== null && !sub("192.0.2.70").includes("Kitchen laptop"), "a plain row says nothing of the kind");
  check(!!q('#card-new [data-add-ip="192.0.2.48"]'), "it can still be added by its own +");
  q("#card-new [data-add-all]").click();
  await wait(300);
  const asked = [].concat.apply([], deep.map((b) => b.ips || []));
  check(asked.includes("192.0.2.70") && !asked.includes("192.0.2.48"), "Add all leaves the old MAC out (" + asked.join(",") + ")");
  check(errors.length === 0, "no errors in the page" + (errors.length ? ": " + errors.join(" | ").slice(0, 300) : ""));
  fs.rmSync(out, { recursive: true, force: true });
  process.exit(failed ? 1 : 0);
})();
