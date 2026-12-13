// Lot 2b de l'admin sur Cloudflare (D096) : le formulaire « En bref » des mouillages (etl/attributs_mouillages.py) et des ports
// (etl/attributs_ports.py), les cinq services du bandeau d'un port (serveur.services, etl/services_ports.py) et les écarts
// « Garder / Adopter / Attendre » (serveur.arbitrer). Le formulaire vient de l'instantané du déploiement (instantane.py, bref) ;
// les colonnes du fondateur, les descriptions et les corrections sont lues et écrites sur GitHub, en un commit par enregistrement.

import { FichierCSV, colonnesFondateur } from "./csv.js";
import { commitFichiers, courants, ecrireCorrections, ecrireJSON, lireCorrections, lireTexte, parCle, poser, verifierLieu } from "./fiches.js";
import { ecarts, ecartsAvis } from "./evaluation.js";
import { publies, score } from "./supabase.js";

const CSV = { mouillage: "data/review/attributs-mouillages.csv", port: "data/review/attributs-ports.csv" };
const DESCRIPTIONS = "data/review/descriptions.csv", CORRECTIONS = "data/admin/corrections.json", ARBITRAGES = "data/admin/arbitrages.json";
const CHAMPS_LIEU = ["description", "lat", "lon", "coord_status"]; // attributs_mouillages.CHAMPS_LIEU
const LEGACY = { essence: "essence", gazole: "gazole", eau: "eau_quai", douches: "douches", toilettes: "toilettes" };
const PRESENCE_LEGACY = new Map([["oui", "sur_place"], ["non", "absent"], ["?", ""]]);
const TARIF_LEGACY = new Map([["gratuit", "gratuit"], ["payant", "payant"], ["", ""]]);
const SERVICES_PONTON = ["eau_quai", "electricite_quai", "gazole", "essence", "douches", "toilettes", "wifi", "laverie", "eaux_noires",
  "poubelles", "tri", "huiles", "glace", "gaz"]; // referentiel.SERVICES_PONTON
const VALEURS_SERVICE = ["", "oui", "non", "?"], TARIFS = ["", "gratuit", "payant"];
const erreur = (m) => new RangeError(m);
const a = (o, k) => Object.hasOwn(o, k);
const liste = (v) => String(v ?? "").split(";").filter((x) => x && x !== "-"); // referentiel._liste
const str = (v) => (v === null || v === undefined ? "None" : v === true ? "True" : v === false ? "False" : String(v)); // str() de Python

async function formulaire(env, inst, cle) {
  const [genre, i] = inst.bref.index[cle];
  const r = await env.ASSETS.fetch(new Request(`https://assets.local/donnees/bref/${genre[0]}-${i}.json`));
  if (!r.ok) throw new Error(`Formulaire introuvable : ${cle}`);
  return { genre, ...(await r.json()) };
}

/** colonne_fondateur d'attributs_mouillages.py ou d'attributs_ports.py : rien si la valeur est l'automatique, « - » si elle l'efface. */
export function colonneFondateur(inst, genre, champ, valeur, auto) {
  valeur = [...str(valeur).split(/\s+/).filter(Boolean).join(" ")].slice(0, 160).join("");
  const multi = inst.bref.multiples.includes(champ);
  if (multi ? (() => { const x = new Set(liste(valeur)), y = new Set(liste(auto)); return x.size === y.size && [...x].every((v) => y.has(v)); })()
    : valeur === auto) return "";
  if (!valeur) return auto ? "-" : "";
  let permis = inst.bref.regles[genre].permis[champ];
  if (genre === "mouillage" && champ === "amarrage") permis = inst.bref.modes.flatMap((m) => [m, `${m}?`]);
  if (permis && permis.length && !(multi ? liste(valeur) : [valeur]).every((x) => permis.includes(x))) throw erreur(`valeur refusée pour ${champ} : ${valeur}`);
  return valeur;
}

/** La ligne du CSV d'un lieu, telle qu'ecrire() la refait : nom, zone et « _auto » de l'instantané, colonnes du fondateur ;
 * un lieu sans formulaire garde {lieu, colonnes du fondateur}, ou disparaît s'il n'en a plus (comme dans ecrire()). */
