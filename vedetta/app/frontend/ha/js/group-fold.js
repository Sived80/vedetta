// SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
import { S } from "./core-ui.js";

// Folding of the device groups (routers, servers...): the heading is the button, all groups start open and the closed ones are
// remembered by type in this browser (localStorage; a convenience: without it every group simply starts open).
// The families inside the smart home and printer groups fold the same way, from their subtitle; they are remembered in the same list
// under "type/family" (never a group type). A family whose subtitle is hidden (fewer families than FAMILY_MIN) is never folded.
const GROUPS_KEY = "vedetta-ha-groups";
function readClosedGroups() {
  try {
    const v = JSON.parse(localStorage.getItem(GROUPS_KEY));
    return v && Array.isArray(v.closed) ? v.closed : [];
  } catch (err) { return []; }
}
const closedGroups = readClosedGroups();

export function isClosed(type) { return closedGroups.indexOf(type) >= 0; }

function rememberGroup(type, shut) {
  const at = closedGroups.indexOf(type);
  if (shut && at < 0) closedGroups.push(type);
  if (!shut && at >= 0) closedGroups.splice(at, 1);
  try { localStorage.setItem(GROUPS_KEY, JSON.stringify({ closed: closedGroups })); } catch (err) { /* ignore */ }
}

// Draws a group as open or closed (heading and tiles, no other state).
export function paintFold(group, type) {
  const shut = isClosed(type);
  group.el.classList.toggle("is-closed", shut);
  group.el.querySelector(".heading").setAttribute("aria-expanded", String(!shut));
  group.grid.hidden = shut;
}

const famKey = (type, family) => type + "/" + family;

// Draws a family block as open or closed (subtitle and grid); with the subtitle hidden the block is always open.
export function paintFamilyFold(block, type, family) {
  const head = block.el.querySelector(".fam-head");
  const shut = !head.hidden && isClosed(famKey(type, family));
  block.el.classList.toggle("is-closed", shut);
  head.setAttribute("aria-expanded", String(!shut));
  block.grid.hidden = shut;
}

// A family chosen on purpose (its chip) shows its cards: the fold is forgotten.
export function openFamily(type, family) {
  if (!isClosed(famKey(type, family))) return;
  rememberGroup(famKey(type, family), false);
  const block = S.groups[type] && S.groups[type].fams[family];
  if (block) paintFamilyFold(block, type, family);
}

function toggleFamily(head) {
  const sec = head.closest(".group");
  const fam = head.closest(".fam");
  const block = sec && fam && S.groups[sec.dataset.type] && S.groups[sec.dataset.type].fams[fam.dataset.family];
  if (!block || head.hidden) return false;
  const key = famKey(sec.dataset.type, fam.dataset.family);
  rememberGroup(key, !isClosed(key));
  paintFamilyFold(block, sec.dataset.type, fam.dataset.family);
  return true;
}

export function bindFold(container) {
  function foldToggle(e) {
    const head = e.target.closest(".heading, .fam-head");
    if (!head) return false;
    if (head.classList.contains("fam-head")) return toggleFamily(head);
    const sec = head.closest(".group");
    if (!sec || !S.groups[sec.dataset.type]) return false;
    rememberGroup(sec.dataset.type, !isClosed(sec.dataset.type));
    paintFold(S.groups[sec.dataset.type], sec.dataset.type);
    return true;
  }
  container.addEventListener("click", foldToggle);
  container.addEventListener("keydown", function (e) {
    const on = e.target.classList && (e.target.classList.contains("heading") || e.target.classList.contains("fam-head"));
    if ((e.key === "Enter" || e.key === " ") && on && foldToggle(e)) e.preventDefault();
  });
}
