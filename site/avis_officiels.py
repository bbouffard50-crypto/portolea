"""Avis officiels aux voyageurs (D064, etl/avis_voyageurs.py) : niveau de 1 à 4 de chaque gouvernement pour une zone ou un lieu.

Code pur sur data/avis-voyageurs/avis.json. Une région d'avis rattachée à une zone vaut pour ses sous-zones et ses lieux ;
sinon le niveau du pays s'applique.
"""
import json
from pathlib import Path

AVIS_JSON = Path(__file__).resolve().parent.parent / "data/avis-voyageurs/avis.json"
ORDRE = ("fr", "us", "uk", "ca")
_DONNEES = {}


def lire(chemin=AVIS_JSON):
    if chemin not in _DONNEES:
        _DONNEES[chemin] = json.loads(chemin.read_text(encoding="utf-8")) if chemin.exists() else {"pays": {}, "sources": {}}
    return _DONNEES[chemin]


def _ancetres(zone_key):
    """« VE/archipel:Los Roques/ile:Gran Roque » -> la clé et chacun de ses préfixes : VE/archipel:Los Roques, VE."""
    parts = zone_key.split("/")
    return {"/".join(parts[:i]) for i in range(1, len(parts) + 1)}


def par_source(zone_key, avis=None):
    """{source: {niveau, libelle, date, url, organisme, region}} des avis qui couvrent la zone, dans l'ordre fr, us, uk, ca.
    `region` : le nom de la région d'avis qui remplace le niveau du pays (la plus sévère de celles qui couvrent la zone, plus
    ou moins sévère que le pays : Los Roques en jaune dans un Venezuela orange), sinon None."""
    avis = avis or lire()
    pays = zone_key.split("/")[0]
    zones = _ancetres(zone_key)
    res = {}
    for source in ORDRE:
        a = avis["pays"].get(pays, {}).get(source)
        if not a:
            continue
        couvrantes = [r for r in a["regions"] if zones & set(r.get("zones", ()))]
        region = max(couvrantes, key=lambda r: r["niveau"], default=None)
        niveau = region["niveau"] if region else a["niveau"]
        res[source] = {"niveau": niveau, "libelle": avis["niveaux"][str(niveau)], "date": a["date"], "url": a["url"],
                       "organisme": avis["sources"][source]["organisme"], "region": region["nom"] or region["extrait"] if region else None}
    return res
