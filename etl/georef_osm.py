"""Géoréférence les escales des guides Guadeloupe, Grenadines et Martinique avec OpenStreetMap.

Usage :
  python3 etl/georef_osm.py              # Guadeloupe et Grenadines → georef-guadeloupe-grenadines.csv
  python3 etl/georef_osm.py martinique   # Martinique → georef-martinique.csv (le premier CSV, relu à la main, reste intact)

1. Extrait les escales (1re colonne en gras des tableaux) des guides.
2. Télécharge via Overpass les objets OSM nommés utiles (ports, marinas, mouillages,
   baies, îles, plages, bourgs) ; réponse brute mise en cache dans data/raw/osm/.
3. Rapproche par nom, dans l'emprise de la section du guide, et écrit
   data/raw/caraibes/georef-guadeloupe-grenadines.csv à relire avant import.
Données OSM : ODbL, attribution « © OpenStreetMap contributors » sur la page Crédits.
"""
import csv
import json
import re
import sys
import subprocess
import time
import unicodedata
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GUIDES = ROOT / "data/raw/caraibes/guides"
CACHE = ROOT / "data/raw/osm"
OUT = ROOT / "data/raw/caraibes/georef-guadeloupe-grenadines.csv"
OUT_MQ = ROOT / "data/raw/caraibes/georef-martinique.csv"
USER_AGENT = "portolea-etl/0.1"
ENDPOINTS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
]

# Emprises (lat_min, lon_min, lat_max, lon_max) des téléchargements.
REGIONS = {
    "guadeloupe": (15.80, -61.85, 16.55, -60.95),
    "grenadines": (11.95, -61.85, 13.40, -61.05),
    "martinique": (14.38, -61.26, 14.90, -60.80),
}

GP_SAINTES = (15.83, -61.68, 15.91, -61.55)
# Section du guide -> (région, pays, archipel, île, emprise de recherche)
SECTIONS = {
    "Terre-de-Haut : où prendre une bouée": ("guadeloupe", "GP", "Les Saintes", "Terre-de-Haut", GP_SAINTES),
    "Terre-de-Bas et autres anses": ("guadeloupe", "GP", "Les Saintes", "Terre-de-Bas", GP_SAINTES),
    "Marinas et autres escales": ("guadeloupe", "GP", "", "Grande-Terre", (16.18, -61.56, 16.52, -61.17)),
    "Basse-Terre : de Deshaies à Trois-Rivières": ("guadeloupe", "GP", "", "Basse-Terre", (15.94, -61.82, 16.37, -61.55)),
    "Les onze zones de l’arrêté": ("guadeloupe", "GP", "", "", (16.20, -61.70, 16.45, -61.40)),
    "Haltes et ports autour du lagon": ("guadeloupe", "GP", "", "", (16.20, -61.70, 16.45, -61.40)),
    "Marie-Galante": ("guadeloupe", "GP", "", "Marie-Galante", (15.85, -61.36, 16.02, -61.17)),
    "La Désirade": ("guadeloupe", "GP", "", "La Désirade", (16.28, -61.13, 16.35, -60.99)),
    "Îlets de Petite-Terre : une seule escale réservée, dans le lagon":
        ("guadeloupe", "GP", "", "Petite-Terre", (16.15, -61.14, 16.19, -61.09)),
    "Bequia : Admiralty Bay et les autres côtes": ("grenadines", "VC", "Grenadines", "Bequia", (12.98, -61.30, 13.06, -61.18)),
    "Îles autour de Bequia et de Mustique": ("grenadines", "VC", "Grenadines", "", (12.70, -61.35, 13.10, -61.10)),
    "Mustique et Canouan": ("grenadines", "VC", "Grenadines", "", (12.66, -61.36, 12.90, -61.15)),
    "Mayreau": ("grenadines", "VC", "Grenadines", "Mayreau", (12.62, -61.41, 12.66, -61.37)),
    "Tobago Cays Marine Park": ("grenadines", "VC", "Tobago Cays", "", (12.61, -61.38, 12.65, -61.33)),
    "Union Island, Palm Island et Petit-Saint-Vincent": ("grenadines", "VC", "Grenadines", "", (12.52, -61.48, 12.62, -61.35)),
    "Tyrrel Bay : port d’entrée, mouillage et deux chantiers": ("grenadines", "GD", "Grenadines", "Carriacou", (12.42, -61.52, 12.55, -61.40)),
    "Carriacou : côte ouest, parc Sandy Island Oyster Bed et côte au vent": ("grenadines", "GD", "Grenadines", "Carriacou", (12.42, -61.52, 12.55, -61.40)),
    "Petite Martinique : juridiction grenadienne": ("grenadines", "GD", "Grenadines", "Petite Martinique", (12.51, -61.40, 12.55, -61.36)),
    "Îlots grenadiens et passage au nord de la Grenade": ("grenadines", "GD", "Grenadines", "", (12.15, -61.70, 12.55, -61.35)),
    "Bases de repli sur Saint-Vincent et la Grenade": ("grenadines", "", "", "", (11.98, -61.81, 13.40, -61.10)),
}
# Martinique : une seule île ; chaque section du guide devient une région du site (niveau « region »).
MQ_ILE = (14.38, -61.26, 14.90, -60.80)
SECTIONS.update({
    "Ports de plaisance, avitaillement et chantiers": ("martinique", "MQ", "", "", MQ_ILE),
    "Nord et côte Caraïbe": ("martinique", "MQ", "", "", (14.58, -61.26, 14.90, -61.05)),
    "Baie de Fort-de-France et Trois-Îlets": ("martinique", "MQ", "", "", (14.50, -61.12, 14.66, -60.98)),
    "Anses-d’Arlet et côte du Diamant": ("martinique", "MQ", "", "", (14.42, -61.12, 14.53, -60.98)),
    "Côte sud : Sainte-Luce, Le Marin et Sainte-Anne": ("martinique", "MQ", "", "", (14.38, -61.00, 14.52, -60.80)),
    "Côte Atlantique : du sud au nord": ("martinique", "MQ", "", "", (14.38, -61.05, 14.90, -60.80)),
})
REGION_MQ = {
    "Nord et côte Caraïbe": "Nord Caraïbe", "Baie de Fort-de-France et Trois-Îlets": "Baie de Fort-de-France",
    "Anses-d’Arlet et côte du Diamant": "Anses-d’Arlet et Diamant",
    "Côte sud : Sainte-Luce, Le Marin et Sainte-Anne": "Côte sud", "Côte Atlantique : du sud au nord": "Côte Atlantique",
}
# Les ports sont groupés dans une section à part : leur commune les range dans une région.
REGION_PORT_MQ = {"Le Marin": "Côte sud", "Rivière-Pilote": "Côte sud", "Fort-de-France": "Baie de Fort-de-France",
                  "Trois-Îlets": "Baie de Fort-de-France", "Le Lamentin": "Baie de Fort-de-France",
                  "Le Robert": "Côte Atlantique", "Le François": "Côte Atlantique"}
