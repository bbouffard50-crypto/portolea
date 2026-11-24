"""python3 etl/zones_mouillages.py trace.kml [--lieu "Nom"] [--noms noms.csv]   importe les zones et repères tracés (D026)
   python3 etl/zones_mouillages.py zones.geojson …
   python3 etl/zones_mouillages.py --export zones.geojson             écrit les zones connues, à retoucher dans geojson.io ou QGIS

Un fichier KML exporté de Google Earth (Fichier › Exporter en fichier KML) ou un GeoJSON (geojson.io, QGIS). Chaque polygone est
un polygone de la zone de mouillage du lieu, chaque point un repère nommé (ponton, bouée, épave… : genre lu dans le nom). Le lieu d'un repère (Placemark KML, Feature GeoJSON)
vient de son nom (propriété GeoJSON « cle » ou « lieu », sinon « name ») : la table de correspondance (--noms, par défaut
data/raw/caraibes/traces/noms.csv : nom, cle), sinon la clé du lieu, sinon son nom, accents, casse, tirets et préfixe
« Mouillage » / « Ponton » ignorés, comparé au nom de la fiche ou à l'un de ses segments (« Pointe du Bout, rade extérieure / Anse
Mitan » répond à « Anse Mitan »). Un repère sans nom, d'un lieu inconnu ou ambigu, attend dans l'admin (« À rattacher »). Avec --lieu,
tout le fichier va à ce lieu. Le résultat va dans data/admin/corrections.json comme une correction du fondateur, avec les mêmes
contrôles que l'admin.
"""
import csv
import json
import re
import sys
import unicodedata
import zipfile
from pathlib import Path
from xml.etree import ElementTree

RACINE = Path(__file__).resolve().parent.parent
NOMS = RACINE / "data" / "raw" / "caraibes" / "traces" / "noms.csv"  # nom donné dans Google Earth → clé du lieu
sys.path.insert(0, str(RACINE / "etl"))
import corrections  # noqa: E402
import import_points_gps as imp  # noqa: E402

PREFIXE = re.compile(r"^(mouill?age|ponton|zone)\s+")
ARTICLE = re.compile(r"^(de la |de l'|des |du |de |d'|l'|les |le |la )")
SANS_NOM = re.compile(r"^$|sans titre|untitled")  # « Polygone sans titre » : nom par défaut de Google Earth


def _norm(texte):
    t = "".join(c for c in unicodedata.normalize("NFD", str(texte or "")) if unicodedata.category(c) != "Mn").casefold()
    return re.sub(r"\s+", " ", t.replace("’", "'").replace("-", " ")).strip()


def _segments(nom):
    """Les formes sous lesquelles un nom de fiche répond : entier, et chaque segment (« / », « , »), article en tête ôté."""
    formes = {_norm(nom)}
    for s in re.split(r"\s*[/,]\s*", nom):
        formes.update({_norm(s), ARTICLE.sub("", _norm(s))})
    return formes - {""}


def lire_noms(chemin=NOMS):
    """{nom normalisé : clé} de la table de correspondance, vide sans fichier."""
    if not Path(chemin).exists():
        return {}
    with open(chemin, newline="", encoding="utf-8") as f:
        return {_norm(r["nom"]): r["cle"] or "" for r in csv.DictReader(f)}  # cle vide : nom à attribuer, écarté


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
    """Le GeoJSON d'un fichier .kml, .kmz (zip contenant doc.kml) ou .geojson/.json."""
    suffixe = Path(chemin).suffix.lower()
    if suffixe == ".kmz":
        with zipfile.ZipFile(chemin) as z:
            nom = next(n for n in z.namelist() if n.lower().endswith(".kml"))
            return lire_kml(z.read(nom).decode("utf-8"))
    texte = Path(chemin).read_text(encoding="utf-8")
    return lire_kml(texte) if suffixe == ".kml" else json.loads(texte)


def _trouver(nom, courants, noms=None):
    n = _norm(nom)
    if noms and n in noms:
        if not noms[n]:
            raise ValueError(f"{nom!r} : à attribuer dans noms.csv")
        if noms[n] not in courants:
            raise ValueError(f"{nom!r} : clé inconnue dans noms.csv ({noms[n]})")
        return noms[n]
    if nom in courants:
        return nom
    sans_prefixe = ARTICLE.sub("", PREFIXE.sub("", n))
    cles = [k for k, x in courants.items() if _norm(x["nom"]) == n] or \
        [k for k, x in courants.items() if sans_prefixe and sans_prefixe in _segments(x["nom"])]
    if len(cles) != 1:
        raise ValueError(f"lieu inconnu : {nom!r}" if not cles else f"{nom!r} répond à plusieurs lieux ({', '.join(cles)}) : donner la clé")
    return cles[0]


