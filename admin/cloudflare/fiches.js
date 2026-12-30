// Édition des fiches de l'admin sur Cloudflare (D096, lot 2a) : etl/corrections.py (appliquer, verifier_lieu, verifier_zone,
// poser, ecrire) et etat(), enregistrer_lieu/zone/lignes d'admin/serveur.py, refaits en JS. Les sources (lieux et zones sans
// corrections) viennent de l'instantané du déploiement ; data/admin/corrections.json se lit et s'écrit sur GitHub (main), comme
// le codespace le pousse : chaque enregistrement est un commit, que contenu.yml met en ligne.
import { AsyncLocalStorage } from "node:async_hooks";

import { arrondi } from "./evaluation.js";

export const CHAMPS_LIEU = ["nom", "type", "sous_type", "zone_key", "lat", "lon", "coord_status", "note", "statut_publication",
  "description", "activites", "nature_repere", "zone", "reperes", "autres_noms", "verifiee_le"];
const CHAMPS_ZONE = ["nom", "parent", "texte", "activites"];
const NATURES = ["mouillage", "repere"];
const MIN_SOMMETS = 3;
const MOTS_GENRE = [["ponton", /ponton|dinghy|debarcad|wharf/], ["bouee", /bouee|corps.mort|mooring|coffre/], ["epave", /epave|wreck/],
  ["plongee", /plongee|\bdive|diving/], ["snorkeling", /snorkel|palme/], ["plage", /plage|beach/],
  ["carburant", /carburant|fuel|gazole|gasoil|essence|station/]];
const COORD = ["ok", "approx", "nc"];
const PUBLICATION = ["publie", "brouillon", "archive"];
const RANG = { pays: 0, region: 1, archipel: 2, ile: 3 };
const MAX_NOM = 150, MAX_NOTE = 1000, MAX_TEXTE = 1500;
export const DEPOT = "bbouffard50-crypto/portolea", FICHIER = "data/admin/corrections.json";

const erreur = (m) => new RangeError(m);
// D142 : le jour où le fondateur a vérifié la fiche contre ses sources (AAAA-MM-JJ), ou rien
const dateIso = (v) => {
  if (!v) return null;
  if (!/^\d{4}-\d{2}-\d{2}$/.test(v) || Number.isNaN(Date.parse(v))) throw erreur("Date de vérification invalide (AAAA-MM-JJ).");
  return v;
};
const longueur = (t) => [...t].length; // len() de Python : en caractères, pas en unités UTF-16
const vide = (v) => v === null || v === undefined;

// ---- corrections.py ----

export function lireCorrections(texte) {
  const c = texte ? JSON.parse(texte) : {};
  return { lieux: c.lieux || {}, zones: c.zones || {}, a_rattacher: c.a_rattacher || [], rattachements: c.rattachements || {},
    traces_ignorees: c.traces_ignorees || [] };
}

/** json.dumps(corr, ensure_ascii=False, indent=1, sort_keys=True) + "\n" : le même texte que le Python, octet pour octet. */
export function ecrireCorrections(corr) {
  const trier = (x) => (Array.isArray(x) ? x.map(trier) : x && typeof x === "object"
    ? Object.fromEntries(Object.keys(x).sort().map((k) => [k, trier(x[k])])) : x);
  // Coordonnées : le Python les écrit en float (round()), donc « -61.0 » et non « -61 ».
  const FLOAT = "\u0000float:";
  const flottants = (x, coordonnee) => (Array.isArray(x) ? x.map((v) => flottants(v, coordonnee))
    : x && typeof x === "object" ? Object.fromEntries(Object.entries(x).map(([k, v]) => [k, flottants(v, ["lat", "lon", "zone"].includes(k))]))
      : coordonnee && typeof x === "number" && Number.isInteger(x) ? `${FLOAT}${x}` : x);
  return JSON.stringify(trier(flottants(corr, false)), null, 1).replace(/"\\u0000float:(-?\d+)"/g, "$1.0") + "\n";
}

