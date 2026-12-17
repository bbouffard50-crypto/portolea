"""Sites de référence de chaque lieu (D106) : où vérifier qu'une fiche est toujours juste.

Usage : python3 etl/sources_reference.py [--osm] [--verifier]
  Inventaire sans LLM, à partir de ce qui est déjà connu :
    - réservations et documents officiels des ports (data/review/reservations-ports.csv, documents-ports.csv) ;
    - OpenStreetMap en cache (data/raw/osm) : marina, centre de plongée ou aire protégée avec un site, près du lieu ;
    - Wikidata (CC0, une requête) : ports, parcs et aires protégées, communes et municipalités, îles, avec leur site officiel ;
    - sites cités par les agents de collecte (attributs-ia, attributs-ports-ia), sans les agrégateurs ni les concurrents :
      un domaine cité pour deux îles ou plus est un agrégateur ; les formalités (douane, clearance) remontent au pays ; un article daté d'avant 2024 est écarté.
  Ajoute les adresses trouvées par les agents de recherche (data/review/sources-reference-recherche.csv).
  Trois niveaux : lieu, île (zone) et pays ; une fiche hérite des sources de son île et de son pays.
  Écrit data/review/sources-reference.csv et affiche la couverture par type de lieu et par pays.
  --osm : interroge Overpass autour de chaque fiche (marina ou port avec un site à 1 km, office de tourisme à 10 km),
    une requête par case de 1°, réponses en cache dans data/raw/osm/sources-reference/.
  --verifier : ouvre chaque adresse (curl, 8 à la fois) et note le code HTTP et si la page cite le lieu.
"""
import csv
import json
import math
import re
import subprocess
import sys
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "site"))

SORTIE = RACINE / "data/review/sources-reference.csv"
WIKIDATA = RACINE / "data/raw/wikidata/sites-officiels.csv"
RECHERCHE = RACINE / "data/review/sources-reference-recherche.csv"  # trouvées par les agents de recherche, zone par zone
COLONNES = ["niveau", "cle", "nom", "genre", "url", "origine", "statut", "code", "cite_le_lieu", "vu_le"]
AGENT = "PortoleaBot/0.1 (guide nautique ; inventaire des sites officiels)"
SPARQL = """SELECT ?item ?label ?site ?coord ?classe WHERE {
  VALUES ?classe { wd:Q23442 wd:Q484170 wd:Q15284 wd:Q473972 wd:Q46169 wd:Q721207 wd:Q44782 wd:Q2252262 }
  SERVICE wikibase:box { ?item wdt:P625 ?coord .
    bd:serviceParam wikibase:cornerSouthWest "Point(%s %s)"^^geo:wktLiteral .
    bd:serviceParam wikibase:cornerNorthEast "Point(%s %s)"^^geo:wktLiteral . }
  ?item wdt:P31/wdt:P279? ?classe .
  ?item wdt:P856 ?site .
  OPTIONAL { ?item rdfs:label ?label FILTER(lang(?label) IN ("fr","en")) }
}"""
CLASSES = {"Q23442": "ile", "Q484170": "commune", "Q15284": "commune", "Q473972": "parc", "Q46169": "parc",
           "Q721207": "port", "Q44782": "port", "Q2252262": "port"}
# Distances (km) au-delà desquelles l'objet n'est plus celui du lieu.
PORT_KM, PLONGEE_KM, PARC_KM, COMMUNE_KM, TOURISME_KM = 1.0, 2.0, 10.0, 8.0, 10.0
CARAIBES = (-87, 8, -58, 30)  # emprise du premier cache Wikidata ; ailleurs, une requête par case de 10°
# Jamais une source de référence : concurrents, agrégateurs, réseaux sociaux, vidéos, encyclopédies, cartes.
EXCLUS = re.compile(r"(^|\.)(navily|noonsite|noforeignland|marinas|waterwayguide|yachtway|activecaptain|predictwind|"
                    r"cruisersforum|sailingeurope|tripadvisor|booking|airbnb|google|youtube|facebook|instagram|twitter|x|"
                    r"wikipedia|wikimedia|wikidata|wikivoyage|openstreetmap|openseamap|marinelink|marinetraffic|"
                    r"meteoconsult|windy|windguru|emodnet|dockwa|reddit|pinterest|linkedin)\.[a-z.]+$")
