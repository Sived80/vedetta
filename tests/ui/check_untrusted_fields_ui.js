// SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
// Every text that a device, the network or the person can set is shown, never run, in the fields and windows that
// check_untrusted_text_ui.js does not fill: the web title, the extra attributes and their labels, the port labels, the chip maker, the declared
// brand, the note of the report, the device a card is reached through and the DHCP offers of a server (the roles), the names in the
// overnight digest and in the history of the names, the notify services of the alerts and their last error, the windows to rename, to
// flag and to ignore a device. A hostile string in each of them must appear as characters: no element, attribute or script of its own.
// Needs jsdom (npm install in this folder); without it the check is skipped.
//   from the vedetta/ folder:  node ../tests/ui/check_untrusted_fields_ui.js [it|en]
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

// Each one sets a flag if it ever runs; the attribute forms try to close the quotes of the attribute they land in.
const BAD = ['<img src=x onerror="window.__ran=11">', '"><img src=x onerror="window.__ran=12">', "<script>window.__ran=13</script>",
  "' onfocus='window.__ran=14' autofocus='", '<svg onload="window.__ran=15"></svg>', '</textarea><img src=x onerror="window.__ran=16">'];
const bad = (i) => BAD[i % BAD.length];
const DEVS = data.devices.devices;
DEVS.forEach((d, i) => {
  d.name = bad(i) + " " + i;
  d.title = bad(i + 1);
  d.vendor = bad(i + 2); d.vendor_role = "component";
  d.brand = null; d.brand_declared = bad(i + 3);
  d.focus = true; d.focus_note = bad(i + 4);
  d.attrs = [{ key: "dhcp", label: bad(i + 5), value: bad(i) }, { key: "mdns", label: "mDNS", value: bad(i + 1) }];
  d.ports = [{ label: "80 · " + bad(i + 2), category: "web", confirmed: true }, { label: "8080 · " + bad(i + 3), category: "web", confirmed: false }];
  d.online = true; d.latency_ms = 9;
});
const first = DEVS[0], second = DEVS[1] || DEVS[0];
// the roles: the first card is a DHCP server that hands out hostile values, the second is reached through a hostile repeater
data.summary.roles = { by_ip: { [first.ip]: { dhcp: "dhcp" } }, via: { [second.ip]: { name: bad(1), ip: "192.0.2.9", mac: "02:00:5e:00:00:09" } }, names: {}, types: {},
  dhcp: [{ server: first.ip, router: [bad(2)], dns: [bad(3)], domain: bad(4), lease: bad(5) }], internet: null, network: null };
const DIGEST = { first_window: false, new: [first.id], back: [{ id: second.id, at: 1700000000, away_s: 40 * 86400 }], silent: [], labels: { [first.id]: bad(0), [second.id]: bad(1) }, cards: 2, online: 2 };
const IDS = { changes: [{ ts: 1700000000, field: "name", old: bad(2), new: bad(3), source: "auto" }, { ts: 1699990000, field: "brand", old: bad(4), new: bad(5), source: "mdns" }] };
const SENT = { services: ["notify." + bad(0), "notify." + bad(1)], waiting: 0, last: { ["notify." + bad(0)]: { at: 1700000000, ok: false, error: bad(2) } } };
const CFG = { enabled: true, order: [{ service: "notify." + bad(0), delay_s: 0 }, { service: "notify." + bad(1), delay_s: 300 }], ha_events: false };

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
    win.HTMLElement.prototype.scrollIntoView = function () {};
    win.fetch = (url, opts) => {
      const method = (opts && opts.method) || "GET";
      let body = {};
      if (url.startsWith("/api/sentinel/services")) body = SENT;
      else if (url.startsWith("/api/sentinel") && method === "GET") body = CFG;
      else if (url.startsWith("/api/ha/digest")) body = DIGEST;
      else if (url.startsWith("/api/ha/identity/")) body = IDS;
      else if (url.startsWith("/api/ha/quality/")) body = { samples: 0 };
      else if (url.startsWith("/api/ha/recurrence/")) body = { class: "unknown" };
      else if (url.includes("/evidence")) body = { name: { basis: "unknown", certainty: 0, rejected: [] }, brand: { basis: "none", certainty: 0, rejected: [] }, group: { basis: "none", certainty: 0, rejected: [], clues: [], value: "generic" } };
      else if (url.startsWith("/api/ha/devices") && !url.includes("/debug")) body = data.devices;
      else if (url.startsWith("/api/ha/summary")) body = data.summary;
      else if (url.startsWith("/api/ha/logbook")) body = data.logbook;
      else if (url.startsWith("/api/ha/history?")) body = data.history_all;
      else if (url.startsWith("/api/ha/history/")) { const id = url.split("/")[4].split("?")[0]; body = Object.assign({ device_id: id }, url.includes("hours=168") ? data.history_7d[id] : data.history_all.devices[id]); }
      return Promise.resolve({ ok: true, status: 200, headers: { get: () => null }, blob: () => Promise.resolve(new win.Blob([""])), json: () => Promise.resolve(body), text: () => Promise.resolve(JSON.stringify(body)) });
    };
    win.EventSource = class { constructor() { this.l = {}; setTimeout(() => this.onopen && this.onopen(), 5); } addEventListener(n, f) { this.l[n] = f; } close() {} };
    win.requestAnimationFrame = (f) => setTimeout(() => f(win.performance.now()), 0);
  },
});
const win = dom.window, doc = win.document;
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const q = (s) => doc.querySelector(s), qa = (s) => Array.from(doc.querySelectorAll(s));
let failed = 0;
function check(cond, msg) { if (cond) console.log("ok:", msg); else { failed++; console.log("FAILED:", msg); } }
// Anything the hostile strings could have made: an img with src "x", a script, an svg, or any element with an on... attribute that holds "__ran".
const injected = () => qa("img[src='x'], svg[onload], script").filter((el) => /__ran/.test(el.outerHTML) || /__ran/.test(el.textContent)).length +
  qa("*").filter((el) => Array.from(el.attributes).some((a) => /^on/i.test(a.name) && /__ran/.test(a.value))).length;
