#!/usr/bin/env node
// Portolea — kit d'images de campagne (annuaires, groupes Facebook) : une image par zone, langue et format,
// capturée sur la vraie carte du site (code et fonds de portolea.com, servis par un proxy local avec cache), bandeau en HTML.
//   node outils/visuels-zones/generer.mjs                 tout (zones, monde, logos, captures du site, index, planche)
//   node outils/visuels-zones/generer.mjs --zone corse,monde --format 1200x630 --sans-site
// Node ≥ 22 (fetch, WebSocket), Google Chrome. Voir README.md.
import { spawn } from 'node:child_process';
import http from 'node:http';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import crypto from 'node:crypto';
import { fileURLToPath } from 'node:url';

const ICI = path.dirname(fileURLToPath(import.meta.url));
const RACINE = path.resolve(ICI, '../..');
const SITE = 'https://portolea.com';
const CHROME = process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';

const opt = {};
const argv = process.argv.slice(2);
for (let i = 0; i < argv.length; i++) {
  const m = /^--([a-z-]+)(?:=(.*))?$/.exec(argv[i]);
  if (m) opt[m[1]] = m[2] ?? (argv[i + 1] && !argv[i + 1].startsWith('--') ? argv[++i] : true);
}
const SORTIE = path.resolve(opt.sortie || path.join(RACINE, 'data/campagne/visuels-zones'));
const CACHE = path.join(os.tmpdir(), 'portolea-visuels-zones-cache');
const FORMATS = Object.fromEntries(['1200x630', '1080x1080'].filter((f) => !opt.format || opt.format.split(',').includes(f)).map((f) => [f, f.split('x').map(Number)]));
const CONF = JSON.parse(fs.readFileSync(path.join(ICI, 'zones.json'), 'utf8'));
const TX = JSON.parse(fs.readFileSync(path.join(ICI, 'textes.json'), 'utf8'));
const RESEAUX = JSON.parse(fs.readFileSync(path.join(RACINE, 'data/campagne/fiches-reseaux.json'), 'utf8'));
const LANGUES_SITE = ['fr', 'en', 'de', 'es', 'pl'];
// Le relief du site (relief-mer/terre.pmtiles, D116) ne couvre que les Antilles : ailleurs, la mer prend MER (le fond du site est trop pâle en image).
const RELIEF = { lon: [-86.407, -58.112], lat: [8.698, 28.758] };  // bornes lues dans l'en-tête de relief-mer.pmtiles
const RELIEF_BORNES = [RELIEF.lon[0], RELIEF.lat[0], RELIEF.lon[1], RELIEF.lat[1]];
const MER = opt.mer || '#4fb0d4';
const couvert = (lo, la, marge = 0.3) => lo.every((x) => x >= RELIEF.lon[0] - marge && x <= RELIEF.lon[1] + marge) && la.every((y) => y >= RELIEF.lat[0] - marge && y <= RELIEF.lat[1] + marge);
const AUJOURDHUI = new Date().toISOString().slice(0, 10);
const voulues = opt.zone ? new Set(opt.zone.split(',')) : null;
fs.mkdirSync(SORTIE, { recursive: true });
fs.mkdirSync(CACHE, { recursive: true });

