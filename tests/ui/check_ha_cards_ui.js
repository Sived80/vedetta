// SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
// The two cards of the Home Assistant integration (integration/vedetta/frontend), in jsdom with a fake `hass`: they ask "vedetta/cards"
// once for both, draw the overview blocks in the chosen order, the radar with the same model as the page (networks as hubs, the access
// point as an inner hub, the router in the middle, quiet devices folded into "+N"), the strip of a tapped device with its more-info,
// the texts in the language of Home Assistant, the native sizes (getGridOptions) and the editor. Invented data only.
//   node tests/ui/check_ha_cards_ui.js
const fs = require("fs");
const os = require("os");
const path = require("path");
const { pathToFileURL } = require("url");
const { JSDOM } = require("jsdom");

let failed = 0;
function check(cond, msg) { if (cond) console.log("ok:", msg); else { failed++; console.log("FAILED:", msg); } }

const SRC = path.join(__dirname, "..", "..", "vedetta", "integration", "vedetta", "frontend");
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "vedetta-cards-"));
fs.readdirSync(SRC).forEach(function (f) { fs.copyFileSync(path.join(SRC, f), path.join(tmp, f)); });
fs.writeFileSync(path.join(tmp, "package.json"), '{"type":"module"}');

const dom = new JSDOM("<!doctype html><html lang='it'><body></body></html>", { pretendToBeVisual: true, url: "http://ha.test/lovelace/0" });
const w = dom.window;
["window", "document", "HTMLElement", "customElements", "CustomEvent", "Node", "Event"].forEach(function (k) { global[k] = k === "window" ? w : w[k]; });
global.history = w.history;
global.getComputedStyle = w.getComputedStyle;

const NOW = Date.now() / 1000;
function dev(id, ip, type, extra) { return Object.assign({ id: id, name: "Device " + id, ip: ip, type: type, icon: null, online: true, last_seen: NOW, watch: false, mobile: false, latency_ms: 5, net: ip.startsWith("10.20.") ? "10.20.0.0/24" : "192.168.50.0/24" }, extra || {}); }
function data(n) {
  const devices = [dev("gw", "192.168.50.1", "router"), dev("ap", "192.168.50.2", "router", { name: "Access point" }),
    dev("pc", "192.168.50.10", "pc", { uid: "vedetta_pc", entity_id: "device_tracker.device_pc" }),
    dev("cam", "10.20.0.31", "camera", { online: false, last_seen: NOW - 720, watch: true }),
    dev("plug", "10.20.0.44", "iot", { online: false, last_seen: NOW - 3 * 86400 }),
    dev("phone", "192.168.50.20", "phone", { mobile: true, online: false, last_seen: NOW - 600 })];
  for (let i = 0; i < (n || 0); i++) devices.push(dev("x" + i, "10.20.1." + (i % 250 + 1), "iot", { net: "10.20.0.0/24" }));
  return {
    version: "1.2.3", panel: "/local_vedetta",
    summary: { total: devices.length, online: devices.filter((d) => d.online).length, offline: 3, mobile_online: 0, latency_avg_ms: 7.4, new: 1, searching: false },
    networks: [{ cidr: "192.168.50.0/24", name: "Home", main: true, total: 4, online: 4 }, { cidr: "10.20.0.0/24", name: "IoT", main: false, total: 2 + (n || 0), online: n || 0 }],
    gateway: "192.168.50.1", via: { "192.168.50.20": "192.168.50.2" }, devices: devices,
    new_devices: [{ ip: "192.168.50.77", name: "unknown-host", brand: "Example Corp", first_seen: NOW - 300 }],
    events: [{ ts: NOW - 60, kind: "presence", name: "Device cam", online: false, message: "offline" }, { ts: NOW - 120, kind: "event", message: "Search finished" }],
    type_icons: { router: "router-wireless", pc: "laptop", phone: "cellphone", camera: "cctv", iot: "chip", generic: "devices" },
    icons: { lan: "M1 1h22v22H1z", "router-wireless": "M2 2h20v20H2z", laptop: "M3 3h18v18H3z", cctv: "M4 4h16v16H4z", chip: "M5 5h14v14H5z", devices: "M6 6h12v12H6z", earth: "M7 7h10v10H7z", cellphone: "M8 8h8v8H8z" },
  };
}

function fakeHass(answer, lang, admin) {
  const calls = [];
  return { calls: calls, language: lang || "it", locale: { language: lang || "it" }, user: { name: "Someone", is_admin: admin !== false },
    callWS: function (msg) { calls.push(msg); return typeof answer === "function" ? answer(msg) : Promise.resolve(answer); } };
}

