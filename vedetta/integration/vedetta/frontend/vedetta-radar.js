// SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
// The radar card: the radar of Vedetta inside a dashboard. The same geometry (studio-layout.js, a byte-identical copy of the page's file),
// the same model (one hub per network, the access points as inner hubs, the router in the middle), the same colours and the same folding
// of quiet devices into "+N". The card follows the size Home Assistant gives it (sections grid: drag the corner); names show when they are
// readable at that size, else on tap; + and − zoom, a drag moves the zoomed radar.
import { stl_size, stl_radarLayout, stl_foldDevices, stl_zoomView } from "./studio-layout.js";
import { tr, langOf } from "./vedetta-texts.js";
import { join, leave, snapshot, esc, statusOf, ago, openPanel, moreInfo, iconOf } from "./vedetta-store.js";
import { errorText } from "./vedetta-overview.js";

export const CAP = 8;                 // as st_CAP of the page: the least devices a hub shows before the rest fold
const READABLE_PX = 9;                // a name of 12 units must be at least this many pixels tall on the screen
const ZOOM_MAX = 6;
const CENTRE = { x: 500, y: 500 }, VED = { x: 500, y: 570 };

export const RADAR_CSS = `
  :host { display: block; height: 100%; }
  ha-card { height: 100%; display: flex; flex-direction: column; overflow: hidden; box-sizing: border-box; }
  .head { display: flex; align-items: center; gap: 8px; padding: 12px 12px 0 16px; min-height: 40px; }
  .name { flex: 1; min-width: 0; font-size: 16px; font-weight: 500; color: var(--primary-text-color); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .tools { display: flex; gap: 2px; }
  .tools button { width: 36px; height: 36px; border: 0; border-radius: 50%; background: none; color: var(--secondary-text-color); cursor: pointer; --mdc-icon-size: 20px; }
  .tools button:hover { background: var(--secondary-background-color); }
  .tools[hidden] { display: none; }
  .body { flex: 1 1 auto; min-height: 0; position: relative; }
  svg { display: block; width: 100%; height: 100%; touch-action: pan-y; user-select: none; -webkit-tap-highlight-color: transparent; }
  svg.zoomed { touch-action: none; cursor: grab; }
  .ring { fill: none; stroke: var(--divider-color); stroke-width: 1.5; vector-effect: non-scaling-stroke; }
  .spoke { stroke: var(--secondary-text-color); stroke-width: 1.2; stroke-dasharray: 4 6; stroke-opacity: .55; vector-effect: non-scaling-stroke; }
  .leaf { stroke-opacity: .35; }
  .leaf[class*=" c"] { stroke: var(--cc); stroke-opacity: .5; }
  .hname { fill: var(--secondary-text-color); font-size: 15px; font-weight: 600; }
  .dname { fill: var(--secondary-text-color); font-size: 12px; }
  svg:not(.names) .dname { display: none; }
  .router > circle { fill: transparent; stroke: var(--secondary-text-color); stroke-width: 2; }
  .router .ic { fill: var(--primary-text-color); }
  .vedetta circle { fill: var(--primary-color); }
  .vedetta text, .internet text { fill: var(--primary-text-color); font-size: 14px; font-weight: 600; }
  .internet circle { fill: var(--secondary-background-color); stroke: #78909c; stroke-width: 2; }
  .internet .ic { fill: #78909c; }
  .hub, .dev, .more { cursor: pointer; outline: none; }
  .hub circle { fill: var(--secondary-background-color); stroke: var(--cc, var(--primary-color)); stroke-width: 3; }
  .ic { fill: var(--card-background-color); pointer-events: none; }
  .hub .ic { fill: var(--cc, var(--primary-color)); }
  .dev > circle { fill: var(--cc, var(--grey-color, #9e9e9e)); stroke: var(--card-background-color); stroke-width: 3; }
  .dev:focus-visible circle, .hub:focus-visible circle, .more:focus-visible circle { stroke: var(--primary-text-color); stroke-width: 3; }
  .dev.sel > circle:not(.halo) { stroke: var(--primary-color); stroke-width: 4; }
  .halo { fill: none; stroke-width: 3; }
  .dev.recent .halo { stroke: var(--amber-color, #ffc107); }
  .dev.off .halo { stroke: var(--error-color); }
  .dev.recent > circle:not(.halo) { opacity: .8; }
  .dev.off > circle:not(.halo) { opacity: .6; }
  svg.has-sel .dev:not(.sel):not(.router) { opacity: .35; }
  .alert circle { fill: var(--error-color); stroke: var(--card-background-color); stroke-width: 1.5; }
  .alert text { fill: #fff; font-size: 10px; font-weight: 700; pointer-events: none; }
  .more circle { fill: var(--secondary-background-color); stroke: var(--divider-color); }
  .more text { fill: var(--primary-text-color); font-size: 14px; }
  .c1 { --cc: var(--light-blue-color, #03a9f4); } .c2 { --cc: var(--orange-color, #ff9800); } .c3 { --cc: var(--green-color, #4caf50); }
  .c4 { --cc: var(--purple-color, #9c27b0); } .c5 { --cc: var(--pink-color, #e91e63); } .c6 { --cc: var(--teal-color, #009688); }
  .c7 { --cc: var(--amber-color, #ffc107); } .c8 { --cc: var(--indigo-color, #3f51b5); }
  .gc-router { --cc: var(--light-blue-color, #03a9f4); } .gc-server { --cc: var(--orange-color, #ff9800); } .gc-pc { --cc: var(--green-color, #4caf50); }
  .gc-phone { --cc: var(--purple-color, #9c27b0); } .gc-media { --cc: var(--lime-color, #cddc39); } .gc-audio { --cc: var(--teal-color, #009688); }
  .gc-iot { --cc: var(--amber-color, #ffc107); } .gc-printer { --cc: var(--indigo-color, #3f51b5); } .gc-camera { --cc: var(--cyan-color, #00bcd4); }
  .gc-generic { --cc: var(--brown-color, #795548); } .gc-other { --cc: var(--grey-color, #9e9e9e); }
  .tip { display: flex; align-items: center; gap: 12px; padding: 8px 12px 8px 16px; border-top: 1px solid var(--divider-color); min-height: 48px; }
  .tip .what { flex: 1; min-width: 0; }
  .tip .strong { font-size: 15px; font-weight: 500; color: var(--primary-text-color); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .tip .small { font-size: 12px; color: var(--secondary-text-color); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .tip button { height: 36px; padding: 0 12px; border: 1px solid var(--divider-color); border-radius: 18px; background: none; color: var(--primary-color); font: inherit; font-size: 14px; font-weight: 500; cursor: pointer; flex: none; }
  .tip .hint { font-size: 13px; color: var(--secondary-text-color); }
  .legend { display: flex; flex-wrap: wrap; gap: 4px 14px; padding: 0 16px 10px; font-size: 12px; color: var(--secondary-text-color); }
  .legend span { display: inline-flex; align-items: center; gap: 6px; }
  .legend i { width: 10px; height: 10px; border-radius: 50%; box-sizing: border-box; display: inline-block; }
  .legend .l-on { background: var(--secondary-text-color); }
  .legend .l-recent { border: 2px solid var(--amber-color, #ffc107); }
  .legend .l-off { border: 2px solid var(--error-color); }
  .legend .l-alert { background: var(--error-color); }
  .msg { padding: 16px; color: var(--secondary-text-color); }
`;

