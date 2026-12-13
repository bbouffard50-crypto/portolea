"""Compléter les fiches de mouillage avec des faits tirés de sources ouvertes (D024) : data/review/attributs-web.csv.

Usage : python3 etl/completer_web.py            Martinique (MQ)
        python3 etl/completer_web.py GP VC GD   d'autres pays (codes ISO des zones)
        python3 etl/completer_web.py --sans-reseau   relit seulement les caches

Pour chaque mouillage placé du ou des pays demandés :
  - OpenStreetMap / OpenSeaMap (Overpass, ODbL) autour du repère : zone de mouillage et bouées cartographiées, zones
    réglementées (interdiction de mouiller), nature du fond (seabed_area), point d'eau, station-service, club de plongée,
    chantier ou cale, commerces et restaurants, plages, points de vue, sites historiques ;
  - Wikidata (SPARQL, CC0) : les lieux à voir dans un rayon de 2,5 km qui ont un article sur Wikipédia en français ;
  - EMODnet Bathymetry (REST, CC BY 4.0) : la profondeur au repère (maille d'environ 115 m), seulement quand les guides
    n'en donnent aucune et qu'elle reste une profondeur de mouillage (≤ 25 m au moins profond).
Faits seulement : noms, catégories, nombres, distances ; jamais un texte ni une photo. Aucun guide concurrent n'est lu.
Chaque fait porte sa source, son URL et sa date ; la fiche l'affiche « à confirmer » tant que le fondateur ne l'a pas
relu (localhost:8004). Les champs de critères (amarrage, fond…) ne sont écrits que là où les guides ne disent rien :
site/attributs_mouillage.attributs ne laisse de toute façon le web que combler les trous.
Les réponses brutes sont mises en cache dans data/raw/web/ ; le script est idempotent (il remplace ses lignes par lieu).
"""
import csv
import json
import math
import re
import subprocess
import sys
import tempfile
import time
import urllib.parse
from collections import Counter
from datetime import date
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "site"))
import attributs_mouillage as am  # noqa: E402
import donnees  # noqa: E402
import fiche_auto  # noqa: E402

CACHE = RACINE / "data/raw/web"
SORTIE = am.WEB
COLONNES = ["lieu", "champ", "valeur", "source", "url", "date", "relu"]
AGENT = "portolea-etl/0.1"  # sans parenthèses : le miroir français d'Overpass les refuse (403)
OVERPASS = ["https://overpass.openstreetmap.fr/api/interpreter",  # couvre les Antilles françaises, peu chargé (bassin antilles)
            "https://overpass-api.de/api/interpreter", "https://overpass.private.coffee/api/interpreter"]
WIKIDATA = "https://query.wikidata.org/sparql"
EMODNET = "https://rest.emodnet-bathymetry.eu/depth_sample"
PAUSE = 1.5  # secondes entre deux appels à un même service

SRC_OSM = ("OpenStreetMap", "https://www.openstreetmap.org/copyright")
SRC_WD = ("Wikidata", "https://www.wikidata.org/")
SRC_EMODNET = ("EMODnet Bathymetry", "https://emodnet.ec.europa.eu/en/bathymetry")

REQUETE = """[out:json][timeout:60];
(
  nwr["seamark:type"~"^(anchorage|mooring|anchor_berth|restricted_area|seabed_area|small_craft_facility|harbour)$"](around:800,{lat},{lon});
  nwr["amenity"~"^(restaurant|fast_food|cafe|bar|pub|fuel|drinking_water|water_point|pharmacy|bank|atm|dive_centre|marketplace)$"](around:1200,{lat},{lon});
  nwr["shop"~"^(supermarket|convenience|general|greengrocer|bakery|boat|chandler|laundry)$"](around:1200,{lat},{lon});
  nwr["leisure"~"^(marina|slipway)$"](around:1200,{lat},{lon});
  nwr["waterway"="boatyard"](around:1200,{lat},{lon});
  nwr["natural"="beach"](around:800,{lat},{lon});
  nwr["tourism"~"^(viewpoint|attraction|museum)$"](around:1500,{lat},{lon});
  nwr["historic"](around:1500,{lat},{lon});
);
out tags center;"""

SPARQL = """SELECT ?item ?itemLabel ?typeLabel ?dist ?article WHERE {{
  SERVICE wikibase:around {{ ?item wdt:P625 ?loc . bd:serviceParam wikibase:center "Point({lon} {lat})"^^geo:wktLiteral .
    bd:serviceParam wikibase:radius "2.5" . bd:serviceParam wikibase:distance ?dist . }}
  ?article schema:about ?item ; schema:isPartOf <https://fr.wikipedia.org/> .
  OPTIONAL {{ ?item wdt:P31 ?type . }}
  SERVICE wikibase:label {{ bd:serviceParam wikibase:language "fr,en". }}
}} ORDER BY ?dist LIMIT 60"""

