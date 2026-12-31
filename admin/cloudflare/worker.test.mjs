// Tests de l'admin sur Cloudflare (D096) : node --test admin/cloudflare/worker.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";

const ICI = new URL(".", import.meta.url).pathname;
if (!existsSync(`${ICI}genere/instantane.json`)) execFileSync("python3", [`${ICI}instantane.py`]); // copier.sh le fait au déploiement
const { default: worker, verifierAccess, signerSession, sessionValide, motJuste } = await import("./worker.js");
const supabase = await import("./supabase.js");
const evaluation = await import("./evaluation.js");
const INSTANTANE = JSON.parse(readFileSync(`${ICI}genere/instantane.json`, "utf-8"));

const EQUIPE = "equipe-test";
const AUD = "aud-test";
const SUPA = "https://supa.test";
const enc = new TextEncoder();
const b64url = (o) => Buffer.from(typeof o === "string" ? o : new Uint8Array(o)).toString("base64url");
const hex = (buf) => Buffer.from(buf).toString("hex");

const paire = await crypto.subtle.generateKey({ name: "RSASSA-PKCS1-v1_5", modulusLength: 2048, publicExponent: new Uint8Array([1, 0, 1]), hash: "SHA-256" }, true, ["sign", "verify"]);
const jwk = { ...(await crypto.subtle.exportKey("jwk", paire.publicKey)), kid: "k1" };
let SUPABASE = {}, APPELS = []; // « MÉTHODE chemin » → réponse ; appels reçus [méthode, chemin, corps]
globalThis.fetch = async (url, options = {}) => {
  url = String(url);
  if (url.startsWith(SUPA)) {
    const chemin = url.slice(SUPA.length), methode = options.method || "GET";
    assert.equal(options.headers.apikey, "service-test");
    APPELS.push([methode, chemin, options.body === undefined ? null : JSON.parse(options.body)]);
    const r = SUPABASE[`${methode} ${chemin}`];
    return r === undefined ? new Response(JSON.stringify({ message: "absent" }), { status: 404 }) : new Response(JSON.stringify(r));
  }
  assert.equal(url, `https://${EQUIPE}.cloudflareaccess.com/cdn-cgi/access/certs`);
  return new Response(JSON.stringify({ keys: [jwk] }));
};

async function jeton(charge, kid = "k1", cle = paire.privateKey) {
  const t = `${b64url(JSON.stringify({ alg: "RS256", kid }))}.${b64url(JSON.stringify(charge))}`;
  return `${t}.${b64url(await crypto.subtle.sign("RSASSA-PKCS1-v1_5", cle, enc.encode(t)))}`;
}
const bonneCharge = (x = {}) => ({ aud: [AUD], iss: `https://${EQUIPE}.cloudflareaccess.com`, exp: Date.now() / 1000 + 600, email: "Marin@exemple.org", ...x });

// Mot de passe et empreinte calculés par le Python de l'admin (admin/serveur.py, empreinte())
const SEL = "00112233445566778899aabbccddeeff";
const MOT = "mot de passe long";
const EMPREINTE = execFileSync("python3", ["-c",
  `import hashlib;print(hashlib.pbkdf2_hmac("sha256", ${JSON.stringify(MOT)}.encode(), bytes.fromhex("${SEL}"), 300_000).hex())`]).toString().trim();
const env = {
  ACCESS_AUD: AUD, ACCESS_EQUIPE: EQUIPE, ADMIN_COURRIEL: "marin@exemple.org", ADMIN_IDENTIFIANT: "capitaine", ADMIN_SEL: SEL,
  ADMIN_EMPREINTE_H: hex(await crypto.subtle.digest("SHA-256", enc.encode(EMPREINTE))), CLE_SESSION: "cle-de-session-de-test",
  SUPABASE_URL: SUPA + "/", SUPABASE_SERVICE: "service-test",
  ASSETS: { fetch: async (r) => { const p = new URL(r.url).pathname; return p === "/connexion.html" ? new Response('<html lang="fr"><body>connexion</body></html>') : p === "/index.html" ? new Response("ADMIN") : p === "/tokens.css" ? new Response(":root{}", { headers: { "Content-Type": "text/css" } }) : new Response("", { status: 404 }); } },
};

test("le calcul du navigateur (WebCrypto) redonne l'empreinte du Python", async () => {
  const cle = await crypto.subtle.importKey("raw", enc.encode(MOT), "PBKDF2", false, ["deriveBits"]);
  const bits = await crypto.subtle.deriveBits({ name: "PBKDF2", hash: "SHA-256", salt: Buffer.from(SEL, "hex"), iterations: 300000 }, cle, 256);
  assert.equal(hex(bits), EMPREINTE);
});

