// SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
// The geometry of the Studio radar (studio-layout.js, pure functions): one sector of the circle per network, as wide as its devices, with one
// empty place between two networks; inside a sector the network's own devices, then one block per hub under it; a hub in the middle of its
// block, on the ring of its level; beyond the cap of one hub the quiet devices fold into a "+N" slot, the devices with a problem always stay
// out; the size follows the number of devices (stl_size): one ring that grows from a minimum to a maximum radius, then up to four rows, then the fold.
//   from the vedetta/ folder:  node ../tests/ui/check_studio_layout.js
const fs = require("fs");
const path = require("path");

const file = path.join(__dirname, "..", "..", "vedetta", "app", "frontend", "ha", "js", "studio-layout.js");
if (!fs.existsSync(file)) { console.log("FAILED: studio-layout.js does not exist"); console.log("FAILED: 1"); process.exit(1); }
const src = fs.readFileSync(file, "utf8").replace(/^export /gm, "");
const L = {};
new Function("L", src + "\nL.radarLayout = stl_radarLayout; L.foldDevices = stl_foldDevices; L.zoomView = stl_zoomView; L.size = stl_size; L.route = stl_route;")(L);

let failed = 0;
function check(cond, msg) { if (cond) console.log("ok:", msg); else { failed++; console.log("FAILED:", msg); } }
const near = (a, b) => Math.abs(a - b) < 1e-6;

// A centre, two networks; the first has an access point and three devices, the second two devices.
const model = {
  hubs: { lan: { key: "lan", parent: null, label: "LAN" }, iot: { key: "iot", parent: null, label: "IoT" }, ap: { key: "ap", parent: "lan", label: "AP" } },
  devices: [
    { key: "a", hub: "lan", label: "a" }, { key: "b", hub: "lan", label: "b" }, { key: "c", hub: "ap", label: "c" },
    { key: "d", hub: "iot", label: "d" }, { key: "e", hub: "iot", label: "e" },
  ],
};
const R = L.radarLayout(model, { cx: 500, cy: 500, rDev: 400, rHub: [150, 265] });
const unit = (2 * Math.PI) / 7;                                  // 3 + 2 devices and one empty place after each of the two networks
const gapOf = (x, y) => { let g = R.pos[y].a - R.pos[x].a; while (g <= 0) g += 2 * Math.PI; return g; };
check(near(gapOf("a", "b"), unit) && near(gapOf("b", "c"), unit) && near(gapOf("d", "e"), unit), "inside a network, one place per device");
check(near(gapOf("c", "d"), 2 * unit) && near(gapOf("e", "a"), 2 * unit), "between two networks, one empty place");
check(near(R.pos.a.a, -Math.PI / 2 + unit / 2), "the first network starts at the top");
check(near(R.pos.iot.a, (R.pos.d.a + R.pos.e.a) / 2), "a network sits in the middle of its sector");
check(near(R.pos.lan.a, (R.pos.a.a + R.pos.c.a) / 2), "a network's sector holds the devices of the hubs under it");
check(near(R.pos.ap.a, R.pos.c.a), "a hub with one device stands in line with it");
check(near(Math.hypot(R.pos.lan.x - 500, R.pos.lan.y - 500), 150) && near(Math.hypot(R.pos.ap.x - 500, R.pos.ap.y - 500), 265), "hubs on the ring of their level");
check(R.depth.lan === 0 && R.depth.ap === 1 && R.depth.iot === 0, "the level of each hub");
check(["a", "b", "c", "d", "e"].every((k) => near(Math.hypot(R.pos[k].x - 500, R.pos[k].y - 500), 400)), "devices on the outer ring");

const one = L.radarLayout({ hubs: { n: { key: "n", parent: null } }, devices: ["p", "q", "r", "s"].map((k) => ({ key: k, hub: "n" })) }, { cx: 0, cy: 0, rDev: 10, rHub: [3, 6] });
check(near(one.pos.q.a - one.pos.p.a, Math.PI / 2) && near(one.pos.p.a - one.pos.s.a + 2 * Math.PI, Math.PI / 2), "one network: the whole circle, no empty place");

const empty = { hubs: { ...model.hubs, rep: { key: "rep", parent: "iot", label: "Repeater" } }, devices: model.devices };
const E = L.radarLayout(empty, { cx: 500, cy: 500, rDev: 400, rHub: [150, 265] });
const u8 = (2 * Math.PI) / 8;
check(E.pos.rep && near(E.pos.rep.a - E.pos.e.a, u8) && near(Math.hypot(E.pos.rep.x - 500, E.pos.rep.y - 500), 265), "a hub with no device takes one place of its own");

const loop = { hubs: { x: { key: "x", parent: "y" }, y: { key: "y", parent: "x" }, n: { key: "n", parent: null } }, devices: [{ key: "k", hub: "n" }, { key: "m", hub: "x" }] };
const C = L.radarLayout(loop, {});
check(C.pos.k && !C.pos.x && !C.pos.m, "hubs that are each other's parent hang from no network: not drawn, no endless walk");

const many = [];
for (let i = 0; i < 30; i++) many.push({ key: "q" + i, label: "q" + i, problem: i === 25 || i === 29 });
const F = L.foldDevices(many, 10);
check(F.shown.length === 9 && F.more.length === 21, "a cap of 10: 9 shown and one +N slot for the other 21");
check(F.shown[0].key === "q25" && F.shown[1].key === "q29", "the devices with a problem come first and are never folded");
check(L.foldDevices(many.slice(0, 10), 10).more.length === 0, "at the cap, nothing folds");