def planifier(geojson, corr, courants, noms=None, lieu=None, fichier=""):
    """({clé : {"zone": [anneaux], "reperes": [repères]}}, tracés à rattacher). Un polygone va à la zone de son lieu, un
    point devient un repère nommé ; un repère sans nom, d'un lieu inconnu ou ambigu, attend dans « a_rattacher », sauf s'il
    a déjà été rattaché (corr["rattachements"]), écarté, ou s'il est déjà posé sur un lieu. Une géométrie fausse lève."""
    poses = {corrections.empreinte_trace("Polygon", a) for x in courants.values() for a in (x.get("zone") or [])}
    poses |= {corrections.empreinte_trace("Point", [r["lon"], r["lat"]]) for x in courants.values() for r in (x.get("reperes") or [])}
    vus = {t["id"] for t in corr["a_rattacher"]} | set(corr["traces_ignorees"]) | poses
    par_lieu, a_rattacher = {}, []
    for f in geojson.get("features", []):
        props, geom = f.get("properties") or {}, f.get("geometry") or {}
        nom = props.get("name") or ""
        if geom.get("type") == "Polygon":
            morceaux = [("Polygon", geom["coordinates"][0])]
        elif geom.get("type") == "MultiPolygon":
            morceaux = [("Polygon", poly[0]) for poly in geom["coordinates"]]
        elif geom.get("type") == "Point":
            morceaux = [("Point", geom["coordinates"][:2])]
        else:
            raise ValueError(f"{nom or 'repère sans nom'} : un polygone ou un point attendu, pas {geom.get('type')}")
        try:
            cle, raison = _trouver(lieu or props.get("cle") or props.get("lieu") or nom, courants, noms), ""
        except ValueError as err:
            cle, raison = None, "sans nom" if SANS_NOM.search(_norm(nom)) else str(err)
        for genre, coords in morceaux:
            empreinte = corrections.empreinte_trace(genre, coords)
            cible = cle or corr["rattachements"].get(empreinte)
            if cible:
                trace = par_lieu.setdefault(cible, {"zone": [], "reperes": []})
                if genre == "Polygon":
                    trace["zone"].append(coords)
                else:
                    trace["reperes"].append({"nom": nom, "genre": corrections.genre_repere(nom), "lon": coords[0], "lat": coords[1]})
            elif empreinte not in vus:
                vus.add(empreinte)
                a_rattacher.append({"id": empreinte, "nom": nom, "raison": raison, "fichier": fichier,
                                    "geometrie": {"type": genre, "coordinates": coords}})
    return par_lieu, a_rattacher


def appliquer(par_lieu, a_rattacher, corr, courants, lieux_src, zones):
    """Pose les tracés : la zone d'un lieu est celle du fichier ; ses repères aussi, s'il en a dans le fichier."""
    for cle, trace in par_lieu.items():
        x = courants[cle]
        entree = {**{k: x.get(k) for k in corrections.CHAMPS_LIEU}, "zone": trace["zone"] or x.get("zone"),
                  "reperes": trace["reperes"] or x.get("reperes")}
        corrections.poser(corr, "lieux", cle, corrections.verifier_lieu(entree, lieux_src.get(cle), zones), lieux_src.get(cle))
    corr["a_rattacher"] += a_rattacher


def importer(geojson, chemin=None, lieu=None, noms=None, fichier=""):
    """Ligne de commande : planifier() puis appliquer(), écrit dans le fichier de corrections ; renvoie (clés modifiées,
    tracés à rattacher). Une géométrie fausse arrête tout avant d'écrire."""
    zones, lieux = imp.load()
    zones = {z["ext_key"]: z for z in zones}
    lieux_src = {x["ext_key"]: x for x in imp.load(corr={"lieux": {}, "zones": {}})[1]}
    corr = corrections.lire(chemin)
    courants = {x["ext_key"]: x for x in lieux}
    par_lieu, a_rattacher = planifier(geojson, corr, courants, noms, lieu, fichier)
    appliquer(par_lieu, a_rattacher, corr, courants, lieux_src, zones)
    corrections.ecrire(corr, chemin)
    return list(par_lieu), a_rattacher


def exporter():
    _, lieux = imp.load()
    features = []
    for x in lieux:
        props = {"cle": x["ext_key"], "nom": x["nom"]}
        if x.get("zone"):
            anneaux = [a + a[:1] for a in x["zone"]]
            geom = {"type": "Polygon", "coordinates": anneaux} if len(anneaux) == 1 else {"type": "MultiPolygon", "coordinates": [[a] for a in anneaux]}
            features.append({"type": "Feature", "properties": props, "geometry": geom})
        for r in x.get("reperes") or []:
            features.append({"type": "Feature", "properties": {**props, "name": r["nom"], "genre": r["genre"]},
                             "geometry": {"type": "Point", "coordinates": [r["lon"], r["lat"]]}})
    return {"type": "FeatureCollection", "features": features}


if __name__ == "__main__":
    args = sys.argv[1:]
    if args[:1] == ["--export"]:
        Path(args[1]).write_text(json.dumps(exporter(), ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{len(exporter()['features'])} zones et repères → {args[1]}")
    else:
        lieu = args[args.index("--lieu") + 1] if "--lieu" in args else None
        noms = lire_noms(args[args.index("--noms") + 1] if "--noms" in args else NOMS)
        faites, a_rattacher = importer(lire(args[0]), lieu=lieu, noms=noms, fichier=Path(args[0]).name)
        print(f"{len(faites)} lieu(x) mis à jour : " + ", ".join(faites))
        if a_rattacher:
            print(f"{len(a_rattacher)} tracé(s) à rattacher dans l'admin (sans nom ou lieu inconnu) : "
                  + ", ".join(t["nom"] or "sans nom" for t in a_rattacher))
