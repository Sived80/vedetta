// SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
// The card «Flows» on the home page (setting "studio", 06/12), above the Log and in its style: a head that opens it, then three tiles, Radar,
// Flow and Live, each with a small moving picture of its view (only a drawing: no data, no request). Every tile opens the window of the
// Flows (studio.js) on its view. Hidden when the setting is off and in the compact mode.
import { $, COMPACT, esc, icon, t } from "./core.js";
import { S } from "./core-ui.js";
import { openStudio } from "./studio.js";

var cardEl = $("card-studio");
var SC_TABS = ["radar", "flow", "live"];
var SC_KEY = "vedetta-studio-card";
var scOpen = (function () { try { return localStorage.getItem(SC_KEY) === "1"; } catch (err) { return false; } })();

// The colours of the services (67-studio.css .st-s-*): the pictures speak the language of the views.
var SVC = { ping: "#1f77b4", arp: "#2ca02c", nmap: "#9467bd", mdns: "#e377c2", upnp: "#ff7f0e" };

// Radar: the rings, the router in the middle, a few devices, dots that go out and come back along the dashed lines.
function artRadar() {
  const nodes = [[60, 12, "c1"], [96, 26, "c2"], [100, 56, "c3"], [62, 70, "c4"], [24, 56, "c5"], [22, 24, "c6"]];
  let s = '<svg class="sc-art sc-art-radar" viewBox="0 0 120 82" aria-hidden="true" focusable="false">' +
    '<circle class="sc-ring" cx="60" cy="41" r="16"/><circle class="sc-ring" cx="60" cy="41" r="34"/>';
  nodes.forEach(function (n) { s += '<line class="sc-spoke" x1="60" y1="41" x2="' + n[0] + '" y2="' + n[1] + '"/>'; });
  nodes.forEach(function (n) { s += '<circle class="sc-node ' + n[2] + '" cx="' + n[0] + '" cy="' + n[1] + '" r="5"/>'; });
  s += '<circle class="sc-core" cx="60" cy="41" r="7"/>';
  [[0, SVC.ping, 0], [2, SVC.mdns, 0.8], [4, SVC.arp, 1.6], [1, SVC.upnp, 2.3]].forEach(function (d) {
    const n = nodes[d[0]];
    s += '<circle class="sc-anim" r="2.6" fill="' + d[1] + '"><animateMotion dur="3.2s" begin="' + d[2] + 's" repeatCount="indefinite" keyPoints="0;1;0" keyTimes="0;0.5;1" calcMode="linear" path="M60,41 L' + n[0] + "," + n[1] + '"/></circle>';
  });
  return s + "</svg>";
}
// Flow: four columns of boxes and the curves between them, the dashes running from left to right.
function artFlow() {
  const cols = [[8, [18, 46]], [40, [12, 32, 56]], [72, [24, 52]], [104, [10, 28, 46, 66]]];
  const colour = [[null, null], [SVC.mdns, SVC.nmap, SVC.upnp], ["var(--purple-color, #9c27b0)", "var(--lime-color, #cddc39)"], [null, null, null, null]];
  let links = "", boxes = "";
  const ways = [[0, 0, 1, 0], [0, 0, 1, 1], [0, 1, 1, 2], [1, 0, 2, 0], [1, 1, 2, 0], [1, 2, 2, 1], [2, 0, 3, 0], [2, 0, 3, 1], [2, 1, 3, 2], [2, 1, 3, 3]];
  ways.forEach(function (w) {
    const x1 = cols[w[0]][0] + 10, y1 = cols[w[0]][1][w[1]], x2 = cols[w[2]][0], y2 = cols[w[2]][1][w[3]], mx = (x1 + x2) / 2;
    const c = w[0] === 1 ? colour[1][w[1]] : w[0] === 2 ? colour[2][w[1]] : colour[1][w[3]];
    const d = "M" + x1 + "," + y1 + " C" + mx + "," + y1 + " " + mx + "," + y2 + " " + x2 + "," + y2;
    links += '<path class="sc-link" d="' + d + '" style="stroke:' + c + '"/><path class="sc-flowing sc-anim" d="' + d + '" style="stroke:' + c + '"/>';
  });
  cols.forEach(function (col, ci) {
    col[1].forEach(function (y, i) {
      const c = colour[ci][i];
      boxes += '<rect class="sc-box' + (c ? "" : " sc-plain") + '" x="' + col[0] + '" y="' + (y - 4) + '" width="10" height="8" rx="3"' + (c ? ' style="fill:' + c + '"' : "") + "/>";
    });
  });
  return '<svg class="sc-art sc-art-flow" viewBox="0 0 120 82" aria-hidden="true" focusable="false">' + links + boxes + "</svg>";
}
// Live: rows of exchanges, each with the dot of its service; a new one comes in at the top.
function artLive() {
  const rows = [[SVC.mdns, 70, "ring"], [SVC.ping, 54, "fill"], [null, 62, "miss"], [SVC.arp, 46, "fill"]];
  let s = '<svg class="sc-art sc-art-live" viewBox="0 0 120 82" aria-hidden="true" focusable="false"><g class="sc-rows">';
  rows.forEach(function (r, i) {
    const y = 14 + i * 18, dot = r[2] === "ring" ? '<circle cx="14" cy="' + y + '" r="4" class="sc-ring-dot" style="stroke:' + r[0] + '"/>'
      : r[2] === "miss" ? '<circle cx="14" cy="' + y + '" r="4.5" class="sc-miss"/>' : '<circle cx="14" cy="' + y + '" r="4.5" style="fill:' + r[0] + '"/>';
    s += '<g class="sc-row' + (i === 0 ? " sc-first" : "") + '">' + dot + '<rect class="sc-text" x="26" y="' + (y - 3) + '" width="' + r[1] + '" height="6" rx="3"/>' +
      '<rect class="sc-text sc-dim" x="' + (32 + r[1]) + '" y="' + (y - 3) + '" width="' + (84 - r[1]) + '" height="6" rx="3"/></g>';
  });
  return s + "</g></svg>";
}
var ART = { radar: artRadar, flow: artFlow, live: artLive };