// ---------- textes ----------
const decoder = (s) => s.replace(/&#x([0-9a-f]+);/gi, (m, h) => String.fromCodePoint(parseInt(h, 16))).replace(/&#(\d+);/g, (m, d) => String.fromCodePoint(+d))
  .replace(/&quot;/g, '"').replace(/&#39;|&apos;/g, '’').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&');
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const milliers = (n, lang) => n.toLocaleString(lang === 'en' ? 'en-GB' : lang);
function pluriel(lang, n, formes) {
  if (formes.length === 1) return formes[0];
  if (lang === 'pl' || lang === 'hr') {
    if (n === 1 || (lang === 'hr' && n % 10 === 1 && n % 100 !== 11)) return formes[0];
    return n % 10 >= 2 && n % 10 <= 4 && (n % 100 < 12 || n % 100 > 14) ? formes[1] : formes[2];
  }
  return n === 1 ? formes[0] : formes[1];
}
const compte = (lang, n, cle) => `${milliers(n, lang)} ${pluriel(lang, n, TX[cle][lang])}`;
const gabarit = (t, v) => t.replace(/\{(\w+)\}/g, (m, k) => (k in v ? v[k] : m));
function slogan(lang) {
  const s = TX.slogan[lang] || RESEAUX.linkedin[lang].slogan;
  const [a, b] = s.split(' · ');
  return { slogan: a, devise: b };
}

// ---------- lecture des pages du site ----------
const pages = new Map();
async function page(chemin) {
  if (!pages.has(chemin)) {
    const r = await fetch(SITE + chemin);
    if (!r.ok) throw new Error(`${chemin} : ${r.status}`);
    pages.set(chemin, await r.text());
  }
  return pages.get(chemin);
}
const existe = async (chemin) => (await fetch(SITE + chemin, { method: 'HEAD' })).ok;
const bloc = (html, re) => { const m = re.exec(html); return m ? m[1] : null; };
function alternates(html) {
  const res = {};
  for (const m of html.matchAll(/<link rel="alternate" hreflang="(\w\w)" href="https:\/\/portolea\.com([^"]+)"/g)) res[m[1]] = m[2];
  return res;
}
const nomDeLaPage = (html) => decoder(bloc(html, /<li aria-current="page">([^<]+)<\/li>/) || '');
// Le compte des fiches, lu dans le chapô de la page anglaise : « 386 anchorages, 21 mooring fields and 370 ports listed ».
// Un champ de bouées n'est pas un mouillage (site/donnees.py, genre_compte) ; un genre absent de la phrase vaut 0.
function lireCompte(html, cle) {
  const m = /((?:[\d,]+ (?:anchorages?|mooring fields?|ports?|harbours?)(?:, | and )?)+) listed/.exec(html);
  if (!m) throw new Error(`${cle} : compte introuvable sur la page`);
  const n = (re) => +(re.exec(m[1]) || ['', '0'])[1].replace(/,/g, '');
  return { mouillages: n(/([\d,]+) anchorages?/), bouees: n(/([\d,]+) mooring fields?/), ports: n(/([\d,]+) (?:ports?|harbours?)/) };
}

// Pages d'une zone dans les 5 langues du site, son nom dans chacune, ses points et le fond de sa carte.
async function lireZone(z) {
  const en = await page(z.page);
  const urls = alternates(en);
  const noms = {};
  for (const lang of LANGUES_SITE) if (urls[lang]) noms[lang] = nomDeLaPage(await page(urls[lang]));
  Object.assign(noms, z.noms || {});
  const points = JSON.parse(bloc(en, /<script type="application\/json" data-points>(.*?)<\/script>/s) || '[]');
  const icones = bloc(en, /<script type="application\/json" data-icones>(.*?)<\/script>/s) || '{}';
  const fond = bloc(en, /data-zone-fond="([^"]+)"/);
  if (!points.length || !fond) throw new Error(`${z.cle} : pas de carte sur ${z.page}`);
  return { urls, noms, points, icones, fond, ...lireCompte(en, z.cle) };
}
// Bassin : ses noms (data/bassins), le compte de l'annuaire du bassin, le plan des bassins (carte-zones.js) par langue.
async function lireBassin(z) {
  const b = JSON.parse(fs.readFileSync(path.join(RACINE, 'data/bassins', z.bassin + '.json'), 'utf8'));
  const en = await page(z.page);
  const plan = await lirePlan();
  const cadre = plan.bassins.en.match(new RegExp(`<a href="[^"]*" data-bassin="${z.bassin}"[^>]*data-vue='([^']+)'`));
  return { urls: alternates(en), noms: Object.assign({}, b.nom, z.noms || {}), plan, vue: JSON.parse(cadre[1]), ...lireCompte(en, z.cle) };
}
let plan_;
async function lirePlan() {
  if (plan_) return plan_;
  const en = await page('/en/map/');
  const urls = alternates(en);
  const bassins = {};
  for (const lang of LANGUES_SITE) {
    const html = await page(urls[lang]);
    bassins[lang] = bloc(html, /(<ul class="m-plan__bassins">.*?<\/ul>)/s);
  }
  const attributs = bloc(en, /(<div class="m-plan" data-fond="[^"]+" data-terre="[^"]+"(?: data-nuages="[^"]+")? data-polices="[^"]+")/);
  return (plan_ = { urls, bassins, attributs });
}

// ---------- proxy local : le site tel quel, avec cache (les fonds PMTiles se lisent par plages d'octets) ----------
const locales = new Map();
async function distant(url, range) {
  const cle = crypto.createHash('sha1').update(url + '|' + (range || '')).digest('hex');
  const f = path.join(CACHE, cle);
  if (fs.existsSync(f + '.json')) return { ...JSON.parse(fs.readFileSync(f + '.json', 'utf8')), body: fs.readFileSync(f) };
  const r = await fetch(SITE + url, { headers: range ? { Range: range } : {} });
  const body = Buffer.from(await r.arrayBuffer());
  const meta = { status: r.status, type: r.headers.get('content-type') || 'application/octet-stream', contentRange: r.headers.get('content-range') };
  if (r.status === 200 || r.status === 206) { fs.writeFileSync(f, body); fs.writeFileSync(f + '.json', JSON.stringify(meta)); }
  return { ...meta, body };
}
const serveur = http.createServer(async (req, res) => {
  try {
    if (req.url.startsWith('/_local/')) {
      const html = locales.get(req.url.slice(8));
      res.writeHead(html ? 200 : 404, { 'content-type': 'text/html; charset=utf-8' });
      return res.end(html || '');
    }
    const r = await distant(req.url, req.headers.range);
    const entetes = { 'content-type': r.type, 'accept-ranges': 'bytes', 'cache-control': 'no-store' };
    if (r.contentRange) entetes['content-range'] = r.contentRange;
    res.writeHead(r.status, entetes);
    res.end(r.body);
  } catch (e) { res.writeHead(502); res.end(String(e)); }
});
await new Promise((ok) => serveur.listen(0, '127.0.0.1', ok));
const ORIGINE = `http://127.0.0.1:${serveur.address().port}`;

// ---------- Chrome sans écran, piloté par CDP ----------
const profil = fs.mkdtempSync(path.join(os.tmpdir(), 'visuels-zones-'));
const chrome = spawn(CHROME, ['--headless=new', '--remote-debugging-port=0', '--user-data-dir=' + profil, '--use-mock-keychain', '--no-first-run',
  '--hide-scrollbars', '--mute-audio', '--window-size=1400,1400', '--lang=en', 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
function fin(code) {
  try { chrome.kill('SIGKILL'); } catch (e) { /* déjà fermé */ }
  try { fs.rmSync(profil, { recursive: true, force: true }); } catch (e) { /* profil absent */ }
  serveur.close();
  process.exit(code);
}
process.on('SIGINT', () => fin(130));
const adresse = await new Promise((ok, ko) => {
  let s = '';
  chrome.stderr.on('data', (d) => { s += d; const m = /DevTools listening on (ws:\/\/\S+)/.exec(s); if (m) ok(m[1]); });
  chrome.on('exit', () => ko(new Error('Chrome ne démarre pas : ' + s.slice(-400))));
});
const port = /:(\d+)\//.exec(adresse)[1];
const cible = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find((c) => c.type === 'page');
const ws = new WebSocket(cible.webSocketDebuggerUrl);
await new Promise((ok) => { ws.onopen = ok; });
let n = 0;
const attente = new Map();
const journal = [];
ws.onmessage = (m) => {
  const j = JSON.parse(m.data);
  if (j.id && attente.has(j.id)) { attente.get(j.id)(j); attente.delete(j.id); return; }
  if (j.method === 'Runtime.consoleAPICalled' && /error|warn/.test(j.params.type)) journal.push(j.params.type + ' : ' + j.params.args.map((x) => x.value ?? x.description ?? '').join(' ').slice(0, 200));
  if (j.method === 'Runtime.exceptionThrown') journal.push('exception : ' + (j.params.exceptionDetails.exception?.description || j.params.exceptionDetails.text).slice(0, 200));
};
const cdp = (method, params = {}) => new Promise((ok) => { const id = ++n; attente.set(id, ok); ws.send(JSON.stringify({ id, method, params })); });
async function evaluer(expr) {
  const r = await cdp('Runtime.evaluate', { expression: expr, returnByValue: true, awaitPromise: true });
  if (r.error || r.result.exceptionDetails) throw new Error('evaluer : ' + JSON.stringify(r.error || r.result.exceptionDetails.exception?.description || r.result.exceptionDetails).slice(0, 300));
  return r.result.result.value;
}
const dormir = (ms) => new Promise((ok) => setTimeout(ok, ms));
await cdp('Page.enable');
// Captures du site sans le bandeau de consentement (mesure.js) : le choix « refusé » est posé avant tout script de page.
await cdp('Page.addScriptToEvaluateOnNewDocument', { source: "try { if (location.hostname !== '127.0.0.1') localStorage.setItem('portolea.mesure', JSON.stringify({ c: 'non', t: Date.now() })); } catch (e) {}" });
await cdp('Runtime.enable');
// Thème clair du site (celui des visiteurs de jour), sauf --sombre.
await cdp('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: opt.sombre ? 'dark' : 'light' }] });

// Charge une adresse dans une fenêtre de la taille de l'image, attend que `pret` soit vrai, enregistre le PNG.
async function capturer(url, [largeur, hauteur], fichier, pret, delai = 120000) {
  journal.length = 0;
  // La fenêtre elle-même prend la taille de l'image : émulée seule, la couche color-relief laissait une bande à droite.
  const { result: { windowId } } = await cdp('Browser.getWindowForTarget', { targetId: cible.id });
  await cdp('Browser.setWindowBounds', { windowId, bounds: { width: largeur, height: hauteur } });
  await cdp('Emulation.setDeviceMetricsOverride', { width: largeur, height: hauteur, deviceScaleFactor: 1, mobile: false });
  await cdp('Page.navigate', { url });
  const debut = Date.now();
  for (;;) {
    let ok = false;
    try { ok = await evaluer(pret); } catch (e) { /* page en cours de chargement */ }
    if (ok) break;
    if (Date.now() - debut > delai) throw new Error(`${path.basename(fichier)} : la page n'est pas prête après ${delai / 1000} s\n  ${journal.join('\n  ')}`);
    await dormir(250);
  }
  await dormir(500);
  if (opt.diagnostic) console.log('    ' + await evaluer(`(function () { var c = window.__carte; if (!c) return 'pas de carte'; var k = c.getCanvas();
    return JSON.stringify({ fenetre: [innerWidth, innerHeight, outerWidth, outerHeight], canevas: [k.width, k.height, k.clientWidth, k.clientHeight], webgl2: !!k.getContext('webgl2'),
      couches: c.getStyle().layers.filter(function (l) { return /park|relief|earth|^water|-water/.test(l.id); }).map(function (l) { var o; try { o = c.getPaintProperty(l.id, l.type === 'fill' ? 'fill-opacity' : 'raster-opacity'); } catch (e) { o = '?'; } return l.id + ':' + l.type + ':' + JSON.stringify(o); }) }); })()`));
  const r = await cdp('Page.captureScreenshot', { format: 'png', clip: { x: 0, y: 0, width: largeur, height: hauteur, scale: 1 } });
  fs.writeFileSync(fichier, Buffer.from(r.result.data, 'base64'));
  if (journal.length) console.log('    ' + journal.slice(0, 3).join('\n    '));
}
const PRET_CARTE = "document.body.dataset.pret === '1' && document.fonts.status === 'loaded'";

// ---------- pages de capture ----------
const SYMBOLE = fs.readFileSync(path.join(RACINE, 'site/assets/marque/portolea-symbole.svg'), 'utf8').replace(/\n\s*/g, ' ');
// Attrape la carte MapLibre que le code du site crée, la cadre, puis signale body[data-pret] quand tout est dessiné.
const PILOTE = (cadrage) => `<script>(function () {
  var C = ${JSON.stringify(cadrage)}, lib;
  ['650 40px Commissioner', '600 24px Commissioner', '400 20px "Source Sans 3"', '600 20px "Source Sans 3"'].forEach(function (f) { document.fonts.load(f); });
  Object.defineProperty(window, 'maplibregl', { configurable: true, get: function () { return lib; }, set: function (v) {
    lib = v; var M = v.Map;
    v.Map = class extends M { constructor(o) { super(o); window.__carte = this; preparer(this); } };
  } });
  // Le relief du site (itineraire-page.js) : couleur de la mer selon la profondeur, ombrage des terres ; archives en parties (etl/relief.py).
  function relief(carte, sombre) {
    var base = location.origin + '/assets/carte/', archives = new pmtiles.Protocol(), index = {};
    // Hors des tuiles de l'archive : une mer profonde (−3 000 m en terrarium : R·256 + G − 32768) plutôt que le 0 m du site, pâle en image.
    var profond = new Promise(function (ok) {
      var cv = document.createElement('canvas'); cv.width = cv.height = 256;
      var ctx = cv.getContext('2d'); ctx.fillStyle = 'rgb(116, 72, 0)'; ctx.fillRect(0, 0, 256, 256);
      cv.toBlob(function (b) { b.arrayBuffer().then(ok); }, 'image/png');
    });
    archives.add(new pmtiles.PMTiles(base + 'relief-mer.pmtiles'));
    function partie(u) {
      var m = /^pmtiles:\\/\\/(.+\\/)(relief-[a-z]+)\\.pmtiles\\/(\\d+)\\/(\\d+)\\/(\\d+)$/.exec(u);
      if (!m) return Promise.resolve(u);
      index[m[2]] = index[m[2]] || archives.get(m[1] + m[2] + '.pmtiles').getMetadata().then(function (d) { return d.parties || []; }, function () { return []; });
      return index[m[2]].then(function (l) {
        var id = pmtiles.zxyToTileId(+m[3], +m[4], +m[5]), nom = m[2] + '.pmtiles', i;
        for (i = 0; i < l.length && id >= l[i][0]; i++) nom = l[i][1];
        return 'pmtiles://' + m[1] + nom + '/' + m[3] + '/' + m[4] + '/' + m[5];
      });
    }
    maplibregl.addProtocol('relief', function (r, abort) {
      var u = r.url.replace('relief://', 'pmtiles://');
      if (r.type === 'json') return archives.tile(Object.assign({}, r, { url: u }), abort).then(function (x) {
        x.data.tiles = x.data.tiles.map(function (t) { return t.replace('pmtiles://', 'relief://'); }); return x; });
      return partie(u).then(function (v) { return archives.tile(Object.assign({}, r, { url: v }), abort); }).then(function (x) {
        if (x && x.data && x.data.byteLength) return x;
        return profond.then(function (d) { return { data: d.slice(0) }; });
      });
    });
    var dem = function (jeu, max) { return { type: 'raster-dem', url: 'relief://' + base + 'relief-' + jeu + '.pmtiles', encoding: 'terrarium', tileSize: 256, maxzoom: max }; };
    carte.addSource('relief-mer', dem('mer', 8));  // l'ombrage des terres (relief-terre) n'a de tuiles qu'autour des escales : des rectangles en image, on s'en passe
    var ids = carte.getStyle().layers.map(function (l) { return l.id; });
    var terre = ids.filter(function (id) { return /(^|-)earth$/.test(id); })[0];
    carte.addLayer({ id: 'relief-mer', type: 'color-relief', source: 'relief-mer', paint: { 'color-relief-color': ['interpolate', ['linear'], ['elevation'],
      -5000, sombre ? '#041a33' : '#0a3d73', -2000, sombre ? '#07294d' : '#11589a', -600, sombre ? '#0b3d63' : '#1f7cb8', -150, sombre ? '#0f5577' : '#36a3cc',
      -30, sombre ? '#167083' : '#5cc6d6', -6, sombre ? '#1b7f8b' : '#8adbd8', 0, sombre ? '#22909a' : '#a8e7e0'] } }, terre);
    ids.filter(function (id) { return /(^|-)water/.test(id) && carte.getLayer(id).type === 'fill'; }).forEach(function (id) { carte.setPaintProperty(id, 'fill-opacity', 0.15); });
    // Les aires marines protégées du fond (Seaflower, Agoa…) teintent la mer en rectangles : effacées ; les parcs à terre avec elles.
    ids.filter(function (id) { return /(^|-)landuse_park$/.test(id); }).forEach(function (id) { carte.setPaintProperty(id, 'fill-opacity', 0); });
    // Les tuiles du bord de l'archive sont remplies de 0 m au-delà de ses bornes : un masque de mer profonde les couvre, sous les terres.
    var b = C.reliefBornes;
    carte.addSource('hors-relief', { type: 'geojson', data: { type: 'Feature', properties: {}, geometry: { type: 'Polygon', coordinates: [
      [[-180, -85], [180, -85], [180, 85], [-180, 85], [-180, -85]], [[b[0], b[1]], [b[0], b[3]], [b[2], b[3]], [b[2], b[1]], [b[0], b[1]]]] } } });
    carte.addLayer({ id: 'hors-relief', type: 'fill', source: 'hors-relief', paint: { 'fill-color': sombre ? '#06223f' : '#0e4a84' } }, terre);
  }
  function preparer(carte) {
    carte.once('load', function () {
      if (C.bounds) carte.fitBounds(C.bounds, { padding: C.padding, maxZoom: C.maxZoom || 12, duration: 0 });
      else if (C.center) carte.jumpTo({ center: C.center, zoom: C.zoom, padding: C.padding || 0 });
      // Relief seulement si tout le cadre tient dans sa couverture : au bord (Panama côté Pacifique), la ligne de coupure se verrait.
      var vue = carte.getBounds(), R = C.reliefBornes || [];
      var cadreCouvert = R.length === 4 && vue.getWest() >= R[0] - 0.3 && vue.getSouth() >= R[1] - 0.3 && vue.getEast() <= R[2] + 0.3 && vue.getNorth() <= R[3] + 0.3;
      // Et seulement jusqu'au zoom 9.5 : le modèle de terrain (zoom 8) devient une mosaïque au-delà ; la mer unie prend le relais.
      if (C.relief && cadreCouvert && carte.getZoom() <= 9.5 && carte.getCanvas().getContext('webgl2')) relief(carte, C.sombre);
      else if (C.mer) {  // hors de la couverture du relief : une mer franche plutôt que le fond pâle
        carte.getStyle().layers.forEach(function (l) {
          if (l.type === 'background') carte.setPaintProperty(l.id, 'background-color', C.mer);
          if (l.type === 'fill' && /(^|-)water/.test(l.id)) carte.setPaintProperty(l.id, 'fill-color', C.mer);
          // Globe cadré sur un bassin : la mer du fond mondial doublerait celle du bassin (plus foncée par rectangles) ; le fond uni suffit.
          if (C.plan && l.type === 'fill' && /^water/.test(l.id)) carte.setPaintProperty(l.id, 'fill-opacity', 0);
        });
      }
      if (C.points && carte.getSource('zones') && !carte.getLayer('points-portolea')) {
        carte.addLayer({ id: 'points-portolea', type: 'circle', source: 'zones', paint: { 'circle-radius': C.rayon || 3.5, 'circle-color': '#16BBD6',
          'circle-stroke-color': '#ffffff', 'circle-stroke-width': 1, 'circle-opacity': 0.95 } }, 'bassins');
      }
      var tours = 0;
      function verifier() {
        var ok = carte.isStyleLoaded() && carte.areTilesLoaded() && !carte.isMoving() && (!C.couche || carte.getLayer(C.couche));
        if (ok && ++tours >= 2) { document.body.dataset.pret = '1'; return; }
        if (!ok) tours = 0;
        setTimeout(function () { carte.once('idle', verifier); carte.triggerRepaint(); }, 400);
      }
      carte.once('idle', verifier);
    });
  }
})();</script>`;

const STYLE_COMMUN = (W, H) => `html, body { margin: 0; width: ${W}px; height: ${H}px; overflow: hidden; background: #000; }
body { font-family: var(--font-texte); color: #fff; }
.cadre { position: relative; width: ${W}px; height: ${H}px; overflow: hidden; }
.maplibregl-ctrl-top-right, .maplibregl-ctrl-bottom-right, .maplibregl-ctrl-bottom-left, .z-legende, .m-plan__attente, .m-plan__geste, .m-plan__affiche { display: none !important; }
.bandeau { position: absolute; left: 0; right: 0; bottom: 0; display: flex; align-items: center; gap: 24px; padding: 22px 36px 26px; background: rgba(5, 46, 94, 0.94); border-top: 3px solid #12B8D4; box-sizing: border-box; }
.bandeau__symbole { flex: none; width: 64px; height: 64px; }
.bandeau__texte { flex: 1; min-width: 0; }
.bandeau__zone { margin: 0; font-family: var(--font-display); font-weight: 650; font-size: 44px; line-height: 50px; letter-spacing: -0.01em; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.bandeau__compte { margin: 4px 0 0; font-size: 22px; line-height: 28px; color: #9FE3EF; font-weight: 500; }
.bandeau__droite { flex: none; text-align: right; }
.bandeau__site { margin: 0; font-family: var(--font-display); font-weight: 650; font-size: 30px; line-height: 36px; }
.bandeau__guide { margin: 4px 0 0; font-size: 17px; line-height: 22px; color: #D6EEF5; }
.sources { position: absolute; right: 10px; bottom: 6px; margin: 0; font-size: 11px; line-height: 14px; color: rgba(255, 255, 255, 0.6); }
.marque { position: absolute; top: 26px; left: 32px; display: flex; align-items: center; gap: 12px; filter: drop-shadow(0 2px 6px rgba(0, 0, 0, 0.6)); }
.marque svg { width: 52px; height: 52px; }
.marque span { font-family: var(--font-display); font-weight: 650; font-size: 38px; line-height: 44px; letter-spacing: -0.01em; }
.carre .bandeau { display: block; padding: 28px 40px 30px; }
.carre .bandeau__symbole { display: none; }
.carre .bandeau__zone { font-size: 52px; line-height: 58px; white-space: normal; }
.carre .bandeau__compte { font-size: 26px; line-height: 32px; }
.carre .bandeau__droite { display: flex; justify-content: space-between; align-items: baseline; gap: 16px; margin-top: 14px; text-align: left; }
.carre .bandeau__guide { margin: 0; font-size: 19px; }`;

// Le compte est celui des fiches de Portolea, et il le dit (« … listed ») : ce n'est pas un chiffre sur la zone (30/12/2026).
function bandeau({ lang, zone, mouillages, bouees, ports }) {
  const liste = [mouillages && compte(lang, mouillages, 'mouillages'), bouees && compte(lang, bouees, 'bouees'), ports && compte(lang, ports, 'ports')].filter(Boolean).join(' · ');
  return `<div class="bandeau"><div class="bandeau__symbole">${SYMBOLE}</div><div class="bandeau__texte"><p class="bandeau__zone">${esc(zone)}</p>
<p class="bandeau__compte">${esc(liste && gabarit(pluriel(lang, mouillages + bouees + ports, TX.repertories[lang]), { compte: liste }))}</p></div>
<div class="bandeau__droite"><p class="bandeau__site">portolea.com</p><p class="bandeau__guide">${esc(TX.guide[lang])}</p></div></div>
<p class="sources">© OpenStreetMap · Protomaps</p>`;
}
const entete = (lang, W, H, style) => `<!DOCTYPE html><html lang="${lang}"><head><meta charset="utf-8"><link rel="stylesheet" href="/assets/site.css">
<style>${STYLE_COMMUN(W, H)}\n${style}</style></head><body class="${W === H ? 'carre' : ''}">`;

// Carte d'une zone : la figure de sa page (zone.js) en plein cadre, cadrée sur ses escales au-dessus du bandeau.
function pageZone(z, d, lang, [W, H]) {
  const lo = d.points.map((p) => p.lo), la = d.points.map((p) => p.la);
  const bounds = [[Math.min(...lo), Math.min(...la)], [Math.max(...lo), Math.max(...la)]];
  const bas = W === H ? 230 : 150;
  const style = `.z-carte { position: absolute; inset: 0; margin: 0; }
.z-carte .l-carte__vue { position: absolute; inset: 0; aspect-ratio: auto; border: 0; border-radius: 0; }`;
  const relief = couvert(lo, la);
  return entete(lang, W, H, style) + `<div class="cadre">
<figure class="l-carte z-carte" data-zone-fond="${d.fond}" data-zone-polices="/assets/carte/polices/"><div class="l-carte__vue"></div>
<script type="application/json" data-points>${JSON.stringify(d.points)}</script><script type="application/json" data-icones>${d.icones}</script></figure>
${bandeau({ lang, zone: d.noms[lang], mouillages: d.mouillages, bouees: d.bouees, ports: d.ports })}</div>
${PILOTE({ bounds, padding: { top: 28, bottom: bas + 24, left: 40, right: 40 }, maxZoom: 11, couche: 'escales', relief, reliefBornes: RELIEF_BORNES, mer: MER, sombre: !!opt.sombre })}
<script src="/assets/site.js"></script><script src="/assets/carte.js"></script><script src="/assets/zone.js"></script></body></html>`;
}
// Globe du site (carte-zones.js) : le monde avec les points de Portolea, ou cadré sur un bassin.
function pagePlan(z, d, lang, [W, H]) {
  const langPlan = LANGUES_SITE.includes(lang) ? lang : 'en';
  const carre = W === H;
  const style = `.m-plan { position: absolute; inset: 0; border: 0; min-height: 0; }`;
  let cadrage, texte;
  if (z.type === 'monde') {
    const { slogan: s, devise } = slogan(lang);
    cadrage = { center: [-27, 26], zoom: carre ? 2.1 : 1.4, padding: { bottom: carre ? 275 : 160 }, points: true, rayon: carre ? 3.5 : 3 };
    texte = `<div class="marque">${SYMBOLE}<span>Portolea</span></div>
<div class="bandeau bandeau--monde"><div class="bandeau__texte"><p class="bandeau__zone">${esc(s)}</p><p class="bandeau__compte">${esc(devise)}</p></div>
<div class="bandeau__droite"><p class="bandeau__site">portolea.com</p><p class="bandeau__guide">${esc(TX.invitation[lang])}</p></div></div>
<p class="sources">© OpenStreetMap · Protomaps · NASA</p>`;
  } else {
    const bas = carre ? 230 : 150;
    const [lo, la] = [d.vue.map((v) => v[0]), d.vue.map((v) => v[1])];
    cadrage = { bounds: d.vue, padding: { top: 36, bottom: bas + 36, left: 36, right: 36 }, maxZoom: 3.9, points: true, rayon: 4.5, couche: 'zones-pays', plan: true,
      // Sous le zoom 4 le globe garde la photo NASA (carte-zones.js) : pas de relief ni de bord de couverture visibles.
      relief: false, reliefBornes: RELIEF_BORNES, mer: MER, sombre: !!opt.sombre };
    texte = bandeau({ lang, zone: d.noms[lang], mouillages: d.mouillages, bouees: d.bouees, ports: d.ports });
  }
  const monde = `.bandeau--monde .bandeau__zone { white-space: normal; font-size: ${carre ? 44 : 34}px; line-height: ${carre ? 52 : 42}px; }
.bandeau--monde .bandeau__compte { font-style: italic; }
.bandeau--monde .bandeau__guide { font-size: 18px; } .carre .bandeau--monde .bandeau__droite { flex-direction: column; align-items: flex-start; gap: 4px; }`;
  return entete(lang, W, H, style + monde) + `<div class="cadre">
${d.plan.attributs} role="region"><div class="m-plan__vue"></div>${d.plan.bassins[langPlan]}</div>
${texte}</div>
${PILOTE(cadrage)}
<script src="/assets/site.js"></script><script src="/assets/carte.js"></script><script src="/assets/carte-zones.js"></script></body></html>`;
}
function pageLogo(taille) {
  return `<!DOCTYPE html><html><head><meta charset="utf-8"><style>html,body{margin:0;width:${taille}px;height:${taille}px;background:#fff;overflow:hidden}
svg{position:absolute;left:14%;top:14%;width:72%;height:72%}</style></head><body>${SYMBOLE}</body></html>`;
}

// ---------- production ----------
const index = [];
const INDEX = path.join(SORTIE, 'index.json');
// L'index garde les entrées des images qu'on n'a pas refaites (relance partielle), tant que leur fichier existe ; écrit après chaque zone.
function ecrireIndex() {
  const existant = fs.existsSync(INDEX) ? JSON.parse(fs.readFileSync(INDEX, 'utf8')) : { images: [] };
  const refaites = new Set(index.map((i) => i.fichier));
  const images = existant.images.filter((i) => !refaites.has(i.fichier) && fs.existsSync(path.join(SORTIE, i.fichier))).concat(index).sort((a, b) => a.fichier.localeCompare(b.fichier));
  const nonCouvertes = CONF.non_couvertes.map((x) => ({ ...x, couverte: false, fichiers: images.filter((i) => i.zone === x.substitut).map((i) => i.fichier) }));
  fs.writeFileSync(INDEX, JSON.stringify({ _source: `Kit d'images de campagne généré par outils/visuels-zones/generer.mjs le ${AUJOURDHUI} depuis portolea.com. alt dans la langue de l'image ; lieux : compte lu sur la page du site ; non_couvertes : zones de groupes sans page sur le site, avec le visuel de remplacement.`,
    date: AUJOURDHUI, images, non_couvertes: nonCouvertes }, null, 1) + '\n');
  return { images, nonCouvertes };
}
const DEBUG = opt.debug ? path.join(os.tmpdir(), 'visuels-zones-pages') : null;
if (DEBUG) fs.mkdirSync(DEBUG, { recursive: true });
const servir = (nom, html) => { locales.set(nom, html); if (DEBUG) fs.writeFileSync(path.join(DEBUG, nom), html); return `${ORIGINE}/_local/${nom}`; };
const fichierDe = (...parts) => parts.join('-') + '.png';

for (const z of CONF.zones) {
  if (voulues && !voulues.has(z.cle)) continue;
  if (z.page && !(await existe(z.page))) { console.log(`${z.cle} : ${z.page} absente du site, ignorée`); continue; }
  let d;
  if (z.type === 'zone') d = await lireZone(z);
  else if (z.type === 'bassin') d = await lireBassin(z);
  else d = { plan: await lirePlan(), noms: {}, urls: Object.fromEntries(LANGUES_SITE.map((l) => [l, `/${l}/`])) };
  const compteTxt = z.type === 'monde' ? '' : ` : ${d.mouillages} mouillages, ${d.bouees} champs de bouées, ${d.ports} ports`;
  console.log(`${z.cle}${compteTxt}`);
  for (const lang of z.langues) {
    if (opt.langue && !opt.langue.split(',').includes(lang)) continue;
    if (z.type !== 'monde' && !d.noms[lang]) throw new Error(`${z.cle} : pas de nom en ${lang} (ajouter noms.${lang} dans zones.json)`);
    for (const [format, dims] of Object.entries(FORMATS)) {
      const fichier = fichierDe(z.cle, lang, format);
      if (!(opt.reprendre && fs.existsSync(path.join(SORTIE, fichier)))) {
        const html = z.type === 'zone' ? pageZone(z, d, lang, dims) : pagePlan(z, d, lang, dims);
        await capturer(servir(fichier + '.html', html), dims, path.join(SORTIE, fichier), PRET_CARTE);
      }
      const pageUrl = SITE + (d.urls[lang] || d.urls.en);
      let alt;
      if (z.type === 'monde') alt = gabarit(TX.alt_monde[lang], slogan(lang));
      else alt = gabarit(TX.alt_zone[lang], { zone: d.noms[lang], p: compte(lang, d.ports, 'ports'),
        m: [(d.mouillages || !d.bouees) && compte(lang, d.mouillages, 'mouillages'), d.bouees && compte(lang, d.bouees, 'bouees')].filter(Boolean).join(', ') })
        .replace(/\{?0 [^,:]+? (et|and|und|y|i|e|ve) /u, '').replace(/ (et|and|und|y|i|e|ve) 0 [^,:]+/u, '');
      index.push({ zone: z.cle, type: z.type, langue: lang, format, fichier, alt, page_url: pageUrl, nom: d.noms[lang] || 'Portolea',
        lieux: z.type === 'monde' ? null : { mouillages: d.mouillages, bouees: d.bouees, ports: d.ports, total: d.mouillages + d.bouees + d.ports }, date: AUJOURDHUI });
      console.log(`  ${fichier}`);
    }
  }
  ecrireIndex();
}

if (!opt['sans-site'] && !voulues) {
  for (const taille of [512, 1024]) {
    const fichier = fichierDe('logo', `${taille}x${taille}`);
    if (!(opt.reprendre && fs.existsSync(path.join(SORTIE, fichier)))) await capturer(servir(fichier + '.html', pageLogo(taille)), [taille, taille], path.join(SORTIE, fichier), "document.readyState === 'complete'");
    index.push({ zone: 'logo', type: 'logo', langue: null, format: `${taille}x${taille}`, fichier, alt: TX.alt_logo.en, alt_fr: TX.alt_logo.fr, page_url: SITE + '/en/', date: AUJOURDHUI });
    console.log(`  ${fichier}`);
  }
  // Captures d'écran du site en ligne : la page de la Martinique et sa première escale du palmarès, en anglais et en français.
  const zoneEn = '/en/martinique/';
  const htmlZone = await page(zoneEn);
  const ficheEn = bloc(htmlZone, /<ol class="z-top">.*?<a href="([^"]+)"/s);
  // Images paresseuses jamais chargées hors écran : on n'attend que celles de l'écran.
  const PRET_PAGE = "document.readyState === 'complete' && document.fonts.status !== 'loading' && [].every.call(document.images, function (i) { var r = i.getBoundingClientRect(); return i.complete || r.top > innerHeight || r.bottom < 0; })";
  for (const [type, chemin] of [['zone', zoneEn], ['fiche', ficheEn]]) {
    const urls = alternates(await page(chemin));
    for (const lang of ['en', 'fr']) {
      const fichier = fichierDe('capture', type, lang, '1280x800');
      if (!(opt.reprendre && fs.existsSync(path.join(SORTIE, fichier)))) await capturer(SITE + urls[lang], [1280, 800], path.join(SORTIE, fichier), PRET_PAGE);
      index.push({ zone: 'capture-' + type, type: 'capture', langue: lang, format: '1280x800', fichier, alt: TX.alt_capture[type][lang], page_url: SITE + urls[lang], date: AUJOURDHUI });
      console.log(`  ${fichier}`);
    }
  }
  ecrireIndex();
}

// ---------- planche contact ----------
const { images, nonCouvertes } = ecrireIndex();

const groupes = new Map();
for (const i of images) { if (!groupes.has(i.zone)) groupes.set(i.zone, []); groupes.get(i.zone).push(i); }
const planche = `<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><title>Visuels de campagne Portolea — planche contact</title>
<style>body{font-family:system-ui,sans-serif;margin:24px;background:#f4f6f8;color:#123}h1{font-size:22px}h2{font-size:18px;margin:32px 0 8px;border-bottom:1px solid #ccd}
.g{display:grid;grid-template-columns:repeat(auto-fill,minmax(380px,1fr));gap:16px}figure{margin:0;background:#fff;padding:8px;border-radius:8px;box-shadow:0 1px 3px rgba(0,0,0,.1)}
img{width:100%;height:auto;display:block;border:1px solid #dde}figcaption{font-size:12px;line-height:16px;margin-top:6px;color:#345}code{font-size:11px}ul{font-size:14px}</style></head><body>
<h1>Visuels de campagne Portolea — ${images.length} images, ${AUJOURDHUI}</h1>
<p>Fichiers dans <code>data/campagne/visuels-zones/</code>, index : <code>index.json</code>. Généré par <code>outils/visuels-zones/generer.mjs</code>.</p>
${[...groupes].map(([zone, liste]) => `<h2>${esc(zone)} — ${esc(liste[0].nom || '')}${liste[0].lieux ? ` · ${liste[0].lieux.mouillages} mouillages, ${liste[0].lieux.bouees || 0} champs de bouées, ${liste[0].lieux.ports} ports` : ''}</h2><div class="g">${liste.map((i) => `<figure><img src="${i.fichier}" alt="${esc(i.alt)}" loading="lazy"><figcaption><code>${i.fichier}</code><br>${esc(i.alt)}<br><a href="${i.page_url}">${i.page_url}</a></figcaption></figure>`).join('')}</div>`).join('\n')}
<h2>Zones de groupes sans page sur le site</h2><ul>${nonCouvertes.map((x) => `<li><strong>${esc(x.zone)}</strong> → visuel « ${esc(x.substitut)} »${x.note ? ' — ' + esc(x.note) : ''}</li>`).join('')}</ul>
</body></html>`;
fs.writeFileSync(path.join(SORTIE, 'planche.html'), planche);
console.log(`\n${images.length} images dans ${SORTIE}\nindex.json et planche.html écrits`);
fin(0);