# Escale -> (objet OSM, statut) quand le rapprochement par nom tombe à côté : marinas et ports nommés autrement
# dans OSM, ou centre d'une commune au lieu de son port. Choisis parmi les objets OSM du secteur le 22/11/2026, à relire.
CORRECTIONS_MQ = {
    "Fort-de-France, Étang Z’Abricots": ("w931028819", "auto"),
    "Fort-de-France, centre de carénage des Tourelles / station CAP DCML": ("n5280631330", "auto"),
    "Trois-Îlets, marina de la Pointe du Bout": ("w929619776", "auto"),
    "Le Robert, marina Jennifer Évasion / Four à Chaux": ("w177892754", "auto"),
    "Le François, marina de Pointe Bateau": ("n4751071216", "auto"),
    "Grand’Rivière": ("w480605280", "auto"),
    "Case-Pilote": ("n6237956608", "auto"),
    "Bourg des Trois-Îlets": ("n534448406", "a_verifier"),
    "Anse du Bourg des Anses-d’Arlet": ("n3463638510", "auto"),
    "Petite Anse d’Arlet": ("n3463638514", "auto"),
    "Grande Anse des Salines": ("n3972086827", "auto"),
    "Petite Grenade / cul-de-sac de Petite Grenade": ("n3465989357", "auto"),
    "Îlets Oscar et Thierry / Baignoire de Joséphine": ("w42652945", "auto"),
    "Le Vauclin, port de pêche / Pointe Faula": ("w482498283", "auto"),
    "Sainte-Luce, bourg / Corps de Garde / Pointe Borgnèse": ("w483617672", "auto"),
    "Sainte-Anne, Pointe Marin / Les Boucaniers / bourg": ("n2838216291", "a_verifier"),
}
VC_STV = ("grenadines", "VC", "", "Saint-Vincent", (13.10, -61.30, 13.40, -61.10))
GD_GRENADE = ("grenadines", "GD", "", "Grenade", (11.98, -61.81, 12.25, -61.59))
# Escale -> zone, quand la section mélange plusieurs îles ou pays.
OVERRIDES = {
    "Blue Lagoon, Saint-Vincent": VC_STV,
    "Young Island / Fort Duvernette / Milligan Cay, Saint-Vincent": VC_STV,
    "Port Louis Marina, St George’s, Grenade": GD_GRENADE,
    "Prickly Bay et chantiers du sud de Grenade": GD_GRENADE,
}
ILE_PAR_PREFIXE = {"Mustique": "Mustique", "Canouan": "Canouan"}
# La section Petite-Terre ne décrit que la préparation : une seule escale, ajoutée ici.
# Escales décrites en texte, sans ligne de tableau : Petite-Terre (préparation seulement) et Tyrrel Bay (la baie elle-même).
EXTRA = [("guadeloupe-2-basse-terre-iles.md", "Îlets de Petite-Terre : une seule escale réservée, dans le lagon", "Îlets de Petite-Terre"),
         ("grenadines-2-carriacou-ilots.md", "Tyrrel Bay : port d’entrée, mouillage et deux chantiers", "Tyrrel Bay")]