const tick = () => new Promise((r) => setTimeout(r, 0));

(async function () {
  await import(pathToFileURL(path.join(tmp, "vedetta-cards.js")).href);
  const store = await import(pathToFileURL(path.join(tmp, "vedetta-store.js")).href);
  const radar = await import(pathToFileURL(path.join(tmp, "vedetta-radar.js")).href);

  // a fake ha-icon that draws an <svg> of its own (no shadow root): the radar must still find its map, not an icon
  customElements.define("ha-icon", class extends w.HTMLElement { connectedCallback() { this.innerHTML = '<svg viewBox="0 0 24 24"></svg>'; } });
  check(customElements.get("vedetta-overview-card") && customElements.get("vedetta-radar-card") && customElements.get("vedetta-overview-card-editor"), "the three elements are defined");
  check(w.customCards.length === 2 && w.customCards.every((c) => c.preview && c.name.startsWith("Vedetta")), "both cards are in the card picker, in the language of the page");
  check(fs.readFileSync(path.join(SRC, "studio-layout.js"), "utf8") === fs.readFileSync(path.join(__dirname, "..", "..", "vedetta", "app", "frontend", "ha", "js", "studio-layout.js"), "utf8"),
    "the geometry of the radar is the page's own file, byte for byte");

  // ---- the texts: the same keys in the 6 languages, the plural forms each language needs, the same {placeholders}
  const T = (await import(pathToFileURL(path.join(tmp, "vedetta-texts.js")).href)).TEXTS;
  const langs = Object.keys(T).sort();
  check(langs.join() === "cs,de,en,fr,it,ru", "six languages");
  const same = langs.every((l) => Object.keys(T[l]).sort().join() === Object.keys(T.en).sort().join());
  check(same, "the same keys in every language");
  const holes = (v) => (JSON.stringify(v).match(/\{\w+\}/g) || []).sort().filter((x, i, a) => a.indexOf(x) === i).join();
  check(langs.every((l) => Object.keys(T.en).every((k) => holes(T[l][k]) === holes(T.en[k]))), "the same placeholders");
  const forms = { cs: ["one", "few", "many", "other"], ru: ["one", "few", "many", "other"] };
  check(langs.every((l) => Object.keys(T.en).every((k) => typeof T[l][k] !== "object" || (forms[l] || ["one", "other"]).every((f) => T[l][k][f]))), "the plural forms of each language");
  check(!JSON.stringify(T.it).toLowerCase().includes("riscansione"), "no forbidden word");

  // ---- one request for two cards
  const hass = fakeHass(data(0));
  const ov = document.createElement("vedetta-overview-card"), rd = document.createElement("vedetta-radar-card");
  ov.setConfig({ type: "custom:vedetta-overview-card", blocks: ["events", "counts", "offline", "networks", "new", "latency"] });
  rd.setConfig({ type: "custom:vedetta-radar-card" });
  document.body.append(ov, rd);
  ov.hass = hass;
  rd.hass = hass;
  await tick(); await tick();
  check(hass.calls.filter((c) => c.type === "vedetta/cards").length === 1, "two cards on the screen: one request");
  check(hass.calls[0].lang === "it", "the data is asked in the language of Home Assistant");

  // ---- overview
  const o = ov.shadowRoot;
  check(o.querySelector("ha-card") !== null, "the overview is an ha-card (the theme of Home Assistant)");
  const heads = Array.from(o.querySelectorAll("h3")).map((h) => h.textContent.split(" ·")[0]);
  check(heads.join("|") === "Ultimi eventi|Offline adesso|Reti|Nuovi dispositivi|Latenza media", "the blocks in the order of the editor: " + heads.join("|"));
  check(o.querySelector(".tiles") && o.querySelector(".tiles").textContent.includes("offline"), "the counters");
  const offline = Array.from(o.querySelectorAll("section .row .strong")).map((e) => e.textContent);
  check(offline[0] === "Device cam" && offline.indexOf("Device phone") < 0, "offline now: the followed device first, phones left out");
  check(o.textContent.includes("Device cam: offline"), "an event online/offline names its device");
  check(o.textContent.includes("1 non risponde") || o.textContent.includes("0 di 2"), "a network with devices not answering says so");
  check(o.textContent.includes("il più lento"), "the latency names the slowest device");
  let opened = null;
  w.addEventListener("location-changed", function () { opened = w.location.pathname; });
  o.querySelector("[data-open]").click();
  check(opened === "/local_vedetta", "Open in Vedetta goes to the page of the app inside Home Assistant");
  check(JSON.stringify(ov.getGridOptions()) === JSON.stringify({ columns: 12, min_columns: 6 }), "overview: native width, height follows the blocks");

  // the button Check now
  o.querySelector("[data-check]").click();
  await tick();
  check(hass.calls.some((c) => c.type === "vedetta/check"), "Check now asks for a check cycle");
  check(o.querySelector("[data-check]").disabled, "the button waits while the check runs");

  // ---- radar
  const r = rd.shadowRoot, svg = r.querySelector("svg.map");
  check(svg && r.querySelector("ha-card"), "the radar is drawn in an ha-card");
  check(r.querySelectorAll(".hub").length === 2, "one hub per network");
  check(r.querySelector('.dev.infra[data-dev="ap"]') !== null, "the access point is an inner hub");
  check(r.querySelector('.dev.router[data-dev="gw"]') !== null && r.querySelectorAll('[data-dev="gw"]').length === 1, "the router is the centre, not a dot");
  check(r.querySelector('[data-dev="cam"] .alert') !== null, "a followed device offline has the red badge");
  check(r.querySelector('[data-dev="cam"]').classList.contains("recent") && r.querySelector('[data-dev="plug"]').classList.contains("off"), "the rings: seen in the last day / offline");
  check(r.querySelector(".c1") && r.querySelector(".c2"), "each network has its colour");
  const m = radar.radarModel(data(0), {});
  check(m.hubs["dev:ap"] && m.devices.find((x) => x.key === "dev:phone").hub === "dev:ap", "a device behind the access point hangs from it");
  rd.shadowRoot.querySelector('[data-dev="pc"]').dispatchEvent(new w.MouseEvent("click", { bubbles: true }));
  check(r.querySelector(".tip").textContent.includes("Device pc") && r.querySelector(".tip [data-entity]"), "a tap on a device: its strip, with Details");
  let more = null;
  rd.addEventListener("hass-more-info", function (ev) { more = ev.detail.entityId; });
  r.querySelector(".tip [data-entity]").click();
  check(more === "device_tracker.device_pc", "Details opens the more-info of its entity");
  check(svg.classList.contains("has-sel") && r.querySelector('[data-dev="pc"]').classList.contains("sel"), "the tapped device stands out");
  const grid = rd.getGridOptions();
  check(grid.columns === 12 && grid.rows === 8 && grid.min_rows === 4 && grid.max_rows === 16 && grid.min_columns === 4, "radar: native resize in the sections grid");
  const form = customElements.get("vedetta-radar-card").getConfigForm();
  check(form.schema.map((s) => s.name).join() === "title,names,legend" && form.computeLabel({ name: "names" }) === "Nomi dei dispositivi", "radar editor: the native form, in the language of the page");

  // ---- many devices: they fold, the problems stay out
  const big = radar.radarModel(data(400), {});
  const fold = big.devices.find((x) => x.more);
  check(fold && fold.hub === "10.20.0.0/24", "400 devices: the quiet ones fold into +N");
  check(big.devices.some((x) => x.key === "dev:cam") && big.devices.some((x) => x.key === "dev:plug"), "devices with a problem are never folded");
  const opened2 = radar.radarModel(data(400), { "10.20.0.0/24": true });
  check(!opened2.devices.some((x) => x.more && x.hub === "10.20.0.0/24"), "a tapped +N opens its network");
  const S = radar.radarSvg(data(400), "it", {});
  const layout = await import(pathToFileURL(path.join(tmp, "studio-layout.js")).href);
  check(S.count < 400 && S.base.w === 2 * layout.stl_size(S.count).half && S.base.w > radar.radarSvg(data(0), "it", {}).base.w,
    "the size of the map follows the number of dots drawn (stl_size), bigger with more devices");

  // ---- names: readable or not
  rd.getBoundingClientRect = undefined;
  const small = svg.getBoundingClientRect;
  svg.getBoundingClientRect = () => ({ width: 300, height: 300 });
  rd._fitNames();
  check(!svg.classList.contains("names") && !r.querySelector(".tools").hidden, "a small card: names only on tap, the zoom buttons appear");
  svg.getBoundingClientRect = () => ({ width: 1200, height: 1200 });
  rd._fitNames();
  check(svg.classList.contains("names"), "a large card: the names are shown");
  rd._zoom("zoom_in");
  check(svg.getAttribute("viewBox") !== [-40, -40, 1080, 1080].join(" ") && svg.classList.contains("zoomed"), "zoom in");
  rd._zoom("fit");
  check(!svg.classList.contains("zoomed"), "back to the whole radar");
  svg.getBoundingClientRect = small;

  // ---- editor of the overview
  const ed = document.createElement("vedetta-overview-card-editor");
  document.body.append(ed);
  ed.hass = hass;
  ed.setConfig({ blocks: ["counts", "networks"] });
  let sent = null;
  ed.addEventListener("config-changed", function (ev) { sent = ev.detail.config; });
  ed.shadowRoot.querySelector('[data-move="networks"][data-by="-1"]').click();
  check(sent && sent.blocks.join() === "networks,counts", "editor: a block moves up");
  const box = ed.shadowRoot.querySelector('[data-toggle="events"]');
  box.checked = true;
  box.dispatchEvent(new w.Event("change", { bubbles: true }));
  check(sent.blocks.join() === "networks,counts,events", "editor: a block is added at the end");
  check(ed.shadowRoot.querySelector("ha-form") !== null, "editor: title and compact in the native form");

  // ---- errors and other languages
  store.reset();
  const bad = fakeHass(() => Promise.reject({ code: "not_configured" }), "de");
  const ov2 = document.createElement("vedetta-overview-card");
  ov2.setConfig({});
  document.body.append(ov2);
  ov2.hass = bad;
  await tick(); await tick();
  check(ov2.shadowRoot.textContent.includes("Geräte & Dienste"), "not configured: the card says where to add it, in German");
  store.reset();

  // ---- a user who is not an administrator: the cards are read, the button Check now is not there and never asks
  const viewer = fakeHass(data(0), "it", false), ov3 = document.createElement("vedetta-overview-card");
  ov3.setConfig({});
  document.body.append(ov3);
  ov3.hass = viewer;
  await tick(); await tick();
  check(ov3.shadowRoot.querySelectorAll("h3").length === 5 && ov3.shadowRoot.querySelector(".tiles") !== null, "a user who is not an administrator still reads the card");
  check(ov3.shadowRoot.querySelector("[data-check]") === null, "a user who is not an administrator: no button Check now");
  await store.check();
  check(!viewer.calls.some((c) => c.type === "vedetta/check"), "a user who is not an administrator: Check now never asks Home Assistant");
  ov3.remove();
  store.reset();

  // ---- more than one Vedetta entry loaded: the card shows the way out, in every language, and drops the data it had
  const need = { en: "disable", it: "disattiva", de: "deaktiv", cs: "deaktiv", fr: "désactiv", ru: "отключ" };
  for (const lang of ["en", "it", "de", "cs", "fr", "ru"]) {
    let ambiguous = false;
    const h = fakeHass(() => (ambiguous ? Promise.reject({ code: "multiple_entries" }) : Promise.resolve(data(0))), lang);
    const c = document.createElement("vedetta-overview-card");
    c.setConfig({});
    document.body.append(c);
    c.hass = h;
    await tick(); await tick();
    check(c.shadowRoot.querySelector(".tiles") !== null && c.shadowRoot.querySelector("[data-check]") !== null, "before the second entry: the data and the button (" + lang + ")");
    ambiguous = true;
    await store.load(true);
    const shown = c.shadowRoot.textContent;
    check(store.snapshot().data === null && c.shadowRoot.querySelector(".tiles") === null && !shown.includes("Device cam"),
      "more than one entry: the old data is gone from the store and from the card (" + lang + ")");
    check(c.shadowRoot.querySelector("[data-check]") === null, "more than one entry: no button Check now (" + lang + ")");
    check(shown.toLowerCase().includes(need[lang]) && shown !== T[lang].unreachable && shown.includes(T[lang].multiple_entries), "more than one entry: the message tells to disable one (" + lang + ")");
    c.remove();
    store.reset();
  }
  check(!langs.some((l) => /\{\w+\}/.test(T[l].multiple_entries)), "the message of more than one entry has no placeholder to fill");
  store.reset();
  for (const lang of ["en", "cs", "fr", "ru"]) {
    const h = fakeHass(data(0), lang), c = document.createElement("vedetta-overview-card");
    c.setConfig({});
    document.body.append(c);
    c.hass = h;
    await tick(); await tick();
    check(h.calls[0].lang === lang && c.shadowRoot.querySelectorAll("h3").length === 5, "the overview in " + lang);
    c.remove();
    store.reset();
  }

  fs.rmSync(tmp, { recursive: true, force: true });
  console.log(failed ? "FAILED: " + failed : "ALL OK");
  process.exit(failed ? 1 : 0);
})().catch(function (e) { console.log("FAILED:", e && e.stack || e); process.exit(1); });
