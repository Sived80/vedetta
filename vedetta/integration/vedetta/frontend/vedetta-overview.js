// SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
// The overview card: counters, the networks, the devices offline now, the new devices, the latency, the latest events. Blocks chosen and
// ordered in the editor. Only the theme of Home Assistant (its CSS variables), ha-card and ha-icon: it looks like the cards next to it.
import { tr, langOf } from "./vedetta-texts.js";
import { join, leave, snapshot, check, isAdmin, esc, statusOf, ago, clock, openPanel, moreInfo, iconOf } from "./vedetta-store.js";

export const BLOCKS = ["counts", "networks", "offline", "new", "latency", "events"];
const LIST_MAX = 5;

export const OVERVIEW_CSS = `
  :host { display: block; }
  ha-card { overflow: hidden; height: 100%; box-sizing: border-box; container-type: inline-size; }
  .head { display: flex; align-items: center; gap: 12px; padding: 16px 16px 8px; }
  .badge { width: 40px; height: 40px; border-radius: 50%; flex: none; display: flex; align-items: center; justify-content: center;
    background: color-mix(in srgb, var(--primary-color) 14%, transparent); color: var(--primary-color); }
  .title { flex: 1; min-width: 0; }
  .name { font-size: 18px; font-weight: 500; line-height: 24px; color: var(--primary-text-color); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .sub { font-size: 13px; line-height: 18px; color: var(--secondary-text-color); }
  button { font: inherit; color: inherit; }
  .check { height: 40px; padding: 0 14px; border-radius: 20px; border: 1px solid var(--divider-color); background: none; cursor: pointer;
    color: var(--primary-color); font-weight: 500; font-size: 14px; display: flex; align-items: center; gap: 6px; flex: none; }
  .check[disabled] { opacity: .6; cursor: default; }
  .check ha-icon { --mdc-icon-size: 18px; }
  .tiles { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 8px; padding: 8px 16px 16px; }
  .tile { border-radius: 10px; padding: 10px 12px; background: var(--secondary-background-color); min-width: 0; }
  .tile.bad { background: color-mix(in srgb, var(--error-color) 14%, transparent); color: var(--error-color); }
  .tile.info { background: color-mix(in srgb, var(--info-color, #039be5) 14%, transparent); color: var(--info-color, #039be5); }
  .num { font-size: 26px; font-weight: 500; line-height: 32px; }
  .lab { font-size: 12px; color: var(--secondary-text-color); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .tile.bad .lab, .tile.info .lab { color: inherit; }
  section { border-top: 1px solid var(--divider-color); padding: 12px 16px; }
  h3 { margin: 0 0 6px; font-size: 13px; font-weight: 500; letter-spacing: .06em; text-transform: uppercase; color: var(--secondary-text-color); }
  .net { display: flex; align-items: center; gap: 12px; min-height: 44px; }
  .net .who { width: 34%; min-width: 0; }
  .strong { font-size: 15px; font-weight: 500; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; color: var(--primary-text-color); }
  .small { font-size: 12px; color: var(--secondary-text-color); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .bar { flex: 1; height: 8px; border-radius: 4px; background: var(--divider-color); overflow: hidden; }
  .bar span { display: block; height: 100%; background: var(--success-color, #43a047); }
  .state { width: 30%; text-align: end; font-size: 13px; line-height: 16px; color: var(--success-color, #43a047); overflow-wrap: anywhere; }
  .state.warn { color: var(--warning-color, #ffa600); }
  .row { display: flex; align-items: center; gap: 12px; min-height: 52px; width: 100%; padding: 0; border: 0; background: none; text-align: start; }
  button.row { cursor: pointer; }
  .row .icon { width: 36px; height: 36px; border-radius: 50%; flex: none; display: flex; align-items: center; justify-content: center; --mdc-icon-size: 20px; }
  .row .icon.bad { background: color-mix(in srgb, var(--error-color) 14%, transparent); color: var(--error-color); }
  .row .icon.info { background: color-mix(in srgb, var(--info-color, #039be5) 14%, transparent); color: var(--info-color, #039be5); }
  .row .what { flex: 1; min-width: 0; }
  .row .when { font-size: 13px; white-space: nowrap; color: var(--secondary-text-color); }
  .row .when.bad { color: var(--error-color); }
  .none { font-size: 14px; color: var(--secondary-text-color); padding: 6px 0; }
  .link { display: inline-flex; align-items: center; min-height: 44px; border: 0; background: none; padding: 0; cursor: pointer; color: var(--primary-color); font-weight: 500; font-size: 14px; }
  .lat { display: flex; align-items: baseline; gap: 12px; flex-wrap: wrap; }
  .lat .num { color: var(--primary-text-color); }
  .lat .unit { font-size: 14px; color: var(--secondary-text-color); }
  .ev { display: flex; align-items: flex-start; gap: 12px; padding: 6px 0; font-size: 14px; line-height: 20px; color: var(--primary-text-color); }
  .dot { width: 10px; height: 10px; margin-top: 5px; border-radius: 50%; flex: none; box-sizing: border-box; border: 2px solid var(--secondary-text-color); }
  .dot.on { background: var(--success-color, #43a047); border-color: var(--success-color, #43a047); }
  .dot.off { border-color: var(--error-color); }
  .ev .what { flex: 1; min-width: 0; overflow-wrap: anywhere; }
  .ev .when { font-size: 12px; color: var(--secondary-text-color); white-space: nowrap; }
  .msg { padding: 16px; color: var(--secondary-text-color); }
  .compact .head { padding: 12px 12px 4px; }
  .compact .tiles { padding: 4px 12px 12px; gap: 6px; }
  .compact .num { font-size: 20px; line-height: 26px; }
  .compact section { padding: 8px 12px; }
  .compact .net { min-height: 36px; }
  .compact .row { min-height: 44px; }
  @container (max-width: 420px) { .check .txt { display: none; } .check { padding: 0 10px; } .net { gap: 8px; } .tiles { gap: 6px; } .tile { padding: 8px; } }
`;

