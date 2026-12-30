// Vue « Concurrents et partenaires » de l'admin sur Cloudflare (D145) : admin/partenaires.py refait en JS ; le même
// fichier, data/campagne/concurrents-partenaires.csv, lu sur main (une modification poussée se voit sans redéployer).
import { lireCSV } from "./csv.js";
import { lireTexte } from "./fiches.js";

const FICHIER = "data/campagne/concurrents-partenaires.csv";
const COLONNES = ["nom", "type", "site", "apport", "derniere_action", "derniere_date", "prochaine_action", "prochaine_date", "statut"];
const TYPES = ["partenaire", "partenaire_potentiel", "concurrent"];
const STATUTS = ["a_faire", "en_attente", "en_cours", "observe", "clos"];
const COURRIEL = /[^\s@]+@[^\s@]+\.[a-z]{2,}/i;
const DATE = /^\d{4}-\d{2}-\d{2}$/;

/** partenaires.verifier */
export function verifier(colonnes, lignes) {
  lignes.forEach((l, j) => {
    const i = j + 2, f = `concurrents-partenaires.csv ligne ${i}`;
    if (colonnes.join() !== COLONNES.join() || Object.values(l).includes(null)) throw new RangeError(`${f} : colonnes attendues ${COLONNES.join(", ")}.`);
    if (!l.nom || !TYPES.includes(l.type) || !STATUTS.includes(l.statut)) throw new RangeError(`${f} : nom, type (${TYPES.join(", ")}) ou statut (${STATUTS.join(", ")}).`);
    for (const c of ["derniere_date", "prochaine_date"]) if (l[c] && !DATE.test(l[c])) throw new RangeError(`${f} : ${c} au format AAAA-MM-JJ.`);
    if (l.site && !l.site.startsWith("https://")) throw new RangeError(`${f} : le site commence par https://.`);
    if (Object.values(l).some((v) => COURRIEL.test(v || ""))) throw new RangeError(`${f} : pas d'adresse e-mail dans le dépôt.`);
  });
  return lignes;
}

const cmp = (a, b) => (a < b ? -1 : a > b ? 1 : 0);
/** partenaires.trier */
export const trier = (lignes) => [...lignes].sort((a, b) => cmp(!a.prochaine_date, !b.prochaine_date) || cmp(a.prochaine_date, b.prochaine_date)
  || TYPES.indexOf(a.type) - TYPES.indexOf(b.type) || cmp(a.nom.toLowerCase(), b.nom.toLowerCase()));

/** partenaires.lire_texte */
export function lireTexteCSV(texte) {
  const { colonnes, lignes } = lireCSV(texte);
  return { acteurs: trier(verifier(colonnes, lignes)) };
}

/** partenaires.lister : GET /api/partenaires */
export async function lister(env) {
  const texte = await lireTexte(env, FICHIER);
  if (texte === null) throw new RangeError(`${FICHIER} n'est pas encore sur main.`);
  return lireTexteCSV(texte);
}