// The model of the page (studio.js st_model): one hub per network; a device other devices go through (an access point) becomes a hub under
// its network; the router of the house is the centre, not a dot. `open` lists the hubs whose "+N" was tapped open.
export function radarModel(data, open) {
  const nets = data.networks && data.networks.length ? data.networks : [{ cidr: "0.0.0.0/0", name: "" }];
  const hubs = {}, members = {}, devices = [], folded = {}, via = data.via || {}, through = {}, byIp = {};
  nets.forEach(function (n) { hubs[n.cidr] = { key: n.cidr, parent: null, label: n.name || n.cidr }; members[n.cidr] = []; });
  const first = Object.keys(hubs)[0], list = (data.devices || []).filter(function (d) { return d.ip && d.ip !== data.gateway; });
  Object.keys(via).forEach(function (ip) { through[via[ip]] = true; });
  list.forEach(function (d) { byIp[d.ip] = d; });
  list.forEach(function (d) {
    if (through[d.ip]) { hubs["dev:" + d.id] = { key: "dev:" + d.id, parent: hubs[d.net] ? d.net : first, label: d.name || d.ip, dev: d }; members["dev:" + d.id] = []; }
  });
  list.forEach(function (d) {
    if (hubs["dev:" + d.id]) return;
    const owner = via[d.ip] && byIp[via[d.ip]];
    members[owner && hubs["dev:" + owner.id] ? "dev:" + owner.id : hubs[d.net] ? d.net : first].push(d);
  });
  const total = Object.keys(members).reduce(function (sum, k) { return sum + members[k].length; }, 0), room = stl_size(total).capacity;
  const cap = total > room ? Math.max(CAP, Math.floor(room / Math.max(1, Object.keys(members).length))) : Infinity;
  Object.keys(members).forEach(function (k) {
    const items = members[k].map(function (d) { return { key: "dev:" + d.id, hub: k, label: d.name || d.ip, problem: statusOf(d) !== "on", dev: d }; });
    const f = open && open[k] ? { shown: items, more: [] } : stl_foldDevices(items, cap);
    f.shown.forEach(function (x) { devices.push(x); });
    if (f.more.length) {
      devices.push({ key: "more:" + k, hub: k, label: "+" + f.more.length, more: f.more.length });
      f.more.forEach(function (x) { folded[x.key] = "more:" + k; });
    }
  });
  return { hubs: hubs, devices: devices, folded: folded, gateway: (data.devices || []).find(function (d) { return d.ip === data.gateway; }) || null };
}

