// Admin Portolea sur Cloudflare (D096). Trois verrous avant la moindre donnée :
// 1. Cloudflare Access (code par e-mail) : le jeton signé qu'Access ajoute à chaque requête est revérifié ici
//    (signature, audience, expiration, adresse), sans quoi le Worker refuse tout.
// 2. Le mot de passe de l'admin (le même que sur le Mac, data/admin/acces.json) : le navigateur calcule l'empreinte
//    PBKDF2 (300 000 tours, trop lourd pour les 10 ms de calcul d'un Worker gratuit) ; le Worker ne garde que le SHA-256 de
//    cette empreinte, si bien qu'une fuite du secret ne donne pas l'accès.
// 3. Une session de 12 h : cookie HttpOnly signé (HMAC), lié à l'adresse Access.
// Secrets (wrangler secret put) : ACCESS_AUD, ACCESS_EQUIPE, ADMIN_COURRIEL, ADMIN_IDENTIFIANT, ADMIN_SEL, ADMIN_EMPREINTE_H,
// CLE_SESSION, ROBOT_ID (Client ID du jeton de service « robot-recette » : entre sans mot de passe, GET seulement) ; lot 1 (À valider, Avis, Membres) : SUPABASE_URL, SUPABASE_SERVICE ; lot 2 (fiches) : GITHUB_JETON ; vidéos : YOUTUBE_CLE.

import INSTANTANE from "./genere/instantane.json" with { type: "json" }; // copier.sh → instantane.py
import { ErreurSupabase, appeler, file, listerAvis, decider, listerMembres, agirMembre, duCompteRecette } from "./supabase.js";
import { photoVersFiche } from "./medias.js";
import { lire as lireCampagnes } from "./campagnes.js";
import { lire as lireSorties } from "./sorties.js";
import { lire as lireAnnuaires } from "./annuaires.js";
import { agir as agirConcurrent, lire as lireConcurrents } from "./concurrents.js";
import { lister as listerRetours, enregistrer as enregistrerRetour } from "./retours.js";
import { lister as listerPartenaires } from "./partenaires.js";
import { arbitrer, ecartsEnLigne, enregistrerBref, enregistrerLieuServices, lireBref, lireServices } from "./bref.js";
import { media } from "./medias.js";
import { construire, mesurer, promouvoir } from "./publier.js";
import { importerKML, reporter, trace } from "./traces.js";
import { exporter, importer } from "./echange.js";
import { agir as agirSource, lire as lireSourcesLieu } from "./sources_lieu.js";
import { ESSAI, ErreurGitHub, etatTexte, prechauffer, lire, lireTexte, modifier, enregistrerLieu, enregistrerZone, enregistrerLignes } from "./fiches.js";

prechauffer(INSTANTANE); // au démarrage de l'instance, hors du temps de calcul des requêtes

const aujourdhui = () => new Date().toISOString().slice(0, 10);
async function tableau(env, fichier = "tableau") { // instantané des tableaux (ou des sources), servi sans être relu (CPU)
  const r = await env.ASSETS.fetch(new Request(`https://assets.local/donnees/${fichier}.json`));
  return r.text();
}
async function deLaNuit(env, nom) { // D142, D148 : l'état recalculé chaque nuit (surveillance-sources.yml → branche donnees), sinon celui du déploiement
  try {
    const t = await lireTexte(env, `${nom}/${nom}.json`, "donnees");
    if (t) return t;
  } catch { /* GitHub injoignable ou jeton absent : l'instantané */ }
  return tableau(env, nom);
}
const avecEtat = async (env, inst, cle, corr, autres = "") => json(`{"k":${JSON.stringify(cle)},${autres}"etat":${etatTexte(inst, corr)},"tableau":${await tableau(env)}}`);
const json = (texte) => new Response(texte, { headers: { "Content-Type": "application/json; charset=utf-8" } });

