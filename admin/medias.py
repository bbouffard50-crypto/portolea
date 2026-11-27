"""Photos et vidéos des lieux et des îles, depuis les tableaux de l'admin (D015).

Mêmes fichiers que les planches de validation (etl/revue_photos.py, etl/revue_videos.py) : site/contenu/photos-escales.json
et videos-escales.json, {clé de lieu ou de zone : [...]}. Une photo envoyée par le fondateur (licence « Portolea ») est copiée
en JPEG sans métadonnées (position GPS de l'appareil comprise) dans data/raw/photos/, puis réduite en WebP par
etl/photos.py. Une vidéo s'ajoute par son lien YouTube si son auteur en permet l'intégration (D009) ; trois au plus.
"""
import base64
import io
import json
import re
import subprocess
import tempfile
import uuid
from pathlib import Path

from PIL import Image, ImageOps

try:  # Linux (Codespaces, D081) : pas de sips, pillow-heif ouvre le HEIC de l'iPhone
    import pillow_heif
    pillow_heif.register_heif_opener()
except ImportError:
    pass

import donnees
import fiche_auto
import photos
import videos

MAX_OCTETS = 40 * 1024 * 1024
MAX_VIDEOS = 3  # D009
ID_YOUTUBE = re.compile(r"(?:[?&]v=|youtu\.be/|/shorts/|/embed/|/live/)([A-Za-z0-9_-]{11})|^([A-Za-z0-9_-]{11})$")


def lire(chemin):
    return json.loads(chemin.read_text(encoding="utf-8")) if chemin.exists() else {}


def ecrire(chemin, contenu):
    chemin.write_text(json.dumps(contenu, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def ouvrir_image(brut):
    try:
        image = Image.open(io.BytesIO(brut))
        image.load()
        return image
    except OSError:
        pass
    with tempfile.TemporaryDirectory() as dossier:  # HEIC de l'iPhone : macOS sait le convertir
        source, jpeg = Path(dossier) / "photo", Path(dossier) / "photo.jpg"
        source.write_bytes(brut)
        r = subprocess.run(["sips", "-s", "format", "jpeg", str(source), "--out", str(jpeg)], capture_output=True)
        if r.returncode or not jpeg.exists():
            raise ValueError("Format d'image non reconnu : JPEG, PNG, WebP ou HEIC.")
        image = Image.open(jpeg)
        image.load()
        return image


def ajouter_photo(cle, nom, contenu, auteur, alt, position="tete", origine=None):
    """`contenu` : le fichier en base64 (une URL data: convient). La photo passe en tête de la galerie (`position` « tete »),
    à la fin (« fin ») ou la remplace toute (« seule ») ; `origine` : champs ajoutés à l'entrée (photo d'un avis : `avis_photo`)."""
    auteur = " ".join((auteur or "").split())[:80]
    if not auteur:
        raise ValueError("Indiquez l'auteur de la photo : son nom s'affiche sous la photo.")
    brut = base64.b64decode((contenu or "").split(",", 1)[-1])
    if not brut or len(brut) > MAX_OCTETS:
        raise ValueError("Photo vide ou trop lourde (40 Mo au plus).")
    image = ImageOps.exif_transpose(ouvrir_image(brut)).convert("RGB")  # redressée, sans EXIF
    pid = f"{donnees.slug(nom)[:60]}-n{uuid.uuid4().hex[:6]}"
    photos.CACHE.mkdir(parents=True, exist_ok=True)
    image.save(photos.CACHE / f"{pid}.jpg", "JPEG", quality=92)
    photo = {"id": pid, "alt": " ".join((alt or nom).split())[:160], "auteur": auteur, "licence": "Portolea",
             "licence_url": "", "page": "", "fichier": "", **(origine or {})}
    chemin_index = photos.SORTIE / "index.json"
    index = lire(chemin_index)
    photos.preparer(photo, index)
    ecrire(chemin_index, index)
    toutes = lire(fiche_auto.PHOTOS_VALIDEES)
    liste = toutes.setdefault(cle, [])
    if position == "seule":
        liste[:] = [photo]  # les autres quittent la galerie ; la clé reste, la planche ne les reproposera pas
    elif position == "fin":
        liste.append(photo)
    else:
        liste.insert(0, photo)
    ecrire(fiche_auto.PHOTOS_VALIDEES, toutes)


def ranger_photo(cle, pid, action):
    """« retirer » l'ôte de la galerie (la clé reste : la planche de validation ne la reproposera pas) ;
    « premiere » la met en tête."""
    toutes = lire(fiche_auto.PHOTOS_VALIDEES)
    liste = toutes.get(cle, [])
    photo = next((p for p in liste if p["id"] == pid), None)
    if not photo:
        raise ValueError("Photo inconnue.")
    liste.remove(photo)
    if action == "premiere":
        liste.insert(0, photo)
    toutes[cle] = liste
    ecrire(fiche_auto.PHOTOS_VALIDEES, toutes)


def id_video(lien):
    m = ID_YOUTUBE.search(str(lien or "").strip())
    if not m:
        raise ValueError(f"lien YouTube non reconnu : {lien}")
    return m.group(1) or m.group(2)


def ajouter_video(cle, lien):
    vid = id_video(lien)
    toutes = lire(fiche_auto.VIDEOS_VALIDEES)
    liste = toutes.setdefault(cle, [])
    if any(v["id"] == vid for v in liste):
        raise ValueError("Cette vidéo y est déjà.")
    if len(liste) >= MAX_VIDEOS:
        raise ValueError("Trois vidéos au plus (D009) : retirez-en une d'abord.")
    liste.append(infos_video(vid))
    ecrire(fiche_auto.VIDEOS_VALIDEES, toutes)


def infos_video(vid):
    """L'entrée de videos-escales.json d'une vidéo publique et intégrable (D009), d'après l'API YouTube."""
    try:
        rep = videos.appel("videos", {"part": "snippet,contentDetails,status", "id": vid, "key": videos.cle()})
    except videos.QuotaEpuise:
        raise ValueError("Quota YouTube du jour épuisé : réessayez demain.") from None
    except SystemExit as err:  # etl/videos.py s'arrête sur une clé absente ou un refus de YouTube
        raise ValueError(str(err)) from None
    if not rep.get("items"):
        raise ValueError("Vidéo introuvable ou privée.")
    v = rep["items"][0]
    if v["status"].get("privacyStatus") != "public" or not v["status"].get("embeddable"):
        raise ValueError("Son auteur ne permet pas de l'intégrer à un site (D009).")
    duree = videos.secondes(v["contentDetails"]["duration"])
    s = v["snippet"]
    return {"id": vid, "format": "short" if duree <= 60 else "video", "titre": s["title"],
            "langue": (s.get("defaultAudioLanguage") or s.get("defaultLanguage") or "en")[:2],
            "chaine": s["channelTitle"], "date": s["publishedAt"][:10], "duree": duree}


def retirer_video(cle, vid):
    toutes = lire(fiche_auto.VIDEOS_VALIDEES)
    if not any(v["id"] == vid for v in toutes.get(cle, [])):
        raise ValueError("Vidéo inconnue.")
    toutes[cle] = [v for v in toutes[cle] if v["id"] != vid]
    ecrire(fiche_auto.VIDEOS_VALIDEES, toutes)