test("jeton Access : seul un jeton signé, à jour, pour cette admin et cette adresse passe", async () => {
  assert.equal(await verifierAccess(await jeton(bonneCharge()), env), "marin@exemple.org");
  assert.equal(await verifierAccess(await jeton(bonneCharge({ aud: ["autre"] })), env), null);
  assert.equal(await verifierAccess(await jeton(bonneCharge({ exp: Date.now() / 1000 - 1 })), env), null);
  assert.equal(await verifierAccess(await jeton(bonneCharge({ email: "pirate@exemple.org" })), env), null);
  assert.equal(await verifierAccess(await jeton(bonneCharge({ iss: "https://autre.cloudflareaccess.com" })), env), null);
  const autre = await crypto.subtle.generateKey({ name: "RSASSA-PKCS1-v1_5", modulusLength: 2048, publicExponent: new Uint8Array([1, 0, 1]), hash: "SHA-256" }, true, ["sign"]);
  assert.equal(await verifierAccess(await jeton(bonneCharge(), "k1", autre.privateKey), env), null);
  assert.equal(await verifierAccess(await jeton(bonneCharge(), "inconnue"), env), null);
  assert.equal(await verifierAccess("n.importe.quoi", env), null);
  assert.equal(await verifierAccess(null, env), null);
});

test("session : signée, liée à l'adresse, limitée à 12 h", async () => {
  const s = await signerSession(env, "marin@exemple.org", 1000);
  assert.ok(await sessionValide(env, s, "marin@exemple.org", 1000));
  assert.ok(!(await sessionValide(env, s, "autre@exemple.org", 1000)));
  assert.ok(!(await sessionValide(env, s, "marin@exemple.org", 1000 + 12 * 3600)));
  assert.ok(!(await sessionValide(env, s.replace(/.$/, (c) => (c === "0" ? "1" : "0")), "marin@exemple.org", 1000)));
  assert.ok(!(await sessionValide(env, `99999999999.${s.split(".")[1]}`, "marin@exemple.org", 1000)));
});

test("mot de passe : identifiant et empreinte exacts", async () => {
  assert.ok(await motJuste(env, "capitaine", EMPREINTE));
  assert.ok(!(await motJuste(env, "capitaine", "0".repeat(64))));
  assert.ok(!(await motJuste(env, "mousse", EMPREINTE)));
  assert.ok(!(await motJuste(env, "capitaine", undefined)));
});

const ORIGINE = "https://admin.portolea.com";
async function requete(chemin, { methode = "GET", corps, cookie, access = true, origine = ORIGINE } = {}) {
  const h = { "Content-Type": "application/json", Origin: origine };
  if (access) h["Cf-Access-Jwt-Assertion"] = await jeton(bonneCharge());
  if (cookie) h.Cookie = cookie;
  return worker.fetch(new Request(ORIGINE + chemin, { method: methode, headers: h, body: corps && JSON.stringify(corps) }), env);
}

test("parcours : sans Access rien ; connexion ; page de l'admin ; déconnexion", async () => {
  assert.equal((await requete("/", { access: false })).status, 403);
  const page = await requete("/");
  assert.equal(page.status, 200);
  assert.match(await page.text(), new RegExp(`data-sel="${SEL}"`));
  assert.equal((await requete("/tokens.css")).status, 200);
  assert.equal((await requete("/admin.js")).status, 401);
  assert.equal((await requete("/api/etat")).status, 401);
  assert.equal((await requete("/api/connexion", { methode: "POST", corps: { identifiant: "capitaine", empreinte: "0".repeat(64) } })).status, 401);
  assert.equal((await requete("/api/connexion", { methode: "POST", corps: { identifiant: "capitaine", empreinte: EMPREINTE }, origine: "https://pirate.example" })).status, 403);
  const ok = await requete("/api/connexion", { methode: "POST", corps: { identifiant: "capitaine", empreinte: EMPREINTE } });
  assert.equal(ok.status, 200);
  const cookie = ok.headers.get("Set-Cookie").split(";")[0];
  assert.match(ok.headers.get("Set-Cookie"), /HttpOnly; Secure; SameSite=Strict/);
  assert.equal(await (await requete("/", { cookie })).text(), "ADMIN");
  assert.equal((await requete("/api/etat", { cookie })).status, 503);
  assert.equal((await requete("/worker.js", { cookie })).status, 404);
  assert.equal((await requete("/", { cookie, access: false })).status, 403);
  assert.equal((await requete("/api/deconnexion", { methode: "POST", corps: {}, cookie })).headers.get("Set-Cookie").includes("Max-Age=0"), true);
});

