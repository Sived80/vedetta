// SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
// The two cards of Vedetta for the dashboards of Home Assistant. Loaded on every page by the integration (frontend.add_extra_js_url): they
// are in the card picker with no resource to add by hand. Each element is defined once, even if the file is loaded twice.
import { VedettaOverviewCard, VedettaOverviewEditor } from "./vedetta-overview.js";
import { VedettaRadarCard } from "./vedetta-radar.js";
import { tr, langOf } from "./vedetta-texts.js";

const ELEMENTS = [
  ["vedetta-overview-card", VedettaOverviewCard],
  ["vedetta-overview-card-editor", VedettaOverviewEditor],
  ["vedetta-radar-card", VedettaRadarCard],
];
ELEMENTS.forEach(function (e) { if (!customElements.get(e[0])) customElements.define(e[0], e[1]); });

const lang = langOf(null);
window.customCards = window.customCards || [];
[["vedetta-overview-card", "overview"], ["vedetta-radar-card", "radar"]].forEach(function (c) {
  if (!window.customCards.some(function (x) { return x.type === c[0]; })) {
    window.customCards.push({ type: c[0], name: tr(lang, c[1]), description: tr(lang, c[1] + "_desc"), preview: true, documentationURL: "https://github.com/Sived80/vedetta" });
  }
});
