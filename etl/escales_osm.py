"""python3 etl/escales_osm.py            trie les mouillages, ports et marinas OpenStreetMap des Antilles (D035)
   python3 etl/escales_osm.py --telecharger   télécharge d'abord les régions manquantes (Overpass, cache data/raw/osm/)

À partir des réponses Overpass en cache (data/raw/osm/escales-<région>.json : seamark:type anchorage ou harbour,
leisure=marina, harbour=*), écrit :
- data/raw/caraibes/osm-escales.csv : les escales nommées absentes de la base (pas de lieu à moins de DOUBLON m, ni de même
  nom à moins de MEME_NOM m), rattachées à la zone du lieu connu le plus proche (à moins de RATTACHEMENT m, sinon écartées) ;
- data/raw/caraibes/reperes-mouillages.csv : les repères des guides près desquels OSM place un mouillage, nommé ou non
  (REPERE : 1,5 km pour une île ou un îlot, 600 m pour un point ou un bourg) : import_points_gps les fait passer en « mouillage »,
  avec leur texte des guides et la position du mouillage OSM (le repère était un bourg ou une île).
Les mouillages OSM sans nom et loin de tout repère sont comptés, pas importés. Les mouillages et ports de la base restent tels quels.
Données © contributeurs OpenStreetMap (ODbL) : attribution sur la page Crédits.
"""
import csv
import glob
import json
import math
import sys
from pathlib import Path

import georef_osm

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "site"))
import donnees  # noqa: E402

CACHE = RACINE / "data/raw/osm"
SORTIE = RACINE / "data/raw/caraibes/osm-escales.csv"
RECLASSEMENT = RACINE / "data/raw/caraibes/reperes-mouillages.csv"
COLONNES = ["osm_id", "nom", "type", "sous_type", "lat", "lon", "zone_key", "pays", "note"]
COLONNES_RECLASSEMENT = ["fiche", "spot", "osm_id", "distance_m", "lat", "lon"]
DOUBLON, MEME_NOM, RATTACHEMENT = 400, 5000, 25000  # mètres
REPERE = {"Repère d’île / îlot": 1500, "Repère géographique": 600, "Point distinct non confirmé": 600}  # mouillage OSM à moins de
REGIONS = {"floride-bahamas-nord": (23.5, -82.5, 27.6, -74), "bahamas-sud-tci": (20.5, -76, 23.5, -70.5),
           "cuba-caimans-jamaique": (17.5, -85.5, 23.5, -74), "hispaniola-pr-vierges": (17.3, -75, 20.2, -64),
           "petites-antilles-nord": (15, -64, 18.7, -60.5), "petites-antilles-sud": (11.8, -62.2, 15, -59),
           "trinidad-venezuela-abc": (9.5, -71, 12.6, -59.5)}
REQUETE = """[out:json][timeout:300];
(
  nwr["seamark:type"~"^(anchorage|harbour)$"]({b});
  nwr["leisure"="marina"]({b});
  nwr["harbour"]({b});
);
out center tags;"""


def distance(lat1, lon1, lat2, lon2):
    """Mètres, approximation plate suffisante à moins de 50 km."""
    c = math.cos(math.radians((lat1 + lat2) / 2))
    return math.hypot((lat1 - lat2) * 111320, (lon1 - lon2) * 111320 * c)


def telecharger():
    for nom, b in REGIONS.items():
        chemin = CACHE / f"escales-{nom}.json"
        if not chemin.exists():
            georef_osm.overpass(REQUETE.format(b=",".join(str(x) for x in b)), chemin, nom)


def lire_caches(dossier=CACHE):
    """Éléments OSM des caches, dédoublonnés (les régions se recouvrent)."""
    vus, res = set(), []
    for chemin in sorted(glob.glob(str(dossier / "escales-*.json"))):
        for el in json.loads(Path(chemin).read_text(encoding="utf-8")).get("elements", []):
            cle = (el["type"], el["id"])
            if cle not in vus:
                vus.add(cle)
                res.append(el)
    return res


def point(el):
    c = el if "lat" in el else el.get("center") or {}
    return (c.get("lat"), c.get("lon"))


GENERIQUES = {"harbour", "harbor", "marina", "port", "port de peche", "port de plaisance", "anchorage", "mooring", "moorings",
              "jetty", "pier", "dock", "boat ramp", "fishing harbour", "fishing port", "yacht club"}  # un nom qui ne nomme rien


def classer(tags):
    """(type, sous_type) : mouillage pour seamark anchorage ; port pour harbour, marina ; sinon None (abandonné compris)."""
    if any(k in tags for k in ("disused", "abandoned")) or "abandon" in tags.get("name", "").lower():
        return None, None
    sm = tags.get("seamark:type")
    if sm == "anchorage":
        return "mouillage", "seamark:type=anchorage"
    if tags.get("leisure") == "marina":
        if "mooring" in nom_de(tags).lower():  # champ de bouées déclaré en marina (Roseau…) : un mouillage
            return "mouillage", "leisure=marina (bouées)"
        return "port_marina", "leisure=marina"
    if sm == "harbour":
        cat = tags.get("seamark:harbour:category")
        return "port_marina", f"seamark:harbour:category={cat}" if cat else "seamark:type=harbour"
    if tags.get("harbour"):
        return "port_marina", f"harbour={tags['harbour']}"
    return None, None


