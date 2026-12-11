// SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
// The Flows (beta, setting "studio"; the card on the home page is studio-card.js): a read-only window that shows what Vedetta really does on
// the network, always live.
//   Radar — the router in the centre with Vedetta next to it, one hub per network, the infrastructure on the inner ring, the devices
//           outside, coloured by their group as in the ring of the home page; the size follows the number of devices, then rows (studio-layout.js).
//           Every dot is a real event of studio_events.py, coloured by its service: it travels along the dashed lines, leaves at the time
//           Vedetta asked and comes back at the time of the answer, or stays red without one; the measured time is in the pop-up and in Live;
//   Flow  — where each device's group comes from: source → clue → group → device, the widths are the points Vedetta counted (debug API);
//           drawn like the radar (the colours of the services and of the groups, moving lines); a tap on any node shows its way in and out;
//   Live  — the same events as a list, newest first, in the colour of their service.
// A clean window like the others (X first, title, the live light, the three tabs that never move, Lines and Fit on the radar): it stays open
// until its X or Esc. A tap on a device selects it inside the window (its pop-up, its lines in front); it never opens the card. Nothing is
// invented: no event, no line. The window only reads (GET): a test checks that this module never writes.
import { $, api, esc, icon, t, typeIcon, typePlural } from "./core.js";
import { S, raiseSnacks, snacksEl } from "./core-ui.js";
import { stl_foldDevices, stl_radarLayout, stl_route, stl_size, stl_zoomView } from "./studio-layout.js";
import { STP_SERVICES, stp_deviceHtml, stp_eventLabel, stp_internetHtml, stp_isProblem, stp_legendHtml, stp_loadClues, stp_networkHtml, stp_placeTip, stp_resultText, stp_serviceOf, stp_statusOf, stp_tipHtml } from "./studio-panel.js";

var st_dlg = $("studiodlg");
var st_POLL_MS = 1000, st_LAG_S = 2, st_SHOW_S = 2.5, st_FLY_S = 0.9, st_CAP = 8, st_ZOOM_MAX = 6;   // the live view runs st_LAG_S behind the clock, so every event is drawn at its real pace
var st_TABS = ["radar", "flow", "live"], st_LIVE_MAX = 150;
// Fixed places: the router of the house in the middle, Vedetta next to it (it talks to the router and, through it, to the other networks
// and to the Internet), the Internet at the edge.
var st_ROUTER = { x: 500, y: 500 }, st_VED = { x: 500, y: 570 }, st_NET = { x: 930, y: 70 }, st_LINES_KEY = "vedetta-studio-lines";
var st_BASE = { x: 0, y: 0, w: 1000, h: 1000 };
var st = { tab: "radar", lines: st_linesPref(), events: [], live: [], skew: 0, last: 0, on: false, ok: null, timer: null, frame: null, nets: [], main: null, flow: null,
  flowSel: null, svc: null, legendOpen: false, liveSeen: null, hot: "", sel: null, hub: null, inet: false, open: {}, view: null, base: st_BASE, layout: null, model: null, devHub: {}, folded: {},
  drag: null, pinch: null, pointers: {} };

function st_linesPref() { try { return localStorage.getItem(st_LINES_KEY) !== "0"; } catch (err) { return true; } }
function st_saveLines() { try { localStorage.setItem(st_LINES_KEY, st.lines ? "1" : "0"); } catch (err) { /* only this browser forgets it */ } }