ADMINISTRATION = re.compile(r"(\.gov(\.[a-z]{2})?|\.gouv\.fr|\.gob\.[a-z]{2}|\.gov\.[a-z]{2})$", re.I)
DOUANE = re.compile(r"customs|douane|aduana|clearance|port-?of-?entry", re.I)  # formalités : valables pour tout le pays
ANCIEN = re.compile(r"/(19\d\d|20[01]\d|202[0-3])/")  # article daté d'avant 2024 : un récit, pas une référence
MOTS_VIDES = {"anse", "baie", "bay", "port", "marina", "harbour", "harbor", "cove", "point", "pointe", "island", "ile",
              "islet", "ilet", "cay", "cays", "the", "les", "des", "and", "yacht", "club", "beach", "plage", "mouillage",
              "village", "town", "north", "south", "east", "west", "grand", "grande", "petit", "petite", "saint", "sainte"}


def km(a, b, c, d):
    x = math.radians(d - b) * math.cos(math.radians((a + c) / 2))
    return 6371 * math.hypot(x, math.radians(c - a))


def normal(t):
    t = unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def domaine(url):
    return urlparse(url).netloc.lower().removeprefix("www.")


def mots_du_nom(nom):
    """Les mots qui désignent vraiment le lieu (« Anse à la Gourde » → gourde), pour vérifier qu'une page en parle."""
    return [m for m in normal(nom).split() if len(m) >= 4 and m not in MOTS_VIDES]


def wikidata(emprise, chemin=WIKIDATA):
    """Objets Wikidata avec un site officiel dans l'emprise [lon_min, lat_min, lon_max, lat_max] (cache CSV `chemin`)."""
    if not chemin.exists():
        chemin.parent.mkdir(parents=True, exist_ok=True)
        partiel = chemin.with_suffix(".partiel")
        r = subprocess.run(["curl", "-sS", "-f", "-m", "180", "--retry", "4", "--retry-all-errors", "--retry-delay", "20", "-G",
                            "https://query.wikidata.org/sparql", "--data-urlencode", "query=" + SPARQL % tuple(emprise),
                            "-H", "Accept: text/csv", "-A", AGENT, "-o", str(partiel)])
        texte = partiel.read_text(encoding="utf-8", errors="replace") if partiel.exists() else ""
        # Wikidata peut répondre 200 puis couper la réponse sur une trace Java : elle n'est alors pas gardée.
        if r.returncode or not texte.startswith("item,") or "Exception" in texte:
            print(f"Wikidata {chemin.name} : échec {r.returncode or 'réponse coupée'}", file=sys.stderr)
            partiel.unlink(missing_ok=True)
            return []
        partiel.rename(chemin)  # une réponse coupée ne devient jamais le cache
    objets = {}
    with open(chemin, newline="", encoding="utf-8") as f:
        for x in csv.DictReader(f):
            m = re.match(r"Point\(([-\d.]+) ([-\d.]+)\)", x["coord"] or "")
            genre = CLASSES.get(x["classe"].rsplit("/", 1)[-1])
            if not m or not genre or not x["site"].startswith("http"):
                continue
            o = objets.setdefault((x["item"], x["site"]), {"nom": x["label"], "url": x["site"], "genre": genre, "origine": "wikidata",
                                                           "lat": float(m.group(2)), "lon": float(m.group(1))})
            o["nom"] = o["nom"] or x["label"]
    return list(objets.values())


def osm():
    """Objets OSM en cache qui ont un site : marinas, centres de plongée, aires protégées."""
    out, vus = [], set()
    for f in sorted((RACINE / "data/raw/osm").glob("*.json")) + sorted((RACINE / "data/raw/osm/sources-reference").glob("*.json")):
        try:
            elements = json.loads(f.read_text(encoding="utf-8")).get("elements", [])
        except (ValueError, AttributeError):
            continue
        for e in elements:
            t = e.get("tags", {})
            url = t.get("website") or t.get("contact:website")
            genre = ("port" if t.get("leisure") in ("marina",) or t.get("seamark:type") in ("harbour", "small_craft_facility")
                     else "plongee" if t.get("amenity") == "dive_centre" or t.get("shop") == "scuba_diving"
                     else "parc" if t.get("boundary") == "protected_area" or t.get("leisure") == "nature_reserve"
                     else "tourisme" if t.get("tourism") == "information" and t.get("information") == "office" else None)
            la, lo = e.get("lat") or (e.get("center") or {}).get("lat"), e.get("lon") or (e.get("center") or {}).get("lon")
            if not genre or not url or la is None or (e.get("type"), e.get("id")) in vus:
                continue
            vus.add((e.get("type"), e.get("id")))
            out.append({"nom": t.get("name", ""), "url": url if url.startswith("http") else "https://" + url,
                        "genre": genre, "lat": la, "lon": lo, "origine": "osm"})
    return out