test("robot de vérification : jeton de service Access, sans mot de passe, lecture seule", async () => {
  const envR = { ...env, ROBOT_ID: "robot.access" };
  const robot = await jeton(bonneCharge({ email: undefined, common_name: "robot.access" }));
  assert.equal(await verifierAccess(robot, envR), "robot");
  assert.equal(await verifierAccess(robot, env), null); // sans ROBOT_ID, aucun robot
  assert.equal(await verifierAccess(await jeton(bonneCharge({ email: undefined, common_name: "autre.access" })), envR), null);
  assert.equal(await verifierAccess(await jeton(bonneCharge({ email: undefined, common_name: "robot.access", aud: ["autre"] })), envR), null);
  const h = (m) => ({ method: m, headers: { "Cf-Access-Jwt-Assertion": robot, Origin: ORIGINE, "Content-Type": "application/json" } });
  assert.equal(await (await worker.fetch(new Request(ORIGINE + "/", h("GET")), envR)).text(), "ADMIN");
  assert.equal((await worker.fetch(new Request(ORIGINE + "/api/lieu", { ...h("POST"), body: "{}" }), envR)).status, 403);
  assert.equal((await worker.fetch(new Request(ORIGINE + "/api/connexion", { ...h("POST"), body: "{}" }), envR)).status, 403);
  // avec une branche d'essai : les routes GitHub seulement, jamais Supabase, les photos ni la publication
  const e = (m, b) => ({ ...h(m), headers: { ...h(m).headers, "X-Portolea-Essai": b } });
  for (const [chemin, b, code] of [["/api/moderation", "", 403], ["/api/construire", "essai-robot-1", 403], ["/api/photo-fiche", "essai-robot-1", 403],
    ["/api/promouvoir", "essai-robot-1", 403], ["/api/media", "", 403], ["/api/lieu", "main", 403], ["/api/lieu", "essai-robot-../main", 403]]) {
    assert.equal((await worker.fetch(new Request(ORIGINE + chemin, { ...e("POST", b), body: "{}" }), envR)).status, code, `${chemin} ${b}`);
  }
  assert.notEqual((await worker.fetch(new Request(ORIGINE + "/api/lieu", { ...e("POST", "essai-robot-1"), body: "{}" }), envR)).status, 403);
  // Supabase : seulement le compte de test « recette » ; un autre membre → 400, et rien n'est envoyé à Supabase en écriture
  const RECETTE = "11111111-1111-1111-1111-111111111111", AUTRE = "22222222-2222-2222-2222-222222222222", ecrits = [], avant = globalThis.fetch;
  globalThis.fetch = async (u, o = {}) => {
    u = String(u);
    if ((o.method || "GET") !== "GET") { ecrits.push(u); return new Response("[{}]"); }
    if (u.includes("/avis?select=membre_id")) return new Response(JSON.stringify([{ membre_id: u.endsWith("id=eq.1") ? RECETTE : AUTRE }]));
    if (u.includes(`/users/${RECETTE}`)) return new Response('{"email":"BBouffard50+recette@gmail.com"}');
    if (u.includes(`/users/${AUTRE}`)) return new Response('{"email":"vrai@membre.org"}');
    return new Response("[]");
  };
  const envS = { ...envR, SUPABASE_URL: "https://sb.exemple", SUPABASE_SERVICE: "s" };
  const poster = async (chemin, corps) => (await worker.fetch(new Request(ORIGINE + chemin, { ...e("POST", "essai-robot-1"), body: JSON.stringify(corps) }), envS)).status;
  try {
    assert.equal(await poster("/api/moderation", { genre: "avis", id: 2, action: "publier" }), 400);
    assert.equal(await poster("/api/membre", { id: AUTRE, action: "supprimer", confirmation: "x" }), 400);
    assert.equal(await poster("/api/membre", { id: "pas-un-id", action: "bloquer" }), 400);
    assert.deepEqual(ecrits, []);
    assert.equal(await poster("/api/moderation", { genre: "avis", id: 1, action: "refuser", motif: "essai" }), 200);
    assert.equal(await poster("/api/membre", { id: RECETTE, action: "bloquer" }), 200);
    assert.equal(ecrits.length, 2);
    // lire « À valider » ne passe pas par la garde (le robot l'ouvre comme le fondateur)
    const lu = await worker.fetch(new Request(ORIGINE + "/api/moderation", h("GET")), { ...envS, INSTANTANE: { libelles: {}, fiches: {}, edition: { lieux: [], zones: [] } } });
    assert.ok(![...ecrits].some((u) => u.includes("reglages")) && lu.status !== 400, `GET /api/moderation : ${lu.status}`);
  } finally { globalThis.fetch = avant; }
});

