"""Vidéos YouTube candidates pour les fiches automatiques, à valider par le fondateur avant publication (D009).

Usage : python3 etl/videos.py
  Lit la clé YOUTUBE_API_KEY dans .env (créée par le fondateur sur Google Cloud, jamais écrite ailleurs).
  Pour chaque escale : une recherche YouTube (100 unités de quota), puis le détail des vidéos trouvées (1 unité).
  Garde au plus RETENUES vidéos publiées depuis 2023, intégrables, dont le titre cite les mots propres de l'escale (hors
  « marina », « porto », « bahía »… ; tous, ou tous sauf un à partir de trois), de 15 s à 40 min, hors annonces immobilières.
  Quand le nom ne donne rien, essaie les autres noms du libellé (« Conception Island — West Bay », « Cala d'Orzu »), puis
  l'île ou l'archipel (jamais une région ou un pays, trop larges) ; les escales restées sans vidéo vont dans
  data/review/videos-sans-source.csv avec la raison.
  Le quota gratuit est de 10 000 unités par jour (VIDEOS_QUOTA pour en laisser au workflow) : le script s'arrête avant, et
  reprend le lendemain là où il s'est arrêté (réponses en cache dans data/raw/videos/api/). Écrit data/review/videos-candidats.json.
"""
import csv
import json
import os
import re
import subprocess
import sys
import time
import unicodedata
import urllib.parse
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "site"))
import donnees  # noqa: E402
import fiche_auto  # noqa: E402

API = "https://www.googleapis.com/youtube/v3"
CACHE = RACINE / "data/raw/videos/api"
SORTIE = RACINE / "data/review/videos-candidats.json"
SANS_SOURCE = RACINE / "data/review/videos-sans-source.csv"
DEPUIS, RETENUES, QUOTA = "2023-01-01T00:00:00Z", 3, int(os.environ.get("VIDEOS_QUOTA", 9500))
ALTERNATIVES = 2  # autres noms du libellé essayés au plus (100 unités chacun)
# Mots qui ne distinguent pas une escale : genre d'installation ou de côte dans les langues des bassins, et articles.
MOTS_VIDES = {"bay", "baie", "anse", "port", "marina", "harbour", "harbor", "island", "cay", "point", "pointe", "the", "and",
              "de", "du", "des", "la", "le", "les", "mouillage", "anchorage", "yacht", "club", "beach", "plage",
              "haven", "hafen", "dock", "docks", "quay", "quai", "pier", "jetty", "wharf", "basin", "bassin", "mooring", "moorings",
              "field", "fishing", "shelter", "cruise", "ship", "resort", "village", "boat", "boating", "islands", "iles", "ile",
              "ponton", "pontoon", "cale", "rade", "abri", "zone", "technique", "peche", "embarcadere",
              "puerto", "puertito", "bahia", "playa", "cala", "caleta", "ensenada", "muelle", "embarcadero", "darsena", "nautico",
              "deportivo", "pesquero", "isla", "islas", "fondeadero", "porto", "porti", "porticciolo", "baia", "praia", "cais", "doca",
              "ilha", "ancoradouro", "clube", "naval", "spiaggia", "molo", "isola", "approdo", "turistico", "luka", "lucica", "uvala",
              "otok", "limani", "limin", "limanı", "liman", "ormos", "nisos", "paralia", "koyu", "koy", "adasi", "iskele", "balikci",
              "barinagi", "yat", "jachthaven", "jachthafen", "bucht", "del", "della", "dos", "das", "los", "las", "van", "with"}
# Mots qui, seuls, ne désignent pas un lieu (« Secret Harbour », « White Sound ») : alors tous les mots du nom comptent.
FAIBLES = {"white", "red", "black", "blue", "green", "north", "south", "east", "west", "upper", "lower", "little", "big", "old",
           "new", "grand", "grande", "petit", "petite", "vieux", "vieille", "secret", "coast", "sea", "sun", "main", "central",
           "city", "town", "cove", "creek", "canal", "sound", "head", "hill", "river", "rock", "sand", "sandy", "deep", "water",
           "shallow", "long", "great", "high", "low", "inner", "outer", "sainte", "saint", "san", "santa", "santo"}
IMMOBILIER = re.compile(r"for sale|à vendre|en venta|real estate|sotheby|just listed|\blots?\b|\bestate\b|\bvillas?\b|"
                        r"\bhomes?\b|\bproperty\b|\bbuyers?\b|\bapartments?\b|appartement|\brentals?\b|\bmansions?\b|\bcondos?\b|airbnb", re.I)


