"""Graphe de navigation des itinéraires (D040, docs/ITINERAIRE.md §6-7) : portes de passage et arêtes en eau libre.

Usage : .venv/bin/python etl/portes_passage.py            calcule et écrit site/contenu/passages.json (Antilles)
        .venv/bin/python etl/portes_passage.py --bassin B calcule le graphe d'un autre bassin (D116) : passages-B.json
        .venv/bin/python etl/portes_passage.py A B        route et distance entre deux lieux (morceaux de nom ou de clé)
Le trait de côte vient de la couche « earth » des fonds de carte déjà découpés (etl/fond_carte.py, © contributeurs
OpenStreetMap, ODbL, schéma Protomaps) : la zone entière au zoom 7, puis les abords des escales au zoom ZOOM_FIN.
Il est tramé en cases de MAILLE degrés ; les portes sont les angles saillants des côtes, repoussés de LARGE milles au large ;
deux points sont reliés quand la ligne droite ne touche aucune case de terre. Le plus court chemin dans ce graphe est la
distance par la mer. Récifs, hauts-fonds et dangers isolés ne sont pas connus : une route n'est pas une route de navigation
(CLAUDE.md §8). Corrections à la main : data/raw/passages/corrections.csv (porte ajoutée, mur infranchissable).
"""
import csv
import gzip
import heapq
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "site"))
CARTES = RACINE / "site/assets/carte"
CORRECTIONS = RACINE / "data/raw/passages/corrections.csv"
SORTIE = RACINE / "site/contenu/passages.json"
COTES = RACINE / "site/contenu/cotes.json"  # contours de terre des planches de l'itinéraire (--cotes)
# Archives qui ne sont pas des abords d'escales : fonds des bassins (lus au zoom 7), monde et relief (D116).
FONDS = ("antilles", "atlantique", "mediterranee", "ocean-indien", "pacifique", "monde", "terre", "nuages", "relief-mer", "relief-terre")

EMPRISE = (-86.0, 9.0, -58.5, 28.0)  # ouest, sud, est, nord : celle de la carte « antilles »
MAILLE = 0.003  # degrés par case, environ 0,18 mille
ZOOM_FIN = 11  # zoom lu dans les archives d'escales (une unité de tuile ≈ 5 m)
MILLE = 1 / 60  # degrés de latitude
LARGE = 0.6  # milles : distance des portes à l'angle de côte
TOLERANCE = 0.15  # milles : simplification des côtes avant de chercher les angles
ANGLE_MIN = 20  # degrés : en dessous, la côte ne tourne pas assez pour faire une porte
# Paliers (portée en milles, côté en degrés de la case qui ne garde qu'une porte) : toutes les portes se relient de près,
# une porte par case de 3 milles jusqu'à 40 milles, une par case de 12 milles jusqu'à 130 milles (une nuit en mer).
PALIERS = ((10, 0), (40, 0.05), (130, 0.2))
# Arêtes du large (traversées de plusieurs jours, D062) : au-delà du dernier palier et jusqu'à TRAVERSEE milles, entre les
# sorties vers le large des lieux (une par case de COTE_SORTIE degré : des escales voisines partagent la leur) et les portes
# les plus aiguës (une par case de COTE_LARGE degré) ; une arête qu'un trajet en deux arêtes remplace à DETOUR_LARGE près
# disparaît. Sans elles, Le Marin - Los Roques suivait les îles de 130 milles en 130 milles : 456 milles par Los Testigos,
# La Blanquilla et La Orchila, pour 372 en ligne droite.
TRAVERSEE, COTE_LARGE, COTE_SORTIE, DETOUR_LARGE = 700, 1.0, 0.25, 1.01
DETOUR = 1.003  # une arête disparaît quand deux arêtes plus courtes font le même trajet à 0,3 % près
ACCES_MAX = 3.0  # milles : au-delà, un lieu à terre sur la trame n'est pas relié
RACCORD = 4.0  # milles : une poche fermée sur la trame (port derrière une passe étroite) se relie au nœud le plus proche
VENT = (70, 90, 110)  # caps vers lesquels on cherche une terre au vent (alizé)
FETCH = 10  # milles : une terre plus proche au vent abrite de la mer du large
ISTHME, TOUR = 0.5, 5.0  # km : une arête qui coupe une bande de terre d'au plus ISTHME km, qu'on contourne par plus de TOUR
# km de côte (et 10 fois sa largeur), est refusée. La trame de MAILLE degrés (environ 225 m) ne voit pas un isthme plus étroit
# qu'une case : Groix - La Trinité traversait l'isthme de Penthièvre (30/12). Les passes et canaux sont de la mer au trait de
# côte vectoriel, donc restent ouverts ; une jetée effleurée se contourne de près et ne compte pas.
MASSIF = 3  # milles de terre au vent : au-delà, la terre coupe aussi le vent (île large, donc haute le plus souvent)


def milles(a, b):
    """Distance orthodromique en milles entre deux (lon, lat)."""
    la, lb = math.radians(a[1]), math.radians(b[1])
    h = math.sin((lb - la) / 2) ** 2 + math.cos(la) * math.cos(lb) * math.sin(math.radians(b[0] - a[0]) / 2) ** 2
    return 2 * 3440.065 * math.asin(math.sqrt(h))


# --- Tuiles vectorielles : juste ce qu'il faut du format Mapbox Vector Tile pour lire les polygones d'une couche ---

def _varint(b, i):
    n = s = 0
    while True:
        c = b[i]
        i += 1
        n |= (c & 127) << s
        s += 7
        if c < 128:
            return n, i


