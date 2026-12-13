"""Vue « Campagnes » de l'admin : ce que le programme d'envoi « Portolea campagne » (Gmail du fondateur, D098) a envoyé et
va envoyer, relances comprises, et qui a répondu.

Rien n'est stocké ici : tout se lit chez lui, par l'application web du script (outils/campagne/gmail/Envoi.gs, doGet),
dont l'adresse et la clé sont dans PORTOLEA_CAMPAGNE_URL (.env, secret Codespaces ; docs/CAMPAGNE-LANCEMENT.md §12).
"""
import json
import sys
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "site"))  # seul, hors serveur.py (tests)
import page_compte  # noqa: E402


def _quand(x):
    return datetime.fromisoformat(x["quand"])


def etat(m, maintenant):
    """envoye, prevu, en_cours (l'heure est passée, le prochain passage du programme l'enverra), annule ou manque."""
    if m["statut"] == "envoyé":
        return "envoye"
    if m["statut"] == "manqué":
        return "manque"
    if m["statut"] or (m["rang"] > 1 and m["repondu"]):  # le contact a écrit, ou le premier message n'est pas parti
        return "annule"
    return "prevu" if _quand(m) > maintenant else "en_cours"


def resumer(d):
    """Un contact par ligne (ses messages par étape), les comptes et les prochains envois."""
    maintenant = datetime.fromtimestamp(d["maintenant"] / 1000, timezone.utc)
    contacts = {}
    for m in d["messages"]:
        c = contacts.setdefault(m["fil"], {"lot": m["id"].split("/")[0], "org": m["org"], "a": m["a"],
                                           "repondu": m["repondu"], "messages": []})
        e = etat(m, maintenant)
        c["messages"].append({"rang": m["rang"], "quand": m["quand"], "objet": m["objet"], "etat": e,
                              "le": datetime.fromtimestamp(m["le"] / 1000, timezone.utc).isoformat() if m["le"] else None,
                              "raison": m["statut"] if e == "annule" else None})
    for c in contacts.values():
        c["messages"].sort(key=lambda x: x["rang"])
    liste = sorted(contacts.values(), key=lambda c: _quand(c["messages"][0]))
    tous = [dict(x, org=c["org"], a=c["a"]) for c in liste for x in c["messages"]]
    a_venir = sorted((x for x in tous if x["etat"] in ("prevu", "en_cours")), key=_quand)
    n = Counter(x["etat"] for x in tous)
    return {"actif": d["actif"], "maintenant": maintenant.isoformat(), "contacts": liste, "prochains": a_venir[:8],
            "compte": {"envoyes": n["envoye"], "a_venir": len(a_venir), "relances_a_venir": sum(x["rang"] > 1 for x in a_venir),
                       "annules": n["annule"], "manques": n["manque"], "repondu": sum(c["repondu"] for c in liste)}}


def lire(url=None, ouvrir=urllib.request.urlopen):
    url = url or page_compte.reglage("PORTOLEA_CAMPAGNE_URL")
    if not url:
        raise ValueError("Campagnes non reliées : ajoutez PORTOLEA_CAMPAGNE_URL=… (application web du programme d'envoi, "
                         "clé comprise) au fichier .env (docs/CAMPAGNE-LANCEMENT.md §12).")
    try:
        with ouvrir(url, timeout=90) as r:
            d = json.load(r)
    except (OSError, ValueError) as err:  # l'erreur ne contient pas l'adresse, donc pas la clé
        raise ValueError(f"Programme d'envoi injoignable : {err}") from err
    if "erreur" in d:
        raise ValueError(f"Le programme d'envoi refuse la lecture : {d['erreur']}.")
    return resumer(d)
