// « À valider », « Avis » et « Membres » de l'admin sur Cloudflare (D096, lot 1) : admin/moderation.py et admin/membres.py
// refaits en JS, mêmes requêtes Supabase (clé de service, secret SUPABASE_SERVICE) et mêmes réponses pour la page.
// Ce qui vient du dépôt (noms des lieux, libellés, valeurs du fondateur) est l'instantané pris au déploiement (instantane.py).

const SIGNEE = 3600;
const STATUTS_AVIS = ["en_relecture", "publie", "refuse", "retire"];
const LIMITE_AVIS = 300;
const TABLES = { avis: "avis", photo: "photos", suggestion: "suggestions", signalement: "signalements" };
const ACTIONS = {
  avis: { publier: "publie", corriger: "publie", refuser: "refuse", retirer: "retire" },
  photo: { publier: "publie", refuser: "refuse", retirer: "retire" },
  suggestion: { accepter: "publie", refuser: "refuse" },
  signalement: { traiter: "traite", rejeter: "rejete" },
};
const PAGE = 1000;
const BLOCAGE = "876000h";
const PROTEGES = ["moderateur", "editeur", "admin"];
const CONTRIBUTIONS = { avis: ["avis", "membre_id", "publie"], photos: ["photos", "membre_id", "publie"],
  suggestions: ["suggestions", "membre_id", "publie"], signalements: ["signalements", "membre_id", null],
  itineraires: ["itineraires", "auteur_id", null], retours: ["itineraire_retours", "membre_id", null] };

import { comparer, ecartsAvis } from "./evaluation.js";

const ROLES_CONFIANCE = ["confiance", "moderateur", "editeur", "admin"];

export class ErreurSupabase extends Error {}

/** JSON de la réponse (null si vide) ; ErreurSupabase avec le message de Supabase sinon. */
export async function appeler(env, chemin, methode = "GET", corps, prefer) {
  if (!env.SUPABASE_URL || !env.SUPABASE_SERVICE) throw new ErreurSupabase("Supabase non configuré : secrets SUPABASE_URL et SUPABASE_SERVICE.");
  const h = { apikey: env.SUPABASE_SERVICE, Authorization: `Bearer ${env.SUPABASE_SERVICE}`, "Content-Type": "application/json" };
  if (prefer) h.Prefer = prefer;
  let r;
  try {
    r = await fetch(env.SUPABASE_URL.replace(/\/$/, "") + chemin, { method: methode, headers: h, body: corps === undefined ? undefined : JSON.stringify(corps) });
  } catch {
    throw new ErreurSupabase("Supabase ne répond pas.");
  }
  const texte = await r.text();
  let reponse = null;
  try { reponse = texte.trim() ? JSON.parse(texte) : null; } catch { /* texte brut */ }
  if (r.status >= 400) throw new ErreurSupabase(`Supabase répond ${r.status} : ${(reponse && reponse.message) || texte.slice(0, 200)}`);
  return reponse;
}

/** {chemin : adresse signée} des photos du bucket privé « photos », en une requête. */
async function signer(env, chemins) {
  if (!chemins.length) return {};
  try {
    const r = await appeler(env, "/storage/v1/object/sign/photos", "POST", { expiresIn: SIGNEE, paths: chemins }) || [];
    const base = env.SUPABASE_URL.replace(/\/$/, "") + "/storage/v1";
    return Object.fromEntries(r.filter((s) => s.signedURL).map((s) => [s.path, base + s.signedURL]));
  } catch {
    return {};
  }
}

async function historique(env, membres) {
  const ids = [...new Set(membres.filter(Boolean))].sort();
  if (!ids.length) return {};
  const h = Object.fromEntries(ids.map((m) => [m, { publie: 0, refuse: 0 }]));
  for (const r of await appeler(env, `/rest/v1/avis?select=membre_id,statut&membre_id=in.(${ids.join(",")})`) || []) {
    if (r.statut === "publie" || r.statut === "refuse") h[r.membre_id][r.statut] += 1;
  }
  return h;
}

async function joindrePhotos(env, avis, inst) {
  if (!avis.length) return;
  const rows = await appeler(env, `/rest/v1/photos?select=id,avis_id,ext_key,chemin,legende,statut&avis_id=in.(${avis.map((x) => x.id).join(",")})&order=id`) || [];
  const signees = await signer(env, rows.map((p) => p.chemin));
  const surFiche = new Set(inst.photos_sur_fiche);
  for (const p of rows) {
    p.url = signees[p.chemin] || "";
    p.sur_fiche = surFiche.has(p.id);
  }
  for (const x of avis) x.photos = rows.filter((p) => p.avis_id === x.id);
}

