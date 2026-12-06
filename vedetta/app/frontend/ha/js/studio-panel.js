// SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
// The parts of the Flows window: the legend, the pop-ups of a device, a network and the Internet, and the tooltip.
// Every value comes from Vedetta (the device list of the page, its debug data, the recorded events): nothing is computed that Vedetta did
// not say. Read-only like the rest of the Studio.
import { TYPE_ORDER, api, esc, t, typePlural } from "./core.js";
import { evClue } from "./more-evidence.js";

// online, seen in the last day, or not seen: the colour of a dot and of its badge
export function stp_statusOf(d) {
  if (d.online) return "on";
  const seen = d.last_seen ? (typeof d.last_seen === "number" ? d.last_seen * 1000 : Date.parse(d.last_seen)) : 0;
  return seen && Date.now() - seen < 86400000 ? "recent" : "off";
}
export function stp_isProblem(d) { return stp_statusOf(d) !== "on"; }

export function stp_eventsOf(events, ip) {
  return events.filter(function (e) { return e.ip === ip || (e.ips && e.ips.indexOf(ip) >= 0); });
}
export function stp_resultText(e) {
  if (e.result === "sent") return "";
  if (e.result === "timeout") return t("js.ha.studio.no_answer", { s: (e.end - e.ts).toFixed(1) + " s" });
  return e.ms !== null && e.ms !== undefined ? e.ms + " ms" : e.end > e.ts ? (e.end - e.ts).toFixed(1) + " s" : "";
}
export function stp_eventLabel(e) {
  if (e.kind === "ssdp" && e.proto === "search") return t("js.ha.studio.n_ssdp");             // the question Vedetta sends, not an answer
  if (e.kind === "mdns" && !e.ip) return t("js.ha.studio.k_mdns_query");                      // the search of the whole network
  const k = t("js.ha.studio.k_" + (stp_SERVICE[e.kind] ? e.kind : "ping"));
  return e.kind === "nmap" ? k + " · " + t("js.ha.studio.n_" + e.proto) : e.kind === "mdns" ? k + " · " + e.proto : k;
}

// ---- the services: every kind of event has the colour of the service it uses (the same in the dots and in the legend)
// the periodic check of every device (a TCP port, or the local interface) is a presence question like the ping: one colour; the DNS
// question of the roles asks a service like the web ones: one colour. Fewer colours, each far from the others.
var stp_SERVICE = { ping: "ping", check: "ping", arp: "arp", nmap: "nmap", mdns: "mdns", ssdp: "upnp", upnp: "upnp", dhcp: "dhcp", rtsp: "cam", onvif: "cam",
  web: "web", api: "web", dns: "web", snmp: "snmp", ha: "ha", internet: "net", wol: "wol" };
var stp_SERVICE_NAME = { ping: "Ping / TCP", arp: "ARP", nmap: "nmap", mdns: "mDNS", upnp: "SSDP / UPnP", dhcp: "DHCP", cam: "RTSP / ONVIF", web: "Web / API / DNS",
  snmp: "SNMP", ha: "Home Assistant", net: null, wol: "Wake-on-LAN" };
export var STP_SERVICES = ["ping", "arp", "nmap", "mdns", "upnp", "dhcp", "cam", "web", "snmp", "ha", "net", "wol"];
export function stp_serviceOf(e) { return stp_SERVICE[e.kind] || "ping"; }
function stp_serviceName(k) { return k === "net" ? t("js.ha.studio.internet") : stp_SERVICE_NAME[k]; }