function f1(v) { return v.toFixed(1); }

function glyph(path, x, y, size) {
  if (!path) return "";
  const k = size / 24;
  return '<path class="ic" d="' + esc(path) + '" transform="translate(' + f1(x - size / 2) + " " + f1(y - size / 2) + ") scale(" + k.toFixed(3) + ')"/>';
}

function devPath(data, d) {
  const icons = data.icons || {}, types = data.type_icons || {};
  return icons[d.icon] || icons[types[d.type]] || icons[types.generic] || icons.devices || "";
}

function spoke(a, b, cls) {
  return '<line class="spoke' + cls + '" x1="' + f1(a.x) + '" y1="' + f1(a.y) + '" x2="' + f1(b.x) + '" y2="' + f1(b.y) + '"/>';
}

function node(data, lang, p, d, r, extra) {
  const s = statusOf(d), alert = d.watch && !d.online, bx = f1(p.x + r * 0.78), by = p.y - r * 0.78;
  const halo = s === "on" ? "" : '<circle class="halo" cx="' + f1(p.x) + '" cy="' + f1(p.y) + '" r="' + f1(r + 5) + '"/>';
  const badge = alert ? '<g class="alert"><circle cx="' + bx + '" cy="' + f1(by) + '" r="6.5"/><text x="' + bx + '" y="' + f1(by + 3.5) + '" text-anchor="middle">!</text></g>' : "";
  return '<g class="dev ' + s + " gc-" + esc(d.type || "generic") + (extra || "") + '" data-dev="' + esc(d.id) + '" tabindex="0" role="button" aria-label="' +
    esc((d.name || d.ip) + " · " + d.ip + " · " + tr(lang, "st_" + s) + (alert ? " · " + tr(lang, "alert") : "")) + '">' + halo +
    '<circle cx="' + f1(p.x) + '" cy="' + f1(p.y) + '" r="' + r + '"/>' + glyph(devPath(data, d), p.x, p.y, r * 1.15) + badge + "</g>";
}

function topHub(model, key) {
  let k = key;
  const seen = {};
  while (k && model.hubs[k] && model.hubs[k].parent && !seen[k]) { seen[k] = true; k = model.hubs[k].parent; }
  return k;
}

