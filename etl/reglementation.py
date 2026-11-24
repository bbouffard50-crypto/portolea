"""Zones réglementées, aires protégées et zones de mouillage balisées, d'après OpenStreetMap / OpenSeaMap (ODbL).

Usage : python3 etl/reglementation.py [région…]      (défaut : toutes les régions de REGIONS)
  Deux requêtes Overpass par région (nœuds et chemins, puis relations : le miroir français ne renvoie pas la géométrie des
  relations dans une requête mixte), en cache dans data/raw/osm/reglementation-<région>-{nw,rel}.json, puis
  site/contenu/reglementation/<région>.geojson : polygones, lignes et points classés (`k`), nommés (`n`), titrés (`t`),
  colorés (`c`) et sourcés (`s`). La fiche (page_lieu.reglementation) n'en garde que les objets proches du lieu.
Écartés : parcs régionaux et marins, sanctuaire Agoa, réserves biologiques forestières, limites portuaires, membres
  sans nom des grands parcs : trop vastes ou sans effet sur un plaisancier au mouillage.
Données © contributeurs OpenStreetMap (ODbL) : attribution sur la carte et la page Crédits. Les arrêtés préfectoraux font foi.
"""
import json
import math
import sys
from pathlib import Path

import georef_osm

RACINE = Path(__file__).resolve().parent.parent
CACHE = RACINE / "data/raw/osm"
SORTIE = RACINE / "site/contenu/reglementation"
# Le miroir français d'abord : le serveur principal sature (502) et refuse certains agents.
ENDPOINTS = ["https://overpass.openstreetmap.fr/api/interpreter"] + georef_osm.ENDPOINTS
REGIONS = {  # sud, ouest, nord, est
    "martinique": (14.35, -61.30, 14.95, -60.75),
}
FILTRES = ['["seamark:type"~"^(restricted_area|anchorage)$"]', '["seamark:type"="mooring"]["seamark:mooring:category"="buoy"]',
           '["boundary"="protected_area"]', '["leisure"="nature_reserve"]']
ECARTES = ("parc", "réserve biologique", "limit of port", "sanctuaire")
COULEURS = {"mouillage_interdit": "#c62828", "acces_interdit": "#b5179e", "reglemente": "#b5179e",
            "protege": "#2e7d32", "mouillage_zone": "#0a5b7c", "bouee": "#f2f2f2"}
TITRES = {"mouillage_interdit": "Mouillage interdit", "acces_interdit": "Accès interdit", "reglemente": "Zone réglementée",
          "protege": "Espace protégé", "mouillage_zone": "Zone de mouillage", "bouee": "Bouée d’amarrage"}


def requete(bbox, genre):
    b = ",".join(str(v) for v in bbox)
    return "[out:json][timeout:180];\n(\n" + "".join(f"  {genre}{f}({b});\n" for f in FILTRES) + ");\nout geom;"  # pas « out geom tags » : ce mode tait les membres des relations


def classer(tags):
    """(k, titre) d'un objet, ou None s'il n'intéresse pas un plaisancier."""
    genre = tags.get("seamark:type")
    if genre == "restricted_area":
        restriction = tags.get("seamark:restricted_area:restriction", "")
        categorie = tags.get("seamark:restricted_area:category", "")
        if "no_anchoring" in restriction:
            return "mouillage_interdit", TITRES["mouillage_interdit"]
        if "no_entry" in restriction:
            return "acces_interdit", "Zone militaire, accès interdit" if categorie == "military" else TITRES["acces_interdit"]
        if "limit of port" in (tags.get("name") or tags.get("seamark:name", "")).lower():
            return "reglemente", "Limites administratives du port"
        return "reglemente", TITRES["reglemente"]
    if genre == "anchorage":
        petite = tags.get("seamark:anchorage:category") == "small_craft"
        return "mouillage_zone", "Zone de mouillage (petites embarcations)" if petite else TITRES["mouillage_zone"]
    if genre == "mooring":
        return "bouee", TITRES["bouee"]
    if tags.get("boundary") == "protected_area" or tags.get("leisure") == "nature_reserve":
        nom, titre = tags.get("name", ""), tags.get("protection_title", "")
        if not nom or any(m in (nom + " " + titre).lower() for m in ECARTES) or tags.get("protect_class") in ("5", "98"):
            return None
        return "protege", titre or TITRES["protege"]
    return None


