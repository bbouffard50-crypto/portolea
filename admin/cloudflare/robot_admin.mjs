// Robot de vérification de l'admin en ligne, à lancer après chaque déploiement du Worker et chaque nuit :
//   node admin/cloudflare/robot_admin.mjs [https://admin.portolea.com] [dossier des captures]
// Chrome sans fenêtre ouvre l'admin avec le jeton de service Access « portolea-recette » (CF_ACCESS_CLIENT_ID et
// CF_ACCESS_CLIENT_SECRET, pris dans l'environnement ou dans .env.recette) ; le Worker le reconnaît (ROBOT_ID) et le laisse
// entrer sans mot de passe. Le robot ouvre chaque vue et une fiche avec ses sources, capture chaque écran ; puis il
// enregistre pour de vrai par les boutons de la page (note d'une fiche, sources : ajouter / ne plus suivre / suivre / retirer,
// texte d'une zone, « En bref » d'un mouillage) sur une branche d'essai copiée de main : le Worker y redirige toutes ses
// lectures et écritures GitHub (en-tête X-Portolea-Essai), main n'est jamais écrit. Le robot vérifie chaque fichier sur
// la branche, puis la supprime. Aussi par les boutons : une ligne des Tableaux, photos (mettre en premier, retirer, envoyer) et
// vidéo (ajouter, retirer), import Google Earth puis « Écarter ce tracé », un écart des avis (« Attendre »).
// Base des membres (Supabase, commune à dev et à la production) : seulement le compte de test « recette » (021, docs/RECETTE.md ;
// le Worker refuse tout autre membre au robot). Le robot crée son avis et un lieu proposé, puis dans l'admin : refuser l'avis,
// « Créer la fiche » (sur la branche), bloquer / débloquer le compte, le supprimer ; il efface ses contenus en membre (la clé de
// service ne peut pas). Pas de signalement : rien ne permet d'en effacer un. Clé de service : PORTOLEA_SUPABASE_SERVICE de .env.
// Échec (code 1) sur une erreur de la page, une réponse /api/ en erreur, une vue vide ou un
// enregistrement absent du fichier attendu. --lecture : sans les enregistrements. Jeton GitHub : gh auth token.
import { execFileSync, spawn } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const ARGS = process.argv.slice(2).filter((a) => !a.startsWith("--"));
const LECTURE = process.argv.includes("--lecture");
const BASE = (ARGS[0] || "https://admin.portolea.com").replace(/\/$/, "");
const SORTIE = ARGS[1] || mkdtempSync(join(tmpdir(), "robot-admin-"));
const DEPOT = "bbouffard50-crypto/portolea";
function gh(...a) { // le réseau coupe parfois (connection reset) : trois essais
  for (let i = 0; ; i++) {
    try { return execFileSync("gh", ["api", ...a], { maxBuffer: 64e6, stdio: ["ignore", "pipe", "pipe"] }).toString(); } catch (err) {
      if (i === 2 || !/reset|timeout|EOF|50[234]/i.test(String(err.stderr))) throw err;
      execFileSync("sleep", ["3"]);
    }
  }
}
const brut = (chemin, ref) => gh("-H", "Accept: application/vnd.github.raw+json", `repos/${DEPOT}/contents/${chemin}?ref=${ref}`);
const RACINE = new URL("../../", import.meta.url).pathname;
const CHROME = process.env.CHROME || "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const VUES = ["accueil", "tableaux", "carte", "avis", "moderation", "sources", "membres", "publications", "campagnes", "sorties", "annuaires", "concurrents", "retours", "veracite"];