// The whole radar as SVG markup, and the square it fills (the viewBox of the whole map).
export function radarSvg(data, lang, open) {
  const model = radarModel(data, open), size = stl_size(model.devices.length);
  const L = stl_radarLayout(model, { cx: 500, cy: 500, rDev: size.rDev, rHub: size.rHub, rows: size.rows, rowGap: size.rowGap });
  const base = { x: 500 - size.half, y: 500 - size.half, w: 2 * size.half, h: 2 * size.half }, net = { x: 500 + size.half - 70, y: 500 - size.half + 70 };
  const colour = {};
  (data.networks || []).forEach(function (n, i) { colour[n.cidr] = "c" + (i % 8 + 1); });
  const used = {};
  Object.keys(L.depth || {}).forEach(function (k) { if (L.pos[k]) used[Math.min(L.depth[k], size.rHub.length - 1)] = true; });
  const rings = size.rHub.filter(function (r, i) { return used[i]; }).concat(model.devices.length ? [size.rDev] : [])
    .map(function (r) { return '<circle class="ring" cx="500" cy="500" r="' + f1(r) + '"/>'; }).join("");
  let links = spoke(VED, CENTRE, "") + spoke(CENTRE, net, ""), nodes = "", labels = "";
  Object.keys(model.hubs).forEach(function (k) {
    const h = model.hubs[k], p = L.pos[k];
    if (!p) return;
    links += spoke(h.parent && L.pos[h.parent] ? L.pos[h.parent] : CENTRE, p, "");
    if (h.dev) { nodes += node(data, lang, p, h.dev, 17, " infra"); return; }
    nodes += '<g class="hub ' + (colour[k] || "") + '" data-hub="' + esc(k) + '" role="img" aria-label="' + esc(h.label) + '"><circle cx="' + f1(p.x) + '" cy="' + f1(p.y) + '" r="22"/>' +
      glyph((data.icons || {}).lan, p.x, p.y, 24) + "</g>";
    labels += '<text class="hname" x="' + f1(p.x) + '" y="' + f1(p.y + 38) + '" text-anchor="middle">' + esc(h.label) + "</text>";
  });
  model.devices.forEach(function (x) {
    const p = L.pos[x.key], hp = L.pos[x.hub];
    if (!p) return;
    if (hp) links += spoke(hp, p, " leaf " + (colour[topHub(model, x.hub)] || ""));
    if (x.more) {
      nodes += '<g class="more" data-more="' + esc(x.hub) + '" tabindex="0" role="button" aria-label="' + esc(tr(lang, "more", { n: x.more })) + '"><title>' + esc(tr(lang, "more", { n: x.more })) +
        '</title><circle cx="' + f1(p.x) + '" cy="' + f1(p.y) + '" r="19"/><text x="' + f1(p.x) + '" y="' + f1(p.y + 5) + '" text-anchor="middle">+' + x.more + "</text></g>";
      return;
    }
    nodes += node(data, lang, p, x.dev, 13, "");
    if (p.row) return;                                     // on the inner rows a name would cover the dots: it is in the strip below
    const out = p.a !== undefined ? p.a : Math.atan2(p.y - 500, p.x - 500), lx = p.x + 20 * Math.cos(out), ly = p.y + 20 * Math.sin(out), right = Math.cos(out) >= 0;
    const deg = out * 180 / Math.PI + (right ? 0 : 180);
    labels += '<text class="dname" x="' + f1(lx) + '" y="' + f1(ly + 4) + '" text-anchor="' + (right ? "start" : "end") + '" transform="rotate(' + deg.toFixed(1) +
      " " + f1(lx) + " " + f1(ly) + ')">' + esc(String(x.label).slice(0, 18)) + "</text>";
  });
  const gw = model.gateway, P = data.icons || {};
  const router = gw ? node(data, lang, CENTRE, gw, 28, " router") :
    '<g class="router"><circle cx="500" cy="500" r="28"/>' + glyph(P["router-wireless"], 500, 500, 30) + "</g>";
  const core = router + '<text class="hname" x="500" y="452" text-anchor="middle">' + esc(gw ? gw.name || gw.ip : tr(lang, "router")) + "</text>" +
    '<g class="vedetta"><circle cx="' + VED.x + '" cy="' + VED.y + '" r="20"/><text x="' + VED.x + '" y="' + (VED.y + 38) + '" text-anchor="middle">Vedetta</text></g>' +
    '<g class="internet"><circle cx="' + f1(net.x) + '" cy="' + f1(net.y) + '" r="20"/>' + glyph(P.earth, net.x, net.y, 24) +
    '<text x="' + f1(net.x) + '" y="' + f1(net.y + 38) + '" text-anchor="middle">' + esc(tr(lang, "internet")) + "</text></g>";
  return { base: base, folds: Object.keys(model.folded).length, count: model.devices.length,
    markup: '<g class="spokes">' + rings + links + "</g>" + nodes + labels + core };
}

function viewBox(v) { return [v.x, v.y, v.w, v.h].map(f1).join(" "); }

