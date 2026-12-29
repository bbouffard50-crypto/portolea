// Vue « Concurrents » de l'admin en ligne : la même logique que admin/concurrents.py, sur data/campagne/concurrents.json de main
// (un commit par geste, fiches.modifierJSON). Jamais de texte long, de photo ni de nom complet (D028, RGPD).
import { lireTexte, modifierJSON } from "./fiches.js";

export const FICHIER = "data/campagne/concurrents.json";
export const TYPES = ["guide collaboratif", "app de navigation", "outil officiel", "météo", "autre"];
export const MODELES = ["", "gratuit", "gratuit avec option payante", "payant", "abonnement"]; // « » : non renseigné
const MOTS_MAX = 15;
const ID = /^[a-z0-9][a-z0-9-]{0,39}$/, DATE = /^\d{4}-\d{2}-\d{2}$/, URL_ = /^https?:\/\/\S+$/, AUTEUR = /^\S{1,30}( \S\.)?$/;

function texte(v, maximum, libelle) {
  if (v === null || v === undefined) v = "";
  if (typeof v !== "string") throw new RangeError(`${libelle} : un texte.`);
  v = v.trim();
  if (v.length > maximum) throw new RangeError(`${libelle} : ${maximum} caractères au plus.`);
  return v;
}

function liste(v, maximum, libelle) {
  if (v === null || v === undefined) v = [];
  if (!Array.isArray(v)) throw new RangeError(`${libelle} : une liste.`);
  return v.map((x) => texte(x, maximum, libelle)).filter(Boolean);
}

const mots = (s) => s.split(/\s+/).filter(Boolean).length;

export function verifierMention(m) {
  m = m && typeof m === "object" && !Array.isArray(m) ? m : {};
  const jour = texte(m.date, 10, "Date de la mention");
  if (!DATE.test(jour)) throw new RangeError("Date de la mention : AAAA-MM-JJ.");
  const source = texte(m.source, 80, "Source");
  if (!source) throw new RangeError("Source : le groupe, la page ou le canal où c'est dit.");
  const auteur = texte(m.auteur, 32, "Auteur");
  if (auteur && !AUTEUR.test(auteur)) throw new RangeError("Auteur : prénom et initiale seulement (« Per F. »), jamais le nom complet.");
  const citation = texte(m.citation, 200, "Citation");
  if (!citation) throw new RangeError("Citation : ce qui a été dit, en 15 mots au plus.");
  if (mots(citation) > MOTS_MAX) throw new RangeError(`Citation : ${MOTS_MAX} mots au plus (${mots(citation)}) : résumez, ne recopiez pas.`);
  const url = texte(m.url, 300, "Lien du fil");
  if (url && !URL_.test(url)) throw new RangeError("Lien du fil : une adresse http(s), ou rien.");
  return { date: jour, source, auteur, citation, url };
}

const trierMentions = (mentions) => mentions.slice().sort((a, b) => (b.date < a.date ? -1 : b.date > a.date ? 1 : 0)); // stable

export function verifier(c, mentions = null) {
  c = c && typeof c === "object" && !Array.isArray(c) ? c : {};
  const id = texte(c.id, 40, "Identifiant");
  if (!ID.test(id)) throw new RangeError("Identifiant : minuscules, chiffres et tirets (« noforeignland »).");
  const nom = texte(c.nom, 80, "Nom");
  if (!nom) throw new RangeError("Nom : obligatoire.");
  const url = texte(c.url, 300, "Adresse du site");
  if (url && !URL_.test(url)) throw new RangeError("Adresse du site : une adresse http(s), ou rien.");
  const type = texte(c.type, 40, "Type");
  if (!TYPES.includes(type)) throw new RangeError(`Type : ${TYPES.join(", ")}.`);
  const modele = texte(c.modele, 40, "Modèle");
  if (!MODELES.includes(modele)) throw new RangeError(`Modèle : ${MODELES.filter(Boolean).join(", ")}, ou rien.`);
  const jour = texte(c.date_maj, 10, "Date de mise à jour");
  if (!DATE.test(jour)) throw new RangeError("Date de mise à jour : AAAA-MM-JJ.");
  if (mentions === null) mentions = c.mentions === undefined || c.mentions === null ? [] : c.mentions;
  if (!Array.isArray(mentions)) throw new RangeError("Mentions : une liste.");
  return { id, nom, url, type, couverture: liste(c.couverture, 40, "Couverture"), modele, forces: liste(c.forces, 160, "Forces"),
    faiblesses: liste(c.faiblesses, 160, "Faiblesses"), mentions: trierMentions(mentions.map(verifierMention)),
    position_portolea: texte(c.position_portolea, 300, "Ce que Portolea fait autrement"), date_maj: jour };
}