export function appliquer(zones, lieux, corr) {
  const z = zones.map((x) => {
    const c = corr.zones[x.ext_key] || {};
    return { ...x, nom_url: x.nom, ...Object.fromEntries(Object.entries(c).filter(([k]) => CHAMPS_ZONE.includes(k))) };
  });
  const res = lieux.map((lieu) => {
    const c = corr.lieux[lieu.ext_key];
    const x = { ...lieu, nom_url: lieu.nom, statut_publication: "publie" };
    if (c) Object.assign(x, Object.fromEntries(Object.entries(c).filter(([k]) => CHAMPS_LIEU.includes(k))));
    return x;
  });
  for (const [cle, c] of Object.entries(corr.lieux)) {
    if (c.nouveau) res.push({ ext_key: cle, ...Object.fromEntries(CHAMPS_LIEU.map((k) => [k, c[k] ?? null])), nom_url: c.nom, source: "Portolea" });
  }
  return [z, res];
}

export function nouvelleCle() {
  return `portolea/${crypto.randomUUID().replace(/-/g, "").slice(0, 8)}`;
}

function texte(valeur, maximum, libelle) {
  const t = String(valeur ?? "").trim();
  if (longueur(t) > maximum) throw erreur(`${libelle} : ${maximum} caractères au plus.`);
  return t || null;
}

function nombre(valeur) { // float() de Python
  if (typeof valeur === "number") return valeur;
  if (typeof valeur === "boolean") return Number(valeur);
  if (typeof valeur === "string" && /^\s*[+-]?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?\s*$/.test(valeur)) return Number(valeur);
  return null;
}

const flottant = (v) => (Number.isInteger(v) ? v.toFixed(1) : String(v)); // str(float) de Python

const dansAxe = (v, lo, hi) => (lo <= v && v <= hi) || (hi > 180 && lo <= v + 360 && v + 360 <= hi); // bassin.dans_axe : antiméridien

const contient = (emprise, lat, lon) => dansAxe(lat, ...emprise.lat) && dansAxe(lon, ...emprise.lon);

function coord(edition, valeur, axe) {
  const v = nombre(valeur);
  if (v === null) throw erreur("Latitude et longitude en degrés décimaux, ou statut « sans position ».");
  const emprises = Object.values(edition.bassins);
  if (!(emprises.length ? emprises : [{ lat: [-90, 90], lon: [-180, 180] }]).some((e) => dansAxe(v, ...e[axe]))) { // l'emprise d'un des bassins
    const [lo, hi] = edition.bbox[axe];
    throw erreur(`${axe === "lat" ? "Latitude" : "Longitude"} ${flottant(v)} hors de la zone couverte (${flottant(lo)} à ${flottant(hi)}).`);
  }
  return arrondi(v, 7);
}

/** corrections._point : [lon, lat] dans l'emprise d'un bassin, les deux axes ensemble (coord() les contrôle un par un :
 * 10° E, 50° N a la longitude de la Méditerranée et la latitude de l'Atlantique, sans être dans aucun bassin). */
function point(edition, lon, lat) {
  [lon, lat] = [coord(edition, lon, "lon"), coord(edition, lat, "lat")];
  const emprises = Object.values(edition.bassins);
  if (emprises.length && !emprises.some((e) => contient(e, lat, lon))) throw erreur(`Position ${flottant(lat)}, ${flottant(lon)} hors des bassins couverts.`);
  return [lon, lat];
}

export function anneau(edition, valeur) {
  if (!Array.isArray(valeur) || valeur.some((p) => !Array.isArray(p) || p.length !== 2)) throw erreur("Zone : une liste de sommets [longitude, latitude].");
  const sommets = valeur.map(([lon, lat]) => point(edition, lon, lat));
  if (sommets.length > 1 && sommets[0][0] === sommets.at(-1)[0] && sommets[0][1] === sommets.at(-1)[1]) sommets.pop();
  if (sommets.length < MIN_SOMMETS) throw erreur(`Zone : au moins ${MIN_SOMMETS} sommets.`);
  return sommets;
}

export function zone(edition, valeur) {
  if (!valeur || (Array.isArray(valeur) && !valeur.length)) return null;
  if (!Array.isArray(valeur)) throw erreur("Zone : une liste de sommets [longitude, latitude].");
  const anneaux = Array.isArray(valeur[0]) && valeur[0].length && Array.isArray(valeur[0][0]) ? valeur : [valeur];
  return anneaux.map((a) => anneau(edition, a));
}

export function ponton(edition, valeur) {
  if (!valeur || (Array.isArray(valeur) && !valeur.length)) return null;
  if (!Array.isArray(valeur) || valeur.length !== 2) throw erreur("Ponton : un point [longitude, latitude].");
  return point(edition, valeur[0], valeur[1]);
}