# Rang par nature d'objet OSM : un port ou une baie vaut mieux qu'un bourg.
def osm_rank(tags):
    if tags.get("leisure") == "marina" or "harbour" in tags or tags.get("seamark:type") in ("harbour", "anchorage", "mooring"):
        return 3
    if tags.get("natural") == "bay" or tags.get("place") in ("island", "islet"):
        return 2
    return 1

OVERPASS_QUERY = """[out:json][timeout:120];
(
  nwr["name"]["leisure"="marina"]({b});
  nwr["name"]["harbour"]({b});
  nwr["name"]["seamark:type"~"^(harbour|anchorage|mooring)$"]({b});
  nwr["name"]["natural"~"^(bay|beach|cape)$"]({b});
  nwr["name"]["place"~"^(island|islet|town|village|hamlet|locality)$"]({b});
);
out center tags;"""

# Grandes îles : leur nom dans un libellé situe l'escale, son centroïde ne la place pas.
GRANDES_ILES = {"Basse-Terre", "Grande-Terre", "Marie-Galante", "La Désirade", "Terre-de-Haut", "Terre-de-Bas",
                "Bequia", "Mustique", "Canouan", "Mayreau", "Union Island", "Carriacou", "Petite Martinique",
                "Saint-Vincent", "Grenade", "Guadeloupe", "Martinique"}

GENERIQUES = {"anse", "baie", "bay", "port", "plage", "beach", "bourg", "village", "marina", "ilet", "island", "pointe", "grande anse", "petite anse"}


def norm(s):
    s = unicodedata.normalize("NFKD", s.replace("’", "'")).encode("ascii", "ignore").decode()
    s = re.sub(r"[’'`\-–/:,()&]", " ", s.lower())
    return re.sub(r"\s+", " ", s).strip()


def parse_guide(text, guide):
    """Escales = lignes de tableau dont la 1re cellule est en gras, dans une section connue."""
    section, out = None, []
    for line in text.splitlines():
        m = re.match(r"^#{2,3} (.+)$", line)
        if m:
            section = m.group(1).strip()
            continue
        m = re.match(r"^\| \*\*([^*]+)\*\*[^|]*\|", line)  # « **Carriacou Marine**, sud-ouest de la baie »
        if m and section in SECTIONS and not section.startswith("Îlets de Petite-Terre"):
            out.append((guide, section, m.group(1).strip()))
    return out


def zone_for(section, escale):
    if escale in OVERRIDES:
        return OVERRIDES[escale]
    region, pays, archipel, ile, bbox = SECTIONS[section]
    prefixe = escale.split(" :")[0]
    if prefixe in ILE_PAR_PREFIXE:
        ile = ILE_PAR_PREFIXE[prefixe]
    return region, pays, archipel, ile, bbox


# Lieux du guide Martinique où il ne faut pas s'arrêter : repères, pas escales.
REPERES_MQ = {"Rocher du Diamant", "Îlet Loup-Garou", "Baie du Trésor, Caravelle"}


def type_mq(section, escale, osm_nature):
    """Type d'une escale de Martinique d'après la section du guide : son titre dit si c'est un port ou un mouillage."""
    if escale in REPERES_MQ:
        return "poi"
    if section == "Ports de plaisance, avitaillement et chantiers" or osm_nature.startswith("harbour="):
        return "port_marina"
    return "mouillage"


def region_for(section, escale):
    """Région du site pour une escale de Martinique, vide ailleurs."""
    if section in REGION_MQ:
        return REGION_MQ[section]
    return next((r for commune, r in REGION_PORT_MQ.items() if escale.startswith(commune)), "")


def in_bbox(lat, lon, bbox):
    return bbox[0] <= lat <= bbox[2] and bbox[1] <= lon <= bbox[3]


def element_point(el):
    if "lat" in el:
        return el["lat"], el["lon"]
    c = el.get("center")
    return (c["lat"], c["lon"]) if c else (None, None)