def cle():
    if os.environ.get("YOUTUBE_API_KEY"):
        return os.environ["YOUTUBE_API_KEY"]
    env = RACINE / ".env"
    for ligne in env.read_text(encoding="utf-8").splitlines() if env.exists() else []:
        if ligne.startswith("YOUTUBE_API_KEY="):
            return ligne.split("=", 1)[1].strip().strip('"')
    sys.exit("Clé absente : ajoutez la ligne YOUTUBE_API_KEY=… au fichier .env")


class QuotaEpuise(Exception):
    pass


def appel(chemin, parametres):
    url = f"{API}/{chemin}?{urllib.parse.urlencode(parametres)}"
    res = subprocess.run(["curl", "-sS", "--fail-with-body", "-m", "60", url], capture_output=True)
    if res.returncode and b"quota" in res.stdout.lower():
        raise QuotaEpuise
    if res.returncode:
        sys.exit(f"YouTube a refusé la requête : {res.stdout.decode()[:300]}")
    return json.loads(res.stdout)


def secondes(iso):
    """« PT4M13S » → 253."""
    h, m, s = (int(x or 0) for x in re.fullmatch(r"P(?:\d+D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso).groups())
    return h * 3600 + m * 60 + s


def mots(texte, vides=True):
    sans_accents = unicodedata.normalize("NFKD", re.sub(r"[’']", "", texte)).encode("ascii", "ignore").decode().lower()
    return {w for w in re.findall(r"[a-z0-9]{3,}", sans_accents) if not vides or w not in MOTS_VIDES}


def mots_propres(nom):
    """Les mots qui distinguent l'escale ; quand il n'y en a pas (« Cruise Ship Dock ») ou qu'ils sont trop faibles
    (« Secret Harbour »), tous ses mots."""
    propres = mots(nom)
    return propres if propres - FAIBLES else mots(nom, vides=False)


def ressemble(a, b):
    """« sarandes » et « saranda », « exumas » et « exuma » : même début de 5 lettres au moins (6 dès que les deux les ont)."""
    n = min(6, len(a), len(b))
    return a == b or (n >= 5 and a[:n] == b[:n])


def cite(nom, titre):
    """Le titre cite les mots propres de l'escale : tous, ou tous sauf un à partir de trois (« Empire Marina Bobbin Head »)."""
    requis, dans_titre = mots_propres(nom), mots(titre, vides=False)
    presents = sum(any(ressemble(m, t) for t in dans_titre) for m in requis)
    return presents >= len(requis) - (1 if len(requis) >= 3 else 0)


def noms(nom):
    """Les noms d'un libellé, le principal d'abord : « Conception Island — West Bay » → « Conception Island », « West Bay » ;
    « Anse de Cacalu (Cala d'Orzu) » → « Anse de Cacalu », « Cala d'Orzu »."""
    parties = re.split(r" / | : |, | — | – |\(|\)", nom)
    res = []
    for p in (x.strip(" ,") for x in parties):
        if p and mots(p) and mots(p) not in [mots(r) for r in res]:
            res.append(p)
    return res or [nom]


def tentatives(d, lieu):
    """[(suffixe du cache, recherche YouTube, nom dont le titre doit citer les mots)] : le nom de l'escale, puis les autres
    noms du libellé, puis l'île ou l'archipel (une région ou un pays est trop large : la fiche n'y gagnerait rien)."""
    zone = d["par_cle"][lieu["zone_key"]]
    principal, *autres = noms(lieu["nom"])
    res = [("", f"{principal} {zone['nom']}", principal)]
    res += [(f"~{i}", f"{autre} {zone['nom']}", autre) for i, autre in enumerate(autres[:ALTERNATIVES], 1)]
    if zone.get("niveau") in ("ile", "archipel") and mots(zone["nom"]) and mots(zone["nom"]) != mots(principal):
        pays = d["par_cle"].get(zone.get("pays"), {}).get("nom", "")
        res.append(("~zone", f"{zone['nom']} {pays}".strip(), zone["nom"]))
    return res


def diagnostic(nom, details):
    """Pourquoi rien n'est retenu, pour data/review/videos-sans-source.csv."""
    items = [v for v in details.get("items", []) if "duration" in v.get("contentDetails", {})]
    if not items:
        return "aucune vidéo trouvée"
    if not any(15 <= secondes(v["contentDetails"]["duration"]) <= 2400 for v in items):
        return "durées hors bornes (15 s à 40 min)"
    if not any(cite(nom, v["snippet"]["title"]) for v in items):
        return "aucun titre ne cite le nom"
    return "annonces immobilières seulement"


def retenir(nom, details):
    """Les vidéos dont le titre cite les mots propres de l'escale, de la plus récente à la plus ancienne."""
    res, vus = [], set()
    for v in sorted(details.get("items", []), key=lambda v: v["snippet"]["publishedAt"], reverse=True):
        if "duration" not in v.get("contentDetails", {}):
            continue  # direct ou vidéo à venir : pas de durée
        duree = secondes(v["contentDetails"]["duration"])
        titre = v["snippet"]["title"]
        if not (15 <= duree <= 2400) or not cite(nom, titre) or IMMOBILIER.search(titre) or titre.lower() in vus:
            continue
        vus.add(titre.lower())
        res.append({"id": v["id"], "format": "short" if duree <= 60 else "video", "titre": v["snippet"]["title"],
                    "langue": (v["snippet"].get("defaultAudioLanguage") or v["snippet"].get("defaultLanguage") or "en")[:2],
                    "chaine": v["snippet"]["channelTitle"], "date": v["snippet"]["publishedAt"][:10], "duree": duree})
        if len(res) == RETENUES:
            break
    return res


def run():
    d = donnees.charger()
    redigees = {json.loads(p.read_text(encoding="utf-8"))["lieu"] for p in (RACINE / "site/contenu/lieux").glob("*.json")}
    CACHE.mkdir(parents=True, exist_ok=True)
    tout, sans_source, restantes = {}, [], 0  # refait à partir du cache : un changement de règle de choix s'applique à toutes les escales
    depense, cle_api, quota = 0, None, True
    for lieu in fiche_auto.escales(d, redigees):
        nom_fiche = fiche_auto.nom_fiche(d, lieu)
        liste, raison, essais, en_attente = [], "", [], False
        for suffixe, requete, nom in tentatives(d, lieu):
            cache = CACHE / f"{nom_fiche}{suffixe}.json"
            if not cache.exists():
                if not quota:  # quota épuisé : les escales déjà cherchées restent dans la sortie
                    en_attente = True
                    break
                if depense + 101 > QUOTA:
                    print(f"Quota du jour atteint ({depense} unités) : relancer demain pour les escales restantes.")
                    quota, en_attente = False, True
                    break
                cle_api = cle_api or cle()
                try:
                    recherche = appel("search", {"part": "id", "type": "video", "maxResults": 50, "videoEmbeddable": "true",
                                                 "publishedAfter": DEPUIS, "q": requete, "key": cle_api})
                except QuotaEpuise:
                    print("Quota YouTube du jour épuisé : relancer après minuit heure du Pacifique (9 h à Paris) pour les escales restantes.")
                    quota, en_attente = False, True
                    break
                ids = [x["id"]["videoId"] for x in recherche.get("items", []) if "videoId" in x["id"]]  # parfois une chaîne, malgré type=video
                details = appel("videos", {"part": "snippet,contentDetails", "id": ",".join(ids), "key": cle_api}) if ids else {}
                depense += 101
                cache.write_text(json.dumps(details, ensure_ascii=False), encoding="utf-8")
                time.sleep(0.5)
            details = json.loads(cache.read_text(encoding="utf-8"))
            liste = retenir(nom, details)
            if liste:
                break
            raison = raison or diagnostic(nom, details)  # celle du nom de l'escale
            essais.append(nom)
        if liste:
            tout[lieu["ext_key"]] = {"fiche": nom_fiche, "nom": donnees.nom_court(lieu["nom"]), "videos": liste}
        elif en_attente:
            restantes += 1
        else:
            zone = d["par_cle"][lieu["zone_key"]]
            autres = (f" ; aussi essayé : {', '.join(essais[1:])}" if essais[1:]
                      else f" ; pas d'autre nom à essayer ({zone.get('niveau', 'zone')} {zone['nom']})")
            sans_source.append((nom_fiche, donnees.nom_court(lieu["nom"]), raison + autres))
    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    SORTIE.write_text(json.dumps(tout, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    with SANS_SOURCE.open("w", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows([("fiche", "nom", "raison"), *sorted(sans_source)])
    print(f"{sum(len(v['videos']) for v in tout.values())} vidéos pour {len(tout)} escales ; {depense} unités utilisées ; "
          f"{len(sans_source)} escales sans vidéo ({SANS_SOURCE.name}) ; "
          f"{restantes} escales attendent le quota (environ {-(-restantes * 101 // 9500)} jours à 9 500 unités)")


if __name__ == "__main__":
    run()