export function genreRepere(nom) {
  const t = String(nom || "").normalize("NFD").replace(/\p{Mn}/gu, "").toLowerCase();
  return (MOTS_GENRE.find(([, motif]) => motif.test(t)) || ["repere"])[0];
}

export function reperes(edition, valeur) {
  if (!valeur || (Array.isArray(valeur) && !valeur.length)) return null;
  if (!Array.isArray(valeur) || valeur.some((r) => !r || typeof r !== "object" || Array.isArray(r))) throw erreur("Repères : une liste de {nom, genre, lon, lat}.");
  return valeur.map((r) => {
    const genre = r.genre || genreRepere(r.nom);
    if (!Object.hasOwn(edition.genres_repere, genre)) throw erreur(`Genre de repère inconnu : ${genre}.`);
    const [lon, lat] = ponton(edition, [r.lon, r.lat]);
    return { nom: texte(r.nom, MAX_NOM, "Nom du repère") || edition.genres_repere[genre], genre, lon, lat };
  });
}

function centroideAnneau(a) {
  let aire = 0.0, cx = 0.0, cy = 0.0;
  for (let i = 0; i < a.length; i++) {
    const [x1, y1] = a[i], [x2, y2] = a[(i + 1) % a.length];
    const d = x1 * y2 - x2 * y1;
    aire += d; cx += (x1 + x2) * d; cy += (y1 + y2) * d;
  }
  if (Math.abs(aire) < 1e-12) return [0.0, a.reduce((s, p) => s + p[1], 0) / a.length, a.reduce((s, p) => s + p[0], 0) / a.length];
  return [aire / 2, cy / (3 * aire), cx / (3 * aire)];
}

export function centroide(z) {
  const parts = z.map(centroideAnneau);
  const total = parts.reduce((s, [a]) => s + Math.abs(a), 0);
  if (total < 1e-12) {
    const pts = z.flat();
    return [arrondi(pts.reduce((s, p) => s + p[1], 0) / pts.length, 7), arrondi(pts.reduce((s, p) => s + p[0], 0) / pts.length, 7)];
  }
  return [arrondi(parts.reduce((s, [a, la]) => s + Math.abs(a) * la, 0) / total, 7), arrondi(parts.reduce((s, [a, , lo]) => s + Math.abs(a) * lo, 0) / total, 7)];
}

function activites(edition, valeur) {
  const choisies = valeur || [];
  const connues = edition.activites.map((a) => a[0]);
  if (!Array.isArray(choisies) || choisies.some((a) => !connues.includes(a))) throw erreur("Activité inconnue.");
  const r = connues.filter((a) => choisies.includes(a));
  return r.length ? r : null;
}

export function verifierLieu(edition, entree, source, zones) {
  const nom = texte(entree.nom, MAX_NOM, "Nom");
  if (!nom) throw erreur("Le nom est obligatoire.");
  const sousType = entree.sous_type || null;
  const types = Object.fromEntries(edition.types);
  let type;
  if (source && sousType === source.sous_type) type = source.type;
  else if (sousType !== null && Object.hasOwn(types, sousType)) type = types[sousType];
  else throw erreur("Type inconnu.");
  if (!Object.hasOwn(zones, entree.zone_key ?? "")) throw erreur("Île ou zone inconnue.");
  let statut = entree.coord_status;
  if (!COORD.includes(statut)) throw erreur("Statut de position inconnu.");
  let [lat, lon] = statut === "nc" ? [null, null] : [coord(edition, entree.lat, "lat"), coord(edition, entree.lon, "lon")];
  if (!PUBLICATION.includes(entree.statut_publication)) throw erreur("Statut de publication inconnu.");
  const nature = entree.nature_repere || null;
  if (nature !== null && !NATURES.includes(nature)) throw erreur("Nature du repère inconnue : « mouillage » ou « repere ».");
  const z = zone(edition, entree.zone);
  let r = reperes(edition, entree.reperes);
  if (r === null && entree.ponton && !(Array.isArray(entree.ponton) && !entree.ponton.length)) {
    [lon, lat] = ponton(edition, entree.ponton); // comme corrections.py, qui réutilise lon, lat : le lieu prend le point du ponton
    r = [{ nom: edition.genres_repere.ponton, genre: "ponton", lon, lat }];
  }
  if (z && nature !== "repere" && type === "mouillage") {
    [lat, lon] = centroide(z);
    statut = "ok";
  }
  const cles = edition.pays_bassins[entree.zone_key.split("/")[0]] ?? [];
  if (cles.length && lat !== null && !cles.some((c) => contient(edition.bassins[c], lat, lon))) { // D109, D114 : un des bassins de son pays
    throw erreur(`Position ${flottant(lat)}, ${flottant(lon)} hors des bassins de ce pays (${cles.join(", ")}).`);
  }
  if (lat !== null) point(edition, lon, lat); // un pays sans bassin déclaré : au moins dans un des bassins
  return { nom, type, sous_type: sousType, zone_key: entree.zone_key, lat, lon, coord_status: statut, note: texte(entree.note, MAX_NOTE, "Note"),
    statut_publication: entree.statut_publication, description: texte(entree.description, MAX_TEXTE, "Description"),
    activites: activites(edition, entree.activites), nature_repere: nature, zone: z, reperes: r, verifiee_le: dateIso(entree.verifiee_le) };
}

