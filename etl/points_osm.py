"""Repères OpenStreetMap autour d'une fiche : douane, marinas, commerces, restaurants, plongée, points de vue.

Usage : python3 etl/points_osm.py tyrrel-bay   une fiche rédigée
        python3 etl/points_osm.py escales      toutes les fiches automatiques (seulement ce que la carte reprend)
  Interroge Overpass dans un rayon de 3 km autour du lieu de la fiche et met la réponse en cache dans
  data/raw/osm/points-<fiche>.json ; la carte de la fiche en reprend une partie (page_lieu.OSM). Cache présent : rien à faire.
Données © contributeurs OpenStreetMap (ODbL) : attribution sur la carte et la page Crédits.
"""
import json
import math
import sys
import time
from pathlib import Path

import georef_osm

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "site"))
import donnees  # noqa: E402
import fiche_auto  # noqa: E402

RAYON = 3000  # mètres
FILTRES = ['["shop"]', '["amenity"]', '["office"]', '["leisure"~"^(marina|slipway)$"]', '["man_made"="pier"]', '["craft"]',
           '["tourism"]', '["waterway"="boatyard"]', '["industrial"="shipyard"]', '["seamark:type"]']

# Fiches automatiques : seulement les objets que la carte reprend (page_lieu.OSM), pour alléger les requêtes en ville.
FILTRES_ESCALES = ['["amenity"~"^(restaurant|fast_food|bar|pub|cafe|atm|bank|fuel|ferry_terminal|dive_centre)$"]',
                   '["shop"~"^(supermarket|convenience|general|greengrocer|bakery)$"]', '["tourism"="viewpoint"]']


def requete(lat, lon, filtres=FILTRES):
    autour = f"(around:{RAYON},{lat},{lon})"
    return "[out:json][timeout:90];\n(\n" + "".join(f"  nwr{autour}{f};\n" for f in filtres) + ");\nout center tags;"


def run(fiche):
    contenu = json.loads((RACINE / f"site/contenu/lieux/{fiche}.json").read_text(encoding="utf-8"))
    lieu = next(x for x in donnees.charger()["lieux"] if x["ext_key"] == contenu["lieu"])
    res = georef_osm.overpass(requete(lieu["lat"], lieu["lon"]), RACINE / f"data/raw/osm/points-{fiche}.json", f"points-{fiche}")
    print(f"{fiche} : {len(res['elements'])} objets OpenStreetMap")


def requete_emprise(sud, ouest, nord, est, filtres):
    cadre = f"({sud},{ouest},{nord},{est})"
    return "[out:json][timeout:180];\n(\n" + "".join(f"  nwr{cadre}{f};\n" for f in filtres) + ");\nout center tags;"


def escales():
    """Une requête par groupe d'escales (celui de leur fond de carte), puis un fichier par fiche : ses objets à 3 km."""
    d = donnees.charger()
    redigees = {json.loads(p.read_text(encoding="utf-8"))["lieu"] for p in (RACINE / "site/contenu/lieux").glob("*.json")}
    a_faire = {}
    for lieu in fiche_auto.escales(d, redigees):
        nom = fiche_auto.nom_fiche(d, lieu)
        if not (RACINE / f"data/raw/osm/points-{nom}.json").exists():
            a_faire.setdefault(fiche_auto.fond(lieu) or nom, []).append((nom, lieu))
    marge = RAYON / 111_000 * 1.1  # degrés
    for groupe, membres in a_faire.items():
        lats, lons = [l["lat"] for _, l in membres], [l["lon"] for _, l in membres]
        try:
            res = georef_osm.overpass(
                requete_emprise(min(lats) - marge, min(lons) - marge, max(lats) + marge, max(lons) + marge, FILTRES_ESCALES),
                RACINE / f"data/raw/osm/groupe-{groupe}.json", f"groupe-{groupe}")
        except RuntimeError as erreur:  # Overpass saturé : le groupe sera repris au prochain lancement
            print(erreur, flush=True)
            continue
        for nom, lieu in membres:
            proches = [x for x in res["elements"] if "lat" in x.get("center", x) and donnees_distance(lieu, x.get("center", x)) <= RAYON]
            (RACINE / f"data/raw/osm/points-{nom}.json").write_text(json.dumps({"elements": proches}, ensure_ascii=False),
                                                                     encoding="utf-8")
        print(f"{groupe} : {len(res['elements'])} objets pour {len(membres)} escales", flush=True)
        time.sleep(2)  # une requête à la fois, espacées : Overpass est un service partagé


def donnees_distance(lieu, point):
    """Distance en mètres, assez juste à cette échelle."""
    dy = (point["lat"] - lieu["lat"]) * 111_000
    dx = (point["lon"] - lieu["lon"]) * 111_000 * math.cos(math.radians(lieu["lat"]))
    return math.hypot(dx, dy)


if __name__ == "__main__":
    escales() if sys.argv[1] == "escales" else run(sys.argv[1])
