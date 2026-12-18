// Sources d'une fiche dans l'admin en ligne : la même logique que admin/sources_lieu.py, sur GitHub (un commit par geste).
// Sous les 10 ms de calcul d'un Worker gratuit : ni le CSV (300 Ko) ni l'état de la surveillance (500 Ko) ne sont lus en
// entier ; seules les lignes et les entrées des adresses de la fiche le sont.

import { FichierCSV, ecrireCSV, lignesCSV } from "./csv.js";
import { commitFichiers, github, parCle, lireCorrections, lireTexte } from "./fiches.js";

const SOURCES = "data/review/sources-reference.csv", RECHERCHE = "data/review/sources-reference-recherche.csv";
const CORRECTIONS = "data/admin/corrections.json";
export const GENRES = ["port", "tourisme", "evenements", "administration", "commune", "parc", "plongee", "mer", "meteo", "douane",
  "document", "zmel", "sante", "prefecture", "ile", "web"];
const AJOUTEE = "Ajoutée par le fondateur dans l'admin";
const URL_OK = /^https?:\/\/[^\s"'<>]+\.[^\s"'<>]+$/;
const EXTRAIT = 300;
const erreur = (m) => new RangeError(m);
const sansBarre = (u) => u.replace(/\/+$/, "");
const objet = (colonnes, r) => Object.fromEntries(colonnes.map((c, j) => [c, j < r.length ? r[j] : null]));

/** Ordre de etl/sources_reference.py : (niveau != pays, niveau != ile, cle, genre, url), comparé comme un tuple Python. */
const rang = (x) => [x.niveau !== "pays", x.niveau !== "ile", x.cle, x.genre, x.url];
function compare(a, b) {
  for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) return a[i] < b[i] ? -1 : 1;
  return 0;
}

/** Les lignes (indice, objet) du fichier dont une des clés est dans `cles`, sans lire les autres. */
function lignesDe(f, cles) {
  const voulues = new Set(cles), o = [];
  for (let i = 1; i < f.lignes.length; i++) {
    const r = f.lignes[i];
    if (![...voulues].some((c) => r.includes(c))) continue; // filtre grossier avant de lire la ligne
    const x = objet(f.colonnes, lignesCSV(r)[0]);
    if (voulues.has(x.cle)) o.push([i, x]);
  }
  return o;
}

/** L'entrée d'une adresse dans l'état de la surveillance (texte de json.dumps), sans lire les 500 Ko. */
export function suivi(etat, url) {
  const res = { vu: null, code: null, prochain: null, change: null, changement: null };
  if (!etat) return res;
  const cle = JSON.stringify(url);
  const debut = etat.indexOf(`${cle}:{`);
  if (debut >= 0) { // une page : {intervalle, echecs, vu, code, empreintes: [...], prochain, change, v}, sans objet imbriqué
    const p = JSON.parse(etat.slice(debut + cle.length + 1, etat.indexOf("}", debut) + 1));
    Object.assign(res, { vu: p.vu ?? null, code: p.code ?? null, prochain: p.prochain ?? null, change: p.change ?? null });
  }
  const liste = etat.indexOf('"changements":[');
  for (let i = liste < 0 ? -1 : etat.indexOf(`"url":${cle},`, liste); i >= 0; i = etat.indexOf(`"url":${cle},`, i + 1)) {
    const c = JSON.parse(objetAutour(etat, i));
    if (c.url === url && (!res.changement || c.date > res.changement.date)) {
      res.changement = { date: c.date, extrait: [...((c.extraits || [""])[0] || "")].slice(0, EXTRAIT).join("") };
    }
  }
  return res;
}

/** Le texte de l'objet JSON qui contient la position `i` (chaînes comprises). */
function objetAutour(t, i) {
  let debut = t.lastIndexOf('{"date":', i);
  let n = 0, chaine = false;
  for (let j = debut; j < t.length; j++) {
    const c = t[j];
    if (chaine) { if (c === "\\") j++; else if (c === '"') chaine = false; continue; }
    if (c === '"') chaine = true;
    else if (c === "{" || c === "[") n++;
    else if (c === "}" || c === "]") { n--; if (n === 0) return t.slice(debut, j + 1); }
  }
  throw new SyntaxError("État de la surveillance illisible.");
}

/** sources_lieu.lire : les adresses des clés (la fiche, puis ses zones, puis son pays), dans cet ordre. */
export function lireSources(texteCSV, etat, cles) {
  const f = new FichierCSV(texteCSV || "");
  const ordre = new Map(cles.map((c, i) => [c, i]));
  return lignesDe(f, cles).map(([, x]) => x)
    .sort((a, b) => ordre.get(a.cle) - ordre.get(b.cle) || compare([a.genre, a.url], [b.genre, b.url]))
    .map((x) => ({ niveau: x.niveau, cle: x.cle, genre: x.genre, url: x.url, origine: x.origine, statut: x.statut, vu_le: x.vu_le,
      ...suivi(etat, x.url) }));
}