export function verifierZone(edition, entree, z, zones) {
  const t = texte(entree.texte, MAX_TEXTE, "Texte de présentation");
  const a = activites(edition, entree.activites);
  if (z.niveau === "pays") return { nom: z.nom, parent: null, texte: t, activites: a };
  const nom = texte(entree.nom, MAX_NOM, "Nom");
  if (!nom) throw erreur("Le nom est obligatoire.");
  const parent = Object.hasOwn(zones, entree.parent ?? "") ? zones[entree.parent] : null;
  if (!parent || parent.pays !== z.pays || RANG[parent.niveau] >= RANG[z.niveau]) {
    throw erreur("Rattachement impossible : choisir un pays, une région ou un archipel plus large, du même pays.");
  }
  return { nom, parent: parent.ext_key, texte: t, activites: a };
}

function egal(a, b) {
  a = a ?? null; b = b ?? null;
  if (typeof a === "number" && typeof b === "number") return Math.abs(a - b) < 1e-7 || a === b;
  if (Array.isArray(a) && Array.isArray(b)) return a.length === b.length && a.every((x, i) => egal2(x, b[i]));
  if (a && b && typeof a === "object" && typeof b === "object" && !Array.isArray(a) && !Array.isArray(b)) return egal2(a, b);
  return a === b;
}
function egal2(a, b) { // == de Python dans une liste ou un dict : nombres exacts
  if (Array.isArray(a) && Array.isArray(b)) return a.length === b.length && a.every((x, i) => egal2(x, b[i]));
  if (a && b && typeof a === "object" && typeof b === "object") {
    const ka = Object.keys(a), kb = Object.keys(b);
    return ka.length === kb.length && ka.every((k) => k in b && egal2(a[k], b[k]));
  }
  return (a ?? null) === (b ?? null);
}

export function poser(corr, rubrique, cle, valeurs, source, aujourdhui) {
  if (source === null) {
    corr[rubrique][cle] = { ...valeurs, nouveau: true, modifie_le: aujourdhui };
    return;
  }
  const ecart = Object.fromEntries(Object.entries(valeurs).filter(([k, v]) => !egal(v, source[k])));
  if (Object.keys(ecart).length) corr[rubrique][cle] = { ...ecart, modifie_le: aujourdhui };
  else delete corr[rubrique][cle];
}

// ---- serveur.py : etat(), preparer_*, enregistrer_* ----

const PAR_CLE = new WeakMap(); // une table par liste (les listes de l'instantané ne changent pas : calculée une fois)
export const parCle = (t) => {
  if (!PAR_CLE.has(t)) PAR_CLE.set(t, Object.fromEntries(t.map((x) => [x.ext_key, x])));
  return PAR_CLE.get(t);
};
const nomZone = (edition, z) => (z.niveau === "pays" ? edition.pays[z.pays] : z.nom);

const ligneEtat = (E, corr) => (x) => ({ k: x.ext_key, nom: x.nom, type: x.type, sous_type: x.sous_type || "", zone: x.zone_key, lat: x.lat ?? null,
      lon: x.lon ?? null, coord: x.coord_status, note: x.note || "", pub: x.statut_publication,
      url: x.statut_publication === "publie" ? E.chemins_lieux[x.ext_key] ?? null : null, // donnees.charger : publiés seulement
      description: x.description || "", activites: x.activites || [], nature: x.nature_repere || "", polygone: x.zone || [],
      reperes: x.reperes || [], modifie_le: (corr.lieux[x.ext_key] || {}).modifie_le ?? null, verifiee_le: x.verifiee_le ?? null });