def _champs(b):
    i = 0
    while i < len(b):
        cle, i = _varint(b, i)
        genre = cle & 7
        if genre == 0:
            v, i = _varint(b, i)
        elif genre == 2:
            n, i = _varint(b, i)
            v, i = b[i:i + n], i + n
        else:
            n = 4 if genre == 5 else 8
            v, i = b[i:i + n], i + n
        yield cle >> 3, v


def polygones_tuile(octets, couche="earth"):
    """[(étendue, [anneaux])] : un élément par polygone de la couche, anneaux en coordonnées de tuile."""
    sortie = []
    for n, v in _champs(octets):
        if n != 3:
            continue
        nom, elements, etendue = None, [], 4096
        for n2, v2 in _champs(v):
            if n2 == 1:
                nom = v2.decode()
            elif n2 == 2:
                elements.append(v2)
            elif n2 == 5:
                etendue = v2
        if nom != couche:
            continue
        for e in elements:
            genre, geometrie = 0, b""
            for n3, v3 in _champs(e):
                if n3 == 3:
                    genre = v3
                elif n3 == 4:
                    geometrie = v3
            if genre == 3:
                sortie.append((etendue, _anneaux(geometrie)))
    return sortie


def _anneaux(geometrie):
    entiers, i = [], 0
    while i < len(geometrie):
        v, i = _varint(geometrie, i)
        entiers.append(v)
    anneaux, x, y, i = [], 0, 0, 0
    while i < len(entiers):
        commande, nombre = entiers[i] & 7, entiers[i] >> 3
        i += 1
        if commande == 7:
            continue
        if commande == 1:
            anneaux.append([])
        for _ in range(nombre):
            dx, dy = entiers[i], entiers[i + 1]
            i += 2
            x += (dx >> 1) ^ -(dx & 1)
            y += (dy >> 1) ^ -(dy & 1)
            anneaux[-1].append((x, y))
    return [a for a in anneaux if len(a) >= 3]


def tuile_de(lon, lat, z):
    n = 2 ** z
    return int((lon + 180) / 360 * n), int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n)


def lonlat(z, x, y, px, py, etendue):
    n = 2 ** z
    return ((x + px / etendue) / n * 360 - 180,
            math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (y + py / etendue) / n)))))


def lire_archive(chemin, z, emprise=EMPRISE):
    """Polygones de terre d'une archive au zoom z : [(z, x, y, [anneaux de (lon, lat, dans la tuile)])]."""
    from pmtiles.reader import MmapSource, Reader
    with open(chemin, "rb") as f:
        lecteur = Reader(MmapSource(f))
        en_tete = lecteur.header()
        if not en_tete["min_zoom"] <= z <= en_tete["max_zoom"]:
            return []
        ouest, sud = max(emprise[0], en_tete["min_lon_e7"] / 1e7), max(emprise[1], en_tete["min_lat_e7"] / 1e7)
        est, nord = min(emprise[2], en_tete["max_lon_e7"] / 1e7), min(emprise[3], en_tete["max_lat_e7"] / 1e7)
        (x0, y0), (x1, y1) = tuile_de(ouest, nord, z), tuile_de(est, sud, z)
        sortie = []
        for x in range(x0, x1 + 1):
            for y in range(y0, y1 + 1):
                octets = lecteur.get(z, x, y)
                if not octets:
                    continue
                polys = [[[lonlat(z, x, y, px, py, etendue) + (0 <= px <= etendue and 0 <= py <= etendue,) for px, py in a]
                          for a in anneaux] for etendue, anneaux in polygones_tuile(gzip.decompress(octets))]
                sortie.append((z, x, y, polys))
        return sortie


def continu(lon, emprise):
    """Longitude ramenée dans le cadre continu d'une emprise qui franchit l'antiméridien (Pacifique : 110 → 215)."""
    return lon + 360 if emprise[2] > 180 and lon < emprise[0] else lon


def lire(chemin, z, emprise=EMPRISE):
    """lire_archive, aussi pour une emprise qui franchit l'antiméridien : ses deux moitiés, longitudes dans le cadre continu."""
    if emprise[2] <= 180:
        return lire_archive(chemin, z, emprise)
    ouest, sud, est, nord = emprise
    sortie = lire_archive(chemin, z, (ouest, sud, 180, nord))
    for z_, x, y, polys in lire_archive(chemin, z, (-180, sud, est - 360, nord)):
        sortie.append((z_, x, y, [[[(lon + 360, lat, d) for lon, lat, d in a] for a in p] for p in polys]))
    return sortie


# --- Trame terre / mer ---

