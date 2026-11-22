"""Validation des photos candidates des fiches automatiques (D009 : rien n'est publié sans l'accord du fondateur).

Usage : python3 etl/revue_photos.py page             écrit data/review/photos-revue.html (vignettes intégrées, numérotées)
        python3 etl/revue_photos.py valider 3 17 42  garde toutes les candidates sauf ces numéros, et les ajoute à
                                                     site/contenu/photos-escales.json ; lancer ensuite etl/photos.py
Seules les escales qui n'ont pas encore de photos validées sont proposées : une validation passée n'est jamais
rejouée. Les numéros suivent l'ordre des fiches puis des photos : ils ne changent pas tant que ces fichiers ne changent pas.
"""
import base64
import html
import io
import json
import sys
from pathlib import Path

from PIL import Image

RACINE = Path(__file__).resolve().parent.parent
CANDIDATS = RACINE / "data/review/photos-candidats.json"
VIGNETTES = RACINE / "data/raw/photos/candidats"
PAGE = RACINE / "data/review/photos-revue.html"
VALIDEES = RACINE / "site/contenu/photos-escales.json"


def numerotees():
    """[(numéro, clé du lieu, escale, photo)] dans l'ordre des fiches."""
    tout = json.loads(CANDIDATS.read_text(encoding="utf-8"))
    deja = json.loads(VALIDEES.read_text(encoding="utf-8")) if VALIDEES.exists() else {}
    res = []
    for cle, escale in sorted(tout.items(), key=lambda x: x[1]["fiche"]):
        if cle in deja:
            continue
        for photo in escale["photos"]:
            res.append((len(res) + 1, cle, escale, photo))
    return res


def vignette(photo):
    """Vignette réduite à 240 px, en data URI : la page de validation tient en un fichier."""
    image = Image.open(VIGNETTES / f"{photo['id']}.jpg").convert("RGB")
    image.thumbnail((240, 240))
    tampon = io.BytesIO()
    image.save(tampon, "JPEG", quality=70)
    return "data:image/jpeg;base64," + base64.b64encode(tampon.getvalue()).decode()


def page():
    e = html.escape
    blocs, courant = [], None
    for numero, _, escale, photo in numerotees():
        if escale["fiche"] != courant:
            if courant:
                blocs.append("</ul></section>")
            courant = escale["fiche"]
            blocs.append(f'<section><h2>{e(escale["nom"])}</h2><p class="lieu">{e(courant)}</p><ul>')
        blocs.append(f'<li><figure><img src="{vignette(photo)}" alt="" width="240"><figcaption><b>{numero}</b>'
                     f'<span>{e(photo["titre"])}</span><small>{e(photo["auteur"])} · {e(photo["licence"])} · '
                     f'<a href="{e(photo["page"])}">Commons</a></small></figcaption></figure></li>')
    blocs.append("</ul></section>")
    total = len(numerotees())
    gabarit = (RACINE / "etl/revue_photos.html").read_text(encoding="utf-8")
    PAGE.write_text(gabarit.replace("{{total}}", str(total)).replace("{{blocs}}", "".join(blocs)), encoding="utf-8")
    print(f"{PAGE.relative_to(RACINE)} : {total} photos, {PAGE.stat().st_size / 1e6:.1f} Mo")


def valider(ecartees):
    res = json.loads(VALIDEES.read_text(encoding="utf-8")) if VALIDEES.exists() else {}
    for numero, cle, escale, photo in numerotees():
        if numero in ecartees:
            continue
        res.setdefault(cle, []).append({
            "id": photo["id"], "alt": f"{escale['nom']} : {photo['titre']}", "auteur": photo["auteur"],
            "licence": photo["licence"], "licence_url": photo["licence_url"], "page": photo["page"],
            "fichier": photo["fichier"]})
    VALIDEES.write_text(json.dumps(res, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"{sum(len(v) for v in res.values())} photos validées pour {len(res)} escales")


if __name__ == "__main__":
    page() if sys.argv[1] == "page" else valider({int(n) for n in sys.argv[2:]})
