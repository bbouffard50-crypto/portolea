// Recette (D087) : ouvre chaque page type dans Chrome sans écran, par le protocole de débogage (Node ≥ 22, WebSocket global).
// Entrée : le fichier JSON écrit par recette/robot.py (chrome, base, pages, vues, sortie, ignorer). Sortie : JSON sur stdout.
import { spawn } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const travail = JSON.parse(readFileSync(process.argv[2], 'utf8'));
const ignorer = travail.ignorer.map((m) => new RegExp(m));
const profil = mkdtempSync(join(tmpdir(), 'portolea-chrome-'));
const attendre = (ms) => new Promise((r) => setTimeout(r, ms));

// Violations de la CSP et erreurs, relevées dès le début de chaque page.
const ESPION = `window.__recette = { violations: [] };
document.addEventListener('securitypolicyviolation', (e) => window.__recette.violations.push(e.violatedDirective + ' ← ' + (e.blockedURI || 'en ligne')));`;

// Mesures prises une fois la page calme.
const MESURES = `(() => {
  const largeur = window.innerWidth, d = document.documentElement;
  let deborde = '';
  if (d.scrollWidth > largeur + 1) {
    for (const e of document.body.querySelectorAll('*')) {
      const r = e.getBoundingClientRect();
      if (r.right > largeur + 1 && r.width > 0 && getComputedStyle(e).position !== 'fixed') { deborde = e.tagName.toLowerCase() + (e.className && typeof e.className === 'string' ? '.' + e.className.trim().split(/\\s+/).join('.') : ''); break; }
    }
  }
  const cartes = [...document.querySelectorAll('.maplibregl-map')];
  // En-tête : un lien coupé sur deux lignes ne fait pas déborder la page, on compte donc les lignes de son texte.
  const affiche = (e) => !!e && e.getClientRects().length > 0;
  const lignes = (e) => {
    const hauts = new Set(), textes = document.createTreeWalker(e, NodeFilter.SHOW_TEXT);
    for (let n = textes.nextNode(); n; n = textes.nextNode()) {
      const style = getComputedStyle(n.parentElement);
      if (!n.nodeValue.trim() || (style.position === 'absolute' && style.width === '1px')) continue;  // libellé masqué de la navigation en icônes
      const plage = document.createRange();
      plage.selectNodeContents(n);
      for (const r of plage.getClientRects()) if (r.width > 0) hauts.add(Math.round(r.top));
    }
    return hauts.size;
  };
  const entete = document.querySelector('.s-entete'), recherche = document.querySelector('.s-entete__recherche');
  return {
    titre: document.title,
    debordement: Math.max(0, d.scrollWidth - largeur),
    deborde_par: deborde,
    images_cassees: [...document.images].filter((i) => i.complete && i.currentSrc && i.naturalWidth === 0).map((i) => i.currentSrc),
    cartes: cartes.length,
    cartes_dessinees: cartes.length > 0 && cartes.every((c) => { const t = c.querySelector('canvas.maplibregl-canvas'); return t && t.width > 0 && t.height > 0; }),
    entete_liens_coupes: [...document.querySelectorAll('.s-entete__actions > a, .s-entete__nav > a')].filter((a) => affiche(a) && lignes(a) > 1).map((a) => a.textContent.trim()),
    entete_recherche: affiche(recherche) ? Math.round(recherche.getBoundingClientRect().width) : null,
    entete_hauteur: entete ? Math.round(entete.getBoundingClientRect().height) : 0,
    violations: window.__recette ? window.__recette.violations : [],
  };
})()`;

function lancerChrome() {
  return new Promise((resolve, reject) => {
    const p = spawn(travail.chrome, ['--headless=new', '--remote-debugging-port=0', `--user-data-dir=${profil}`, '--use-mock-keychain',
      '--no-first-run', '--no-default-browser-check', '--no-sandbox', '--enable-unsafe-swiftshader', '--hide-scrollbars', 'about:blank']);
    let err = '';
    p.stderr.on('data', (d) => {
      err += d;
      const m = err.match(/DevTools listening on (ws:\/\/\S+)/);
      if (m) resolve({ p, ws: m[1] });
    });
    p.on('exit', (c) => reject(new Error(`Chrome s'est arrêté (${c}) : ${err.slice(-500)}`)));
  });
}

function connexion(url) {
  const ws = new WebSocket(url);
  let id = 0;
  const attente = new Map(), ecoutes = [];
  ws.onmessage = (e) => {
    const m = JSON.parse(e.data);
    if (m.id && attente.has(m.id)) {
      const { ok, ko } = attente.get(m.id);
      attente.delete(m.id);
      m.error ? ko(new Error(m.error.message)) : ok(m.result);
    } else if (m.method) ecoutes.forEach((f) => f(m));
  };
  const envoyer = (method, params = {}, sessionId) => new Promise((ok, ko) => {
    attente.set(++id, { ok, ko });
    ws.send(JSON.stringify({ id, method, params, sessionId }));
  });
  return new Promise((r) => { ws.onopen = () => r({ envoyer, ecouter: (f) => ecoutes.push(f), fermer: () => ws.close() }); });
}

