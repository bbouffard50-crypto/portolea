"""Planches de carte dessinées à l'assemblage (D060) depuis le trait de côte des itinéraires (site/contenu/cotes.json,
etl/portes_passage.py --cotes ; © les contributeurs d'OpenStreetMap, ODbL) : l'accueil en pose une sur un mouillage sans photo.

Les anneaux sont donnés en millièmes de degré (lon, lat, lon, lat, …), découpés par tuile : le remplissage du voisin couvre
la couture, le filet n'est donc jamais dessiné (comme itineraire-page.js)."""
import json
import math
from functools import lru_cache
from pathlib import Path

import carte_hero

ICI = Path(__file__).resolve().parent
COTES = ICI / "contenu/cotes.json"


@lru_cache(maxsize=None)
def anneaux():
    """[((ouest, sud, est, nord), [(lat, lon), …])] en degrés."""
    res = []
    for a in json.loads(COTES.read_text(encoding="utf-8"))["anneaux"]:
        pts = [(a[i + 1] / 1000, a[i] / 1000) for i in range(0, len(a) - 1, 2)]
        lats, lons = [p[0] for p in pts], [p[1] for p in pts]
        res.append(((min(lons), min(lats), max(lons), max(lats)), pts))
    return res


def planche(lat, lon, picto="anchor", largeur=400, hauteur=300, demi=2.5 / 60):
    """SVG centré sur (lat, lon), `demi` degrés de latitude de part et d’autre (2,5 milles par défaut) : eau et terre aux
    jetons, repère au centre. Chaîne vide quand aucune côte ne tombe dans le cadre (la planche ne serait que de l'eau)."""
    k = hauteur / (2 * demi)
    kx = k * math.cos(math.radians(lat))
    nord, ouest = lat + demi, lon - largeur / kx / 2
    sud, est = lat - demi, lon + largeur / kx / 2

    def xy(la, lo):
        return (lo - ouest) * kx, (nord - la) * k

    contours = []
    for (o, s, e_, n), pts in anneaux():
        if e_ < ouest or o > est or n < sud or s > nord:
            continue
        projete = [xy(la, lo) for la, lo in pts]
        milieu = len(projete) // 2  # un contour fermé se simplifie en deux moitiés
        simple = carte_hero.simplifier(projete[:milieu + 1], 0.8)[:-1] + carte_hero.simplifier(projete[milieu:], 0.8)[:-1]
        if len(simple) >= 3:
            contours.append(simple)
    if not contours:
        return ""
    return (f'<svg class="h-planche" viewBox="0 0 {largeur} {hauteur}" preserveAspectRatio="xMidYMid slice" aria-hidden="true" '
            f'focusable="false"><rect class="n-carte__eau" width="{largeur}" height="{hauteur}"/>'
            f'<path class="n-carte__terre" d="{carte_hero.trace_terre(contours)}"/>'
            f'<g class="c-marque" transform="translate({largeur // 2} {hauteur // 2})"><circle class="c-marque__fond" r="13"/>'
            f'{carte_hero.pictogramme(picto, 15)}</g></svg>')