export function renderStudioCard() {
  if (!cardEl) return;
  if (COMPACT || !S.studio) { cardEl.hidden = true; cardEl.innerHTML = ""; return; }
  cardEl.hidden = false;
  cardEl.innerHTML = '<div class="card-header log-head rp" id="studio-toggle" role="button" tabindex="0" aria-expanded="' + scOpen + '">' +
    '<div class="ch-text"><div class="ch-title">' + esc(t("js.ha.studio.title")) + '</div><div class="ch-sub">' + esc(t("js.ha.studio.card_sub")) + "</div></div>" +
    '<span class="log-chev">' + icon("chevron-down") + "</span></div>" +
    (scOpen ? '<div class="sc-tiles">' + SC_TABS.map(function (k) {
      return '<button type="button" class="sc-tile rp" data-sc-open="' + k + '">' + ART[k]() + '<span class="sc-name">' + esc(t("js.ha.studio.tab_" + k)) + "</span></button>";
    }).join("") + "</div>" : "");
  cardEl.classList.toggle("is-open", scOpen);
}
function toggleCard() {
  scOpen = !scOpen;
  try { localStorage.setItem(SC_KEY, scOpen ? "1" : "0"); } catch (err) { /* only this browser forgets it */ }
  renderStudioCard();
}
if (cardEl) {
  cardEl.addEventListener("click", function (e) {
    const tile = e.target.closest("[data-sc-open]");
    if (tile) { openStudio(tile.dataset.scOpen); return; }
    if (e.target.closest("#studio-toggle")) toggleCard();
  });
  cardEl.addEventListener("keydown", function (e) {
    if ((e.key === "Enter" || e.key === " ") && e.target.id === "studio-toggle") { e.preventDefault(); toggleCard(); }
  });
}
