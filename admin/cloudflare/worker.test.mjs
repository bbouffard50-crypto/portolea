// Tests de l'admin sur Cloudflare (D096) : node --test admin/cloudflare/worker.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import worker, { verifierAccess, signerSession, sessionValide, motJuste } from "./worker.js";

const EQUIPE = "equipe-test";
const AUD = "aud-test";
const enc = new TextEncoder();
const b64url = (o) => Buffer.from(typeof o === "string" ? o : new Uint8Array(o)).toString("base64url");
const hex = (buf) => Buffer.from(buf).toString("hex");

const paire = await crypto.subtle.generateKey({ name: "RSASSA-PKCS1-v1_5", modulusLength: 2048, publicExponent: new Uint8Array([1, 0, 1]), hash: "SHA-256" }, true, ["sign", "verify"]);
const jwk = { ...(await crypto.subtle.exportKey("jwk", paire.publicKey)), kid: "k1" };
globalThis.fetch = async (url) => {
  assert.equal(String(url), `https://${EQUIPE}.cloudflareaccess.com/cdn-cgi/access/certs`);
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
