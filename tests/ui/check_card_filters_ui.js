// SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
// The filters of the cards asked in #90 and #93: a chip «Flagged» and a chip «To analyse» (only while some device is one of them), a click on a
// brand of the legend (a second click clears it, «Other» shows the remaining brands), all combined with the other filters; the export window
// names the flagged devices. Needs jsdom (see check_evidence_ui.js). Made-up devices only.
//   from the vedetta/ folder:  node ../tests/ui/check_card_filters_ui.js [it|en]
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
const D = data.devices.devices;
// ten more devices, one brand each: with the three of the sample there are more brands than colours, so «Other» appears
const BRANDS = ["Acme", "Brightly", "Corvo", "Dunelight", "Ember", "Fiorino", "Gelso", "Halden", "Iride", "Juno"];
BRANDS.forEach(function (b, i) {
  D.push(Object.assign({}, D[1], { id: "x" + i, name: "Device " + b, ip: "10.40.0." + (50 + i), mac: null, brand: b, focus: false }));
});
D[0].brand = D[1].brand;             // two cards of the same brand
const SAME = D[1].brand;

const errors = [];
const vc = new VirtualConsole();
vc.on("jsdomError", (e) => errors.push("jsdomError: " + ((e.detail && e.detail.stack) || e.message)));
vc.on("error", (e) => errors.push("console.error: " + e));
const sources = [];
const dom = new JSDOM(html, {
  runScripts: "dangerously", pretendToBeVisual: true, virtualConsole: vc, url: "http://localhost/ha?lang=" + lang,
  beforeParse(win) {
    win.HTMLDialogElement.prototype.showModal = function () { this.setAttribute("open", ""); };
    win.HTMLDialogElement.prototype.close = function () { this.removeAttribute("open"); this.dispatchEvent(new win.Event("close")); };
    win.matchMedia = () => ({ matches: false, addListener() {}, addEventListener() {} });
    win.HTMLElement.prototype.animate = function () { const a = { finish() { this.onfinish && this.onfinish(); }, cancel() {}, onfinish: null }; setTimeout(() => a.finish(), 0); return a; };
    win.fetch = (url) => {
      let body = {};
      if (url.startsWith("/api/ha/devices") && !url.includes("/debug")) body = data.devices;
      else if (url.startsWith("/api/ha/summary")) body = data.summary;
      else if (url.startsWith("/api/ha/logbook")) body = data.logbook;
      else if (url.startsWith("/api/ha/history?")) body = data.history_all;
      else if (url.startsWith("/api/ha/history/")) { const id = url.split("/")[4].split("?")[0]; body = Object.assign({ device_id: id }, url.includes("hours=168") ? data.history_7d[id] : data.history_all.devices[id]); }
      return Promise.resolve({ ok: true, status: 200, headers: { get: () => null }, blob: () => Promise.resolve(new win.Blob([""])), json: () => Promise.resolve(body) });
    };
    win.EventSource = class {
      constructor(url) { this.url = url; this.l = {}; sources.push(this); setTimeout(() => this.onopen && this.onopen(), 5); }
      addEventListener(n, f) { this.l[n] = f; } close() {}
      emit(n, obj) { this.l[n]({ data: JSON.stringify(obj) }); }
    };
    win.requestAnimationFrame = (f) => setTimeout(() => f(win.performance.now()), 0);
  },
});
const win = dom.window, doc = win.document;
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const q = (s) => doc.querySelector(s), qa = (s) => Array.from(doc.querySelectorAll(s));
let failed = 0;
function check(cond, msg) { if (cond) console.log("ok:", msg); else { failed++; console.log("FAILED:", msg); } }
const shown = () => qa(".tile[data-id]").map((e) => e.dataset.id).sort();
const setDevice = async (id, patch) => {
  const d = D.find((x) => x.id === id);
  Object.assign(d, patch);
  sources[sources.length - 1].emit("device", { type: "device", rev: 100 + Math.random(), device: Object.assign({}, d) });
  await wait(80);
};
const chip = (k) => q('#mark-chips [data-mark="' + k + '"]');
const brand = (b) => q('#brands [data-brand="' + b + '"]');
const restRow = () => q("#brands [data-rest]");

