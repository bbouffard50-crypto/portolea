"""Repères OpenStreetMap autour d'une fiche : douane, marinas, commerces, restaurants, plongée, points de vue.

Usage : python3 etl/points_osm.py tyrrel-bay
  Interroge Overpass dans un rayon de 3 km autour du lieu de la fiche et met la réponse en cache dans
  data/raw/osm/points-<fiche>.json ; la carte de la fiche en reprend une partie (page_lieu.OSM). Cache présent : rien à faire.
Données © contributeurs OpenStreetMap (ODbL) : attribution sur la carte et la page Crédits.
"""
import json
import sys
from pathlib import Path

import georef_osm

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "site"))
import donnees  # noqa: E402

RAYON = 3000  # mètres
FILTRES = ['["shop"]', '["amenity"]', '["office"]', '["leisure"~"^(marina|slipway)$"]', '["man_made"="pier"]', '["craft"]',
           '["tourism"]', '["waterway"="boatyard"]', '["industrial"="shipyard"]', '["seamark:type"]']


def requete(lat, lon):
    autour = f"(around:{RAYON},{lat},{lon})"
    return "[out:json][timeout:90];\n(\n" + "".join(f"  nwr{autour}{f};\n" for f in FILTRES) + ");\nout center tags;"


def run(fiche):
    contenu = json.loads((RACINE / f"site/contenu/lieux/{fiche}.json").read_text(encoding="utf-8"))
    lieu = next(x for x in donnees.charger()["lieux"] if x["ext_key"] == contenu["lieu"])
    res = georef_osm.overpass(requete(lieu["lat"], lieu["lon"]), RACINE / f"data/raw/osm/points-{fiche}.json", f"points-{fiche}")
    print(f"{fiche} : {len(res['elements'])} objets OpenStreetMap")


if __name__ == "__main__":
    run(sys.argv[1])