async function visiter(cdp, page, vue) {
  const meme = (url) => url.startsWith(travail.base);
  const chemin = (url) => new URL(url).pathname;
  const res = { nom: page.nom, chemin: page.chemin, vue: vue.nom, erreurs: [], requetes_echouees: [], statut: 0 };
  const { targetId } = await cdp.envoyer('Target.createTarget', { url: 'about:blank' });
  const { sessionId } = await cdp.envoyer('Target.attachToTarget', { targetId, flatten: true });
  const s = (method, params) => cdp.envoyer(method, params, sessionId);
  const enCours = new Set(), urls = new Map();
  let charge = false, dernier = Date.now();
  cdp.ecouter((m) => {
    if (m.sessionId !== sessionId) return;
    const p = m.params;
    if (m.method === 'Network.requestWillBeSent') { enCours.add(p.requestId); urls.set(p.requestId, p.request.url); dernier = Date.now(); }
    if (m.method === 'Network.loadingFinished' || m.method === 'Network.loadingFailed') { enCours.delete(p.requestId); dernier = Date.now(); }
    if (m.method === 'Network.responseReceived') {
      const u = p.response.url;
      if (p.type === 'Document' && meme(u) && chemin(u) === page.chemin) res.statut = p.response.status;
      if (meme(u) && p.response.status >= 400 && !(p.type === 'Document' && page.nom === '404') && !ignorer.some((r) => r.test(chemin(u)))) {
        res.requetes_echouees.push(`${p.response.status} ${chemin(u)}`);
      }
    }
    if (m.method === 'Network.loadingFailed' && !p.canceled && p.errorText !== 'net::ERR_ABORTED') {
      const u = urls.get(p.requestId) || '?';
      if (!(meme(u) && ignorer.some((r) => r.test(chemin(u))))) res.requetes_echouees.push(`${p.errorText} ${meme(u) ? chemin(u) : u}`);
    }
    if (m.method === 'Runtime.exceptionThrown') {
      const d = p.exceptionDetails;
      res.erreurs.push(((d.exception && d.exception.description) || d.text).split('\n').slice(0, 3).join(' | '));
    }
    if (m.method === 'Runtime.consoleAPICalled' && p.type === 'error') {
      res.erreurs.push('console.error : ' + p.args.map((a) => a.value ?? a.description ?? '').join(' ').slice(0, 300));
    }
    if (m.method === 'Log.entryAdded' && p.entry.level === 'error' && p.entry.source !== 'network' && !/Report Only/.test(p.entry.text)) {
      res.erreurs.push(p.entry.text.slice(0, 300));
    }
    if (m.method === 'Page.loadEventFired') charge = true;
  });
  await Promise.all(['Page.enable', 'Runtime.enable', 'Network.enable', 'Log.enable'].map((x) => s(x)));
  await s('Emulation.setDeviceMetricsOverride', { width: vue.largeur, height: vue.hauteur, deviceScaleFactor: vue.mobile ? 2 : 1, mobile: vue.mobile });
  await s('Emulation.setTouchEmulationEnabled', { enabled: vue.mobile });
  await s('Page.addScriptToEvaluateOnNewDocument', { source: ESPION });
  const debut = Date.now();
  await s('Page.navigate', { url: travail.base + page.chemin });
  while (!charge && Date.now() - debut < 30000) await attendre(100);
  if (!charge) res.echec = 'chargement non terminé après 30 s';
  // Page calme : aucune requête pendant 800 ms (15 s au plus après le chargement, la carte charge ses tuiles en continu).
  const calme = Date.now();
  while ((enCours.size > 0 || Date.now() - dernier < 800) && Date.now() - calme < 15000) await attendre(100);
  const { result } = await s('Runtime.evaluate', { expression: MESURES, returnByValue: true });
  Object.assign(res, result.value || {});
  const { data } = await s('Page.captureScreenshot', { format: 'jpeg', quality: 70 });
  res.capture = `captures/${page.nom}-${vue.nom}.jpg`;
  writeFileSync(join(travail.sortie, `${page.nom}-${vue.nom}.jpg`), Buffer.from(data, 'base64'));
  res.duree_ms = Date.now() - debut;
  await cdp.envoyer('Target.closeTarget', { targetId });
  return res;
}

const { p, ws } = await lancerChrome();
const resultats = [];
try {
  const cdp = await connexion(ws);
  for (const vue of travail.vues) {
    for (const page of travail.pages) {
      try {
        resultats.push(await visiter(cdp, page, vue));
      } catch (e) {
        resultats.push({ nom: page.nom, chemin: page.chemin, vue: vue.nom, echec: String(e) });
      }
    }
  }
  cdp.fermer();
} finally {
  p.kill();
  await attendre(300);
  rmSync(profil, { recursive: true, force: true });
}
process.stdout.write(JSON.stringify(resultats));