export const ROUTES = {
  "GET /api/moderation": (env, inst) => file(env, inst),
  "GET /api/avis": (env, inst, q) => listerAvis(env, inst, q.get("statut")),
  "GET /api/membres": (env) => listerMembres(env),
  "GET /api/ecarts": (env, inst) => ecartsEnLigne(env, inst),
  "POST /api/moderation": (env, inst, e) => decider(env, e),
  "POST /api/membre": (env, inst, e) => agirMembre(env, e),
  // lot 2a : fiches, îles et zones (data/admin/corrections.json sur GitHub)
  "GET /api/etat": async (env, inst) => json(etatTexte(inst, (await lire(env)).corr)),
  "GET /api/tableau": async (env) => json(await tableau(env)),
  "POST /api/lieu": async (env, inst, e) => {
    // enregistrerLieuServices rend {k, corr} (commitFichiers), modifier {res, corr} : le robot a trouvé l'écart (18/12)
    const { res, corr } = e.services !== undefined ? await enregistrerLieuServices(env, inst, e, enregistrerLieu, aujourdhui())
      .then((r) => ({ res: r.k, corr: r.corr })) : await modifier(env, "lieu", (c) => enregistrerLieu(inst, c, e, aujourdhui()));
    return json(`{"k":${JSON.stringify(res)},"etat":${etatTexte(inst, corr)}}`);
  },
  "POST /api/zone": async (env, inst, e) => {
    const { res, corr } = await modifier(env, "zone", (c) => enregistrerZone(inst, c, e, aujourdhui()));
    return json(`{"k":${JSON.stringify(res)},"etat":${etatTexte(inst, corr)}}`);
  },
  "POST /api/media": (env, inst, e) => media(env, inst, e),
  // lot 2b : En bref, services des ports, écarts des avis
  "GET /api/bref": (env, inst, q) => lireBref(env, inst, q.get("lieu")),
  "POST /api/bref": (env, inst, e) => enregistrerBref(env, inst, e, aujourdhui()),
  "GET /api/services": (env, inst, q) => lireServices(env, inst, q.get("lieu")),
  "POST /api/ecart": (env, inst, e) => arbitrer(env, inst, e),
  // lot 3 : publication (main → deployer-dev ; dev → promouvoir, recette verte revérifiée)
  "POST /api/construire": (env) => construire(env),
  "GET /api/publications": (env) => mesurer(env),
  "POST /api/promouvoir": (env, inst, e) => promouvoir(env, e),
  // lot 4a : import de Google Earth, tracés à rattacher, lieu proposé, vue « Sources » (état au déploiement)
  "GET /api/export": () => { throw new RangeError("Export : utilisez le lien « tout exporter » de la page (les fiches viennent par parties)."); },
  "POST /api/export": async (env, inst, e) => json(await exporter(env, inst, e.partie, Array.isArray(e.cles) ? e.cles : null)),
  "GET /api/sources": async (env) => json(await tableau(env, "sources")),
  "GET /api/fiabilite": async (env) => json(await deLaNuit(env, "fiabilite")), // D142
  "GET /api/veracite": async (env) => json(await deLaNuit(env, "veracite")), // D148 : vue « Véracité » (site/veracite.py)
  "POST /api/import": async (env, inst, e) => {
    const r = await (e.kml ? importerKML : importer)(env, inst, e, aujourdhui());
    if (!r.corr) return r;
    const { corr, ...res } = r;
    return json(`${JSON.stringify(res).slice(0, -1)},"etat":${etatTexte(inst, corr)},"tableau":${await tableau(env)}}`);
  },
  "POST /api/trace": async (env, inst, e) => { const r = await trace(env, inst, e, aujourdhui()); return avecEtat(env, inst, r.k, r.corr); },
  "POST /api/reporter": (env, inst, e) => reporter(env, inst, e),
  "GET /api/campagnes": (env) => lireCampagnes(env), // D098 : chez le programme d'envoi du Gmail du fondateur
  "GET /api/sorties": (env, inst) => lireSorties(env, inst), // D119 : clics vers une clearance ou une réservation (KV SORTIES)
  "GET /api/annuaires": (env) => lireAnnuaires(env), // où Portolea est inscrit et ce qui reste à faire (data/campagne/annuaires.csv)
  "GET /api/concurrents": (env) => lireConcurrents(env), // ce que les plaisanciers citent (data/campagne/concurrents.json)
  "GET /api/retours": (env) => listerRetours(env), // D143 : table privée retours_recus
  "POST /api/retour": (env, inst, e) => enregistrerRetour(env, e),
  "GET /api/partenaires": (env) => listerPartenaires(env), // D145 : data/campagne/concurrents-partenaires.csv sur main
  "POST /api/concurrent": (env, inst, e) => agirConcurrent(env, e, aujourdhui()),
  "POST /api/photo-fiche": (env, inst, e) => photoVersFiche(env, inst, e, appeler, decider), // lot 4c
  "POST /api/lignes": async (env, inst, e) => {
    const { res, corr } = await modifier(env, "lignes", (c) => enregistrerLignes(inst, c, e, aujourdhui()));
    return json(`{"n":${res},"etat":${etatTexte(inst, corr)},"tableau":${await tableau(env)}}`);
  },
  // sources d'une fiche (D106, D107) : la sienne, puis celles de ses zones et de son pays ; ajouter, retirer, ne plus suivre
  "GET /api/sources-lieu": (env, inst, q) => lireSourcesLieu(env, q.getAll("cle")),
  "POST /api/source-lieu": (env, inst, e) => agirSource(env, inst, e, aujourdhui()),
};