# Types Wikidata (libellé français) qui font un lieu à voir ; le reste (rues, écoles, communes) est écarté.
A_VOIR = re.compile(r"anse|baie|plage|pointe|cap\b|îlet|île|morne|montagne|volcan|cascade|rivière|église|chapelle|cathédrale|fort\b|"
                    r"fortification|batterie|phare|musée|distillerie|habitation|plantation|monument|mémorial|site archéologique|"
                    r"aire protégée|réserve naturelle|parc|jardin|mangrove|récif|épave|zoo|marché", re.I)
PAS_A_VOIR = re.compile(r"commune|canton|arrondissement|quartier|rue|allée|impasse|avenue|ruelle|école|collège|lycée|EHPAD|"
                        r"installation sportive|cinéma|entreprise|station|gare|aéroport", re.I)

# Fond marin OpenSeaMap → clés du CSV (am.FONDS).
SURFACES = {"sand": "sable", "mud": "vase", "clay": "vase", "rock": "roche", "stones": "roche", "boulders": "roche",
            "coral": "corail", "weed": "herbier", "seaweed": "herbier", "gravel": "gravier", "shells": "sable", "shingle": "gravier"}
RESTRICTIONS = re.compile(r"no_anchoring|restricted_anchoring|anchoring_prohibited|no_entry|entry_prohibited", re.I)

# Commerces et restauration : (test sur les tags, libellé). Les noms (≤ 3) suivent le nombre.
TERRE = [
    (lambda t: t.get("amenity") in ("restaurant", "fast_food"), "Restaurants et snacks"),
    (lambda t: t.get("amenity") in ("bar", "pub", "cafe"), "Bars et cafés"),
    (lambda t: t.get("shop") in ("supermarket", "convenience", "general", "greengrocer") or t.get("amenity") == "marketplace", "Supérette, épicerie ou marché"),
    (lambda t: t.get("shop") == "bakery", "Boulangerie"),
    (lambda t: t.get("amenity") == "pharmacy", "Pharmacie"),
    (lambda t: t.get("amenity") in ("bank", "atm"), "Distributeur ou banque"),
    (lambda t: t.get("shop") == "laundry", "Laverie"),
    (lambda t: t.get("natural") == "beach", "Plage"),
]
SERVICES = [
    (lambda t: t.get("amenity") in ("drinking_water", "water_point"), "Eau potable à terre (point d’eau cartographié)"),
    (lambda t: t.get("amenity") == "fuel", "Station-service à terre, pas de pompe à flot connue"),
    (lambda t: t.get("amenity") == "dive_centre", "Club de plongée"),
    (lambda t: t.get("leisure") == "marina", "Marina"),
    (lambda t: t.get("leisure") == "slipway" or t.get("waterway") == "boatyard", "Cale ou chantier"),
    (lambda t: t.get("shop") in ("boat", "chandler"), "Accastillage"),
]
ACTIVITES_OSM = [  # clés du catalogue de l'admin (etl/corrections.py)
    ("plongee", lambda t: t.get("amenity") == "dive_centre" or t.get("shop") == "scuba_diving"),
    ("visite", lambda t: t.get("tourism") == "museum" or ("historic" in t and t["historic"] != "yes")),
    ("randonnee", lambda t: t.get("route") == "hiking" or t.get("tourism") == "viewpoint"),
]
VOIR_OSM = [
    (lambda t: t.get("tourism") == "viewpoint", "Point de vue"),
    (lambda t: t.get("tourism") == "museum", "Musée"),
    (lambda t: t.get("tourism") == "attraction", "Curiosité"),
    (lambda t: "historic" in t and t["historic"] not in ("yes",), "Site historique"),
]


def http(url, form=None, headers=None, pause=PAUSE):
    """GET, ou POST du formulaire `form` ({champ : texte}) ; par curl, comme etl/georef_osm.py : le Python des outils
    Apple refuse certains TLS, et le miroir français refuse (403) un corps encodé autrement que par curl lui-même."""
    cmd = ["curl", "-sS", "--fail", "-m", "45", "-A", AGENT] + [x for k, v in (headers or {}).items() for x in ("-H", f"{k}: {v}")]
    with tempfile.TemporaryDirectory() as tmp:
        for champ, texte in (form or {}).items():
            (Path(tmp) / champ).write_text(texte, encoding="utf-8")
            cmd += ["--data-urlencode", f"{champ}@{Path(tmp) / champ}"]
        texte = subprocess.run(cmd + [url], capture_output=True, check=True).stdout.decode("utf-8")
    time.sleep(pause)
    return texte


