"""Vue « Concurrents » de l'admin : les concurrents et outils que les plaisanciers citent (groupes Facebook, messages, avis),
dans data/campagne/concurrents.json. Par entrée : fiche courte (type, couverture, modèle, forces et faiblesses citées, ce que
Portolea fait autrement) et ses mentions : date, source, auteur en prénom + initiale, citation de 15 mots au plus, lien du fil.
Jamais de texte long, de photo ni de nom complet (D028, RGPD). Même logique en ligne : cloudflare/concurrents.js (un commit
par geste) ; les deux écrivent le même texte, octet pour octet (test croisé)."""
import json
import re
from datetime import date
from pathlib import Path

FICHIER = Path(__file__).resolve().parent.parent / "data/campagne/concurrents.json"
TYPES = ("guide collaboratif", "app de navigation", "outil officiel", "météo", "autre")
MODELES = ("", "gratuit", "gratuit avec option payante", "payant", "abonnement")  # « » : non renseigné
MOTS_MAX = 15
ID = re.compile(r"[a-z0-9][a-z0-9-]{0,39}")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
URL = re.compile(r"https?://\S+")
AUTEUR = re.compile(r"\S{1,30}( \S\.)?")  # un prénom ou pseudo d'un mot, puis au plus une initiale : « Per F. »


def texte(v, maximum, libelle):
    if v is None:
        v = ""
    if not isinstance(v, str):
        raise ValueError(f"{libelle} : un texte.")
    v = v.strip()
    if len(v) > maximum:
        raise ValueError(f"{libelle} : {maximum} caractères au plus.")
    return v


def liste(v, maximum, libelle):
    if v is None:
        v = []
    if not isinstance(v, list):
        raise ValueError(f"{libelle} : une liste.")
    return [x for x in (texte(x, maximum, libelle) for x in v) if x]


def mots(s):
    return len(s.split())


def verifier_mention(m):
    """Une mention propre, ou ValueError : citation courte, auteur en prénom + initiale."""
    m = m if isinstance(m, dict) else {}
    jour = texte(m.get("date"), 10, "Date de la mention")
    if not DATE.fullmatch(jour):
        raise ValueError("Date de la mention : AAAA-MM-JJ.")
    source = texte(m.get("source"), 80, "Source")
    if not source:
        raise ValueError("Source : le groupe, la page ou le canal où c'est dit.")
    auteur = texte(m.get("auteur"), 32, "Auteur")
    if auteur and not AUTEUR.fullmatch(auteur):
        raise ValueError("Auteur : prénom et initiale seulement (« Per F. »), jamais le nom complet.")
    citation = texte(m.get("citation"), 200, "Citation")
    if not citation:
        raise ValueError("Citation : ce qui a été dit, en 15 mots au plus.")
    if mots(citation) > MOTS_MAX:
        raise ValueError(f"Citation : {MOTS_MAX} mots au plus ({mots(citation)}) : résumez, ne recopiez pas.")
    url = texte(m.get("url"), 300, "Lien du fil")
    if url and not URL.fullmatch(url):
        raise ValueError("Lien du fil : une adresse http(s), ou rien.")
    return {"date": jour, "source": source, "auteur": auteur, "citation": citation, "url": url}


def trier_mentions(mentions):
    return sorted(mentions, key=lambda m: m["date"], reverse=True)  # stable : à date égale, l'ordre d'entrée


