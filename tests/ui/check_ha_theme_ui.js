// SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
// 1.3 (D#111, decision B): the page follows the theme of Home Assistant. Inside Home Assistant (the page of the panel can read its parent)
// the choice "As Home Assistant" is there and is the default: the page looks like Home Assistant with that theme (colours, corners, the
// picture behind see-through cards of a "glass" theme), and follows it when it changes. Windows and menus are solid, as the windows of Home
// Assistant over their scrim: never text over text. Outside Home Assistant the choice is not offered. Needs jsdom (see check_evidence_ui.js).
// from the vedetta/ folder:  node ../tests/ui/check_ha_theme_ui.js [it|en]
const fs = require("fs");
const os = require("os");
const path = require("path");
const { spawnSync } = require("child_process");

let JSDOM, VirtualConsole;
try {
  ({ JSDOM, VirtualConsole } = require("jsdom"));
} catch (e) {
  console.log("SKIP: jsdom is not installed (run `npm install` in tests/ui to enable this check)");
  process.exit(0);
}

const lang = process.argv[2] || "it";
const IT = lang === "it";
const out = fs.mkdtempSync(path.join(os.tmpdir(), "vedetta-ui-"));
const built = spawnSync(process.env.PYTHON || "python", [path.join(__dirname, "build_page.py"), out, lang], { cwd: path.join(__dirname, "..", "..", "vedetta"), encoding: "utf8" });
if (built.status !== 0) { console.log("build_page.py failed:\n" + built.stdout + built.stderr); process.exit(1); }
const html = fs.readFileSync(path.join(out, "page.html"), "utf8");
const data = JSON.parse(fs.readFileSync(path.join(out, "data.json"), "utf8"));
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
let failed = 0;
function check(cond, msg) { if (cond) console.log("ok:", msg); else { failed++; console.log("FAILED:", msg); } }

const IOS = { "--primary-color": "#ff9f09", "--primary-background-color": "#2c2c2e", "--secondary-background-color": "rgba(25, 25, 25, 0.9)",
  "--divider-color": "rgba(152, 152, 157, 0.3)", "--accent-color": "rgba(255, 159, 9, 1)", "--primary-text-color": "#FFF", "--secondary-text-color": "#d3d3d3",
  "--card-background-color": "rgba(25, 25, 25, 0.9)", "--ha-card-border-radius": "20px", "--ha-card-background": "rgba(10, 10, 10, 0.4)", "--ha-card-border-width": "0" };
const GREY = Object.assign({}, IOS, { "--primary-color": "#009ac7", "--primary-background-color": "#ffffff", "--primary-text-color": "#717171",
  "--lovelace-background": "center / cover no-repeat fixed url(\"/local/backgrounds/wall.jpg\")" });   // grey text on dark see-through cards, a picture behind
const host = new JSDOM("<!DOCTYPE html><html><body></body></html>", { pretendToBeVisual: true });
function hostTheme(vars) {
  const st = host.window.document.documentElement.style;
  st.cssText = "";
  for (const k in vars) st.setProperty(k, vars[k]);
}
hostTheme(IOS);

function page(inHa) {
  const errors = [];
  const vc = new VirtualConsole();
  vc.on("jsdomError", (e) => errors.push("jsdomError: " + ((e.detail && e.detail.stack) || e.message)));
  vc.on("error", (e) => errors.push("console.error: " + e));
  const dom = new JSDOM(html, {
    runScripts: "dangerously", pretendToBeVisual: true, virtualConsole: vc, url: "http://localhost/ha?lang=" + lang,
    beforeParse(win) {
      if (inHa) {
        host.window.postMessage = () => {};
        Object.defineProperty(win, "parent", { value: host.window, configurable: true });
      }
      win.HTMLDialogElement.prototype.showModal = function () { this.setAttribute("open", ""); };
      win.HTMLDialogElement.prototype.close = function () { this.removeAttribute("open"); };
      win.matchMedia = () => ({ matches: false, addListener() {}, addEventListener() {} });
      win.HTMLElement.prototype.scrollIntoView = function () {};
      win.fetch = (url) => {
        let b = {};
        if (url.startsWith("/api/ha/devices") && !url.includes("/debug") && !url.includes("/evidence")) b = data.devices;
        else if (url.startsWith("/api/ha/summary")) b = data.summary;
        else if (url.startsWith("/api/ha/logbook")) b = data.logbook;
        else if (url.startsWith("/api/ha/history?")) b = data.history_all;
        return Promise.resolve({ ok: true, status: 200, headers: { get: () => null }, json: () => Promise.resolve(b), text: () => Promise.resolve(JSON.stringify(b)) });
      };
      win.EventSource = class { constructor() { setTimeout(() => this.onopen && this.onopen(), 5); } addEventListener() {} close() {} };
      win.requestAnimationFrame = (f) => setTimeout(() => f(win.performance.now()), 0);
    },
  });
  return { win: dom.window, doc: dom.window.document, errors };
}
const v = (doc, name) => doc.documentElement.style.getPropertyValue(name).trim();
async function openSettings(doc) {
  doc.getElementById("btn-menu").click();
  await wait(50);
  doc.querySelector("#menu [data-settings]").click();
  await wait(100);
}
const themes = (doc) => Array.from(doc.querySelectorAll("#settingsdlg [data-theme]")).map((b) => b.dataset.theme + (b.getAttribute("aria-pressed") === "true" ? "*" : ""));