export function etat(inst, corr) {
  const E = inst.edition;
  const [zones, lieux] = appliquer(E.zones, E.lieux, corr);
  return {
    lieux: lieux.map(ligneEtat(E, corr)),
    zones: zones.map((z) => ({ k: z.ext_key, nom: nomZone(E, z), niveau: z.niveau, pays: z.pays, parent: z.parent, texte: z.texte || "",
      activites: z.activites || [], url: E.chemins_zones[z.ext_key], modifie_le: (corr.zones[z.ext_key] || {}).modifie_le ?? null })),
    types: E.types, libelles: E.libelles,
    services: inst.services,
    agent: false, // « Compléter avec l'agent » : `claude` sur le Mac ou le codespace seulement (D096), le bouton est caché
    activites: E.activites, site: inst.site, a_rattacher: corr.a_rattacher,
  };
}

// /api/etat en texte, sous les 10 ms de calcul d'un Worker gratuit : la ligne JSON d'un lieu sans correction est préparée une
// fois par instance (prechauffer, au démarrage) ; seuls les lieux corrigés sont recalculés à chaque requête.
const LIGNES = new WeakMap();
export function prechauffer(inst) {
  if (!LIGNES.has(inst)) {
    const vide = { lieux: {}, zones: {} }, f = ligneEtat(inst.edition, vide);
    LIGNES.set(inst, new Map(inst.edition.lieux.map((x) => [x.ext_key, JSON.stringify(f({ ...x, statut_publication: "publie" }))])));
  }
  return LIGNES.get(inst);
}

export function etatTexte(inst, corr) {
  const E = inst.edition, lignes = prechauffer(inst), f = ligneEtat(E, corr);
  const morceaux = E.lieux.map((lieu) => {
    const c = corr.lieux[lieu.ext_key];
    if (!c) return lignes.get(lieu.ext_key);
    return JSON.stringify(f({ ...lieu, nom_url: lieu.nom, statut_publication: "publie",
      ...Object.fromEntries(Object.entries(c).filter(([k]) => CHAMPS_LIEU.includes(k))) }));
  });
  for (const [cle, c] of Object.entries(corr.lieux)) {
    if (c.nouveau) morceaux.push(JSON.stringify(f({ ext_key: cle, ...Object.fromEntries(CHAMPS_LIEU.map((k) => [k, c[k] ?? null])) })));
  }
  const { lieux, ...reste } = etat({ ...inst, edition: { ...E, lieux: [] } }, { ...corr, lieux: {} });
  return `{"lieux":[${morceaux.join(",")}],${JSON.stringify(reste).slice(1)}`;
}

export function preparerLieu(inst, entree, corr, courants) {
  const E = inst.edition, sources = parCle(E.lieux);
  let cle = entree.k, source;
  if (!cle) { cle = nouvelleCle(); source = null; }
  else if (Object.hasOwn(sources, cle)) source = { ...sources[cle], statut_publication: "publie" };
  else if ((corr.lieux[cle] || {}).nouveau) source = null;
  else throw erreur("Lieu inconnu.");
  const cour = courants[cle] || {};
  const e = { ...Object.fromEntries(["description", "activites", "zone", "reperes", "verifiee_le"].map((k) => [k, cour[k] ?? null])), ...entree };
  return [cle, verifierLieu(E, e, source, parCle(E.zones)), source];
}

export function preparerZone(inst, entree, courantes) {
  const zones = parCle(inst.edition.zones);
  const cle = entree.k;
  if (!Object.hasOwn(zones, cle ?? "")) throw erreur("Zone inconnue.");
  const e = { activites: courantes[cle].activites ?? null, ...entree };
  return [cle, verifierZone(inst.edition, e, zones[cle], zones), zones[cle]];
}

export const courants = (inst, corr) => appliquer(inst.edition.zones, inst.edition.lieux, corr).map(parCle);

