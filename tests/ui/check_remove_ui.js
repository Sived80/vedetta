// SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
// From vedetta/: PYTHON=~/vedetta/.venv-test/bin/python node ../tests/ui/check_remove_ui.js en
const fs = require('fs'), os = require('os'), path = require('path');
const {spawnSync} = require('child_process');
const {JSDOM, VirtualConsole} = require('jsdom');
const out = fs.mkdtempSync(path.join(os.tmpdir(), 'vedetta-remove-ui-'));
const built = spawnSync(process.env.PYTHON || 'python', [path.join(__dirname, 'build_page.py'), out, process.argv[2] || 'en'], {cwd: path.join(__dirname, '..', '..', 'vedetta'), encoding:'utf8'});
if (built.status) throw Error(built.stdout + built.stderr);
const data = JSON.parse(fs.readFileSync(path.join(out, 'data.json'), 'utf8'));
const requests = [], errors = [];
const vc = new VirtualConsole(); vc.on('jsdomError', e => errors.push(e.message));
const html = fs.readFileSync(path.join(out, 'page.html'), 'utf8');
const options = {runScripts:'dangerously', pretendToBeVisual:true, virtualConsole:vc, url:'http://localhost/ha?lang=en', beforeParse(w) {
  w.HTMLDialogElement.prototype.showModal = function(){this.setAttribute('open','');};
  w.HTMLDialogElement.prototype.close = function(){this.removeAttribute('open');};
  w.matchMedia = () => ({matches:false, addListener(){}, addEventListener(){}});
  w.HTMLElement.prototype.scrollIntoView = function(){};
  w.EventSource = class {constructor(){setTimeout(() => this.onopen && this.onopen(), 5);} addEventListener(){} close(){}};
  w.requestAnimationFrame = f => setTimeout(() => f(w.performance.now()),0);
  w.fetch = (url,opts) => {if (opts?.method === 'DELETE') requests.push(url);
    let b = {};
    if (url.startsWith('/api/ha/devices') && !url.includes('/debug') && !url.includes('/evidence')) b=data.devices;
    else if (url.includes('/evidence')) b={name:{basis:'unknown',certainty:0,rejected:[]},brand:{basis:'none',certainty:0,rejected:[]},group:{basis:'none',certainty:0,rejected:[],clues:[],value:'generic'}};
    else if (url.startsWith('/api/ha/summary')) b=data.summary;
    else if (url.startsWith('/api/ha/logbook')) b=data.logbook;
    else if (url.startsWith('/api/ha/history?')) b=data.history_all;
    return Promise.resolve({ok:true,status:200,headers:{get:()=>null},json:()=>Promise.resolve(b),text:()=>Promise.resolve(JSON.stringify(b))});};
}};
const dom = new JSDOM(html, options);
const doc=dom.window.document, q=s=>doc.querySelector(s), wait=ms=>new Promise(r=>setTimeout(r,ms));
let failed=0; function check(ok,msg){console.log((ok?'ok: ':'FAILED: ')+msg); if(!ok) failed++;}
async function open(){q('.tile[data-id="d2"]').click(); await wait(100); q('#more [data-act="card-menu"]').click();}
(async()=>{
 await wait(800); await open();
 check(!!q('#more .card-menu [data-act="remove"]'),'card menu offers Remove device');
 q('#more .card-menu [data-act="remove"]').click();
 check(!!q('#remove-forget') && !!q('#more [data-act="remove-confirm"]'),'confirmation offers Forget everything');
 q('#more [data-act="remove-confirm"]').click(); await wait(100);
 check(requests.at(-1)==='/api/devices/d2?forget=false','Remove sends forget=false');
 await open(); q('#more .card-menu [data-act="remove"]').click(); q('#remove-forget').checked=true;
 q('#more [data-act="remove-confirm"]').click(); await wait(100);
 check(requests.at(-1)==='/api/devices/d2?forget=true','checked option sends forget=true');
 // Turn the same compact card passive, then let a new devices response refresh it.
 const passive = data.devices.devices.find(d=>d.id==='d2'); passive.passive=true;
 const passiveDom = new JSDOM(html, options); await wait(800);
 const pd = passiveDom.window.document; pd.querySelector('.tile[data-id="d2"]').click(); await wait(100);
 pd.querySelector('#more [data-act="card-menu"]').click();
 check(!pd.querySelector('#more .card-menu [data-act="remove"]'),'passive card has no Remove device');
 passiveDom.window.close(); dom.window.close(); check(!errors.length,'page has no JavaScript errors: '+errors.join('; '));
 console.log(failed?'FAILED: '+failed:'ALL OK'); process.exitCode=failed?1:0;
})();
