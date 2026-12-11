// SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
// The quiet time of a watched card (1.3, decision B; the server: quiet.py): tapping the bell of a watched card opens this view. A pause
// (1 hour, 8 hours, until it is back), one fixed window (days and hours, in the time of Home Assistant) and "Stop watching". While quiet,
// the card going away sends no alert; the bell sleeps. The page judges "quiet now" with the clock of the browser, as the server does with
// the zone of Home Assistant (they are the same in a house; a different zone only changes the icon, never the alerts).
import { LANG, dlg, esc, icon, t } from "./core.js";
import { miHeader } from "./more-info.js";

export const PAUSES = [["3600", "js.ha.quiet.for_1h"], ["28800", "js.ha.quiet.for_8h"], ["back", "js.ha.quiet.for_back"]];
const MONDAY = Date.UTC(2026, 11, 7);       // any Monday: the names of the days in the language of the page

function minutes(hhmm) {
  const m = /^(\d{1,2}):(\d{2})$/.exec(hhmm || "");
  return m ? Number(m[1]) * 60 + Number(m[2]) : null;
}

// The same rule as quiet.in_hours: a window crossing midnight belongs to the day it starts (Monday = 0).
export function inHours(h, date) {
  const start = minutes(h && h.from), end = minutes(h && h.to);
  if (start === null || end === null || !Array.isArray(h.days)) return false;
  const now = date.getHours() * 60 + date.getMinutes(), today = (date.getDay() + 6) % 7, days = h.days;
  if (start < end) return days.indexOf(today) >= 0 && now >= start && now < end;
  return (days.indexOf(today) >= 0 && now >= start) || (days.indexOf((today + 6) % 7) >= 0 && now < end);
}

export function quietNow(d, date) {
  if (!d) return false;
  date = date || new Date();
  if (d.quiet_until === "back" || (typeof d.quiet_until === "number" && date.getTime() / 1000 < d.quiet_until)) return true;
  return !!d.quiet_hours && inHours(d.quiet_hours, date);
}

function dayName(i) {
  try { return new Intl.DateTimeFormat(LANG, { weekday: "short", timeZone: "UTC" }).format(new Date(MONDAY + i * 86400000)); } catch (e) { return String(i + 1); }
}

function clock(ts) {
  try { return new Intl.DateTimeFormat(LANG, { hour: "2-digit", minute: "2-digit" }).format(new Date(ts * 1000)); } catch (e) { return ""; }
}

// What the pause says now, or "" when there is none.
function pauseText(d) {
  if (d.quiet_until === "back") return t("js.ha.quiet.until_back");
  if (typeof d.quiet_until === "number" && Date.now() / 1000 < d.quiet_until) return t("js.ha.quiet.until", { time: clock(d.quiet_until) });
  return "";
}

export function renderQuiet(d) {
  const h = d.quiet_hours || { days: [0, 1, 2, 3, 4, 5, 6], from: "23:00", to: "07:00" }, pause = pauseText(d);
  const pills = PAUSES.map(function (p) {
    return '<button type="button" class="btn tonal rp" data-act="quiet-for" data-v="' + p[0] + '">' + esc(t(p[1])) + "</button>";
  }).join("");
  const days = [0, 1, 2, 3, 4, 5, 6].map(function (i) {
    const on = h.days.indexOf(i) >= 0;
    return '<button type="button" class="qt-day rp' + (on ? " on" : "") + '" data-qday="' + i + '" aria-pressed="' + on + '">' + esc(dayName(i)) + "</button>";
  }).join("");
  dlg.innerHTML = '<div class="mi">' + miHeader(null, t("js.ha.quiet.title", { name: d.name }), true) +
    '<div class="mi-body qt">' +
    '<p class="qt-intro">' + esc(t("js.ha.quiet.intro")) + "</p>" +
    '<section class="mi-section"><h3>' + esc(t("js.ha.quiet.pause")) + "</h3>" +
    (pause ? '<p class="qt-now">' + icon("bell-sleep") + "<span>" + esc(pause) + '</span><button type="button" class="btn text rp" data-act="quiet-for" data-v="">' +
      esc(t("js.ha.quiet.pause_off")) + "</button></p>" : "") +
    '<div class="qt-pills">' + pills + "</div></section>" +
    '<section class="mi-section"><h3>' + esc(t("js.ha.quiet.hours")) + "</h3>" +
    '<div class="qt-days" role="group" aria-label="' + esc(t("js.ha.quiet.days")) + '">' + days + "</div>" +
    '<div class="qt-times"><label>' + esc(t("js.ha.quiet.from")) + ' <input type="time" id="qt-from" value="' + esc(h.from) + '"></label>' +
    '<label>' + esc(t("js.ha.quiet.to")) + ' <input type="time" id="qt-to" value="' + esc(h.to) + '"></label></div>' +
    '<p class="field-hint">' + esc(t("js.ha.quiet.hours_hint")) + "</p>" +
    '<div class="qt-pills"><button type="button" class="btn filled rp" data-act="quiet-hours">' + esc(t(d.quiet_hours ? "js.ha.quiet.hours_save" : "js.ha.quiet.hours_on")) + "</button>" +
    (d.quiet_hours ? '<button type="button" class="btn text rp" data-act="quiet-hours-off">' + esc(t("js.ha.quiet.hours_off")) + "</button>" : "") + "</div></section></div>" +
    '<div class="mi-actions"><button type="button" class="btn text danger rp" data-act="watch-off">' + icon("bell-outline") + "<span>" + esc(t("js.ha.watch.remove")) + "</span></button>" +
    '<button type="button" class="btn text rp" data-act="back">' + esc(t("js.ha.quiet.done")) + "</button></div></div>";
}

// The window written in the view, or null when it is not valid (no day, or the same time twice).
export function readHours() {
  const days = Array.prototype.map.call(dlg.querySelectorAll("[data-qday].on"), function (b) { return Number(b.dataset.qday); });
  const from = (dlg.querySelector("#qt-from") || {}).value, to = (dlg.querySelector("#qt-to") || {}).value;
  if (!days.length || minutes(from) === null || minutes(to) === null || minutes(from) === minutes(to)) return null;
  return { days: days, from: from, to: to };
}

// The value of the pause for the server, and what the card shows meanwhile.
export function pauseOf(v) {
  if (!v) return { body: { quiet_for: null }, local: { quiet_until: null } };
  if (v === "back") return { body: { quiet_for: "back" }, local: { quiet_until: "back" } };
  return { body: { quiet_for: Number(v) }, local: { quiet_until: Date.now() / 1000 + Number(v) } };
}