function auteurs(liste, h) {
  for (const x of liste) {
    const p = x.profils || {};
    delete x.profils;
    x.pseudo = p.pseudo || "membre supprimé";
    x.role = p.role || "";
    x.historique = h[x.membre_id] || { publie: 0, refuse: 0 };
  }
}

function valeursFiche(avis, inst) {
  for (const x of avis) {
    const f = inst.fondateur[x.ext_key] || {};
    x.fiche = Object.fromEntries(Object.entries(f).filter(([c]) => c in (x.criteres || {})));
    x.traduction_fr = null;
  }
}

/** Noms et adresses des lieux cités : sans /api/etat (lot 2), la page les lit ici. */
function lieux(inst, listes) {
  const o = {};
  for (const x of listes.flat()) {
    const l = inst.lieux[x.ext_key];
    if (l) o[x.ext_key] = { nom: l[0], url: l[1] ? inst.site + l[1] : null };
  }
  return o;
}

const EMBED = "profils!membre_id(pseudo,role)";

/** File « À valider » : tout ce qui attend, le plus ancien en tête (= moderation.file()). */
export async function file(env, inst) {
  const [avis, photos, suggestions, signalements] = await Promise.all([
    appeler(env, `/rest/v1/avis?select=*,${EMBED}&statut=eq.en_relecture&order=cree_le`),
    appeler(env, `/rest/v1/photos?select=*,${EMBED}&statut=eq.en_relecture&order=cree_le`),
    appeler(env, `/rest/v1/suggestions?select=*,${EMBED}&statut=eq.en_relecture&order=cree_le`),
    appeler(env, `/rest/v1/signalements?select=*,${EMBED}&statut=eq.a_traiter&order=cree_le`),
  ]).then((r) => r.map((x) => x || []));
  auteurs([...avis, ...photos, ...suggestions, ...signalements], await historique(env, [...avis, ...photos, ...suggestions].map((x) => x.membre_id)));
  valeursFiche(avis, inst);
  const etrangers = avis.filter((x) => x.texte && x.langue !== "fr").map((x) => x.id);
  if (etrangers.length) {
    for (const t of await appeler(env, `/rest/v1/avis_traductions?select=avis_id,texte&langue=eq.fr&avis_id=in.(${etrangers.join(",")})`) || []) {
      for (const x of avis) if (x.id === t.avis_id) x.traduction_fr = t.texte;
    }
  }
  const signees = await signer(env, photos.map((x) => x.chemin));
  for (const x of photos) x.url = signees[x.chemin] || "";
  await joindrePhotos(env, avis, inst);
  if (avis.length) comparer(score(inst), avis, await publies(env));
  return { avis, photos, suggestions, signalements, total: avis.length + photos.length + suggestions.length + signalements.length,
    libelles: inst.libelles, lieux: lieux(inst, [avis, photos, suggestions, signalements]) };
}

/** Vue « Avis » : les derniers avis (tous, ou d'un statut) et le compte par statut (= moderation.lister_avis()). */
export async function listerAvis(env, inst, statut) {
  const filtre = STATUTS_AVIS.includes(statut) ? `&statut=eq.${statut}` : "";
  const [avis, tous] = await Promise.all([
    appeler(env, `/rest/v1/avis?select=*,${EMBED}&order=cree_le.desc&limit=${LIMITE_AVIS}${filtre}`),
    appeler(env, "/rest/v1/avis?select=statut"),
  ]).then((r) => r.map((x) => x || []));
  const comptes = Object.fromEntries(STATUTS_AVIS.map((s) => [s, 0]));
  for (const r of tous) comptes[r.statut] = (comptes[r.statut] || 0) + 1;
  auteurs(avis, await historique(env, avis.map((x) => x.membre_id)));
  valeursFiche(avis, inst);
  await joindrePhotos(env, avis, inst);
  if (avis.length) comparer(score(inst), avis, await publies(env));
  return { avis, comptes, total: Object.values(comptes).reduce((a, b) => a + b, 0), libelles: inst.libelles, lieux: lieux(inst, [avis]) };
}

export const score = (inst) => ({ ...inst.score, fiches: inst.fiches, arbitrages: inst.arbitrages });

/** Les avis publiés par lieu, comme evaluation.lire_avis() les lit dans l'export de la nuit (etl/avis_membres.py), mais à jour. */
export async function publies(env) {
  const rows = await tout(env, "/rest/v1/avis?select=id,ext_key,note,visite,cree_le,criteres,conditions,faits,profils!membre_id(role)&statut=eq.publie&order=id");
  const cle = (a) => [a.ext_key, (a.cree_le || "").slice(0, 10)];
  rows.sort((a, b) => { const [x, y] = [cle(a), cle(b)]; return x[0] < y[0] ? -1 : x[0] > y[0] ? 1 : x[1] < y[1] ? -1 : x[1] > y[1] ? 1 : a.id - b.id; });
  const o = {};
  for (const a of rows) {
    const c = a.criteres;
    (o[a.ext_key] ||= []).push({ id: a.id, note: a.note, visite: (a.visite || "").slice(0, 7), confiance: ROLES_CONFIANCE.includes((a.profils || {}).role || "membre"),
      criteres: c && typeof c === "object" && !Array.isArray(c) ? c : {}, conditions: a.conditions || {}, faits: a.faits || {} });
  }
  return o;
}