def candidates(escale, elements, bbox, exclure=()):
    """Objets OSM dont le nom figure dans le libellé de l'escale, triés du meilleur au moins bon."""
    label = f" {norm(escale)} "
    exclus = {norm(x) for x in exclure}
    found = {}
    for el in elements:
        name = el.get("tags", {}).get("name", "")
        n = norm(name)
        if len(n) < 4 or n in GENERIQUES or (n in exclus and el["tags"].get("place") not in ("town", "village", "hamlet")):
            continue
        pos = label.find(f" {n} ")
        lat, lon = element_point(el)
        if pos < 0 or lat is None or not in_bbox(lat, lon, bbox):
            continue
        key = (el["type"], el["id"])
        found[key] = {"nom": name, "osm_id": f"{el['type'][0]}{el['id']}", "lat": lat, "lon": lon,
                      "rang": osm_rank(el["tags"]), "pos": pos, "nature": nature(el["tags"])}
    return sorted(found.values(), key=lambda c: (-c["rang"], c["pos"], -len(c["nom"])))


def nature(tags):
    for k in ("leisure", "harbour", "seamark:type", "natural", "place"):
        if k in tags:
            return f"{k}={tags[k]}"
    return ""


def statut(cands):
    if not cands:
        return "sans_match"
    best = cands[0]
    rivaux = [c for c in cands[1:] if c["rang"] == best["rang"] and norm(c["nom"]) == norm(best["nom"])]
    return "auto" if best["rang"] >= 2 and not rivaux else "a_verifier"


def fetch(region):
    b = ",".join(str(x) for x in REGIONS[region])
    return overpass(OVERPASS_QUERY.format(b=b), CACHE / f"overpass-{region}.json", region)


def overpass(query, path, region, retries=6, endpoints=None):
    """Exécute une requête Overpass ; la réponse est mise en cache dans `path`. `endpoints` : serveurs à essayer, sinon ENDPOINTS."""
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    body = urllib.parse.urlencode({"data": query}).encode()
    delay, last = 10, None
    endpoints = endpoints or ENDPOINTS
    for attempt in range(retries):
        url = endpoints[attempt % len(endpoints)]
        try:
            # curl plutôt qu'urllib : le Python système de macOS échoue sur le TLS d'Overpass
            res = subprocess.run(
                ["curl", "-sS", "--fail", "-m", "300", "-A", USER_AGENT, "--data-binary", "@-", url],
                input=body, capture_output=True, check=True)
            data = json.loads(res.stdout.decode("utf-8"))
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            return data
        except Exception as e:  # serveur saturé, délai dépassé : on réessaie plus tard
            last = e
            print(f"{region}: essai {attempt + 1} échoué ({e}), nouvel essai dans {delay} s", file=sys.stderr)
            time.sleep(delay)
            delay *= 2
    raise RuntimeError(f"Overpass indisponible pour {region}: {last}")


def run(martinique=False):
    escales = []
    motifs = ["martinique-*.md"] if martinique else ["guadeloupe-*.md", "grenadines-*.md"]
    for f in [f for m in motifs for f in sorted(GUIDES.glob(m))]:
        escales += parse_guide(f.read_text(encoding="utf-8"), f.name)
    escales += [] if martinique else EXTRA
    osm = {r: fetch(r)["elements"] for r in ({"martinique"} if martinique else set(REGIONS) - {"martinique"})}
    rows = []
    for guide, section, escale in escales:
        region, pays, archipel, ile, bbox = zone_for(section, escale)
        cands = candidates(escale, osm[region], bbox, GRANDES_ILES | {ile})
        best = cands[0] if cands else {}
        corrige = CORRECTIONS_MQ.get(escale) if martinique else None
        if corrige:
            el = next(e for e in osm[region] if f"{e['type'][0]}{e['id']}" == corrige[0])
            lat, lon = element_point(el)
            best = {"nom": el["tags"]["name"], "nature": nature(el["tags"]), "osm_id": corrige[0], "lat": lat, "lon": lon}
        rows.append({
            "guide": guide, "section": section, "escale": escale,
            "pays": pays, **({"region": region_for(section, escale)} if martinique else {}), "archipel": archipel, "ile": ile,
            "statut": corrige[1] if corrige else statut(cands),
            **({"type": type_mq(section, escale, best.get("nature", ""))} if martinique else {}),
            "osm_nom": best.get("nom", ""), "osm_nature": best.get("nature", ""),
            "osm_id": best.get("osm_id", ""), "lat": best.get("lat", ""), "lon": best.get("lon", ""),
            "autres_candidats": " | ".join(f"{c['nom']} ({c['nature']}, {c['osm_id']})" for c in cands[1:4]),
        })
    with open(OUT_MQ if martinique else OUT, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    return rows


if __name__ == "__main__":
    mq = sys.argv[1:] == ["martinique"]
    rows = run(mq)
    from collections import Counter
    print(len(rows), "escales", dict(Counter(r["statut"] for r in rows)), "→", (OUT_MQ if mq else OUT).relative_to(ROOT))
