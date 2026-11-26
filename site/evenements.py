"""Calendrier événementiel des escales (D039) : data/review/evenements.csv, écrit par etl/calendrier.py.

Un événement a un site (lat, lon), des mois, une phrase « quand » et des lieux rattachés (colonne `lieux`, clés d'import
séparées par « ; »). Une fiche montre les événements rattachés à son lieu ; le générateur d'itinéraire lit le même
calendrier en JSON (/assets/evenements.json). Rien n'affiche la source (D036) : elle reste dans le CSV et en base.
"""
import csv
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
CSV = RACINE / "data/review/evenements.csv"
COLONNES = ["id", "nom", "genre", "zone", "lieux", "ville", "lat", "lon", "mois", "quand", "prochaine", "texte", "conseil",
            "source", "url", "confiance", "date", "relu"]
GENRES = {
    "regate": ("Régate", "sailboat"), "course_au_large": ("Course au large", "flag"), "carnaval": ("Carnaval", "party-popper"),
    "festival": ("Festival", "music"), "fete_patronale": ("Fête de village", "church"), "fete_hebdo": ("Rendez-vous hebdomadaire", "calendar-days"),
    "fete_nationale": ("Fête nationale", "flag"), "religieux": ("Fête religieuse", "church"), "gastronomie": ("Gastronomie", "utensils"),
    "culture": ("Culture", "landmark"),
}
RAYON = 10  # milles : au-delà, un événement n'est plus « à côté » du mouillage
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
MOIS_COURTS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]


def lire(chemin=CSV, relus=True):
    """Les événements du CSV, listes et nombres décodés ; `relus` : seulement ceux relus (ce que le site publie)."""
    if not Path(chemin).exists():
        return []
    with open(chemin, newline="", encoding="utf-8") as f:
        lignes = list(csv.DictReader(f))
    out = []
    for x in lignes:
        if relus and x["relu"] != "oui":
            continue
        x = dict(x)
        x["lieux"] = [k for k in x["lieux"].split(";") if k]
        x["mois"] = [int(m) for m in x["mois"].split(";") if m]
        x["lat"], x["lon"] = float(x["lat"]), float(x["lon"])
        out.append(x)
    return out


def par_lieu(evenements):
    """{clé d'import : [événements rattachés], triés par premier mois puis nom}."""
    index = {}
    for ev in evenements:
        for cle in ev["lieux"]:
            index.setdefault(cle, []).append(ev)
    for liste in index.values():
        liste.sort(key=lambda ev: (ev["mois"][0], ev["nom"]))
    return index


def quand_court(mois):
    """[2, 3] → « févr.–mars » ; [7] → « juillet » ; mois dispersés → « janv., avr., juil. »."""
    if len(mois) == 1:
        return MOIS[mois[0] - 1]
    if mois == list(range(mois[0], mois[-1] + 1)):
        return f"{MOIS_COURTS[mois[0] - 1]}–{MOIS_COURTS[mois[-1] - 1]}"
    return ", ".join(MOIS_COURTS[m - 1] for m in mois)


def publics(evenements, chemins_lieux):
    """Le calendrier pour le navigateur (générateur d'itinéraire) : clés courtes, pas de source ni de texte long."""
    out = []
    for ev in evenements:
        item = {"i": ev["id"], "n": ev["nom"], "g": ev["genre"], "m": ev["mois"], "q": ev["quand"], "v": ev["ville"],
                "la": round(ev["lat"], 4), "lo": round(ev["lon"], 4)}
        url = next((chemins_lieux[k] for k in ev["lieux"] if k in chemins_lieux), None)
        if url:
            item["u"] = url
        out.append(item)
    return out
