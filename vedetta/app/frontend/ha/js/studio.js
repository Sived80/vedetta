// SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
// The Studio (alpha, setting "studio"): a read-only window that shows what Vedetta really does on the network.
//   Flow  — where each device's group comes from: source → clue → group → device, the widths are the points Vedetta counted (debug API);
//   Radar — the router in the centre with Vedetta next to it, one hub per network, the infrastructure on the inner ring, the devices
//           outside, coloured by their group as in the ring of the home page; the size follows the number of devices, then rows (studio-layout.js).
//           Every dot is a real event of studio_events.py, coloured by its service: it travels along the dashed lines, leaves at the time
//           Vedetta asked and comes back at the time of the answer, or stays red without one; the measured time is in the pop-up and in Live;
//   Live  — the same events as a list.
// A window like the others (X first, title): it stays open until its X or Esc. A tap on a device selects it inside the Studio (its panel on
// the side, its lines in front); it never opens the card. Nothing is invented: no event, no line. The window only reads (GET): a test
// checks that this module never writes.
import { $, api, esc, icon, t, typeIcon, typePlural } from "./core.js";
import { S, raiseSnacks, snacksEl } from "./core-ui.js";
import { fetchLog, logLevelPills, logListHtml, setLogLevel } from "./log.js";
import { stl_foldDevices, stl_radarLayout, stl_route, stl_size, stl_zoomView } from "./studio-layout.js";
import { stp_deviceHtml, stp_internetHtml, stp_isProblem, stp_kpiHtml, stp_legendHtml, stp_loadClues, stp_networkHtml, stp_placeTip, stp_serviceOf, stp_statusOf, stp_tipHtml } from "./studio-panel.js";

var st_dlg = $("studiodlg");
var st_POLL_MS = 1000, st_LAG_S = 2, st_SHOW_S = 2.5, st_FLY_S = 0.9, st_CAP = 8, st_ZOOM_MAX = 6;   // the live view runs st_LAG_S behind the clock, so every event is drawn at its real pace
// Fixed places: the router of the house in the middle, Vedetta next to it (it talks to the router and, through it, to the other networks
// and to the Internet), the Internet at the edge.
var st_ROUTER = { x: 500, y: 500 }, st_VED = { x: 500, y: 570 }, st_NET = { x: 930, y: 70 }, st_LINES_KEY = "vedetta-studio-lines";
var st_BASE = { x: 0, y: 0, w: 1000, h: 1000 };
var st = { tab: "radar", lines: st_linesPref(), events: [], live: [], skew: 0, last: 0, on: false, timer: null, frame: null, nets: [], main: null, flow: null, replay: null, replayStart: 0,
  sel: null, hub: null, inet: false, open: {}, view: null, base: st_BASE, layout: null, model: null, devHub: {}, folded: {}, drag: null, pinch: null, pointers: {} };

function st_linesPref() { try { return localStorage.getItem(st_LINES_KEY) !== "0"; } catch (err) { return true; } }
function st_saveLines() { try { localStorage.setItem(st_LINES_KEY, st.lines ? "1" : "0"); } catch (err) { /* only this browser forgets it */ } }

// ---- data (GET only)
function st_pollEvents() {
  return api("/api/studio/events?after=" + st.last).then(function (d) {
    st.on = !!d.on;
    if (typeof d.now === "number") st.skew = d.now - Date.now() / 1000;      // the clock of the record: a phone a few seconds off still sees every dot
    (d.events || []).forEach(function (e) { st.events.push(e); st.last = Math.max(st.last, e.id); });
    if (st.events.length > 12000) st.events = st.events.slice(-10000);
    st_pickLive();
    if (st.tab === "live") st_renderLive();
    st_renderKpi();
  }).catch(function () { /* the next poll tries again */ });
}
function st_loadNets() {
  return api("/api/networks").then(function (d) {
    st.main = d.main && d.main.cidr ? d.main : null;
    st.nets = [d.main].concat(d.networks || []).filter(function (n) { return n && n.cidr; })
      .filter(function (n, i, all) { return all.findIndex(function (m) { return m.cidr === n.cidr; }) === i; });
  }).catch(function () { st.nets = []; });
}
function st_ipNum(ip) { const p = String(ip || "").split("."); return p.length === 4 ? (((+p[0] << 24) >>> 0) + (+p[1] << 16) + (+p[2] << 8) + +p[3]) >>> 0 : null; }
function st_inCidr(ip, cidr) {
  const [base, bits] = String(cidr).split("/"), n = st_ipNum(ip), b = st_ipNum(base), k = +bits;
  if (n === null || b === null || !(k >= 0 && k <= 32)) return false;
  const mask = k === 0 ? 0 : (~0 << (32 - k)) >>> 0;
  return ((n & mask) >>> 0) === ((b & mask) >>> 0);
}
function st_gateway() {
  const by = (S.roles && S.roles.by_ip) || {};
  return S.list.find(function (d) { return d.ip && by[d.ip] && by[d.ip].gateway; }) || null;
}
function st_devById(id) { return S.list.find(function (d) { return d.id === id; }) || null; }
function st_byIp() { const m = {}; S.list.forEach(function (d) { if (d.ip) m[d.ip] = d; }); return m; }
// The network of a device: the narrowest one that holds its address (a /32 inside a /24 wins), the main one if none does.
function st_netOf(d) {
  let best = null;
  st.nets.forEach(function (n) { if (d.ip && st_inCidr(d.ip, n.cidr) && (!best || +n.cidr.split("/")[1] > +best.cidr.split("/")[1])) best = n; });
  return best || st.main || st.nets[0] || null;
}

