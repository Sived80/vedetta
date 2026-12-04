// SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
// The finer kind of a card (its icon) chosen by hand: the row «Device» of the card opens a menu with a search field (the smart home group alone
// has some sixty kinds) that offers the kinds of the card's group, its family first; typing narrows the list, Enter takes the only one left,
// and the choice is saved and shown at once (the icon of the tile). Needs jsdom (see check_evidence_ui.js).
//   from the vedetta/ folder:  node ../tests/ui/check_kind_ui.js [it|en]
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
const LOCALE = JSON.parse(fs.readFileSync(path.join(__dirname, "..", "..", "vedetta", "app", "locales", lang, "ha.json"), "utf8"));
const KINDS = JSON.parse(fs.readFileSync(path.join(__dirname, "..", "..", "vedetta", "app", "data", "device_kinds.json"), "utf8")).kinds;
// the catalog as GET /api/ha/kinds gives it (ha_data.kind_catalog): the groups of the smart home merged into "iot"
const HOME = ["climate", "appliance", "energy", "security", "cover", "water"];
const FAM = { light: "lights", ledstrip: "lights", plug: "lights", dimmer: "lights", switch: "lights", temperature: "climate", humidity: "climate" };
const catalog = KINDS.map((k) => ({ id: k.id, group: HOME.includes(k.group) ? "iot" : k.group, family: k.group === "climate" ? "climate" : (FAM[k.id] || null), icon: k.icon }));

// invented devices: two air conditioners recognised in two ways, and a router
const base = data.devices.devices[0];
const list = data.devices.devices;
function add(id, extra) {
  list.push(Object.assign({}, base, { id: id, name: "Dev " + id, ip: "192.0.2." + (30 + list.length), mac: "02:00:00:00:00:" + (30 + list.length), family_user: null,
    type_user: null, kind_user: null, brand: null, vendor: null, logo: null }, extra));
}
add("ac1", { type: "iot", family: "climate", kind: "thermostat", icon: "thermostat" });
add("ac2", { type: "iot", family: "other", kind: null, icon: null });
add("gen1", { type: "generic", family: null, kind: null, icon: null });
add("pr1", { type: "printer", family: "printers", kind: "printer", icon: "printer" });

const posted = [];
let kindReads = 0;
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
      if (opts && opts.method === "POST") posted.push({ url, body: JSON.parse(opts.body || "{}") });
      const ok = (b) => Promise.resolve({ ok: true, status: 200, headers: { get: () => null }, blob: () => Promise.resolve(new win.Blob([""])), json: () => Promise.resolve(b), text: () => Promise.resolve(JSON.stringify(b)) });
      let b = {};
      if (url.startsWith("/api/ha/kinds")) { kindReads++; b = { kinds: catalog }; }
      else if (url.startsWith("/api/settings")) b = { alerts: true, poll_interval: 30, miss_limit: 3, phone_hold_ha: true, group_order: [] };
      else if (url.includes("/evidence")) b = { name: { basis: "unknown", certainty: 0, rejected: [] }, brand: { basis: "none", certainty: 0, rejected: [] }, group: { basis: "none", certainty: 0, rejected: [], clues: [], value: "iot" } };
      else if (url.startsWith("/api/ha/devices") && !url.includes("/debug")) b = data.devices;
      else if (url.startsWith("/api/ha/summary")) b = data.summary;
      else if (url.startsWith("/api/ha/logbook")) b = data.logbook;
      else if (url.startsWith("/api/ha/history?")) b = data.history_all;
      else if (url.includes("/override")) b = { ok: true };
      return ok(b);
    };
    win.EventSource = class { constructor() { setTimeout(() => this.onopen && this.onopen(), 5); } addEventListener() {} close() {} };
    win.requestAnimationFrame = (f) => setTimeout(() => f(win.performance.now()), 0);
  },
});
const win = dom.window, doc = win.document;
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
let failed = 0;
function check(cond, msg) { if (cond) console.log("ok:", msg); else { failed++; console.log("FAILED:", msg); } }
const tileIcon = (id) => { const p = doc.querySelector('#groups .tile[data-id="' + id + '"] .ic path'); return p ? p.getAttribute("d") : ""; };
const PATH = (name) => win.VedettaIcons.paths[name];
const type = async (input, text) => { input.value = text; input.dispatchEvent(new win.Event("input", { bubbles: true })); await wait(20); };
const shown = (dlg) => [...dlg.querySelectorAll(".kind-menu [data-kind]")].filter((b) => !b.hidden).map((b) => b.dataset.kind);

