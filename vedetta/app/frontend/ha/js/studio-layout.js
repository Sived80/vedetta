// SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
// The geometry of the Studio radar: pure functions, no page, no data of their own (tests/ui/check_studio_layout.js).
//   stl_radarLayout — the radar of what Vedetta knows: one sector of the circle per network (a hub without a parent), as wide as the devices in
//                 it, and one empty place between two networks so that each stands apart. Every device takes one place; a hub with no device
//                 takes one too. Inside a sector: the network's own devices, then one block per hub under it (an access point, a repeater)
//                 with its own. A hub stands in the middle of its block, on the ring of its level; devices go on the outer ring, or on
//                 `rows` rows (neighbours alternate the rows, so their dots do not touch). There are no switches: Vedetta does not see them.
//   stl_size      — how big the radar is for n devices: one ring that grows from ST_R_MIN to ST_R_MAX (full when one row holds its dots ST_SPACING apart), then
//                 2, 3, 4 rows (ST_ROW_GAP apart) at the largest radius; beyond what 4 rows hold, `capacity` says how many fit and the
//                 caller folds the quiet ones into "+N". With 34 units per dot: 1 row up to 73 devices, 2 up to 133, 3 up to 179, 4 up to 211.
//   stl_foldDevices — beyond a cap, the quiet devices of one hub become one "+N" slot; a device with a problem is never folded.
//   stl_zoomView  — the part of the map shown after a zoom by `factor` around a map point: the zoom level (how many times the view fits in the
//                 width of the map) is kept between 1 and `max`, the point keeps its place in the view, the view stays on the map; level 1: null.
//   stl_route       — the points of the dashed lines from the top hub down to a device: the way a dot travels.

export function stl_foldDevices(list, cap) {
  if (list.length <= cap) return { shown: list.slice(), more: [] };
  const first = list.filter(function (d) { return d.problem; }), rest = list.filter(function (d) { return !d.problem; });
  const room = Math.max(first.length, cap - 1);
  const shown = first.concat(rest).slice(0, room);
  return { shown: shown, more: list.filter(function (d) { return shown.indexOf(d) < 0; }) };
}

export var ST_SPACING = 34, ST_R_MIN = 260, ST_R_MAX = 400, ST_ROW_GAP = 38, ST_ROWS_MAX = 4;
export function stl_size(n) {
  function cap(k) { return Math.floor(k * 2 * Math.PI * (ST_R_MAX - (k - 1) * ST_ROW_GAP) / ST_SPACING); }
  let rows = 1;
  while (rows < ST_ROWS_MAX && n > cap(rows)) rows++;
  const rDev = rows > 1 ? ST_R_MAX : Math.min(ST_R_MAX, Math.max(ST_R_MIN, ST_R_MAX * n / cap(1)));   // the full ring exactly when one row is full
  const inner = rDev - (rows - 1) * ST_ROW_GAP;
  // the ring of the networks at half the radius: clear of the router (the centre, its name above it) and of Vedetta (70 below, its name under it)
  const rHub = [Math.max(140, rDev * 0.5), Math.min(rDev * 0.75, inner - 50)];
  return { rows: rows, rDev: rDev, rHub: rHub, rowGap: ST_ROW_GAP, capacity: cap(rows), half: rDev + 140 };
}

