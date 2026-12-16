// SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
import { $, DOCKER, esc, icon, t } from "./core.js";
import { S } from "./core-ui.js";

// ------------------------------------------------- update available
// Vedetta does not update itself. This window says what is going to happen and, on the button, asks Home Assistant to open its own Updates page
// (a message to the host, which navigates its page: from there the user decides, with the backup option of Home Assistant).
var updDlg = $("updatedlg");
var HOST_PATH = "/config/updates";
var STEPS = ["js.ha.update.step1", "js.ha.update.step2", "js.ha.update.step3", "js.ha.update.step4"];      // written out: the keys of the words are checked by name
// Docker: no Supervisor, no Updates page. The window gives the two commands of Compose and a link to the notes of the release (a new tab).
var DOCKER_STEPS = ["js.ha.update.docker_step1", "js.ha.update.docker_step2", "js.ha.update.docker_step3"];
var RELEASES = "https://github.com/Sived80/vedetta/releases/tag/v";
export function inHomeAssistant() { return window.parent !== window; }
function closeUpdate() {
  if (updDlg.open && typeof updDlg.close === "function") updDlg.close(); else updDlg.removeAttribute("open");
}
function updateGoButton(u) {
  if (!DOCKER) return '<button type="button" class="btn filled rp" data-upd="go">' + icon("upload") + "<span>" + esc(t("js.ha.update.go")) + "</span></button>";
  return '<a class="btn filled rp" data-upd="notes" href="' + RELEASES + esc(releaseTag(u)) + '" target="_blank" rel="noopener noreferrer">' + icon("open-in-new") +
    "<span>" + esc(t("js.ha.update.docker_notes")) + "</span></a>";
}
// The image line of docker-compose.yml names a fixed version (DOCKER.md, "Update"): a pull alone would download the same image again, so the
// first step in Docker is the new line, ready to copy.
var IMAGE = "ghcr.io/sived80/vedetta:";
function releaseTag(u) { return /^\d+\.\d+\.\d+$/.test(u.latest || "") ? u.latest : ""; }
function stepHTML(key, u) {
  const line = DOCKER && key === "js.ha.update.docker_step1" && releaseTag(u) ? ' <code class="upd-line">' + esc("image: " + IMAGE + releaseTag(u)) + "</code>" : "";
  return line ? "<li><span>" + esc(t(key)) + line + "</span></li>" : "<li>" + esc(t(key)) + "</li>";      // one block next to the number
}
function updateHTML(u) {
  const steps = (DOCKER ? DOCKER_STEPS : STEPS).map(function (key) { return stepHTML(key, u); });
  return '<div class="mi"><div class="mi-header"><button type="button" class="icon-btn touch rp" data-upd="close" aria-label="' + esc(t("js.ha.more.close")) + '">' + icon("close") +
    '</button><div class="mi-titles"><h2 class="mi-title" id="updatedlg-title">' + esc(t("js.ha.update.title")) + '</h2><div class="mi-sub">' +
    esc(t("js.ha.update.sub", { installed: u.installed || "", latest: u.latest || "" })) + "</div></div></div>" +
    '<div class="mi-body upd-body"><p class="upd-intro">' + esc(t(DOCKER ? "js.ha.update.docker_intro" : "js.ha.update.intro")) + '</p><div class="upd-what">' + esc(t("js.ha.update.what")) +
    '</div><ol class="upd-steps">' + steps.join("") + "</ol></div>" +
    '<div class="mi-actions"><button type="button" class="btn text rp" data-upd="close">' + esc(t("js.ha.cancel")) + '</button>' +
    updateGoButton(u) + "</div></div>";
}
export function openUpdate() {
  updDlg.innerHTML = updateHTML(S.update || {});
  if (!updDlg.open) { if (typeof updDlg.showModal === "function") updDlg.showModal(); else updDlg.setAttribute("open", ""); }
}
updDlg.addEventListener("click", function (e) {
  if (e.target === updDlg || e.target.closest('[data-upd="close"]')) return closeUpdate();
  if (e.target.closest('[data-upd="go"]')) {
    closeUpdate();
    window.parent.postMessage({ type: "home-assistant/navigate", path: HOST_PATH }, "*");
  }
});