test("branche d'essai : lectures et écritures de main redirigées, écriture sur main impossible", async () => {
  const { versEssai, ESSAI, github } = await import("./fiches.js");
  const b = "essai-robot-7";
  assert.deepEqual(versEssai(b, "/contents/x.json?ref=main", {})[0], `/contents/x.json?ref=${b}`);
  assert.deepEqual(versEssai(b, "/git/ref/heads/main", {})[0], `/git/ref/heads/${b}`);
  assert.deepEqual(versEssai(b, "/git/refs/heads/main", { method: "PATCH", body: "{}" })[0], `/git/refs/heads/${b}`);
  assert.match(versEssai(b, "/contents/x", { method: "PUT", body: '{"content":"x","branch":"main"}' })[1].body, /"branch":"essai-robot-7"/);
  assert.throws(() => versEssai(b, "/git/refs/heads/mainline", { method: "PATCH", body: "{}" }), /main refusée/);
  const vus = [], avant = globalThis.fetch;
  globalThis.fetch = async (u, o) => { vus.push([String(u), o.method || "GET"]); return new Response("{}"); };
  try {
    await ESSAI.run(b, () => github({ GITHUB_JETON: "x" }, "/contents/a?ref=main"));
    await github({ GITHUB_JETON: "x" }, "/contents/a?ref=main"); // hors robot : main, comme avant
  } finally { globalThis.fetch = avant; }
  assert.deepEqual(vus.map(([u]) => u.split("/contents/")[1]), [`a?ref=${b}`, "a?ref=main"]);
});

// ---- Lot 1 : À valider, Avis, Membres, croisés avec admin/moderation.py et admin/membres.py ----
// Mêmes réponses Supabase des deux côtés ; le Python reçoit un faux moderation.appeler qui lit le même tableau.
const PYTHON = `
import json, sys, datetime
sys.path.insert(0, ${JSON.stringify(ICI + "..")})
import moderation, membres, tempfile, importlib.util as u
sp = u.spec_from_file_location("adm", ${JSON.stringify(ICI + "../serveur.py")}); serveur = u.module_from_spec(sp); sp.loader.exec_module(serveur)
import avis_membres
entree = json.load(sys.stdin)
def lire_publies():  # le chemin de la nuit : etl/avis_membres.py écrit le CSV, evaluation.lire_avis le relit
    rows = entree["supabase"].get("GET /rest/v1/avis?select=id,ext_key,note,visite,cree_le,criteres,conditions,faits,profils!membre_id(role)&statut=eq.publie&order=id&limit=1000&offset=0", [])
    roles = {a["id"]: (a.get("profils") or {}).get("role") or "membre" for a in rows}
    with tempfile.TemporaryDirectory() as d:
        chemin = __import__("pathlib").Path(d) / "avis.csv"
        avis_membres.ecrire(avis_membres.lignes([{**a, "membre_id": a["id"]} for a in rows], roles), chemin)
        return serveur.evaluation.lire_avis(chemin)
PUBLIES = lire_publies()
serveur.evaluation._AVIS = serveur.evaluation.lire_avis()  # les fiches gardent l'export de la nuit, comme l'instantané
serveur.evaluation.lire_avis = lambda *a: PUBLIES
appels = []
def appeler(chemin, methode="GET", corps=None, prefer=None, config=None):
    appels.append([methode, chemin, corps])
    cle = methode + " " + chemin
    if cle not in entree["supabase"]:
        raise ValueError("Supabase répond 404 : absent")
    return entree["supabase"][cle]
moderation.appeler = appeler
config = {"url": "${SUPA}", "service": "service-test"}
s = entree["scenario"]
try:
    if s == "file": r = moderation.file(config); serveur.comparer_avis(r["avis"])
    elif s == "avis": r = moderation.lister_avis(entree["statut"], config); serveur.comparer_avis(r["avis"])
    elif s == "comparer": r = entree["liste"]; serveur.comparer_avis(r)
    elif s == "ecarts": r = serveur.ecarts_avis()
    elif s == "decider": r = moderation.decider(entree["e"], config)
    elif s == "membres": r = membres.lister(config, datetime.datetime(2026, 12, 12, tzinfo=datetime.timezone.utc))
    elif s == "agir": r = membres.agir(entree["e"], config)
except ValueError as err:
    r = {"erreur": str(err)}
print(json.dumps({"r": r, "appels": appels}, ensure_ascii=False))
`;
function python(scenario, autres = {}) {
  return JSON.parse(execFileSync("python3", ["-c", PYTHON], { input: JSON.stringify({ scenario, supabase: SUPABASE, ...autres }) }).toString());
}
async function js(appel) {
  APPELS = [];
  let r;
  try { r = await appel(); } catch (err) { r = { erreur: err.message }; }
  return { r, appels: APPELS };
}
const triAppels = (a) => a.map((x) => JSON.stringify(x)).sort();