export function stl_radarLayout(model, opts) {
  const given = opts || {};
  function opt(name, fallback) { return given[name] === undefined ? fallback : given[name]; }
  const cx = opt("cx", 500), cy = opt("cy", 500), rDev = opt("rDev", 400), rHub = opt("rHub", [150, 265]), rowGap = opt("rowGap", ST_ROW_GAP);
  const hubs = model.hubs || {}, keys = Object.keys(hubs), own = {}, sub = {};
  keys.forEach(function (k) { own[k] = []; sub[k] = []; });
  (model.devices || []).forEach(function (d) { if (own[d.hub]) own[d.hub].push(d); });
  const nets = keys.filter(function (k) { return !hubs[hubs[k].parent]; });
  keys.forEach(function (k) { if (hubs[hubs[k].parent]) sub[hubs[k].parent].push(k); });
  const width = {};                              // places a hub needs: its devices and the places of the hubs under it, at least one
  function measure(k) {
    if (width[k] === undefined) { width[k] = 1; width[k] = Math.max(1, own[k].length + sub[k].reduce(function (n, c) { return n + measure(c); }, 0)); }
    return width[k];
  }
  const gap = nets.length > 1 ? 1 : 0, places = nets.reduce(function (n, k) { return n + measure(k) + gap; }, 0);
  const unit = 2 * Math.PI / Math.max(1, places), pos = {}, depth = {}, rows = Math.max(1, opt("rows", 1) | 0);
  let count = 0;                                 // devices placed so far: the row of the next one
  function polar(place, radius) {               // a place on the circle (0 = the top, clockwise) at a radius
    const angle = place * unit - Math.PI / 2;
    return { a: angle, r: radius, x: cx + Math.cos(angle) * radius, y: cy + Math.sin(angle) * radius };
  }
  function spread(k, from, level) {             // the block of hub k starts at place `from`
    depth[k] = level;
    pos[k] = Object.assign(polar(from + width[k] / 2, rHub[Math.min(level, rHub.length - 1)]), { depth: level, hub: hubs[k].parent || null });
    own[k].forEach(function (d, i) {
      const row = count++ % rows;
      pos[d.key] = Object.assign(polar(from + i + 0.5, rDev - row * rowGap), { hub: k, row: row });
    });
    let next = from + own[k].length;
    sub[k].forEach(function (c) { spread(c, next, level + 1); next += width[c]; });
  }
  let start = 0;
  nets.forEach(function (k) { spread(k, start, 0); start += width[k] + gap; });
  apart(nets.map(function (k) { return pos[k]; }), opt("hubGap", ST_HUB_GAP));
  return { pos: pos, depth: depth, unit: unit };
}

// Two small networks next to a big one have narrow sectors: their hubs, in the middle of their sectors, would sit on top of each other and of
// their names. The hubs of the networks are moved apart along their ring until two neighbours are at least `minGap` apart (a chord), keeping
// their order around the circle; with too many networks for that, they share the circle evenly. Only the hubs move: their devices stay.
var ST_HUB_GAP = 100;
function apart(hubs, minGap) {
  const n = hubs.length;
  if (n < 2) return;
  const r = hubs[0].r, cx = hubs[0].x - Math.cos(hubs[0].a) * r, cy = hubs[0].y - Math.sin(hubs[0].a) * r;
  const need = Math.min(2 * Math.PI / n, 2 * Math.asin(Math.min(1, minGap / (2 * r))));
  const a = hubs.map(function (h) { return h.a; });
  for (let pass = 0; pass < 60; pass++) {
    let moved = false;
    for (let i = 0; i < n; i++) {
      const j = (i + 1) % n;
      let d = a[j] - a[i];
      while (d <= 0) d += 2 * Math.PI;
      if (n === 2 && i === 1) break;                          // two hubs: one pair, not the same pair seen from the other side
      if (d < need - 1e-9) { const push = (need - d) / 2; a[i] -= push; a[j] += push; moved = true; }
    }
    if (!moved) break;
  }
  hubs.forEach(function (h, i) { h.a = a[i]; h.x = cx + Math.cos(a[i]) * r; h.y = cy + Math.sin(a[i]) * r; });
}
function stl_clamp(v, lo, hi) { return Math.min(hi, Math.max(lo, v)); }

export function stl_zoomView(view, anchor, factor, base, max) {
  const now = view || base, level = stl_clamp(base.w / now.w * factor, 1, max);
  if (level <= 1 + 1e-9) return null;            // the whole map
  const w = base.w / level, h = base.h / level;
  const fx = (anchor.x - now.x) / now.w, fy = (anchor.y - now.y) / now.h;      // where the point is inside the view, 0..1
  const left = stl_clamp(anchor.x - fx * w, base.x, base.x + base.w - w), top = stl_clamp(anchor.y - fy * h, base.y, base.y + base.h - h);
  return { x: left, y: top, w: w, h: h };
}

// The way a dot travels: the points of the dashed lines from the top hub down to `key` (a device or a hub). `devHub` gives the hub of each
// device; the caller puts Vedetta and the router in front. An unknown key has no way: [].
export function stl_route(hubs, devHub, pos, key) {
  const pts = [];
  let k = key;
  if (Object.prototype.hasOwnProperty.call(devHub, key)) {
    if (!pos[key]) return [];
    pts.push(pos[key]);
    k = devHub[key];
  } else if (!hubs[key]) return [];
  const seen = {};
  while (k && hubs[k] && pos[k] && !seen[k]) { seen[k] = true; pts.unshift(pos[k]); k = hubs[k].parent; }
  return pts;
}