// ---- the legend, three separate blocks, each with its title: the services seen in the record (chips of their colour; a tap shows only that
// service, studio.js), the three shapes of an exchange (each drawn moving, as on the radar), the groups of the devices that are here with the
// rings of a device not online and the alert badge.
function stp_exSvg(kind) {
  // a dashed way from Vedetta (left) to a device (right): the question goes right, the answer comes back left, no answer stays red at the end
  const way = '<line class="st-lg-way" x1="4" y1="7" x2="38" y2="7"/><circle class="st-lg-end" cx="40" cy="7" r="3"/>';
  const dot = kind === "out" ? '<circle class="st-lg-move st-lg-go" cx="6" cy="7" r="4"/>'
    : kind === "back" ? '<circle class="st-lg-move st-lg-come" cx="34" cy="7" r="3.4"/>' : '<circle class="st-lg-miss-dot" cx="36" cy="7" r="4.2"/>';
  return '<svg class="st-lg-ex st-lg-ex-' + kind + '" viewBox="0 0 46 14" aria-hidden="true" focusable="false">' + way + dot + "</svg>";
}
export function stp_legendHtml(events, devices, picked) {
  const seen = {};
  (events || []).forEach(function (e) { seen[stp_serviceOf(e)] = true; });
  const svc = STP_SERVICES.filter(function (k) { return seen[k]; }).map(function (k) {
    return '<button type="button" class="st-lg st-lg-svc st-s-' + k + '" data-st-svc="' + k + '" aria-pressed="' + (picked === k) + '"><i class="st-lg-dot"></i>' + esc(stp_serviceName(k)) + "</button>";
  }).join("");
  const shapes = [["out", "lg_out"], ["back", "lg_reply"], ["miss", "lg_miss"]].map(function (x) {
    return '<span class="st-lg">' + stp_exSvg(x[0]) + esc(t("js.ha.studio." + x[1])) + "</span>";
  }).join("");
  const here = {};
  (devices || []).forEach(function (d) { here[d.type] = true; });
  const groups = TYPE_ORDER.filter(function (k) { return here[k]; }).map(function (k) {
    return '<span class="st-lg"><i class="st-lg-dev gc-' + k + '"></i>' + esc(typePlural(k)) + "</span>";
  }).join("") +
    '<span class="st-lg"><i class="st-lg-dev st-lg-ring st-lg-recent"></i>' + esc(t("js.ha.studio.st_recent")) + "</span>" +
    '<span class="st-lg"><i class="st-lg-dev st-lg-ring st-lg-off"></i>' + esc(t("js.ha.studio.st_off")) + "</span>" +
    '<span class="st-lg st-lg-alert"><i class="st-lg-badge">!</i>' + esc(t("js.ha.studio.lg_alert")) + "</span>";
  function sec(key, title, items) { return '<div class="st-lg-sec" data-sec="' + key + '"><div class="st-lg-title">' + esc(t("js.ha.studio." + title)) + '</div><div class="st-lg-items">' + items + "</div></div>"; }
  // on a phone the legend is closed under the view (one row, «Legend»): a tap opens it (67-studio.css; on a wide screen it is always open)
  return '<button type="button" class="st-lg-toggle rp" data-st-lg-toggle="1">' + esc(t("js.ha.studio.legend")) + '<span class="st-lg-chev" aria-hidden="true"></span></button>' +
    '<div class="st-lg-body">' + (svc ? sec("svc", "lg_svc", svc) : "") + sec("ex", "lg_ex", shapes) + sec("dev", "devices", groups) + "</div>";
}

// ---- the panel of the Internet: what Vedetta asks out of the house, how often it answers, the last questions
export function stp_internetHtml(events) {
  const now = Date.now() / 1000, mine = (events || []).filter(function (e) { return e.kind === "internet" || e.kind === "upnp"; });
  const hour = mine.filter(function (e) { return e.ts > now - 3600; }), answered = hour.filter(function (e) { return e.ms !== null && e.ms !== undefined; });
  const avg = answered.length ? answered.reduce(function (sum, e) { return sum + e.ms; }, 0) / answered.length : null;
  const last = mine.slice(-6).reverse();
  const rows = last.length ? '<ol class="st-ev-list">' + last.map(function (e) {
    return '<li class="st-ev-row st-r-' + esc(e.result) + '"><span class="st-t">' + esc(new Date(e.ts * 1000).toLocaleTimeString()) + "</span><span>" + esc(stp_eventLabel(e)) +
      '</span><span class="st-res">' + esc(stp_resultText(e)) + "</span></li>";
  }).join("") + "</ol>" : '<p class="st-note">' + esc(t("js.ha.studio.inet_none")) + "</p>";
  return '<div class="st-detail" data-st-detail="internet"><div class="st-d-head"><span class="st-d-name">' + esc(t("js.ha.studio.internet")) + "</span>" +
    (last.length ? '<span class="st-badge st-b-' + (last[0].result === "timeout" ? "off" : "on") + '">' + esc(stp_resultText(last[0])) + "</span>" : "") + "</div>" +
    '<p class="st-note">' + esc(t("js.ha.studio.inet_what")) + "</p>" +
    '<div class="st-d-mono">' + esc(t("js.ha.studio.inet_sum", { n: hour.length, m: hour.length - answered.length })) + "</div>" +
    (avg !== null ? '<div class="st-d-mono">' + esc(t("js.ha.studio.inet_avg", { ms: avg.toFixed(1) + " ms" })) + "</div>" : "") +
    '<div class="st-d-sec">' + esc(t("js.ha.studio.recent")) + "</div>" + rows + "</div>";
}