export class VedettaRadarCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._open = {};
    this._view = null;
    this._sel = null;
    this.shadowRoot.addEventListener("click", this._click.bind(this));
    this.shadowRoot.addEventListener("keydown", (ev) => { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); this._click(ev); } });
    this._resize = typeof ResizeObserver === "function" ? new ResizeObserver(() => this._fitNames()) : null;
  }

  static getConfigForm() {
    const lang = langOf(null);
    return {
      schema: [
        { name: "title", selector: { text: {} } },
        { name: "names", selector: { select: { mode: "dropdown", options: ["auto", "always", "tap"].map(function (v) { return { value: v, label: tr(lang, "ed_names_" + v) }; }) } } },
        { name: "legend", selector: { boolean: {} } },
      ],
      computeLabel: function (s) { return tr(lang, s.name === "title" ? "ed_title" : s.name === "names" ? "ed_names" : "ed_legend"); },
    };
  }
  static getStubConfig() { return { names: "auto", legend: true }; }

  setConfig(config) {
    if (config.names && ["auto", "always", "tap"].indexOf(config.names) < 0) throw new Error("names: auto, always or tap");
    this._config = Object.assign({ names: "auto", legend: true }, config);
    if (this._hass) this.vedettaChanged();
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (first && this.isConnected) join(this);
  }

  connectedCallback() { if (this._hass) join(this); }
  disconnectedCallback() { leave(this); if (this._resize) this._resize.disconnect(); }

  getCardSize() { return 8; }
  getGridOptions() { return { columns: 12, rows: 8, min_columns: 4, min_rows: 4, max_rows: 16 }; }

  vedettaChanged() {
    const lang = langOf(this._hass), snap = snapshot(), data = snap.data, cfg = this._config || { names: "auto", legend: true };
    const head = '<div class="head"><div class="name">' + esc(cfg.title || tr(lang, "radar")) + '</div><div class="tools" hidden>' +
      ["zoom_in:mdi:plus", "zoom_out:mdi:minus", "fit:mdi:fit-to-screen-outline"].map(function (b) {
        const [key, , icon] = b.split(":");
        return '<button data-zoom="' + key + '" title="' + esc(tr(lang, key)) + '" aria-label="' + esc(tr(lang, key)) + '"><ha-icon icon="mdi:' + icon + '"></ha-icon></button>';
      }).join("") + "</div></div>";
    if (!data) {
      this.shadowRoot.innerHTML = "<style>" + RADAR_CSS + "</style><ha-card>" + head + '<div class="msg">' + esc(snap.error ? errorText(lang, snap.error) : tr(lang, "loading")) + "</div></ha-card>";
      return;
    }
    const R = radarSvg(data, lang, this._open);
    if (!this._base || this._base.w !== R.base.w) this._view = null;
    this._base = R.base;
    this._folds = R.folds;
    const legend = cfg.legend === false ? "" : '<div class="legend">' + ["on", "recent", "off"].map(function (s) { return '<span><i class="l-' + s + '"></i>' + esc(tr(lang, "st_" + s)) + "</span>"; }).join("") +
      '<span><i class="l-alert"></i>' + esc(tr(lang, "alert")) + "</span></div>";
    this.shadowRoot.innerHTML = "<style>" + RADAR_CSS + "</style><ha-card>" + head + '<div class="body"><svg class="map" viewBox="' + viewBox(this._view || R.base) + '" role="group" aria-label="' +
      esc(tr(lang, "radar")) + '" preserveAspectRatio="xMidYMid meet">' + R.markup + "</svg></div>" + '<div class="tip"></div>' + legend + "</ha-card>";
    const svg = this.shadowRoot.querySelector("svg.map");
    this._drag(svg);
    if (this._resize) { this._resize.disconnect(); this._resize.observe(this.shadowRoot.querySelector(".body")); }
    this._select(this._sel && data.devices.some((d) => d.id === this._sel) ? this._sel : null);
    this._fitNames();
  }

  // Names on when 12 units of the map are at least READABLE_PX pixels on the screen ("auto"), always, or never ("tap": only in the strip).
  _fitNames() {
    const svg = this.shadowRoot.querySelector("svg.map"), cfg = this._config || {};
    if (!svg || !this._base) return;
    const box = svg.getBoundingClientRect(), v = this._view || this._base, px = Math.min(box.width / v.w, box.height / v.h) || 0;
    const readable = 12 * px >= READABLE_PX, on = cfg.names === "always" || (cfg.names !== "tap" && readable);
    svg.classList.toggle("names", on);
    svg.classList.toggle("zoomed", !!this._view);
    const tools = this.shadowRoot.querySelector(".tools");
    if (tools) tools.hidden = !(this._view || this._folds || (cfg.names !== "always" && !readable));
  }

  _select(id) {
    this._sel = id;
    const lang = langOf(this._hass), data = snapshot().data, svg = this.shadowRoot.querySelector("svg.map"), tip = this.shadowRoot.querySelector(".tip");
    if (!svg || !tip || !data) return;
    svg.querySelectorAll(".dev.sel").forEach(function (g) { g.classList.remove("sel"); });
    const d = id && data.devices.find(function (x) { return x.id === id; });
    svg.classList.toggle("has-sel", !!d);
    if (!d) { tip.innerHTML = '<div class="hint">' + esc(tr(lang, "tap_hint")) + "</div>"; return; }
    svg.querySelectorAll("[data-dev]").forEach(function (g) { if (g.dataset.dev === id) g.classList.add("sel"); });
    const s = statusOf(d), net = (data.networks || []).find(function (n) { return n.cidr === d.net; });
    const facts = [d.ip, net && net.name, s === "on" ? (typeof d.latency_ms === "number" ? Math.round(d.latency_ms) + " ms" : tr(lang, "st_on")) : tr(lang, "st_" + s) + (d.last_seen ? " · " + ago(lang, d.last_seen) : "")];
    tip.innerHTML = '<ha-icon icon="' + esc(iconOf(data, d)) + '"></ha-icon><div class="what"><div class="strong">' + esc(d.name || d.ip) + '</div><div class="small">' +
      esc(facts.filter(Boolean).join(" · ")) + "</div></div>" +
      (d.entity_id ? '<button data-entity="' + esc(d.entity_id) + '">' + esc(tr(lang, "more_info")) + "</button>" : data.panel ? '<button data-open="1">' + esc(tr(lang, "open")) + "</button>" : "");
  }

  _zoom(how) {
    if (!this._base) return;
    const v = this._view || this._base, dot = this.shadowRoot.querySelector("svg.map .dev.sel > circle:not(.halo)");
    const at = dot ? { x: Number(dot.getAttribute("cx")), y: Number(dot.getAttribute("cy")) } : { x: v.x + v.w / 2, y: v.y + v.h / 2 };   // towards the tapped device
    this._view = how === "fit" ? null : stl_zoomView(this._view, at, how === "zoom_in" ? 1.6 : 1 / 1.6, this._base, ZOOM_MAX);
    const svg = this.shadowRoot.querySelector("svg.map");
    if (svg) svg.setAttribute("viewBox", viewBox(this._view || this._base));
    this._fitNames();
  }

  _drag(svg) {
    let from = null;
    svg.addEventListener("pointerdown", (ev) => {
      if (!this._view) return;
      from = { x: ev.clientX, y: ev.clientY, view: Object.assign({}, this._view), moved: false };
    });
    svg.addEventListener("pointermove", (ev) => {
      if (!from) return;
      const box = svg.getBoundingClientRect(), k = from.view.w / Math.max(1, Math.min(box.width, box.height));
      const dx = (ev.clientX - from.x) * k, dy = (ev.clientY - from.y) * k, b = this._base;
      if (Math.abs(ev.clientX - from.x) + Math.abs(ev.clientY - from.y) > 4) from.moved = true;
      this._view = { x: Math.min(b.x + b.w - from.view.w, Math.max(b.x, from.view.x - dx)), y: Math.min(b.y + b.h - from.view.h, Math.max(b.y, from.view.y - dy)), w: from.view.w, h: from.view.h };
      svg.setAttribute("viewBox", viewBox(this._view));
    });
    const end = () => { if (from && from.moved) this._dragged = Date.now(); from = null; };
    svg.addEventListener("pointerup", end);
    svg.addEventListener("pointercancel", end);
  }

  _click(ev) {
    if (this._dragged && Date.now() - this._dragged < 300) return;            // the end of a drag is not a tap
    const t = ev.target.closest("[data-zoom],[data-more],[data-dev],[data-entity],[data-open]");
    if (!t) { if (ev.type === "click" && ev.target.closest("svg")) this._select(null); return; }
    if (t.dataset.zoom) this._zoom(t.dataset.zoom);
    else if (t.dataset.more) { this._open[t.dataset.more] = true; this.vedettaChanged(); }
    else if (t.dataset.dev) this._select(this._sel === t.dataset.dev ? null : t.dataset.dev);
    else if (t.dataset.entity) moreInfo(this, t.dataset.entity);
    else if (t.dataset.open) openPanel(snapshot().data.panel);
  }
}