export function enregistrerLieu(inst, corr, entree, aujourdhui) {
  const [, lieux] = courants(inst, corr);
  const [cle, valeurs, source] = preparerLieu(inst, entree, corr, lieux);
  poser(corr, "lieux", cle, valeurs, source, aujourdhui);
  return cle;
}

export function enregistrerZone(inst, corr, entree, aujourdhui) {
  const [zones] = courants(inst, corr);
  const [cle, valeurs, source] = preparerZone(inst, entree, zones);
  poser(corr, "zones", cle, valeurs, source, aujourdhui);
  return cle;
}

export function enregistrerLignes(inst, corr, entree, aujourdhui) {
  const [zones, lieux] = courants(inst, corr);
  const aPoser = [], erreurs = [];
  for (const [rubrique, lignes] of [["lieux", entree.lieux || []], ["zones", entree.zones || []]]) {
    for (const ligne of lignes) {
      try {
        aPoser.push([rubrique, ...(rubrique === "lieux" ? preparerLieu(inst, ligne, corr, lieux) : preparerZone(inst, ligne, zones))]);
      } catch (err) {
        if (!(err instanceof RangeError)) throw err;
        erreurs.push(`${ligne.nom || ligne.k} : ${err.message}`);
      }
    }
  }
  if (erreurs.length) throw erreur(erreurs.join(" "));
  for (const [rubrique, cle, valeurs, source] of aPoser) poser(corr, rubrique, cle, valeurs, source, aujourdhui);
  return aPoser.length;
}

// ---- GitHub : data/admin/corrections.json sur main ----

const b64 = { // base64 d'un texte UTF-8, dans les deux sens
  vers: (t) => { const o = new TextEncoder().encode(t); let s = ""; for (let i = 0; i < o.length; i += 0x8000) s += String.fromCharCode(...o.subarray(i, i + 0x8000)); return btoa(s); },
  depuis: (b) => { const s = atob(b.replace(/\s/g, "")), o = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) o[i] = s.charCodeAt(i); return new TextDecoder().decode(o); },
};

export class ErreurGitHub extends Error {}

const BRUT = { absent: true, brut: true, headers: { Accept: "application/vnd.github.raw+json" } }; // le texte, sans base64 ni JSON

/** Branche d'essai du robot de vérification (worker.js) : toute lecture et toute écriture de main y sont redirigées. */
export const ESSAI = new AsyncLocalStorage();
export function versEssai(branche, chemin, options) {
  chemin = chemin.replace(/([?&]ref=)main\b/, `$1${branche}`).replace(/^\/git\/(refs?)\/heads\/main$/, `/git/$1/heads/${branche}`);
  const body = typeof options.body === "string" ? options.body.replace(/"branch":"main"/g, `"branch":${JSON.stringify(branche)}`) : options.body;
  if ((options.method || "GET") !== "GET" && /heads\/main|"branch":"main"/.test(chemin + (body || ""))) throw new ErreurGitHub("Robot : écriture sur main refusée.");
  return [chemin, { ...options, body }];
}

export async function github(env, chemin, options = {}) {
  if (!env.GITHUB_JETON) throw new ErreurGitHub("Jeton GitHub manquant (secret GITHUB_JETON).");
  const essai = ESSAI.getStore();
  if (essai) [chemin, options] = versEssai(essai, chemin, options);
  const r = await fetch(`https://api.github.com/repos/${DEPOT}${chemin}`, { ...options, headers: { Authorization: `Bearer ${env.GITHUB_JETON}`,
    Accept: "application/vnd.github+json", "User-Agent": "portolea-admin", "X-GitHub-Api-Version": "2022-11-28", ...(options.headers || {}) } });
  if (r.status === 409 || r.status === 422) return { conflit: true };
  if (r.status === 404 && options.absent) return null;
  if (r.status === 401) throw new ErreurGitHub("GitHub refuse le jeton (expiré ?) : recréez-le, docs/ADMIN.md « Admin sur Cloudflare ».");
  if (!r.ok) throw new ErreurGitHub(`GitHub répond ${r.status} : ${(await r.text()).slice(0, 200)}`);
  return options.brut ? r.text() : r.json();
}

/** medias.ecrire / json.dumps(..., ensure_ascii=False, indent=1, sort_keys=True) + "\n" (sans règle de coordonnées). */
export function ecrireJSON(x) {
  const trier = (v) => (Array.isArray(v) ? v.map(trier) : v && typeof v === "object"
    ? Object.fromEntries(Object.keys(v).sort().map((k) => [k, trier(v[k])])) : v);
  return JSON.stringify(trier(x), null, 1) + "\n";
}