export function poserLigne(inst, csv, genre, cle, fondateur, f) {
  const idx = inst.bref.index;
  const rang = (k) => (a(idx, k) && idx[k][0] === genre ? idx[k][1] : Infinity);
  if (genre === "port") fondateur = Object.fromEntries(Object.entries(fondateur).filter(([k]) => inst.bref.regles.port.champs.includes(k)));
  if (f) csv.poser(cle, { lieu: cle, nom: f.nom, zone: f.zone, ...fondateur, ...f.autos }, rang);
  else csv.poser(cle, Object.keys(fondateur).length ? { lieu: cle, ...fondateur } : null, rang);
}

const relus = (csv) => csv.lignes.slice(1).filter((r) => r.endsWith(",oui")).length; // « relu » est la dernière colonne

// ---- Le formulaire : GET /api/bref?lieu=… ----

/** serveur.bref : {html, valeurs}. `valeurs` (en plus du codespace) : ce que chaque champ montre maintenant, que la page pose
 * sur le formulaire de l'instantané. */
export async function lireBref(env, inst, cle) {
  if (!a(inst.bref.index, cle ?? "")) throw erreur("Ce lieu n'a pas encore de fiche : le bref se remplit une fois le lieu publié et placé.");
  const f = await formulaire(env, inst, cle);
  const mouillage = f.genre === "mouillage";
  const [texte, desc, corr] = await Promise.all([lireTexte(env, CSV[f.genre]), mouillage ? lireTexte(env, DESCRIPTIONS) : null,
    mouillage ? lireTexte(env, CORRECTIONS).then(lireCorrections) : null]);
  const F = colonnesFondateur(new FichierCSV(texte).ligne(cle) || {});
  const v = {};
  for (const c of inst.bref.regles[f.genre].champs) v[c] = a(F, c) ? (F[c] === "-" ? "" : F[c]) : f.base[c] ?? "";
  v.relu = F.relu === "oui" ? "oui" : "";
  if (mouillage) {
    const d = new FichierCSV(desc).ligne(cle) || {};
    v.desc_terre = d.terre || "";
    v.desc_relu = d.relu || "";
    const c = corr.lieux[cle] || {};
    for (const k of CHAMPS_LIEU) if (a(c, k)) v[k] = c[k] === null ? "" : String(c[k]);
  }
  return { html: f.html, valeurs: v };
}

// ---- Enregistrer le formulaire : POST /api/bref ----

function description(inst, D, cle, f, valeurs, aujourdhui) { // attributs_mouillages.description
  const ancienne = D.ligne(cle);
  const mouillage = str(a(valeurs, "desc_mouillage") ? valeurs.desc_mouillage : ancienne ? ancienne.mouillage ?? "" : "").trim();
  const terre = str(valeurs.desc_terre ?? "").trim();
  if (!mouillage && !terre) { D.poser(cle, null); return; }
  const changee = !ancienne || ancienne.mouillage !== mouillage || ancienne.terre !== terre;
  D.poser(cle, { lieu: cle, nom: ancienne ? ancienne.nom : valeurs.nom ?? "", mouillage, terre, source: f.empreinte, relu: valeurs.desc_relu ?? "",
    date: changee || !(ancienne && ancienne.date) ? aujourdhui : ancienne.date }, (k) => k);
}

function corrigerLieu(inst, corr, lieu, cle, valeurs, aujourdhui) { // attributs_mouillages.corriger_lieu
  const E = inst.edition, zones = parCle(E.zones);
  const source = (corr.lieux[cle] || {}).nouveau ? null : { ...parCle(E.lieux)[cle], statut_publication: "publie" };
  const avant = verifierLieu(E, lieu, source, zones);
  const apres = verifierLieu(E, { ...lieu, ...Object.fromEntries(CHAMPS_LIEU.filter((k) => a(valeurs, k)).map((k) => [k, valeurs[k]])) }, source, zones);
  if (JSON.stringify(avant) === JSON.stringify(apres)) return false;
  poser(corr, "lieux", cle, apres, source, aujourdhui);
  return true;
}