(async () => {
  await wait(900);
  check(tileIcon("ac1") === PATH("thermostat"), "before: the first air conditioner shows the thermostat it was recognised as");
  doc.querySelector('#groups .tile[data-id="ac2"]').click();
  await wait(150);
  const dlg = doc.getElementById("more");
  const btn = dlg.querySelector('[data-act="kind-menu"]');
  const row = btn && btn.closest(".attr");
  check(!!btn && row.textContent.indexOf(LOCALE["js.ha.attr.kind"]) >= 0 && row.textContent.indexOf(LOCALE["js.ha.kind.none"]) >= 0, "the card has the row of its kind, «not recognised» for now");
  btn.click();
  await wait(60);
  const menu = dlg.querySelector(".kind-menu");
  const input = menu && menu.querySelector("input[type=search]");
  check(!!menu && !!input && doc.activeElement === input, "the menu opens with the search field, ready to type");
  const all = shown(dlg);
  const home = catalog.filter((k) => k.group === "iot").map((k) => k.id);
  check(all[0] === "" && all.length === home.length + 1 && home.every((id) => all.includes(id)) && !all.includes("laptop"), "Auto and the kinds of the smart home group only: " + (all.length - 1));
  await type(input, LOCALE["js.ha.kind.aircon"].slice(0, 5));
  const few = shown(dlg);
  check(few.includes("aircon") && few.length < 6 && !few.includes(""), "typing narrows the list: " + few.join());
  await type(input, "zzzz");
  check(shown(dlg).length === 0 && !menu.querySelector(".kind-none").hidden, "nothing matches: the menu says so");
  await type(input, LOCALE["js.ha.kind.aircon"]);
  check(shown(dlg).join() === "aircon", "the full name leaves one kind");
  input.dispatchEvent(new win.KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
  await wait(120);
  const last = posted[posted.length - 1];
  check(last && /\/api\/devices\/ac2\/override$/.test(last.url) && JSON.stringify(last.body) === '{"kind":"aircon"}', "Enter takes it and it is saved: " + JSON.stringify(last));
  check(!dlg.querySelector(".kind-menu"), "the menu closes");
  check(tileIcon("ac2") === PATH("air-conditioner"), "the tile shows the air conditioner at once");
  const row2 = dlg.querySelector('[data-act="kind-menu"]').closest(".attr");
  check(row2.textContent.indexOf(LOCALE["js.ha.kind.aircon"]) >= 0 && row2.textContent.indexOf(LOCALE["js.ha.type.manual"]) >= 0, "the row says the kind and that it was set by hand");

  // the other one, from the list with a click; the menu marks the choice, Auto gives it back
  dlg.querySelector('[data-act="close"]').click();
  await wait(60);
  doc.querySelector('#groups .tile[data-id="ac1"]').click();
  await wait(150);
  dlg.querySelector('[data-act="kind-menu"]').click();
  await wait(60);
  const first = shown(dlg).slice(1, 11);
  check(first.every((id) => catalog.find((k) => k.id === id).family === "climate"), "the kinds of the card's family come first: " + first.join());
  dlg.querySelector('.kind-menu [data-kind="aircon"]').click();
  await wait(120);
  check(tileIcon("ac1") === PATH("air-conditioner"), "two air conditioners, one icon");
  dlg.querySelector('[data-act="kind-menu"]').click();
  await wait(60);
  check(dlg.querySelector('.kind-menu [data-kind="aircon"]').getAttribute("aria-checked") === "true", "the menu marks the kind chosen");
  dlg.querySelector('.kind-menu [data-kind=""]').click();
  await wait(120);
  check(JSON.stringify(posted[posted.length - 1].body) === '{"kind":null}', "Auto goes back to the kind recognised");
  check(kindReads === 1, "the catalog is read once: " + kindReads);

  // a group with a handful of kinds: the list alone, no search field
  dlg.querySelector('[data-act="close"]').click();
  await wait(60);
  doc.querySelector('#groups .tile[data-id="pr1"]').click();
  await wait(150);
  dlg.querySelector('[data-act="kind-menu"]').click();
  await wait(60);
  const few2 = shown(dlg);
  check(few2.join() === ",printer,printer3d,scanner" && !dlg.querySelector(".kind-menu input"), "a printer: Auto and the three kinds of its group, no search field: " + few2.join());
  dlg.querySelector('.kind-menu [data-kind="printer3d"]').click();
  await wait(120);
  check(JSON.stringify(posted[posted.length - 1].body) === '{"kind":"printer3d"}', "chosen with a click");

  // a card outside the groups has no kind to choose
  dlg.querySelector('[data-act="close"]').click();
  await wait(60);
  doc.querySelector('#groups .tile[data-id="gen1"]').click();
  await wait(150);
  check(dlg.hasAttribute("open") && !dlg.querySelector('[data-act="kind-menu"]'), "an «other» card has no kind picker");
  check(errors.length === 0, "no error in the page: " + errors.join(" | "));
  console.log(failed ? "FAILED: " + failed : "ALL OK");
  process.exit(failed ? 1 : 0);
})();