// ---- window
function st_header() {
  const tabs = ["flow", "radar", "live"].map(function (k) {
    return '<button type="button" class="pill md rp st-tab" data-st-tab="' + k + '" aria-pressed="' + (st.tab === k) + '">' + esc(t("js.ha.studio.tab_" + k)) + "</button>";
  }).join("");
  const lines = '<button type="button" class="pill md rp" data-st-lines="1" aria-pressed="' + st.lines + '">' + esc(t("js.ha.studio.lines")) + "</button>";
  function zb(k, ic) { return '<button type="button" class="icon-btn rp st-zb" data-st-zoom="' + k + '" aria-label="' + esc(t("js.ha.studio.zoom_" + k)) + '" title="' + esc(t("js.ha.studio.zoom_" + k)) + '">' + icon(ic) + "</button>"; }
  return '<div class="mi-header"><button type="button" class="icon-btn touch rp" data-st-close="1" aria-label="' + esc(t("js.ha.more.close")) + '">' + icon("close") +
    '</button><div class="mi-titles"><h2 class="mi-title" id="studiodlg-title">' + esc(t("js.ha.studio.title")) + '</h2><div class="mi-sub">' +
    esc(t("js.ha.studio.sub")) + '</div></div></div><div class="st-kpis" id="st-kpis"></div><div class="st-bar">' +
    '<div class="st-tabs">' + tabs + '</div><div class="st-tools"' + (st.tab === "radar" ? "" : " hidden") + '><div class="st-shapes">' + lines + "</div>" +
    zb("out", "minus") + zb("in", "plus") + zb("fit", "fit-to-screen-outline") + "</div></div>";
}
// The layout: on a wide screen the view takes the whole height, the controls on the left (title, numbers, tabs, zoom, time) and the legend on
// the right; on a narrow one the width is the limit, so everything goes in one column, the controls above the view and the legend under it
// (67-studio.css: the two sides become "display: contents" and each part takes its place in the column).
function st_render() {
  st_dlg.innerHTML = '<div class="mi st"><div class="st-left">' + st_header() +
    '<div class="st-foot"><input type="range" class="st-slider" id="st-slider" min="0" max="1000" value="1000" aria-label="' + esc(t("js.ha.studio.replay")) + '">' +
    '<button type="button" class="btn text rp" data-st-live="1">' + esc(t("js.ha.studio.tab_live")) + '</button><span class="st-clock" id="st-clock"></span></div></div>' +
    '<div class="st-main"><div class="mi-body st-body" id="st-body"></div><div class="st-pop" id="st-pop" role="dialog" aria-modal="false" hidden></div></div>' +
    '<div class="st-right"><div class="st-legend" id="st-legend"></div></div>' +
    '<div class="st-tip" id="st-tip" role="tooltip" hidden></div></div>';
  st_renderTab();
  st_renderKpi();
}
function st_renderKpi() {
  const k = $("st-kpis"), lg = $("st-legend");
  if (k) k.innerHTML = stp_kpiHtml(st.nets, st.events);
  if (lg) { const html = stp_legendHtml(st.events, S.list.filter(function (d) { return d.ip; })); if (lg._html !== html) { lg._html = html; lg.innerHTML = html; } }
}
function st_renderTab() {
  const body = $("st-body");
  if (!body) return;
  body.classList.toggle("st-fill", st.tab === "radar");          // the radar fits the height of the window, the lists scroll
  if (st.tab === "flow") st_renderFlow(body);
  else if (st.tab === "radar") st_renderRadar(body);
  else st_renderLive();
}
function st_members(cidr) { return S.list.filter(function (d) { const n = st_netOf(d); return n && n.cidr === cidr; }); }
function st_branch() { return st.hub ? st_members(st.hub).map(function (d) { return d.id; }) : null; }
function st_popHtml() {
  if (st.inet) return { title: t("js.ha.studio.internet"), sub: "", html: stp_internetHtml(st.events) };
  const d = st.sel && st_devById(st.sel);
  if (d) { stp_loadClues(d.id); return { title: d.name || d.ip, sub: d.ip || "", html: stp_deviceHtml(d, st_netOf(d), st.main, st.events) }; }
  const net = st.hub && st.nets.find(function (n) { return n.cidr === st.hub; });
  return net ? { title: net.name || net.cidr, sub: net.cidr, html: stp_networkHtml(net, st_members(net.cidr)) } : null;
}
// The window of what was tapped, in the style of every window of Vedetta (X first, title, address): on a wide screen on the right side of the
// view, on a phone from the bottom (67-studio.css). It stays where it is: the view under it keeps playing.
function st_showPop() {
  const pop = $("st-pop");
  if (!pop) return;
  const w = st_popHtml();
  if (!w) { st_hidePop(); return; }
  pop.innerHTML = '<div class="mi-header"><button type="button" class="icon-btn touch rp" data-st-pop-close="1" aria-label="' + esc(t("js.ha.more.close")) + '">' + icon("close") +
    '</button><div class="mi-titles"><h3 class="mi-title" id="st-pop-title">' + esc(w.title) + "</h3>" + (w.sub ? '<div class="mi-sub">' + esc(w.sub) + "</div>" : "") +
    '</div></div><div class="st-win-body">' + w.html + "</div>";
  pop.setAttribute("aria-labelledby", "st-pop-title");
  pop.hidden = false;
}
function st_hidePop() { const pop = $("st-pop"); if (pop) { pop.hidden = true; pop.innerHTML = ""; } }
// Select a device (or a network hub): it and its exchanges stand out and its pop-up opens; anything else in the window brings back the whole view.
function st_select(id, hub, anchor, inet) {
  st.sel = id || null;
  st.hub = !id && hub ? hub : null;
  st.inet = !id && !hub && !!inet;
  st_markSelection();
  if (st.sel || st.hub || st.inet) st_showPop(anchor); else st_hidePop();
}
function st_markSelection() {
  const body = $("st-body");
  if (!body) return;
  const branch = st_branch() || [];
  body.classList.toggle("st-has-sel", !!(st.sel || st.hub || st.inet));
  body.querySelectorAll("[data-st-dev]").forEach(function (n) {
    const id = n.dataset.stDev, on = id === st.sel || branch.indexOf(id) >= 0;
    n.classList.toggle("st-sel", on);
    n.setAttribute("aria-pressed", String(on));
  });
  body.querySelectorAll("[data-st-for]").forEach(function (n) { n.classList.toggle("st-sel", n.dataset.stFor === st.sel); });
  body.querySelectorAll("[data-st-hub]").forEach(function (n) { n.classList.toggle("st-sel", n.dataset.stHub === st.hub); });
  body.querySelectorAll("[data-st-inet]").forEach(function (n) { n.classList.toggle("st-sel", st.inet); });
}