function jeton() {
  const env = { ...process.env };
  for (const f of [join(RACINE, ".env.recette"), join(RACINE, "../../../.env.recette")]) { // worktree : le fichier du dépôt principal
    if (env.CF_ACCESS_CLIENT_ID || !existsSync(f)) continue;
    for (const l of readFileSync(f, "utf-8").split("\n")) {
      const m = l.match(/^\s*(?:export\s+)?(CF_ACCESS_CLIENT_(?:ID|SECRET))=["']?([^"'\s]+)/);
      if (m) env[m[1]] = m[2];
    }
  }
  return env.CF_ACCESS_CLIENT_ID ? { "CF-Access-Client-Id": env.CF_ACCESS_CLIENT_ID, "CF-Access-Client-Secret": env.CF_ACCESS_CLIENT_SECRET } : {};
}

function envProjet() { // .env du dépôt (le worktree lit celui du dépôt principal)
  const v = {};
  for (const f of [join(RACINE, ".env"), join(RACINE, "../../../.env")]) {
    if (v.PORTOLEA_SUPABASE_SERVICE || !existsSync(f)) continue;
    for (const l of readFileSync(f, "utf-8").split("\n")) { const m = l.match(/^\s*([A-Z_]+)=(.*)$/); if (m) v[m[1]] = m[2].trim(); }
  }
  return v;
}
const SB = envProjet();
async function sb(chemin, { methode = "GET", corps, cle = SB.PORTOLEA_SUPABASE_SERVICE, jeton: j, prefer } = {}) {
  const h = { apikey: cle, Authorization: `Bearer ${j || cle}`, "Content-Type": "application/json" };
  if (prefer) h.Prefer = prefer;
  const r = await fetch(SB.PORTOLEA_SUPABASE_URL.replace(/\/$/, "") + chemin, { method: methode, headers: h, body: corps === undefined ? undefined : JSON.stringify(corps) });
  const t = await r.text();
  if (!r.ok) throw Object.assign(new Error(`Supabase ${r.status} ${chemin.split("?")[0]} : ${t.slice(0, 200)}`), { status: r.status });
  return t ? JSON.parse(t) : null;
}

async function lancerChrome() {
  const p = spawn(CHROME, ["--headless=new", "--remote-debugging-port=0", `--user-data-dir=${mkdtempSync(join(tmpdir(), "chrome-"))}`,
    "--use-mock-keychain", "--window-size=1280,900", "about:blank"], { stdio: ["ignore", "ignore", "pipe"] });
  const ws = await new Promise((ok, ko) => {
    let t = "";
    p.stderr.on("data", (d) => { t += d; const m = t.match(/ws:\/\/\S+/); if (m) ok(m[0]); });
    p.on("exit", () => ko(new Error("Chrome s'est arrêté")));
  });
  const page = (await (await fetch(ws.replace("ws://", "http://").replace(/\/devtools\/browser.*/, "/json/list"))).json()).find((x) => x.type === "page");
  return { p, url: page.webSocketDebuggerUrl };
}

const { p: chrome, url } = await lancerChrome();
const sock = new WebSocket(url);
await new Promise((ok) => sock.addEventListener("open", ok));
let n = 0;
const attente = new Map(), erreurs = [], fonds = new Set();
const FONDS = /AJAXError|\.pbf|\.png|\.pmtiles|tiles?\b/i; // tuiles des fonds de carte (serveurs extérieurs) : signalées, pas bloquantes
sock.addEventListener("message", (e) => {
  const m = JSON.parse(e.data);
  if (m.id && attente.has(m.id)) { attente.get(m.id)(m); attente.delete(m.id); return; }
  if (m.method === "Runtime.exceptionThrown") erreurs.push(`exception : ${m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text}`);
  if (m.method === "Runtime.consoleAPICalled" && m.params.type === "error") {
    const t = m.params.args.map((a) => a.value ?? a.description).join(" ").split("\n")[0];
    if (FONDS.test(t)) fonds.add(t.replace(/.*(https?:\/\/[^/]+).*/, "$1")); else erreurs.push(`console : ${t}`);
  }
  if (m.method === "Network.responseReceived") {
    const r = m.params.response;
    if (r.url.startsWith(BASE) && r.status >= 400) {
      const chemin = r.url.slice(BASE.length);
      if (/\.(woff2?|ico)$/.test(chemin)) fonds.add(`${r.status} ${chemin}`);
      else { // le texte de l'erreur, quand la réponse est arrivée
        const i = erreurs.push(`${r.status} ${chemin}`) - 1;
        setTimeout(() => cdp("Network.getResponseBody", { requestId: m.params.requestId })
          .then((b) => { erreurs[i] += ` (${b.body.slice(0, 160)})`; }, () => {}), 1500);
      }
    }
  }
});
const cdp = (method, params = {}) => new Promise((ok, ko) => {
  const id = ++n;
  attente.set(id, (m) => (m.error ? ko(new Error(`${method} : ${m.error.message}`)) : ok(m.result)));
  sock.send(JSON.stringify({ id, method, params }));
});
const evaluer = async (expr) => {
  const r = await cdp("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true });
  if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text);
  return r.result.value;
};
const pause = (ms) => new Promise((ok) => setTimeout(ok, ms));
async function attendre(expr, ms = 30000) {
  for (const fin = Date.now() + ms; Date.now() < fin; await pause(300)) if (await evaluer(expr).catch(() => false)) return true;
  return false;
}
async function capture(nom) {
  const { data } = await cdp("Page.captureScreenshot", { format: "png" });
  writeFileSync(join(SORTIE, `${nom}.png`), Buffer.from(data, "base64"));
}

let BRANCHE = null;
const CSV_SOURCES = ["data/review/sources-reference.csv", "data/review/sources-reference-recherche.csv"];
async function message(id, ms = 30000) { // texte final d'un message de la page (ok ou erreur), après « Enregistrement… »
  let t = "";
  for (const fin = Date.now() + ms; Date.now() < fin; await pause(300)) {
    t = await evaluer(`(() => { const m = document.getElementById(${JSON.stringify(id)}); return m.className + '|' + m.textContent; })()`);
    if (/a-message--(ok|erreur)/.test(t) && !/…$/.test(t)) return t;
  }
  return t;
}
async function geste(nom, script, id, fichier, contient, attendu = true) {
  const avant = erreurs.length;
  await evaluer(`(() => { const m = document.getElementById(${JSON.stringify(id)}); m.textContent = ''; m.className = 'a-message'; })()`);
  await evaluer(script);
  const m = await message(id);
  const ok = /a-message--ok/.test(m) && erreurs.length === avant;
  let dansFichier = null;
  if (fichier) dansFichier = brut(fichier, BRANCHE).includes(contient);
  verifier(nom, ok && (fichier ? dansFichier === attendu : true),
    [m.split("|")[1], erreurs.slice(avant).join(" ; "), fichier && dansFichier !== attendu ? `${fichier} ${attendu ? "sans" : "avec encore"} « ${contient} »` : ""].filter(Boolean).join(" ; "));
}

/** Branche d'essai du robot : créée avant la première fiche ouverte, car la fiche lit ses médias par /api/media (POST),
    que le Worker n'accorde au robot que sur cette branche. */
async function ouvrirBranche() {
  const main = JSON.parse(gh(`repos/${DEPOT}/git/ref/heads/main`)).object.sha;
  BRANCHE = `essai-robot-${Date.now()}`;
  gh("-X", "POST", `repos/${DEPOT}/git/refs`, "-f", `ref=refs/heads/${BRANCHE}`, "-f", `sha=${main}`);
  await cdp("Network.setExtraHTTPHeaders", { headers: { ...jeton(), "X-Portolea-Essai": BRANCHE } });
  await cdp("Page.navigate", { url: `${BASE}/` });
  await attendre("typeof E !== 'undefined' && E !== null && E.lieux.length > 0", 60000);
  erreurs.length = 0;
}

async function enregistrements() {
  const sourcesAvant = CSV_SOURCES.map((c) => brut(c, BRANCHE));
  await evaluer("window.confirm = () => true; document.getElementById('voir-carte').click()");
  const marque = `[robot ${BRANCHE}]`, url = `https://essai-robot.example/${BRANCHE}`;
  const k = await evaluer(`(async () => { const x = E.lieux.find(l => l.pub === 'publie' && l.type === 'port_marina'); await ouvrirLieu(parCle[x.k], true); return x.k; })()`);
  await geste("fiche : note interne enregistrée", `$('l-note').value += ' ${marque}'; $('form-lieu').requestSubmit($('form-lieu').querySelector('[type=submit]'))`, "l-message",
    "data/admin/corrections.json", marque);
  await evaluer(`(async () => { await ouvrirLieu(parCle[${JSON.stringify(k)}], false); })()`);
  await attendre("document.querySelectorAll('#l-sources-liste .a-sources-lieu__ligne').length > 0", 20000);
  const bouton = (action) => `document.querySelector('[data-action="${action}"][data-url="${url}"]').click()`;
  await geste("sources : ajouter", `$('l-source-url').value = '${url}'; $('l-source-genre').value = 'port'; $('l-source-ajouter').click()`,
    "l-sources-message", CSV_SOURCES[0], url);
  await geste("sources : ne plus suivre", bouton("ne_plus_suivre"), "l-sources-message", CSV_SOURCES[0], `${url},recherche,ecarte`);
  await geste("sources : suivre de nouveau", bouton("suivre"), "l-sources-message", CSV_SOURCES[0], `${url},recherche,valide`);
  await geste("sources : retirer", bouton("retirer"), "l-sources-message", CSV_SOURCES[1], url, false);
  verifier("sources : fichiers revenus à l'identique", CSV_SOURCES.every((c, i) => brut(c, BRANCHE) === sourcesAvant[i]));
  await capture("fiche-enregistree");
  await evaluer("document.getElementById('onglet-zones').click()");
  await evaluer(`(() => { const z = E.zones.find(z => z.niveau !== 'pays'); ouvrirZone(zones[z.k]); })()`);
  await geste("zone : texte enregistré", `$('z-texte').value += '\\n\\n${marque}'; $('form-zone').requestSubmit($('form-zone').querySelector('[type=submit]'))`, "z-message",
    "data/admin/corrections.json", marque);
  // « Infos pratiques » d'un mouillage (section de la fiche) : une remarque ajoutée dans le premier champ de texte libre
  const champ = await evaluer(`(async () => {
    const x = E.lieux.find(l => l.pub === 'publie' && l.type === 'mouillage');
    await ouvrirBref(x.k);
    for (let i = 0; i < 60 && !document.querySelector('#db-corps article'); i++) await new Promise(r => setTimeout(r, 300));
    const c = [...document.querySelectorAll('#db-corps textarea[data-c], #db-corps input[type=text][data-c]')][0];
    if (!c) return null;
    c.value = (c.value ? c.value + ' ' : '') + ${JSON.stringify(marque)};
    return c.dataset.c; })()`);
  if (!champ) verifier("En bref : champ de texte trouvé", false);
  else await geste(`En bref : champ « ${champ} » enregistré`, "document.getElementById('db-enregistrer').click()", "db-message",
    champ.startsWith("desc_") ? "data/review/descriptions.csv" : "data/review/attributs-mouillages.csv", marque);
  await capture("en-bref-enregistre");
  await autresEnregistrements(marque);
  const surMain = ["data/admin/corrections.json", "data/admin/arbitrages.json", "site/contenu/photos-escales.json", "site/contenu/videos-escales.json", "data/review/attributs-mouillages.csv", "data/review/descriptions.csv", ...CSV_SOURCES].filter((c) => { try { return brut(c, "main").includes(BRANCHE); } catch { return false; } });
  verifier("main n'a pas été touché", !surMain.length, surMain.join(", "));
}

const json = (chemin, ref = BRANCHE) => JSON.parse(brut(chemin, ref));
const clique = (selecteur, texte) => `(() => { const b = [...document.querySelectorAll(${JSON.stringify(selecteur)})]
  .find(x => !x.disabled && x.offsetParent !== null && ${texte ? `x.textContent.trim() === ${JSON.stringify(texte)}` : "true"});
  if (!b) throw new Error('bouton introuvable : ${(texte || selecteur).replace(/'/g, " ")}'); b.click(); })()`;

async function autresEnregistrements(marque) {
  // Tableaux : la description d'une ligne, puis « Enregistrer les modifications »
  await evaluer("document.getElementById('voir-tableaux').click()");
  await attendre("document.querySelector('#t-corps tr[data-genre=lieu] textarea[data-c=description]')", 30000);
  const kT = await evaluer("document.querySelector('#t-corps tr[data-genre=lieu]').dataset.k");
  await geste("Tableaux : ligne enregistrée", `(() => { const t = document.querySelector('#t-corps tr[data-genre=lieu] textarea[data-c=description]');
    t.value = (t.value ? t.value + ' ' : '') + ${JSON.stringify(marque)}; t.dispatchEvent(new Event('input', { bubbles: true }));
    document.getElementById('t-enregistrer').click(); })()`, "t-etat", "data/admin/corrections.json", marque);
  await capture("tableaux-enregistre");

  // Photos et vidéos d'une fiche qui a au moins deux photos
  const kP = await evaluer(`(async () => { await tableauPret(); const x = E.lieux.find(l => l.pub === 'publie' && medias(l.k).photos.length >= 2 && medias(l.k).videos.length < 3);
    ouvrirMedias(x.k); return x.k; })()`); // la fiche s'ouvre dans « Fiches », section Photos et vidéos
  await attendre("document.querySelector('#dm-photos [data-premiere]')", 20000);
  await pause(2000); // la fiche relit les galeries du moment (api/media lire)
  const PH = "site/contenu/photos-escales.json", VI = "site/contenu/videos-escales.json";
  const seconde = await evaluer("document.querySelector('#dm-photos [data-premiere]').dataset.premiere");
  await geste("photos : mettre en premier", clique("#dm-photos [data-premiere]"), "dm-message");
  verifier("photos : ordre dans photos-escales.json", json(PH)[kP][0].id === seconde);
  await geste("photos : retirer", `(() => { const b = [...document.querySelectorAll('#dm-photos li')][1].querySelector('.a-lien--danger'); b.click(); b.click(); })()`, "dm-message");
  const apres = json(PH)[kP].map((p) => p.id), avantP = json(PH, "main")[kP].map((p) => p.id);
  verifier("photos : retirée de photos-escales.json", apres.length === avantP.length - 1, `${avantP.length} → ${apres.length}`);
  const attente = () => { try { return JSON.parse(gh(`repos/${DEPOT}/contents/data/admin/photos-attente?ref=${BRANCHE}`)).length; } catch { return 0; } };
  const nAttente = attente();
  await geste("photos : envoyer une photo", `(async () => {
    const c = Object.assign(document.createElement('canvas'), { width: 1200, height: 800 }), g = c.getContext('2d');
    g.fillStyle = '#1d6fa5'; g.fillRect(0, 0, 1200, 800); g.fillStyle = '#fff'; g.font = '60px sans-serif'; g.fillText(${JSON.stringify(marque)}, 60, 420);
    const b = await new Promise(ok => c.toBlob(ok, 'image/jpeg', 0.9)), d = new DataTransfer();
    d.items.add(new File([b], 'robot.jpg', { type: 'image/jpeg' }));
    document.getElementById('dm-fichiers').files = d.files; document.getElementById('dm-auteur').value = 'Robot Portolea';
    document.getElementById('dm-envoyer').click(); })()`, "dm-message");
  verifier("photos : déposée dans photos-attente (branche)", attente() === nAttente + 2, `${nAttente} → ${attente()} fichiers`);
  const autre = Object.entries(json(VI)).find(([k, v]) => k !== kP && v.length && !(json(VI)[kP] || []).some((x) => x.id === v[0].id));
  const vid = autre[1][0].id;
  await geste("vidéo : ajouter (YouTube vérifié)", `document.getElementById('dm-lien').value = 'https://www.youtube.com/watch?v=${vid}'; document.getElementById('dm-video').click()`,
    "dm-message", VI, vid);
  await geste("vidéo : retirer", `(() => { const li = [...document.querySelectorAll('#dm-videos li')].find(l => l.innerHTML.includes('${vid}'));
    const b = li.querySelector('.a-lien--danger'); b.click(); b.click(); })()`, "dm-message");
  verifier("vidéo : retirée de videos-escales.json", !(json(VI)[kP] || []).some((x) => x.id === vid));
  await capture("photos-videos");

  // Import Google Earth : un repère en plein Atlantique, sans lieu → « À rattacher », puis « Écarter ce tracé »
  const nomTrace = `Robot ${BRANCHE}`;
  const kml = `<?xml version="1.0" encoding="UTF-8"?><kml xmlns="http://www.opengis.net/kml/2.2"><Document><Placemark><name>${nomTrace}</name>`
    + `<Point><coordinates>-75.${String(Date.now()).slice(-5)},14.2,0</coordinates></Point></Placemark></Document></kml>`;
  await evaluer(clique("#importer"));
  await evaluer(`(() => { const d = new DataTransfer(); d.items.add(new File([${JSON.stringify(kml)}], 'robot.kml', { type: 'application/vnd.google-earth.kml+xml' }));
    const i = document.getElementById('di-fichier'); i.files = d.files; i.dispatchEvent(new Event('change')); })()`);
  const apercu = await attendre("!document.getElementById('di-appliquer').disabled", 30000);
  verifier("import Google Earth : aperçu", apercu, await evaluer("document.getElementById('di-message').textContent + ' ' + document.getElementById('di-apercu').textContent.slice(0, 200)"));
  await geste("import Google Earth : appliqué", "document.getElementById('di-appliquer').click()", "di-message", "data/admin/corrections.json", nomTrace);
  await evaluer("document.getElementById('d-import').close()");
  const idTrace = await evaluer(`(E.a_rattacher || []).find(t => t.nom === ${JSON.stringify(nomTrace)})?.id || ''`);
  await evaluer(`(() => { const t = E.a_rattacher.find(t => t.nom === ${JSON.stringify(nomTrace)}); voirTrace(t); })()`);
  await attendre(`[...document.querySelectorAll('#liste-traces li')].some(l => l.textContent.includes(${JSON.stringify(nomTrace)}))`, 10000);
  await capture("a-rattacher");
  await evaluer(`(() => { const li = [...document.querySelectorAll('#liste-traces li')].find(l => l.textContent.includes(${JSON.stringify(nomTrace)}));
    const b = [...li.querySelectorAll('button')].find(x => x.textContent === 'Écarter ce tracé'); b.click(); b.click(); })()`);
  const ecarte = await attendre(`!(E.a_rattacher || []).some(t => t.nom === ${JSON.stringify(nomTrace)})`, 30000);
  const corr = brut("data/admin/corrections.json", BRANCHE);
  verifier("tracé : écarté", ecarte && idTrace && corr.includes(idTrace) && !corr.includes(nomTrace), idTrace ? "" : "tracé absent de « À rattacher »");

  // Avis qui contredisent une fiche (écarts, en bas de « À traiter ») : « Plus tard » sur le premier (arbitrages.json)
  await evaluer("document.getElementById('voir-moderation').click()");
  await attendre("document.querySelectorAll('#m-liste > li').length > 0 && document.getElementById('m-message').textContent !== 'Chargement…'", 30000);
  await pause(3000);
  const nEcarts = await evaluer("document.querySelectorAll('#av-ecarts-liste > li').length");
  if (!nEcarts) verifier("écarts des avis : aucun à arbitrer en ligne (rien à cliquer)", true);
  else {
    const kE = await evaluer(`(() => { const a = document.querySelector('#av-ecarts-liste > li a'); return a ? a.textContent : ''; })()`);
    await geste("écarts des avis : « Plus tard »", `(() => { const b = [...document.querySelectorAll('#av-ecarts-liste > li')[0].querySelectorAll('button')]
      .find(x => /^(Plus tard|Vu)/.test(x.textContent)); b.click(); })()`, "m-message");
    const arb = (ref) => { try { return brut("data/admin/arbitrages.json", ref); } catch { return ""; } };
    verifier("écarts des avis : arbitrages.json changé", arb(BRANCHE) !== arb("main"), kE);
  }
  if (SB.PORTOLEA_SUPABASE_SERVICE) await compteRecette(marque);
  else verifier("compte « recette » : clé de service absente de .env", false);
}

// ---- Base des membres : le compte de test « recette » seulement ----
async function compteRecette(marque) {
  const { RECETTE: EMAIL } = await import("./supabase.js");
  const crees = { avis: null, suggestions: null };
  let id = null, cree = false, session = null;
  const effacer = async () => { // en membre (avis_supprimer, suggestions_supprimer de 004) ; un lieu proposé accepté repasse d'abord en refusé
    if (crees.suggestions) await sb(`/rest/v1/suggestions?id=eq.${crees.suggestions}`, { methode: "PATCH", corps: { statut: "refuse", motif_refus: "essai du robot" } });
    for (const t of Object.keys(crees)) {
      if (!crees[t]) continue;
      const r = await sb(`/rest/v1/${t}?id=eq.${crees[t]}`, { methode: "DELETE", cle: SB.PORTOLEA_SUPABASE_CLE, jeton: session.access_token, prefer: "return=representation" });
      if (r.length !== 1) throw new Error(`${t} ${crees[t]} non effacé`);
      crees[t] = null;
    }
  };
  try {
    try {
      id = (await sb("/auth/v1/admin/users", { methode: "POST", corps: { email: EMAIL, email_confirm: true } })).id; cree = true;
    } catch (err) {
      if (err.status !== 422) throw err;
      for (let p = 1; !id; p++) {
        const u = (await sb(`/auth/v1/admin/users?page=${p}&per_page=1000`)).users;
        id = (u.find((x) => (x.email || "").toLowerCase() === EMAIL.toLowerCase()) || {}).id;
        if (u.length < 1000 && !id) throw new Error("compte « recette » introuvable");
      }
    }
    const lien = await sb("/auth/v1/admin/generate_link", { methode: "POST", corps: { type: "magiclink", email: EMAIL } });
    session = await sb("/auth/v1/verify", { methode: "POST", cle: SB.PORTOLEA_SUPABASE_CLE,
      corps: { type: "magiclink", token_hash: lien.hashed_token || lien.properties.hashed_token } });
    let [profil] = await sb(`/rest/v1/profils?select=pseudo&id=eq.${id}`);
    if (!profil) { // comme l'inscription du site (compte.js) : le membre crée son profil, la clé de service n'en a pas le droit
      [profil] = await sb("/rest/v1/profils", { methode: "POST", cle: SB.PORTOLEA_SUPABASE_CLE, jeton: session.access_token, prefer: "return=representation",
        corps: { id, pseudo: `robot-${String(Date.now()).slice(-8)}`, langue: "fr", alertes_email: false, cgu_version: "robot" } });
    }
    const { pseudo } = profil;
    const commeMembre = (table, corps) => sb(`/rest/v1/${table}`, { methode: "POST", cle: SB.PORTOLEA_SUPABASE_CLE, jeton: session.access_token,
      prefer: "return=representation", corps }).then(([x]) => { crees[table] = x.id; return x; });
    const lieu = await evaluer("E.lieux.find(l => l.pub === 'publie' && l.type === 'mouillage').k");
    const mois = new Date().toISOString().slice(0, 8) + "01";
    await commeMembre("avis", { ext_key: lieu, note: 3, texte: `[recette] ${marque}`, langue: "fr", visite: mois });
    await commeMembre("suggestions", { genre: "ajout", type_lieu: "mouillage", nom: `Robot ${BRANCHE.slice(-6)}`, lat: 14.4405, lon: -60.8601,
      texte: `[recette] ${marque}`, contenu: {} });

    // À valider : refuser l'avis, « Créer la fiche » du lieu proposé
    await evaluer("document.getElementById('voir-moderation').click()"); // l'écran se recharge à chaque ouverture
    const carteDe = (genre) => `[...document.querySelectorAll('#vue-moderation li.a-carte')].find(c => !c.classList.contains('a-carte--fait')
      && c.textContent.includes(${JSON.stringify(marque)}) && c.querySelector('.a-carte__genre').textContent.toLowerCase().startsWith('${genre}'))`;
    const vu = await attendre(`[...document.querySelectorAll('#vue-moderation li.a-carte')].filter(c => c.textContent.includes(${JSON.stringify(marque)})).length >= 2`, 30000);
    verifier("À valider : avis et lieu proposé du compte « recette » affichés", vu);
    await capture("a-valider-recette");
    await geste("À valider : refuser l'avis", `(() => { const c = ${carteDe("avis")}; const m = c.querySelector('select[aria-label="Motif du refus"]');
      m.value = m.options[1].value; [...c.querySelectorAll('button')].find(b => b.textContent === 'Refuser').click(); })()`, "m-message");
    verifier("avis refusé dans la base", (await sb(`/rest/v1/avis?select=statut&id=eq.${crees.avis}`))[0].statut === "refuse");
    const creer = `[...document.querySelectorAll('#vue-moderation li.a-carte')].filter(c => c.textContent.includes(${JSON.stringify(marque)}))
      .flatMap(c => [...c.querySelectorAll('button')]).find(b => b.textContent === 'Créer la fiche' && !b.disabled)`;
    await attendre(creer, 30000); // la file se redessine après la décision sur l'avis
    await geste("À valider : « Créer la fiche » du lieu proposé", `${creer}.click()`, "m-message", "data/admin/corrections.json", `Robot ${BRANCHE.slice(-6)}`);
    const [sug] = await sb(`/rest/v1/suggestions?select=statut,place_ext_key&id=eq.${crees.suggestions}`);
    verifier("lieu proposé accepté dans la base, relié à la fiche créée", sug.statut === "publie" && Boolean(sug.place_ext_key), JSON.stringify(sug));

    // Membres : bloquer, débloquer, supprimer (seulement si le robot a créé le compte : l'agent de recette peut s'en servir)
    await evaluer("window.prompt = () => " + JSON.stringify(pseudo));
    await evaluer("document.getElementById('voir-membres').click()");
    const ligne = `[...document.querySelectorAll('#vue-membres tr')].find(t => t.textContent.includes(${JSON.stringify(EMAIL)}))`;
    verifier("Membres : compte « recette » affiché", await attendre(ligne, 30000));
    const membre = async (nom, bouton, attendu) => {
      // la liste se recharge juste après et peut effacer le message : chaque texte affiché est noté au passage
      await evaluer(`(() => { const u = document.getElementById('u-message'); u.textContent = ''; window.vus = [];
        new MutationObserver(() => window.vus.push(u.textContent)).observe(u, { childList: true, characterData: true, subtree: true }); })()`);
      const bt = `[...(${ligne})?.querySelectorAll('button') || []].find(b => b.textContent === '${bouton}')`;
      await attendre(bt, 30000); // la liste rechargée après le geste précédent
      await evaluer(`${bt}.click()`);
      await attendre("window.vus.some(t => !['', '…'].includes(t))", 30000);
      const m = await evaluer("window.vus.filter(t => !['', '…'].includes(t)).join(' / ')");
      verifier(nom, m.includes(attendu), m);
      await attendre(`${ligne} || ${JSON.stringify(bouton)} === 'Supprimer'`, 30000);
    };
    await membre("Membres : bloquer", "Bloquer", "est bloqué");
    const bloque = (await sb(`/auth/v1/admin/users/${id}`)).banned_until;
    verifier("compte bloqué dans la base", Boolean(bloque) && Date.parse(bloque) > Date.now(), String(bloque));
    await membre("Membres : débloquer", "Débloquer", "est débloqué");
    const libre = (await sb(`/auth/v1/admin/users/${id}`)).banned_until;
    verifier("compte débloqué dans la base", !libre || Date.parse(libre) <= Date.now(), String(libre));
    await capture("membres-recette");
    await effacer();
    verifier("contenus d'essai effacés de la base", true);
    if (cree) {
      await membre("Membres : supprimer", "Supprimer", "supprimé");
      const parti = await sb(`/auth/v1/admin/users/${id}`).then(() => false, (err) => err.status === 404);
      verifier("compte supprimé de la base", parti);
      if (parti) id = null;
    } else verifier("Membres : supprimer (non essayé : le compte « recette » existait déjà, l'agent de recette s'en sert peut-être)", true);
  } finally {
    if (session && Object.values(crees).some(Boolean)) await effacer().catch((err) => console.log(`ÉCHEC : effacer à la main ${JSON.stringify(crees)} (${err.message})`));
    if (id && cree) await sb(`/auth/v1/admin/users/${id}`, { methode: "DELETE" }).catch(() => console.log("ÉCHEC : supprimer le compte « recette » à la main"));
    else if (id) await sb(`/auth/v1/admin/users/${id}`, { methode: "PUT", corps: { ban_duration: "none" } }).catch(() => {});
  }
}

const resultats = [];
const verifier = (nom, ok, detail = "") => { resultats.push([nom, ok, detail]); console.log(`${ok ? "OK    " : "ÉCHEC "} ${nom}${detail ? ` : ${detail}` : ""}`); };
try {
  mkdirSync(SORTIE, { recursive: true });
  await Promise.all([cdp("Runtime.enable"), cdp("Network.enable"), cdp("Page.enable")]);
  await cdp("Network.setExtraHTTPHeaders", { headers: jeton() });
  await cdp("Page.navigate", { url: `${BASE}/` });
  const entre = await attendre("typeof E !== 'undefined' && E !== null && E.lieux.length > 0", 60000);
  const titre = await evaluer("document.title + ' | ' + (document.querySelector('h1,h2')?.textContent || '')").catch(() => "");
  verifier("entrée dans l'admin (sans mot de passe) et fiches chargées", entre && !erreurs.length,
    entre ? erreurs.join(" ; ") : `page : ${titre.slice(0, 120)}`);
  erreurs.length = 0;
  if (!entre) throw new Error("arrêt : l'admin ne s'est pas ouverte");
  for (const vue of VUES) {
    const avant = erreurs.length;
    await evaluer(`document.querySelector('[data-vue="${vue}"]').click()`);
    const ok = await attendre(`(() => { const v = document.getElementById('vue-${vue}'); return v && !v.hidden && v.innerText.trim().length > 40; })()`, 20000);
    await pause(1500); // les appels /api/ de la vue
    await capture(`vue-${vue}`);
    verifier(`vue ${vue}`, ok && erreurs.length === avant, erreurs.slice(avant).join(" ; ") || (ok ? "" : "vide"));
  }
  // une fiche avec ses sources (bloc « Sources de la fiche »)
  if (!LECTURE) await ouvrirBranche();
  await evaluer("document.getElementById('voir-carte').click()");
  const avant = erreurs.length;
  const fiche = await evaluer(`(async () => {
    const x = E.lieux.find(l => l.pub === 'publie' && l.type === 'port_marina') || E.lieux[0];
    await ouvrirLieu(parCle[x.k], true);
    return x.nom; })()`);
  const sources = await attendre("document.querySelectorAll('#l-sources-liste .a-sources-lieu__ligne').length > 0", 20000);
  await evaluer("document.getElementById('l-sources').scrollIntoView()");
  await capture("fiche-sources");
  const nb = await evaluer("document.querySelectorAll('#l-sources-liste .a-sources-lieu__ligne').length");
  const nouvelles = erreurs.slice(avant).filter((e) => !(LECTURE && /403 \/api\/media/.test(e))); // en lecture seule, les médias ne sont pas lus
  verifier(`fiche « ${fiche} » et ses sources`, sources && !nouvelles.length, nouvelles.join(" ; ") || `${nb} sources`);
  if (!LECTURE) await enregistrements();
} catch (err) {
  verifier("robot", false, err.message);
} finally {
  if (BRANCHE) { try { gh("-X", "DELETE", `repos/${DEPOT}/git/refs/heads/${BRANCHE}`); console.log(`Branche ${BRANCHE} supprimée.`); } catch { console.log(`ÉCHEC : supprimer la branche ${BRANCHE} à la main`); } }
  sock.close();
  chrome.kill();
}
if (fonds.size) console.log(`Note (sans effet sur l'admin) : ${[...fonds].join(", ")}`);
const rouges = resultats.filter((r) => !r[1]).length;
console.log(`${rouges ? "ROUGE" : "VERT"} : ${resultats.length - rouges}/${resultats.length} contrôles, captures dans ${SORTIE}`);
// Chrome sans fenêtre ignore parfois l'arrêt (18/12 : le robot attendait encore dix minutes après son résultat)
chrome.kill("SIGKILL");
process.exit(rouges ? 1 : 0);
