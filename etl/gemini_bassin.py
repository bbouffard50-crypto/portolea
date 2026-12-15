"""Lieux d'un nouveau bassin tirés des fichiers Gemini du fondateur (format docs/structure-iles-ports-mouillages.json), D109.

Usage : python3 etl/gemini_bassin.py georef-corse-cote-azur.csv osm.json fichier.json[:zone] …
  Écrit data/raw/<dossier du bassin>/<sortie> au format des georef-*.csv, que l'import lit. Chaque lieu est rapproché de
  l'objet OpenStreetMap de même nature (réponse Overpass `osm.json` : marinas, ports, mouillages, baies, plages) à moins de
  PROCHE m qui porte un mot de son nom (un port peut aussi tomber sur une marina sans nom) : la position est alors « vérifiée »
  (statut auto) ; sinon elle reste celle de Gemini, « à vérifier » (approx), avec l'objet le plus proche en commentaire.
  La position gardée est toujours celle du fichier : le centre d'une baie OSM n'est pas un meilleur repère.
  `:zone` : ne garder que la zone de ce nom dans un fichier qui en a plusieurs (« Côte d'Azur & Provence »).
Les faits des fiches (abri, fond, services, VHF…), réponses d'IA sans source, vont avec `--faits` dans la file des
propositions de l'agent (attributs-ia.csv, attributs-ports-ia.csv), source « gemini », relu vide : affichés « à confirmer »
(décision du fondateur, 15/12/2026) et jamais acceptés d'office (accepter_tout, accepter_ports). Chaque valeur passe par
completer_ia.verifier (référentiel) ; relancer remplace les lignes « gemini » de ces lieux, sans toucher aux autres.
Les textes (texte_mouillage, texte_terre) ne sont pas repris.
"""
import csv
import json
import math
import re
import sys
import unicodedata
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bassin  # noqa: E402

PROCHE = 300  # m
COLONNES = ["guide", "section", "escale", "pays", "region", "archipel", "ile", "statut", "type", "osm_nom", "osm_nature", "osm_id",
            "lat", "lon", "autres_candidats"]
# Île ou archipel nommés entre parenthèses dans le nom d'un lieu : (archipel, île)
ILES = {"Porquerolles": ("Îles d’Hyères", "Porquerolles"), "Port-Cros": ("Îles d’Hyères", "Port-Cros"), "Lérins": ("Îles de Lérins", "")}
REGIONS = {"Côte d'Azur & Provence": "Provence-Alpes-Côte d’Azur"}
# Nom de zone Gemini -> « guide » des lieux : il entre dans leur clé (ext_key), qui ne doit pas changer avec le nom du fichier.
GUIDES = {"Corse": "corse", "Côte d'Azur & Provence": "provence-cote-d-azur"}  # nom de zone Gemini -> région (nom officiel, Wikidata)
NATURES = {"port_marina": ("leisure=marina", "harbour", "seamark:type=harbour"),
           "mouillage": ("seamark:type=anchorage", "seamark:type=mooring", "natural=bay", "natural=beach")}


def distance(a, b, c, d):
    p1, p2 = math.radians(a), math.radians(c)
    h = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(d - b) / 2) ** 2
    return 2 * 6371000 * math.asin(math.sqrt(h))


def nature(tags):
    """La nature OSM d'un objet, telle que les georef-*.csv l'écrivent (« leisure=marina »)."""
    for cle in ("leisure", "seamark:type", "natural"):
        if cle in tags:
            return f"{cle}={tags[cle]}"
    return f"harbour={tags['harbour']}" if "harbour" in tags else ""


def objets_osm(reponse):
    res = []
    for el in reponse["elements"]:
        c = el.get("center") or el
        if "lat" in c:
            tags = el.get("tags", {})
            res.append({"id": f"{el['type'][0]}{el['id']}", "nom": tags.get("name", ""), "nature": nature(tags), "lat": c["lat"], "lon": c["lon"]})
    return res


GENERIQUES = {"port", "ports", "plaisance", "plage", "anse", "baie", "cala", "golfe", "rade", "de", "du", "des", "la", "le", "les", "l",
              "d", "di", "vieux", "marina", "ile", "iles", "et", "en", "sur", "mer", "base", "nautique", "peche"}


def mots(nom):
    t = unicodedata.normalize("NFKD", nom).encode("ascii", "ignore").decode().lower()
    return {m for m in re.split(r"[^a-z0-9]+", t) if len(m) > 2 and m not in GENERIQUES}


def rapprocher(lieu, objets):
    """(objet OSM, distance en m, vérifié) : l'objet de même nature à moins de PROCHE m qui partage un mot du nom (pour un
    port, une marina ou un port sans nom propre convient aussi) ; à défaut, le plus proche, non vérifié. (None, None, False) sans objet."""
    voulues = NATURES[lieu["type"]]
    proches = sorted(((distance(lieu["lat"], lieu["lon"], o["lat"], o["lon"]), o) for o in objets if o["nature"].startswith(voulues)),
                     key=lambda x: x[0])
    if not proches:
        return None, None, False
    noms = mots(lieu["nom"])
    for d, o in proches:
        if d > PROCHE:
            break
        if noms & mots(o["nom"]) or (lieu["type"] == "port_marina" and not mots(o["nom"])):  # « Vieux Port », « Port de plaisance »
            return o, d, True
    d, o = proches[0]
    return o, d, False