export function offlineList(data) {
  return (data.devices || []).filter(function (d) { return !d.online && !d.mobile; })
    .sort(function (a, b) { return (b.watch - a.watch) || String(b.last_seen || "").localeCompare(String(a.last_seen || "")); });
}

export function slowest(data) {
  return (data.devices || []).filter(function (d) { return d.online && typeof d.latency_ms === "number"; })
    .sort(function (a, b) { return b.latency_ms - a.latency_ms; })[0] || null;
}

function tiles(lang, s) {
  return '<div class="tiles">' +
    '<div class="tile"><div class="num">' + s.online + '</div><div class="lab">' + esc(tr(lang, "online")) + "</div></div>" +
    '<div class="tile' + (s.offline ? " bad" : "") + '"><div class="num">' + s.offline + '</div><div class="lab">' + esc(tr(lang, "offline")) + "</div></div>" +
    '<div class="tile' + (s.new ? " info" : "") + '"><div class="num">' + s.new + '</div><div class="lab">' + esc(tr(lang, "new")) + "</div></div>" +
    '<div class="tile"><div class="num">' + s.mobile_online + '</div><div class="lab">' + esc(tr(lang, "phones")) + "</div></div></div>";
}

function networks(lang, data) {
  const rows = (data.networks || []).map(function (n) {
    const missing = n.total - n.online, pct = n.total ? Math.round(n.online / n.total * 100) : 0;
    const label = !n.total ? "" : !missing ? tr(lang, "all_online") : missing > n.total / 2 ? tr(lang, "n_of", { on: n.online, all: n.total }) : tr(lang, "not_answering", { n: missing });
    return '<div class="net"><div class="who"><div class="strong">' + esc(n.name) + '</div><div class="small">' + esc(n.cidr) + "</div></div>" +
      '<div class="bar" role="img" aria-label="' + esc(tr(lang, "n_of", { on: n.online, all: n.total })) + '"><span style="width:' + pct + '%"></span></div>' +
      '<div class="state' + (missing ? " warn" : "") + '">' + esc(label) + "</div></div>";
  }).join("");
  return "<section><h3>" + esc(tr(lang, "sec_networks")) + "</h3>" + rows + "</section>";
}

function netName(data, cidr) {
  const n = (data.networks || []).find(function (x) { return x.cidr === cidr; });
  return n ? n.name : "";
}

function offline(lang, data) {
  const list = offlineList(data);
  const rows = list.slice(0, LIST_MAX).map(function (d) {
    const tag = d.entity_id ? 'button class="row" data-entity="' + esc(d.entity_id) + '"' : data.panel ? 'button class="row" data-open="1"' : 'div class="row"';
    return "<" + tag + '><div class="icon bad"><ha-icon icon="' + esc(iconOf(data, d)) + '"></ha-icon></div><div class="what"><div class="strong">' + esc(d.name) +
      '</div><div class="small">' + esc(d.ip + (netName(data, d.net) ? " · " + netName(data, d.net) : "")) + '</div></div><div class="when bad">' +
      esc(statusOf(d) === "off" && !d.last_seen ? tr(lang, "st_off") : ago(lang, d.last_seen)) + "</div></" + tag.split(" ")[0] + ">";
  }).join("");
  return "<section><h3>" + esc(tr(lang, "sec_offline")) + (list.length > LIST_MAX ? " · " + list.length : "") + "</h3>" +
    (rows || '<div class="none">' + esc(tr(lang, "none_offline")) + "</div>") + "</section>";
}