(async () => {
  await wait(900);
  if (errors.length) console.log("boot errors:", errors.join(" | ").slice(0, 600));
  const all = D.map((d) => d.id).sort();
  check(JSON.stringify(shown()) === JSON.stringify(all), "all the cards at the start: " + shown().length);

  // --- «Flagged» and «To analyse» are not there while no device is one of them
  check(q("#mark-chips") && q("#mark-chips").hidden, "nothing flagged, everything analysed: no chip");

  // --- flagged
  await setDevice("d2", { focus: true });
  await setDevice("x3", { focus: true });
  check(!q("#mark-chips").hidden && chip("focus") && chip("focus").textContent.includes("2"), "two flagged: the chip says 2");
  check(chip("focus").textContent.includes(IT ? "Segnalati" : "Flagged"), "its name: " + (chip("focus") && chip("focus").textContent));
  chip("focus").click();
  await wait(80);
  check(JSON.stringify(shown()) === JSON.stringify(["d2", "x3"]), "a click shows only the flagged cards: " + shown());
  check(chip("focus").getAttribute("aria-pressed") === "true", "and the chip stays pressed");
  // it combines with Online / Offline
  await setDevice("x3", { online: false });
  q('[data-badge="online"]').click();
  await wait(80);
  check(JSON.stringify(shown()) === JSON.stringify(["d2"]), "flagged + Online: only the flagged one that is online: " + shown());
  q('[data-badge="all"]').click();
  await wait(80);
  check(JSON.stringify(shown()) === JSON.stringify(all), "«All» shows everything again, the flagged filter too: " + shown().length);
  check(chip("focus").getAttribute("aria-pressed") === "false", "and the chip is released");
  await setDevice("x3", { online: true });

  // --- to analyse: same rule as the badge of the deep search (online, never searched, may be searched)
  await setDevice("x5", { scanned_at: null, deep_empty_at: null });
  await setDevice("x6", { scanned_at: null, deep_empty_at: null, deep_ok: false, deep_why: "watch" });       // only watched: never
  check(chip("pending") && chip("pending").textContent.includes("1"), "one device to analyse (the one only watched does not count)");
  check(chip("pending").textContent.includes(IT ? "Da analizzare" : "To analyse"), "its name: " + chip("pending").textContent);
  chip("pending").click();
  await wait(80);
  check(JSON.stringify(shown()) === JSON.stringify(["x5"]), "a click shows which one: " + shown());
  chip("pending").click();
  await wait(80);
  check(shown().length === all.length, "a second click clears it");
  // chosen, then the last one gets analysed: the chip stays (with 0) so it can be turned off
  chip("pending").click();
  await wait(80);
  await setDevice("x5", { scanned_at: Date.now() / 1000 });
  check(chip("pending") && chip("pending").textContent.includes("0") && shown().length === 0, "analysed while chosen: the chip stays, at 0, until it is turned off");
  chip("pending").click();
  await wait(80);
  check(!chip("pending") && shown().length === all.length, "turned off: it goes away and all the cards come back");

  // --- brands: a click on a brand of the legend
  check(brand(SAME) && brand(SAME).textContent.includes("2"), "the legend has a row per brand, with its count");
  brand(SAME).click();
  await wait(80);
  check(JSON.stringify(shown()) === JSON.stringify(["d1", "d2"]), "a click on a brand shows only its cards: " + shown());
  check(brand(SAME).classList.contains("on") && brand(SAME).getAttribute("aria-pressed") === "true", "the chosen brand stays marked");
  check(q("#brands").classList.contains("picked"), "and the legend stays open while it is chosen");
  // with the flagged chip: both apply
  chip("focus").click();
  await wait(80);
  check(JSON.stringify(shown()) === JSON.stringify(["d2"]), "brand + flagged: both apply: " + shown());
  chip("focus").click();
  await wait(80);
  brand(SAME).click();
  await wait(80);
  check(shown().length === all.length && !q("#brands").classList.contains("picked"), "a second click on the brand clears it");

  // --- «Other»: the brands after the first eight
  const other = restRow();
  check(!!other, "more brands than colours: there is «Other»");
  const hiddenBrand = BRANDS.find((b) => !brand(b));
  check(!!hiddenBrand, "some brand is only inside «Other»: " + hiddenBrand);
  other.click();
  await wait(40);
  check(!!brand(hiddenBrand), "a click on «Other» shows the remaining brands");
  brand(hiddenBrand).click();
  await wait(80);
  const id = D.find((d) => d.brand === hiddenBrand).id;
  check(JSON.stringify(shown()) === JSON.stringify([id]), "one of them can be chosen: " + shown());
  restRow().click();       // «Other» closed: the chosen brand stays in sight
  await wait(40);
  check(brand(hiddenBrand) && brand(hiddenBrand).classList.contains("on"), "the chosen brand stays in sight even with «Other» closed");
  // a tap on the block, outside the rows, only opens and closes the legend (touch screens)
  q("#brands .brands-title").click();
  await wait(20);
  check(JSON.stringify(shown()) === JSON.stringify([id]), "a tap outside the rows does not change the filter");
  brand(hiddenBrand).click();
  await wait(80);
  check(shown().length === all.length, "cleared");

  // --- the empty view clears these filters too
  brand(SAME).click();
  await wait(60);
  q('[data-badge="offline"]').click();
  await wait(80);
  const empty = q("[data-empty]");
  check(shown().length === 0 && !!empty, "a brand with no offline card: the empty view");
  if (empty) { empty.click(); await wait(80); }
  check(shown().length === all.length && !q("#brands").classList.contains("picked"), "its button clears the brand too");

  // --- the export window names the flagged devices
  q("#btn-menu").click();
  await wait(40);
  q("[data-export]").click();
  await wait(150);
  const names = q(".xp-flag .xp-names");
  check(!!names && names.textContent.includes(D[1].name) && names.textContent.includes("Device Dunelight"), "the export window names the flagged devices: " + (names && names.textContent));
  check(errors.length === 0, "no error in the page: " + errors.join(" | ").slice(0, 300));
  console.log(failed ? "FAILED: " + failed : "ALL OK");
  process.exit(failed ? 1 : 0);
})();