/** Écarts entre avis et fiches, à arbitrer (lecture seule : « Garder » et « Adopter » écrivent dans le dépôt, lot 2). */
export async function ecartsEnLigne(env, inst) {
  return ecartsAvis(score(inst), await publies(env));
}

/** Une décision {genre, id, action, motif?, texte?, reponse?} → la ligne mise à jour (= moderation.decider()). */
export async function decider(env, e) {
  const { genre, action } = e;
  if (!ACTIONS[genre] || !ACTIONS[genre][action]) throw new RangeError("Décision inconnue.");
  const id = Number.parseInt(e.id, 10);
  if (!Number.isFinite(id)) throw new RangeError("Identifiant manquant.");
  const statut = ACTIONS[genre][action];
  const corps = { statut };
  if (genre === "signalement") {
    corps.reponse = String(e.reponse || "").trim() || null;
  } else {
    const motif = String(e.motif || "").trim();
    if (statut === "refuse" && !motif) throw new RangeError("Un refus porte un motif : le membre le lit dans son espace.");
    corps.motif_refus = (statut === "refuse" || statut === "retire") && motif ? motif.slice(0, 500) : null;
  }
  if (genre === "suggestion" && action === "accepter" && e.place_ext_key) corps.place_ext_key = String(e.place_ext_key).slice(0, 200);
  if (action === "corriger") {
    const texte = String(e.texte || "").trim();
    if (!texte || texte.length > 2000) throw new RangeError("Le texte corrigé fait 1 à 2 000 caractères.");
    corps.texte = texte;
  }
  const rows = await appeler(env, `/rest/v1/${TABLES[genre]}?id=eq.${id}`, "PATCH", corps, "return=representation");
  if (!rows || !rows.length) throw new RangeError("Cette entrée n'existe plus.");
  const res = { ligne: rows[0] };
  if (genre === "avis") res.export = "Décision enregistrée. Les notes du site en tiendront compte après l'export de cette nuit (Avis des membres).";
  return res;
}

// ---- Membres (= admin/membres.py) ----

async function tout(env, chemin) {
  const lignes = [];
  for (let debut = 0; ; debut += PAGE) {
    const page = await appeler(env, `${chemin}&limit=${PAGE}&offset=${debut}`) || [];
    lignes.push(...page);
    if (page.length < PAGE) return lignes;
  }
}

async function comptes(env) {
  const tous = [];
  for (let n = 1; ; n++) {
    const page = (await appeler(env, `/auth/v1/admin/users?page=${n}&per_page=${PAGE}`) || {}).users || [];
    tous.push(...page);
    if (page.length < PAGE) return tous;
  }
}

async function contributions(env) {
  const par = {}, manques = [], auteurDe = {};
  for (const [genre, [table, col, publie]] of Object.entries(CONTRIBUTIONS)) {
    const champs = col + (publie ? ",statut" : "") + (genre === "avis" || genre === "photos" ? ",id" : "");
    let lignes;
    try {
      lignes = await tout(env, `/rest/v1/${table}?select=${champs}&${col}=not.is.null`);
    } catch (err) {
      if (!(err instanceof ErreurSupabase)) throw err;
      manques.push(genre);
      continue;
    }
    for (const x of lignes) {
      const m = (par[x[col]] ||= {});
      const c = (m[genre] ||= { total: 0, publie: 0 });
      c.total += 1;
      c.publie += publie && x.statut === publie ? 1 : 0;
      if (genre === "avis" || genre === "photos") auteurDe[`${genre === "photos" ? "photo" : genre}|${x.id}`] = x[col];
    }
  }
  try {
    for (const s of await tout(env, "/rest/v1/signalements?select=objet,objet_id&objet=in.(avis,photo)")) {
      const m = auteurDe[`${s.objet}|${s.objet_id}`];
      if (m) { const c = (par[m] ||= {}); c.signale = (c.signale || 0) + 1; }
    }
  } catch (err) {
    if (!(err instanceof ErreurSupabase)) throw err;
  }
  return [par, manques];
}

const date = (iso) => (iso ? Date.parse(iso) : null);