def emprises(lieux):
    """[(emprise, cache)] : les Caraïbes dans le premier cache, ailleurs une case de 10° (avec 1° de marge) par groupe de fiches."""
    dehors = {(math.floor(l["lon"] / 10) * 10, math.floor(l["lat"] / 10) * 10) for l in lieux
              if not (CARAIBES[0] <= l["lon"] <= CARAIBES[2] and CARAIBES[1] <= l["lat"] <= CARAIBES[3])}
    return [(list(CARAIBES), WIKIDATA)] + [([x - 1, y - 1, x + 11, y + 11], WIKIDATA.with_name(f"sites-officiels-{x}_{y}.csv"))
                                         for x, y in sorted(dehors)]


def cases_osm(lieux):
    """Cases de 1° qui contiennent une fiche : une requête Overpass légère par case (les miroirs refusent les requêtes « around »
    sur plusieurs lieux)."""
    return sorted({(math.floor(l["lat"]), math.floor(l["lon"])) for l in lieux})


def requete_osm(case):
    """Marinas et ports avec un site, offices de tourisme avec un site, dans la case (avec 0,1° de marge pour les 10 km)."""
    a, b = case
    return (f"[out:json][timeout:120][bbox:{a - 0.1},{b - 0.1},{a + 1.1},{b + 1.1}];(nwr[leisure=marina][website];"
            'nwr["seamark:type"~"^(harbour|small_craft_facility)$"][website];'
            "nwr[tourism=information][information=office][website];);out center tags;")


def osm_proches(lieux):
    """Télécharge (une fois) les objets OSM utiles autour des fiches ; une case en échec est retentée au passage suivant."""
    import georef_osm
    miroirs = ["https://maps.mail.ru/osm/tools/overpass/api/interpreter"]  # overpass-api.de refuse les robots (429, 17/12)
    for a, b in cases_osm(lieux):
        chemin = RACINE / f"data/raw/osm/sources-reference/{a}_{b}.json"
        try:
            georef_osm.overpass(requete_osm((a, b)), chemin, f"case {a},{b}", retries=3, endpoints=miroirs)
        except RuntimeError as e:
            print(e, file=sys.stderr)


def proches(lieu, objets, genre, rayon, seul=True):
    p = sorted(((km(lieu["lat"], lieu["lon"], o["lat"], o["lon"]), o["url"], o) for o in objets if o["genre"] == genre),
               key=lambda x: x[:2])  # deux cases Wikidata voisines rendent le même objet : jamais comparer les dict
    p = [x[2] for x in p if x[0] <= rayon]
    return p[:1] if seul else p


