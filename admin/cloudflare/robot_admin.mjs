// Robot de vérification de l'admin en ligne, à lancer après chaque déploiement du Worker et chaque nuit :
//   node admin/cloudflare/robot_admin.mjs [https://admin.portolea.com] [dossier des captures]
// Chrome sans fenêtre ouvre l'admin avec le jeton de service Access « portolea-recette » (CF_ACCESS_CLIENT_ID et
// CF_ACCESS_CLIENT_SECRET, pris dans l'environnement ou dans .env.recette) ; le Worker le reconnaît (ROBOT_ID) et le laisse
// entrer sans mot de passe, en lecture seule (GET). Le robot ouvre chaque vue et une fiche avec ses sources, capture chaque
// écran, et échoue (code 1) sur une erreur de la page, une réponse /api/ en erreur ou une vue vide.
import { spawn } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const BASE = (process.argv[2] || "https://admin.portolea.com").replace(/\/$/, "");
const SORTIE = process.argv[3] || mkdtempSync(join(tmpdir(), "robot-admin-"));
const RACINE = new URL("../../", import.meta.url).pathname;
const CHROME = process.env.CHROME || "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const VUES = ["tableaux", "carte", "avis", "moderation", "sources", "membres", "publications", "campagnes", "sorties"];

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
      if (/\.(woff2?|ico)$/.test(chemin)) fonds.add(`${r.status} ${chemin}`); else erreurs.push(`${r.status} ${chemin}`);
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
    await evaluer(`document.getElementById('voir-${vue}').click()`);
    const ok = await attendre(`(() => { const v = document.getElementById('vue-${vue}'); return v && !v.hidden && v.innerText.trim().length > 40; })()`, 20000);
    await pause(1500); // les appels /api/ de la vue
    await capture(`vue-${vue}`);
    verifier(`vue ${vue}`, ok && erreurs.length === avant, erreurs.slice(avant).join(" ; ") || (ok ? "" : "vide"));
  }
  // une fiche avec ses sources (bloc « Sources de la fiche »)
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
  verifier(`fiche « ${fiche} » et ses sources`, sources && erreurs.length === avant, erreurs.slice(avant).join(" ; ") || `${nb} sources`);
} catch (err) {
  verifier("robot", false, err.message);
} finally {
  sock.close();
  chrome.kill();
}
if (fonds.size) console.log(`Note (sans effet sur l'admin) : ${[...fonds].join(", ")}`);
const rouges = resultats.filter((r) => !r[1]).length;
console.log(`${rouges ? "ROUGE" : "VERT"} : ${resultats.length - rouges}/${resultats.length} contrôles, captures dans ${SORTIE}`);
process.exitCode = rouges ? 1 : 0;