/** Vue « Membres » : un membre par compte, les chiffres du haut, les créations par mois (= membres.lister()). */
export async function listerMembres(env, maintenant = Date.now()) {
  const [profilsListe, [par, manques], users] = await Promise.all([
    tout(env, "/rest/v1/profils?select=id,pseudo,role,langue,cree_le"), contributions(env), comptes(env)]);
  const profils = Object.fromEntries(profilsListe.map((p) => [p.id, p]));
  const membres = users.map((u) => {
    const p = profils[u.id] || {}, c = par[u.id] || {}, app = u.app_metadata || {};
    const bloque = date(u.banned_until);
    return {
      id: u.id, email: u.email || "", pseudo: p.pseudo || "", role: p.role || "", langue: p.langue || "",
      fournisseur: app.provider || (app.providers || []).join(", "), cree_le: u.created_at ?? null, derniere_connexion: u.last_sign_in_at ?? null,
      bloque: Boolean(bloque && bloque > maintenant),
      contributions: Object.fromEntries(Object.keys(CONTRIBUTIONS).map((g) => [g, c[g] || { total: 0, publie: 0 }])),
      signale: c.signale || 0,
      publiees: ["avis", "photos", "suggestions"].reduce((s, g) => s + ((c[g] || {}).publie || 0), 0),
    };
  });
  membres.sort((a, b) => String(b.cree_le || "").localeCompare(String(a.cree_le || "")));
  const depuis = (champ, jours) => membres.filter((m) => m[champ] && date(m[champ]) > maintenant - jours * 86400_000).length;
  const mois = {};
  for (const m of membres) if (m.cree_le) mois[m.cree_le.slice(0, 7)] = (mois[m.cree_le.slice(0, 7)] || 0) + 1;
  return {
    membres,
    chiffres: { total: membres.length, crees_7j: depuis("cree_le", 7), crees_30j: depuis("cree_le", 30), actifs_30j: depuis("derniere_connexion", 30),
      bloques: membres.filter((m) => m.bloque).length, sans_profil: membres.filter((m) => !m.pseudo).length,
      contributeurs: membres.filter((m) => m.publiees).length },
    par_mois: Object.entries(mois).sort().slice(-12),
    manques,
  };
}

/** Le compte de test « recette » (docs/RECETTE.md, recette/connexion.py, réglage compte_recette de 021 : la clé de service ne lit
 * pas reglages). Le robot de l'admin (worker.js, ROBOT_RECETTE) ne décide que sur lui : ses avis, photos, suggestions et
 * signalements, et son compte. Sinon RangeError, rien n'est écrit. */
export const RECETTE = "bbouffard50+recette@gmail.com";
export async function duCompteRecette(env, chemin, e) {
  let membre = String(e.id || "");
  if (chemin === "/api/moderation") {
    const id = Number.parseInt(e.id, 10);
    const [ligne] = TABLES[e.genre] && Number.isFinite(id) ? (await appeler(env, `/rest/v1/${TABLES[e.genre]}?select=membre_id&id=eq.${id}`)) || [] : [];
    membre = (ligne && ligne.membre_id) || "";
  }
  const u = /^[0-9a-f-]{36}$/.test(membre) ? await appeler(env, `/auth/v1/admin/users/${membre}`) : null;
  if (!u || String(u.email || "").toLowerCase() !== RECETTE) {
    throw new RangeError("Robot : seulement les contenus et le compte de test « recette ».");
  }
}

/** {id, action : bloquer | debloquer | supprimer, confirmation?} → {id, action} (= membres.agir()). */
export async function agirMembre(env, e) {
  const id = String(e.id || ""), action = e.action;
  if (!["bloquer", "debloquer", "supprimer"].includes(action) || !/^[0-9a-f-]{36}$/.test(id)) throw new RangeError("Action inconnue.");
  const p = ((await appeler(env, `/rest/v1/profils?select=pseudo,role&id=eq.${id}`)) || [{}])[0] || {};
  if (PROTEGES.includes(p.role) && action !== "debloquer") throw new RangeError(`Compte de l'équipe (${p.role}) : changez d'abord son rôle dans Supabase.`);
  if (action === "supprimer") {
    const attendu = p.pseudo || ((await appeler(env, `/auth/v1/admin/users/${id}`)) || {}).email || "";
    if (!attendu || String(e.confirmation || "").trim().toLowerCase() !== attendu.toLowerCase()) {
      throw new RangeError("Retapez le pseudo du membre (ou son adresse s'il n'a pas de profil) pour confirmer la suppression.");
    }
    await appeler(env, `/auth/v1/admin/users/${id}`, "DELETE");
  } else {
    await appeler(env, `/auth/v1/admin/users/${id}`, "PUT", { ban_duration: action === "bloquer" ? BLOCAGE : "none" });
  }
  return { id, action };
}
