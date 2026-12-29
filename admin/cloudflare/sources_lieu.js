// Sources d'une fiche dans l'admin en ligne : la même logique que admin/sources_lieu.py, sur GitHub (un commit par geste).
// Sous les 10 ms de calcul d'un Worker gratuit : ni le CSV (400 Ko) ni l'état de la surveillance (1 Mo) ne sont lus en JSON ou
// champ par champ ; seules les lignes et les entrées des adresses de la fiche le sont.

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

/** rang(ligne brute) > `voulu` (le rang de l'adresse ajoutée) ? Le niveau et la clé, en tête de ligne, tranchent presque
 * toujours : la ligne n'est lue en entier que pour la même clé, ou une clé entre guillemets. */
function apres(colonnes, r, voulu) {
  const v = r.indexOf(","), niveau = r.slice(0, v);
  const d = compare([niveau !== "pays", niveau !== "ile"], voulu);
  if (d) return d > 0;
  if (r[v + 1] !== '"') {
    const cle = r.slice(v + 1, r.indexOf(",", v + 1));
    if (cle !== voulu[2]) return cle > voulu[2];
  }
  return compare(rang(objet(colonnes, lignesCSV(r)[0])), voulu) > 0;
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

/** L'entrée de chaque adresse dans l'état de la surveillance (texte de json.dumps), sans le lire en JSON : une passe sur ses
 * pages, une sur ses changements, quel que soit le nombre d'adresses (une recherche par adresse relisait 1 Mo à chaque fois). */
function suivis(etat, urls) {
  const res = new Map(), parTexte = new Map();
  for (const u of urls) {
    res.set(u, { vu: null, code: null, prochain: null, change: null, changement: null });
    parTexte.set(JSON.stringify(u), res.get(u));
  }
  if (!etat) return res;
  // "pages":{"<adresse>":{intervalle, echecs, vu, code, empreintes: [...], prochain, change, v},…} : pas d'objet imbriqué
  for (let i = etat.indexOf('"pages":{') + 9; i >= 9 && etat[i] === '"';) {
    const fin = etat.indexOf('":{', i), fermant = etat.indexOf("}", fin);
    if (fin < 0 || fermant < 0) break;
    const r = parTexte.get(etat.slice(i, fin + 1));
    if (r) {
      const p = JSON.parse(etat.slice(fin + 2, fermant + 1));
      Object.assign(r, { vu: p.vu ?? null, code: p.code ?? null, prochain: p.prochain ?? null, change: p.change ?? null });
    }
    i = fermant + 2; // « }, » puis la page suivante ; après la dernière, « }} »
  }
  const liste = etat.indexOf('"changements":[');
  for (let i = liste < 0 ? -1 : etat.indexOf('"url":"', liste); i >= 0; i = etat.indexOf('"url":"', i + 1)) {
    const r = parTexte.get(etat.slice(i + 6, etat.indexOf('",', i + 7) + 1));
    if (!r) continue;
    const c = JSON.parse(objetAutour(etat, i));
    if (!r.changement || c.date > r.changement.date) {
      r.changement = { date: c.date, extrait: [...((c.extraits || [""])[0] || "")].slice(0, EXTRAIT).join("") };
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
  const lues = lignesDe(f, cles).map(([, x]) => x)
    .sort((a, b) => ordre.get(a.cle) - ordre.get(b.cle) || compare([a.genre, a.url], [b.genre, b.url]));
  const suivi = suivis(etat, lues.map((x) => x.url));
  return lues.map((x) => ({ niveau: x.niveau, cle: x.cle, genre: x.genre, url: x.url, origine: x.origine, statut: x.statut, vu_le: x.vu_le,
    ...suivi.get(x.url) }));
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
    // devant la première ligne de rang plus grand, comme le Python : sans dichotomie, le fichier n'est pas toujours trié
    // (etl/completer_fiches.py ajoute ses adresses à la fin, jusqu'à l'inventaire suivant)
    const voulu = rang(neuve);
    let bas = 1;
    while (bas < f.lignes.length && !apres(f.colonnes, f.lignes[bas], voulu)) bas++;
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