def cache(nom, charger, reseau):
    """La réponse brute d'un service, lue dans data/raw/web/ ou téléchargée (et gardée) ; None sans réseau ni cache."""
    chemin = CACHE / nom
    if chemin.exists():
        return json.loads(chemin.read_text(encoding="utf-8"))
    if not reseau:
        return None
    CACHE.mkdir(parents=True, exist_ok=True)
    for essai in range(3):
        try:
            res = charger()
            chemin.write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
            return res
        except Exception as err:  # noqa: BLE001 — un service saturé : on réessaie puis on passe
            print(f"    {nom} : {err} (essai {essai + 1})", file=sys.stderr)
            time.sleep(5 * (essai + 1))
    return None


def overpass(slug, lat, lon, reseau):
    def charger():
        q = REQUETE.format(lat=lat, lon=lon)
        for url in OVERPASS:
            try:
                return json.loads(http(url, form={"data": q}, pause=3))  # le miroir ralentit après une rafale
            except Exception as err:  # noqa: BLE001
                print(f"    {url} : {err}", file=sys.stderr)
        raise RuntimeError("Overpass indisponible")
    return cache(f"{slug}.overpass.json", charger, reseau)


def wikidata(slug, lat, lon, reseau):
    def charger():
        q = SPARQL.format(lat=lat, lon=lon)
        return json.loads(http(f"{WIKIDATA}?{urllib.parse.urlencode({'query': q})}", headers={"Accept": "application/sparql-results+json"}))
    return cache(f"{slug}.wikidata.json", charger, reseau)


def emodnet(slug, lat, lon, reseau):
    def charger():
        return json.loads(http(f"{EMODNET}?geom=POINT({lon}%20{lat})", pause=0.5))
    return cache(f"{slug}.emodnet.json", charger, reseau)


def distance_m(lat, lon, el):
    la, lo = (el["lat"], el["lon"]) if "lat" in el else (el["center"]["lat"], el["center"]["lon"])
    x = math.radians(lo - lon) * math.cos(math.radians(lat))
    return 6371000 * math.hypot(math.radians(la - lat), x)


def noms(elements, n=3):
    vus = [e["tags"]["name"] for e in elements if e.get("tags", {}).get("name")]
    return (" : " + ", ".join(dict.fromkeys(vus)) [:0]) if False else (" : " + ", ".join(list(dict.fromkeys(vus))[:n]) if vus else "")


def faits_osm(lieu, lat, lon, reponse, auto):
    """[(champ, valeur)] d'après les objets OpenStreetMap autour du repère."""
    if not reponse:
        return []
    els = [e for e in reponse.get("elements", []) if e.get("tags")]
    o = []
    marins = [e for e in els if e["tags"].get("seamark:type") and distance_m(lat, lon, e) <= 800]
    bouees = [e for e in marins if e["tags"]["seamark:type"] == "mooring" and e["tags"].get("seamark:mooring:category", "buoy") in ("buoy", "dolphin", "pile")]
    zones = [e for e in marins if e["tags"]["seamark:type"] == "anchorage"]
    if bouees and "amarrage" not in auto:
        o.append(("amarrage", "bouee?"))
    if bouees:
        o.append(("services", f"{len(bouees)} bouée{'s' if len(bouees) > 1 else ''} de mouillage cartographiée{'s' if len(bouees) > 1 else ''}, gestionnaire et tarif à confirmer"))
    if zones and "amarrage" not in auto and not bouees:
        o.append(("amarrage", "ancre?"))
    if zones:
        cat = {e["tags"].get("seamark:anchorage:category", "") for e in zones} - {""}
        o.append(("services", "Zone de mouillage cartographiée sur OpenSeaMap" + (f" ({', '.join(sorted(cat))})" if cat else "")))
    restreint = [e for e in marins if e["tags"]["seamark:type"] == "restricted_area"
                 and RESTRICTIONS.search(e["tags"].get("seamark:restricted_area:restriction", ""))]
    if restreint and "reglemente" not in auto:
        o.append(("reglemente", "oui"))
    fonds = {SURFACES[s] for e in marins if e["tags"]["seamark:type"] == "seabed_area"
             for s in re.split(r"[;,]", e["tags"].get("seamark:seabed_area:surface", "")) if s in SURFACES}
    if fonds and "fond" not in auto:
        o.append(("fond", ";".join(f for f in am.FONDS if f in fonds)))
    if "plage" not in auto and any(e["tags"].get("natural") == "beach" and distance_m(lat, lon, e) <= 800 for e in els):
        o.append(("plage", "?"))  # une plage cartographiée tout près ; le débarquement en annexe reste à confirmer
    if "activites" not in auto:
        activites = [k for k, test in ACTIVITES_OSM if any(test(e["tags"]) for e in els)]
        if activites:
            o.append(("activites", ";".join(activites)))
    for groupe, champ in ((TERRE, "terre"), (SERVICES, "services"), (VOIR_OSM, "voir")):
        for test, libelle in groupe:
            trouves = [e for e in els if test(e["tags"])]
            if trouves:
                n = len(trouves)
                o.append((champ, f"{libelle}{f' ({n})' if n > 1 else ''}{noms(trouves)}"))
    return o