function fresh(lang, data) {
  const list = data.new_devices || [];
  const rows = list.slice(0, LIST_MAX).map(function (d) {
    return '<div class="row"><div class="icon info"><ha-icon icon="mdi:help-network-outline"></ha-icon></div><div class="what"><div class="strong">' + esc(d.name) +
      '</div><div class="small">' + esc([d.brand && d.brand !== d.name ? d.brand : "", d.ip, clock(lang, d.first_seen)].filter(Boolean).join(" · ")) + "</div></div></div>";
  }).join("");
  return "<section><h3>" + esc(tr(lang, "sec_new")) + "</h3>" + (rows || '<div class="none">' + esc(tr(lang, "none_new")) + "</div>") +
    (list.length && data.panel ? '<button class="link" data-open="1">' + esc(tr(lang, "open")) + " →</button>" : "") + "</section>";
}

function latency(lang, data) {
  const avg = data.summary.latency_avg_ms, slow = slowest(data);
  if (avg === null || avg === undefined) return "";
  return '<section><h3>' + esc(tr(lang, "sec_latency")) + '</h3><div class="lat"><div class="num">' + esc(Math.round(avg)) + ' <span class="unit">ms</span></div>' +
    (slow ? '<div class="small">' + esc(tr(lang, "slowest", { name: slow.name, ms: Math.round(slow.latency_ms) })) + "</div>" : "") + "</div></section>";
}

function events(lang, data) {
  const rows = (data.events || []).slice(0, LIST_MAX).map(function (e) {
    const presence = e.kind === "presence", text = presence ? e.name + ": " + e.message : e.message;
    return '<div class="ev"><span class="dot' + (presence ? (e.online ? " on" : " off") : "") + '"></span><div class="what">' + esc(text) +
      '</div><div class="when">' + esc(clock(lang, e.ts)) + "</div></div>";
  }).join("");
  return "<section><h3>" + esc(tr(lang, "sec_events")) + "</h3>" + (rows || '<div class="none">' + esc(tr(lang, "none_events")) + "</div>") + "</section>";
}

const RENDER = { counts: function (lang, data) { return tiles(lang, data.summary); }, networks: networks, offline: offline, new: fresh, latency: latency, events: events };

export function errorText(lang, error) {
  return tr(lang, ["not_configured", "invalid_auth", "multiple_entries"].includes(error) ? error : "unreachable");
}

export class VedettaOverviewCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._checking = false;
    this.shadowRoot.addEventListener("click", this._click.bind(this));
  }

  static getConfigElement() { return document.createElement("vedetta-overview-card-editor"); }
  static getStubConfig() { return { blocks: BLOCKS.slice() }; }

  setConfig(config) {
    const blocks = Array.isArray(config.blocks) ? config.blocks.filter(function (b) { return BLOCKS.indexOf(b) >= 0; }) : BLOCKS.slice();
    this._config = Object.assign({}, config, { blocks: blocks });
    if (this._hass) this.vedettaChanged();
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (first && this.isConnected) join(this);
  }

  connectedCallback() { if (this._hass) join(this); }
  disconnectedCallback() { leave(this); }

  getCardSize() { return 1 + (this._config ? this._config.blocks.length * 2 : 8); }
  getGridOptions() { return { columns: 12, min_columns: 6 }; }

  vedettaChanged() {
    const lang = langOf(this._hass), snap = snapshot(), data = snap.data, cfg = this._config || { blocks: BLOCKS };
    let body;
    if (!data) body = '<div class="msg">' + esc(snap.error ? errorText(lang, snap.error) : tr(lang, "loading")) + "</div>";
    else body = cfg.blocks.map(function (b) { return RENDER[b](lang, data); }).join("");
    const sub = data ? tr(lang, "networks", { n: (data.networks || []).length }) + " · " + (data.summary.searching ? tr(lang, "searching") : tr(lang, "updated", { time: clock(lang, snap.at) })) : "";
    this.shadowRoot.innerHTML = "<style>" + OVERVIEW_CSS + '</style><ha-card class="' + (cfg.compact ? "compact" : "") + '"><div class="head"><div class="badge"><ha-icon icon="mdi:radar"></ha-icon></div>' +
      '<div class="title"><div class="name">' + esc(cfg.title || "Vedetta") + '</div><div class="sub">' + esc(sub) + "</div></div>" +
      (data && isAdmin(this._hass) ? '<button class="check" data-check="1"' + (this._checking ? " disabled" : "") + '><ha-icon icon="mdi:magnify"></ha-icon><span class="txt">' +
        esc(tr(lang, this._checking ? "checking" : "check")) + "</span></button>" : "") + "</div>" + body + "</ha-card>";
  }

  _click(ev) {
    const target = ev.target.closest("[data-entity],[data-open],[data-check]");
    if (!target) return;
    const data = snapshot().data;
    if (target.dataset.entity) moreInfo(this, target.dataset.entity);
    else if (target.dataset.open) openPanel(data && data.panel);
    else if (target.dataset.check && !this._checking) {
      this._checking = true;
      this.vedettaChanged();
      const done = () => { this._checking = false; this.vedettaChanged(); };
      check().then(function () { setTimeout(done, 4000); }, done);
    }
  }
}