def inventaire(d, lieux, objets_osm, objets_wd, agents, reservations, documents, recherche=()):
    """Lignes de sources-reference.csv (sans les colonnes de vérification), une adresse par cle et par url."""
    lignes, deja = [], set()

    def ajoute(niveau, cle, nom, genre, url, origine, statut="a_verifier"):
        url = url.strip()
        if not url.startswith("http") or EXCLUS.search(domaine(url)) or (cle, url.rstrip("/")) in deja:
            return
        deja.add((cle, url.rstrip("/")))
        lignes.append({"niveau": niveau, "cle": cle, "nom": nom, "genre": genre, "url": url, "origine": origine, "statut": statut})

    # Un domaine cité pour plusieurs îles est un agrégateur ; un site d'administration remonte au pays.
    iles_par_domaine, par_lieu = {}, {}
    for x in agents:
        par_lieu.setdefault(x["lieu"], []).append(x)
        if x["lieu"] in d["lieux_par_cle"]:
            iles_par_domaine.setdefault(domaine(x["url"]), set()).add(d["lieux_par_cle"][x["lieu"]]["zone_key"])
    for lieu in lieux:
        cle, nom, z = lieu["ext_key"], lieu["nom"], lieu["zone_key"]
        for x in reservations.get(cle, []):
            ajoute("lieu", cle, nom, "port", x, "reservations-ports", "verifie")
        for x in documents.get(cle, []):
            ajoute("lieu", cle, nom, "document", x, "documents-ports", "verifie")
        if lieu["type"] == "port_marina":
            for o in proches(lieu, objets_osm, "port", PORT_KM) + proches(lieu, objets_wd, "port", PORT_KM):
                ajoute("lieu", cle, nom, "port", o["url"], o["origine"])
        for o in proches(lieu, objets_osm, "plongee", PLONGEE_KM, seul=False)[:3]:
            ajoute("lieu", cle, nom, "plongee", o["url"], "osm")
        for o in proches(lieu, objets_osm + objets_wd, "parc", PARC_KM, seul=False)[:3]:
            ajoute("lieu", cle, nom, "parc", o["url"], o["origine"])
        for o in proches(lieu, objets_osm, "tourisme", TOURISME_KM):
            ajoute("lieu", cle, nom, "tourisme", o["url"], "osm")
        for o in proches(lieu, objets_wd, "commune", COMMUNE_KM):
            ajoute("lieu", cle, nom, "commune", o["url"], "wikidata")
        for x in par_lieu.get(cle, ()):
            dom = domaine(x["url"])
            if ANCIEN.search(x["url"]):
                continue
            if DOUANE.search(x["url"]):
                pays = d["par_cle"][z]["pays"]
                ajoute("pays", pays, d["par_cle"][pays]["nom"], "douane", x["url"], "agents")
            elif ADMINISTRATION.search(dom):
                ajoute("lieu", cle, nom, "administration", x["url"], "agents")
            elif len(iles_par_domaine.get(dom, ())) == 1:
                ajoute("lieu", cle, nom, "web", x["url"], "agents")
    # Recherche par agents (lieu, île ou pays) : la clé doit exister, l'adresse passe les mêmes exclusions.
    for x in recherche:
        connue = x["cle"] in (d["lieux_par_cle"] if x["niveau"] == "lieu" else d["par_cle"])
        if connue and x["niveau"] in ("lieu", "ile", "pays"):
            ajoute(x["niveau"], x["cle"], x["nom"], x["genre"], x["url"], "recherche")
    # Îles : l'objet Wikidata « île » qui porte le nom de la zone, à moins de 60 km d'un de ses lieux.
    for z in d["par_cle"].values():
        if z["niveau"] != "ile":
            continue
        siens = [l for l in lieux if l["zone_key"] == z["ext_key"]]
        for o in objets_wd:
            if o["genre"] == "ile" and normal(o["nom"]) == normal(z["nom"]) and any(
                    km(l["lat"], l["lon"], o["lat"], o["lon"]) <= 60 for l in siens):
                ajoute("ile", z["ext_key"], z["nom"], "ile", o["url"], "wikidata")
    return lignes


def couverture(d, lieux, lignes):
    """{type : [fiches, avec une source propre, avec au moins une source héritée ou propre]} et le même par pays."""
    vivantes = [x for x in lignes if x.get("statut") not in ("mort", "ecarte")]
    propres = {x["cle"] for x in vivantes if x["niveau"] == "lieu"}
    zones = {x["cle"] for x in vivantes if x["niveau"] in ("ile", "pays")}
    parents = {}
    for z in d["par_cle"].values():  # une région ou un archipel couvre les îles qu'il contient
        parents[z["ext_key"]] = z.get("parent")
    par_type, par_pays = {}, {}
    for l in lieux:
        pays = d["par_cle"][l["zone_key"]]["pays"]
        chaine, z = set(), l["zone_key"]
        while z:
            chaine.add(z)
            z = parents.get(z)
        herite = l["ext_key"] in propres or bool(chaine & zones) or pays in zones
        for cle, table in ((l["type"], par_type), (pays, par_pays)):
            c = table.setdefault(cle, [0, 0, 0])
            c[0] += 1
            c[1] += l["ext_key"] in propres
            c[2] += herite
    return par_type, par_pays


