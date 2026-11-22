"""Trait de côte des Grenadines d'après OpenStreetMap et dessin commun des cartes fixes des fiches.

Trait de côte : © les contributeurs d'OpenStreetMap (ODbL), mis en cache dans data/raw/osm/.
(Ce module dessinait aussi la carte animée de l'ancien accueil, remplacée par la carte des escales.)
"""
import math
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "etl"))
sys.path.insert(0, str(RACINE / "design-system"))
import build_icones as icones  # noqa: E402
import georef_osm  # noqa: E402

CACHE = georef_osm.CACHE / "cotes-grenadines.json"
REQUETE = '[out:json][timeout:120];way["natural"="coastline"](12.30,-61.66,13.13,-60.97);out geom;'


# ---------- Trait de côte ----------

def anneaux(troncons):
    """Raboute les tronçons de côte d'OpenStreetMap en contours fermés (lat, lon)."""
    debuts = {}
    for t in troncons:
        ligne = [(p["lat"], p["lon"]) for p in t.get("geometry", [])]
        if len(ligne) >= 2:
            debuts.setdefault(ligne[0], []).append(ligne)
    fermes = []
    while debuts:
        depart = next(iter(debuts))
        ligne = debuts[depart].pop()
        if not debuts[depart]:
            del debuts[depart]
        while ligne[-1] != ligne[0] and ligne[-1] in debuts:
            bout = ligne[-1]
            suite = debuts[bout].pop()
            if not debuts[bout]:
                del debuts[bout]
            ligne += suite[1:]
        if ligne[-1] == ligne[0] and len(ligne) >= 4:
            fermes.append(ligne)
    return fermes


def simplifier(points, tolerance):
    """Douglas-Peucker sur une ligne ouverte de points (x, y)."""
    garde = [False] * len(points)
    garde[0] = garde[-1] = True
    pile = [(0, len(points) - 1)]
    while pile:
        i, j = pile.pop()
        (x1, y1), (x2, y2) = points[i], points[j]
        dx, dy = x2 - x1, y2 - y1
        norme = math.hypot(dx, dy) or 1e-9
        pire, ecart = None, tolerance
        for k in range(i + 1, j):
            e = abs(dy * (points[k][0] - x1) - dx * (points[k][1] - y1)) / norme
            if e > ecart:
                pire, ecart = k, e
        if pire is not None:
            garde[pire] = True
            pile += [(i, pire), (pire, j)]
    return [p for p, g in zip(points, garde) if g]


def contours(projeter, largeur, hauteur, tolerance):
    """Contours des îles dans un cadre : projetés par `projeter(lat, lon)`, simplifiés. [[(x, y), ...]]"""
    donnees = georef_osm.overpass(REQUETE, CACHE, "cotes-grenadines")
    res = []
    for contour in anneaux(donnees["elements"]):
        pts = [projeter(lat, lon) for lat, lon in contour]
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        if max(xs) < 0 or min(xs) > largeur or max(ys) < 0 or min(ys) > hauteur:
            continue  # hors cadre
        if max(max(xs) - min(xs), max(ys) - min(ys)) < 1.2:
            continue  # rocher plus petit qu'un point à l'écran
        milieu = len(pts) // 2  # un contour fermé se simplifie en deux moitiés
        simple = simplifier(pts[:milieu + 1], tolerance)[:-1] + simplifier(pts[milieu:], tolerance)[:-1]
        if len(simple) >= 3:
            res.append(simple)
    return res


def trace_terre(contours):
    return "".join("M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in c) + "Z" for c in contours)


def pictogramme(nom, taille):
    """Icône Lucide posée dans le SVG de la carte, centrée sur l'origine."""
    d = -taille / 2
    return (f'<svg class="c-picto" x="{d:g}" y="{d:g}" width="{taille:g}" height="{taille:g}" viewBox="0 0 24 24">'
            f'{icones.chemins(nom)}</svg>')