const DUREE_SESSION = 12 * 3600;
export const ROBOT = "robot"; // identité du jeton de service : pas un courriel, jamais dans ADMIN_COURRIEL
// Le robot écrit seulement avec une branche d'essai (en-tête X-Portolea-Essai) et seulement par ces routes : celles qui
// n'écrivent que sur GitHub (redirigées vers la branche), et deux routes Supabase limitées au compte de test « recette »
// (duCompteRecette). Jamais la publication du site, ni une photo d'avis vers une fiche.
export const ROBOT_ECRIT = new Set(["/api/lieu", "/api/zone", "/api/bref", "/api/source-lieu", "/api/lignes", "/api/ecart", "/api/trace",
  "/api/import", "/api/export", "/api/media", "/api/reporter", "/api/concurrent"]);
export const ROBOT_RECETTE = new Set(["/api/moderation", "/api/membre"]);
const BRANCHE_ESSAI = /^essai-robot-[a-z0-9-]{1,40}$/;
const COOKIE = "__Host-portolea_admin";
const PUBLICS = new Set(["/tokens.css"]); // la page de connexion en a besoin
const STATIQUES = new Set(["/campagnes.js", "/admin.js", "/tableaux.js", "/traces.js", "/moderation.js", "/sources.js", "/membres.js",
  "/publications.js", "/sorties.js", "/annuaires.js", "/accueil.js", "/concurrents.js", "/retours.js", "/partenaires.js", "/veracite.js", "/admin.css", "/tokens.css"]);

const enc = new TextEncoder();
const hex = (buf) => [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, "0")).join("");
const b64url = (s) => Uint8Array.from(atob(s.replace(/-/g, "+").replace(/_/g, "/").padEnd(Math.ceil(s.length / 4) * 4, "=")), (c) => c.charCodeAt(0));

function egaux(a, b) {
  // comparaison à temps constant de deux chaînes
  if (typeof a !== "string" || typeof b !== "string" || a.length !== b.length) return false;
  let d = 0;
  for (let i = 0; i < a.length; i++) d |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return d === 0;
}

async function sha256(texte) {
  return hex(await crypto.subtle.digest("SHA-256", enc.encode(texte)));
}

