"""Vue « Retours » de l'admin local (D143) : ce qu'on nous dit hors du site (commentaires des groupes Facebook, réponses à nos
mails, forums, YouTube), a-t-on répondu, et qu'a-t-on fait de l'information.

Tout est dans la table privée retours_recus de Supabase (migration 036, clé de service) : le nom de l'auteur et son texte ne
vont jamais dans le dépôt, qui est public. Les valeurs permises et les longueurs sont vérifiées par la base."""
import re

import moderation

CHAMPS = ("recu_le", "canal", "origine", "sujet", "lien", "auteur", "texte", "nature", "reponse", "reponse_texte", "repondu_le",
          "suite", "suite_note")
VIDES_ABSENTS = ("recu_le", "lien", "repondu_le")  # une case vide de la page : pas de valeur (la base met la sienne)
LIMITE = 1000  # les plus récents ; Supabase n'en rend pas plus d'un coup
TABLE = "/rest/v1/retours_recus"


def lister(config=None):
    """GET /api/retours : les retours, du plus récent au plus ancien."""
    return {"retours": moderation.appeler(f"{TABLE}?select=*&order=recu_le.desc,cree_le.desc&limit={LIMITE}", config=config) or []}


def enregistrer(entree, config=None):
    """POST /api/retour : ajoute (sans id), corrige (id) ou supprime (id + supprimer) un retour."""
    id_ = entree.get("id")
    if id_ is not None and not re.fullmatch(r"[0-9a-f-]{36}", str(id_)):
        raise ValueError("Retour inconnu.")
    if entree.get("supprimer"):
        if not id_:
            raise ValueError("Retour inconnu.")
        moderation.appeler(f"{TABLE}?id=eq.{id_}", "DELETE", config=config)
        return {"supprime": id_}
    ligne = {c: entree[c].strip() if isinstance(entree[c], str) else entree[c] for c in CHAMPS if c in entree}
    for c in VIDES_ABSENTS:
        if c in ligne and not ligne[c]:
            ligne[c] = None
    if not id_ and ligne.get("recu_le") is None:
        ligne.pop("recu_le", None)  # à la création : la date du jour, posée par la base
    if not ligne.get("texte") and not id_:
        raise ValueError("Collez le texte du retour.")
    r = moderation.appeler(f"{TABLE}?id=eq.{id_}" if id_ else TABLE, "PATCH" if id_ else "POST", ligne, "return=representation", config)
    if not r:
        raise ValueError("Retour inconnu.")
    return {"retour": r[0]}
