"""Photos libres candidates pour les escales que la recherche de base (etl/photos_candidats.py, Commons à 1,5 km) laisse sans photo.

Usage : python3 etl/photos_elargi.py [N]        (N : ne traiter que les N premières escales, pour essayer)
  Pour chaque escale sans candidate ni photo validée, par script et dans l'ordre :
  1. Commons géolocalisé à 3, 5 puis 10 km, en ne gardant que les photos dont le titre, la description ou les catégories
     disent la côte ou le plan d'eau (port, baie, plage, phare, bateau…) ;
  2. image Wikidata (P18) des lieux voisins (à 10 km), les lieux côtiers d'abord, puis la localité ;
  3. catégorie Commons (P373) de ces lieux : fichiers côtiers et sous-catégories côtières.
  Mêmes filtres que la recherche de base (JPEG ≥ 1000 px, licences de etl/photos.py), même format dans
  data/review/photos-candidats.json, avec un champ « source » (« Commons, 4,2 km », « Wikidata », « Commons, catégorie … »).
  Vignettes dans data/raw/photos/candidats/, réponses en cache dans data/raw/photos/commons/elargi/.
  Les escales qui résistent vont dans data/review/photos-sans-source.csv avec la raison.
  Openverse (Flickr…) n'est pas interrogé : 10 recherches par jour sans compte, et l'agent ne crée pas de compte.
"""
import csv
import json
import math
import re
import subprocess
import sys
import time
import urllib.parse
from pathlib import Path

import photos_candidats as base
from photos_candidats import EXCLUS, RACINE, SORTIE, licence, texte

sys.path.insert(0, str(RACINE / "site"))
import donnees  # noqa: E402
import fiche_auto  # noqa: E402

COMMONS, WIKIDATA = base.API, "https://www.wikidata.org/w/api.php"
CACHE = base.CACHE / "elargi"
SANS_SOURCE = RACINE / "data/review/photos-sans-source.csv"
VALIDEES = RACINE / "site/contenu/photos-escales.json"
RAYONS, RETENUES = (3000, 5000, 10000), 3
MER = re.compile(r"\b(harbou?rs?|ports?|porto|puerto|marinas?|bays?|baie|bah[ií]a|beach(es)?|plages?|playas?|praia|coast(al|line)?|c[ôo]te|costa"
                 r"|sea|seaside|seafront|seashore|mer|mar|boats?|bateaux?|yachts?|sail(ing|boats?)?|voiliers?|piers?|quays?|quais?|jetty|jet[ée]e"
                 r"|lighthouses?|phare|faro|farol|islands?|isle|[îi]les?|[îi]lets?|islet|isla|ilha|anchorage|mouillage|cove|anse|cala|lagoon|lagune"
                 r"|shore(line)?|waterfront|strand|hafen|haven|k[üu]ste|kust|bucht|liman|plaj|ferry|ferries|docks?|wharf|fishing|p[êe]che|pesca"
                 r"|embarcadero|nautical|nautique|regatta|ships?|navires?|estuary|fjord|inlet|ocean|oc[ée]an|atlantic|pacific|caribbean|mediterranean"
                 r"|cliffs?|falaise|cap|cape|punta|pointe|kai|surf|diving|plong[ée]e|promenade|waterside|riverside|seawall)\b", re.I)
PAS_MER = re.compile(r"interior|inside|int[ée]rieur|museum|mus[ée]e|plaque|\bsign\b|panneau|menu|insect|\bbird|flower|fleur|grave|cemetery"
                     r"|cimeti[èe]re|portrait|selfie|airport|a[ée]roport|railway|\bstation\b|\btram|\bbus\b", re.I)
LOCALITES = {"Q515", "Q3957", "Q532", "Q486972", "Q15284", "Q484170", "Q747074", "Q2039348", "Q262166", "Q3184121", "Q1549591", "Q702492",
             "Q5084", "Q498162", "Q123705", "Q2514025", "Q3257686", "Q1093829", "Q15127012", "Q1637706"}  # villes, communes, villages…


def api(url, parametres, nom_cache):
    """Réponse JSON d'une API MediaWiki, en cache ; une erreur (« search too busy ») fait réessayer, jamais mettre en cache."""
    cache = CACHE / f"{nom_cache}.json"
    if cache.exists():
        return json.loads(cache.read_text(encoding="utf-8"))
    for attente in (5, 20, 60, None):
        try:
            reponse = json.loads(base.curl(f"{url}?{urllib.parse.urlencode(parametres)}"))
            if "error" in reponse:
                raise subprocess.CalledProcessError(1, url, reponse["error"].get("code", "").encode())
            break
        except (subprocess.CalledProcessError, json.JSONDecodeError):
            if attente is None:
                print(f"  {nom_cache} : API indisponible", flush=True)
                return {}
            time.sleep(attente)
    CACHE.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(reponse, ensure_ascii=False), encoding="utf-8")
    time.sleep(0.3)
    return reponse


