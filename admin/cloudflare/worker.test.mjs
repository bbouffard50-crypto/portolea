// Tests de l'admin sur Cloudflare (D096) : node --test admin/cloudflare/worker.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";

const ICI = new URL(".", import.meta.url).pathname;
if (!existsSync(`${ICI}genere/instantane.json`)) execFileSync("python3", [`${ICI}instantane.py`]); // copier.sh le fait au déploiement
const { default: worker, verifierAccess, signerSession, sessionValide, motJuste } = await import("./worker.js");
const supabase = await import("./supabase.js");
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

// ---- Lot 1 : À valider, Avis, Membres, croisés avec admin/moderation.py et admin/membres.py ----
// Mêmes réponses Supabase des deux côtés ; le Python reçoit un faux moderation.appeler qui lit le même tableau.
const PYTHON = `
import json, sys, datetime
sys.path.insert(0, ${JSON.stringify(ICI + "..")})
import moderation, membres
entree = json.load(sys.stdin)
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
    if s == "file": r = moderation.file(config)
    elif s == "avis": r = moderation.lister_avis(entree["statut"], config)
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
  assert.deepEqual(triAppels(j.appels), triAppels(p.appels));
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
  assert.equal((await requete("/api/ecarts", { cookie })).status, 503); // lot 1, seconde moitié
});
