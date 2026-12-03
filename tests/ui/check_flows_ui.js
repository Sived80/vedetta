// SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
// The "Search methods" window: three searches as tabs, the functions of the chosen one in panels by risk (closed at the start),
// counters that follow the switches, and every change saved for the three searches. Needs jsdom (see check_evidence_ui.js).
// from the vedetta/ folder:  node ../tests/ui/check_flows_ui.js [it|en]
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
const out = fs.mkdtempSync(path.join(os.tmpdir(), "vedetta-ui-"));
const built = spawnSync(process.env.PYTHON || "python", [path.join(__dirname, "build_page.py"), out, lang], { cwd: path.join(__dirname, "..", "..", "vedetta"), encoding: "utf8" });
if (built.status !== 0) { console.log("build_page.py failed:\n" + built.stdout + built.stderr); process.exit(1); }
const html = fs.readFileSync(path.join(out, "page.html"), "utf8");
const data = JSON.parse(fs.readFileSync(path.join(out, "data.json"), "utf8"));
const payload = JSON.parse(fs.readFileSync(path.join(__dirname, "flows_payload_" + lang + ".json"), "utf8"));
delete payload.ui;

const errors = [];
let serverFlows = null, inflight = 0, maxInflight = 0, resets = 0;
const posts = [];
const vc = new VirtualConsole();
vc.on("jsdomError", (e) => errors.push("jsdomError: " + ((e.detail && e.detail.stack) || e.message)));
vc.on("error", (e) => errors.push("console.error: " + e));
const dom = new JSDOM(html, {
  runScripts: "dangerously", pretendToBeVisual: true, virtualConsole: vc, url: "http://localhost/ha?lang=" + lang,
  beforeParse(win) {
    win.HTMLDialogElement.prototype.showModal = function () { this.setAttribute("open", ""); };
    win.HTMLDialogElement.prototype.close = function () { this.removeAttribute("open"); };
    win.matchMedia = () => ({ matches: false, addListener() {}, addEventListener() {} });
    win.HTMLElement.prototype.scrollIntoView = function () {};
    win.fetch = (url, opts) => {
      const ok = (b) => Promise.resolve({ ok: true, status: 200, headers: { get: () => null }, blob: () => Promise.resolve(new win.Blob([""])), json: () => Promise.resolve(b), text: () => Promise.resolve(JSON.stringify(b)) });
      let b = {};
      if (url.startsWith("/api/flows")) {
        if (opts && opts.method === "POST") {
          if (url.startsWith("/api/flows/reset")) {
            resets++;
            inflight++; maxInflight = Math.max(maxInflight, inflight);
            return new Promise((res) => setTimeout(() => {
              inflight--; serverFlows = { initial: payload.flows.initial.steps.slice(), associative: payload.flows.associative.steps.slice(), deep: payload.flows.deep.steps.slice() };
              res(ok(JSON.parse(JSON.stringify(payload))));
            }, Math.random() * 40));
          } else {
            // the network is slow and uneven: the request arrives after a random delay (so requests sent together may arrive out of order)
            const sent = JSON.parse(opts.body);
            inflight++; maxInflight = Math.max(maxInflight, inflight);
            return new Promise((res) => setTimeout(() => {
              inflight--; posts.push(sent); serverFlows = sent.flows;
              const r = JSON.parse(JSON.stringify(payload)); Object.keys(sent.flows).forEach((p) => { r.flows[p].steps = sent.flows[p]; });
              res(ok(r));
            }, Math.random() * 40));
          }
        } else b = JSON.parse(JSON.stringify(payload));
      }
      else if (url.startsWith("/api/ha/devices") && !url.includes("/debug")) b = data.devices;
      else if (url.startsWith("/api/ha/summary")) b = data.summary;
      else if (url.startsWith("/api/ha/logbook")) b = data.logbook;
      else if (url.startsWith("/api/ha/history?")) b = data.history_all;
      return ok(b);
    };
    win.EventSource = class { constructor() { setTimeout(() => this.onopen && this.onopen(), 5); } addEventListener() {} close() {} };
    win.requestAnimationFrame = (f) => setTimeout(() => f(win.performance.now()), 0);
  },
});
const doc = dom.window.document;
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
let failed = 0;
// "Reset to defaults", confirmed when the page asks (the choices differ from the defaults)
function resetNow() {
  click(q('[data-fl="reset"]'));
  const go = q('[data-fl="reset-go"]');
  if (go) click(go);
}
function check(cond, msg) { if (cond) console.log("ok:", msg); else { failed++; console.log("FAILED:", msg); } }
const dlg = () => doc.getElementById("flows");
const q = (s) => dlg().querySelector(s);
const qa = (s) => Array.from(dlg().querySelectorAll(s));
const click = (el) => el.dispatchEvent(new dom.window.MouseEvent("click", { bubbles: true }));