def zone_du_lieu(nom, zone):
    """(région, archipel, île, nom nettoyé) : la Corse est une île ; ailleurs la région, et l'île citée entre parenthèses."""
    if zone["nom"] == "Corse":
        return "", "", "Corse", nom
    region, archipel, ile = REGIONS.get(zone["nom"], zone["nom"]), "", ""
    m = re.search(r"\s*\((?:Île de |Îles de |Îles )?([^)]+)\)$", nom)
    if m and any(k in m.group(1) for k in ILES):
        archipel, ile = next(v for k, v in ILES.items() if k in m.group(1))
        nom = nom[:m.start()]
    return region, archipel, ile, nom


def lignes(fichier, filtre, objets):
    j = json.loads(Path(fichier).read_text(encoding="utf-8"))
    paquets = [(j["zone"], j["places"])] if "places" in j else [(z["zone"], z["places"]) for z in j["zones"]]
    for zone, lieux in paquets:
        if filtre and zone["nom"] != filtre:
            continue
        for x in lieux:
            region, archipel, ile, nom = zone_du_lieu(x["nom"], zone)
            lieu = {"type": x["type"], "lat": float(x["lat"]), "lon": float(x["lon"]), "nom": f'{x["nom"]} {x.get("autres_noms") or ""}'}
            o, d, verifie = rapprocher(lieu, objets)
            yield {"guide": GUIDES.get(zone["nom"], zone["nom"]), "section": zone["nom"], "escale": nom.strip(), "pays": zone["pays"], "region": region,
                   "archipel": archipel, "ile": ile, "statut": "auto" if verifie else "a_verifier", "type": x["type"],
                   "osm_nom": o["nom"] if o else "", "osm_nature": o["nature"] if o and verifie else "", "osm_id": o["id"] if o and verifie else "",
                   "lat": f"{lieu['lat']:.4f}", "lon": f"{lieu['lon']:.4f}",
                   "autres_candidats": "" if verifie or not o else f"plus proche objet OSM à {d:.0f} m : {o['nom'] or 'sans nom'} ({o['nature']})"}


SOURCE = "gemini"
CYCLONES = {"abri_cyclonique", "politique_cyclone"}  # pas de cyclones en Méditerranée : « non » partout ferait dire « déconseillé en saison cyclonique »
JUSTIFICATION = "Fichier Gemini du fondateur (décembre 2026), sans source citée."


def propositions(x):
    """[{champ, valeur}] d'un lieu Gemini : listes jointes par « ; », champs vides écartés."""
    o = []
    for champ, v in x.items():
        if isinstance(v, list):
            v = ";".join(str(i) for i in v)
        if v not in (None, "") and champ not in ("nom", "type", "ile", "lat", "lon", "coord_status", "autres_noms") and champ not in CYCLONES:
            o.append({"champ": champ, "valeur": str(v), "confiance": "moyenne", "source": SOURCE, "justification": JUSTIFICATION})
    return o


def faits(fichiers, jeu, date):
    """{genre : [lignes du CSV de l'agent]} des lieux des fichiers, valeurs vérifiées contre le référentiel ; (lignes, écartées)."""
    import completer_ia as ci
    res, ecartees = {"mouillage": [], "port": []}, 0
    for f in fichiers:
        chemin, _, filtre = f.partition(":")
        j = json.loads(Path(chemin).read_text(encoding="utf-8"))
        paquets = [(j["zone"], j["places"])] if "places" in j else [(z["zone"], z["places"]) for z in j["zones"]]
        for zone, lieux in paquets:
            if filtre and zone["nom"] != filtre:
                continue
            for x in lieux:
                genre = "port" if x["type"] == "port_marina" else "mouillage"
                cibles = ci.CIBLES_PORT if genre == "port" else ci.CIBLES
                props = propositions(x)
                bonnes = ci.verifier(props, cibles, cibles=cibles, sources=(SOURCE,))
                ecartees += len(props) - len(bonnes)
                cle = f'{jeu}/{GUIDES.get(zone["nom"], zone["nom"])}/{zone_du_lieu(x["nom"], zone)[3].strip()}'
                res[genre] += [dict(b, lieu=cle, date=date, relu="") for b in bonnes]
    return res, ecartees


def ecrire_faits(res):
    """Remplace dans les CSV de l'agent les lignes « gemini » des lieux de `res` ; les autres lignes restent telles quelles."""
    import completer_ia as ci
    for genre, chemin in (("mouillage", ci.SORTIE), ("port", ci.SORTIE_PORT)):
        lieux = {l["lieu"] for l in res[genre]}
        gardees = [l for l in ci.lire(chemin) if not (l.get("source") == SOURCE and l["lieu"] in lieux)]
        ci.ecrire(gardees + res[genre], chemin)


def main(argv):
    if argv[0] == "--faits":
        import datetime
        b = bassin.charger("mediterranee")
        res, ecartees = faits(argv[1:], b["sources"]["jeu_guides"], datetime.date.today().isoformat())
        ecrire_faits(res)
        print(f"{len(res['mouillage'])} faits de mouillage, {len(res['port'])} faits de port ; {ecartees} valeurs hors référentiel écartées")
        return
    sortie, osm, *fichiers = argv
    b = bassin.charger("mediterranee")
    objets = objets_osm(json.loads(Path(osm).read_text(encoding="utf-8")))
    res = []
    for f in fichiers:
        chemin, _, filtre = f.partition(":")
        res += lignes(chemin, filtre, objets)
    chemin = RACINE / b["sources"]["dossier"] / sortie
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with chemin.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, COLONNES)
        w.writeheader()
        w.writerows(res)
    n = sum(r["statut"] == "auto" for r in res)
    print(f"{len(res)} lieux, {n} vérifiés à moins de {PROCHE} m d'un objet OSM, {len(res) - n} à vérifier -> {chemin.relative_to(RACINE)}")


if __name__ == "__main__":
    main(sys.argv[1:])
