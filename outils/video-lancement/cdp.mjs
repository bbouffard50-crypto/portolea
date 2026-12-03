// Capture headless Chrome par le protocole DevTools.
// node cdp.mjs <plan.json>  — plan : {w, h, shots: [{url, out, wait_js?, js?, delay?, frames?: {count, js_t, out_pattern}}]}
import { spawn } from 'node:child_process';
import { readFileSync, writeFileSync, mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const plan = JSON.parse(readFileSync(process.argv[2], 'utf8'));
const chrome = spawn('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', [
  '--headless=new', '--remote-debugging-port=0', `--user-data-dir=${mkdtempSync(join(tmpdir(), 'cdp-'))}`,
  '--use-mock-keychain', '--hide-scrollbars', '--force-device-scale-factor=1', '--lang=fr-FR',
  ...(plan.offline ? ['--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE 127.0.0.1'] : []), 'about:blank']);
const wsUrl = await new Promise((ok) => chrome.stderr.on('data', (d) => {
  const m = String(d).match(/ws:\/\/\S+/); if (m) ok(m[0]);
}));
const vers = await (await fetch(wsUrl.replace('ws://', 'http://').replace(/\/devtools.*/, '/json/new?about:blank'), { method: 'PUT' })).json();
const ws = new WebSocket(vers.webSocketDebuggerUrl);
await new Promise((ok) => ws.addEventListener('open', ok));
let id = 0, cast = null; const pend = new Map();
ws.addEventListener('message', (e) => {
  const m = JSON.parse(e.data);
  if (m.id && pend.has(m.id)) { pend.get(m.id)(m); pend.delete(m.id); }
  if (m.method === 'Page.screencastFrame' && cast) {
    cast.push({ t: m.params.metadata.timestamp, data: m.params.data });
    ws.send(JSON.stringify({ id: ++id, method: 'Page.screencastFrameAck', params: { sessionId: m.params.sessionId } }));
  }
  if (m.method === 'Runtime.consoleAPICalled' && m.params.type === 'error')
    console.error('console:', m.params.args.map((a) => a.value ?? a.description).join(' ').slice(0, 300));
});
const send = (method, params = {}) => new Promise((ok) => { const i = ++id; pend.set(i, ok); ws.send(JSON.stringify({ id: i, method, params })); });
const evalJs = async (expr) => (await send('Runtime.evaluate', { expression: expr, awaitPromise: true, returnByValue: true })).result?.result?.value;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const png = async (out) => { const r = await send('Page.captureScreenshot', { format: 'png' }); writeFileSync(out, Buffer.from(r.result.data, 'base64')); };

await send('Page.enable'); await send('Runtime.enable');
for (const s of plan.shots) {
  const w = s.w ?? plan.w, h = s.h ?? plan.h;
  await send('Emulation.setDeviceMetricsOverride', { width: w, height: h, deviceScaleFactor: s.dsf ?? plan.dsf ?? 1, mobile: !!(s.mobile ?? plan.mobile) });
  if (s.mobile ?? plan.mobile) await send('Emulation.setTouchEmulationEnabled', { enabled: true, maxTouchPoints: 5 });
  if (s.url) {
    await send('Page.navigate', { url: s.url });
    for (let i = 0; i < 120; i++) { await sleep(250); if (await evalJs('document.readyState') === 'complete') break; }
  }
  if (s.wait_js) for (let i = 0; i < 240; i++) { if (await evalJs(s.wait_js)) break; await sleep(250); }
  if (s.js) console.log(s.out ?? 'js', '→', JSON.stringify(await evalJs(s.js))?.slice(0, 4000));
  await sleep(s.delay ?? 800);
  if (s.screencast) {
    // enregistre en temps réel : images JPEG + horodatage, rééchantillonnées ensuite à 30 i/s
    cast = [];
    await send('Page.startScreencast', { format: 'jpeg', quality: 92, everyNthFrame: 1 });
    await sleep(s.screencast.seconds * 1000);
    await send('Page.stopScreencast');
    const t0 = cast[0]?.t ?? 0, idx = [];
    cast.forEach((f, k) => { const n = `${s.screencast.out_dir}/c${String(k).padStart(5, '0')}.jpg`; writeFileSync(n, Buffer.from(f.data, 'base64')); idx.push([+(f.t - t0).toFixed(4), n]); });
    writeFileSync(`${s.screencast.out_dir}/index.json`, JSON.stringify(idx));
    console.log(s.screencast.out_dir, cast.length, 'images en', s.screencast.seconds, 's'); cast = null;
  } else if (s.frames) {
    for (let k = 0; k < s.frames.count; k++) {
      await evalJs(s.frames.js_t.replaceAll('{k}', k));
      if (s.frames.wait_js) for (let i = 0; i < 200; i++) { if (await evalJs(s.frames.wait_js)) break; await sleep(20); }
      await png(s.frames.out_pattern.replace('{k}', String(k).padStart(5, '0')));
    }
    console.log(s.frames.out_pattern, s.frames.count, 'images');
  } else if (s.out) { await png(s.out); console.log(s.out); }
}
ws.close(); chrome.kill();