def nom_de(tags):
    for k in ("name", "name:fr", "name:en", "seamark:name", "alt_name"):
        if tags.get(k, "").strip():
            return " ".join(tags[k].split())
    return ""


def trier(elements, lieux):
    """(escales à importer, repères à requalifier, comptes). `lieux` : ceux de la base, avec lat, lon, nom, type, zone_key,
    sous_type, ext_key."""
    places = [l for l in lieux if l.get("lat") is not None and not l["ext_key"].startswith("osm/")]  # relance : sans l'import précédent
    reperes = [l for l in places if l.get("sous_type") in REPERE]  # requalifiés compris (type déjà « mouillage » à la relance)
    escales, requalifies = [], {}
    comptes = {"elements": 0, "hors_classe": 0, "reperes": 0, "sans_nom": 0, "doublons": 0, "hors_zone": 0}
    retenus = []  # pour les doublons entre éléments OSM
    for el in elements:
        comptes["elements"] += 1
        tags = el.get("tags", {})
        typ, sous_type = classer(tags)
        lat, lon = point(el)
        if not typ or lat is None:
            comptes["hors_classe"] += 1
            continue
        osm_id = f"{el['type'][0]}{el['id']}"
        if typ == "mouillage":
            pres = [(distance(lat, lon, r["lat"], r["lon"]), r) for r in reperes]
            pres = [(d, r) for d, r in pres if d <= REPERE[r["sous_type"]]]
            if pres:  # le mouillage d'un repère des guides : le repère devient le mouillage, l'élément n'est pas importé à part
                d, r = min(pres, key=lambda x: x[0])
                if r["ext_key"] not in requalifies or d < requalifies[r["ext_key"]][1]:
                    requalifies[r["ext_key"]] = (osm_id, d, r, lat, lon)
                comptes["reperes"] += 1
                continue
        nom = nom_de(tags)
        n = georef_osm.norm(nom)
        if not nom or n in GENERIQUES:
            comptes["sans_nom"] += 1
            continue
        proche = min(places + retenus, key=lambda l: distance(lat, lon, l["lat"], l["lon"]), default=None)
        if proche is None:
            comptes["hors_zone"] += 1
            continue
        d_proche = distance(lat, lon, proche["lat"], proche["lon"])
        meme_nom = any(georef_osm.norm(l["nom"]) == n and distance(lat, lon, l["lat"], l["lon"]) <= MEME_NOM for l in places + retenus)
        if d_proche <= DOUBLON or meme_nom:
            comptes["doublons"] += 1
            continue
        if d_proche > RATTACHEMENT:
            comptes["hors_zone"] += 1
            continue
        zone = min(places, key=lambda l: distance(lat, lon, l["lat"], l["lon"]))
        ligne = {"osm_id": osm_id, "nom": nom, "type": typ, "sous_type": sous_type, "lat": f"{lat:.6f}", "lon": f"{lon:.6f}",
                 "zone_key": zone["zone_key"], "pays": zone["zone_key"].split("/")[0],
                 "note": f"Rattaché à {zone['nom']} ({round(distance(lat, lon, zone['lat'], zone['lon']) / 1000, 1)} km)"}
        escales.append(ligne)
        retenus.append({"lat": lat, "lon": lon, "nom": nom})
    recl = [{"fiche": r["ext_key"].split("/")[1], "spot": r["nom"], "osm_id": osm_id, "distance_m": str(round(d)),
             "lat": f"{lat:.6f}", "lon": f"{lon:.6f}"}  # la fiche prend le point du mouillage OSM, pas celui du repère
            for osm_id, d, r, lat, lon in requalifies.values() if r["ext_key"].startswith("caraibes-gps/")]
    return escales, recl, comptes


def ecrire(lignes, chemin, colonnes):
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with chemin.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, colonnes)
        w.writeheader()
        w.writerows(lignes)


def run(telecharger_d_abord=False):
    if telecharger_d_abord:
        telecharger()
    d = donnees.charger()
    escales, recl, comptes = trier(lire_caches(), d["lieux"])
    escales.sort(key=lambda x: (x["pays"], x["zone_key"], x["nom"]))
    recl.sort(key=lambda x: (x["fiche"], x["spot"]))
    ecrire(escales, SORTIE, COLONNES)
    ecrire(recl, RECLASSEMENT, COLONNES_RECLASSEMENT)
    par_pays = {}
    for e in escales:
        par_pays.setdefault(e["pays"], {"mouillage": 0, "port_marina": 0})[e["type"]] += 1
    print(f"{comptes['elements']} éléments OSM : {comptes['hors_classe']} hors classe, {comptes['reperes']} mouillages d'un repère "
          f"des guides, {comptes['sans_nom']} sans nom, {comptes['doublons']} déjà dans la base, {comptes['hors_zone']} loin de toute zone connue")
    print(f"{len(escales)} escales à importer → {SORTIE.relative_to(RACINE)} ; {len(recl)} repères des guides deviennent "
          f"des mouillages → {RECLASSEMENT.relative_to(RACINE)}")
    for pays, c in sorted(par_pays.items(), key=lambda x: -sum(x[1].values())):
        print(f"  {pays:3} {c['mouillage']:4} mouillages {c['port_marina']:4} ports/marinas")
    return escales, recl, comptes


if __name__ == "__main__":
    run("--telecharger" in sys.argv[1:])