const big = { hubs: { n: { key: "n", parent: null, label: "n" } }, devices: [] };
for (let i = 0; i < 90; i++) big.devices.push({ key: "x" + i, hub: "n", label: "x" + i });
const B = L.radarLayout(big, { cx: 500, cy: 500, rDev: 400, rHub: [150, 265], rows: 2, rowGap: 38 });
const r0 = Math.hypot(B.pos.x0.x - 500, B.pos.x0.y - 500), r1 = Math.hypot(B.pos.x1.x - 500, B.pos.x1.y - 500), r2 = Math.hypot(B.pos.x2.x - 500, B.pos.x2.y - 500);
check(near(r0, 400) && near(r1, 362) && near(r2, 400) && B.pos.x0.row === 0 && B.pos.x1.row === 1, "two rows: neighbours alternate the rows");

// The size follows the number of devices: few devices, a small ring; more, a larger one up to the maximum; then rows; then the fold.
const s5 = L.size(5), s40 = L.size(60), s73 = L.size(73), s74 = L.size(74), s150 = L.size(150), s500 = L.size(500);
check(s5.rows === 1 && near(s5.rDev, 260), "five devices: one ring at the minimum radius");
check(s40.rows === 1 && s40.rDev > 260 && s40.rDev < 400, "sixty devices: one ring, between the minimum and the maximum");
check(s73.rows === 1 && near(s73.rDev, 400) && s74.rows === 2, "up to 73 devices one ring, from 74 two rows");
check(s150.rows === 3 && near(s150.rDev, 400), "150 devices: three rows");
check(s500.rows === 4 && s500.capacity < 500, "beyond four rows the capacity is reached (the quiet devices fold)");
check(s5.half < s73.half && s5.rHub[0] < s5.rHub[1] && s5.rHub[1] < s5.rDev, "the view and the hub rings follow the size");
check(s150.rHub[1] < s150.rDev - (s150.rows - 1) * 38 - 40, "the hub rings stay inside the innermost row");

// A dot follows the dashed lines: from the top hub down the tree to the device (the caller puts Vedetta and the router before it).
const devHub = {};
model.devices.forEach((d) => { devHub[d.key] = d.hub; });
const rc = L.route(model.hubs, devHub, R.pos, "c"), ra = L.route(model.hubs, devHub, R.pos, "a"), rap = L.route(model.hubs, devHub, R.pos, "ap");
check(rc.length === 3 && rc[0] === R.pos.lan && rc[1] === R.pos.ap && rc[2] === R.pos.c, "a device behind an access point: network hub, access point, device");
check(ra.length === 2 && ra[0] === R.pos.lan && ra[1] === R.pos.a, "a device of a network: its hub, then the device");
check(rap.length === 2 && rap[1] === R.pos.ap, "a hub itself: the hubs above it, then the hub");
check(L.route(model.hubs, devHub, R.pos, "nobody").length === 0, "an unknown key: no path");

const base = { x: 0, y: 0, w: 1000, h: 1000 };
const z = L.zoomView(null, { x: 250, y: 250 }, 2, base, 6);
check(z && near(z.w, 500) && near(z.h, 500) && near(z.x, 125) && near(z.y, 125), "zoom 2x around a point keeps that point still");
const z2 = L.zoomView(z, { x: 300, y: 200 }, 2, base, 6);
check(z2 && near(z2.w, 250) && near((300 - z2.x) / z2.w, (300 - z.x) / z.w) && near((200 - z2.y) / z2.h, (200 - z.y) / z.h), "a second zoom keeps its own point where it was in the view");
check(near(L.zoomView(null, { x: 500, y: 500 }, 100, base, 6).w, 1000 / 6), "never closer than the maximum");
const corner = L.zoomView(null, { x: 990, y: 5 }, 3, base, 6);
check(corner.x + corner.w <= 1000 + 1e-9 && corner.y >= 0, "the view never leaves the map");
check(L.zoomView(z, { x: 500, y: 500 }, 0.1, base, 6) === null, "zooming out past the whole map gives the whole map back");

// Two small networks next to a big one: their sectors are narrow, their hubs would sit on top of each other (and of their names). The hubs of the
// networks keep a minimum distance on their ring, in their order around the circle (the facade of 1.2.0: IoT and Cameras over each other).
const small = { hubs: { lan: { key: "lan", parent: null, label: "LAN" }, iot: { key: "iot", parent: null, label: "IoT" }, cam: { key: "cam", parent: null, label: "Cameras" } },
  devices: Array.from({ length: 40 }, (_, i) => ({ key: "l" + i, hub: "lan", label: "l" + i })).concat([{ key: "i0", hub: "iot", label: "i0" }, { key: "c0", hub: "cam", label: "c0" }]) };
const S2 = L.radarLayout(small, { cx: 500, cy: 500, rDev: 400, rHub: [150, 265] });
const dist = (a, b) => Math.hypot(S2.pos[a].x - S2.pos[b].x, S2.pos[a].y - S2.pos[b].y);
check(dist("iot", "cam") >= 90 && dist("lan", "iot") >= 90 && dist("lan", "cam") >= 90,
  "the hubs of three networks keep their distance: " + ["lan-iot", "iot-cam", "lan-cam"].map((p) => Math.round(dist(...p.split("-")))).join(", "));
check(["lan", "iot", "cam"].every((k) => near(Math.hypot(S2.pos[k].x - 500, S2.pos[k].y - 500), 150)), "on their ring");
const order = ["lan", "iot", "cam"].map((k) => (S2.pos[k].a + 2 * Math.PI * 4) % (2 * Math.PI));
check(order[0] < order[1] && order[1] < order[2], "in their order around the circle");

console.log(failed ? "FAILED: " + failed : "ALL OK");
process.exit(failed ? 1 : 0);