// ---- data (GET only)
function st_pollEvents() {
  return api("/api/studio/events?after=" + st.last).then(function (d) {
    st.on = !!d.on;
    st.ok = true;
    if (typeof d.now === "number") st.skew = d.now - Date.now() / 1000;      // the clock of the record: a phone a few seconds off still sees every dot
    const fresh = d.events || [];
    fresh.forEach(function (e) { st.events.push(e); st.last = Math.max(st.last, e.id); });
    if (st.events.length > 12000) st.events = st.events.slice(-10000);
    st_pickLive();
    if (st.tab === "live") st_renderLive();
    if (st.tab === "flow") st_flowPulse(fresh);
    st_renderLegend();
    st_paintLive();
  }).catch(function () { st.ok = false; st_paintLive(); /* the next poll tries again */ });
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
// The head: X, title, the live light of Vedetta; then the tabs Radar · Flow · Live, always the same buttons in the same place, and the tools of
// the radar (Lines, Fit) after them: on the other views the tools stay where they are, only invisible, so nothing moves.
function st_header() {
  const tabs = st_TABS.map(function (k) {
    return '<button type="button" class="pill md rp st-tab" data-st-tab="' + k + '" aria-pressed="' + (st.tab === k) + '">' + esc(t("js.ha.studio.tab_" + k)) + "</button>";
  }).join("");
  const lines = '<button type="button" class="pill md rp" data-st-lines="1" aria-pressed="' + st.lines + '">' + esc(t("js.ha.studio.lines")) + "</button>";
  const fit = '<button type="button" class="icon-btn rp st-zb" data-st-zoom="fit" aria-label="' + esc(t("js.ha.studio.zoom_fit")) + '" title="' + esc(t("js.ha.studio.zoom_fit")) + '">' +
    icon("fit-to-screen-outline") + "</button>";
  return {
    head: '<div class="mi-header st-head"><button type="button" class="icon-btn touch rp" data-st-close="1" aria-label="' + esc(t("js.ha.more.close")) + '">' + icon("close") +
      '</button><div class="mi-titles"><h2 class="mi-title" id="studiodlg-title">' + esc(t("js.ha.studio.title")) + "</h2></div>" +
      '<span class="live st-live" id="st-live" role="status"><span class="live-dot"></span></span></div>',
    bar: '<div class="st-bar"><div class="st-tabs" role="group">' + tabs + '</div><div class="st-tools" id="st-tools">' + lines + fit + "</div></div>",
  };
}
// The layout: X, title and the live light on top on the left, as in every window of Vedetta; on a wide screen the view takes the rest, with
// one column on the right (the tabs, the tools, the legend); on a narrow one everything goes in one column, the tabs above the view and the
// legend under it (67-studio.css: the right column becomes "display: contents" and each part takes its place).
function st_render() {
  const h = st_header();
  st_dlg.innerHTML = '<div class="mi st">' + h.head +
    '<div class="st-main"><div class="mi-body st-body" id="st-body"></div><div class="st-pop" id="st-pop" role="dialog" aria-modal="false" hidden></div></div>' +
    '<div class="st-right">' + h.bar + '<div class="st-legend" id="st-legend"></div></div>' +
    '<div class="st-tip" id="st-tip" role="tooltip" hidden></div></div>';
  st.legendKey = "";
  st_markTabs();
  st_renderTab();
  st_renderLegend();
  st_paintLive();
}
// The light: green and pulsing while Vedetta answers and records, red when the window cannot reach it (the same light as the home page).
function st_paintLive() {
  const el = $("st-live");
  if (!el) return;
  const ok = st.ok === true && S.link !== false, bad = st.ok === false || S.link === false;
  el.classList.toggle("ok", ok && st.on);
  el.classList.toggle("bad", bad);
  const label = bad ? t("js.ha.live.offline") : ok ? t("js.ha.live") : t("js.ha.live.connecting");
  if (el.title !== label) { el.title = label; el.setAttribute("aria-label", label); }
}
function st_markTabs() {
  st_dlg.querySelectorAll("[data-st-tab]").forEach(function (b) { b.setAttribute("aria-pressed", String(b.dataset.stTab === st.tab)); });
  const tools = $("st-tools");
  if (tools) {
    const off = st.tab === "live";
    tools.classList.toggle("st-off", off);
    tools.classList.toggle("st-flowtools", st.tab === "flow");
    if (off) tools.setAttribute("inert", ""); else tools.removeAttribute("inert");
    tools.setAttribute("aria-hidden", String(off));
  }
}
function st_setTab(k) {
  if (st_TABS.indexOf(k) < 0 || k === st.tab) return;
  st.tab = k;
  st.flowSel = null;
  st.view = null;                                                  // each view starts whole (the Flow sets its own first view)
  st_select(null, null);
  st_markTabs();
  st_renderTab();
}
// The legend, three blocks: the services seen (a tap shows only that service; the one passing now lights up), the shapes of an exchange, the
// groups of the devices that are here. Rebuilt only when what it lists changes.
function st_renderLegend() {
  const lg = $("st-legend");
  if (!lg) return;
  const html = stp_legendHtml(st.events, S.list.filter(function (d) { return d.ip; }), st.svc);
  if (lg._html !== html) { lg._html = html; lg.innerHTML = html; st.hot = ""; st_markLegend(); }
}
function st_markLegend() {
  const lg = $("st-legend"), b = lg && lg.querySelector("[data-st-lg-toggle]");
  if (!lg) return;
  lg.classList.toggle("st-lg-open", !!st.legendOpen);
  if (b) b.setAttribute("aria-expanded", String(!!st.legendOpen));
}
function st_renderTab() {
  const body = $("st-body");
  if (!body) return;
  body.classList.toggle("st-fill", st.tab !== "live");           // the radar and the Flow fill the window (they zoom and move), Live scrolls
  body.classList.remove("st-has-sel");
  body._html = "";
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
// Three sources: what the devices announce by themselves on the network (mDNS, SSDP/UPnP), what Home Assistant knows, and everything else,
// which Vedetta found itself (its questions: ports, pages, APIs, cameras; and what it reads: the maker of the MAC, the name, the role in the
// network, its signatures).
var st_SOURCE_OF = [[/^(svc:|cast|androidtv|upnp:)/, "announce"], [/^(ha|ha_entities)$/, "ha"], [/^manual$/, "you"], [/./, "vedetta"]];
function st_clueOf(family) {
  const f = String(family || "");
  if (/^(svc:|cast|androidtv)/.test(f)) return "mDNS";
  if (/^upnp:/.test(f)) return "UPnP / SSDP";
  if (/^(port|nmap)/.test(f)) return "nmap";
  if (/^api:/.test(f)) return "API";
  if (/^(onvif|rtsp)$/.test(f)) return "ONVIF / RTSP";
  if (f === "ha") return t("js.ha.studio.p_ha_dev");
  if (f === "ha_entities") return t("js.ha.studio.p_ha_ent");
  if (f === "manual") return t("js.ha.studio.p_manual");
  if (f === "none") return t("js.ha.studio.p_none");
  if (/^(words|purpose|model)$/.test(f)) return t("js.ha.studio.p_name");
  if (f === "brand") return t("js.ha.studio.p_maker");
  if (/^(role|gateway)$/.test(f)) return t("js.ha.studio.p_role");
  if (/^sig:/.test(f)) return t("js.ha.studio.p_sig");
  return t("js.ha.studio.p_platform");
}
function st_sourceOf(family) { const hit = st_SOURCE_OF.find(function (r) { return r[0].test(String(family || "")); }); return hit ? hit[1] : "vedetta"; }
// The rows of one device: the points Vedetta counted. #95: every device is in the Flow. A type chosen by hand comes from the person; a
// device without a single clue gets its own node (a thin line), instead of missing from the drawing.
function st_flowRows(d, ty, out) {
  const counted = (ty.evidence || []).filter(function (e) { return e.counted !== false && e.pts > 0; });
  counted.forEach(function (e) { out.push({ d: d, e: e }); });
  if (ty.manual) out.push({ d: d, e: { family: "manual", pts: 1 } });
  else if (!counted.length) out.push({ d: d, e: { family: "none", pts: 1 } });
}
function st_loadFlow() {
  const devs = S.list.filter(function (d) { return d.id; }), out = [];
  let i = 0;
  function next() {
    if (i >= devs.length) return Promise.resolve();
    const d = devs[i++];
    return api("/api/ha/devices/" + encodeURIComponent(d.id) + "/debug").then(function (dbg) { st_flowRows(d, (dbg && dbg.type) || {}, out); }).catch(function () { /* a device that went away: skipped */ }).then(next);
  }
  return Promise.all([next(), next(), next(), next()]).then(function () { return out; });
}
// The colour of a clue: the service it came through, the same colour as its dots on the radar (none for what Vedetta read in a name or a table).
function st_clueSvc(family) {
  const f = String(family || "");
  if (/^(svc:|cast|androidtv)/.test(f)) return "mdns";
  if (/^upnp:/.test(f)) return "upnp";
  if (/^(port|nmap)/.test(f)) return "nmap";
  if (/^api:/.test(f)) return "web";
  if (/^(onvif|rtsp)$/.test(f)) return "cam";
  if (/^(ha|ha_entities)$/.test(f)) return "ha";
  return "none";
}
var st_SOURCE_ICON = { vedetta: "radar", announce: "access-point", ha: "home-assistant", you: "pencil" };
// The graph of the Flow: one node per source, clue, group and device, one line per pair, as wide as the points; drawn in pixels at its own
// size (the window scrolls it, sideways and up and down, and a mouse can drag it). Every node can be tapped: its way in and out stays lit,
// the rest fades (st_markFlow).
function st_flowGraph(width) {
  const first = 0, cols = [{}, {}, {}, {}], chains = [];
  function node(c, k, make) { if (!cols[c][k]) cols[c][k] = make(); return cols[c][k]; }
  st.flow.forEach(function (r) {
    const src = st_sourceOf(r.e.family), svc = st_clueSvc(r.e.family), name = r.d.name || r.d.ip;
    const n = [
      node(0, src, function () { return { label: t("js.ha.studio.src_" + src), icon: st_SOURCE_ICON[src], pts: 0 }; }),
      node(1, st_clueOf(r.e.family) + "" + svc, function () { return { label: st_clueOf(r.e.family), svc: svc, pts: 0 }; }),
      node(2, r.d.type, function () { return { label: typePlural(r.d.type), type: r.d.type, pts: 0 }; }),
      node(3, r.d.id, function () { return { label: name, type: r.d.type, dev: r.d, pts: 0 }; }),
    ];
    n.forEach(function (x) { x.pts += r.e.pts; });
    chains.push({ nodes: n, pts: r.e.pts, svc: svc, type: r.d.type });
  });
  const used = cols, ncol = 4, pad = 8, narrow = width < 600;
  // every column as wide as its longest name (within limits), with room for the curves between them: the drawing keeps its size and the
  // window scrolls it, sideways and up and down, instead of squeezing the names; on a wide window the spare room goes between the columns
  const room = used.map(function (col, c) {
    const longest = Math.max.apply(null, Object.keys(col).map(function (k) { return String(col[k].label).length; }).concat([4]));
    return Math.min(c === 3 ? 240 : 210, Math.max(110, longest * 7 + (c === 3 ? 34 : 40)));
  });
  const need = room.reduce(function (a, b) { return a + b; }, 0), gapMin = narrow ? 120 : 150;      // room for the curves: they stay soft, not upright
  const gapC = Math.max(gapMin, (width - 2 * pad - need) / (ncol - 1));
  const xs = [], ws = [];
  let at = pad;
  room.forEach(function (w) { xs.push(at); ws.push(w); at += w + gapC; });
  width = Math.ceil(at - gapC + pad);
  const rowH = 30, top = 40;
  const lists = used.map(function (col) { return Object.keys(col).map(function (k) { return col[k]; }).sort(function (a, b) { return b.pts - a.pts; }); });
  // the devices in the order of their groups (the heaviest group first), one row each; every other node at the height of what it leads to
  // (the mean of its lines, by points), pushed down only as far as needed to keep a row between two nodes: a group stands next to its
  // devices, a clue next to its groups, so the lines stay short and cross little.
  const gw = {};
  chains.forEach(function (ch) { gw[ch.type] = (gw[ch.type] || 0) + ch.pts; });
  lists[ncol - 1].sort(function (a, b) { return (gw[b.type] - gw[a.type]) || (b.pts - a.pts); });
  lists.forEach(function (list, c) { list.forEach(function (x, i) { x.c = c; x.id = "n" + c + "_" + i; x.x = xs[c]; x.w = ws[c]; }); });
  lists[ncol - 1].forEach(function (x, i) { x.y = top + i * rowH + rowH / 2; });
  for (let c = ncol - 2; c >= 0; c--) {
    const sum = {}, wt = {};
    chains.forEach(function (ch) { const a = ch.nodes[c], b = ch.nodes[c + 1]; sum[a.id] = (sum[a.id] || 0) + b.y * ch.pts; wt[a.id] = (wt[a.id] || 0) + ch.pts; });
    lists[c].forEach(function (x) { x.want = wt[x.id] ? sum[x.id] / wt[x.id] : top; });
    lists[c].sort(function (a, b) { return a.want - b.want; });
    let prev = -Infinity;
    lists[c].forEach(function (x) { x.y = Math.max(x.want, prev + rowH, top + rowH / 2); prev = x.y; });
  }
  const bottom = Math.max.apply(null, lists.map(function (l) { return l.length ? l[l.length - 1].y : 0; }));
  const links = {};
  chains.forEach(function (ch) {
    for (let c = 0; c < ch.nodes.length - 1; c++) {
      const a = ch.nodes[c], b = ch.nodes[c + 1], id = a.id + "-" + b.id;
      if (!links[id]) links[id] = { id: id, a: a, b: b, pts: 0, cls: b.c === ncol - 1 ? "gc-" + b.type : "st-s-" + ch.svc };
      links[id].pts += ch.pts;
    }
    ch.links = [];
    for (let c = 0; c < ch.nodes.length - 1; c++) ch.links.push(ch.nodes[c].id + "-" + ch.nodes[c + 1].id);
  });
  return { narrow: narrow, lists: lists, links: Object.keys(links).map(function (k) { return links[k]; }), chains: chains, ncol: ncol, first: first, W: width, H: bottom + rowH / 2 + 12, xs: xs };
}
function st_clip(s, room) { const n = Math.max(4, Math.floor(room / 6.6)); return s.length > n ? s.slice(0, n - 1) + "…" : s; }
// a node: a pill of the colour of its service or group with a dot (on a phone without the dot: its colour is the pill), a device as on the radar
function st_flowNode(x, last, narrow) {
  const y = x.y.toFixed(1), attrs = ' data-st-node="' + x.id + '" data-col="' + x.c + '" tabindex="0" role="button" aria-pressed="false" aria-label="' + esc(x.label + " · " + x.pts) + '"';
  if (last) {             // a device: the dot of its group with its icon, as on the radar, and its name
    const s = stp_statusOf(x.dev);
    return '<g class="st-fn st-fdev st-' + s + " gc-" + esc(x.type) + '"' + attrs + ' data-ip="' + esc(x.dev.ip || "") + '"><title>' + esc(x.label + " · " + (x.dev.ip || "")) + "</title>" +
      '<circle cx="' + (x.x + 11).toFixed(1) + '" cy="' + y + '" r="10"/>' + st_glyph(st_iconPath(x.type), x.x + 11, x.y, 13) +
      '<text x="' + (x.x + 27).toFixed(1) + '" y="' + y + '">' + esc(st_clip(x.label, x.w - 30)) + "</text></g>";
  }
  const cls = x.svc ? " st-fclue st-s-" + x.svc : x.type ? " st-fgroup gc-" + esc(x.type) : " st-fsrc";
  const mark = narrow ? "" : x.icon ? st_glyph(st_paths()[x.icon] || "", x.x + 13, x.y, 14) : '<circle class="st-fdot" cx="' + (x.x + 12).toFixed(1) + '" cy="' + y + '" r="4.5"/>';
  const tx = narrow ? 9 : 24;
  return '<g class="st-fn' + cls + '"' + attrs + "><title>" + esc(x.label + " · " + x.pts) + "</title>" +
    '<rect x="' + x.x.toFixed(1) + '" y="' + (x.y - 11).toFixed(1) + '" width="' + x.w.toFixed(1) + '" height="22" rx="11"/>' + mark +
    '<text x="' + (x.x + tx).toFixed(1) + '" y="' + y + '">' + esc(st_clip(x.label, x.w - tx - 6)) + "</text></g>";
}
function st_renderFlow(body) {
  if (!st.flow) {
    body.innerHTML = '<p class="st-wait">' + esc(t("js.ha.studio.loading")) + "</p>";
    st_loadFlow().then(function (rows) { st.flow = rows; if (st.tab === "flow") st_renderFlow($("st-body")); });
    return;
  }
  if (!st.flow.length) { body.innerHTML = '<p class="st-wait">' + esc(t("js.ha.studio.flow_none")) + "</p>"; return; }
  const G = st_flowGraph(Math.max(320, (body.clientWidth || 1000) - 24));
  st.graph = G;
  const max = Math.max.apply(null, G.links.map(function (l) { return l.pts; }).concat([1])), moving = G.links.length <= 400;
  let lines = "", flowing = "";
  G.links.forEach(function (l) {
    const x1 = l.a.x + l.a.w, y1 = l.a.y, x2 = l.b.x, y2 = l.b.y, mx = (x1 + x2) / 2;
    const d = "M" + x1.toFixed(1) + "," + y1.toFixed(1) + " C" + mx.toFixed(1) + "," + y1.toFixed(1) + " " + mx.toFixed(1) + "," + y2.toFixed(1) + " " + x2.toFixed(1) + "," + y2.toFixed(1);
    lines += '<path class="st-link ' + l.cls + '" data-st-link="' + l.id + '" d="' + d + '" stroke-width="' + (1.5 + 8 * l.pts / max).toFixed(1) + '"><title>' +
      esc(l.a.label + " → " + l.b.label + ": " + l.pts) + "</title></path>";
    if (moving) flowing += '<path class="st-flowing ' + l.cls + '" data-st-link="' + l.id + '" d="' + d + '"/>';
  });
  const heads = ["col_src", "col_clue", "col_group", "col_dev"].slice(G.first).map(function (k, c) {
    return '<text class="st-fhead" x="' + G.xs[c].toFixed(1) + '" y="16">' + esc(t("js.ha.studio." + k)) + "</text>";
  }).join("");
  let nodes = "";
  G.lists.forEach(function (list, c) { list.forEach(function (x) { nodes += st_flowNode(x, c === G.ncol - 1, false); }); });
  // Zoom and move as on the radar (st_zoom, the pointers, the wheel): the whole drawing is the base, with the shape of the window so a view
  // always fills it; the first view is at its real size (a pixel is a pixel, the names readable) where the drawing starts, the first
  // source; Centre shows all of it.
  const ew = body.clientWidth || 1000, eh = body.clientHeight || 700, a = ew / eh;
  const bw = Math.max(G.W, G.H * a), bh = bw / a;
  st.base = { x: (G.W - bw) / 2, y: 0, w: bw, h: bh };
  st.zmax = Math.max(st_ZOOM_MAX, 3 * bw / ew);
  const firstY = Math.min.apply(null, G.lists[0].map(function (x) { return x.y; }).concat([Infinity]));
  st.view = null;
  if (bw > ew) {
    // as wide as the drawing when the names stay readable (a wide window), else at its real size from the left (a phone)
    const k = ew / G.W >= 0.75 ? G.W / ew : 1, vw = ew * k, vh = eh * k;
    const y = Math.max(0, Math.min((isFinite(firstY) ? firstY : 0) - 70 * k, bh - vh));
    st.view = vw >= bw - 0.5 ? null : { x: Math.max(st.base.x, Math.min(0, st.base.x + bw - vw)), y: y, w: vw, h: vh };
  }
  body.innerHTML = '<svg class="st-flow' + (st.view ? " st-zoomed" : "") + '" viewBox="' + st_viewBox(st.view || st.base) + '" role="group" aria-label="' + esc(t("js.ha.studio.tab_flow")) + '" tabindex="0">' +
    heads + '<g class="st-flines">' + lines + '</g><g class="st-fmove">' + flowing + '</g><g id="st-fpulse"></g>' + nodes + "</svg>";
  st_markFlow();
}
// A tap on a node: every chain (one clue of one device) through it stays lit, with the nodes before and after it; a second tap, or a tap
// anywhere else, brings back the whole flow. A device also opens its pop-up, as on the radar.
function st_markFlow() {
  const body = $("st-body"), G = st.graph;
  if (!body || !G || st.tab !== "flow") return;
  const nodes = {}, links = {};
  if (st.flowSel) G.chains.forEach(function (ch) {
    if (!ch.nodes.some(function (n) { return n.id === st.flowSel; })) return;
    ch.nodes.forEach(function (n) { nodes[n.id] = true; });
    ch.links.forEach(function (l) { links[l] = true; });
  });
  body.classList.toggle("st-has-sel", !!st.flowSel);
  body.querySelectorAll("[data-st-node]").forEach(function (n) {
    const on = !!nodes[n.dataset.stNode];
    n.classList.toggle("st-sel", on);
    n.classList.toggle("st-picked", n.dataset.stNode === st.flowSel);
    n.setAttribute("aria-pressed", String(n.dataset.stNode === st.flowSel));
  });
  body.querySelectorAll("[data-st-link]").forEach(function (l) { l.classList.toggle("st-sel", !!links[l.dataset.stLink]); });
}
function st_flowPick(id) {
  st.flowSel = st.flowSel === id ? null : id;
  const G = st.graph, last = G && G.lists[G.ncol - 1].find(function (x) { return x.id === st.flowSel; });
  st.sel = last ? last.dev.id : null;
  st.hub = null;
  st.inet = false;
  if (st.sel) st_showPop(); else st_hidePop();
  st_markFlow();
}
// The live events on the Flow: the device that answers (or speaks) and the clue of the same service pulse once, in the colour of the service.
function st_flowPulse(events) {
  const body = $("st-body"), layer = $("st-fpulse"), G = st.graph;
  if (!body || !layer || !G || !events.length) return;
  const byIp = {}, bySvc = {};
  G.lists[G.ncol - 1].forEach(function (x) { if (x.dev.ip) byIp[x.dev.ip] = x; });
  G.lists[G.ncol - 3 >= 0 ? G.ncol - 3 : 0].forEach(function (x) { if (x.svc) bySvc[x.svc] = x; });
  let html = "";
  events.slice(-30).forEach(function (e) {
    const svc = stp_serviceOf(e), ips = e.ips || (e.ip ? [e.ip] : []);
    ips.forEach(function (ip) { const x = byIp[ip]; if (x) html += '<circle class="st-fping st-s-' + svc + '" cx="' + (x.x + 11).toFixed(1) + '" cy="' + x.y.toFixed(1) + '" r="10"/>'; });
    const c = bySvc[svc];
    if (c && ips.length) html += '<rect class="st-fping st-s-' + svc + '" x="' + c.x.toFixed(1) + '" y="' + (c.y - 11).toFixed(1) + '" width="' + c.w.toFixed(1) + '" height="22" rx="11"/>';
  });
  if (!html) return;
  layer.insertAdjacentHTML("beforeend", html);
  const added = Array.from(layer.children).slice(-((html.match(/st-fping/g) || []).length));
  setTimeout(function () { added.forEach(function (n) { n.remove(); }); }, 1400);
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
var st_ZOOMABLE = "svg.st-radar, svg.st-flow";      // the radar and the Flow zoom and move the same way
function st_applyView() {
  const svg = $("st-body") && $("st-body").querySelector(st_ZOOMABLE);
  if (!svg) return;
  svg.setAttribute("viewBox", st_viewBox(st.view || st.base));
  svg.classList.toggle("st-zoomed", !!st.view);
}
function st_zoom(factor, at) {
  const v = st.view || st.base;
  st.view = stl_zoomView(st.view, at || { x: v.x + v.w / 2, y: v.y + v.h / 2 }, factor, st.base, st.tab === "flow" ? st.zmax || st_ZOOM_MAX : st_ZOOM_MAX);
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
  const clock = st_now() - st_LAG_S, hot = {};
  const g = $("st-lines");
  st.live.forEach(function (e) { if (e.ts <= clock && clock <= st_gone(e)) hot[stp_serviceOf(e)] = true; });
  if (g && st.layout) {
    const byIp = st_byIp(), sel = st.sel && st_devById(st.sel), selIp = sel ? sel.ip : null;
    st_R = st_dotRadius();
    let html = "";
    st.live.forEach(function (e) {
      if (e.ts > clock || clock > st_gone(e)) return;
      if (st.svc && stp_serviceOf(e) !== st.svc) return;            // a service picked in the legend: only its dots
      html += st_eventDots(e, clock, byIp, selIp);
    });
    g.innerHTML = html;
  }
  st_markHot(Object.keys(hot).sort().join());
  st.frame = requestAnimationFrame(st_drawFrame);
}
// The services passing now light up in the legend (a soft glow while their dots are on their way, never a flash).
function st_markHot(key) {
  if (key === st.hot) return;
  st.hot = key;
  const on = key ? key.split(",") : [];
  st_dlg.querySelectorAll(".st-lg-svc[data-st-svc]").forEach(function (c) { c.classList.toggle("st-hot", on.indexOf(c.dataset.stSvc) >= 0); });
}

// ---- live list
// Live: the exchanges of the record, newest first, each with the dot of its service in the shape of the radar (full: Vedetta asks; a ring: the
// device speaks; red: no answer), what it was, with whom, the time and the measured time. A new row comes in with a soft light. A row of a
// device selects it (its pop-up). A service picked in the legend keeps only its rows.
function st_liveRow(e, byIp, fresh) {
  const svc = stp_serviceOf(e), ip = e.ip || "", d = ip ? byIp[ip] : null, res = stp_resultText(e);
  const who = d ? d.name || ip : ip || (e.ips ? t("js.ha.studio.n_addresses", { n: e.ips.length }) : "");
  const shape = e.result === "timeout" ? "st-ev-miss" : e.dir === "in" ? "st-ev-in" : "st-ev-out";
  return '<li class="st-ev st-s-' + svc + " st-r-" + esc(e.result || "heard") + (fresh ? " st-new" : "") + '" data-st-ev="' + esc(String(e.id)) + '"' + (d ? ' data-st-dev="' + esc(d.id) + '" role="button" tabindex="0"' : "") + ">" +
    '<i class="st-ev-dot ' + shape + '"></i><span class="st-ev-t">' + esc(new Date(e.ts * 1000).toLocaleTimeString()) + "</span>" +
    '<span class="st-ev-what"><b>' + esc(stp_eventLabel(e)) + "</b>" + (who ? '<span class="st-ev-who">' + esc(who) + "</span>" : "") + "</span>" +
    '<span class="st-ev-res">' + esc(res) + "</span></li>";
}
function st_renderLive() {
  const body = $("st-body");
  if (!body || st.tab !== "live") return;
  const byIp = st_byIp(), seen = st.liveSeen, now = {};
  const list = st.events.filter(function (e) { return !st.svc || stp_serviceOf(e) === st.svc; }).slice(-st_LIVE_MAX).reverse();
  const html = list.length ? '<ol class="st-evs">' + list.map(function (e) { now[e.id] = true; return st_liveRow(e, byIp, seen && !seen[e.id]); }).join("") + "</ol>"
    : '<p class="st-wait">' + esc(t("js.ha.studio.off")) + "</p>";
  st.liveSeen = now;
  if (body._html !== html) {
    // the list is drawn again every second: the row that had the focus (the keyboard) gets it back, at its place
    const had = document.activeElement && body.contains(document.activeElement) && document.activeElement.dataset ? document.activeElement.dataset.stEv : null;
    body._html = html;
    body.innerHTML = html;
    const again = had && body.querySelector('[data-st-ev="' + had + '"]');
    if (again) again.focus({ preventScroll: true });
  }
  st_markSelection();
}

// ---- open, close, controls
export function openStudio(tab) {
  st.tab = st_TABS.indexOf(tab) >= 0 ? tab : "radar";             // Radar first, unless a tile asked for another view
  st.flow = null;
  st.flowSel = null;
  st.liveSeen = null;
  st.ok = null;
  st_render();
  if (!st_dlg.open) {
    if (typeof st_dlg.showModal === "function") st_dlg.showModal(); else st_dlg.setAttribute("open", "");
    if (snacksEl.children.length) raiseSnacks();
  }
  st_loadNets().then(function () { if (st.tab === "radar") st_renderRadar($("st-body")); });
  st_pollEvents();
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
  const pick = el.closest("[data-st-dev], [data-st-hub], [data-st-more], [data-st-inet], [data-st-node], [data-st-svc]");
  if ((e.key === "Enter" || e.key === " ") && pick) { e.preventDefault(); pick.dispatchEvent(new MouseEvent("click", { bubbles: true })); return; }
  if (el.closest(st_ZOOMABLE)) {
    if (e.key === "+" || e.key === "=") { e.preventDefault(); st_zoom(1.6); }
    else if (e.key === "-") { e.preventDefault(); st_zoom(1 / 1.6); }
    else if (e.key === "0") { e.preventDefault(); st.view = null; st_applyView(); }
  }
});
st_dlg.addEventListener("click", function (e) {
  if (st.drag && st.drag.moved) { st.drag = null; return; }            // the end of a pan is not a tap
  if (e.target.closest("[data-st-close]")) return st_closeStudio();
  if (e.target.closest("[data-st-pop-close]")) { if (st.flowSel) { st.flowSel = null; st_markFlow(); } return st_select(null, null); }
  const tab = e.target.closest("[data-st-tab]");
  if (tab) { st_setTab(tab.dataset.stTab); return; }
  if (e.target.closest("[data-st-lines]")) {
    st.lines = !st.lines;
    st_saveLines();
    const g = $("st-spokes"), b = e.target.closest("[data-st-lines]");
    if (g) g.toggleAttribute("hidden", !st.lines);
    b.setAttribute("aria-pressed", String(st.lines));
    return;
  }
  const z = e.target.closest("[data-st-zoom]");
  if (z) { st.view = null; st_applyView(); return; }               // Fit: the whole radar in the middle of the window
  if (e.target.closest("[data-st-lg-toggle]")) { st.legendOpen = !st.legendOpen; st_markLegend(); return; }
  const svc = e.target.closest("[data-st-svc]");
  if (svc) {                                                         // a service of the legend: only its dots and rows; again: all
    const picked = STP_SERVICES.indexOf(svc.dataset.stSvc) >= 0 ? STP_SERVICES[STP_SERVICES.indexOf(svc.dataset.stSvc)] : null;   // only a known service (code scanning #8)
    if (!picked) return;
    st.svc = st.svc === picked ? null : picked;
    st_renderLegend();
    if (st.tab === "live") st_renderLive();
    return;
  }
  const fnode = e.target.closest("[data-st-node]");
  if (fnode) return st_flowPick(fnode.dataset.stNode);
  const more = e.target.closest("[data-st-more]");
  if (more) { st.open[more.dataset.stMore] = true; st_renderRadar($("st-body")); return; }
  const hub = e.target.closest("[data-st-hub]");
  if (hub) return st_select(null, hub.dataset.stHub, hub);
  const inet = e.target.closest("[data-st-inet]");
  if (inet) return st_select(null, null, inet, true);
  const dev = e.target.closest("[data-st-dev]");
  if (dev) return st_select(dev.dataset.stDev, null, dev);
  if (!e.target.closest("#st-pop")) {
    if (st.flowSel) { st.flowSel = null; st_markFlow(); }
    st_select(null, null);
  }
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
  // pan with one pointer (when zoomed), pinch with two, over the radar or the Flow
  if (!st.pointers[e.pointerId]) return;
  const svg = $("st-body") && $("st-body").querySelector(st_ZOOMABLE);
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
  if (!(e.target.closest && e.target.closest(st_ZOOMABLE))) return;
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
  const svg = e.target.closest && e.target.closest(st_ZOOMABLE);
  if (!svg) return;
  if (!(e.ctrlKey || e.metaKey)) {                                    // a plain wheel: nothing on the radar; on the Flow it moves the view
    if (!svg.classList.contains("st-flow") || !st.view) return;
    e.preventDefault();
    const k = e.deltaMode === 1 ? 16 : e.deltaMode === 2 ? 800 : 1, r = svg.getBoundingClientRect(), b = st.base, v = st.view;
    const dx = (e.shiftKey ? e.deltaY : e.deltaX) * k / (r.width || 1) * v.w, dy = (e.shiftKey ? 0 : e.deltaY) * k / (r.height || 1) * v.h;
    st.view = { x: Math.min(Math.max(v.x + dx, b.x), b.x + b.w - v.w), y: Math.min(Math.max(v.y + dy, b.y), b.y + b.h - v.h), w: v.w, h: v.h };
    st_applyView();
    return;
  }
  e.preventDefault();
  const dy = e.deltaY * (e.deltaMode === 1 ? 16 : e.deltaMode === 2 ? 800 : 1);
  st_zoom(Math.exp(Math.max(-0.5, Math.min(0.5, -dy * 0.01))), st_toMap(svg, e.clientX, e.clientY));
}, { passive: false });
// Another part of the page may open this window on a view (an event, so it needs no import of this module).
document.addEventListener("vedetta:engine-room", function (e) { openStudio(e.detail && e.detail.tab); });