(async () => {
  // --- inside Home Assistant, nothing chosen before: the theme of Home Assistant
  let p = page(true);
  await wait(800);
  check(v(p.doc, "--primary-color") === "#ff9f09" && v(p.doc, "--ha-card-border-radius") === "20px" && v(p.doc, "--primary-background-color") === "#2c2c2e",
    "inside HA, by default: the colours and corners of the active theme");
  check(v(p.doc, "--primary-text-color").toLowerCase() === "#fff" && p.doc.documentElement.getAttribute("data-theme") === "dark", "its text, and a dark page for a dark theme");
  check(v(p.doc, "--card-background-color") === "rgba(10, 10, 10, 0.4)", "the cards as the cards of a dashboard (--ha-card-background first, as Home Assistant does), see-through included");
  check(/^rgb\(\d+, \d+, \d+\)$/.test(v(p.doc, "--ha-solid-surface")) && p.doc.documentElement.hasAttribute("data-ha-theme"),
    "windows and menus get the same tint, solid: " + v(p.doc, "--ha-solid-surface"));
  const css = fs.readdirSync(path.join(__dirname, "..", "..", "vedetta", "app", "frontend", "ha", "css")).map((f) => fs.readFileSync(path.join(__dirname, "..", "..", "vedetta", "app", "frontend", "ha", "css", f), "utf8")).join("\n");
  check(/:root\[data-ha-theme\] :is\([^)]*\.more-info[^)]*\.menu[^)]*\) \{ background: var\(--ha-solid-surface\)/.test(css), "the style puts the solid tint on windows and menus");
  check(!p.doc.documentElement.hasAttribute("data-ha-bg"), "no picture in this theme: none behind the page");
  await openSettings(p.doc);
  check(themes(p.doc).join(",") === "auto,light,dark,ha*", "the settings offer «As Home Assistant», chosen (" + themes(p.doc).join(",") + ")");
  check(!p.doc.querySelector("#settingsdlg [data-themeexact]"), "no switch to correct the theme: it is used as it is");
  // --- the theme changes in Home Assistant: the page follows, as it is (grey text, the picture behind)
  p.doc.querySelector("#settingsdlg [data-set-close]").click();
  hostTheme(GREY);
  await wait(300);
  check(v(p.doc, "--primary-color") === "#009ac7" && v(p.doc, "--primary-background-color") === "#ffffff", "the theme changed in HA: the page follows at once");
  check(v(p.doc, "--primary-text-color").toLowerCase() === "#717171", "its text as it is, as in Home Assistant");
  check(p.doc.documentElement.hasAttribute("data-ha-bg") && /wall\.jpg/.test(v(p.doc, "--ha-page-background")) && /:root\[data-ha-bg\] body \{ background: var\(--ha-page-background\)/.test(css),
    "a glass theme: its picture behind the page");
  await openSettings(p.doc);
  // --- another choice: the page's own colours again
  p.doc.querySelector('#settingsdlg [data-theme="dark"]').click();
  await wait(100);
  check(v(p.doc, "--primary-color") === "" && p.doc.documentElement.getAttribute("data-theme") === "dark" && p.win.localStorage.getItem("vedetta-ha-theme") === "dark" &&
    !p.doc.documentElement.hasAttribute("data-ha-theme") && !p.doc.documentElement.hasAttribute("data-ha-bg"),
    "Dark: the page's own colours, remembered");
  hostTheme(IOS);
  await wait(300);
  check(v(p.doc, "--primary-color") === "", "and a change in HA no longer touches it");
  p.doc.querySelector('#settingsdlg [data-theme="ha"]').click();
  await wait(100);
  check(v(p.doc, "--primary-color") === "#ff9f09" && p.doc.documentElement.getAttribute("data-theme") === "dark" && p.win.localStorage.getItem("vedetta-ha-theme") === "ha",
    "As Home Assistant again: the theme of HA (a dark theme: the page's own colours that stand in are the dark ones)");
  check(p.errors.length === 0, "no error in the page" + (p.errors.length ? ": " + p.errors.join(" | ") : ""));

  // --- outside Home Assistant: not offered
  const o = page(false);
  await wait(800);
  await openSettings(o.doc);
  check(themes(o.doc).join(",") === "auto*,light,dark" && v(o.doc, "--primary-color") === "", "outside HA: three choices (Automatic chosen), the page's own colours");
  check(o.errors.length === 0, "no error outside HA" + (o.errors.length ? ": " + o.errors.join(" | ") : ""));
  console.log(failed ? "FAILED: " + failed : "ALL OK");
  process.exit(failed ? 1 : 0);
})();