// ---- flow: source → clue → group → device, from the points Vedetta counted for each device
var st_SOURCE_OF = [[/^(svc:|cast|androidtv|upnp:|words|purpose|model|brand|onvif)/, "device"], [/^(ha|ha_entities)$/, "ha"], [/^(role|gateway)$/, "net"], [/./, "scan"]];
function st_clueOf(family) {
  const f = String(family || "");
  if (/^(svc:|cast|androidtv)/.test(f)) return "mDNS";
  if (/^upnp:/.test(f)) return "UPnP / SSDP";
  if (/^(port|nmap)/.test(f)) return "nmap";
  if (/^api:/.test(f)) return "API";
  if (/^(onvif|rtsp)$/.test(f)) return "ONVIF / RTSP";
  if (/^(ha|ha_entities)$/.test(f)) return "Home Assistant";
  if (/^(words|purpose|model)$/.test(f)) return t("js.ha.studio.p_name");
  if (f === "brand") return t("js.ha.studio.p_maker");
  if (/^(role|gateway)$/.test(f)) return t("js.ha.studio.p_role");
  if (/^sig:/.test(f)) return t("js.ha.studio.p_sig");
  return t("js.ha.studio.p_platform");
}
function st_sourceOf(family) { const hit = st_SOURCE_OF.find(function (r) { return r[0].test(String(family || "")); }); return hit ? hit[1] : "scan"; }
function st_loadFlow() {
  const devs = S.list.filter(function (d) { return d.id; }), out = [];
  let i = 0;
  function next() {
    if (i >= devs.length) return Promise.resolve();
    const d = devs[i++];
    return api("/api/ha/devices/" + encodeURIComponent(d.id) + "/debug").then(function (dbg) {
      ((dbg && dbg.type && dbg.type.evidence) || []).forEach(function (e) { if (e.counted !== false && e.pts > 0) out.push({ d: d, e: e }); });
    }).catch(function () { /* a device that went away: skipped */ }).then(next);
  }
  return Promise.all([next(), next(), next(), next()]).then(function () { return out; });
}
function st_renderFlow(body) {
  if (!st.flow) {
    body.innerHTML = '<p class="st-wait">' + esc(t("js.ha.studio.loading")) + "</p>";
    st_loadFlow().then(function (rows) { st.flow = rows; if (st.tab === "flow") st_renderFlow($("st-body")); });
    return;
  }
  const cols = [{}, {}, {}, {}], links = {}, idOf = {};
  st.flow.forEach(function (r) {
    const keys = [t("js.ha.studio.src_" + st_sourceOf(r.e.family)), st_clueOf(r.e.family), typePlural(r.d.type), r.d.name || r.d.ip];
    idOf[keys[3]] = r.d.id;
    keys.forEach(function (k, c) { cols[c][k] = (cols[c][k] || 0) + r.e.pts; });
    for (let c = 0; c < 3; c++) { const lk = c + "|" + keys[c] + "|" + keys[c + 1]; links[lk] = (links[lk] || 0) + r.e.pts; }
  });
  const W = 1000, rowH = 22, x = [20, 290, 560, 800], pos = [{}, {}, {}, {}];
  let H = 60;
  cols.forEach(function (col, c) {
    let y = 30;
    Object.keys(col).sort(function (a, b) { return col[b] - col[a]; }).forEach(function (k) { pos[c][k] = y; y += rowH; });
    H = Math.max(H, y + 10);
  });
  let svg = '<svg class="st-flow" viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="' + esc(t("js.ha.studio.tab_flow")) + '">';
  const max = Math.max.apply(null, Object.keys(links).map(function (k) { return links[k]; }).concat([1]));
  Object.keys(links).forEach(function (lk) {
    const p = lk.split("|"), c = +p[0], y1 = pos[c][p[1]] - 4, y2 = pos[c + 1][p[2]] - 4, x1 = x[c] + 150, x2 = x[c + 1] - 6, mx = (x1 + x2) / 2;
    const dev = c === 2 ? ' data-st-for="' + esc(idOf[p[2]] || "") + '"' : "";
    svg += '<path class="st-link st-c' + c + '"' + dev + ' d="M' + x1 + "," + y1 + " C" + mx + "," + y1 + " " + mx + "," + y2 + " " + x2 + "," + y2 +
      '" stroke-width="' + (1 + 7 * links[lk] / max).toFixed(1) + '"><title>' + esc(p[1] + " → " + p[2] + ": " + links[lk]) + "</title></path>";
  });
  cols.forEach(function (col, c) {
    Object.keys(col).forEach(function (k) {
      const label = esc(k.length > 24 ? k.slice(0, 23) + "…" : k);
      if (c === 3 && idOf[k]) svg += '<text class="st-node st-n3 st-pickable" data-st-dev="' + esc(idOf[k]) + '" tabindex="0" role="button" x="' + x[c] + '" y="' + pos[c][k] + '">' + label + "</text>";
      else svg += '<text class="st-node st-n' + c + '" x="' + x[c] + '" y="' + pos[c][k] + '">' + label + "</text>";
    });
  });
  body.innerHTML = '<p class="st-note">' + esc(t("js.ha.studio.flow_note")) + "</p>" + svg + "</svg>";
  st_markSelection();
}