def verifier(c, mentions=None):
    """Une entrée propre, ou ValueError ; `mentions` : celles à garder (le formulaire n'en envoie pas)."""
    c = c if isinstance(c, dict) else {}
    id_ = texte(c.get("id"), 40, "Identifiant")
    if not ID.fullmatch(id_):
        raise ValueError("Identifiant : minuscules, chiffres et tirets (« noforeignland »).")
    nom = texte(c.get("nom"), 80, "Nom")
    if not nom:
        raise ValueError("Nom : obligatoire.")
    url = texte(c.get("url"), 300, "Adresse du site")
    if url and not URL.fullmatch(url):
        raise ValueError("Adresse du site : une adresse http(s), ou rien.")
    type_ = texte(c.get("type"), 40, "Type")
    if type_ not in TYPES:
        raise ValueError("Type : " + ", ".join(TYPES) + ".")
    modele = texte(c.get("modele"), 40, "Modèle")
    if modele not in MODELES:
        raise ValueError("Modèle : " + ", ".join(m for m in MODELES if m) + ", ou rien.")
    jour = texte(c.get("date_maj"), 10, "Date de mise à jour")
    if not DATE.fullmatch(jour):
        raise ValueError("Date de mise à jour : AAAA-MM-JJ.")
    mentions = c.get("mentions") if mentions is None else mentions
    if mentions is None:
        mentions = []
    if not isinstance(mentions, list):
        raise ValueError("Mentions : une liste.")
    return {"id": id_, "nom": nom, "url": url, "type": type_, "couverture": liste(c.get("couverture"), 40, "Couverture"),
            "modele": modele, "forces": liste(c.get("forces"), 160, "Forces"), "faiblesses": liste(c.get("faiblesses"), 160, "Faiblesses"),
            "mentions": trier_mentions([verifier_mention(m) for m in mentions]),
            "position_portolea": texte(c.get("position_portolea"), 300, "Ce que Portolea fait autrement"), "date_maj": jour}


def trier(concurrents):
    """Les plus cités d'abord, puis par nom."""
    return sorted(concurrents, key=lambda c: (-len(c["mentions"]), c["nom"].lower()))


def lire_texte(texte_):
    d = json.loads(texte_ or "[]")
    if not isinstance(d, list):
        raise ValueError("concurrents.json : une liste d'entrées.")
    liste_ = trier([verifier(c) for c in d])
    ids = [c["id"] for c in liste_]
    if len(set(ids)) != len(ids):
        raise ValueError("concurrents.json : deux entrées ont le même identifiant.")
    return liste_


def ecrire_texte(concurrents):
    return json.dumps(concurrents, ensure_ascii=False, indent=1, sort_keys=True) + "\n"


def agir_texte(texte_, entree, aujourdhui):
    """Applique `entree` au JSON (texte) : (nouveau texte, liste triée). enregistrer : une entrée, ajoutée ou remplacée (ses
    mentions gardées) ; mention : ajoutée (`index` absent) ou remplacée (`index`)."""
    liste_ = lire_texte(texte_)
    action = entree.get("action")
    if action == "enregistrer":
        c = entree.get("concurrent")
        c = dict(c if isinstance(c, dict) else {}, date_maj=aujourdhui.isoformat())
        actuel = next((x for x in liste_ if x["id"] == c.get("id")), None)
        neuf = verifier(c, mentions=actuel["mentions"] if actuel else [])
        if actuel:
            liste_[liste_.index(actuel)] = neuf
        else:
            liste_.append(neuf)
    elif action == "mention":
        c = next((x for x in liste_ if x["id"] == entree.get("id")), None)
        if not c:
            raise ValueError("Concurrent inconnu.")
        m = verifier_mention(entree.get("mention"))
        i = entree.get("index")
        if i is None:
            c["mentions"].append(m)
        elif isinstance(i, int) and 0 <= i < len(c["mentions"]):
            c["mentions"][i] = m
        else:
            raise ValueError("Mention inconnue.")
        c["mentions"] = trier_mentions(c["mentions"])
        c["date_maj"] = aujourdhui.isoformat()
    else:
        raise ValueError("Action inconnue.")
    liste_ = trier(liste_)
    return ecrire_texte(liste_), liste_


def lire(chemin=None):
    chemin = Path(chemin or FICHIER)
    return {"concurrents": lire_texte(chemin.read_text(encoding="utf-8") if chemin.exists() else "[]")}


def agir(entree, aujourdhui=None, chemin=None):
    chemin = Path(chemin or FICHIER)
    texte_, liste_ = agir_texte(chemin.read_text(encoding="utf-8") if chemin.exists() else "[]", entree, aujourdhui or date.today())
    chemin.write_text(texte_, encoding="utf-8")
    return {"concurrents": liste_}
