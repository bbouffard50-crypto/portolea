"""Carte animée de l'accueil : les Grenadines d'après OpenStreetMap, un itinéraire en quatre escales.

Trait de côte : © les contributeurs d'OpenStreetMap (ODbL), mis en cache dans data/raw/osm/.
Le tracé relie des points posés à la main : c'est une illustration, pas une route de navigation.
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

# Cadre : 360 × 432 unités (une unité = un pixel sur téléphone), du nord de Bequia au sud de Carriacou.
LARGEUR, HAUTEUR = 360, 432
LAT_N, LAT_S, LON_CENTRE = 13.14, 12.40, -61.31
K = HAUTEUR / (LAT_N - LAT_S)  # unités par degré de latitude
KX = K * math.cos(math.radians((LAT_N + LAT_S) / 2))
LON_O = LON_CENTRE - LARGEUR / KX / 2
TOLERANCE = 0.45  # simplification du trait de côte, en unités
MILLE = K / 60  # une minute de latitude = un mille marin

# Itinéraire : (latitude, longitude[, escale]). Les points sans escale contournent les îles.
ROUTE = [
    (13.0080, -61.2450, "bequia"),      # Admiralty Bay
    (12.9970, -61.3020),                # au large de West Cay
    (12.7150, -61.3720),                # à l'ouest de Canouan
    (12.6325, -61.3680, "cays"),        # à l'ouest de Petit Bateau
    (12.5950, -61.4050, "union"),       # devant Clifton
    (12.5700, -61.4200),                # au sud d'Union
    (12.5400, -61.4700),                # au nord-ouest de Carriacou
    (12.4950, -61.5070),                # à l'ouest de Sandy Island
    (12.4550, -61.5120),                # devant Tyrrel Bay
    (12.4565, -61.4930, "carriacou"),
]
ESCALES = {
    "bequia": {
        "court": "Bequia", "nom": "Admiralty Bay", "zone": "Mouillage · Bequia", "famille": "mouillage", "icone": "anchor",
        "faits": [("layers", "Sable, herbiers par zones"), ("waves", "Ouverte à la houle d’ouest"), ("stamp", "Port d’entrée")],
    },
    "cays": {
        "court": "Tobago Cays", "nom": "Tobago Cays", "zone": "Parc marin · Grenadines", "famille": "regle", "icone": "shield",
        "faits": [("anchor", "Ancre sur sable, zones désignées"), ("coins", "60 XCD par bateau et par 24 h"), ("gauge", "5 nœuds au plus")],
    },
    "union": {
        "court": "Union", "nom": "Clifton Harbour", "zone": "Port d’entrée · Union Island", "famille": "port", "icone": "stamp",
        "faits": [("stamp", "Formalités de sortie avant Carriacou"), ("circle-dot", "Bouées du parc : 60 XCD par 24 h")],
    },
    "carriacou": {
        "court": "Carriacou", "nom": "Tyrrel Bay", "zone": "Mouillage · Carriacou, Grenade", "famille": "mouillage", "icone": "anchor",
        "faits": [("layers", "Sable et herbiers"), ("stamp", "Port d’entrée de la Grenade"), ("hammer", "Deux chantiers, levage jusqu’à 150 t")],
    },
}
MARQUEUR = {"mouillage": "", "port": " n-marqueur--port", "regle": " n-marqueur--regle"}

# Noms portés sur la carte : (texte, latitude, longitude, ancrage).
NOMS_TERRE = [
    ("BEQUIA", 13.018, -61.192, "start"),
    ("MUSTIQUE", 12.878, -61.158, "start"),
    ("CANOUAN", 12.722, -61.296, "start"),
    ("MAYREAU", 12.660, -61.400, "end"),
    ("UNION", 12.612, -61.470, "end"),
    ("CARRIACOU", 12.488, -61.408, "start"),
]
NOMS_EAU = [(("Mer des", "Caraïbes"), 12.830, -61.520), (("Océan", "Atlantique"), 12.700, -61.110)]
PARALLELES, MERIDIENS = [12.5, 12.75, 13.0], [-61.5, -61.25]
LAT_MAX_POINTS = 13.07  # au nord de Bequia, Saint-Vincent n'est pas dessinée : on n'y pointe rien

REPOS, FIN, DEPART = 2.4, 2.2, 0.8  # secondes : à chaque escale, après l'arrivée, avant le départ


def xy(lat, lon):
    return (lon - LON_O) * KX, (LAT_N - lat) * K


def milles(a, b):
    """Distance orthodromique en milles marins entre deux points (lat, lon)."""
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 3440.065 * math.asin(math.sqrt(h))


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


def iles():
    """Contours des îles du cadre, projetés et simplifiés : [[(x, y), ...]]."""
    donnees = georef_osm.overpass(REQUETE, CACHE, "cotes-grenadines")
    res = []
    for contour in anneaux(donnees["elements"]):
        pts = [xy(lat, lon) for lat, lon in contour]
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        if max(xs) < 0 or min(xs) > LARGEUR or max(ys) < 0 or min(ys) > HAUTEUR:
            continue  # hors cadre
        if max(max(xs) - min(xs), max(ys) - min(ys)) < 1.2:
            continue  # rocher plus petit qu'un point à l'écran
        milieu = len(pts) // 2  # un contour fermé se simplifie en deux moitiés
        simple = simplifier(pts[:milieu + 1], TOLERANCE)[:-1] + simplifier(pts[milieu:], TOLERANCE)[:-1]
        if len(simple) >= 3:
            res.append(simple)
    return res


def trace_terre(contours):
    return "".join("M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in c) + "Z" for c in contours)


# ---------- Itinéraire ----------

def dans(point, contour):
    """Le point (x, y) est-il à l'intérieur du contour ?"""
    x, y = point
    dedans = False
    for (x1, y1), (x2, y2) in zip(contour, contour[1:] + contour[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            dedans = not dedans
    return dedans


def se_coupent(a, b, c, d):
    def sens(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    return sens(a, b, c) * sens(a, b, d) < 0 and sens(c, d, a) * sens(c, d, b) < 0


def obstacles(contours, route=None):
    """Tronçons de l'itinéraire qui touchent une île : liste vide si le tracé reste en mer."""
    pts = [xy(p[0], p[1]) for p in (route or ROUTE)]
    res = []
    for i, p in enumerate(pts):
        if any(dans(p, c) for c in contours):
            res.append(f"le point {i} est à terre")
    for i, (a, b) in enumerate(zip(pts, pts[1:])):
        for c in contours:
            if any(se_coupent(a, b, p, q) for p, q in zip(c, c[1:] + c[:1])):
                res.append(f"le tronçon {i}–{i + 1} coupe une île")
                break
    return res


def etapes():
    """[{de, vers, milles}] entre deux escales successives."""
    res, depuis, cumul = [], ROUTE[0], 0.0
    for a, b in zip(ROUTE, ROUTE[1:]):
        cumul += milles(a, b)
        if len(b) > 2:
            res.append({"de": ESCALES[depuis[2]], "vers": ESCALES[b[2]], "milles": cumul})
            depuis, cumul = b, 0.0
    return res


def chronologie():
    """Passages du bateau : [(seconde, x, y, part du tracé parcourue)], et heures d'arrivée et de départ par escale."""
    longueurs = [milles(a, b) for a, b in zip(ROUTE, ROUTE[1:])]
    total = sum(longueurs)
    x, y = xy(*ROUTE[0][:2])
    t, fait = REPOS, 0.0
    passages, arrivees, departs = [(0.0, x, y, 0.0), (t, x, y, 0.0)], [0.0], [t]
    i = 0
    while i < len(longueurs):
        j = i  # tronçons jusqu'à la prochaine escale
        while len(ROUTE[j + 1]) < 3:
            j += 1
        etape = sum(longueurs[i:j + 1])
        duree = max(1.4, etape * 0.12)
        for k in range(i, j + 1):
            t += duree * longueurs[k] / etape
            fait += longueurs[k]
            x, y = xy(*ROUTE[k + 1][:2])
            passages.append((t, x, y, fait / total))
        arrivees.append(t)
        if j + 1 < len(longueurs):
            t += REPOS
            departs.append(t)
            passages.append((t, x, y, fait / total))
        i = j + 1
    passages.append((t + FIN, x, y, 1.0))
    return passages, arrivees, departs


def _images(nom, points, duree, valeur):
    """@keyframes à partir de [(seconde, ...)] ; `valeur` rend la déclaration CSS d'un point."""
    lignes, vu = [], -1.0
    for p in points:
        pct = round(min(100.0, max(0.0, p[0] / duree * 100)), 2)
        if pct <= vu:
            pct = round(vu + 0.01, 2)
        vu = pct
        lignes.append(f"{pct:g}% {{ {valeur(p)} }}")
    return f"@keyframes {nom} {{ " + " ".join(lignes) + " }"


def _fenetre(debut, fin, duree):
    """Opacité : visible de `debut` à `fin` (None = dès le début, jusqu'à la fin), avec un fondu."""
    pts = [(0.0, 1 if debut is None else 0)]
    if debut is not None:
        pts += [(debut, 0), (debut + 0.3, 1)]
    if fin is not None:
        pts += [(fin - 0.05, 1), (fin + 0.2, 0)]
    pts.append((duree, 1 if fin is None else 0))
    return pts


def css_animation():
    """Styles générés : état final (affiché sans animation) puis animation, jouée une fois."""
    passages, arrivees, departs = chronologie()
    duree = passages[-1][0]
    n = len(arrivees)
    x, y = passages[-1][1], passages[-1][2]
    regles = [f".h-bateau {{ transform: translate({x:.1f}px, {y:.1f}px); }}",
              f".h-fiche--{n - 1}, .h-etape--{n}, .h-escale--{n - 1} .h-escale__anneau {{ opacity: 1; }}"]
    images = [
        _images("h-bateau", passages, duree, lambda p: f"transform: translate({p[1]:.1f}px, {p[2]:.1f}px)"),
        _images("h-trace", passages, duree, lambda p: f"stroke-dashoffset: {1 - p[3]:.4f}"),
    ]
    anim = [".h-bateau { animation-name: h-bateau; }", ".h-route--faite { animation-name: h-trace; }"]
    opacite = lambda p: f"opacity: {p[1]}"
    for i in range(n):  # fiche et anneau de l'escale i : de l'arrivée à l'arrivée suivante
        fin = arrivees[i + 1] if i + 1 < n else None
        images.append(_images(f"h-escale-{i}", _fenetre(None if i == 0 else arrivees[i], fin, duree), duree, opacite))
        anim.append(f".h-fiche--{i}, .h-escale--{i} .h-escale__anneau {{ animation-name: h-escale-{i}; }}")
    bilan = arrivees[-1] + 1.2
    fenetres = [(None, departs[0])] + [(departs[i], departs[i + 1] if i + 1 < len(departs) else bilan) for i in range(len(departs))]
    fenetres.append((bilan, None))
    for i, (debut, fin) in enumerate(fenetres):  # pastilles : départ, étapes, bilan
        images.append(_images(f"h-etape-{i}", _fenetre(debut, fin, duree), duree, opacite))
        anim.append(f".h-etape--{i} {{ animation-name: h-etape-{i}; }}")
    cible = ".h-bateau, .h-route--faite, .h-fiche, .h-escale__anneau, .h-etape"
    return "\n".join(
        regles + images
        + ["@media (prefers-reduced-motion: no-preference) {",
           f"  {cible} {{ animation: {duree:.1f}s linear {DEPART}s 1 both; }}"]
        + ["  " + a for a in anim] + ["}"]) + "\n"


# ---------- Rendu ----------

def _pictogramme(nom, taille):
    """Icône Lucide posée dans le SVG de la carte, centrée sur l'origine."""
    d = -taille / 2
    return (f'<svg class="h-picto" x="{d:g}" y="{d:g}" width="{taille:g}" height="{taille:g}" viewBox="0 0 24 24">'
            f'{icones.chemins(nom)}</svg>')


def svg(lieux=()):
    """Le fond de carte et l'itinéraire. `lieux` : enregistrements de la base à pointer sur la carte."""
    contours = iles()
    o = [f'<svg viewBox="0 0 {LARGEUR} {HAUTEUR}" preserveAspectRatio="xMidYMid slice" aria-hidden="true" focusable="false">',
         f'<rect class="n-carte__eau" width="{LARGEUR}" height="{HAUTEUR}"/>', '<g class="h-grille">']
    for lat in PARALLELES:
        y = xy(lat, 0)[1]
        o.append(f'<line x1="0" y1="{y:.1f}" x2="{LARGEUR}" y2="{y:.1f}"/><text x="5" y="{y - 4:.1f}">{_dm(lat)} N</text>')
    for lon in MERIDIENS:
        x = xy(0, lon)[0]
        o.append(f'<line x1="{x:.1f}" y1="0" x2="{x:.1f}" y2="{HAUTEUR}"/>')
    x = xy(0, MERIDIENS[-1])[0]  # un seul méridien étiqueté : l'autre tombe sur Carriacou
    o.append(f'<text x="{x + 4:.1f}" y="{HAUTEUR - 24}">{_dm(-MERIDIENS[-1])} O</text>')
    o.append("</g>")
    for (haut, bas), lat, lon in NOMS_EAU:
        x, y = xy(lat, lon)
        o.append(f'<text class="h-nom-eau" x="{x:.1f}" y="{y:.1f}">{haut}<tspan x="{x:.1f}" dy="15">{bas}</tspan></text>')
    o.append(f'<path class="n-carte__terre" d="{trace_terre(contours)}"/>')
    for texte, lat, lon, ancrage in NOMS_TERRE:
        x, y = xy(lat, lon)
        o.append(f'<text class="h-nom-terre" x="{x:.1f}" y="{y:.1f}" text-anchor="{ancrage}">{texte}</text>')
    escales = [xy(p[0], p[1]) for p in ROUTE if len(p) > 2]
    for lieu in lieux:  # ce que la base contient dans le cadre, hors abords immédiats d'une escale
        if lieu["coord_status"] != "ok" or lieu["type"] not in ("mouillage", "port_marina") or lieu["lat"] > LAT_MAX_POINTS:
            continue
        x, y = xy(lieu["lat"], lieu["lon"])
        if not (4 < x < LARGEUR - 4 and 4 < y < HAUTEUR - 4) or any(math.hypot(x - ex, y - ey) < 17 for ex, ey in escales):
            continue
        if lieu["type"] == "mouillage":
            o.append(f'<circle class="h-point h-point--mouillage" cx="{x:.1f}" cy="{y:.1f}" r="3.2"/>')
        else:
            o.append(f'<rect class="h-point h-point--port" x="{x - 2.8:.1f}" y="{y - 2.8:.1f}" width="5.6" height="5.6" rx="1"/>')
    ex, ey = LARGEUR - 12, HAUTEUR - 26  # échelle : 5 milles
    o.append(f'<g class="h-echelle"><path d="M{ex - 5 * MILLE:.1f} {ey - 3}v3h{5 * MILLE:.1f}v-3"/>'
             f'<text x="{ex - 2.5 * MILLE:.1f}" y="{ey - 5}" text-anchor="middle">5 M</text></g>')
    points = " ".join(f"{x:.1f},{y:.1f}" for x, y in (xy(p[0], p[1]) for p in ROUTE))
    o.append(f'<polyline class="h-route h-route--prevue" points="{points}"/>')
    o.append(f'<polyline class="h-route h-route--faite" points="{points}" pathLength="1"/>')
    for i, p in enumerate(q for q in ROUTE if len(q) > 2):
        e = ESCALES[p[2]]
        x, y = xy(p[0], p[1])
        forme = '<rect class="h-escale__fond" x="-12" y="-12" width="24" height="24" rx="5"/>' if e["famille"] == "port" \
            else '<circle class="h-escale__fond" r="13"/>'
        o.append(f'<g class="h-escale h-escale--{i} h-escale--{e["famille"]}" transform="translate({x:.1f} {y:.1f})">'
                 f'<circle class="h-escale__anneau" r="17"/>{forme}{_pictogramme(e["icone"], 15)}</g>')
    o.append(f'<g class="h-bateau"><circle class="h-bateau__disque" r="10.5"/>{_pictogramme("sailboat", 13)}</g>')
    o.append("</svg>")
    return "".join(o)


def _dm(degres):
    """12.75 -> « 12°45′ »."""
    d = int(degres)
    return f"{d}°{round((degres - d) * 60):02d}′"


def pastilles():
    """Les pastilles d'étape posées en haut de la carte : départ, étapes, bilan."""
    es = etapes()
    o = [f'<p class="h-etape h-etape--0"><b>Départ</b> {ESCALES[ROUTE[0][2]]["nom"]}</p>']
    for i, e in enumerate(es, 1):
        o.append(f'<p class="h-etape h-etape--{i}"><b>Étape {i}</b> {e["de"]["court"]} → {e["vers"]["court"]} · {e["milles"]:.0f} M</p>')
    total = sum(e["milles"] for e in es)
    o.append(f'<p class="h-etape h-etape--{len(es) + 1}"><b>{len(es)} étapes</b> {es[0]["de"]["court"]} → {es[-1]["vers"]["court"]} · {total:.0f} M</p>')
    return "".join(o)


def fiches():
    """Le résumé de chaque escale, tel que la feuille basse de la carte l'affiche."""
    o = []
    for i, p in enumerate(q for q in ROUTE if len(q) > 2):
        e = ESCALES[p[2]]
        faits = "".join(f"<span>{icones.svg(ic)}{texte}</span>" for ic, texte in e["faits"])
        o.append(f'<div class="h-fiche h-fiche--{i} n-lieu n-lieu--plat">'
                 f'<span class="n-marqueur n-marqueur--petit{MARQUEUR[e["famille"]]}">{icones.svg(e["icone"])}</span>'
                 f'<span><span class="n-lieu__nom">{e["nom"]}</span><span class="n-lieu__zone">{e["zone"]}</span>'
                 f'<span class="n-lieu__faits">{faits}</span></span></div>')
    return "".join(o)


def icones_utilisees():
    noms = {"sailboat"}
    for e in ESCALES.values():
        noms.add(e["icone"])
        noms.update(ic for ic, _ in e["faits"])
    return noms