// ---- the panel of one device (the address is under the title of its window, here only the MAC): who it is, the path Vedetta uses to reach it, the clues it counted, the last exchanges
var stp_cluesCache = {};
export function stp_deviceHtml(d, net, mainNet, events) {
  const s = stp_statusOf(d), mine = stp_eventsOf(events, d.ip).slice(-6).reverse();
  const hops = [esc(d.name || d.ip)];
  if (net && mainNet && net.cidr !== mainNet.cidr) hops.push(esc(net.name || net.cidr) + " · " + esc(t("js.ha.studio.via_router")));
  else if (net) hops.push(esc(net.name || net.cidr));
  hops.push("Vedetta");
  const chips = [typePlural(d.type), d.brand, net && (net.name || net.cidr)].filter(Boolean).map(function (c) { return '<span class="st-chip">' + esc(c) + "</span>"; }).join("");
  const ev = mine.length ? '<ol class="st-ev-list">' + mine.map(function (e) {
    return '<li class="st-ev-row st-r-' + esc(e.result) + '"><span class="st-t">' + esc(new Date(e.ts * 1000).toLocaleTimeString()) + "</span><span>" + esc(stp_eventLabel(e)) +
      '</span><span class="st-res">' + esc(stp_resultText(e)) + "</span></li>";
  }).join("") + "</ol>" : '<p class="st-note">' + esc(t("js.ha.studio.no_events_dev")) + "</p>";
  return '<div class="st-detail" data-st-detail="' + esc(d.id) + '"><div class="st-d-head"><span class="st-d-name">' + esc(d.name || d.ip) + '</span><span class="st-badge st-b-' + s + '">' +
    esc(t("js.ha.studio.st_" + s)) + '</span></div>' + (d.mac ? '<div class="st-d-mono">' + esc(d.mac) + "</div>" : "") + '<div class="st-chips">' + chips + "</div>" +
    '<div class="st-d-sec">' + esc(t("js.ha.studio.path")) + '</div><div class="st-path">' + hops.join(' <span class="st-arrow">→</span> ') + "</div>" +
    '<div class="st-d-sec">' + esc(t("js.ha.studio.clues")) + '</div><div class="st-clues" id="st-clues">' + stp_cluesHtml(d.id) + "</div>" +
    '<div class="st-d-sec">' + esc(t("js.ha.studio.recent")) + "</div>" + ev + "</div>";
}
function stp_cluesHtml(id) {
  const rows = stp_cluesCache[id];
  if (!rows) return '<p class="st-note">' + esc(t("js.ha.studio.loading")) + "</p>";
  const total = rows.reduce(function (sum, r) { return sum + r.pts; }, 0), max = Math.max.apply(null, rows.map(function (r) { return r.pts; }).concat([1]));
  const tone = total >= 20 ? "on" : total >= 8 ? "recent" : "off";
  return '<div class="st-points st-p-' + tone + '">' + esc(t("js.ha.studio.points", { n: total })) + "</div>" + rows.slice(0, 8).map(function (r) {
    return '<div class="st-clue"><span class="st-clue-name">' + esc(r.source) + '</span><span class="st-bar"><i style="width:' + Math.round(100 * r.pts / max) + '%"></i></span><span class="st-clue-pts">+' + r.pts + "</span></div>";
  }).join("");
}
// The clues Vedetta counted for the type of the device (its debug data), loaded once per device and put in the open panel.
export function stp_loadClues(id, done) {
  if (stp_cluesCache[id]) return;
  api("/api/ha/devices/" + encodeURIComponent(id) + "/debug").then(function (dbg) {
    stp_cluesCache[id] = ((dbg && dbg.type && dbg.type.evidence) || []).filter(function (e) { return e.counted !== false && e.pts > 0; })
      .map(function (e) { return { source: evClue(e.source || e.family), pts: e.pts }; })      // in the language of the page (#107).sort(function (a, b) { return b.pts - a.pts; });
  }).catch(function () { stp_cluesCache[id] = []; }).then(function () { const box = document.getElementById("st-clues"); if (box) box.innerHTML = stp_cluesHtml(id); if (done) done(); });
}

// ---- the panel of one network (a tap on its hub): how many of its devices answer
export function stp_networkHtml(net, members) {
  const on = members.filter(function (d) { return d.online; }).length;
  return '<div class="st-detail"><div class="st-d-head"><span class="st-d-name">' + esc(net.name || net.cidr) + '</span><span class="st-badge st-b-on">' + esc(t("js.ha.studio.network")) +
    '</span></div><div class="st-d-mono">' + esc(net.cidr) + '</div><p class="st-note">' + esc(t("js.ha.studio.hub_sum", { on: on, off: members.length - on })) + "</p></div>";
}

// ---- the tooltip: who is under the pointer and the last exchange with it
export function stp_tipHtml(d, events) {
  const last = stp_eventsOf(events, d.ip).slice(-1)[0];
  return "<b>" + esc(d.name || d.ip) + "</b><div>" + esc(d.ip || "") + " · " + esc(t("js.ha.studio.st_" + stp_statusOf(d))) + "</div>" +
    (last ? "<div>" + esc(stp_eventLabel(last)) + " · " + esc(stp_resultText(last)) + "</div>" : "");
}
export function stp_placeTip(tip, ev) {
  const pad = 14, w = tip.offsetWidth || 220, h = tip.offsetHeight || 70;
  let x = ev.clientX + pad, y = ev.clientY + pad;
  if (x + w > window.innerWidth - 8) x = Math.max(8, ev.clientX - w - pad);
  if (y + h > window.innerHeight - 8) y = Math.max(8, ev.clientY - h - pad);
  tip.style.left = x + "px";
  tip.style.top = y + "px";
}
