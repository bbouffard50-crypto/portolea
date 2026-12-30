"""Vue « Retours » de l'admin local (D143) : ce qu'on nous dit hors du site (commentaires des groupes Facebook, réponses à nos
mails, forums, YouTube), a-t-on répondu, et qu'a-t-on fait de l'information.

Tout est dans la table privée retours_recus de Supabase (migration 036, clé de service) : le nom de l'auteur et son texte ne
vont jamais dans le dépôt, qui est public. Les valeurs permises et les longueurs sont vérifiées par la base.

Relevé Facebook (D146) : Facebook n'envoie pas de mail de commentaire ; à la demande du fondateur, une session lit la page d'un
de nos posts dans son Chrome (outils/campagne/facebook/releve_commentaires.js) et `collecter` range ce relevé, sans doublon :
python3 admin/retours.py data/raw/facebook/releves/*.json"""
import re
import unicodedata
from datetime import datetime, timedelta

import moderation

CHAMPS = ("recu_le", "canal", "origine", "sujet", "lien", "auteur", "texte", "nature", "reponse", "reponse_texte", "repondu_le",
          "suite", "suite_note")
VIDES_ABSENTS = ("recu_le", "lien", "repondu_le")  # une case vide de la page : pas de valeur (la base met la sienne)
LIMITE = 1000  # les plus récents ; Supabase n'en rend pas plus d'un coup
TABLE = "/rest/v1/retours_recus"
DEBUT = 30  # une saisie à la main se reconnaît dans un commentaire à son auteur et à ses 30 premières lettres
DUREES = {"m": "minutes", "h": "hours", "d": "days", "w": "weeks"}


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


def _lettres(texte):
    """Lettres et chiffres seuls, sans casse ni accents : la saisie à la main change apostrophes, guillemets et espaces."""
    return "".join(c for c in unicodedata.normalize("NFKD", (texte or "").casefold()) if c.isalnum())


def _meme(saisie, auteur, texte):
    """Cette saisie à la main est-elle ce commentaire ? Même auteur, et le début de la saisie (souvent un extrait) se retrouve
    dans le commentaire ; une saisie de moins de 30 lettres doit être le commentaire entier."""
    debut, lettres = _lettres(saisie.get("texte"))[:DEBUT], _lettres(texte)
    return bool(debut) and _lettres(saisie.get("auteur")) == _lettres(auteur) and (debut in lettres if len(debut) == DEBUT else debut == lettres)


def _jour(quand, releve_le):
    """« 5h », « 3d », « 1w » lus au moment du relevé → jour du commentaire (UTC). Un repère : passé six jours, Facebook ne
    donne plus que la semaine. « Just now » ou un libellé inconnu : le jour du relevé."""
    m = re.fullmatch(r"(\d+)([mhdwy])", quand or "")
    if not m:
        return releve_le.date().isoformat()
    n = int(m[1])
    return (releve_le - (timedelta(days=365 * n) if m[2] == "y" else timedelta(**{DUREES[m[2]]: n}))).date().isoformat()


def collecter(releve, config=None):
    """Range les commentaires d'un relevé (un post, lu par releve_commentaires.js) : une ligne par commentaire d'un tiers, à
    traiter, nature « à classer » ; « répondu », avec notre texte, si nous lui avons répondu. Sans doublon : chaque ligne porte
    sa cle_source, que la base refuse deux fois (migration 037) ; une saisie à la main reconnue (_meme) reçoit la clé au lieu
    d'être doublée, et ne revient plus. Rend les comptes."""
    releve_le = datetime.fromisoformat(releve["releve_le"].replace("Z", "+00:00"))
    lus, illisibles = {}, 0
    for c in releve["commentaires"]:
        if isinstance(c.get("id"), str) and re.fullmatch(r"\d{5,40}", c["id"]):
            lus[c["id"]] = c  # affiché deux fois : lu une fois
        else:
            illisibles += 1
    nos_reponses, vus = {}, []  # commentaire auquel nous avons répondu → notre réponse
    for c in lus.values():
        if c.get("mien") and c.get("parent"):
            # « to X's reply » : la dernière réponse de X dans le fil avant la nôtre ; sinon le commentaire de tête du fil
            cible = next((x["id"] for x in reversed(vus) if c.get("a_qui") and x.get("parent") == c["parent"] and not x.get("mien")
                          and _lettres(x.get("auteur")) == _lettres(c["a_qui"])), c["parent"])
            nos_reponses.setdefault(cible, c)
        vus.append(c)
    en_base = lister(config)["retours"]
    connues = {r["cle_source"] for r in en_base if r.get("cle_source")}
    a_la_main = [r for r in en_base if not r.get("cle_source") and r.get("canal") == "facebook"]
    lignes, n = [], {"deja": 0, "rattaches": 0, "miens": 0, "sans_texte": 0, "illisibles": illisibles}
    for c in lus.values():
        cle, auteur, texte = f"facebook:{c['id']}", (c.get("auteur") or "").strip(), (c.get("texte") or "").strip()
        saisie = next((r for r in a_la_main if _meme(r, auteur, texte)), None)
        if c.get("mien"):
            n["miens"] += 1
        elif cle in connues:
            n["deja"] += 1
        elif not texte:  # une image ou un autocollant seul
            n["sans_texte"] += 1
        elif saisie:
            a_la_main.remove(saisie)  # une saisie ne vaut que pour un commentaire
            moderation.appeler(f"{TABLE}?id=eq.{saisie['id']}&cle_source=is.null", "PATCH", {"cle_source": cle}, config=config)
            n["rattaches"] += 1
        else:
            lien, notre = c.get("lien") or "", nos_reponses.get(c["id"])
            lignes.append({"cle_source": cle, "recu_le": _jour(c.get("quand"), releve_le), "canal": "facebook",
                           "origine": (releve.get("origine") or "")[:120], "sujet": (releve.get("sujet") or "")[:200],
                           "lien": lien if lien.startswith("https://www.facebook.com/") and len(lien) <= 500 else None,
                           "auteur": auteur[:80], "texte": texte[:4000], "nature": "a_classer",
                           "reponse": "repondu" if notre else "a_repondre",
                           "reponse_texte": ((notre or {}).get("texte") or "")[:4000],
                           "repondu_le": _jour(notre.get("quand"), releve_le) if notre else None})
    ajoutes = moderation.appeler(f"{TABLE}?on_conflict=cle_source", "POST", lignes, "resolution=ignore-duplicates,return=representation",
                                 config) if lignes else []
    n["deja"] += len(lignes) - len(ajoutes or [])  # au-delà des LIMITE lignes lues, c'est la base qui écarte le doublon
    return {"ajoutes": len(ajoutes or []), **n}


if __name__ == "__main__":
    import argparse
    import json

    p = argparse.ArgumentParser(description="Range dans retours_recus les commentaires relevés sur nos posts Facebook (D146).")
    p.add_argument("releves", nargs="+", help="fichiers JSON écrits par outils/campagne/facebook/releve_commentaires.js")
    for chemin in p.parse_args().releves:
        with open(chemin, encoding="utf-8") as f:
            r = collecter(json.load(f))
        print(f"{chemin} : {r['ajoutes']} ajouté(s), {r['deja']} déjà là, {r['rattaches']} saisie(s) à la main reconnue(s), "
              f"{r['miens']} de nous, {r['sans_texte']} sans texte, {r['illisibles']} illisible(s)")