TOLERANCE = 0.00008  # degrés (~9 m) : au-delà, un point compte dans le dessin


def _points(geometrie):
    pts = [[round(p["lon"], 5), round(p["lat"], 5)] for p in geometrie]
    return [p for i, p in enumerate(pts) if i == 0 or p != pts[i - 1]]


def simplifier(pts, tol=TOLERANCE):
    """Douglas-Peucker : ôte les points à moins de `tol` de la corde entre les extrémités, qui sont gardées."""
    if len(pts) <= 2:
        return pts
    (x0, y0), (x1, y1) = pts[0], pts[-1]
    dx, dy = x1 - x0, y1 - y0
    norme = math.hypot(dx, dy)
    imax, dmax = 0, -1.0
    for i in range(1, len(pts) - 1):
        px, py = pts[i]
        d = abs(dx * (y0 - py) - (x0 - px) * dy) / norme if norme else math.hypot(px - x0, py - y0)
        if d > dmax:
            imax, dmax = i, d
    if dmax <= tol:
        return [pts[0], pts[-1]]
    return simplifier(pts[:imax + 1], tol)[:-1] + simplifier(pts[imax:], tol)


def anneaux(membres):
    """Les anneaux fermés formés par les chemins `outer` d'une relation, raccordés bout à bout (dans un ordre et un sens quelconques)."""
    restes = [_points(m["geometry"]) for m in membres if m.get("role") in ("outer", "") and m.get("geometry")]
    fermes = []
    while restes:
        anneau = restes.pop(0)
        while anneau[0] != anneau[-1]:
            for i, s in enumerate(restes):
                if s[0] == anneau[-1]:
                    anneau += s[1:]
                elif s[-1] == anneau[-1]:
                    anneau += s[-2::-1]
                else:
                    continue
                restes.pop(i)
                break
            else:
                break  # anneau ouvert (relation incomplète) : écarté
        anneau = simplifier(anneau)
        if anneau[0] == anneau[-1] and len(anneau) >= 4:
            fermes.append(anneau)
    return fermes


def geometrie(x):
    if x["type"] == "node":
        return {"type": "Point", "coordinates": [round(x["lon"], 5), round(x["lat"], 5)]}
    if x["type"] == "way":
        pts = simplifier(_points(x.get("geometry", [])))
        if len(pts) >= 4 and pts[0] == pts[-1]:
            return {"type": "Polygon", "coordinates": [pts]}
        return {"type": "LineString", "coordinates": pts} if len(pts) >= 2 else None
    polygones = anneaux(x.get("members", []))
    if not polygones:
        return None
    return {"type": "Polygon", "coordinates": polygones} if len(polygones) == 1 else {"type": "MultiPolygon", "coordinates": [[a] for a in polygones]}


def features(elements):
    """Les Features GeoJSON des objets retenus, tries par genre puis nom."""
    out = []
    for x in elements:
        tags = x.get("tags", {})
        classe = classer(tags)
        geom = geometrie(x) if classe else None
        if not geom:
            continue
        k, titre = classe
        reference = tags.get("source", "")  # un arrêté ou un avis aux navigateurs, pas la mention du cadastre
        source = f'OSM {x["type"]} {x["id"]}' + (f" · {reference}" if 0 < len(reference) <= 30 else "")
        out.append({"type": "Feature", "geometry": geom,
                    "properties": {"k": k, "t": titre, "n": tags.get("name") or tags.get("seamark:name", ""), "c": COULEURS[k], "s": source}})
    return sorted(out, key=lambda f: (f["properties"]["k"], f["properties"]["n"]))


def run(regions):
    SORTIE.mkdir(parents=True, exist_ok=True)
    for region in regions:
        bbox = REGIONS[region]
        elements = []
        for genre in ("nw", "rel"):
            res = georef_osm.overpass(requete(bbox, genre), CACHE / f"reglementation-{region}-{genre}.json", f"reglementation-{region}", endpoints=ENDPOINTS)
            elements += res["elements"]
        fc = {"type": "FeatureCollection", "features": features(elements)}
        (SORTIE / f"{region}.geojson").write_text(json.dumps(fc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        genres = {}
        for f in fc["features"]:
            genres[f["properties"]["k"]] = genres.get(f["properties"]["k"], 0) + 1
        print(region, ":", len(fc["features"]), "objets", genres)


if __name__ == "__main__":
    run(sys.argv[1:] or list(REGIONS))