const PUBLIES = "GET /rest/v1/avis?select=id,ext_key,note,visite,cree_le,criteres,conditions,faits,profils!membre_id(role)&statut=eq.publie&order=id&limit=1000&offset=0";
const K = "caraibes-gps/3.02/Crocus Bay"; // lieu réel avec des valeurs du fondateur (approche, affluence…)
const EMBED = "profils!membre_id(pseudo,role)";
const AVIS = [{ id: 1, ext_key: K, membre_id: "m1", texte: "Nice", langue: "en", statut: "en_relecture", cree_le: "2026-12-10T10:00:00+00:00",
  criteres: { approche: "jour", affluence: "beaucoup", zz: "x" }, note: 4, profils: { pseudo: "Bob", role: "confiance" } },
{ id: 2, ext_key: "inconnu/1", membre_id: "m2", texte: "Bien", langue: "fr", statut: "en_relecture", cree_le: "2026-12-11T10:00:00+00:00",
  criteres: {}, note: 3, profils: null }];
const BASE = {
  [`GET /rest/v1/avis?select=*,${EMBED}&statut=eq.en_relecture&order=cree_le`]: AVIS,
  [`GET /rest/v1/photos?select=*,${EMBED}&statut=eq.en_relecture&order=cree_le`]: [{ id: 7, ext_key: K, membre_id: "m2", chemin: "m2/a.jpg", profils: { pseudo: "Zoé", role: "" } }],
  [`GET /rest/v1/suggestions?select=*,${EMBED}&statut=eq.en_relecture&order=cree_le`]: [],
  [`GET /rest/v1/signalements?select=*,${EMBED}&statut=eq.a_traiter&order=cree_le`]: [{ id: 3, membre_id: null, objet: "avis", objet_id: "1", profils: null }],
  "GET /rest/v1/avis?select=membre_id,statut&membre_id=in.(m1,m2)": [{ membre_id: "m1", statut: "publie" }, { membre_id: "m1", statut: "refuse" }, { membre_id: "m2", statut: "en_relecture" }],
  "GET /rest/v1/avis_traductions?select=avis_id,texte&langue=eq.fr&avis_id=in.(1)": [{ avis_id: 1, texte: "Bien" }],
  "GET /rest/v1/photos?select=id,avis_id,ext_key,chemin,legende,statut&avis_id=in.(1,2)&order=id": [{ id: 9, avis_id: 1, ext_key: K, chemin: "m1/c.jpg", legende: null, statut: "en_relecture" }],
  "POST /storage/v1/object/sign/photos": [{ path: "m2/a.jpg", signedURL: "/object/sign/photos/m2/a.jpg?token=a" }, { path: "m1/c.jpg", signedURL: "/object/sign/photos/m1/c.jpg?token=c" }],
  "POST /storage/v1/object/sign/photos/m2/a.jpg": { signedURL: "/object/sign/photos/m2/a.jpg?token=a" }, // le Python signe une à une les photos seules
  [`GET /rest/v1/avis?select=*,${EMBED}&order=cree_le.desc&limit=300&statut=eq.en_relecture`]: AVIS,
  "GET /rest/v1/avis?select=statut": [{ statut: "publie" }, { statut: "publie" }, { statut: "en_relecture" }],
  [PUBLIES]: [{ id: 20, ext_key: K, note: 2, visite: "2026-06-01", cree_le: "2026-06-10T00:00:00Z", criteres: { approche: "jour", eau: "trouble" }, conditions: {}, faits: {}, profils: { role: "confiance" } }],
};

test("À valider : même file que le Python, plus les noms des lieux", async () => {
  SUPABASE = structuredClone(BASE);
  const j = await js(() => supabase.file(env, INSTANTANE)), p = python("file");
  assert.deepEqual(j.r.lieux, { [K]: { nom: INSTANTANE.lieux[K][0], url: INSTANTANE.site + INSTANTANE.lieux[K][1] } });
  delete j.r.lieux;
  assert.deepEqual(j.r, p.r);
  assert.equal(j.r.avis[0].fiche.approche, "jour");
  assert.equal(j.r.avis[0].traduction_fr, "Bien");
  assert.match(j.r.avis[0].photos[0].url, /token=c$/);
  assert.deepEqual(j.r.avis[0].historique, { publie: 1, refuse: 1 });
  assert.equal(j.r.signalements[0].pseudo, "membre supprimé");
});

test("Avis : même liste et mêmes comptes que le Python", async () => {
  SUPABASE = structuredClone(BASE);
  const j = await js(() => supabase.listerAvis(env, INSTANTANE, "en_relecture")), p = python("avis", { statut: "en_relecture" });
  delete j.r.lieux;
  assert.deepEqual(j.r, p.r);
  assert.deepEqual(triAppels(j.appels.filter((a) => !a[1].includes("statut=eq.publie&order=id"))), triAppels(p.appels));
  assert.deepEqual(j.r.comptes, { en_relecture: 1, publie: 2, refuse: 0, retire: 0 });
});

