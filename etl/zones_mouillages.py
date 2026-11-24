"""python3 etl/zones_mouillages.py trace.kml [--lieu "Nom du lieu"]   importe les zones de mouillage tracées (D026)
   python3 etl/zones_mouillages.py zones.geojson [--lieu "Nom du lieu"]
   python3 etl/zones_mouillages.py --export zones.geojson             écrit les zones connues, à retoucher dans geojson.io ou QGIS

Un fichier KML exporté de Google Earth (Fichier › Exporter en fichier KML) ou un GeoJSON (geojson.io, QGIS). Chaque polygone est
un polygone de la zone de mouillage du lieu, chaque point son ponton d'annexe. Le lieu d'un repère (Placemark KML, Feature GeoJSON)
est son nom : la clé du lieu (propriété GeoJSON « cle » ou « lieu », sinon « name ») ou son nom exact, accents et casse ignorés ;
avec --lieu, tout le fichier va à ce lieu, quels que soient les noms. Le résultat va dans data/admin/corrections.json comme une
correction du fondateur, avec les mêmes contrôles que l'admin.
"""
import json
import sys
import unicodedata
from pathlib import Path
from xml.etree import ElementTree

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "etl"))
import corrections  # noqa: E402
import import_points_gps as imp  # noqa: E402


def _norm(texte):
    return "".join(c for c in unicodedata.normalize("NFD", str(texte or "")) if unicodedata.category(c) != "Mn").casefold().strip()


def lire_kml(texte):
    """Les repères d'un KML en Features GeoJSON (Polygon ou Point, propriété « name ») ; les altitudes sont ignorées."""
    local = lambda el: el.tag.rsplit("}", 1)[-1]  # noqa: E731
    racine = ElementTree.fromstring(texte)
    features = []
    for pm in (el for el in racine.iter() if local(el) == "Placemark"):
        nom = next((el.text for el in pm.iter() if local(el) == "name"), None)
        for geom in (el for el in pm.iter() if local(el) in ("Polygon", "Point")):
            if local(geom) == "Polygon":
                ext = next((el for el in geom.iter() if local(el) == "outerBoundaryIs"), None)
                coords = next((el for el in (ext or geom).iter() if local(el) == "coordinates"), None)
            else:
                coords = next((el for el in geom.iter() if local(el) == "coordinates"), None)
            pts = [[float(v) for v in triplet.split(",")[:2]] for triplet in (coords.text or "").split()]
            if local(geom) == "Polygon":
                features.append({"type": "Feature", "properties": {"name": nom}, "geometry": {"type": "Polygon", "coordinates": [pts]}})
            elif pts:
                features.append({"type": "Feature", "properties": {"name": nom}, "geometry": {"type": "Point", "coordinates": pts[0]}})
    return {"type": "FeatureCollection", "features": features}


def lire(chemin):
    """Le GeoJSON d'un fichier .kml ou .geojson/.json."""
    texte = Path(chemin).read_text(encoding="utf-8")
    return lire_kml(texte) if Path(chemin).suffix.lower() == ".kml" else json.loads(texte)


def _trouver(nom, courants):
    if nom in courants:
        return nom
    cles = [k for k, x in courants.items() if _norm(x["nom"]) == _norm(nom)]
    if len(cles) != 1:
        raise ValueError(f"lieu inconnu : {nom!r}" if not cles else f"plusieurs lieux s'appellent {nom!r} : donner la clé")
    return cles[0]


def importer(geojson, chemin=None, lieu=None):
    """Pose sur chaque lieu ses polygones (zone) et son point (ponton) ; renvoie les clés modifiées. Une Feature fausse
    arrête tout avant d'écrire. `lieu` (clé ou nom) reçoit tout le fichier."""
    zones, lieux = imp.load()
    zones = {z["ext_key"]: z for z in zones}
    lieux_src = {x["ext_key"]: x for x in imp.load(corr={"lieux": {}, "zones": {}})[1]}
    corr = corrections.lire(chemin)
    courants = {x["ext_key"]: x for x in lieux}
    par_lieu = {}
    for f in geojson.get("features", []):
        props = f.get("properties") or {}
        cle = _trouver(lieu or props.get("cle") or props.get("lieu") or props.get("name"), courants)
        geom = f.get("geometry") or {}
        entree = par_lieu.setdefault(cle, {"zone": [], "ponton": None})
        if geom.get("type") == "Polygon":
            entree["zone"].append(geom["coordinates"][0])
        elif geom.get("type") == "MultiPolygon":
            entree["zone"].extend(p[0] for p in geom["coordinates"])
        elif geom.get("type") == "Point":
            entree["ponton"] = geom["coordinates"][:2]
        else:
            raise ValueError(f"{cle} : un polygone ou un point attendu, pas {geom.get('type')}")
    faites = []
    for cle, trace in par_lieu.items():
        x = courants[cle]
        entree = {**{k: x.get(k) for k in corrections.CHAMPS_LIEU}, "zone": trace["zone"] or x.get("zone"),
                  "ponton": trace["ponton"] or x.get("ponton")}
        valeurs = corrections.verifier_lieu(entree, lieux_src.get(cle), zones)
        corrections.poser(corr, "lieux", cle, valeurs, lieux_src.get(cle))
        faites.append(cle)
    corrections.ecrire(corr, chemin)
    return faites


def exporter():
    _, lieux = imp.load()
    features = []
    for x in lieux:
        props = {"cle": x["ext_key"], "nom": x["nom"]}
        if x.get("zone"):
            anneaux = [a + a[:1] for a in x["zone"]]
            geom = {"type": "Polygon", "coordinates": anneaux} if len(anneaux) == 1 else {"type": "MultiPolygon", "coordinates": [[a] for a in anneaux]}
            features.append({"type": "Feature", "properties": props, "geometry": geom})
        if x.get("ponton"):
            features.append({"type": "Feature", "properties": {**props, "genre": "ponton"}, "geometry": {"type": "Point", "coordinates": x["ponton"]}})
    return {"type": "FeatureCollection", "features": features}


if __name__ == "__main__":
    args = sys.argv[1:]
    if args[:1] == ["--export"]:
        Path(args[1]).write_text(json.dumps(exporter(), ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{len(exporter()['features'])} zones et pontons → {args[1]}")
    else:
        lieu = args[args.index("--lieu") + 1] if "--lieu" in args else None
        faites = importer(lire(args[0]), lieu=lieu)
        print(f"{len(faites)} lieu(x) mis à jour : " + ", ".join(faites))
