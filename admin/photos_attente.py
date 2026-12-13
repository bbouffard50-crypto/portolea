"""Photos envoyées depuis l'admin en ligne (D096, lot 4c), passées par le code du codespace dans l'action « Photos de l'admin ».

Le Worker dépose chaque photo dans data/admin/photos-attente/ : <n>.json {cle, nom, auteur, alt, position, origine, image} et
l'image <n>.img (JPEG réduit par la page, ou le fichier d'origine, HEIC compris). medias.ajouter_photo la copie en JPEG sans
métadonnées, la réduit en WebP (etl/photos.py) et l'ajoute à la galerie, comme dans le codespace. Une photo illisible est écartée
et notée dans data/admin/photos-refusees.jsonl. python3 admin/photos_attente.py
"""
import base64
import json
import sys
import time
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RACINE / "admin"), str(RACINE / "etl"), str(RACINE / "site")]
import medias  # noqa: E402

ATTENTE = RACINE / "data/admin/photos-attente"
REFUSEES = RACINE / "data/admin/photos-refusees.jsonl"


def traiter(dossier=ATTENTE, refusees=REFUSEES):
    """Passe les photos en attente, dans l'ordre d'envoi, puis les retire du dossier ; renvoie (ajoutées, refusées)."""
    faites, refus = 0, 0
    for f in sorted(Path(dossier).glob("*.json")):
        e = json.loads(f.read_text(encoding="utf-8"))
        image = Path(dossier) / e["image"]
        try:
            medias.ajouter_photo(e["cle"], e["nom"], base64.b64encode(image.read_bytes()).decode(), e["auteur"], e.get("alt"),
                                 e.get("position") or "tete", e.get("origine"))
            faites += 1
        except (ValueError, OSError) as err:
            refus += 1
            with open(refusees, "a", encoding="utf-8") as r:
                r.write(json.dumps({"date": time.strftime("%Y-%m-%d %H:%M"), "cle": e["cle"], "nom": e["nom"], "erreur": str(err)},
                                   ensure_ascii=False) + "\n")
        f.unlink()
        image.unlink(missing_ok=True)
    return faites, refus


if __name__ == "__main__":
    faites, refus = traiter()
    print(f"{faites} photo(s) ajoutée(s), {refus} refusée(s)")