test("décisions : même requête vers Supabase et mêmes refus que le Python", async () => {
  SUPABASE = { "PATCH /rest/v1/avis?id=eq.1": [{ id: 1, statut: "refuse" }], "PATCH /rest/v1/suggestions?id=eq.4": [{ id: 4 }],
    "PATCH /rest/v1/signalements?id=eq.3": [{ id: 3 }] };
  const cas = [{ genre: "avis", id: 1, action: "refuser", motif: "hors_sujet" }, { genre: "avis", id: "1", action: "corriger", texte: " Propre " },
    { genre: "avis", id: 1, action: "refuser" }, { genre: "avis", id: 1, action: "corriger", texte: "x".repeat(2001) },
    { genre: "suggestion", id: 4, action: "accepter", place_ext_key: "a/b" }, { genre: "signalement", id: 3, action: "traiter", reponse: "  " },
    { genre: "avis", id: 1, action: "detruire" }, { genre: "photo", action: "publier" }, { genre: "avis", id: 5, action: "publier" }];
  for (const e of cas) {
    const j = await js(() => supabase.decider(env, e)), p = python("decider", { e });
    assert.deepEqual(j.r.erreur ? j.r : j.r.ligne, p.r, JSON.stringify(e));
    assert.deepEqual(j.appels, p.appels, JSON.stringify(e));
  }
});

const U = (n) => `0000000${n}-0000-4000-8000-000000000000`;
const MEMBRES = {
  "GET /rest/v1/profils?select=id,pseudo,role,langue,cree_le&limit=1000&offset=0": [{ id: U(1), pseudo: "Bob", role: "membre", langue: "en" }, { id: U(2), pseudo: "Mod", role: "moderateur", langue: "fr" }],
  "GET /rest/v1/avis?select=membre_id,statut,id&membre_id=not.is.null&limit=1000&offset=0": [{ membre_id: U(1), statut: "publie", id: 1 }, { membre_id: U(1), statut: "refuse", id: 2 }],
  "GET /rest/v1/photos?select=membre_id,statut,id&membre_id=not.is.null&limit=1000&offset=0": [{ membre_id: U(1), statut: "publie", id: 7 }],
  "GET /rest/v1/suggestions?select=membre_id,statut&membre_id=not.is.null&limit=1000&offset=0": [],
  "GET /rest/v1/signalements?select=membre_id&membre_id=not.is.null&limit=1000&offset=0": [{ membre_id: U(2) }],
  "GET /rest/v1/itineraires?select=auteur_id&auteur_id=not.is.null&limit=1000&offset=0": [{ auteur_id: U(1) }],
  "GET /rest/v1/signalements?select=objet,objet_id&objet=in.(avis,photo)&limit=1000&offset=0": [{ objet: "avis", objet_id: "1" }, { objet: "photo", objet_id: "7" }],
  "GET /auth/v1/admin/users?page=1&per_page=1000": { users: [
    { id: U(1), email: "bob@exemple.org", created_at: "2026-12-10T09:42:11.06292+00:00", last_sign_in_at: "2026-12-11T09:00:00Z", app_metadata: { provider: "email" } },
    { id: U(2), email: "mod@exemple.org", created_at: "2026-10-01T09:00:00+00:00", last_sign_in_at: null, banned_until: "2126-01-01T00:00:00+00:00", app_metadata: { providers: ["google", "email"] } },
    { id: U(3), email: "x@exemple.org", created_at: "2026-11-20T09:00:00+00:00", banned_until: "2026-01-01T00:00:00+00:00", app_metadata: {} }] },
  [`GET /rest/v1/profils?select=pseudo,role&id=eq.${U(1)}`]: [{ pseudo: "Bob", role: "membre" }],
  [`GET /rest/v1/profils?select=pseudo,role&id=eq.${U(2)}`]: [{ pseudo: "Mod", role: "moderateur" }],
  [`GET /rest/v1/profils?select=pseudo,role&id=eq.${U(3)}`]: [],
  [`GET /auth/v1/admin/users/${U(3)}`]: { email: "x@exemple.org" },
  [`PUT /auth/v1/admin/users/${U(1)}`]: {}, [`PUT /auth/v1/admin/users/${U(2)}`]: {}, [`DELETE /auth/v1/admin/users/${U(3)}`]: {},
};

