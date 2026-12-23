"""Photos libres des fiches : téléchargées une fois, réduites en WebP de 480 et 960 px de large.

Usage : python3 etl/photos.py
  Lit les photos déclarées dans site/contenu/lieux/*.json (« photos » en tête de fiche, « photo » d'un lieu à voir)
  et celles des fiches automatiques validées par le fondateur (site/contenu/photos-escales.json),
  télécharge l'original dans data/raw/photos/ (non versionné) et écrit site/contenu/photos/<id>-<largeur>.webp,
  avec site/contenu/photos/index.json (dimensions, pour réserver la place des images). Ne refait pas ce qui existe.
Licences acceptées (D009) : CC0, domaine public, CC BY, CC BY-SA, et « Portolea » pour les photos du fondateur envoyées
depuis l'admin (admin/medias.py, original déjà dans data/raw/photos/). Le crédit s'affiche sous chaque photo.
Il faut Pillow (pip install Pillow).
"""
import json
import re
import subprocess
import time
from pathlib import Path

from PIL import Image

RACINE = Path(__file__).resolve().parent.parent
LIEUX = RACINE / "site/contenu/lieux"
SORTIE = RACINE / "site/contenu/photos"
CACHE = RACINE / "data/raw/photos"
LARGEURS = (480, 960)
LICENCES = re.compile(r"(CC0 1\.0|domaine public|CC BY(-SA)? \d\.\d)")
USER_AGENT = "portolea-etl/0.1 (https://portolea.com; code@portolea.com)"  # contact : Wikimedia bride les clients anonymes


def photos_declarees():
    for f in sorted(LIEUX.glob("*.json")):
        fiche = json.loads(f.read_text(encoding="utf-8"))
        yield from fiche.get("photos", [])
        yield from (x["photo"] for x in fiche.get("a_voir", []) if x.get("photo"))
    validees = RACINE / "site/contenu/photos-escales.json"
    if validees.exists():
        for liste in json.loads(validees.read_text(encoding="utf-8")).values():
            yield from liste


def licence_acceptee(licence):
    return bool(LICENCES.fullmatch(licence)) or licence == "Portolea"


def preparer(photo, index):
    if not licence_acceptee(photo["licence"]):
        raise ValueError(f'{photo["id"]} : licence « {photo["licence"]} » refusée (D009)')
    sorties = [SORTIE / f'{photo["id"]}-{largeur}.webp' for largeur in LARGEURS]
    if photo["id"] in index and all(s.exists() for s in sorties):
        return
    original = CACHE / f'{photo["id"]}.jpg'
    if not original.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        for attente in (5, 20, 60, None):  # upload.wikimedia.org coupe parfois la connexion : on réessaie
            try:
                subprocess.run(["curl", "-sS", "--fail", "-m", "120", "-A", USER_AGENT, "-o", str(original), photo["fichier"]], check=True)
                time.sleep(1)  # un téléchargement par seconde, sinon 429
                break
            except subprocess.CalledProcessError:
                original.unlink(missing_ok=True)
                if attente is None:
                    raise
                time.sleep(attente)
    image = Image.open(original).convert("RGB")
    SORTIE.mkdir(parents=True, exist_ok=True)
    for largeur, sortie in zip(LARGEURS, sorties):
        copie = image.copy()
        copie.thumbnail((largeur, largeur * 4))  # largeur imposée, sans agrandir
        copie.save(sortie, "WEBP", quality=78, method=6)
    index[photo["id"]] = {"largeur": copie.width, "hauteur": copie.height}
    print(f'{photo["id"]} : {copie.width} × {copie.height}, {sum(s.stat().st_size for s in sorties) // 1024} ko')


if __name__ == "__main__":
    chemin = SORTIE / "index.json"
    index = json.loads(chemin.read_text(encoding="utf-8")) if chemin.exists() else {}
    for photo in photos_declarees():
        preparer(photo, index)
    chemin.write_text(json.dumps(index, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