class Trame:
    def __init__(self, emprise=EMPRISE, maille=MAILLE):
        self.ouest, self.sud, self.est, self.nord = emprise
        self.maille = maille
        self.l = int(round((self.est - self.ouest) / maille))
        self.h = int(round((self.nord - self.sud) / maille))
        self.c = bytearray(self.l * self.h)
        self.isthmes = None  # Isthmes : terre vectorielle, posée par tramer()

    def case(self, lon, lat):
        return (lon - self.ouest) / self.maille, (lat - self.sud) / self.maille

    def terre(self, lon, lat):
        i, j = int((lon - self.ouest) / self.maille), int((lat - self.sud) / self.maille)
        return 0 <= i < self.l and 0 <= j < self.h and self.c[j * self.l + i] == 1

    def _lignes(self, anneaux):
        """{rangée : abscisses où le contour coupe la ligne des centres de case}."""
        coupes = defaultdict(list)
        for a in anneaux:
            pts = [self.case(p[0], p[1]) for p in a]
            for (xa, ya), (xb, yb) in zip(pts, pts[1:] + pts[:1]):
                if ya == yb:
                    continue
                if ya > yb:
                    xa, ya, xb, yb = xb, yb, xa, ya
                pente = (xb - xa) / (yb - ya)
                for j in range(max(0, math.ceil(ya - 0.5)), min(self.h - 1, math.ceil(yb - 0.5) - 1) + 1):
                    coupes[j].append(xa + (j + 0.5 - ya) * pente)
        return coupes

    def remplir(self, anneaux, valeur=1):
        """Marque les cases dont le centre est dans le polygone (extérieur et trous, règle pair-impair)."""
        for j, xs in self._lignes(anneaux).items():
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                i0, i1 = max(0, math.ceil(xs[k] - 0.5)), min(self.l - 1, math.ceil(xs[k + 1] - 0.5) - 1)
                if i1 >= i0:
                    self.c[j * self.l + i0:j * self.l + i1 + 1] = bytes([valeur]) * (i1 - i0 + 1)

    def vider(self, ouest, sud, est, nord):
        """Remet à l'eau un rectangle, avant de le retramer avec des côtes plus fines."""
        (i0, j0), (i1, j1) = self.case(ouest, sud), self.case(est, nord)
        i0, i1 = max(0, math.ceil(i0 - 0.5)), min(self.l - 1, math.ceil(i1 - 0.5) - 1)
        for j in range(max(0, math.ceil(j0 - 0.5)), min(self.h - 1, math.ceil(j1 - 0.5) - 1) + 1):
            if i1 >= i0:
                self.c[j * self.l + i0:j * self.l + i1 + 1] = bytes(i1 - i0 + 1)

    def mur(self, a, b):
        """Segment infranchissable (récif, pont fermé) : ses cases deviennent de la terre."""
        (xa, ya), (xb, yb) = self.case(*a), self.case(*b)
        n = int(max(abs(xb - xa), abs(yb - ya)) * 2) + 1
        for k in range(n + 1):
            i, j = int(xa + (xb - xa) * k / n), int(ya + (yb - ya) * k / n)
            if 0 <= i < self.l and 0 <= j < self.h:
                self.c[j * self.l + i] = 1

    def blocs(self, pas=8):
        """Trame grossière : 1 quand le bloc ou l'un de ses voisins contient de la terre. Sert à écarter vite la haute mer."""
        self.pas, self.lb, self.hb = pas, self.l // pas + 1, self.h // pas + 1
        pleins = bytearray(self.lb * self.hb)
        terre = b"\x01"
        for j in range(self.h):
            ligne, jb = self.c[j * self.l:(j + 1) * self.l], (j // pas) * self.lb
            i = ligne.find(terre)
            while i >= 0:
                pleins[jb + i // pas] = 1
                i = ligne.find(terre, (i // pas + 1) * pas)
        self.b = bytearray(self.lb * self.hb)
        for jb in range(self.hb):
            for ib in range(self.lb):
                if pleins[jb * self.lb + ib]:
                    for v in range(max(0, jb - 1), min(self.hb, jb + 2)):
                        self.b[v * self.lb + max(0, ib - 1):v * self.lb + min(self.lb, ib + 2)] = b"\x01" * (min(self.lb, ib + 2) - max(0, ib - 1))

    def libre(self, a, b):
        """Vrai quand le segment a-b ne touche aucune case de terre ni ne sort de l'emprise."""
        (xa, ya), (xb, yb) = self.case(*a), self.case(*b)
        if not (0 <= xa < self.l and 0 <= xb < self.l and 0 <= ya < self.h and 0 <= yb < self.h):
            return False
        longueur = max(abs(xb - xa), abs(yb - ya))
        pas, lb, blocs = self.pas, self.lb, self.b
        n = int(longueur / (pas / 2)) + 1
        dx, dy = (xb - xa) / n, (yb - ya) / n
        if any(blocs[int((ya + dy * k) / pas) * lb + int((xa + dx * k) / pas)] for k in range(n + 1)):
            n = int(longueur * 2) + 1
            dx, dy, l, c = (xb - xa) / n, (yb - ya) / n, self.l, self.c
            if any(c[int(ya + dy * k) * l + int(xa + dx * k)] for k in range(n + 1)):
                return False
        return self.isthmes is None or self.isthmes.libre(a, b)

    def au_vent(self, p):
        """(exposé, déventé) pour le point p, d'après la terre rencontrée sur FETCH milles vers chacun des caps au vent :
        exposé à la mer du large quand moins de deux caps touchent terre ; déventé quand deux caps au moins traversent
        MASSIF milles de terre (un îlot ou un récif calment la mer sans couper le vent)."""
        pas = self.maille / 2
        touches = massifs = 0
        for cap in VENT:
            r = math.radians(cap)
            dx, dy = pas * math.sin(r) / math.cos(math.radians(p[1])), pas * math.cos(r)
            terre = sum(self.terre(p[0] + dx * k, p[1] + dy * k) for k in range(1, int(FETCH * MILLE / pas) + 1))
            touches += terre > 0
            massifs += terre * pas / MILLE >= MASSIF
        return touches < 2, massifs >= 2


def tramer(trame, cartes=CARTES, journal=print, fond="antilles"):
    """Remplit la trame et rend les anneaux de côte (lon, lat, dans la tuile) : zoom 7 partout (archive `fond`), ZOOM_FIN
    autour des escales."""
    anneaux, fines = [], set()
    emprise = (trame.ouest, trame.sud, trame.est, trame.nord)
    for chemin in sorted(cartes.glob("*.pmtiles")):
        if chemin.stem not in FONDS and not chemin.stem.startswith("relief-"):
            for z, x, y, polys in lire(chemin, ZOOM_FIN, emprise):
                if (x, y) not in fines:
                    fines.add((x, y))
                    anneaux.append((z, x, y, polys))
    grosses = lire(cartes / f"{fond}.pmtiles", 7, emprise)
    for _, _, _, polys in grosses:
        for p in polys:
            trame.remplir(p)
    for z, x, y, polys in anneaux:
        ouest, nord = lonlat(z, x, y, 0, 0, 1)[:2]
        est, sud = lonlat(z, x + 1, y + 1, 0, 0, 1)[:2]
        trame.vider(continu(ouest, emprise), sud, continu(est, emprise), nord)
    for _, _, _, polys in anneaux:
        for p in polys:
            trame.remplir(p)
    journal(f"trame {trame.l} × {trame.h}, {len(grosses)} tuiles au zoom 7, {len(fines)} au zoom {ZOOM_FIN}")
    trame.isthmes = Isthmes(terres_vecteur(anneaux, grosses, emprise))
    # Côtes pour les portes : les tuiles fines là où elles existent, les grosses ailleurs.
    cotes = [a for _, _, _, polys in anneaux for p in polys for a in p]
    for _, _, _, polys in grosses:
        for p in polys:
            for a in p:
                cotes.append([(lon, lat, dedans and tuile_de(lon - 360 if lon > 180 else lon, lat, ZOOM_FIN) not in fines)
                              for lon, lat, dedans in a])
    return cotes


class Isthmes:
    """Terre au trait de côte vectoriel (polygones des tuiles, pair-impair comme la trame) : refuse les arêtes qui coupent un
    isthme trop étroit pour la trame (voir ISTHME, TOUR)."""

    def __init__(self, terres):
        from shapely.strtree import STRtree
        self.terres = [t for t in terres if not t.is_empty]
        self.arbre = STRtree(self.terres)

    def libre(self, a, b):
        from shapely.geometry import LineString
        ligne = LineString([a[:2], b[:2]])
        for i in self.arbre.query(ligne):
            t = self.terres[i]
            if not t.intersects(ligne):
                continue
            x = t.intersection(ligne)
            for m in getattr(x, "geoms", [x]):
                if m.geom_type == "LineString" and 1e-5 < m.length <= ISTHME / 111 and self.tour(m) > max(TOUR / 111, 10 * m.length):
                    return False
        return True

    def tour(self, m):
        """Degrés de côte du plus court tour entre l'entrée et la sortie du morceau de ligne m dans la terre ; infini quand le
        tour sort de la zone regardée (0,15 degré autour), 0 quand l'entrée et la sortie ne sont pas sur un même anneau."""
        from shapely.geometry import Point
        from shapely.ops import substring, unary_union
        zone = m.buffer(0.15).envelope
        proches = [self.terres[i] for i in self.arbre.query(zone)]
        terre = unary_union([t.intersection(zone).buffer(1e-7) for t in proches])
        a, b = Point(m.coords[0]), Point(m.coords[-1])
        meilleur = None
        for c in getattr(terre, "geoms", [terre]):
            if c.geom_type != "Polygon" or c.distance(a) > 1e-6:
                continue
            for anneau in [c.exterior] + list(c.interiors):
                if anneau.distance(a) > 1e-6 or anneau.distance(b) > 1e-6:
                    continue
                da, db = sorted((anneau.project(a), anneau.project(b)))
                for arc in (substring(anneau, da, db), unary_union([substring(anneau, db, anneau.length), substring(anneau, 0, da)])):
                    long = arc.length if arc.distance(zone.exterior) > 1e-6 else math.inf
                    meilleur = long if meilleur is None else min(meilleur, long)
        return meilleur or 0


def terres_vecteur(fines, grosses, emprise):
    """Polygones de terre des tuiles (pair-impair), les grosses tuiles privées des cases des fines."""
    from shapely.geometry import Polygon, box
    from shapely.ops import unary_union

    def terre(anneaux):
        g = None
        for a in anneaux:
            if len(a) >= 3:
                r = Polygon([q[:2] for q in a]).buffer(0)
                g = r if g is None else g.symmetric_difference(r)
        return g

    sortie, cases = [], []
    for z, x, y, polys in fines:
        ouest, nord = lonlat(z, x, y, 0, 0, 1)[:2]
        est, sud = lonlat(z, x + 1, y + 1, 0, 0, 1)[:2]
        cases.append(box(continu(ouest, emprise), sud, continu(est, emprise), nord))
        sortie += [t for t in map(terre, polys) if t is not None]
    fin = unary_union(cases) if cases else None
    for _, _, _, polys in grosses:
        for t in map(terre, polys):
            if t is not None:
                sortie.append(t.difference(fin) if fin is not None and t.intersects(fin) else t)
    return sortie


# --- Portes : angles saillants des côtes, repoussés au large ---

def simplifier(points, tolerance):
    """Douglas-Peucker sur une liste de (lon, lat, …), tolérance en degrés ; premier et dernier points gardés."""
    if len(points) < 3:
        return list(points)
    garde = [False] * len(points)
    garde[0] = garde[-1] = True
    pile = [(0, len(points) - 1)]
    while pile:
        d, f = pile.pop()
        (xa, ya), (xb, yb) = points[d][:2], points[f][:2]
        vx, vy = xb - xa, yb - ya
        norme = math.hypot(vx, vy)
        pire, ecart = None, tolerance
        for k in range(d + 1, f):
            e = (abs((points[k][0] - xa) * vy - (points[k][1] - ya) * vx) / norme if norme  # anneau fermé : extrémités confondues
                 else math.hypot(points[k][0] - xa, points[k][1] - ya))
            if e > ecart:
                pire, ecart = k, e
        if pire is not None:
            garde[pire] = True
            pile += [(d, pire), (pire, f)]
    return [p for p, g in zip(points, garde) if g]


def portes(cotes, trame):
    """[(lon, lat, (ux, uy), (vx, vy))] : la porte et les directions des deux côtes qui se rejoignent à son angle
    (None quand un voisin sort de la tuile : la côte continue dans la tuile d'à côté)."""
    sortie, vues = [], set()
    for anneau in cotes:
        a = simplifier(anneau + anneau[:1], TOLERANCE * MILLE)[:-1]
        if len(a) < 3:
            continue
        for k, (lon, lat, dedans) in enumerate(a):
            if not dedans:
                continue
            avant, apres = a[k - 1], a[(k + 1) % len(a)]
            echelle = math.cos(math.radians(lat))
            u = ((avant[0] - lon) * echelle, avant[1] - lat)
            v = ((apres[0] - lon) * echelle, apres[1] - lat)
            nu, nv = math.hypot(*u), math.hypot(*v)
            if not nu or not nv:
                continue
            u, v = (u[0] / nu, u[1] / nu), (v[0] / nv, v[1] / nv)
            bx, by = u[0] + v[0], u[1] + v[1]
            nb = math.hypot(bx, by)
            if nb < 2 * math.sin(math.radians(ANGLE_MIN) / 2):  # côte presque droite
                continue
            q = (lon - LARGE * MILLE * bx / nb / echelle, lat - LARGE * MILLE * by / nb)
            cle = (round(q[0] / (2 * trame.maille)), round(q[1] / (2 * trame.maille)))
            if cle in vues or trame.terre(*q) or not trame.ouest < q[0] < trame.est or not trame.sud < q[1] < trame.nord:
                continue
            vues.add(cle)
            sortie.append((q[0], q[1], u if avant[2] else None, v if apres[2] else None))
    return sortie


def tangente(noeud, autre):
    """Vrai quand la droite noeud-autre longe l'angle de côte de la porte sans y entrer : les deux côtes sont du même côté."""
    _, _, u, v = noeud
    if u is None or v is None:
        return True
    dx, dy = (autre[0] - noeud[0]) * math.cos(math.radians(noeud[1])), autre[1] - noeud[1]
    n = math.hypot(dx, dy) or 1e-12
    s, t = (dx * u[1] - dy * u[0]) / n, (dx * v[1] - dy * v[0]) / n
    return s * t >= 0 or min(abs(s), abs(t)) < 0.2


# --- Lieux : point d'accès en eau libre ---

def acces(trame, lon, lat):
    """Le point lui-même s'il est à l'eau, sinon le centre de la case d'eau la plus proche à moins d'ACCES_MAX milles."""
    if not trame.terre(lon, lat):
        return lon, lat
    i0, j0 = int((lon - trame.ouest) / trame.maille), int((lat - trame.sud) / trame.maille)
    rayon = int(ACCES_MAX * MILLE / trame.maille) + 1
    mieux, pres = None, None
    for r in range(1, rayon + 1):
        if pres is not None and r > pres:
            break
        for i in range(i0 - r, i0 + r + 1):
            for j in (j0 - r, j0 + r) if abs(i - i0) < r else range(j0 - r, j0 + r + 1):
                if 0 <= i < trame.l and 0 <= j < trame.h and not trame.c[j * trame.l + i]:
                    d = math.hypot(i - i0, j - j0)
                    if pres is None or d < pres:
                        pres, mieux = d, (trame.ouest + (i + 0.5) * trame.maille, trame.sud + (j + 0.5) * trame.maille)
    return mieux if mieux and milles((lon, lat), mieux) <= ACCES_MAX else None


def degager(trame, p, rayon=LARGE):
    """Point à `rayon` milles de p vers le large, dans la direction moyenne des caps libres ; p s'il est déjà en eau libre
    ou enfermé. Un mouillage collé à la côte ne voit que le long du rivage : ce point lui ouvre les routes du large."""
    echelle = math.cos(math.radians(p[1]))
    for r in (rayon, rayon / 2):
        caps = [(math.sin(a), math.cos(a)) for a in (math.pi * k / 8 for k in range(16))]
        libres = [(x, y) for x, y in caps if trame.libre(p, (p[0] + r * MILLE * x / echelle, p[1] + r * MILLE * y))]
        if len(libres) == len(caps):
            return p
        sx, sy = sum(x for x, _ in libres), sum(y for _, y in libres)
        norme = math.hypot(sx, sy)
        if norme > 1e-6:
            q = (p[0] + r * MILLE * sx / norme / echelle, p[1] + r * MILLE * sy / norme)
            if trame.libre(p, q):
                return q
    return p


# --- Arêtes ---

def choisir(noeuds, terminaux, cote):
    """Nœuds d'un palier : tous si cote = 0, sinon les lieux, les portes ajoutées à la main et, par case de `cote` degrés,
    la porte à l'angle le plus aigu (une pointe d'île plutôt qu'un pli de la côte)."""
    if not cote:
        return list(range(len(noeuds)))
    garde, cases = [], {}
    for n, (lon, lat, u, v) in enumerate(noeuds):
        if n in terminaux or (u is None and v is None):
            garde.append(n)
            continue
        aigu = math.hypot(u[0] + v[0], u[1] + v[1]) if u and v else 0
        case = (int(lon / cote), int(lat / cote))
        if case not in cases or aigu > cases[case][0]:
            cases[case] = (aigu, n)
    return sorted(garde + [n for _, n in cases.values()])


def relier(noeuds, trame, terminaux=frozenset(), paliers=PALIERS):
    """{(a, b)} pour a < b : paires à portée, tangentes aux portes et libres de terre. Un terminal (lieu) n'a pas d'angle.
    Chaque palier (portée en milles, côté de case) relie moins de portes sur de plus longues distances."""
    aretes, deja = set(), 0
    for portee, cote in paliers:
        haut, large = portee * MILLE, portee * MILLE / math.cos(math.radians(max(abs(trame.nord), abs(trame.sud))))
        grille = defaultdict(list)
        actifs = choisir(noeuds, terminaux, cote)
        for n in actifs:
            grille[(int(noeuds[n][0] / large), int(noeuds[n][1] / haut))].append(n)
        for a in actifs:
            p = noeuds[a]
            cx, cy = int(p[0] / large), int(p[1] / haut)
            for vx in (cx - 1, cx, cx + 1):
                for vy in (cy - 1, cy, cy + 1):
                    for b in grille.get((vx, vy), ()):
                        q = noeuds[b]
                        if b <= a or abs(q[1] - p[1]) > haut or not deja < milles(p, q) <= portee:
                            continue
                        if a not in terminaux and not tangente(p, q):
                            continue
                        if b not in terminaux and not tangente(q, p):
                            continue
                        if trame.libre(p[:2], q[:2]):
                            aretes.add((a, b))
        deja = portee
    return aretes


def au_large(noeuds, trame, terminaux=frozenset(), depuis=PALIERS[-1][0], portee=TRAVERSEE, cote=COTE_LARGE, sortie=COTE_SORTIE):
    """{(a, b)} pour a < b : arêtes de plus de `depuis` milles et jusqu'à `portee`, libres de terre, entre les sorties vers
    le large des lieux et les portes ajoutées à la main (une par case de `sortie` degrés), et les portes les plus aiguës (une
    par case de `cote` degrés, tangentes) : une traversée de plusieurs jours va droit, de la sortie d'un port à l'entrée d'un
    autre. Pas depuis les lieux eux-mêmes."""
    sorties, cases = {}, {}
    for n, (lon, lat, u, v) in enumerate(noeuds):
        if n in terminaux:
            continue
        if u is None or v is None:
            sorties.setdefault((math.floor(lon / sortie), math.floor(lat / sortie)), n)
            continue
        aigu, case = math.hypot(u[0] + v[0], u[1] + v[1]), (math.floor(lon / cote), math.floor(lat / cote))
        if case not in cases or aigu > cases[case][0]:
            cases[case] = (aigu, n)
    actifs = sorted(set(sorties.values()) | {n for _, n in cases.values()})
    return {(a, b) for i, a in enumerate(actifs) for b in actifs[i + 1:]
            if depuis < milles(noeuds[a], noeuds[b]) <= portee and tangente(noeuds[a], noeuds[b])
            and tangente(noeuds[b], noeuds[a]) and trame.libre(noeuds[a][:2], noeuds[b][:2])}


def elaguer(noeuds, aretes, detour=DETOUR):
    """Retire, des plus longues aux plus courtes, les arêtes qu'un trajet en deux arêtes remplace à `detour` près."""
    voisins = defaultdict(dict)
    for a, b in aretes:
        voisins[a][b] = voisins[b][a] = milles(noeuds[a], noeuds[b])
    for a, b in sorted(aretes, key=lambda e: -voisins[e[0]][e[1]]):
        d = voisins[a][b]
        petit, grand = (voisins[a], voisins[b]) if len(voisins[a]) < len(voisins[b]) else (voisins[b], voisins[a])
        if any(c in grand and dc + grand[c] <= d * detour for c, dc in petit.items()):
            del voisins[a][b], voisins[b][a]
    return voisins


def exposition(trame, a, b):
    """(exposé, déventé) en dixièmes de l'arête : part ouverte à la mer du large (10 = canal entre deux îles) et part
    sous le vent d'une terre large, où le vent tombe. Le reste est abrité de la mer mais garde le vent."""
    n = max(1, int(milles(a, b) / 1.5))
    etats = [trame.au_vent((a[0] + (b[0] - a[0]) * (k + 0.5) / n, a[1] + (b[1] - a[1]) * (k + 0.5) / n)) for k in range(n)]
    return round(10 * sum(e for e, _ in etats) / n), round(10 * sum(d and not e for e, d in etats) / n)


def composantes(voisins, n):
    vus, groupes = set(), []
    for depart in range(n):
        if depart in vus:
            continue
        pile, groupe = [depart], []
        vus.add(depart)
        while pile:
            a = pile.pop()
            groupe.append(a)
            for b in voisins.get(a, ()):
                if b not in vus:
                    vus.add(b)
                    pile.append(b)
        groupes.append(groupe)
    return sorted(groupes, key=len, reverse=True)


def arbre(voisins, depart):
    """({nœud : milles depuis le départ}, {nœud : nœud précédent}) des plus courts chemins."""
    dist, avant, tas = {depart: 0.0}, {}, [(0.0, depart)]
    while tas:
        d, a = heapq.heappop(tas)
        if d > dist[a]:
            continue
        for b, l in voisins.get(a, {}).items():
            if d + l < dist.get(b, 1e18):
                dist[b], avant[b] = d + l, a
                heapq.heappush(tas, (d + l, b))
    return dist, avant


def chemin(voisins, depart, arrivee):
    """(milles, [nœuds]) du plus court chemin, ou (None, []) s'il n'y en a pas."""
    dist, avant = arbre(voisins, depart)
    if arrivee not in dist:
        return None, []
    route = [arrivee]
    while route[-1] in avant:
        route.append(avant[route[-1]])
    return dist[arrivee], route[::-1]


def raccorder(noeuds, voisins, terminaux, rayon=RACCORD):
    """Relie au reste les poches qui contiennent un lieu : arête la plus courte vers un nœud d'une composante plus grande,
    à moins de `rayon` milles, sans regarder la terre (la passe existe, la trame ne la voit pas). Rend les arêtes ajoutées."""
    groupes = composantes(voisins, len(noeuds))
    numero = {n: k for k, g in enumerate(groupes) for n in g}
    haut, large = rayon * MILLE, rayon * MILLE / math.cos(math.radians(28))
    grille = defaultdict(list)
    for n, p in enumerate(noeuds):
        grille[(int(p[0] / large), int(p[1] / haut))].append(n)
    ajoutees = []
    for g in groupes[1:]:
        if not any(n in terminaux for n in g):
            continue
        mieux = None
        for a in g:
            cx, cy = int(noeuds[a][0] / large), int(noeuds[a][1] / haut)
            for b in (b for vx in (cx - 1, cx, cx + 1) for vy in (cy - 1, cy, cy + 1) for b in grille.get((vx, vy), ())):
                if len(groupes[numero[b]]) > len(g):
                    d = milles(noeuds[a], noeuds[b])
                    if d <= rayon and (mieux is None or d < mieux[0]):
                        mieux = (d, a, b)
        if mieux:
            d, a, b = mieux
            voisins[a][b] = voisins[b][a] = d
            ajoutees.append((a, b))
    return ajoutees + raccorder(noeuds, voisins, terminaux, rayon) if ajoutees else []  # la poche rejointe peut être fermée aussi


def utiles(voisins, terminaux):
    """Arêtes d'au moins un plus court chemin entre deux lieux : les distances entre lieux restent exactes sans les autres."""
    garde = set()
    for depart in terminaux:
        _, avant = arbre(voisins, depart)
        vus = set()
        for n in terminaux:
            while n in avant and n not in vus:
                vus.add(n)
                garde.add((min(n, avant[n]), max(n, avant[n])))
                n = avant[n]
    return garde


# --- Assemblage ---

def corrections(trame, chemin_csv=CORRECTIONS):
    """Applique les murs à la trame et rend les portes ajoutées à la main."""
    ajoutees = []
    if chemin_csv.exists():
        with chemin_csv.open(encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                if r["action"] == "mur":
                    trame.mur((float(r["lon"]), float(r["lat"])), (float(r["lon2"]), float(r["lat2"])))
                elif r["action"] == "porte":
                    ajoutees.append((float(r["lon"]), float(r["lat"]), None, None))
    return ajoutees


def construire(lieux, trame, cotes, ajoutees=(), journal=print):
    """Graphe réduit aux routes entre lieux : (nœuds [(lon, lat)], arêtes [(a, b, exposé, déventé)], {clé du lieu : (nœud,
    écart en milles entre le lieu et son point d'accès)}, clés des lieux sans accès)."""
    trame.blocs()
    noeuds = portes(cotes, trame) + [p for p in ajoutees if not trame.terre(p[0], p[1])]
    points = [(x, acces(trame, x["lon"], x["lat"])) for x in lieux]
    sans_acces = [x["ext_key"] for x, p in points if p is None]
    points = [(x, p) for x, p in points if p is not None]
    noeuds += [q + (None, None) for q in {degager(trame, p) for _, p in points} - {p for _, p in points}]  # sorties vers le large
    nb_portes = len(noeuds)
    rattache = {}
    for x, p in points:
        rattache[x["ext_key"]] = (len(noeuds), round(milles((x["lon"], x["lat"]), p), 2))
        noeuds.append((p[0], p[1], None, None))
    terminaux = frozenset(range(nb_portes, len(noeuds)))
    journal(f"{nb_portes} portes, {len(rattache)} lieux, {len(sans_acces)} sans accès à moins de {ACCES_MAX} milles")
    voisins = elaguer(noeuds, relier(noeuds, trame, terminaux))
    passes = raccorder(noeuds, voisins, terminaux)
    larges = au_large(noeuds, trame, terminaux)  # après les raccords : le graphe côtier est entier, ces arêtes ne font que raccourcir
    for a, b in larges:
        voisins[a][b] = voisins[b][a] = milles(noeuds[a], noeuds[b])
    for a, b in sorted(larges, key=lambda e: -voisins[e[0]][e[1]]):  # élagage des seules arêtes du large, des plus longues aux plus courtes
        petit, grand = (voisins[a], voisins[b]) if len(voisins[a]) < len(voisins[b]) else (voisins[b], voisins[a])
        if any(c in grand and dc + grand[c] <= voisins[a][b] * DETOUR_LARGE for c, dc in petit.items()):
            del voisins[a][b], voisins[b][a]
    garde = utiles(voisins, terminaux)
    journal(f"{sum(len(v) for v in voisins.values()) // 2} arêtes, dont {len(passes)} passes raccordées et {len(larges)} du large ; "
            f"{len(garde)} utiles entre lieux")
    numero = {n: k for k, n in enumerate(sorted({n for e in garde for n in e} | terminaux))}
    return ([noeuds[n][:2] for n in numero],
            [(numero[a], numero[b]) + exposition(trame, noeuds[a][:2], noeuds[b][:2]) for a, b in sorted(garde)],
            {cle: (numero[n], ecart) for cle, (n, ecart) in rattache.items()}, sans_acces)


def voisinage(noeuds, aretes):
    voisins = defaultdict(dict)
    for a, b, *_ in aretes:
        voisins[a][b] = voisins[b][a] = milles(noeuds[a], noeuds[b])
    return voisins


def exporter(noeuds, aretes, rattache):
    return {"noeuds": [[round(p[0], 4), round(p[1], 4)] for p in noeuds], "aretes": [list(e) for e in aretes],
            "lieux": {cle: list(v) for cle, v in sorted(rattache.items())}}


def lieux_escales(cle="antilles", emprise=EMPRISE):
    """Les escales possibles d'un itinéraire dans le bassin `cle` : la même liste que le moteur (site/itineraire_donnees.py),
    longitudes dans le cadre continu de l'emprise (D116). Une escale hors de l'emprise (Puerto Obaldía, sous le 9e parallèle)
    (plus de 0,1 degré) n'a pas de côte dans la trame : elle reste hors du graphe, comme avant, plutôt qu'en lieu isolé."""
    import donnees
    import itineraire_donnees
    d = donnees.charger()
    escales = [dict(x, lon=continu(x["lon"], emprise)) for x, _ in itineraire_donnees.escales_possibles(d) if donnees.bassin_du_lieu(d, x) == cle]
    m = 0.1  # Mulatupu (8,95°) est juste au bord et bien relié
    return [x for x in escales if emprise[0] - m <= x["lon"] <= emprise[2] + m and emprise[1] - m <= x["lat"] <= emprise[3] + m]


def emprise_bassin(cle):
    """(ouest, sud, est, nord) du bassin `cle` (data/bassins/), celle de son fond de carte ; EMPRISE pour les Antilles."""
    if cle == "antilles":
        return EMPRISE
    import bassin
    b = bassin.charger(cle)["emprise"]
    return b["lon"][0], b["lat"][0], b["lon"][1], b["lat"][1]


def sortie_bassin(cle):
    return SORTIE if cle == "antilles" else SORTIE.with_name(f"passages-{cle}.json")


def charger(chemin_json=SORTIE):
    """(nœuds, voisins, lieux) depuis le fichier écrit : ce que lira le moteur d'itinéraire."""
    g = json.loads(chemin_json.read_text(encoding="utf-8"))
    noeuds = [tuple(p) for p in g["noeuds"]]
    return noeuds, voisinage(noeuds, g["aretes"]), g["lieux"]


def route(a, b, graphe=None):
    """(milles, [(lon, lat)]) entre deux lieux désignés par leur clé, écarts d'accès compris."""
    noeuds, voisins, lieux = graphe or charger()
    (na, ea), (nb, eb) = lieux[a], lieux[b]
    d, pas = chemin(voisins, na, nb)
    return (None, []) if d is None else (d + ea + eb, [noeuds[n] for n in pas])


def cotes_planches(lieux, cartes=CARTES, tolerance=MAILLE, rayon=0.5, fond="antilles", emprise=EMPRISE):
    """Contours de terre pour les planches de l'itinéraire (site/assets/itineraire-page.js) : anneaux du zoom 7, tels que
    découpés par tuile (îles et, rarement, lacs : la planche les remplit tous), simplifiés à une case de la trame près,
    gardés à moins de `rayon` degrés d'une escale. Chaque anneau : liste plate d'entiers [lon × 1000, lat × 1000, …]."""
    points = [(x["lon"], x["lat"]) for x in lieux]
    sortie = []
    for _, _, _, polys in lire(cartes / f"{fond}.pmtiles", 7, emprise):
        for brut in (a for p in polys for a in p):
            etendue = max(max(q[0] for q in brut) - min(q[0] for q in brut), max(q[1] for q in brut) - min(q[1] for q in brut))
            anneau = simplifier(brut, max(tolerance, etendue / 200))  # une grande terre se dessine à plus gros traits
            lons, lats = [q[0] for q in anneau], [q[1] for q in anneau]
            ouest, est, sud, nord = min(lons) - rayon, max(lons) + rayon, min(lats) - rayon, max(lats) + rayon
            if len(anneau) < 4 or not any(ouest <= lon <= est and sud <= lat <= nord for lon, lat in points):
                continue
            plat = []
            for q in anneau:
                xy = [round(q[0] * 1000), round(q[1] * 1000)]
                if plat[-2:] != xy:
                    plat += xy
            if len(plat) >= 8:
                sortie.append(plat)
    return sortie


def main(args):
    if args == ["--cotes"]:  # D116 : les côtes de tous les bassins, les Antilles d'abord
        import bassin
        anneaux = []
        for cle in ["antilles"] + [c for c in bassin.slugs() if c != "antilles"]:
            emprise = emprise_bassin(cle)
            anneaux += cotes_planches(lieux_escales(cle, emprise), fond=bassin.charger(cle)["fond"], emprise=emprise)
        COTES.write_text(json.dumps({"anneaux": anneaux}, separators=(",", ":")) + "\n", encoding="utf-8")
        print(f"{COTES.relative_to(RACINE)} : {len(anneaux)} anneaux, {sum(len(a) for a in anneaux) // 2} points, {COTES.stat().st_size // 1024} Ko")
        return
    if len(args) == 2 and args[0] != "--bassin":
        graphe = charger()
        cles = [next(c for c in graphe[2] if m.lower() in c.lower()) for m in args]
        d, pas = route(cles[0], cles[1], graphe)
        print(f"{cles[0]} → {cles[1]} : " + ("pas de route" if d is None else f"{d:.1f} milles en {len(pas) - 1} segments"))
        return
    import bassin
    cle = args[1] if args[:1] == ["--bassin"] and len(args) == 2 else "antilles"
    emprise = emprise_bassin(cle)
    trame = Trame(emprise)
    cotes = tramer(trame, fond=bassin.charger(cle)["fond"])
    ajoutees = corrections(trame)
    noeuds, aretes, rattache, sans_acces = construire(lieux_escales(cle, emprise), trame, cotes,
                                                      [p for p in ajoutees if trame.ouest < p[0] < trame.est and trame.sud < p[1] < trame.nord])
    groupes = composantes(voisinage(noeuds, aretes), len(noeuds))
    principal = set(groupes[0])
    isoles = sorted(c for c, (n, _) in rattache.items() if n not in principal)
    print(f"{len(noeuds)} nœuds, {len(aretes)} arêtes, {len(groupes)} composantes ; {len(isoles)} lieux hors de la plus grande")
    for c in sans_acces + isoles:
        print("  à vérifier :", c)
    sortie = sortie_bassin(cle)
    sortie.write_text(json.dumps(exporter(noeuds, aretes, rattache), separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"{sortie.relative_to(RACINE)} : {sortie.stat().st_size // 1024} Ko")


if __name__ == "__main__":
    main(sys.argv[1:])