test("Membres : même vue que le Python (table illisible comprise)", async () => {
  SUPABASE = structuredClone(MEMBRES);
  const j = await js(() => supabase.listerMembres(env, Date.UTC(2026, 11, 12))), p = python("membres");
  assert.deepEqual(j.r, p.r);
  assert.deepEqual(triAppels(j.appels), triAppels(p.appels));
  assert.deepEqual(j.r.manques, ["retours"]);
  assert.equal(j.r.chiffres.bloques, 1);
});

test("Membres : bloquer, débloquer, supprimer comme le Python", async () => {
  SUPABASE = structuredClone(MEMBRES);
  for (const e of [{ id: U(1), action: "bloquer" }, { id: U(2), action: "bloquer" }, { id: U(2), action: "debloquer" },
    { id: U(1), action: "supprimer", confirmation: "bobb" }, { id: U(3), action: "supprimer", confirmation: " X@exemple.org " },
    { id: "court", action: "bloquer" }, { id: U(1), action: "effacer" }]) {
    const j = await js(() => supabase.agirMembre(env, e)), p = python("agir", { e });
    assert.deepEqual(j.r, p.r, JSON.stringify(e));
    assert.deepEqual(j.appels, p.appels, JSON.stringify(e));
  }
});

test("routes : la page appelle les mêmes adresses, erreurs lisibles", async () => {
  SUPABASE = structuredClone(BASE);
  const ok = await requete("/api/connexion", { methode: "POST", corps: { identifiant: "capitaine", empreinte: EMPREINTE } });
  const cookie = ok.headers.get("Set-Cookie").split(";")[0];
  assert.equal((await requete("/api/moderation")).status, 401);
  const f = await requete("/api/moderation", { cookie });
  assert.equal(f.status, 200);
  assert.equal((await f.json()).total, 4);
  assert.equal((await requete("/api/avis?statut=en_relecture", { cookie })).status, 200);
  assert.equal((await requete("/api/moderation", { methode: "POST", corps: { genre: "avis", id: 1, action: "refuser" }, cookie })).status, 400);
  SUPABASE = {};
  const m = await requete("/api/moderation", { cookie });
  assert.equal(m.status, 503);
  assert.match((await m.json()).erreur, /Supabase répond 404/);
  assert.equal((await requete("/api/ecarts", { cookie })).status, 503); // Supabase absent : message lisible
  assert.equal((await requete("/api/ecart", { methode: "POST", corps: {}, cookie })).status, 400); // décision inconnue (lot 2b)
});

// ---- Lot 1, seconde moitié : Portolea score (comparaison avant → après, écarts), croisé avec site/evaluation.py ----
const { arrondi } = await import("./evaluation.js");

test("arrondi = round() de Python, égalités exactes comprises", () => {
  const cas = [[2.5, 0], [3.5, 0], [0.25, 1], [0.35, 1], [7.45, 1], [6.05, 1], [1.15, 1], [8.25, 1], [9.95, 1], [0.125, 2], [4.444, 2], [5, 1], [0, 1]];
  const py = JSON.parse(execFileSync("python3", ["-c", `import json;print(json.dumps([round(x, d) for x, d in ${JSON.stringify(cas)}]))`]).toString());
  assert.deepEqual(cas.map(([x, d]) => arrondi(x, d)), py);
});

function hasard(graine) { // suite pseudo-aléatoire reproductible
  let s = graine;
  return () => { s = (s * 1103515245 + 12345) % 2147483648; return s / 2147483648; };
}

function avisAuHasard(alea, S, cles, n) {
  const un = (t) => t[Math.floor(alea() * t.length)];
  const rows = [];
  for (let i = 0; i < n; i++) {
    const k = un(cles), g = S.grilles[S.fiches[k].genre];
    const criteres = {};
    for (const [c, , , valeurs] of g.criteres) if (alea() < 0.35) criteres[c] = alea() < 0.9 ? un(valeurs) : "nimporte";
    const faits = {};
    if (alea() < 0.3) faits.tenue_experience = un(["bonne", "derapages", "autre"]);
    if (alea() < 0.3) faits.fond = alea() < 0.5 ? un(["sable", "herbier", "roche", "corail"]) : [un(["sable", "vase"]), un(["herbier", "roche"])];
    if (alea() < 0.2) faits.amarrage = un(["ancre", "bouee", "quai"]);
    if (alea() < 0.2) faits.trajet_annexe = un(["court", "moyen", "long"]);
    if (alea() < 0.3) faits.profondeur_m = un([2, 3.5, 4, 8, 12, 25, 0]);
    const conditions = alea() < 0.3 ? { houle: un(["forte", "faible"]), force: un(["tres_fort", "modere"]) } : {};
    const mois = Math.floor(alea() * 40), d = new Date(Date.UTC(2026, 11 - mois, 15));
    rows.push({ id: 1000 + i, ext_key: k, note: 1 + Math.floor(alea() * 5), visite: alea() < 0.1 ? "" : d.toISOString().slice(0, 10),
      cree_le: d.toISOString(), criteres, conditions, faits, profils: alea() < 0.2 ? { role: un(["confiance", "moderateur", "membre"]) } : null });
  }
  return rows;
}

