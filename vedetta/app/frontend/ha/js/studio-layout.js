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
  const rHub = [Math.max(120, rDev * 0.375), Math.min(rDev * 0.66, inner - 60)];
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
  return { pos: pos, depth: depth, unit: unit };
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