def verifier_une(ligne):
    """(code HTTP, la page cite-t-elle le lieu ?) ; 0 si le site ne répond pas."""
    r = subprocess.run(["curl", "-sSL", "-m", "25", "--max-filesize", "3000000", "-A", AGENT, "-o", "-",
                        "-w", "\n%{http_code}", ligne["url"]], capture_output=True)
    corps, _, code = r.stdout.rpartition(b"\n")
    code = int(code or 0) if code.strip().isdigit() else 0
    mots = mots_du_nom(ligne["nom"])
    texte = normal(corps[:3000000].decode("utf-8", "ignore"))
    return code, ("" if not mots or ligne["niveau"] != "lieu" else "oui" if any(m in texte for m in mots) else "non")


def statut(x):
    """verifie (fichier relu ou réservation), valide / ecarte (décision humaine), mort, bloque (refuse les robots : à
    surveiller autrement), a_verifier (la page d'un lieu ne le cite pas), actif ; sans vérification : a_verifier."""
    if x["statut"] in ("valide", "ecarte"):
        return x["statut"]
    code = int(x.get("code") or 0)
    if not x.get("vu_le"):
        return x["statut"]
    if code in (0, 404, 410) or code >= 500:
        return "mort"
    if code >= 400:
        return "bloque"
    if x["statut"] == "verifie":
        return "verifie"
    return "a_verifier" if x.get("cite_le_lieu") == "non" and x["genre"] in ("port", "plongee", "web") else "actif"


def lire_csv(chemin):
    if not Path(chemin).exists():
        return []
    with open(chemin, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main():
    import donnees
    import fiche_auto
    d = donnees.charger()
    lieux = list(fiche_auto.escales(d, set()))
    if "--osm" in sys.argv:
        sys.path.insert(0, str(RACINE / "etl"))
        osm_proches(lieux)
    reservations, documents = {}, {}
    for x in lire_csv(RACINE / "data/review/reservations-ports.csv"):
        if x["via"] == "site" and x["url"]:
            reservations.setdefault(x["lieu"], []).append(x["url"])
    for x in lire_csv(RACINE / "data/review/documents-ports.csv"):
        documents.setdefault(x["lieu"], []).append(x["url"])
    agents = [x for f in ("attributs-ia.csv", "attributs-ports-ia.csv")
              for x in lire_csv(RACINE / "data/review" / f) if x.get("url", "").startswith("http")]
    recherche = lire_csv(RECHERCHE)
    objets_wd = [o for e, chemin in emprises(lieux) for o in wikidata(e, chemin)]
    lignes = inventaire(d, lieux, osm(), objets_wd, agents, reservations, documents, recherche)

    anciennes = {(x["cle"], x["url"]): x for x in lire_csv(SORTIE)}
    for x in lignes:  # une vérification passée reste tant que l'adresse est la même
        a = anciennes.get((x["cle"], x["url"]), {})
        x.update({k: a.get(k, "") for k in ("code", "cite_le_lieu", "vu_le")})
        if a.get("statut") in ("valide", "ecarte"):  # décision humaine
            x["statut"] = a["statut"]
    if "--verifier" in sys.argv:
        a_voir = [x for x in lignes if not x["vu_le"]]
        with ThreadPoolExecutor(8) as pool:
            for x, (code, cite) in zip(a_voir, pool.map(verifier_une, a_voir)):
                x.update({"code": code, "cite_le_lieu": cite, "vu_le": date.today().isoformat()})
        print(f"{len(a_voir)} adresses ouvertes")
    for x in lignes:
        x["statut"] = statut(x)
    lignes.sort(key=lambda x: (x["niveau"] != "pays", x["niveau"] != "ile", x["cle"], x["genre"], x["url"]))
    with open(SORTIE, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLONNES)
        w.writeheader()
        w.writerows(lignes)

    par_type, par_pays = couverture(d, lieux, lignes)
    genres = {}
    for x in lignes:
        genres[x["genre"]] = genres.get(x["genre"], 0) + 1
    print(f"{len(lignes)} adresses dans {SORTIE.relative_to(RACINE)} : {genres}")
    print("Couverture (fiches, avec une source propre, avec au moins une source en comptant l'île et le pays) :")
    for t, c in sorted(par_type.items()):
        print(f"  {t:12} {c}")
    print("  par pays : " + ", ".join(f"{p} {c[1]}/{c[0]}" for p, c in sorted(par_pays.items())))


if __name__ == "__main__":
    main()
