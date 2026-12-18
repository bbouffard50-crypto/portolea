"""Seuil de fiche complète avant la production (D130) : la mesure d'une fiche et la liste des fiches admises en production.

Référence : Point Bay (Bequia). Bloquants : texte propre ≥ 400 caractères, faits de base d'un mouillage (amarrage, fond, prix, réglementation), un site source propre au lieu
(data/review/sources-reference.csv, niveau lieu, actif), de l'histoire ou un événement (le lieu ou son île). Photo et vidéo :
cherchées, jamais bloquantes ; le Portolea score (8 critères sur 16
pour un mouillage, 6 pour un port) non plus : mesuré et complété par l'agent, il ne retient aucune fiche. Traductions : une page non traduite est déjà omise dans sa langue (302).

Verrou : une construction de production (PORTOLEA_CIBLE=prod) ne garde que les lieux de site/contenu/fiches-production.json ;
une fiche absente de la liste reste sur dev. La liste ne fait que grandir (etl/admission_production.py) : une fiche en ligne y
reste pendant sa complétion.
"""
import csv
import html
import json
import os
import re
from pathlib import Path

ICI = Path(__file__).resolve().parent
ADMISES = ICI / "contenu/fiches-production.json"
SOURCES = ICI.parent / "data/review/sources-reference.csv"
SEUIL_TEXTE = 400
SEUIL_SCORE = {"mouillage": 8, "port_marina": 6}
FAITS_BASE = ("amarrage", "fond", "prix", "statut")
PRIX_PERIME = re.compile(r"\b(?:19\d\d|20[01]\d|202[0-2])\b|\bkn\b|kuna|\bHRK\b", re.I)
BLOQUANTS = ("texte", "faits", "source", "histoire")
# Le Portolea score est mesuré et complété, mais ne bloque plus (fondateur, 18/12 à 23 h 02 : « on peut aller en prod sans note »)
CRITERES = BLOQUANTS + ("score",)


def production():
    """Vrai dans une construction de production (construire.yml, cible prod)."""
    return os.environ.get("PORTOLEA_CIBLE") == "prod"


def admises():
    """Les clés des lieux admis en production (ensemble vide si la liste manque)."""
    return set(json.loads(ADMISES.read_text(encoding="utf-8"))) if ADMISES.exists() else set()


def filtrer(lieux):
    """Le verrou : en production, seuls les lieux admis ; ailleurs (dev, admin, tests), tous."""
    if not production():
        return lieux
    ok = admises()
    return [x for x in lieux if x["ext_key"] in ok]


def sources_lieu():
    """{clé de lieu : nombre de sites sources actifs propres au lieu}."""
    res = {}
    if SOURCES.exists():
        with SOURCES.open(encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                if r["niveau"] == "lieu" and r["statut"] in ("actif", "verifie", "valide"):
                    res[r["cle"]] = res.get(r["cle"], 0) + 1
    return res


def _texte(html_):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", html_ or ""))).strip()


def mesurer(d, lieu, fiche, score, nb_sources):
    """{critère : valeur mesurée, critère_ok : bool, complete : bool} d'une fiche automatique (fiche_auto.construire)."""
    import page_lieu  # import tardif : page_lieu importe donnees, qui importe ce module
    zone = d["par_cle"][lieu["zone_key"]]
    etoffee = getattr(page_lieu, "etoffee", None)  # D125 : description étoffée (data/review/descriptions-fiches.csv)
    r = etoffee(fiche, lieu, zone["nom"]) if etoffee else None
    if r:
        texte = _texte(r["texte"])
    else:
        unique = lieu.get("description") or ("" if fiche.get("guide") else fiche["resume"])
        texte = _texte(page_lieu.bloc_guide(fiche, zone["nom"], unique, entier=True)["mouillage"])
    m = {"texte": len(texte)}
    criteres = (score or {}).get("criteres") or []
    m["score"] = sum(1 for c in criteres if c["valeur"] is not None)
    if lieu["type"] == "mouillage":
        a = page_lieu.attributs_du_lieu(lieu, fiche) or {}
        perime = PRIX_PERIME.search(f'{a.get("prix_detail", "")} {a.get("prix_devise", "")}')  # tarif d'avant 2023 ou en kunas
        prix = not perime and (a.get("prix_montant") not in (None, "") or a.get("prix") or a.get("prix_detail"))
        m["faits"] = sum(1 for c in FAITS_BASE if (prix if c == "prix" else a.get(c)))
    else:
        m["faits"] = len(FAITS_BASE)  # un port : sa grille (score) tient lieu de faits de base
    m["source"] = nb_sources
    zqa = getattr(page_lieu, "zone_qui_a", None)
    m["histoire"] = int(bool((r and r.get("histoire", "").strip("[] ")) or page_lieu.agenda_du_lieu(lieu["ext_key"])
                             or (zqa and (zqa(d, lieu, "histoire") or zqa(d, lieu, "evenements")))))
    m["photos"] = len(fiche.get("photos") or [])
    m["videos"] = len(fiche.get("videos") or [])
    ok = {"texte": m["texte"] >= SEUIL_TEXTE, "score": m["score"] >= SEUIL_SCORE.get(lieu["type"], 8),
          "faits": m["faits"] == len(FAITS_BASE), "source": m["source"] >= 1, "histoire": bool(m["histoire"])}
    m.update({f"{k}_ok": v for k, v in ok.items()})
    m["complete"] = all(ok[c] for c in BLOQUANTS)
    return m