const shows = (el, text) => !!el && el.textContent.includes(text);
const dlg = () => q("dialog[open]");

(async () => {
  await wait(1200);
  check(injected() === 0, "the page builds no element from the fields of the devices");
  check(doc.body.textContent.includes(bad(0)) || doc.body.textContent.includes(bad(1)), "the names in the overnight digest are shown as characters");
  // the sheet of the first device: title, attributes and their labels, ports, chip maker, declared brand, the DHCP offers it gives
  const tile = q('.tile[data-id="' + first.id + '"]');
  check(!!tile, "the card of the first device is on the page");
  if (tile) { tile.click(); await wait(700); }
  const sheet = dlg();
  check(!!sheet, "its sheet opens");
  const more = sheet && sheet.querySelector("#attr-more");
  if (more) { more.open = true; more.dispatchEvent(new win.Event("toggle")); await wait(50); }
  check(shows(sheet, bad(5)) && shows(sheet, bad(0)), "an attribute and its label are shown as characters");
  check(shows(sheet, bad(2)), "the port label, the chip maker or the DHCP offers are shown as characters");
  check(shows(sheet, bad(3)), "the declared brand is shown as characters");
  check(injected() === 0, "the sheet builds no element from them");
  // the windows of the sheet that carry a name or a note: rename, flag (note of the report), ignore (the name in the title)
  for (const act of ["rename", "focus"]) {
    const b = sheet && sheet.querySelector('[data-act="' + act + '"]');
    if (b) { b.click(); await wait(250); }
    check(!!b, "the sheet has the button " + act);
    check(injected() === 0, "the window " + act + " builds no element from the name or the note");
    qa("dialog[open]").forEach((d) => { const back = d.querySelector('[data-act="back"]'); if (back) back.click(); });
    await wait(200);
  }
  const menuBtn = dlg() && dlg().querySelector('[data-act="card-menu"]');
  if (menuBtn) { menuBtn.click(); await wait(150); }
  const ign = q('[data-act="ignore"]');
  if (ign) { ign.click(); await wait(250); }
  check(!!ign, "the menu of the card has «Ignore device»");
  check(shows(dlg(), first.name), "the window to ignore names the device as characters");
  check(injected() === 0, "the window to ignore builds no element from the name");
  qa("dialog[open]").forEach((d) => d.close());
  await wait(100);
  // the card reached through a hostile repeater
  const t2 = q('.tile[data-id="' + second.id + '"]');
  if (t2 && t2 !== tile) { t2.click(); await wait(600); check(shows(dlg(), bad(1)), "the device it is reached through is shown as characters"); qa("dialog[open]").forEach((d) => d.close()); }
  check(injected() === 0, "the second sheet builds no element from the repeater");
  // the alerts: hostile notify services and the error of their last try
  q("#btn-menu").click(); await wait(120);
  const al = q("#menu [data-alerts]");
  check(!!al, "the menu has the alerts");
  if (al) { al.click(); await wait(400); }
  check(doc.body.textContent.includes(bad(1)), "the notify services are shown as characters");
  check(injected() === 0, "the alerts build no element from the services or their error");
  for (const el of qa("*")) { el.dispatchEvent(new win.Event("mouseover", { bubbles: true })); el.dispatchEvent(new win.Event("focus")); }
  await wait(50);
  check(win.__ran === undefined, "nothing the devices, the network or the person wrote has run (" + win.__ran + ")");
  check(errors.length === 0, "no error on the page" + (errors.length ? ": " + errors[0] : ""));
  console.log(failed ? "FAILED: " + failed : "ALL OK");
  process.exit(failed ? 1 : 0);
})();