const lireEtat = (env) => github(env, "/contents/surveillance/etat.json?ref=donnees",
  { absent: true, brut: true, headers: { Accept: "application/vnd.github.raw+json" } });

export async function lire(env, cles) {
  const [texte, etat] = await Promise.all([lireTexte(env, SOURCES), lireEtat(env)]);
  return { sources: lireSources(texte, etat, cles) };
}

/** sources_lieu.cible : (niveau, nom) d'une fiche ou d'une zone, corrections comprises (sans appliquer() à tous les lieux). */
function cible(inst, corr, cle) {
  const lieux = parCle(inst.edition.lieux), zones = parCle(inst.edition.zones);
  const c = Object.hasOwn(corr.lieux, cle) ? corr.lieux[cle] : null;
  if (Object.hasOwn(lieux, cle) || c?.nouveau) return ["lieu", c?.nom ?? lieux[cle].nom];
  if (Object.hasOwn(zones, cle)) {
    const z = zones[cle];
    return z.niveau === "pays" ? ["pays", inst.edition.pays[z.pays]] : ["ile", (Object.hasOwn(corr.zones, cle) && corr.zones[cle].nom) || z.nom];
  }
  throw erreur("Lieu ou zone inconnu.");
}

/** sources_lieu.agir sur les textes des deux CSV : {sources, recherche} réécrits (null : inchangé). */
export function agirTextes(inst, corr, textes, entree, aujourdhui) {
  const { action } = entree, cle = entree.cle || "", url = String(entree.url || "").trim();
  const [niveau, nom] = cible(inst, corr, cle);
  if (!URL_OK.test(url) || url.length > 500) throw erreur("Adresse invalide : elle commence par http:// ou https://.");
  const f = new FichierCSV(textes.sources);
  const meme = lignesDe(f, [cle]).filter(([, x]) => sansBarre(x.url) === sansBarre(url));
  const memeRecherche = (r) => lignesDe(r, [cle]).filter(([, x]) => sansBarre(x.url) === sansBarre(url)).map(([i]) => i);
  let recherche = null;
  if (action === "ajouter") {
    const genre = entree.genre;
    if (!GENRES.includes(genre)) throw erreur("Genre inconnu.");
    if (meme.length) throw erreur("Cette adresse est déjà dans la liste.");
    const neuve = { niveau, cle, nom, genre, url, origine: "recherche", statut: "valide", code: "", cite_le_lieu: "", vu_le: "" };
    let bas = 1, haut = f.lignes.length; // première ligne de rang plus grand : le fichier est trié (recherche dichotomique)
    while (bas < haut) {
      const m = (bas + haut) >> 1;
      if (compare(rang(objet(f.colonnes, lignesCSV(f.lignes[m])[0])), rang(neuve)) > 0) haut = m; else bas = m + 1;
    }
    f.lignes.splice(bas, 0, ecrireCSV(f.colonnes, [neuve]).split("\r\n").slice(1, -1).join("\r\n"));
    const r = new FichierCSV(textes.recherche);
    r.lignes.push(ecrireCSV(r.colonnes, [{ niveau, cle, nom, genre, url, justification: AJOUTEE, trouve_le: aujourdhui }])
      .split("\r\n").slice(1, -1).join("\r\n"));
    recherche = r.texte();
  } else if (!meme.length) {
    throw erreur("Adresse absente de la liste.");
  } else if (action === "retirer") {
    if (meme[0][1].origine !== "recherche") throw erreur("Adresse trouvée par l'inventaire : elle reviendrait. Choisissez « Ne plus suivre ».");
    for (const [i] of meme.reverse()) f.lignes.splice(i, 1);
    const r = new FichierCSV(textes.recherche);
    for (const i of memeRecherche(r).reverse()) r.lignes.splice(i, 1);
    recherche = r.texte();
  } else if (action === "ne_plus_suivre" || action === "suivre") {
    for (const [i, x] of meme) {
      f.lignes[i] = ecrireCSV(f.colonnes, [{ ...x, statut: action === "suivre" ? "valide" : "ecarte" }]).split("\r\n").slice(1, -1).join("\r\n");
    }
  } else {
    throw erreur("Action inconnue.");
  }
  return { sources: f.texte(), recherche };
}

export async function agir(env, inst, entree, aujourdhui) {
  const cles = Array.isArray(entree.cles) && entree.cles.length ? entree.cles.map(String) : [String(entree.cle || "")];
  const texte = await commitFichiers(env, `source « ${String(entree.url || "").slice(0, 80)} » (${entree.action})`,
    [SOURCES, RECHERCHE, CORRECTIONS], (t) => {
      const r = agirTextes(inst, lireCorrections(t[CORRECTIONS]), { sources: t[SOURCES], recherche: t[RECHERCHE] }, entree, aujourdhui);
      return { res: r.sources, fichiers: { [SOURCES]: r.sources, [RECHERCHE]: r.recherche } };
    });
  return { sources: lireSources(texte, await lireEtat(env), cles) };
}
