// Vue « Retours » de l'admin sur Cloudflare (D143) : admin/retours.py refait en JS, mêmes requêtes Supabase (table privée
// retours_recus, migration 036, clé de service). Les valeurs permises et les longueurs sont vérifiées par la base.
import { appeler } from "./supabase.js";

const CHAMPS = ["recu_le", "canal", "origine", "sujet", "lien", "auteur", "texte", "nature", "reponse", "reponse_texte", "repondu_le",
  "suite", "suite_note"];
const VIDES_ABSENTS = ["recu_le", "lien", "repondu_le"];
const LIMITE = 1000;
const TABLE = "/rest/v1/retours_recus";

/** retours.lister : GET /api/retours */
export async function lister(env) {
  return { retours: (await appeler(env, `${TABLE}?select=*&order=recu_le.desc,cree_le.desc&limit=${LIMITE}`)) || [] };
}

/** retours.enregistrer : POST /api/retour */
export async function enregistrer(env, e) {
  const id = e.id ?? null;
  if (id !== null && !/^[0-9a-f-]{36}$/.test(String(id))) throw new RangeError("Retour inconnu.");
  if (e.supprimer) {
    if (!id) throw new RangeError("Retour inconnu.");
    await appeler(env, `${TABLE}?id=eq.${id}`, "DELETE");
    return { supprime: id };
  }
  const ligne = {};
  for (const c of CHAMPS) if (c in e) ligne[c] = typeof e[c] === "string" ? e[c].trim() : e[c];
  for (const c of VIDES_ABSENTS) if (c in ligne && !ligne[c]) ligne[c] = null;
  if (!id && ligne.recu_le == null) delete ligne.recu_le;
  if (!ligne.texte && !id) throw new RangeError("Collez le texte du retour.");
  const r = await appeler(env, id ? `${TABLE}?id=eq.${id}` : TABLE, id ? "PATCH" : "POST", ligne, "return=representation");
  if (!r || !r.length) throw new RangeError("Retour inconnu.");
  return { retour: r[0] };
}