async function hmac(cle, texte) {
  const k = await crypto.subtle.importKey("raw", enc.encode(cle), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  return hex(await crypto.subtle.sign("HMAC", k, enc.encode(texte)));
}

// ---- 1. Cloudflare Access ----

let certificats = null; // { equipe, cles, jusqua }

async function cles(equipe, recharger) {
  if (!recharger && certificats && certificats.equipe === equipe && certificats.jusqua > Date.now()) return certificats.cles;
  const r = await fetch(`https://${equipe}.cloudflareaccess.com/cdn-cgi/access/certs`);
  if (!r.ok) throw new Error(`certificats Access : ${r.status}`);
  certificats = { equipe, cles: (await r.json()).keys || [], jusqua: Date.now() + 3600_000 };
  return certificats.cles;
}

/** L'adresse e-mail que porte un jeton Access valide pour cette admin, sinon null. */
export async function verifierAccess(jeton, env, maintenant = Date.now() / 1000) {
  const morceaux = (jeton || "").split(".");
  if (morceaux.length !== 3) return null;
  let entete, charge;
  try {
    entete = JSON.parse(new TextDecoder().decode(b64url(morceaux[0])));
    charge = JSON.parse(new TextDecoder().decode(b64url(morceaux[1])));
  } catch {
    return null;
  }
  if (entete.alg !== "RS256") return null;
  for (const recharger of [false, true]) { // clé inconnue : Access a peut-être tourné ses clés
    const cle = (await cles(env.ACCESS_EQUIPE, recharger)).find((k) => k.kid === entete.kid);
    if (!cle) continue;
    const k = await crypto.subtle.importKey("jwk", cle, { name: "RSASSA-PKCS1-v1_5", hash: "SHA-256" }, false, ["verify"]);
    if (!(await crypto.subtle.verify("RSASSA-PKCS1-v1_5", k, b64url(morceaux[2]), enc.encode(`${morceaux[0]}.${morceaux[1]}`)))) return null;
    const aud = Array.isArray(charge.aud) ? charge.aud : [charge.aud];
    if (!aud.includes(env.ACCESS_AUD) || charge.iss !== `https://${env.ACCESS_EQUIPE}.cloudflareaccess.com` || !(charge.exp > maintenant)) return null;
    // Robot de vérification (jeton de service Access « robot-recette ») : pas d'adresse, lecture seule (voir fetch)
    if (!charge.email && env.ROBOT_ID && egaux(String(charge.common_name || ""), env.ROBOT_ID)) return ROBOT;
    const courriel = String(charge.email || "").toLowerCase();
    const autorises = String(env.ADMIN_COURRIEL || "").toLowerCase().split(",").map((s) => s.trim()).filter(Boolean);
    if (!aud.includes(env.ACCESS_AUD) || charge.iss !== `https://${env.ACCESS_EQUIPE}.cloudflareaccess.com`
        || !(charge.exp > maintenant) || !autorises.includes(courriel)) return null;
    return courriel;
  }
  return null;
}

// ---- 2 et 3. Mot de passe et session ----

export async function signerSession(env, courriel, maintenant = Date.now() / 1000) {
  const fin = Math.floor(maintenant) + DUREE_SESSION;
  return `${fin}.${await hmac(env.CLE_SESSION, `${fin}|${courriel}`)}`;
}

export async function sessionValide(env, valeur, courriel, maintenant = Date.now() / 1000) {
  const [fin, mac] = (valeur || "").split(".");
  if (!/^\d+$/.test(fin || "") || Number(fin) <= maintenant) return false;
  return egaux(mac, await hmac(env.CLE_SESSION, `${fin}|${courriel}`));
}

export async function motJuste(env, identifiant, empreinte) {
  const bonId = egaux(String(identifiant || "").trim(), env.ADMIN_IDENTIFIANT);
  const bonMot = egaux(await sha256(String(empreinte || "")), env.ADMIN_EMPREINTE_H);
  return bonId && bonMot;
}

function cookieDe(requete) {
  const m = (requete.headers.get("Cookie") || "").match(new RegExp(`(?:^|;\\s*)${COOKIE}=([\\w.-]+)`));
  return m ? m[1] : null;
}

// ---- Réponses ----

const ENTETES = {
  "Cache-Control": "no-store", "X-Robots-Tag": "noindex, nofollow", "X-Content-Type-Options": "nosniff",
  "X-Frame-Options": "DENY", "Referrer-Policy": "same-origin", "Strict-Transport-Security": "max-age=31536000",
};

function repondre(code, corps, type = "application/json", entetes = {}) {
  const texte = type === "application/json" ? JSON.stringify(corps) : corps;
  return new Response(texte, { status: code, headers: { ...ENTETES, "Content-Type": `${type}; charset=utf-8`, ...entetes } });
}

async function statique(env, chemin) {
  const r = await env.ASSETS.fetch(new Request(`https://assets.local${chemin}`));
  if (!r.ok) return repondre(404, { erreur: "Introuvable" });
  return new Response(r.body, { status: 200, headers: { ...ENTETES, "Content-Type": r.headers.get("Content-Type") || "text/plain" } });
}

async function pageConnexion(env) {
  const r = await env.ASSETS.fetch(new Request("https://assets.local/connexion.html"));
  const page = (await r.text()).replace('<html lang="fr">', `<html lang="fr" data-sel="${env.ADMIN_SEL.replace(/[^0-9a-f]/g, "")}">`);
  return repondre(200, page, "text/html");
}

export default {
  async fetch(requete, env) {
    const url = new URL(requete.url);
    const courriel = await verifierAccess(requete.headers.get("Cf-Access-Jwt-Assertion"), env).catch(() => null);
    if (!courriel) return repondre(403, { erreur: "Refusé : passez par https://admin.portolea.com (Cloudflare Access)." });
    const essai = courriel === ROBOT ? requete.headers.get("X-Portolea-Essai") || "" : "";
    if (courriel === ROBOT && requete.method !== "GET" && !(BRANCHE_ESSAI.test(essai) && (ROBOT_ECRIT.has(url.pathname) || ROBOT_RECETTE.has(url.pathname)))) {
      return repondre(403, { erreur: "Robot : écriture refusée (branche d'essai, routes GitHub et compte « recette » seulement)." });
    }
    if (BRANCHE_ESSAI.test(essai)) return ESSAI.run(essai, () => servir(requete, env, url, courriel));
    return servir(requete, env, url, courriel);
  },
};

async function servir(requete, env, url, courriel) {
  {

    if (requete.method === "POST") {
      // même garde que admin/serveur.py : une page d'un autre site n'envoie ni notre Origin ni du JSON sans requête préalable
      if (requete.headers.get("Origin") !== url.origin || !(requete.headers.get("Content-Type") || "").startsWith("application/json")) {
        return repondre(403, { erreur: "Refusé" });
      }
      if (url.pathname === "/api/connexion") {
        const e = await requete.json().catch(() => ({}));
        if (!(await motJuste(env, e.identifiant, e.empreinte))) return repondre(401, { erreur: "Identifiant ou mot de passe incorrect." });
        const valeur = await signerSession(env, courriel);
        return repondre(200, {}, "application/json", { "Set-Cookie": `${COOKIE}=${valeur}; Path=/; HttpOnly; Secure; SameSite=Strict; Max-Age=${DUREE_SESSION}` });
      }
      if (url.pathname === "/api/deconnexion") {
        return repondre(200, {}, "application/json", { "Set-Cookie": `${COOKIE}=; Path=/; HttpOnly; Secure; SameSite=Strict; Max-Age=0` });
      }
    }

    const connecte = courriel === ROBOT || await sessionValide(env, cookieDe(requete), courriel);
    if (!connecte) {
      if (requete.method === "GET" && url.pathname === "/") return pageConnexion(env);
      if (requete.method === "GET" && PUBLICS.has(url.pathname)) return statique(env, url.pathname);
      return repondre(401, { erreur: "Connexion requise" });
    }
    if (requete.method === "GET" && url.pathname === "/") return statique(env, "/index.html");
    if (requete.method === "GET" && STATIQUES.has(url.pathname)) return statique(env, url.pathname);
    const vignette = requete.method === "GET" && url.pathname.match(/^\/vignette\/([a-z0-9-]+)\.webp$/);
    if (vignette) { // photo préparée, en 480 px : sur portolea-binaires (etl/binaires.py), comme la construction du site la prend
      const r = await fetch(`https://portolea-binaires.pages.dev/site/contenu/photos/${vignette[1]}-480.webp`);
      return new Response(r.ok ? r.body : null, { status: r.ok ? 200 : 404, headers: { ...ENTETES, "Content-Type": "image/webp", "Cache-Control": "private, max-age=86400" } });
    }
    const route = ROUTES[`${requete.method} ${url.pathname}`];
    if (route) {
      try {
        const entree = requete.method === "POST" ? await requete.json() : url.searchParams;
        if (courriel === ROBOT && requete.method === "POST" && ROBOT_RECETTE.has(url.pathname)) await duCompteRecette(env, url.pathname, entree);
        const res = await route(env, env.INSTANTANE || INSTANTANE, entree);
        if (res instanceof Response) {
          for (const [k, v] of Object.entries(ENTETES)) res.headers.set(k, v);
          return res;
        }
        return repondre(200, res);
      } catch (err) {
        if (err instanceof RangeError || err instanceof SyntaxError) return repondre(400, { erreur: err.message });
        if (err instanceof ErreurSupabase || err instanceof ErreurGitHub) return repondre(503, { erreur: err.message });
        return repondre(500, { erreur: `Erreur inattendue : ${err.message}` });
      }
    }
    if (url.pathname.startsWith("/api/")) {
      return repondre(503, { erreur: "Pas encore disponible dans l'admin en ligne : utilisez l'admin du codespace en attendant (D096)." });
    }
    return repondre(404, { erreur: "Introuvable" });
  }
}
