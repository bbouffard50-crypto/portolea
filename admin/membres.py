"""Vue « Membres » de l'admin local (D075) : comptes créés, dernière connexion, contributions, plus gros contributeurs,
blocage et suppression.

Les comptes viennent de l'API d'administration de Supabase Auth (/auth/v1/admin/users, clé de service) : date de création,
dernière connexion, fournisseur, blocage. Les profils et les contributions viennent de l'API REST, comme la file de
modération (moderation.appeler). Bloquer = bannir le compte dans Supabase Auth (il ne peut plus se connecter, sa session en
cours expire dans l'heure) ; débloquer le rend. Supprimer = comme la suppression par le membre lui-même (migration 002) :
profil, listes et retours partent, avis, photos et suggestions restent signés « membre supprimé ».
"""
import re
from datetime import datetime, timedelta, timezone

import moderation

PAGE = 1000  # lignes par requête : Supabase n'en rend pas plus d'un coup
BLOCAGE = "876000h"  # cent ans : bloqué jusqu'à ce qu'un admin débloque
PROTEGES = ("moderateur", "editeur", "admin")  # comptes de l'équipe : ni blocage ni suppression depuis la vue
# genre → (table, colonne de l'auteur, statut qui compte comme publié)
CONTRIBUTIONS = {"avis": ("avis", "membre_id", "publie"), "photos": ("photos", "membre_id", "publie"),
                 "suggestions": ("suggestions", "membre_id", "publie"), "signalements": ("signalements", "membre_id", None),
                 "itineraires": ("itineraires", "auteur_id", None), "retours": ("itineraire_retours", "membre_id", None)}


def _tout(chemin, config):
    """Toutes les lignes d'une requête REST, page après page."""
    lignes, debut = [], 0
    while True:
        page = moderation.appeler(f"{chemin}&limit={PAGE}&offset={debut}", config=config) or []
        lignes += page
        if len(page) < PAGE:
            return lignes
        debut += PAGE


def comptes(config):
    """Les comptes de Supabase Auth, page après page."""
    tous, n = [], 1
    while True:
        page = (moderation.appeler(f"/auth/v1/admin/users?page={n}&per_page={PAGE}", config=config) or {}).get("users") or []
        tous += page
        if len(page) < PAGE:
            return tous
        n += 1


def contributions(config):
    """{membre : {genre : {total, publie}}}, et les signalements reçus sur ses avis et photos. Une table illisible (droit
    manquant, migration pas encore exécutée) est ignorée : son nom revient dans la liste des manques."""
    par, manques, auteur_de = {}, [], {}
    for genre, (table, col, publie) in CONTRIBUTIONS.items():
        champs = col + (",statut" if publie else "") + (",id" if genre in ("avis", "photos") else "")
        try:
            lignes = _tout(f"/rest/v1/{table}?select={champs}&{col}=not.is.null", config)
        except ValueError:
            manques.append(genre)
            continue
        for x in lignes:
            c = par.setdefault(x[col], {}).setdefault(genre, {"total": 0, "publie": 0})
            c["total"] += 1
            c["publie"] += bool(publie and x.get("statut") == publie)
            if genre in ("avis", "photos"):
                auteur_de[(genre[:-1] if genre == "photos" else genre, str(x["id"]))] = x[col]
    try:  # signalements reçus : sur un avis ou une photo du membre
        for s in _tout("/rest/v1/signalements?select=objet,objet_id&objet=in.(avis,photo)", config):
            m = auteur_de.get((s["objet"], s["objet_id"]))
            if m:
                c = par.setdefault(m, {})
                c["signale"] = c.get("signale", 0) + 1
    except ValueError:
        pass
    return par, manques


def _date(iso):
    """Date de Supabase (« 2026-11-27T09:42:11.06292+00:00 ») : Python 3.9 ne lit que 3 ou 6 chiffres après la seconde."""
    return datetime.fromisoformat(re.sub(r"\.\d+", "", iso.replace("Z", "+00:00"))) if iso else None


def lister(config=None, maintenant=None):
    """Tout ce que la vue affiche : un membre par compte, les chiffres du haut et les créations par mois."""
    config = config or moderation.configuration()
    maintenant = maintenant or datetime.now(timezone.utc)
    profils = {p["id"]: p for p in _tout("/rest/v1/profils?select=id,pseudo,role,langue,cree_le", config)}
    par, manques = contributions(config)
    membres = []
    for u in comptes(config):
        p, c = profils.get(u["id"]) or {}, par.get(u["id"], {})
        bloque = _date(u.get("banned_until"))
        app = u.get("app_metadata") or {}
        membres.append({
            "id": u["id"], "email": u.get("email") or "", "pseudo": p.get("pseudo") or "", "role": p.get("role") or "",
            "langue": p.get("langue") or "", "fournisseur": app.get("provider") or ", ".join(app.get("providers") or []),
            "cree_le": u.get("created_at"), "derniere_connexion": u.get("last_sign_in_at"),
            "bloque": bool(bloque and bloque > maintenant),
            "contributions": {g: c.get(g, {"total": 0, "publie": 0}) for g in CONTRIBUTIONS},
            "signale": c.get("signale", 0),
            "publiees": sum(c.get(g, {}).get("publie", 0) for g in ("avis", "photos", "suggestions")),
        })
    membres.sort(key=lambda m: m["cree_le"] or "", reverse=True)

    def depuis(champ, jours):
        return sum(1 for m in membres if m[champ] and _date(m[champ]) > maintenant - timedelta(days=jours))
    mois = {}
    for m in membres:
        if m["cree_le"]:
            mois[m["cree_le"][:7]] = mois.get(m["cree_le"][:7], 0) + 1
    return {
        "membres": membres,
        "chiffres": {"total": len(membres), "crees_7j": depuis("cree_le", 7), "crees_30j": depuis("cree_le", 30),
                     "actifs_30j": depuis("derniere_connexion", 30), "bloques": sum(m["bloque"] for m in membres),
                     "sans_profil": sum(1 for m in membres if not m["pseudo"]),
                     "contributeurs": sum(1 for m in membres if m["publiees"])},
        "par_mois": sorted(mois.items())[-12:],
        "manques": manques,
    }


def agir(entree, config=None):
    """{id, action : bloquer | debloquer | supprimer, confirmation? (supprimer)} → {id, action}."""
    config = config or moderation.configuration()
    id_, action = str(entree.get("id") or ""), entree.get("action")
    if action not in ("bloquer", "debloquer", "supprimer") or len(id_) != 36:
        raise ValueError("Action inconnue.")
    p = (moderation.appeler(f"/rest/v1/profils?select=pseudo,role&id=eq.{id_}", config=config) or [{}])[0]
    if p.get("role") in PROTEGES and action != "debloquer":
        raise ValueError(f"Compte de l'équipe ({p['role']}) : changez d'abord son rôle dans Supabase.")
    if action == "supprimer":  # confirmé par le pseudo retapé, ou l'adresse si le compte n'a pas de profil
        attendu = p.get("pseudo") or (moderation.appeler(f"/auth/v1/admin/users/{id_}", config=config) or {}).get("email") or ""
        if not attendu or (entree.get("confirmation") or "").strip().lower() != attendu.lower():
            raise ValueError("Retapez le pseudo du membre (ou son adresse s'il n'a pas de profil) pour confirmer la suppression.")
        moderation.appeler(f"/auth/v1/admin/users/{id_}", "DELETE", config=config)
    else:
        moderation.appeler(f"/auth/v1/admin/users/{id_}", "PUT", {"ban_duration": BLOCAGE if action == "bloquer" else "none"}, config=config)
    return {"id": id_, "action": action}