/** serveur.enregistrer_bref : {k, valeurs} → {relus} ; CSV du genre, descriptions et corrections en un commit. */
export async function enregistrerBref(env, inst, e, aujourdhui) {
  const cle = e.k, valeurs = e.valeurs && typeof e.valeurs === "object" ? e.valeurs : {};
  const chemins = [CORRECTIONS, CSV.mouillage, CSV.port, DESCRIPTIONS];
  return commitFichiers(env, "bref", chemins, async (t) => {
    const corr = lireCorrections(t[CORRECTIONS]);
    const [zonesC, lieuxC] = courants(inst, corr);
    const cible = (cle && (lieuxC[cle] || zonesC[cle])) || null;
    if (!cible) throw erreur("Lieu ou zone inconnu.");
    const genre = cible.type === "port_marina" ? "port" : "mouillage";
    if (!a(inst.bref.index, cle) || inst.bref.index[cle][0] !== genre) throw erreur(`${genre} inconnu : ${cle}`);
    const f = await formulaire(env, inst, cle), R = inst.bref.regles[genre];
    const ligne = {};
    for (const c of R.champs) {
      if (!a(valeurs, c)) continue;
      const v = colonneFondateur(inst, genre, c, valeurs[c], f.auto[c] ?? "");
      if (v) ligne[c] = v;
    }
    const csv = new FichierCSV(t[CSV[genre]]);
    poserLigne(inst, csv, genre, cle, ligne, f);
    const fichiers = { [CSV[genre]]: csv.texte() };
    if (genre === "mouillage") {
      if (a(valeurs, "desc_mouillage") || a(valeurs, "desc_terre")) {
        const D = new FichierCSV(t[DESCRIPTIONS]);
        description(inst, D, cle, f, valeurs, aujourdhui);
        fichiers[DESCRIPTIONS] = D.texte();
      }
      if (CHAMPS_LIEU.some((k) => a(valeurs, k)) && corrigerLieu(inst, corr, lieuxC[cle], cle, valeurs, aujourdhui)) {
        fichiers[CORRECTIONS] = ecrireCorrections(corr);
      }
    }
    return { res: { relus: relus(csv) }, fichiers };
  });
}

// ---- Les cinq services du bandeau d'un port ----

/** attributs_port.services_legacy d'une ligne du fondateur, comme services_port.corrections(). */
export function servicesLegacy(F) {
  const o = {};
  for (const [cle, svc] of Object.entries(LEGACY)) {
    const valeur = ({ sur_place: "oui", absent: "non" })[F[`svc_${svc}`]] || "";
    const t = F[`svc_${svc}_tarif`] || "", tarif = t === "compris" ? "gratuit" : t;
    if (valeur) o[cle] = valeur;
    if (valeur === "oui" && tarif && ["eau", "douches", "toilettes"].includes(cle)) o[`${cle}_tarif`] = tarif;
  }
  return o;
}

const defaut = (inst) => Object.fromEntries(inst.services.map(([cle]) => [cle, ["", ""]]));

/** serveur.services : {auto, fondateur}. */
export async function lireServices(env, inst, cle) {
  const F = colonnesFondateur(new FichierCSV(await lireTexte(env, CSV.port)).ligne(cle ?? "") || {});
  return { auto: inst.services_auto[cle] || defaut(inst), fondateur: servicesLegacy(F) };
}

export function verifierServices(inst, entree) {
  const res = {};
  for (const [cle, , avecTarif] of inst.services) {
    const valeur = a(entree, cle) ? entree[cle] : "", tarif = avecTarif && a(entree, `${cle}_tarif`) ? entree[`${cle}_tarif`] : "";
    if (!VALEURS_SERVICE.includes(valeur) || !TARIFS.includes(tarif)) throw erreur("Valeur de service inconnue.");
    if (valeur) res[cle] = valeur;
    if (tarif) res[`${cle}_tarif`] = tarif;
  }
  return res;
}

/** serveur.enregistrer_services : les choix de l'admin → colonnes svc_* du fondateur (services_ports.run), dans `csv`. */
export function poserServices(inst, csv, cle, choix) {
  const F = colonnesFondateur(csv.ligne(cle) || {});
  const actuel = servicesLegacy(F);
  if (JSON.stringify(Object.entries(choix).sort()) === JSON.stringify(Object.entries(actuel).sort())) return;
  const ligne = { ...F };
  for (const [c, svc] of Object.entries(LEGACY)) { // services_ports.vers_referentiel
    const o = [];
    if (a(choix, c)) o.push([`svc_${svc}`, PRESENCE_LEGACY.get(choix[c]) ?? ""]);
    if (a(choix, `${c}_tarif`) && SERVICES_PONTON.includes(svc)) o.push([`svc_${svc}_tarif`, TARIF_LEGACY.get(choix[`${c}_tarif`]) ?? ""]);
    for (const [k, v] of o) if (v) ligne[k] = v; else delete ligne[k];
  }
  return ligne;
}