// ---- radar
// The tree drawn: one hub per network, the devices of the router group as its inner hubs, every other device under its network;
// when there are more devices than four rows hold (stl_size), each network folds its quiet ones into "+N" (a tap opens them).
function st_model() {
  const hubs = {}, devices = [], members = {};
  (st.nets.length ? st.nets : [{ cidr: "0.0.0.0/0", name: "" }]).forEach(function (n) { hubs[n.cidr] = { key: n.cidr, parent: null, label: n.name || n.cidr }; members[n.cidr] = []; });
  const gw = st_gateway(), via = (S.roles && S.roles.via) || {}, through = {};
  Object.keys(via).forEach(function (ip) { if (via[ip] && via[ip].ip) through[via[ip].ip] = true; });
  S.list.forEach(function (d) {
    if (!d.ip || (gw && d.id === gw.id)) return;
    const n = st_netOf(d), key = n && hubs[n.cidr] ? n.cidr : Object.keys(hubs)[0];
    if (through[d.ip]) { hubs["dev:" + d.id] = { key: "dev:" + d.id, parent: key, label: d.name || d.ip, dev: d }; members["dev:" + d.id] = []; }
  });
  S.list.forEach(function (d) {
    if (!d.ip || (gw && d.id === gw.id) || hubs["dev:" + d.id]) return;
    const n = st_netOf(d), net = n && hubs[n.cidr] ? n.cidr : Object.keys(hubs)[0], owner = via[d.ip] && st_byIp()[via[d.ip].ip];
    members[owner && hubs["dev:" + owner.id] ? "dev:" + owner.id : net].push(d);
  });
  const total = Object.keys(members).reduce(function (sum, k) { return sum + members[k].length; }, 0), room = stl_size(total).capacity;
  const cap = total > room ? Math.max(st_CAP, Math.floor(room / Math.max(1, Object.keys(members).length))) : Infinity, folded = {};
  Object.keys(members).forEach(function (k) {
    const list = members[k].map(function (d) { return { key: "dev:" + d.id, hub: k, label: d.name || d.ip, problem: stp_isProblem(d), dev: d }; });
    const f = st.open[k] ? { shown: list, more: [] } : stl_foldDevices(list, cap);
    f.shown.forEach(function (x) { devices.push(x); });
    if (f.more.length) {
      devices.push({ key: "more:" + k, hub: k, label: "+" + f.more.length, more: f.more.length });
      f.more.forEach(function (x) { folded[x.key] = "more:" + k; });
    }
  });
  return { hubs: hubs, devices: devices, folded: folded };
}
function st_paths() { return (window.VedettaIcons && window.VedettaIcons.paths) || {}; }
function st_iconPath(type) { const P = st_paths(); return P[typeIcon(type)] || P[typeIcon("generic")] || ""; }
function st_glyph(d, x, y, size) {         // a 24-unit icon path, centred on x,y, `size` wide
  const k = size / 24;
  return '<path class="st-ic" d="' + d + '" transform="translate(' + (x - size / 2).toFixed(1) + " " + (y - size / 2).toFixed(1) + ") scale(" + k.toFixed(3) + ')"/>';
}
// A device: the colour of its group (.gc-<group>, the ring of the home page), faded when it is not online; a watched device that is
// offline (an alert of the Sentinel) gets a red badge.
function st_node(p, d, r, infra) {
  const s = stp_statusOf(d), alert = d.watch && !d.online, bx = (p.x + r * 0.78).toFixed(1), by = p.y - r * 0.78;
  const halo = s === "on" ? "" : '<circle class="st-halo" cx="' + p.x.toFixed(1) + '" cy="' + p.y.toFixed(1) + '" r="' + (r + 5).toFixed(1) + '"/>';
  const badge = alert ? '<g class="st-alert"><circle cx="' + bx + '" cy="' + by.toFixed(1) + '" r="6.5"/><text x="' + bx + '" y="' + (by + 3.5).toFixed(1) + '" text-anchor="middle">!</text></g>' : "";
  return '<g class="st-dev st-' + s + " gc-" + esc(d.type) + (infra ? " st-infra" : "") + '" data-st-dev="' + esc(d.id) + '" tabindex="0" role="button" aria-pressed="false" aria-label="' +
    esc((d.name || d.ip) + " · " + d.ip + " · " + t("js.ha.studio.st_" + s) + (alert ? " · " + t("js.ha.studio.lg_alert") : "")) + '">' + halo + '<circle cx="' + p.x.toFixed(1) + '" cy="' + p.y.toFixed(1) + '" r="' + r + '"/>' +
    st_glyph(st_iconPath(d.type), p.x, p.y, r * 1.15) + badge + "</g>";
}
function st_viewBox(v) { return v.x.toFixed(1) + " " + v.y.toFixed(1) + " " + v.w.toFixed(1) + " " + v.h.toFixed(1); }
function st_renderRadar(body) {
  const model = st_model(), size = stl_size(model.devices.length);
  const L = stl_radarLayout(model, { cx: 500, cy: 500, rDev: size.rDev, rHub: size.rHub, rows: size.rows, rowGap: size.rowGap });
  const base = { x: 500 - size.half, y: 500 - size.half, w: 2 * size.half, h: 2 * size.half };
  if (st.base.w !== base.w) st.view = null;                     // another size: the zoom of the old one has no meaning
  st.base = base;
  st_NET = { x: 500 + size.half - 70, y: 500 - size.half + 70 };
  const used = {};
  Object.keys(L.depth || {}).forEach(function (k) { if (L.pos[k]) used[Math.min(L.depth[k], size.rHub.length - 1)] = true; });
  const rings = size.rHub.filter(function (r, i) { return used[i]; }).concat(model.devices.length ? [size.rDev] : [])      // no empty ring (an inner hub level nobody uses)
    .map(function (r) { return '<circle class="st-ring" cx="500" cy="500" r="' + r.toFixed(1) + '"/>'; }).join("");
  st.layout = L;
  st.model = model;
  st.folded = model.folded;
  st.devHub = {};
  model.devices.forEach(function (x) { st.devHub[x.key] = x.hub; });
  let links = st_spoke(st_VED, st_ROUTER, "") + st_spoke(st_ROUTER, st_NET, ""), nodes = "", labels = "";
  // spokes: centre → network hub → its infrastructure and devices (the tree Vedetta knows, nothing more)
  Object.keys(model.hubs).forEach(function (k) {
    const h = model.hubs[k], p = L.pos[k];
    if (!p) return;
    const from = h.parent && L.pos[h.parent] ? L.pos[h.parent] : st_ROUTER;
    links += st_spoke(from, p, "");
    if (h.dev) { nodes += st_node(p, h.dev, 17, true); return; }
    nodes += '<g class="st-hub ' + st_netColour(k) + '" data-st-hub="' + esc(k) + '" tabindex="0" role="button" aria-label="' + esc(t("js.ha.studio.network") + " " + h.label) + '"><circle cx="' + p.x.toFixed(1) +
      '" cy="' + p.y.toFixed(1) + '" r="22"/>' + st_glyph(st_paths().lan || "", p.x, p.y, 24) + "</g>";
    labels += '<text class="st-hname" x="' + p.x.toFixed(1) + '" y="' + (p.y + 38).toFixed(1) + '" text-anchor="middle">' + esc(h.label) + "</text>";
  });
  model.devices.forEach(function (x) {
    const p = L.pos[x.key];
    if (!p) return;
    const hp = L.pos[x.hub];
    if (hp) links += st_spoke(hp, p, " st-leaf " + st_netColour(st_topHub(model, x.hub)));
    if (x.more) {
      nodes += '<g class="st-more" data-st-more="' + esc(x.hub) + '" tabindex="0" role="button" aria-label="' + esc(t("js.ha.studio.more", { n: x.more })) + '"><title>' + esc(t("js.ha.studio.more", { n: x.more })) +
        '</title><circle cx="' + p.x.toFixed(1) + '" cy="' + p.y.toFixed(1) + '" r="19"/><text x="' + p.x.toFixed(1) + '" y="' + (p.y + 5).toFixed(1) + '" text-anchor="middle">+' + x.more + "</text></g>";
      return;
    }
    nodes += st_node(p, x.dev, 13, false);
    if (p.row) return;                                          // on the inner rows the name would cover the dots: it is in the pop-up
    // the name along the radius, outward from the dot; turned on the left half so it never reads upside down
    const out = p.a !== undefined ? p.a : Math.atan2(p.y - 500, p.x - 500), lx = p.x + 20 * Math.cos(out), ly = p.y + 20 * Math.sin(out), right = Math.cos(out) >= 0;
    const deg = out * 180 / Math.PI + (right ? 0 : 180);
    labels += '<text class="st-dname" x="' + lx.toFixed(1) + '" y="' + (ly + 4).toFixed(1) + '" text-anchor="' + (right ? "start" : "end") + '" transform="rotate(' + deg.toFixed(1) +
      " " + lx.toFixed(1) + " " + ly.toFixed(1) + ')">' + esc(String(x.label).slice(0, 18)) + "</text>";
  });
  body.innerHTML = (st.on ? "" : '<p class="st-note">' + esc(t("js.ha.studio.off")) + "</p>") +
    '<svg class="st-radar' + (st.view ? " st-zoomed" : "") + '" viewBox="' + st_viewBox(st.view || st.base) + '" role="group" aria-label="' + esc(t("js.ha.studio.tab_radar")) + '" tabindex="0">' +
    '<g id="st-spokes" class="st-spokes"' + (st.lines ? "" : " hidden") + ">" + rings + links + '</g><g id="st-lines"></g>' + nodes + labels + st_core() + "</svg>";      // the switch «Lines» hides the rings too
  st_markSelection();
}
// The colour of a network: its place among the networks (the main one first), from the palette of the home page (.c1 .. .c8).
function st_netColour(key) { const i = st.nets.findIndex(function (n) { return n.cidr === key; }); return i < 0 ? "" : "c" + (i % 8 + 1); }
function st_topHub(model, key) { let k = key; const seen = {}; while (k && model.hubs[k] && model.hubs[k].parent && !seen[k]) { seen[k] = true; k = model.hubs[k].parent; } return k; }
function st_spoke(a, b, cls) {
  return '<line class="st-spoke' + cls + '" x1="' + a.x.toFixed(1) + '" y1="' + a.y.toFixed(1) + '" x2="' + b.x.toFixed(1) + '" y2="' + b.y.toFixed(1) + '"/>';
}
// The middle: the router of the house (the gateway card when Vedetta knows it), Vedetta next to it, the Internet at the edge.
function st_core() {
  const gw = st_gateway(), P = st_paths();
  const router = gw ? st_node(st_ROUTER, gw, 28, true).replace('class="st-dev', 'class="st-router st-clear st-dev')
    : '<g class="st-router st-clear"><circle cx="500" cy="500" r="28"/>' + st_glyph(P[typeIcon("router")] || "", 500, 500, 30) + "</g>";
  return router + '<text class="st-hname" x="500" y="452" text-anchor="middle">' + esc(gw ? (gw.name || gw.ip) : t("js.ha.studio.router")) + "</text>" +
    '<g class="st-vedetta"><circle cx="' + st_VED.x + '" cy="' + st_VED.y + '" r="20"/><text x="' + st_VED.x + '" y="' + (st_VED.y + 38) + '" text-anchor="middle">Vedetta</text></g>' +
    '<g class="st-internet" data-st-inet="1" tabindex="0" role="button" aria-label="' + esc(t("js.ha.studio.internet")) + '"><circle cx="' + st_NET.x + '" cy="' + st_NET.y + '" r="20"/>' +
    st_glyph(P.earth || "", st_NET.x, st_NET.y, 24) +
    '<text x="' + st_NET.x + '" y="' + (st_NET.y + 38) + '" text-anchor="middle">' + esc(t("js.ha.studio.internet")) + "</text></g>";
}
function st_applyView() {
  const svg = $("st-body") && $("st-body").querySelector("svg.st-radar");
  if (!svg) return;
  svg.setAttribute("viewBox", st_viewBox(st.view || st.base));
  svg.classList.toggle("st-zoomed", !!st.view);
}
function st_zoom(factor, at) {
  const v = st.view || st.base;
  st.view = stl_zoomView(st.view, at || { x: v.x + v.w / 2, y: v.y + v.h / 2 }, factor, st.base, st_ZOOM_MAX);
  st_applyView();
}
function st_toMap(svg, cx, cy) {
  const r = svg.getBoundingClientRect(), v = st.view || st.base;
  if (!r.width || !r.height) return { x: v.x + v.w / 2, y: v.y + v.h / 2 };
  return { x: v.x + (cx - r.left) / r.width * v.w, y: v.y + (cy - r.top) / r.height * v.h };
}

