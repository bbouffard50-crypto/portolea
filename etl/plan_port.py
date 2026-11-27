"""Plan des ports et marinas d'après OpenStreetMap / OpenSeaMap : pontons, quais, digues, balisage, sanitaires.

Usage : python3 etl/plan_port.py [groupe…]
  Une requête Overpass par groupe d'escales (celui de leur fond de carte), avec la géométrie des objets, mise en cache dans
  data/raw/osm/plan-groupe-<groupe>.json, puis un fichier par fiche de port : data/raw/osm/plan-<fiche>.json, ses objets à
  RAYON mètres. La fiche en dessine le plan (page_lieu.plan_port) et en tire une partie des services (services_port).
  Les mouillages ont le même fichier ; leur fiche n'en dessine que le balisage et le chenal.
  Cache présent : rien à faire.
Données © contributeurs OpenStreetMap (ODbL) : attribution sur la carte et la page Crédits.
"""
import json
import sys
import time
from pathlib import Path

import georef_osm
from points_osm import donnees_distance

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "site"))
import donnees  # noqa: E402
import fiche_auto  # noqa: E402

RAYON = 1500  # mètres autour du repère du port
BALISAGE = '["seamark:type"~"^(buoy_|beacon_|light|navigation_line|recommended_track|fairway|mooring|small_craft_facility|harbour)"]'
FILTRES = ['["man_made"~"^(pier|breakwater|groyne|quay)$"]', '["waterway"="dock"]', '["leisure"="marina"]', BALISAGE,
           '["amenity"~"^(toilets|shower|drinking_water|water_point|fuel|harbourmaster)$"]']


def requete(ports, filtres=FILTRES):
    corps = "".join(f"  nwr(around:{RAYON},{l['lat']},{l['lon']}){f};\n" for l in ports for f in filtres)
    return "[out:json][timeout:180];\n(\n" + corps + ");\nout geom tags;"


def proche(lieu, x):
    """Un objet dont un point au moins tombe à RAYON mètres du port."""
    pts = [x] if "lat" in x else list(x.get("geometry", []))
    for m in x.get("members", []):
        pts += m.get("geometry", [])
    return any(p and donnees_distance(lieu, p) <= RAYON for p in pts)


def run(groupes=()):
    """Plans des ports et balisage des mouillages qui manquent (de tous les groupes, ou de ceux nommés)."""
    d = donnees.charger()
    redigees = {json.loads(p.read_text(encoding="utf-8"))["lieu"] for p in (RACINE / "site/contenu/lieux").glob("*.json")}
    a_faire = {}
    for lieu in fiche_auto.escales(d, redigees):
        nom = fiche_auto.nom_fiche(d, lieu)
        groupe = fiche_auto.fond(lieu) or nom
        if lieu["type"] in ("port_marina", "mouillage") and not (RACINE / f"data/raw/osm/plan-{nom}.json").exists() \
                and (not groupes or groupe in groupes):
            # Les mouillages ont leur cache, balisage seul : celui du groupe ne couvre que les abords de ses ports.
            a_faire.setdefault(groupe + ("-mouillages" if lieu["type"] == "mouillage" else ""), []).append((nom, lieu))
    for groupe, membres in a_faire.items():
        filtres = [BALISAGE] if groupe.endswith("-mouillages") else FILTRES
        try:
            res = georef_osm.overpass(requete([l for _, l in membres], filtres),
                                      RACINE / f"data/raw/osm/plan-groupe-{groupe}.json", f"plan-{groupe}")
        except RuntimeError as erreur:  # Overpass saturé : le groupe sera repris au prochain lancement
            print(erreur, flush=True)
            continue
        for nom, lieu in membres:
            objets = [x for x in res["elements"] if proche(lieu, x)]
            (RACINE / f"data/raw/osm/plan-{nom}.json").write_text(json.dumps({"elements": objets}, ensure_ascii=False),
                                                                   encoding="utf-8")
        print(f"{groupe} : {len(res['elements'])} objets pour {len(membres)} ports", flush=True)
        time.sleep(30)  # Overpass impose un délai après chaque requête lourde (sinon HTTP 429)


if __name__ == "__main__":
    run(sys.argv[1:])