(async () => {
  await wait(800);
  doc.getElementById("btn-menu").click();
  const item = doc.querySelector("#menu [data-flows]");
  check(!!item, "la voce di menu dei metodi di ricerca esiste");
  click(item);
  await wait(200);
  check(dlg().hasAttribute("open"), "la finestra si apre");
  check(qa('[role="tab"]').length === 3, "tre schede (le tre ricerche)");
  check(q('[role="tab"][aria-selected="true"]').dataset.flTab === "initial", "parte dalla ricerca iniziale");
  check(qa(".fl-grp-b").every((b) => b.hidden), "i pannelli partono chiusi");
  check(qa(".fl-chips .risk").length === 3, "tre contatori");
  check(!/riscansione|rescan/i.test(dlg().textContent), "nessuna parola vietata nei testi");

  // the locked step of the initial search is on, disabled and marked
  const lockedRow = q(".fl-sw:disabled");
  check(!!lockedRow && lockedRow.checked && !!lockedRow.closest("label").querySelector(".fl-req"), "la funzione obbligatoria e' attiva, bloccata e segnata");

  // open the first panel
  click(q(".fl-grp-h"));
  check(q(".fl-grp-h").getAttribute("aria-expanded") === "true" && !q(".fl-grp-b").hidden, "il pannello si apre");

  // go to the deep search by keyboard-free click, count the chips, toggle one step
  click(q('[data-fl-tab="deep"]'));
  check(q('[role="tab"][aria-selected="true"]').dataset.flTab === "deep", "si passa alla ricerca approfondita");
  const total = payload.flows.deep.steps.length + payload.steps.filter((s) => s.locked_in.includes("deep") && !payload.flows.deep.steps.includes(s.id)).length;
  const chipOn = () => parseInt(q(".fl-chips .risk.r-easy").textContent, 10);
  const before = chipOn();
  check(before === total, "il contatore delle attive e' giusto (" + before + ")");
  click(q('[data-fl-grp="deepeasy"]'));
  const sw = qa('.fl-sw[data-p="deep"]:not(:disabled)').find((i) => i.checked && i.closest(".fl-grp").classList.contains("r-easy"));
  sw.checked = false;
  sw.dispatchEvent(new dom.window.Event("change", { bubbles: true }));
  await wait(100);
  check(chipOn() === before - 1, "il contatore scende di uno");
  check(posts.length === 1 && Object.keys(posts[0].flows).sort().join() === "associative,deep,initial", "si salvano tutte e tre le ricerche");
  check(!posts[0].flows.deep.includes(sw.dataset.step), "la funzione spenta non e' piu' nell'elenco salvato");

  // the choice survives a change of tab and back
  click(q('[data-fl-tab="associative"]'));
  click(q('[data-fl-tab="deep"]'));
  check(qa('.fl-sw[data-p="deep"]').find((i) => i.dataset.step === sw.dataset.step).checked === false, "tornando alla scheda la scelta resta");

  // many quick changes: one save at a time, and the server ends with the last choice, whatever the delays of the network
  click(q('[data-fl-tab="deep"]'));
  qa(".fl-grp-h").forEach((g) => { if (g.getAttribute("aria-expanded") !== "true") click(g); });
  const sws = qa('.fl-sw[data-p="deep"]:not(:disabled)');
  maxInflight = 0;
  for (let i = 0; i < 60; i++) { const s = sws[(i * 7) % sws.length]; s.checked = !s.checked; s.dispatchEvent(new dom.window.Event("change", { bubbles: true })); if (i % 9 === 0) await wait(5); }
  await wait(1500);
  const onScreen = qa('.fl-sw[data-p="deep"]').filter((x) => x.checked).map((x) => x.dataset.step).sort();
  const onServer = (serverFlows ? serverFlows.deep : []).slice();
  const lockedDeep = payload.steps.filter((x) => x.locked_in.includes("deep")).map((x) => x.id);
  const wanted = Array.from(new Set(onServer.concat(lockedDeep))).sort();
  check(maxInflight === 1, "un solo salvataggio alla volta (" + maxInflight + ")");
  check(JSON.stringify(onScreen) === JSON.stringify(wanted), "dopo tanti cambi veloci il server ha l'ultima scelta mostrata a schermo (" + onScreen.length + " contro " + wanted.length + ")");
  check(q(".fl-chips .risk.r-easy").textContent.startsWith(String(onScreen.length)), "i contatori sono quelli dello schermo");

  // a change and, at once, "Reset to defaults" on a slow network, many times: each time the server must end with the defaults, like the screen
  let stale = 0;
  const want = JSON.stringify(payload.flows.deep.steps.slice().sort());
  for (let k = 0; k < 12; k++) {
    const sw1 = qa('.fl-sw[data-p="deep"]:not(:disabled)')[k % 3];
    sw1.checked = !sw1.checked; sw1.dispatchEvent(new dom.window.Event("change", { bubbles: true }));
    resetNow();
    await wait(200);
    if (JSON.stringify(serverFlows.deep.slice().sort()) !== want) stale++;
  }
  check(stale === 0, "dopo cambio + ripristino subito il server ha sempre i predefiniti (" + stale + " volte su 12 con la scelta vecchia)");
  const resetDeep = qa('.fl-sw[data-p="deep"]').filter((x) => x.checked).map((x) => x.dataset.step).sort();
  check(resetDeep.length === payload.flows.deep.steps.length + payload.steps.filter((x) => x.locked_in.includes("deep") && !payload.flows.deep.steps.includes(x.id)).length, "e lo schermo mostra i predefiniti");

  // "Home Assistant data" off in the last search that uses it: the switch stays on until the user confirms, and says what is lost (the names stay)
  const haSw = (p) => qa('.fl-sw[data-p="' + p + '"]').find((i) => i.dataset.step === "ha_registry");
  resetNow();
  await wait(150);
  click(q('[data-fl-tab="associative"]'));
  qa(".fl-grp-h").forEach((g) => { if (g.getAttribute("aria-expanded") !== "true") click(g); });
  let hs = haSw("associative");
  hs.checked = false; hs.dispatchEvent(new dom.window.Event("change", { bubbles: true }));
  await wait(120);
  check(!q(".fl-ask"), "spenta in una ricerca sola (la approfondita la usa ancora): nessun avviso");
  check(serverFlows && !serverFlows.associative.includes("ha_registry"), "e si salva subito");
  click(q('[data-fl-tab="deep"]'));
  qa(".fl-grp-h").forEach((g) => { if (g.getAttribute("aria-expanded") !== "true") click(g); });
  const savedBefore = posts.length;
  hs = haSw("deep");
  hs.checked = false; hs.dispatchEvent(new dom.window.Event("change", { bubbles: true }));
  await wait(120);
  const ask = q(".fl-ask");
  check(!!ask && ask.getAttribute("role") === "alert", "spenta nell'ultima ricerca che la usa: compare l'avviso");
  check(haSw("deep").checked, "l'interruttore resta acceso finche' l'utente non conferma");
  check(posts.length === savedBefore, "e niente viene salvato");
  check(!!ask && ask.querySelector("p").textContent.length > 60 && !/js\.flows/.test(ask.textContent) && ask.querySelectorAll("button").length === 2, "l'avviso spiega cosa succede e ha due bottoni");
  click(q('[data-fl="ask-keep"]'));
  await wait(100);
  check(!q(".fl-ask") && haSw("deep").checked && posts.length === savedBefore, "Lascia acceso: l'avviso sparisce, la funzione resta accesa, niente salvato");
  hs = haSw("deep");
  hs.checked = false; hs.dispatchEvent(new dom.window.Event("change", { bubbles: true }));
  await wait(100);
  click(q('[data-fl="ask-off"]'));
  await wait(150);
  check(!q(".fl-ask") && !haSw("deep").checked, "Spegni: la funzione si spegne");
  check(serverFlows && !serverFlows.deep.includes("ha_registry") && !serverFlows.associative.includes("ha_registry"), "e si salva spenta");
  hs = haSw("deep");
  hs.checked = true; hs.dispatchEvent(new dom.window.Event("change", { bubbles: true }));
  await wait(120);
  check(!q(".fl-ask") && serverFlows.deep.includes("ha_registry"), "riaccenderla non chiede niente");
  hs = haSw("deep");
  hs.checked = false; hs.dispatchEvent(new dom.window.Event("change", { bubbles: true }));
  await wait(60);
  click(q('[data-fl-tab="initial"]'));
  click(q('[data-fl-tab="deep"]'));
  check(!q(".fl-ask") && haSw("deep").checked, "cambiare scheda chiude l'avviso senza spegnere");

  // arrow keys move between the tabs
  q('[data-fl-tab="deep"]').dispatchEvent(new dom.window.KeyboardEvent("keydown", { key: "ArrowRight", bubbles: true }));
  check(q('[role="tab"][aria-selected="true"]').dataset.flTab === "initial", "freccia destra: dall'ultima alla prima");

  // reset: it turns back on what the user turned off, also the invasive and risky functions, in all three searches: it asks first
  const resetPosts = () => resets;
  const rBefore = resetPosts();
  click(q('[data-fl="reset"]'));
  await wait(100);
  const rAsk = q('.card-actions .fl-ask[role="alert"]');
  check(!!rAsk && resetPosts() === rBefore, "ripristina con scelte diverse dai predefiniti: chiede prima, niente ancora ripristinato");
  check(!!rAsk && rAsk.querySelector("p").textContent.length > 60 && !/js\.flows/.test(rAsk.textContent), "e dice che le funzioni spente si riaccendono");
  click(q('[data-fl="reset-keep"]'));
  await wait(100);
  check(!q(".card-actions .fl-ask") && resetPosts() === rBefore, "Annulla: niente ripristinato");
  click(q('[data-fl="reset"]'));
  await wait(50);
  click(q('[data-fl="reset-go"]'));
  await wait(100);
  check(resetPosts() === rBefore + 1 && !q('.card-actions .fl-ask'), "confermato: ripristinato");
  click(q('[data-fl="reset"]'));
  await wait(100);
  check(!q('.card-actions .fl-ask') && resetPosts() === rBefore + 2, "con i predefiniti gia' scelti non chiede niente");
  click(q('[data-fl-tab="deep"]'));
  check(qa('.fl-sw[data-p="deep"]').find((i) => i.dataset.step === sw.dataset.step).checked === true, "ripristina predefiniti riaccende la funzione");

  const flip = (p, id, on) => {
    qa(".fl-grp-h").forEach((g) => { if (g.getAttribute("aria-expanded") !== "true") click(g); });
    const x = qa('.fl-sw[data-p="' + p + '"]').find((i) => i.dataset.step === id);
    x.checked = on; x.dispatchEvent(new dom.window.Event("change", { bubbles: true }));
  };
  // only functions turned ON by the user: the reset turns nothing back on, so it does not ask
  flip("deep", "igmp", true);
  await wait(120);
  let rNow = resets;
  click(q('[data-fl="reset"]'));
  await wait(120);
  check(!q(".card-actions .fl-ask") && resets === rNow + 1, "solo funzioni accese in piu': ripristina senza chiedere");

  // the keyboard: the warning takes the focus on its safe button, and the focus comes back to the button that opened it
  click(q('[data-fl-tab="deep"]'));
  flip("deep", sw.dataset.step, false);
  await wait(120);
  click(q('[data-fl="reset"]'));
  await wait(50);
  check(doc.activeElement === q('[data-fl="reset-keep"]'), "l'avviso del ripristino prende il fuoco sul bottone che non cambia niente");
  click(q('[data-fl="reset-keep"]'));
  await wait(50);
  check(doc.activeElement === q('[data-fl="reset"]'), "Annulla: il fuoco torna su Ripristina");

  // a double click on the confirm restores once
  click(q('[data-fl="reset"]'));
  await wait(50);
  rNow = resets;
  const go2 = q('[data-fl="reset-go"]');
  click(go2); click(go2);
  await wait(150);
  check(resets === rNow + 1, "doppio clic sul conferma: un solo ripristino (" + (resets - rNow) + ")");

  // the arrow keys change tab and close the warning, as a click on a tab does
  click(q('[data-fl-tab="deep"]'));
  flip("deep", sw.dataset.step, false);
  await wait(120);
  click(q('[data-fl="reset"]'));
  await wait(50);
  q('[data-fl-tab="deep"]').dispatchEvent(new dom.window.KeyboardEvent("keydown", { key: "ArrowLeft", bubbles: true }));
  check(!q(".card-actions .fl-ask"), "le frecce cambiano scheda e chiudono l'avviso del ripristino");

  // Esc closes the window: the warnings do not wait there when it opens again
  click(q('[data-fl="reset"]'));
  await wait(50);
  dlg().close();
  dlg().dispatchEvent(new dom.window.Event("close"));
  doc.getElementById("btn-menu").click();
  click(doc.querySelector("#menu [data-flows]"));
  await wait(200);
  check(dlg().hasAttribute("open") && !q(".fl-ask"), "chiusa con Esc e riaperta: nessun avviso rimasto aperto");
  flip("associative", "ha_registry", false);
  await wait(120);
  click(q('[data-fl-tab="deep"]'));
  flip("deep", "ha_registry", false);
  await wait(80);
  check(!!q(".fl-ask") && doc.activeElement === q('[data-fl="ask-keep"]'), "l'avviso dei dati di Home Assistant prende il fuoco sul bottone che lascia acceso");
  click(q('[data-fl="ask-keep"]'));
  await wait(50);
  const haNow = qa('.fl-sw[data-p="deep"]').find((i) => i.dataset.step === "ha_registry");
  check(doc.activeElement === haNow, "Lascia acceso: il fuoco torna sull'interruttore");
  flip("deep", "ha_registry", false);
  await wait(80);
  dlg().close();
  dlg().dispatchEvent(new dom.window.Event("close"));
  doc.getElementById("btn-menu").click();
  click(doc.querySelector("#menu [data-flows]"));
  await wait(200);
  click(q('[data-fl-tab="deep"]'));
  check(!q(".fl-ask"), "chiusa con Esc durante l'avviso dei dati di Home Assistant: riaperta, nessun avviso");
  resetNow();
  await wait(150);

  click(q('[data-fl="close"]'));
  check(!dlg().hasAttribute("open"), "la finestra si chiude");
  check(errors.length === 0, "nessun errore nella pagina" + (errors.length ? ": " + errors.join("; ") : ""));
  console.log(failed ? "FAILED: " + failed : "ALL OK");
  process.exit(failed ? 1 : 0);
})();