/** Le formulaire de l'instantané si `cle` en a un de ce genre (sa ligne du CSV est alors refaite en entier), sinon null. */
export async function formulaireDu(env, inst, cle, genre) {
  const idx = inst.bref.index;
  return a(idx, cle) && idx[cle][0] === genre ? formulaire(env, inst, cle) : null;
}

/** serveur.enregistrer_lieu avec les services d'un port : corrections.json et CSV des ports en un commit → {k, corr}. */
export async function enregistrerLieuServices(env, inst, e, enregistrerLieu, aujourdhui) {
  return commitFichiers(env, "lieu", [CORRECTIONS, CSV.port], async (t) => {
    const corr = lireCorrections(t[CORRECTIONS]);
    const cle = enregistrerLieu(inst, corr, e, aujourdhui);
    const fichiers = { [CORRECTIONS]: ecrireCorrections(corr) };
    if (courants(inst, corr)[1][cle].type === "port_marina") {
      const csv = new FichierCSV(t[CSV.port]);
      const ligne = poserServices(inst, csv, cle, verifierServices(inst, e.services && typeof e.services === "object" ? e.services : {}));
      if (ligne) {
        poserLigne(inst, csv, "port", cle, ligne, await formulaireDu(env, inst, cle, "port"));
        fichiers[CSV.port] = csv.texte();
      }
    }
    return { res: { k: cle, corr }, fichiers };
  });
}

// ---- Écarts des avis : GET /api/ecarts, POST /api/ecart ----

/** serveur.ecarts_avis, à jour : arbitrages lus sur GitHub ; un écart dont la valeur des avis est déjà celle du fondateur
 * (« Adopter » depuis le déploiement, la fiche de l'instantané ne le sait pas encore) n'est plus montré. */
export async function ecartsEnLigne(env, inst) {
  const [avis, att, tm, tp] = await Promise.all([publies(env), lireTexte(env, ARBITRAGES), lireTexte(env, CSV.mouillage), lireTexte(env, CSV.port)]);
  const res = ecartsAvis({ ...score(inst), arbitrages: att ? JSON.parse(att) : {} }, avis);
  const csv = { mouillage: new FichierCSV(tm), port: new FichierCSV(tp) };
  res.ecarts = res.ecarts.filter((x) => {
    const F = inst.fiches[x.k];
    if (!F || x.cle === "etoiles") return true;
    const l = csv[F.genre].ligne(x.k);
    return !(l && (l[x.cle] || "").trim() === str(x.valeur));
  });
  return res;
}

/** serveur.arbitrer : garder (la valeur de la fiche devient celle du fondateur), adopter (celle des avis), attendre. */
export async function arbitrer(env, inst, e) {
  const { k, cle, decision } = e;
  if (!["garder", "adopter", "attendre"].includes(decision)) throw erreur("Décision inconnue.");
  const avis = (await publies(env))[k] || [];
  return commitFichiers(env, "ecart", [CORRECTIONS, ARBITRAGES, CSV.mouillage, CSV.port], async (t) => {
    const corr = lireCorrections(t[CORRECTIONS]);
    const [zonesC, lieuxC] = courants(inst, corr);
    const lieu = (k && (lieuxC[k] || zonesC[k])) || null;
    if (!lieu) throw erreur("Lieu ou zone inconnu.");
    const F = inst.fiches[k];
    const x = F ? ecarts(score(inst), F, avis).find((y) => y.cle === cle) : null;
    if (!x) throw erreur("Cet écart n'existe plus.");
    const fichiers = {};
    if (decision !== "attendre" && cle !== "etoiles") {
      const genre = lieu.type === "port_marina" ? "port" : "mouillage";
      const csv = new FichierCSV(t[CSV[genre]]);
      const ligne = { ...colonnesFondateur(csv.ligne(k) || {}), [cle]: str(decision === "garder" ? x.valeur_fiche : x.valeur) };
      poserLigne(inst, csv, genre, k, ligne, await formulaireDu(env, inst, k, genre));
      fichiers[CSV[genre]] = csv.texte();
    }
    if (decision !== "adopter") {
      const att = t[ARBITRAGES] ? JSON.parse(t[ARBITRAGES]) : {};
      (att[k] ||= {})[cle] = x.n;
      fichiers[ARBITRAGES] = ecrireJSON(att);
    }
    return { res: { ok: true }, fichiers };
  });
}
