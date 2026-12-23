"""Photos libres candidates pour les fiches automatiques, à valider par le fondateur avant publication (D009).

Usage : python3 etl/photos_candidats.py
  Cherche sur Wikimedia Commons les photos géolocalisées à moins de RAYON mètres de chaque escale, garde les licences
  acceptées (etl/photos.py) et les RETENUES plus proches. Écrit data/review/photos-candidats.json et télécharge une
  vignette de 330 px par candidate dans data/raw/photos/candidats/ (non versionné), pour la page de validation.
  Requêtes déjà faites : mises en cache dans data/raw/photos/commons/, rien n'est redemandé.
"""
import html
import json
import re
import subprocess
import sys
import time
import urllib.parse
from pathlib import Path

from photos import LICENCES

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "site"))
import donnees  # noqa: E402
import fiche_auto  # noqa: E402

API = "https://commons.wikimedia.org/w/api.php"
CACHE = RACINE / "data/raw/photos/commons"
VIGNETTES = RACINE / "data/raw/photos/candidats"
SORTIE = RACINE / "data/review/photos-candidats.json"
USER_AGENT = "portolea-etl/0.1 (guide nautique Portolea)"
RAYON, RETENUES = 1500, 3
EXCLUS = re.compile(r"map|carte|plan\b|logo|diagram|chart|flag|drapeau|coat of arms|seal|blason|\.svg|\.png|\.tif|\bISS\d|View of Earth", re.I)  # ISS : vues satellite (23/12)


def curl(url, sortie=None):
    commande = ["curl", "-sS", "--fail", "-m", "60", "-A", USER_AGENT, url] + (["-o", str(sortie)] if sortie else [])
    return subprocess.run(commande, capture_output=True, check=True).stdout


def chercher(lieu, nom):
    cache = CACHE / f"{nom}.json"
    if cache.exists():
        return json.loads(cache.read_text(encoding="utf-8"))
    parametres = {"action": "query", "format": "json", "generator": "geosearch", "ggscoord": f"{lieu['lat']}|{lieu['lon']}",
                  "ggsradius": RAYON, "ggslimit": 40, "ggsnamespace": 6, "prop": "imageinfo",
                  "iiprop": "url|extmetadata|size|mime", "iiurlwidth": 960}
    for attente in (5, 20, 60, None):  # Commons coupe parfois la connexion : on réessaie, puis on passe l'escale
        try:
            reponse = json.loads(curl(f"{API}?{urllib.parse.urlencode(parametres)}"))
            break
        except subprocess.CalledProcessError:
            if attente is None:
                print(f"{nom} : Commons indisponible, escale passée", flush=True)
                return {}
            time.sleep(attente)
    CACHE.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(reponse, ensure_ascii=False), encoding="utf-8")
    time.sleep(1)  # Commons est un service partagé
    return reponse


def texte(meta, cle):
    return html.unescape(re.sub(r"<[^>]+>", "", meta.get(cle, {}).get("value", ""))).strip()


def licence(meta):
    nom = texte(meta, "LicenseShortName")
    if nom.lower() in ("public domain", "pd"):
        nom = "domaine public"
    elif nom.upper() in ("CC0", "CC-ZERO"):
        nom = "CC0 1.0"
    return nom


def candidates(reponse, nom):
    res = []
    pages = sorted(reponse.get("query", {}).get("pages", {}).values(), key=lambda p: p.get("index", 0))
    for p in pages:
        info = (p.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata", {})
        if info.get("mime") != "image/jpeg" or info.get("width", 0) < 1000 or EXCLUS.search(p["title"]):
            continue
        nom_licence = licence(meta)
        if not LICENCES.fullmatch(nom_licence):
            continue
        description = re.sub(r"\s+", " ", texte(meta, "ImageDescription"))[:160]
        res.append({"id": f"{nom}-{len(res) + 1}", "titre": p["title"].removeprefix("File:").rsplit(".", 1)[0],
                    "description": description, "auteur": texte(meta, "Artist")[:80] or "auteur inconnu",
                    "licence": nom_licence, "licence_url": meta.get("LicenseUrl", {}).get("value", info["descriptionurl"]),
                    "page": info["descriptionurl"], "fichier": info["thumburl"], "largeur": info["thumbwidth"]})
        if len(res) == RETENUES:
            break
    return res


def run():
    d = donnees.charger()
    redigees = {json.loads(p.read_text(encoding="utf-8"))["lieu"] for p in (RACINE / "site/contenu/lieux").glob("*.json")}
    VIGNETTES.mkdir(parents=True, exist_ok=True)
    tout = {}
    for lieu in fiche_auto.escales(d, redigees):
        nom = fiche_auto.nom_fiche(d, lieu)
        liste = candidates(chercher(lieu, nom), nom)
        gardees = []
        for c in liste:
            c["fichier"] = c["fichier"].split("?")[0].replace("//thumb.wikimedia.org/", "//upload.wikimedia.org/")
            vignette = VIGNETTES / f"{c['id']}.jpg"
            try:  # Commons ne sert que des largeurs standard : 330 px en est une
                if not vignette.exists():
                    curl(c["fichier"].replace("/960px-", "/330px-"), vignette)
                    time.sleep(0.5)
                gardees.append(c)
            except subprocess.CalledProcessError:
                vignette.unlink(missing_ok=True)
        liste = gardees
        if liste:
            tout[lieu["ext_key"]] = {"fiche": nom, "nom": donnees.nom_court(lieu["nom"]), "photos": liste}
        print(f"{nom} : {len(liste)}", flush=True)
    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    SORTIE.write_text(json.dumps(tout, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{sum(len(v['photos']) for v in tout.values())} photos pour {len(tout)} escales")


if __name__ == "__main__":
    run()
