"""Photos libres candidates pour les fiches automatiques, à valider par le fondateur avant publication (D009).

Usage : python3 etl/photos_candidats.py
  Cherche sur Wikimedia Commons les photos géolocalisées à moins de RAYON mètres de chaque escale, garde les licences
  acceptées (etl/photos.py) et les RETENUES plus proches. Écrit data/review/photos-candidats.json et télécharge une
  vignette de 330 px par candidate dans data/raw/photos/candidats/ (non versionné, nommée d'après l'adresse de la photo),
  pour la page de validation. Une requête à la fois : Wikimedia limite le débit (200/min avec un User-Agent de contact).
  Requêtes déjà faites : mises en cache dans data/raw/photos/commons/, rien n'est redemandé.
"""
import hashlib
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
USER_AGENT = "portolea-etl/0.1 (https://portolea.com; code@portolea.com)"  # avec contact : 200 req/min chez Wikimedia, 10 sans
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
            if "error" in reponse:  # « search too busy » arrive en HTTP 200 : ne pas le mettre en cache comme un résultat vide
                raise subprocess.CalledProcessError(1, "commons", reponse["error"].get("code", "").encode())
            break
        except (subprocess.CalledProcessError, json.JSONDecodeError):  # « too many requests » arrive en HTML
            if attente is None:
                print(f"{nom} : Commons indisponible, escale passée", flush=True)
                return {}
            time.sleep(attente)
    CACHE.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(reponse, ensure_ascii=False), encoding="utf-8")
    time.sleep(1)  # Commons est un service partagé
    return reponse


def telecharger_vignette(photo):
    """Vignette 330 px (une largeur que Commons sert d'office) ; upload.wikimedia.org bride parfois : on réessaie avant de renoncer."""
    sortie = vignette_de(photo)
    if sortie.exists():
        return True
    for attente in (5, 20, 60, None):
        try:
            curl(photo["fichier"].replace("/960px-", "/330px-"), sortie)
            time.sleep(0.5)
            return True
        except subprocess.CalledProcessError as e:
            sortie.unlink(missing_ok=True)
            if attente is None:
                print(f"  {photo['id']} : vignette impossible ({e.stderr.decode(errors='replace').strip()[:80]})", flush=True)
                return False
            time.sleep(attente)


def vignette_de(photo):
    """Vignette 330 px d'une candidate, nommée d'après l'adresse de la photo : un identifiant réattribué (autre passe, autre
    filtre) ne peut jamais montrer une autre photo que la sienne sur la page de validation."""
    return VIGNETTES / f"{hashlib.sha1(photo['fichier'].encode()).hexdigest()[:16]}.jpg"


def texte(meta, cle):
    return html.unescape(re.sub(r"<[^>]+>", "", meta.get(cle, {}).get("value", ""))).strip()


def auteur(artiste):
    """Le nom de l'auteur sans la mention du wiki d'origine (« X at English Wikipedia », « Y (Wikipedia:User:Y on en.wikipedia) ») :
    le crédit exigé par la licence est le nom, et les fiches ne nomment aucune source (D036)."""
    a = re.sub(r"\s*\((?:[^()]*\b(?:wiki[mp]edia|commons)\b[^()]*)\)", "", artiste, flags=re.I)
    a = re.sub(r"\s+(?:at|on|from|sur|auf)\s+(?:the\s+)?(?:\w+\s+)?wiki[mp]edia\b.*$", "", a, flags=re.I)
    return a.strip()[:80]


def lien_licence(url):
    """Le lien de licence en https, sans la page « deed » : le site ne sort que vers creativecommons.org et Commons."""
    url = re.sub(r"^http://", "https://", url or "")
    return re.sub(r"/deed(?:\.\w+)?$", "/", url)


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
                    "description": description, "auteur": auteur(texte(meta, "Artist")) or "auteur inconnu",
                    "licence": nom_licence, "licence_url": lien_licence(meta.get("LicenseUrl", {}).get("value", info["descriptionurl"])),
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
            if telecharger_vignette(c):
                gardees.append(c)
        liste = gardees
        if liste:
            tout[lieu["ext_key"]] = {"fiche": nom, "nom": donnees.nom_court(lieu["nom"]), "photos": liste}
        print(f"{nom} : {len(liste)}", flush=True)
    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    SORTIE.write_text(json.dumps(tout, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{sum(len(v['photos']) for v in tout.values())} photos pour {len(tout)} escales")


if __name__ == "__main__":
    run()