/** Les plus cités d'abord, puis par nom (comparaison des codes, comme Python). */
export const trier = (concurrents) => concurrents.slice().sort((a, b) => b.mentions.length - a.mentions.length
  || (a.nom.toLowerCase() < b.nom.toLowerCase() ? -1 : a.nom.toLowerCase() > b.nom.toLowerCase() ? 1 : 0));

export function lireListe(texte_) {
  const d = JSON.parse(texte_ || "[]");
  if (!Array.isArray(d)) throw new RangeError("concurrents.json : une liste d'entrées.");
  const l = trier(d.map((c) => verifier(c)));
  if (new Set(l.map((c) => c.id)).size !== l.length) throw new RangeError("concurrents.json : deux entrées ont le même identifiant.");
  return l;
}

/** json.dumps(..., ensure_ascii=False, indent=1, sort_keys=True) + "\n" de concurrents.py. */
export function ecrireListe(concurrents) {
  const trierCles = (v) => (Array.isArray(v) ? v.map(trierCles) : v && typeof v === "object"
    ? Object.fromEntries(Object.keys(v).sort().map((k) => [k, trierCles(v[k])])) : v);
  return JSON.stringify(trierCles(concurrents), null, 1) + "\n";
}

/** concurrents.agir_texte, sur la liste lue (modifiée en place) : la liste triée. */
export function agirListe(l, entree, aujourdhui) {
  if (entree.action === "enregistrer") {
    const c = { ...(entree.concurrent && typeof entree.concurrent === "object" ? entree.concurrent : {}), date_maj: aujourdhui };
    const i = l.findIndex((x) => x.id === c.id);
    const neuf = verifier(c, i >= 0 ? l[i].mentions : []);
    if (i >= 0) l[i] = neuf; else l.push(neuf);
  } else if (entree.action === "mention") {
    const c = l.find((x) => x.id === entree.id);
    if (!c) throw new RangeError("Concurrent inconnu.");
    const m = verifierMention(entree.mention);
    const i = entree.index;
    if (i === null || i === undefined) c.mentions.push(m);
    else if (Number.isInteger(i) && i >= 0 && i < c.mentions.length) c.mentions[i] = m;
    else throw new RangeError("Mention inconnue.");
    c.mentions = trierMentions(c.mentions);
    c.date_maj = aujourdhui;
  } else {
    throw new RangeError("Action inconnue.");
  }
  l.splice(0, l.length, ...trier(l));
  return l;
}

/** GET /api/concurrents : {concurrents} depuis le JSON de main (absent : aucun). */
export async function lire(env) {
  return { concurrents: lireListe((await lireTexte(env, FICHIER)) || "[]") };
}

/** POST /api/concurrent : un commit sur main, puis {concurrents}. */
export async function agir(env, entree, aujourdhui) {
  const quoi = entree.action === "mention" ? `mention de « ${String(entree.id || "").slice(0, 40)} »`
    : `concurrent « ${String((entree.concurrent || {}).nom || "").slice(0, 40)} »`;
  const { donnees } = await modifierJSON(env, FICHIER, quoi, (l) => agirListe(l, entree, aujourdhui), lireListe, ecrireListe);
  return { concurrents: donnees };
}