def faits_wikidata(reponse):
    o, vus = [], set()
    for b in (reponse or {}).get("results", {}).get("bindings", []):
        nom, genre = b["itemLabel"]["value"], b.get("typeLabel", {}).get("value", "")
        if nom in vus or re.fullmatch(r"Q\d+", nom) or PAS_A_VOIR.search(genre) or not A_VOIR.search(genre):
            continue
        vus.add(nom)
        km = float(b["dist"]["value"])
        o.append(("voir", f"{nom} ({genre.lower()}, {km:.1f} km)".replace(".", ",")))
    return o[:8]


def fait_emodnet(reponse, auto):
    if not reponse or "profondeur" in auto or reponse.get("max") is None or reponse.get("min") is None:
        return []
    moins, plus = -reponse["max"], -reponse["min"]  # EMODnet : négatif sous la mer
    if moins < 1 or moins > 25:
        return []  # terre, ou trop profond pour mouiller : ce n'est pas une profondeur de mouillage
    return [("profondeur", f"{round(moins)}–{round(plus)}")]


def mouillages(d, pays):
    for lieu in fiche_auto.escales(d, set()):
        if lieu["type"] == "mouillage" and d["par_cle"][lieu["zone_key"]]["pays"] in pays:
            yield lieu


def lire():
    if not SORTIE.exists():
        return []
    with SORTIE.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def ecrire(lignes):
    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    with SORTIE.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, COLONNES)
        w.writeheader()
        w.writerows(lignes)


def run(pays=("MQ",), reseau=True):
    d = donnees.charger()
    aujourdhui = date.today().isoformat()
    anciennes = lire()
    relus = {(r["lieu"], r["champ"], r["valeur"]): r["relu"] for r in anciennes}
    nouvelles, compte, rien = [], Counter(), []
    cibles = list(mouillages(d, set(pays)))
    for i, lieu in enumerate(cibles, 1):
        cle, lat, lon = lieu["ext_key"], lieu["lat"], lieu["lon"]
        slug = fiche_auto.nom_fiche(d, lieu)
        print(f"[{i}/{len(cibles)}] {slug}")
        auto = am.lecture_guides(fiche_auto.passages().get(cle))  # anciens champs : ceux qu'écrit cette collecte
        faits = [(c, v, *SRC_OSM) for c, v in faits_osm(lieu, lat, lon, overpass(slug, lat, lon, reseau), auto)]
        faits += [(c, v, *SRC_WD) for c, v in faits_wikidata(wikidata(slug, lat, lon, reseau))]
        faits += [(c, v, *SRC_EMODNET) for c, v in fait_emodnet(emodnet(slug, lat, lon, reseau), auto)]
        if not faits:
            rien.append(slug)
        for champ, valeur, source, url in faits:
            compte[champ] += 1
            nouvelles.append({"lieu": cle, "champ": champ, "valeur": valeur, "source": source, "url": url,
                              "date": aujourdhui, "relu": relus.get((cle, champ, valeur), "")})
    gardees = [r for r in anciennes if r["lieu"] not in {l["ext_key"] for l in cibles}]
    ecrire(gardees + nouvelles)
    print(f"\n{len(nouvelles)} faits pour {len(cibles)} mouillages → {SORTIE.relative_to(RACINE)}")
    for champ, n in compte.most_common():
        print(f"  {champ:12} {n}")
    if rien:
        print("Rien trouvé pour : " + ", ".join(rien))
    return nouvelles


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    run(tuple(args) or ("MQ",), reseau="--sans-reseau" not in sys.argv)