/** Un fichier JSON du dépôt (main) : {donnees, sha} ; un fichier absent vaut {}. */
export async function lireJSON(env, chemin) {
  const r = await github(env, `/contents/${chemin}?ref=main`);
  return { donnees: JSON.parse(b64.depuis(r.content)), sha: r.sha };
}

/** Lit `chemin`, applique `modifier_(donnees)` (peut être async), écrit le commit ; si quelqu'un a poussé entre-temps,
 * recommence une fois. Rien de changé : pas de commit. */
export async function modifierJSON(env, chemin, quoi, modifier_, lireTexte = JSON.parse, ecrire = ecrireJSON) {
  for (let essai = 0; essai < 2; essai++) {
    const r0 = await github(env, `/contents/${chemin}?ref=main`);
    const donnees = lireTexte(b64.depuis(r0.content));
    const avant = ecrire(donnees);
    const res = await modifier_(donnees);
    const apres = ecrire(donnees);
    if (apres === avant) return { res, donnees };
    const r = await github(env, `/contents/${chemin}`, { method: "PUT", body: JSON.stringify({ message: `Admin en ligne : ${quoi}`,
      content: b64.vers(apres), sha: r0.sha, branch: "main" }) });
    if (!r.conflit) return { res, donnees };
  }
  throw new ErreurGitHub(`${chemin} a changé deux fois pendant l'enregistrement : réessayez.`);
}

/** Plusieurs fichiers du dépôt en un seul commit (API Git de GitHub) : lit `chemins` sur main (null : absent), puis
 * `fn({chemin: texte})` renvoie {res, fichiers: {chemin: nouveau texte}} ; seuls les fichiers changés partent. Si main a bougé
 * entre-temps, tout est relu et recommencé une fois. */
export async function commitFichiers(env, quoi, chemins, fn) {
  for (let essai = 0; essai < 2; essai++) {
    const base = (await github(env, "/git/ref/heads/main")).object.sha;
    const lus = await Promise.all(chemins.map((c) => github(env, `/contents/${c}?ref=${base}`, BRUT)));
    const textes = Object.fromEntries(chemins.map((c, i) => [c, lus[i]]));
    const { res, fichiers = {} } = await fn({ ...textes });
    const changes = Object.entries(fichiers).filter(([c, x]) => x !== null && x !== undefined && x !== textes[c]);
    if (!changes.length) return res;
    const arbre = (await github(env, `/git/commits/${base}`)).tree.sha;
    const tree = await Promise.all(changes.map(async ([path, content]) => (typeof content === "object" // {base64} : un fichier binaire
      ? { path, mode: "100644", type: "blob", sha: (await github(env, "/git/blobs", { method: "POST", body: JSON.stringify({ content: content.base64, encoding: "base64" }) })).sha }
      : { path, mode: "100644", type: "blob", content })));
    const t = await github(env, "/git/trees", { method: "POST", body: JSON.stringify({ base_tree: arbre, tree }) });
    const c = await github(env, "/git/commits", { method: "POST", body: JSON.stringify({ message: `Admin en ligne : ${quoi}`, tree: t.sha, parents: [base] }) });
    const m = await github(env, "/git/refs/heads/main", { method: "PATCH", body: JSON.stringify({ sha: c.sha, force: false }) });
    if (!m.conflit) return res;
  }
  throw new ErreurGitHub("Le dépôt a changé deux fois pendant l'enregistrement : réessayez.");
}

/** Un fichier texte de main (ou d'une autre branche), ou null s'il n'existe pas. */
export async function lireTexte(env, chemin, branche = "main") {
  return github(env, `/contents/${chemin}?ref=${branche}`, BRUT);
}

export async function lire(env) {
  const r = await github(env, `/contents/${FICHIER}?ref=main`);
  return { corr: lireCorrections(b64.depuis(r.content)), sha: r.sha };
}

/** data/admin/corrections.json : `modifier_(corr)`, puis le commit (modifierJSON). */
export async function modifier(env, quoi, modifier_) {
  const { res, donnees } = await modifierJSON(env, FICHIER, quoi, modifier_, lireCorrections, ecrireCorrections);
  return { res, corr: donnees };
}