// The editor: title, compact, and the blocks (shown or not, in this order). Native fields of Home Assistant (ha-form) for the first two.
export class VedettaOverviewEditor extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this.shadowRoot.addEventListener("click", this._click.bind(this));
    this.shadowRoot.addEventListener("change", this._click.bind(this));
  }

  set hass(hass) { this._hass = hass; if (this._form) this._form.hass = hass; }

  setConfig(config) {
    this._config = Object.assign({ blocks: BLOCKS.slice() }, config);
    this._render();
  }

  _send(config) {
    this._config = config;
    this.dispatchEvent(new CustomEvent("config-changed", { detail: { config: config }, bubbles: true, composed: true }));
    this._render();
  }

  _render() {
    const lang = langOf(this._hass), shown = this._config.blocks, order = shown.concat(BLOCKS.filter(function (b) { return shown.indexOf(b) < 0; }));
    if (!this._form) {
      this.shadowRoot.innerHTML = "<style>.blocks{margin-top:16px}.blk{display:flex;align-items:center;gap:8px;min-height:48px;border-bottom:1px solid var(--divider-color)}" +
        ".blk label{flex:1;display:flex;align-items:center;gap:10px;color:var(--primary-text-color);font-size:14px}.blk input{width:18px;height:18px;accent-color:var(--primary-color)}" +
        ".blk button{width:40px;height:40px;border:0;border-radius:50%;background:none;color:var(--secondary-text-color);cursor:pointer}.blk button[disabled]{opacity:.3}" +
        "h4{margin:0 0 4px;font-size:14px;font-weight:500;color:var(--secondary-text-color)}</style><div id='form'></div><div class='blocks'></div>";
      this._form = document.createElement("ha-form");
      this._form.addEventListener("value-changed", (ev) => {
        ev.stopPropagation();
        this._send(Object.assign({}, this._config, ev.detail.value));
      });
      this.shadowRoot.getElementById("form").appendChild(this._form);
    }
    this._form.hass = this._hass;
    this._form.schema = [{ name: "title", selector: { text: {} } }, { name: "compact", selector: { boolean: {} } }];
    this._form.data = { title: this._config.title || "", compact: !!this._config.compact };
    this._form.computeLabel = function (s) { return tr(lang, s.name === "title" ? "ed_title" : "ed_compact"); };
    this.shadowRoot.querySelector(".blocks").innerHTML = "<h4>" + esc(tr(lang, "ed_blocks")) + "</h4>" + order.map(function (b, i) {
      const on = shown.indexOf(b) >= 0;
      return '<div class="blk"><label><input type="checkbox" data-toggle="' + b + '"' + (on ? " checked" : "") + ">" + esc(tr(lang, "b_" + b)) + "</label>" +
        '<button data-move="' + b + '" data-by="-1" title="' + esc(tr(lang, "ed_up")) + '" aria-label="' + esc(tr(lang, "ed_up")) + '"' + (on && i > 0 ? "" : " disabled") + '><ha-icon icon="mdi:arrow-up"></ha-icon></button>' +
        '<button data-move="' + b + '" data-by="1" title="' + esc(tr(lang, "ed_down")) + '" aria-label="' + esc(tr(lang, "ed_down")) + '"' + (on && i < shown.length - 1 ? "" : " disabled") + '><ha-icon icon="mdi:arrow-down"></ha-icon></button></div>';
    }).join("");
  }

  _click(ev) {
    const toggle = ev.target.closest("[data-toggle]"), move = ev.target.closest("[data-move]");
    const blocks = this._config.blocks.slice();
    if (toggle && ev.type === "change") {
      const b = toggle.dataset.toggle, at = blocks.indexOf(b);
      if (at >= 0) blocks.splice(at, 1); else blocks.push(b);
      this._send(Object.assign({}, this._config, { blocks: blocks }));
    } else if (move && ev.type === "click") {
      const at = blocks.indexOf(move.dataset.move), to = at + Number(move.dataset.by);
      if (at < 0 || to < 0 || to >= blocks.length) return;
      blocks.splice(to, 0, blocks.splice(at, 1)[0]);
      this._send(Object.assign({}, this._config, { blocks: blocks }));
    }
  }
}