def distance(lieu, lat, lon):
    """Mètres, formule de haversine."""
    p1, p2 = math.radians(lieu["lat"]), math.radians(lat)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon - lieu["lon"]) / 2) ** 2
    return 2 * 6371000 * math.asin(math.sqrt(a))


def mots(page):
    info = (page.get("imageinfo") or [{}])[0]
    return " ".join([page["title"], texte(info.get("extmetadata", {}), "ImageDescription")] +
                    [c["title"] for c in page.get("categories", [])])


def cotiere(page):
    m = mots(page)
    return bool(MER.search(m)) and not PAS_MER.search(page["title"])


def candidate(page, nom, numero, source):
    """La photo au format de photos-candidats.json, ou None si elle ne passe pas les filtres de la recherche de base."""
    info = (page.get("imageinfo") or [{}])[0]
    meta = info.get("extmetadata", {})
    if info.get("mime") != "image/jpeg" or info.get("width", 0) < 1000 or EXCLUS.search(page["title"]) or "thumburl" not in info:
        return None
    nom_licence = licence(meta)
    if not base.LICENCES.fullmatch(nom_licence):
        return None
    return {"id": f"{nom}-{numero}", "titre": page["title"].removeprefix("File:").rsplit(".", 1)[0],
            "description": re.sub(r"\s+", " ", texte(meta, "ImageDescription"))[:160], "auteur": base.auteur(texte(meta, "Artist")) or "auteur inconnu",
            "licence": nom_licence, "licence_url": base.lien_licence(meta.get("LicenseUrl", {}).get("value", info["descriptionurl"])),  # comme photos_candidats (29/12)
            "page": info["descriptionurl"], "fichier": info["thumburl"].split("?")[0], "largeur": info["thumbwidth"], "source": source}


IMAGEINFO = {"prop": "imageinfo|categories|coordinates", "iiprop": "url|extmetadata|size|mime", "iiurlwidth": 960, "clshow": "!hidden",
             "cllimit": "max", "colimit": "max", "action": "query", "format": "json"}


def pages(reponse):
    return sorted(reponse.get("query", {}).get("pages", {}).values(), key=lambda p: p.get("index", 0))


def commons_rayon(lieu, nom, rayon):
    """Photos côtières géolocalisées à moins de `rayon` mètres, les plus proches d'abord."""
    reponse = api(COMMONS, {**IMAGEINFO, "generator": "geosearch", "ggscoord": f"{lieu['lat']}|{lieu['lon']}", "ggsradius": rayon,
                            "ggslimit": 50, "ggsnamespace": 6}, f"{nom}-{rayon}")  # imageinfo : 50 pages par réponse
    res = []
    for p in pages(reponse):
        if not cotiere(p) or candidate(p, nom, 0, "") is None:  # recevable dès maintenant : sinon le rayon suivant est tenté
            continue
        coord = (p.get("coordinates") or [{}])[0]
        d = distance(lieu, coord["lat"], coord["lon"]) if "lat" in coord else rayon
        res.append((d, p))
    return [(p, f"Commons, {d / 1000:.1f} km".replace(".", ",")) for d, p in sorted(res, key=lambda x: x[0])]


def fichiers(titres, nom_cache):
    """Pages Commons de fichiers nommés (≤ 50)."""
    if not titres:
        return []
    return pages(api(COMMONS, {**IMAGEINFO, "titles": "|".join(titres[:50])}, nom_cache))


def categorie(titre, nom_cache, tout=False):
    """Fichiers d'une catégorie Commons (tous si `tout`, sinon les côtiers) puis ceux de ses sous-catégories côtières."""
    membres = api(COMMONS, {**IMAGEINFO, "generator": "categorymembers", "gcmtitle": titre, "gcmtype": "file", "gcmlimit": 50},
                  f"{nom_cache}-cat").get("query", {}).get("pages", {}).values()
    res = [p for p in membres if (tout and not PAS_MER.search(p["title"])) or cotiere(p)]
    sous = api(COMMONS, {"action": "query", "format": "json", "list": "categorymembers", "cmtitle": titre, "cmtype": "subcat", "cmlimit": 100},
               f"{nom_cache}-sous").get("query", {}).get("categorymembers", [])
    for i, s in enumerate([s for s in sous if MER.search(s["title"]) and not PAS_MER.search(s["title"])][:2]):
        membres = api(COMMONS, {**IMAGEINFO, "generator": "categorymembers", "gcmtitle": s["title"], "gcmtype": "file", "gcmlimit": 50},
                      f"{nom_cache}-sous{i}").get("query", {}).get("pages", {}).values()
        res += [p for p in membres if not PAS_MER.search(p["title"])]
    return res


