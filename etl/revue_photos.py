"""Validation des photos candidates des fiches automatiques (D009 : rien n'est publié sans l'accord du fondateur).

Usage : python3 etl/revue_photos.py page             écrit data/review/photos-revue.html (vignettes intégrées, numérotées),
                                                     ou photos-revue-1.html, -2… par tranches de 1 200 photos
        python3 etl/revue_photos.py valider 3 17 42  garde toutes les candidates sauf ces numéros, et les ajoute à
                                                     site/contenu/photos-escales.json ; lancer ensuite etl/photos.py
        python3 etl/revue_photos.py valider photos-validation*.json  même chose depuis le(s) fichier(s) que la page télécharge
                                                     (cases décochées = écartées ; le fondateur préfère les cases aux numéros)
Seules les escales qui n'ont pas encore de photos validées sont proposées, et jamais une photo déjà écartée par le
fondateur (data/review/photos-ecartees.json, remplie par valider) ; avec un fichier de validation, seuls les numéros qu'il
contient sont jugés, les autres restent à valider. Si data/review/photos-preselection.json existe ({clé: [adresses]}),
la page ne propose que ces photos (présélection visuelle, D009 : le fondateur tranche toujours).
Les numéros suivent l'ordre des fiches puis des photos : ils ne changent pas tant que ces fichiers ne changent pas.
"""
import base64
import html
import io
import json
import sys
from pathlib import Path

from PIL import Image

from photos_candidats import vignette_de

RACINE = Path(__file__).resolve().parent.parent
CANDIDATS = RACINE / "data/review/photos-candidats.json"
PAGE = RACINE / "data/review/photos-revue.html"
VALIDEES = RACINE / "site/contenu/photos-escales.json"
ECARTEES = RACINE / "data/review/photos-ecartees.json"
PRESELECTION = RACINE / "data/review/photos-preselection.json"


def lire(chemin, defaut):
    return json.loads(chemin.read_text(encoding="utf-8")) if chemin.exists() else defaut


def numerotees():
    """[(numéro, clé du lieu, escale, photo)] dans l'ordre des fiches."""
    tout = json.loads(CANDIDATS.read_text(encoding="utf-8"))
    deja, ecartees, preselection = lire(VALIDEES, {}), set(lire(ECARTEES, [])), lire(PRESELECTION, None)
    res = []
    for cle, escale in sorted(tout.items(), key=lambda x: x[1]["fiche"]):
        if cle in deja or (preselection is not None and cle not in preselection):
            continue
        for photo in escale["photos"]:
            if photo["fichier"] in ecartees or (preselection is not None and photo["fichier"] not in preselection[cle]):
                continue
            res.append((len(res) + 1, cle, escale, photo))
    return res


def vignette(photo):
    """Vignette réduite à 240 px, en data URI : la page de validation tient en un fichier."""
    image = Image.open(vignette_de(photo)).convert("RGB")
    image.thumbnail((240, 240))
    tampon = io.BytesIO()
    image.save(tampon, "JPEG", quality=70)
    return "data:image/jpeg;base64," + base64.b64encode(tampon.getvalue()).decode()


PAR_PAGE = 1200  # photos par page : au-delà, le fichier (vignettes intégrées) dépasse 15 Mo et Chrome peine


def page():
    """Une page, ou plusieurs (photos-revue-1.html…) quand les photos sont nombreuses ; une escale n'est jamais coupée.
    La numérotation court d'une page à l'autre ; chaque page télécharge son propre fichier de validation."""
    e = html.escape
    sections, courant = [], None
    for numero, _, escale, photo in numerotees():
        if escale["fiche"] != courant:
            courant = escale["fiche"]
            sections.append([f'<section><h2><input type="checkbox" checked class="groupe" title="Toute l’escale"> {e(escale["nom"])}</h2>'
                             f'<p class="lieu">{e(courant)}</p><ul>'])
        sections[-1].append(f'<li><figure><img src="{vignette(photo)}" alt="" width="240"><figcaption>'
                            f'<b><label><input type="checkbox" checked data-n="{numero}"> {numero}</label></b>'
                            f'<span>{e(photo["titre"])}</span><small>{e(photo["auteur"])} · {e(photo["licence"])} · '
                            f'<a href="{e(photo["page"])}">{e(photo.get("source", "Commons, moins de 1,5 km"))}</a></small></figcaption></figure></li>')
    total = len(numerotees())
    pages, taille = [[]], 0
    for s in sections:
        if taille + len(s) - 1 > PAR_PAGE and pages[-1]:
            pages.append([]); taille = 0
        pages[-1].append("".join(s) + "</ul></section>"); taille += len(s) - 1
    gabarit = (RACINE / "etl/revue_photos.html").read_text(encoding="utf-8")
    noms = [PAGE.name] if len(pages) == 1 else [f"{PAGE.stem}-{i}.html" for i in range(1, len(pages) + 1)]
    for i, (nom, blocs) in enumerate(zip(noms, pages)):
        liens = "" if len(pages) == 1 else '<p class="parties">Parties : ' + " · ".join(
            f"<b>{j}</b>" if j == i + 1 else f'<a href="{n}">{j}</a>' for j, n in enumerate(noms, 1)) + "</p>"
        fichier = "photos-validation.json" if len(pages) == 1 else f"photos-validation-{i + 1}.json"
        (PAGE.parent / nom).write_text(gabarit.replace("{{total}}", str(total)).replace("{{parties}}", liens)
                                      .replace("{{fichier}}", fichier).replace("{{blocs}}", "".join(blocs)), encoding="utf-8")
        print(f"{nom} : {sum(b.count('data-n=') for b in blocs)} photos, {(PAGE.parent / nom).stat().st_size / 1e6:.1f} Mo")
    print(f"{total} photos en {len(pages)} page(s)")


def valider(non, jugees=None):
    """Ajoute aux validées toutes les candidates numérotées sauf `non` (mémorisées comme écartées) ; si `jugees` est donné,
    seuls ces numéros sont traités, les autres restent à valider."""
    res, ecartees = lire(VALIDEES, {}), lire(ECARTEES, [])
    for numero, cle, escale, photo in numerotees():
        if jugees is not None and numero not in jugees:
            continue
        if numero in non:
            ecartees.append(photo["fichier"])
            continue
        res.setdefault(cle, []).append({
            "id": photo["id"], "alt": f"{escale['nom']} : {photo['titre']}", "auteur": photo["auteur"],
            "licence": photo["licence"], "licence_url": photo["licence_url"], "page": photo["page"],
            "fichier": photo["fichier"]})
    VALIDEES.write_text(json.dumps(res, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    ECARTEES.write_text(json.dumps(sorted(set(ecartees)), ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
    print(f"{sum(len(v) for v in res.values())} photos validées pour {len(res)} escales, {len(set(ecartees))} écartées mémorisées")


def ecartees(args):
    """(numéros à écarter, numéros jugés ou None) : donnés sur la ligne de commande (tout est jugé), ou lus dans les
    fichiers téléchargés par la page (cases décochées = écartées, seules les pages reçues sont jugées)."""
    if args and all(a.endswith(".json") for a in args):  # un fichier par page de la revue
        choix = [json.loads(Path(a).read_text(encoding="utf-8")) for a in args]
        non = {int(n) for c in choix for n in c["non"]}
        return non, non | {int(n) for c in choix for n in c["oui"]}
    return {int(n) for n in args}, None


if __name__ == "__main__":
    page() if sys.argv[1] == "page" else valider(*ecartees(sys.argv[2:]))
