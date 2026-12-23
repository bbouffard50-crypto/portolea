// Vue « Annuaires » : les annuaires et listes où Portolea est inscrit, ceux où la demande est partie, ce qui reste à faire
// (data/campagne/annuaires.csv sur main, tenu par la session annuaires ; GET /api/annuaires). Lecture seule.
import { github } from "./fiches.js";
import { lireCSV } from "./csv.js";

export const FICHIER = "data/campagne/annuaires.csv";
const CHAMPS = ["annuaire", "langue", "statut", "prochaine_action", "lien_obtenu", "date", "url_soumission"];

/** Le groupe d'une ligne d'après le début de son statut (etl/annuaires.py écrit ces préfixes). */
export function groupe(statut) {
  const s = (statut || "").trim();
  if (/^publié/.test(s)) return "en_ligne";
  if (/^(soumis|envoyé)/.test(s)) return "soumis";
  if (/^écarté/.test(s)) return "ecartes";
  return "a_faire";
}

/** Qui a la main sur un « à faire » : le fondateur (compte, captcha, décision) ou Claude (relance, prérequis). */
export const qui = (x) => (/fondateur|compte/i.test(x.statut) ? "toi" : "Claude");

export function classer(lignes) {
  const g = { en_ligne: [], soumis: [], a_faire: [], ecartes: [] };
  for (const l of lignes) {
    const x = Object.fromEntries(CHAMPS.map((c) => [c, (l[c] || "").trim()]));
    x.url_soumission = x.url_soumission.split(" ")[0];
    const k = groupe(x.statut);
    if (k === "a_faire") x.qui = qui(x);
    g[k].push(x);
  }
  return g;
}

/** GET /api/annuaires : {groupes} depuis le CSV de main (texte brut, sans base64). */
export async function lire(env) {
  const texte = await github(env, `/contents/${FICHIER}?ref=main`, { brut: true, headers: { Accept: "application/vnd.github.raw+json" } });
  return { groupes: classer(lireCSV(texte).lignes) };
}