def wikidata(lieu, nom):
    """[(distance, item Wikidata)] à 10 km : les items côtiers (libellé/description) d'abord, puis les localités, par distance."""
    proches = api(WIKIDATA, {"action": "query", "format": "json", "list": "geosearch", "gscoord": f"{lieu['lat']}|{lieu['lon']}",
                             "gsradius": 10000, "gslimit": 50}, f"{nom}-wd").get("query", {}).get("geosearch", [])
    if not proches:
        return []
    ids = [g["title"] for g in proches]
    entites = api(WIKIDATA, {"action": "wbgetentities", "format": "json", "ids": "|".join(ids[:50]), "props": "claims|labels|descriptions",
                             "languages": "fr|en"}, f"{nom}-wb").get("entities", {})
    dist = {g["title"]: g["dist"] for g in proches}
    res = []
    for q, e in entites.items():
        claims = e.get("claims", {})
        if "P18" not in claims and "P373" not in claims:
            continue
        libelle = " ".join(x.get("value", "") for x in list(e.get("labels", {}).values()) + list(e.get("descriptions", {}).values()))
        p31 = {c["mainsnak"].get("datavalue", {}).get("value", {}).get("id") for c in claims.get("P31", [])}
        rang = 0 if MER.search(libelle) else 1 if p31 & LOCALITES else None
        if rang is not None:
            res.append((rang, dist[q], q, e.get("labels", {}).get("fr", e.get("labels", {}).get("en", {})).get("value", q), claims))
    return sorted(res, key=lambda x: (x[0], x[1]))


def valeur(claims, prop):
    return [c["mainsnak"]["datavalue"]["value"] for c in claims.get(prop, []) if "datavalue" in c["mainsnak"]]


def chercher(lieu, nom):
    """[(page Commons, source)] : la première voie qui donne au moins une photo recevable, puis les suivantes jusqu'à RETENUES."""
    trouvees, raisons = [], []
    for rayon in RAYONS:
        trouvees += commons_rayon(lieu, nom, rayon)
        if trouvees:
            break
    else:
        raisons.append("aucune photo libre côtière géolocalisée à 10 km")
    items = wikidata(lieu, nom)
    if not items:
        raisons.append("aucun lieu Wikidata avec image ou catégorie Commons à 10 km")
    for rang, d, q, libelle, claims in items[:3]:
        quoi = "lieu côtier" if rang == 0 else "localité"
        images = [f"File:{x}" for x in valeur(claims, "P18")]
        trouvees += [(p, f"Wikidata, {quoi} {libelle} ({d / 1000:.1f} km)".replace(".", ",")) for p in fichiers(images, f"{nom}-{q}-p18")]
        for cat in valeur(claims, "P373")[:1]:
            trouvees += [(p, f"Commons, catégorie « {cat} » ({quoi} {libelle}, {d / 1000:.1f} km)".replace(".", ","))
                         for p in categorie(f"Category:{cat}", f"{nom}-{q}", tout=rang == 0)]
        if len(trouvees) >= RETENUES * 3:
            break
    return trouvees, raisons


def run(limite=None):
    d = donnees.charger()
    redigees = {json.loads(p.read_text(encoding="utf-8"))["lieu"] for p in (RACINE / "site/contenu/lieux").glob("*.json")}
    tout = json.loads(SORTIE.read_text(encoding="utf-8")) if SORTIE.exists() else {}
    validees = json.loads(VALIDEES.read_text(encoding="utf-8")) if VALIDEES.exists() else {}
    restantes = [l for l in fiche_auto.escales(d, redigees) if l["ext_key"] not in tout and l["ext_key"] not in validees][:limite]
    print(f"{len(restantes)} escales sans candidate", flush=True)
    sans_source = []
    for lieu in restantes:
        nom = fiche_auto.nom_fiche(d, lieu)
        trouvees, raisons = chercher(lieu, nom)
        gardees, vues = [], set()
        for page, source in trouvees:
            if page["title"] in vues:
                continue
            vues.add(page["title"])
            c = candidate(page, nom, len(gardees) + 1, source)
            if c and base.telecharger_vignette(c):
                gardees.append(c)
            if len(gardees) == RETENUES:
                break
        if gardees:
            tout[lieu["ext_key"]] = {"fiche": nom, "nom": donnees.nom_court(lieu["nom"]), "photos": gardees}
        else:
            if trouvees:
                raisons.append(f"{len(trouvees)} photos trouvées mais aucune recevable (licence, format ou taille)")
            sans_source.append({"cle": lieu["ext_key"], "fiche": nom, "nom": donnees.nom_court(lieu["nom"]), "type": lieu["type"],
                                "lat": lieu["lat"], "lon": lieu["lon"], "raison": " ; ".join(raisons)})
        print(f"{nom} : {len(gardees)}" + (f" ({gardees[0]['source']})" if gardees else "  — sans source"), flush=True)
        SORTIE.write_text(json.dumps(tout, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    with SANS_SOURCE.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["cle", "fiche", "nom", "type", "lat", "lon", "raison"])
        w.writeheader()
        w.writerows(sorted(sans_source, key=lambda x: x["fiche"]))
    print(f"{len(restantes) - len(sans_source)} escales pourvues, {len(sans_source)} sans source ({SANS_SOURCE.relative_to(RACINE)})")


if __name__ == "__main__":
    run(int(sys.argv[1]) if len(sys.argv) > 1 else None)