// The events at the playback clock, as dots of the colour of their service. Every time is the event's own: a dot leaves Vedetta when the
// question was sent and comes back when the answer arrived (never before it reached the device: the flight takes st_FLY_S, only to be
// seen); without an answer it stays red where it got. It travels along the dashed lines: Vedetta, the router, the hub of the network, the
// access point if there is one, the device (a folded device: its "+N"). What a device says by itself (mDNS, SSDP, DHCP) is a dot from the
// device to Vedetta. A run with no single answer (nmap, an ARP sweep) comes back at its real end. The measured time is not written here.
function st_way(ip, byIp) {
  const gw = st_gateway();
  if (gw && ip === gw.ip) return [st_VED, st_ROUTER];
  const d = byIp[ip];
  if (d && st.layout && st.model) {
    const key = st.folded["dev:" + d.id] || "dev:" + d.id, pts = stl_route(st.model.hubs, st.devHub, st.layout.pos, key);
    return pts.length ? [st_VED, st_ROUTER].concat(pts) : null;
  }
  if (d) return null;
  if (!st_isPrivate(ip)) return [st_VED, st_ROUTER, st_NET];      // a public address: the Internet, through the router
  const net = st.nets.find(function (n) { return st_inCidr(ip, n.cidr); }), hp = net && st.layout && st.layout.pos[net.cidr];
  return hp ? [st_VED, st_ROUTER, hp] : null;                       // no card: as far as the hub of its network (nothing is invented past it)
}
var st_PRIVATE = ["10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "169.254.0.0/16", "100.64.0.0/10", "127.0.0.0/8"];
function st_isPrivate(ip) { return st_PRIVATE.some(function (c) { return st_inCidr(ip, c); }); }
function st_along(pts, f) {                             // the point at fraction f (0..1) of a path of points
  f = Math.max(0, Math.min(1, f));
  const seg = [];
  let total = 0;
  for (let i = 1; i < pts.length; i++) { const l = Math.hypot(pts[i].x - pts[i - 1].x, pts[i].y - pts[i - 1].y); seg.push(l); total += l; }
  let left = f * total;
  for (let i = 1; i < pts.length; i++) {
    if (left <= seg[i - 1] || i === pts.length - 1) { const k = seg[i - 1] ? left / seg[i - 1] : 1; return { x: pts[i - 1].x + (pts[i].x - pts[i - 1].x) * k, y: pts[i - 1].y + (pts[i].y - pts[i - 1].y) * k }; }
    left -= seg[i - 1];
  }
  return pts[pts.length - 1];
}
var st_R = 7;
function st_dot(p, cls) { return '<circle class="st-dot ' + cls + '" cx="' + p.x.toFixed(1) + '" cy="' + p.y.toFixed(1) + '" r="' + st_R.toFixed(1) + '"/>'; }
function st_eventDots(e, clock, byIp, selIp) {
  const svc = " st-s-" + stp_serviceOf(e), targets = e.ips || (e.ip ? [e.ip] : []);
  if (!targets.length) return clock - e.ts < st_FLY_S ? '<circle class="st-pulse' + svc + '" cx="' + st_VED.x + '" cy="' + st_VED.y + '" r="' + (26 + 30 * (clock - e.ts) / st_FLY_S).toFixed(1) +
    '" style="stroke-width:' + (st_R * 0.45).toFixed(1) + '"/>' : "";
  let html = "";
  targets.forEach(function (ip) {
    const path = st_way(ip, byIp);
    if (!path) return;
    const end = path[path.length - 1], mine = selIp && ip === selIp ? " st-mine" : "";
    if (e.dir === "in") {                                // the device spoke: one dot towards Vedetta
      if (clock < e.ts + st_FLY_S) html += st_dot(st_along(path.slice().reverse(), (clock - e.ts) / st_FLY_S), "st-in" + svc + mine);
      return;
    }
    if (clock < e.ts + st_FLY_S) { html += st_dot(st_along(path, (clock - e.ts) / st_FLY_S), "st-out" + svc + mine); return; }
    if (e.result === "sent") return;                      // a packet that gets no answer by design (Wake-on-LAN)
    if (e.result === "timeout") {
      if (clock < e.end) html += st_dot(end, "st-out st-wait" + svc + mine);
      else if (clock < e.end + st_SHOW_S) html += st_dot(end, "st-miss" + svc + mine);
      return;
    }
    const back = Math.max(e.end, e.ts + st_FLY_S);
    if (clock < back) { html += st_dot(end, "st-out st-wait" + svc + mine); return; }
    if (clock < back + st_FLY_S) html += st_dot(st_along(path.slice().reverse(), (clock - back) / st_FLY_S), "st-back" + svc + mine);
  });
  return html;
}
function st_now() { return Date.now() / 1000 + st.skew; }
function st_gone(e) { return Math.max(e.end, e.ts + st_FLY_S) + st_FLY_S + st_SHOW_S; }      // after this the event draws nothing
// The events a frame may still draw: picked again at every poll (once a second), not in every frame.
function st_pickLive() {
  if (st.replay !== null) { st.live = st.events; return; }
  const from = st_now() - st_LAG_S - 1;
  st.live = st.events.filter(function (e) { return st_gone(e) >= from; });
}
// A dot keeps a size the eye can follow on a small screen: at least st_DOT_PX pixels, whatever the scale of the radar.
var st_DOT_PX = 5;
function st_dotRadius() {
  const svg = $("st-body") && $("st-body").querySelector("svg.st-radar"), v = st.view || st.base, w = svg ? svg.getBoundingClientRect().width : 0;
  return w > 0 ? Math.max(7, st_DOT_PX * v.w / w) : 7;
}
function st_drawFrame() {
  st.frame = null;
  if (!st_dlg.open) return;
  const clock = st.replay !== null ? st.replay + (Date.now() / 1000 - st.replayStart) : st_now() - st_LAG_S;
  const clk = $("st-clock");
  if (clk) clk.textContent = new Date(clock * 1000).toLocaleTimeString();
  const g = $("st-lines");
  if (g && st.layout) {
    const byIp = st_byIp(), sel = st.sel && st_devById(st.sel), selIp = sel ? sel.ip : null;
    st_R = st_dotRadius();
    let html = "";
    (st.replay !== null ? st.events : st.live).forEach(function (e) {
      if (e.ts > clock || clock > st_gone(e)) return;
      html += st_eventDots(e, clock, byIp, selIp);
    });
    g.innerHTML = html;
  }
  st.frame = requestAnimationFrame(st_drawFrame);
}

// ---- live list
// Live is the log (decision of 05/12): the same rows as the card on the home page (log.js logListHtml), with the live work of Vedetta at the
// Detailed level of the log. A row of a device opens its window.
function st_renderLive() {
  const body = $("st-body");
  if (!body || st.tab !== "live") return;
  const html = '<div class="st-levels" role="group" aria-label="' + esc(t("js.ha.log.level")) + '">' + logLevelPills("st-level") + "</div>" +
    '<div class="log-list st-log">' + logListHtml() + "</div>";
  if (body._html !== html) { body._html = html; body.innerHTML = html; }
  st_markSelection();
}

// ---- open, close, controls
export function openStudio(tab) {
  if (tab === "flow" || tab === "radar" || tab === "live") st.tab = tab;
  st.flow = null;
  st_render();
  if (!st_dlg.open) {
    if (typeof st_dlg.showModal === "function") st_dlg.showModal(); else st_dlg.setAttribute("open", "");
    if (snacksEl.children.length) raiseSnacks();
  }
  st_loadNets().then(function () { if (st.tab === "radar") st_renderRadar($("st-body")); st_renderKpi(); });
  st_pollEvents();
  if (st.tab === "live") fetchLog().then(st_renderLive);
  clearInterval(st.timer);
  st.timer = setInterval(function () { if (st_dlg.open) st_pollEvents(); else clearInterval(st.timer); }, st_POLL_MS);
  if (!st.frame) st.frame = requestAnimationFrame(st_drawFrame);
}
function st_hideTip() { const tip = $("st-tip"); if (tip) tip.hidden = true; }
function st_closeStudio() {
  clearInterval(st.timer);
  st_hideTip();
  if (st_dlg.open && typeof st_dlg.close === "function") st_dlg.close(); else st_dlg.removeAttribute("open");
}
st_dlg.addEventListener("cancel", function (e) { e.preventDefault(); st_closeStudio(); });          // Esc of the browser: the same close as the X
st_dlg.addEventListener("keydown", function (e) {
  if (e.key === "Escape") { e.preventDefault(); if ($("st-pop") && !$("st-pop").hidden) st_select(null, null); else st_closeStudio(); return; }      // the inner window first
  const el = e.target && e.target.closest ? e.target : null;
  if (!el) return;
  const pick = el.closest("[data-st-dev], [data-st-hub], [data-st-more], [data-st-inet]");
  if ((e.key === "Enter" || e.key === " ") && pick) { e.preventDefault(); pick.dispatchEvent(new MouseEvent("click", { bubbles: true })); return; }
  if (st.tab === "radar" && el.closest("svg.st-radar")) {
    if (e.key === "+" || e.key === "=") { e.preventDefault(); st_zoom(1.6); }
    else if (e.key === "-") { e.preventDefault(); st_zoom(1 / 1.6); }
    else if (e.key === "0") { e.preventDefault(); st.view = null; st_applyView(); }
  }
});
st_dlg.addEventListener("click", function (e) {
  if (st.drag && st.drag.moved) { st.drag = null; return; }            // the end of a pan is not a tap
  if (e.target.closest("[data-st-close]")) return st_closeStudio();
  if (e.target.closest("[data-st-pop-close]")) return st_select(null, null);
  const tab = e.target.closest("[data-st-tab]");
  if (tab) { st.tab = tab.dataset.stTab; st_render(); if (st.tab === "live") fetchLog().then(st_renderLive); return; }
  if (e.target.closest("[data-st-lines]")) {
    st.lines = !st.lines;
    st_saveLines();
    const g = $("st-spokes"), b = e.target.closest("[data-st-lines]");
    if (g) g.toggleAttribute("hidden", !st.lines);
    b.setAttribute("aria-pressed", String(st.lines));
    return;
  }
  const z = e.target.closest("[data-st-zoom]");
  if (z) { if (z.dataset.stZoom === "fit") { st.view = null; st_applyView(); } else st_zoom(z.dataset.stZoom === "in" ? 1.6 : 1 / 1.6); return; }
  if (e.target.closest("[data-st-live]")) { st.replay = null; st_pickLive(); const s = $("st-slider"); if (s) s.value = 1000; return; }
  const more = e.target.closest("[data-st-more]");
  if (more) { st.open[more.dataset.stMore] = true; st_renderRadar($("st-body")); return; }
  const hub = e.target.closest("[data-st-hub]");
  if (hub) return st_select(null, hub.dataset.stHub, hub);
  const inet = e.target.closest("[data-st-inet]");
  if (inet) return st_select(null, null, inet, true);
  const dev = e.target.closest("[data-st-dev]");
  if (dev) return st_select(dev.dataset.stDev, null, dev);
  const lvl = e.target.closest("[data-st-level]");            // the level of the log, the same as the card on the home page
  if (lvl) { setLogLevel(lvl.dataset.stLevel).then(st_renderLive); return; }
  const row = e.target.closest(".st-log [data-id]");          // a row of the log in Live
  if (row) return st_select(row.dataset.id, null, row);
  if (!e.target.closest("#st-pop")) st_select(null, null);
});
st_dlg.addEventListener("input", function (e) {
  if (e.target.id !== "st-slider" || !st.events.length) return;
  const first = st.events[0].ts, now = st_now() - st_LAG_S, v = +e.target.value;
  st.replay = v >= 1000 ? null : first + (now - first) * v / 1000;
  st_pickLive();
  st.replayStart = Date.now() / 1000;
});
// hover: who is under the pointer (a mouse only: on a touch screen the tap selects)
st_dlg.addEventListener("pointerover", function (e) {
  const tip = $("st-tip");
  if (!tip || e.pointerType !== "mouse") return;
  const n = e.target.closest && e.target.closest(".st-dev[data-st-dev]"), d = n && st_devById(n.dataset.stDev);
  if (!d) { tip.hidden = true; return; }
  tip.innerHTML = stp_tipHtml(d, st.events);
  tip.hidden = false;
  stp_placeTip(tip, e);
});
st_dlg.addEventListener("pointermove", function (e) {
  const tip = $("st-tip");
  if (tip && !tip.hidden) stp_placeTip(tip, e);
  // pan with one pointer (when zoomed), pinch with two, over the radar only
  if (!st.pointers[e.pointerId]) return;
  const svg = $("st-body") && $("st-body").querySelector("svg.st-radar");
  if (!svg) return;
  st.pointers[e.pointerId] = { x: e.clientX, y: e.clientY };
  const ids = Object.keys(st.pointers);
  if (ids.length === 2 && st.pinch) {
    const a = st.pointers[ids[0]], b = st.pointers[ids[1]], dist = Math.hypot(a.x - b.x, a.y - b.y);
    if (st.pinch.dist > 0) st_zoom(dist / st.pinch.dist, st_toMap(svg, (a.x + b.x) / 2, (a.y + b.y) / 2));
    st.pinch.dist = dist;
  } else if (ids.length === 1 && st.drag && st.view) {
    const r = svg.getBoundingClientRect(), dx = (e.clientX - st.drag.x) / (r.width || 1) * st.view.w, dy = (e.clientY - st.drag.y) / (r.height || 1) * st.view.h;
    if (Math.abs(e.clientX - st.drag.x) + Math.abs(e.clientY - st.drag.y) > 4) st.drag.moved = true;
    const b = st.base;
    st.view = { x: Math.min(Math.max(st.view.x - dx, b.x), b.x + b.w - st.view.w), y: Math.min(Math.max(st.view.y - dy, b.y), b.y + b.h - st.view.h), w: st.view.w, h: st.view.h };
    st.drag.x = e.clientX; st.drag.y = e.clientY;
    st_applyView();
  }
});
st_dlg.addEventListener("pointerdown", function (e) {
  if (!(e.target.closest && e.target.closest("svg.st-radar"))) return;
  st.pointers[e.pointerId] = { x: e.clientX, y: e.clientY };
  if (Object.keys(st.pointers).length === 2) { st.pinch = { dist: 0 }; st.drag = null; }
  else st.drag = { x: e.clientX, y: e.clientY, moved: false };
});
["pointerup", "pointercancel"].forEach(function (type) {
  st_dlg.addEventListener(type, function (e) {
    delete st.pointers[e.pointerId];
    if (Object.keys(st.pointers).length < 2) st.pinch = null;
  });
});
st_dlg.addEventListener("wheel", function (e) {
  const svg = e.target.closest && e.target.closest("svg.st-radar");
  if (!svg || !(e.ctrlKey || e.metaKey)) return;                    // a plain wheel scrolls the window
  e.preventDefault();
  const dy = e.deltaY * (e.deltaMode === 1 ? 16 : e.deltaMode === 2 ? 800 : 1);
  st_zoom(Math.exp(Math.max(-0.5, Math.min(0.5, -dy * 0.01))), st_toMap(svg, e.clientX, e.clientY));
}, { passive: false });
// The card of the Engine room on the home page (log.js) opens this window on Radar or Flow.
document.addEventListener("vedetta:engine-room", function (e) { openStudio(e.detail && e.detail.tab); });
