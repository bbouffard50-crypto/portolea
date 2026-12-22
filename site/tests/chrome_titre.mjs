// Chrome sans écran, piloté par son protocole : ouvre l'URL et imprime document.title dès qu'il commence par le préfixe
// (ou le dernier titre lu après le délai). Usage : node chrome_titre.mjs <chrome> <url> <préfixe> [capture.png largeurxhauteur].
import { spawn } from 'node:child_process';
import { mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
const [chrome, url, prefixe, capture, taille] = process.argv.slice(2);
const [largeur, hauteur] = (taille || '1000x800').split('x');
const chromeProc = spawn(chrome, ['--headless=new', '--remote-debugging-port=0', `--user-data-dir=${mkdtempSync(join(tmpdir(), 'chrome-'))}`,
  '--no-first-run', '--use-mock-keychain', '--hide-scrollbars', `--window-size=${largeur},${hauteur}`, '--force-device-scale-factor=1', 'about:blank'],
  { stdio: ['ignore', 'ignore', 'pipe'] });
const fin = (texte, code) => { console.log(texte); chromeProc.kill(); process.exit(code); };
setTimeout(() => fin('délai dépassé', 1), 40000);
chromeProc.stderr.on('data', async d => {
  const m = String(d).match(/DevTools listening on (ws:\/\/\S+)/);
  if (!m) return;
  const pages = await (await fetch(m[1].replace('ws://', 'http://').replace(/\/devtools.*/, '/json/list'))).json();
  const s = new WebSocket(pages.find(t => t.type === 'page').webSocketDebuggerUrl);
  let id = 0; const attentes = {};
  const envoyer = (method, params = {}) => new Promise(r => { attentes[++id] = r; s.send(JSON.stringify({ id, method, params })); });
  s.onmessage = e => { const msg = JSON.parse(e.data); if (msg.id && attentes[msg.id]) attentes[msg.id](msg.result);
    if (msg.method === 'Runtime.exceptionThrown') console.error('exception :', msg.params.exceptionDetails.exception?.description || msg.params.exceptionDetails.text); };
  s.onopen = async () => {
    await envoyer('Runtime.enable');
    if (taille) await envoyer('Emulation.setDeviceMetricsOverride', { width: +largeur, height: +hauteur, deviceScaleFactor: 1, mobile: +largeur < 768 });
    await envoyer('Page.navigate', { url });
    let titre = '';
    for (let i = 0; i < 80 && !String(titre).startsWith(prefixe); i++) {
      await new Promise(r => setTimeout(r, 250));
      titre = (await envoyer('Runtime.evaluate', { expression: 'document.readyState === "complete" && document.fonts.status === "loaded" ? document.title : ""', returnByValue: true })).result.value;
    }
    if (capture) {
      await new Promise(r => setTimeout(r, 1500));
      writeFileSync(capture, Buffer.from((await envoyer('Page.captureScreenshot', { format: 'png' })).data, 'base64'));
    }
    fin(titre, 0);
  };
});