test("Portolea score : comparaison avant → après et écarts identiques au Python, sur des fiches réelles et des avis au hasard", async () => {
  const S = { ...INSTANTANE.score, fiches: INSTANTANE.fiches, arbitrages: INSTANTANE.arbitrages };
  const alea = hasard(42);
  const toutes = Object.keys(S.fiches);
  const cles = [...toutes.filter((k) => S.fiches[k].genre === "port").slice(0, 25), ...toutes.filter((k) => S.fiches[k].officiel).slice(0, 10),
    ...toutes.filter((k) => S.fiches[k].faits.fond).slice(0, 25), ...toutes.filter(() => alea() < 0.05)];
  const publies = avisAuHasard(alea, S, cles, 500);
  const attente = avisAuHasard(alea, S, cles, 80).map((a, i) => ({ ...a, id: 5000 + i, role: (a.profils || {}).role || "" })).map(({ profils, ...a }) => a);
  SUPABASE = { [PUBLIES]: publies };
  const j = await js(async () => { const l = structuredClone(attente); evaluation.comparer(S, l, await supabase.publies(env)); return l; });
  const p = python("comparer", { liste: JSON.parse(JSON.stringify(attente)) });
  for (let i = 0; i < j.r.length; i++) assert.deepEqual(j.r[i].comparaison, p.r[i].comparaison, JSON.stringify({ avis: j.r[i], publies: publies.filter((x) => x.ext_key === j.r[i].ext_key) }));
  assert.ok(j.r.filter((x) => x.comparaison && x.comparaison.score[0] !== x.comparaison.score[1]).length > 20, "des scores bougent");
  const je = await js(() => supabase.ecartsEnLigne(env, INSTANTANE)), pe = python("ecarts");
  assert.deepEqual(je.r, pe.r);
  const types = new Set(je.r.ecarts.map((e) => e.type));
  for (const t of ["securite", "fait", "confort", "etoiles"]) assert.ok(types.has(t), `écart ${t} couvert`);
});

// ---- D142 : fiabilité des fiches ----
const { ROUTES } = await import("./worker.js");
test("fiabilité : l'état de la nuit (branche donnees), sinon l'instantané du déploiement", async () => {
  const avant = globalThis.fetch;
  const envF = { GITHUB_JETON: "j", ASSETS: { fetch: async () => new Response('{"date":"2026-12-29","origine":"deploiement"}') } };
  const lire = async () => (await ROUTES["GET /api/fiabilite"](envF)).text();
  try {
    globalThis.fetch = async (u, o) => { assert.match(String(u), /\/contents\/fiabilite\/fiabilite\.json\?ref=donnees$/); assert.equal(o.headers.Accept, "application/vnd.github.raw+json"); return new Response('{"date":"2026-12-30"}'); };
    assert.equal(await lire(), '{"date":"2026-12-30"}');
    globalThis.fetch = async () => new Response("", { status: 404 }); // pas encore calculée
    assert.equal(await lire(), '{"date":"2026-12-29","origine":"deploiement"}');
    globalThis.fetch = async () => { throw new TypeError("réseau"); };
    assert.equal(await lire(), '{"date":"2026-12-29","origine":"deploiement"}');
    assert.equal(await (await ROUTES["GET /api/fiabilite"]({ ...envF, GITHUB_JETON: undefined })).text(), '{"date":"2026-12-29","origine":"deploiement"}');
  } finally { globalThis.fetch = avant; }
});

test("véracité (D148) : l'état de la nuit (veracite/veracite.json sur donnees), sinon l'instantané du déploiement", async () => {
  const avant = globalThis.fetch;
  let lu = "";
  const envV = { GITHUB_JETON: "j", ASSETS: { fetch: async (r) => { lu = r.url; return new Response('{"date":"2026-12-29"}'); } } };
  const lire = async () => (await ROUTES["GET /api/veracite"](envV)).text();
  try {
    globalThis.fetch = async (u) => { assert.match(String(u), /\/contents\/veracite\/veracite\.json\?ref=donnees$/); return new Response('{"date":"2026-12-30","fiches":[]}'); };
    assert.equal(await lire(), '{"date":"2026-12-30","fiches":[]}');
    globalThis.fetch = async () => new Response("", { status: 404 });
    assert.equal(await lire(), '{"date":"2026-12-29"}');
    assert.equal(lu, "https://assets.local/donnees/veracite.json");
  } finally { globalThis.fetch = avant; }
});
