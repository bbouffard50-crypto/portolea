"""Vidéos YouTube candidates pour les fiches automatiques, à valider par le fondateur avant publication (D009).

Usage : python3 etl/videos.py
  Lit la clé YOUTUBE_API_KEY dans .env (créée par le fondateur sur Google Cloud, jamais écrite ailleurs).
  Pour chaque escale : une recherche YouTube (100 unités de quota), puis le détail des vidéos trouvées (1 unité).
  Garde au plus RETENUES vidéos publiées depuis 2023, intégrables, dont le titre cite tous les mots de l'escale, de 15 s
  à 40 min, hors annonces immobilières.
  Le quota gratuit est de 10 000 unités par jour : le script s'arrête avant, et reprend le lendemain là où il s'est
  arrêté (réponses en cache dans data/raw/videos/api/). Écrit data/review/videos-candidats.json.
"""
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
DEPUIS, RETENUES, QUOTA = "2023-01-01T00:00:00Z", 3, 9500
MOTS_VIDES = {"bay", "baie", "anse", "port", "marina", "harbour", "harbor", "island", "cay", "point", "pointe", "the", "and",
              "de", "du", "des", "la", "le", "les", "mouillage", "anchorage", "yacht", "club", "beach", "plage"}
IMMOBILIER = re.compile(r"for sale|à vendre|en venta|real estate|sotheby|just listed|\blots?\b|\bestate\b|\bvillas?\b|"
                        r"\bhomes?\b|\bproperty\b|\bbuyers?\b", re.I)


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


def mots(texte):
    sans_accents = unicodedata.normalize("NFKD", re.sub(r"[’']", "", texte)).encode("ascii", "ignore").decode().lower()
    return {w for w in re.findall(r"[a-z0-9]{3,}", sans_accents) if w not in MOTS_VIDES}


def retenir(nom, details):
    """Les vidéos dont le titre cite tous les mots de l'escale, de la plus récente à la plus ancienne."""
    res, vus = [], set()
    for v in sorted(details.get("items", []), key=lambda v: v["snippet"]["publishedAt"], reverse=True):
        if "duration" not in v.get("contentDetails", {}):
            continue  # direct ou vidéo à venir : pas de durée
        duree = secondes(v["contentDetails"]["duration"])
        titre = v["snippet"]["title"]
        if not (15 <= duree <= 2400) or not mots(nom) <= mots(titre) or IMMOBILIER.search(titre) or titre.lower() in vus:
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
    tout = {}  # refait à partir du cache : un changement de règle de choix s'applique à toutes les escales
    depense, cle_api, quota = 0, None, True
    for lieu in fiche_auto.escales(d, redigees):
        nom_fiche = fiche_auto.nom_fiche(d, lieu)
        cache = CACHE / f"{nom_fiche}.json"
        if not cache.exists():
            if not quota:  # quota épuisé : les escales déjà cherchées restent dans la sortie
                continue
            if depense + 101 > QUOTA:
                print(f"Quota du jour atteint ({depense} unités) : relancer demain pour les escales restantes.")
                quota = False
                continue
            cle_api = cle_api or cle()
            zone = d["par_cle"][lieu["zone_key"]]["nom"]
            try:
                recherche = appel("search", {"part": "id", "type": "video", "maxResults": 10, "videoEmbeddable": "true",
                                             "publishedAfter": DEPUIS, "q": f"{donnees.nom_court(lieu['nom'])} {zone}",
                                             "key": cle_api})
            except QuotaEpuise:
                print("Quota YouTube du jour épuisé : relancer après minuit heure du Pacifique (9 h à Paris) pour les escales restantes.")
                quota = False
                continue
            ids = [x["id"]["videoId"] for x in recherche.get("items", []) if "videoId" in x["id"]]  # parfois une chaîne, malgré type=video
            details = appel("videos", {"part": "snippet,contentDetails", "id": ",".join(ids), "key": cle_api}) if ids else {}
            depense += 101
            cache.write_text(json.dumps(details, ensure_ascii=False), encoding="utf-8")
            time.sleep(0.5)
        liste = retenir(donnees.nom_court(lieu["nom"]), json.loads(cache.read_text(encoding="utf-8")))
        if liste:
            tout[lieu["ext_key"]] = {"fiche": nom_fiche, "nom": donnees.nom_court(lieu["nom"]), "videos": liste}
    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    SORTIE.write_text(json.dumps(tout, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{sum(len(v['videos']) for v in tout.values())} vidéos pour {len(tout)} escales ; {depense} unités utilisées")


if __name__ == "__main__":
    run()
