"""python3 -m unittest discover -s etl/tests

Graphe de navigation des itinéraires (D040) : lecture des tuiles, trame terre / mer, portes, arêtes, raccords, exposition,
puis distances par la mer du graphe publié sur des trajets connus. Sans réseau ni archive de carte.
"""
import importlib.util
import sys
import unittest
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent))
import portes_passage as pp  # noqa: E402

EMPRISE = (-62.0, 14.0, -61.0, 15.0)
ILE = [(-61.6, 14.4, True), (-61.4, 14.4, True), (-61.4, 14.6, True), (-61.6, 14.6, True)]  # un carré de 12 milles
OUEST = {"ext_key": "t/ouest", "lon": -61.8, "lat": 14.5}
EST = {"ext_key": "t/est", "lon": -61.2, "lat": 14.5}


def trame_ile():
    t = pp.Trame(EMPRISE)
    t.remplir([ILE])
    t.blocs()
    return t


def _varint(n):
    o = bytearray()
    while True:
        o.append((n & 127) | (128 if n > 127 else 0))
        n >>= 7
        if not n:
            return bytes(o)


def _champ(numero, valeur):
    if isinstance(valeur, int):
        return _varint(numero << 3) + _varint(valeur)
    return _varint(numero << 3 | 2) + _varint(len(valeur)) + valeur


def tuile(couche, points):
    """Tuile vectorielle d'une couche et d'un polygone, écrite à la main comme le ferait un générateur de tuiles."""
    zz = lambda n: (n << 1) ^ (n >> 31)  # noqa: E731
    geo, (x, y) = [(1 << 3) | 1, zz(points[0][0]), zz(points[0][1])], points[0]
    geo.append(((len(points) - 1) << 3) | 2)
    for px, py in points[1:]:
        geo += [zz(px - x), zz(py - y)]
        x, y = px, py
    geo.append((1 << 3) | 7)
    element = _champ(3, 3) + _champ(4, b"".join(_varint(g) for g in geo))
    return _champ(3, _champ(1, couche.encode()) + _champ(2, element) + _champ(5, 4096))


class Tuiles(unittest.TestCase):
    def test_polygone_de_la_couche_terre(self):
        carre = [(0, 0), (100, 0), (100, 100), (0, 100)]
        self.assertEqual(pp.polygones_tuile(tuile("earth", carre)), [(4096, [carre])])
        self.assertEqual(pp.polygones_tuile(tuile("water", carre)), [])

    def test_coordonnees_de_tuile(self):
        x, y = pp.tuile_de(-61.0, 14.6, 7)
        lon, lat = pp.lonlat(7, x, y, 2048, 2048, 4096)
        self.assertEqual(pp.tuile_de(lon, lat, 7), (x, y))
        self.assertLess(abs(lon + 61.0), 1.5)


class TrameTerreMer(unittest.TestCase):
    def test_remplissage_et_trou(self):
        t = pp.Trame(EMPRISE)
        t.remplir([ILE, [(-61.55, 14.45), (-61.45, 14.45), (-61.45, 14.55), (-61.55, 14.55)]])  # île à lagon
        self.assertTrue(t.terre(-61.58, 14.5))
        self.assertFalse(t.terre(-61.5, 14.5))
        self.assertFalse(t.terre(-61.7, 14.5))
        t.vider(-61.7, 14.3, -61.3, 14.7)
        self.assertFalse(t.terre(-61.58, 14.5))

    def test_ligne_de_vue(self):
        t = trame_ile()
        self.assertFalse(t.libre((-61.8, 14.5), (-61.2, 14.5)))
        self.assertTrue(t.libre((-61.8, 14.5), (-61.8, 14.9)))
        self.assertTrue(t.libre((-61.8, 14.7), (-61.2, 14.7)))
        self.assertFalse(t.libre((-61.8, 14.5), (-60.5, 14.5)))  # hors de l'emprise

    def test_mur(self):
        t = pp.Trame(EMPRISE)
        t.blocs()
        self.assertTrue(t.libre((-61.8, 14.5), (-61.2, 14.5)))
        t.mur((-61.5, 14.2), (-61.5, 14.8))
        t.blocs()
        self.assertFalse(t.libre((-61.8, 14.5), (-61.2, 14.5)))

    @unittest.skipUnless(importlib.util.find_spec("shapely"), "shapely sert seulement à recalculer le graphe (.venv du Mac)")
    def test_isthme_trop_etroit_pour_la_trame(self):
        # Deux terres de 10 km reliées par un isthme de 100 m : la ligne qui le coupe est refusée, celle qui effleure un coin passe.
        from shapely.geometry import box
        terres = [box(-61.6, 14.4, -61.5, 14.5).union(box(-61.5, 14.4495, -61.4, 14.4505)).union(box(-61.4, 14.4, -61.3, 14.5))]
        isthmes = pp.Isthmes(terres)
        self.assertFalse(isthmes.libre((-61.45, 14.44), (-61.45, 14.46)))
        self.assertTrue(isthmes.libre((-61.62, 14.499), (-61.599, 14.52)))
        self.assertTrue(isthmes.libre((-61.45, 14.3), (-61.45, 14.39)))

    def test_acces_d_un_lieu_a_terre(self):
        t = trame_ile()
        self.assertEqual(pp.acces(t, -61.8, 14.5), (-61.8, 14.5))
        lon, lat = pp.acces(t, -61.595, 14.5)  # un quai, 0,3 mille dans les terres
        self.assertFalse(t.terre(lon, lat))
        self.assertLess(pp.milles((-61.595, 14.5), (lon, lat)), 0.5)
        self.assertIsNone(pp.acces(t, -61.5, 14.5))  # le centre de l'île, à 6 milles de l'eau

    def test_exposition_a_la_mer_du_large(self):
        t = trame_ile()
        self.assertEqual(pp.exposition(t, (-61.65, 14.45), (-61.65, 14.55)), (0, 10))  # sous le vent de l'île, large de 12 milles
        self.assertEqual(pp.exposition(t, (-61.35, 14.45), (-61.35, 14.55)), (10, 0))  # au vent
        ilot = pp.Trame(EMPRISE)
        ilot.remplir([[(-61.52, 14.4), (-61.5, 14.4), (-61.5, 14.6), (-61.52, 14.6)]])  # une barre d'un mille de large
        self.assertEqual(pp.exposition(ilot, (-61.55, 14.45), (-61.55, 14.55)), (0, 0))  # mer plate, vent entier


class Portes(unittest.TestCase):
    def test_simplifier_un_anneau_ferme(self):
        anneau = [(0, 0), (0.5, 0.0001), (1, 0), (1, 1), (0, 1), (0, 0)]
        self.assertEqual(pp.simplifier(anneau, 0.01), [(0, 0), (1, 0), (1, 1), (0, 1), (0, 0)])

    def test_une_porte_au_large_de_chaque_angle(self):
        t = trame_ile()
        p = pp.portes([ILE], t)
        self.assertEqual(len(p), 4)
        for lon, lat, u, v in p:
            self.assertFalse(t.terre(lon, lat))
            self.assertAlmostEqual(min(pp.milles((lon, lat), coin[:2]) for coin in ILE), pp.LARGE, delta=0.05)
            self.assertIsNotNone(u)

    def test_aretes_du_large(self):
        # Entre les sorties vers le large et les portes les plus aiguës, jamais depuis un lieu, au-delà de `depuis`, sans toucher terre.
        t = trame_ile()
        portes = pp.portes([ILE], t)
        sud, nord, ouest, est, lieu = (len(portes) + k for k in range(5))  # quatre sorties vers le large, puis un lieu
        noeuds = portes + [(-61.9, 14.1, None, None), (-61.9, 14.9, None, None), (-61.9, 14.5, None, None), (-61.1, 14.5, None, None), (-61.95, 14.95, None, None)]
        aretes = pp.au_large(noeuds, t, frozenset([lieu]), depuis=20, portee=100)
        self.assertIn((sud, nord), aretes)  # 48 milles d'eau libre à l'ouest de l'île
        self.assertNotIn((ouest, est), aretes)  # l'île est entre les deux
        for a, b in aretes:
            self.assertNotIn(lieu, (a, b))
            self.assertGreater(pp.milles(noeuds[a], noeuds[b]), 20)
            self.assertTrue(t.libre(noeuds[a][:2], noeuds[b][:2]))
        self.assertEqual(pp.au_large(noeuds, t, frozenset([lieu])), set())  # rien en deçà d'une nuit de mer : le graphe côtier suffit

    def test_pas_de_porte_au_bord_d_une_tuile(self):
        coupe = [(lon, lat, lon > -61.6) for lon, lat, _ in ILE]  # les deux sommets ouest sont l'arête de la tuile
        self.assertEqual(len(pp.portes([coupe], trame_ile())), 2)

    def test_tangente(self):
        nord_ouest = next(p for p in pp.portes([ILE], trame_ile()) if p[0] < -61.6 and p[1] > 14.6)
        self.assertTrue(pp.tangente(nord_ouest, (-61.3, nord_ouest[1] + 0.001)))  # longe la côte nord
        self.assertFalse(pp.tangente(nord_ouest, (-61.9, 14.9)))  # s'éloigne de l'angle : inutile entre deux portes


class Graphe(unittest.TestCase):
    def setUp(self):
        self.trame = pp.Trame(EMPRISE)
        self.trame.remplir([ILE])
        self.noeuds, self.aretes, self.lieux, self.sans = pp.construire([OUEST, EST], self.trame, [ILE], journal=lambda m: None)
        self.voisins = pp.voisinage(self.noeuds, self.aretes)

    def test_la_route_contourne_l_ile(self):
        d, pas = pp.chemin(self.voisins, self.lieux["t/ouest"][0], self.lieux["t/est"][0])
        direct = pp.milles((OUEST["lon"], OUEST["lat"]), (EST["lon"], EST["lat"]))
        self.assertEqual(len(pas), 4)  # le lieu, deux portes du même côté de l'île, le lieu
        self.assertGreater(d, direct + 3)
        self.assertLess(d, direct * 1.2)
        for a, b in zip(pas, pas[1:]):
            self.assertTrue(self.trame.libre(self.noeuds[a], self.noeuds[b]))

    def test_seules_les_aretes_utiles_sont_gardees(self):
        self.assertEqual(self.sans, [])
        self.assertLessEqual(len(self.noeuds), 6)  # deux lieux et les quatre portes, au plus
        self.assertTrue(all(0 <= e <= 10 and 0 <= d <= 10 - e for _, _, e, d in self.aretes))
        export = pp.exporter(self.noeuds, self.aretes, self.lieux)
        self.assertEqual(sorted(export), ["aretes", "lieux", "noeuds"])
        self.assertEqual(export["lieux"]["t/ouest"][1], 0.0)

    def test_elagage_garde_les_distances(self):
        noeuds = [(-61.9, 14.5), (-61.5, 14.5), (-61.1, 14.5), (-61.5, 14.8)]
        voisins = pp.elaguer(noeuds, {(0, 1), (1, 2), (0, 2), (0, 3), (2, 3)})
        self.assertNotIn(2, voisins[0])  # 0-2 passe par 1, aligné
        self.assertIn(3, voisins[0])
        self.assertAlmostEqual(pp.chemin(voisins, 0, 2)[0], pp.milles(noeuds[0], noeuds[2]), delta=0.05)

    def test_port_derriere_une_passe_etroite(self):
        noeuds = [(-61.9, 14.5, None, None), (-61.8, 14.5, None, None), (-61.78, 14.5, None, None), (-61.0, 14.9, None, None)]
        voisins = pp.voisinage(noeuds, [(0, 1, 0, 0)])
        self.assertEqual(pp.raccorder(noeuds, voisins, frozenset({2, 3})), [(2, 1)])  # 2 est à 1,2 mille, 3 trop loin
        self.assertIsNotNone(pp.chemin(voisins, 0, 2)[0])
        self.assertIsNone(pp.chemin(voisins, 0, 3)[0])


class GraphePublie(unittest.TestCase):
    """Distances par la mer du graphe livré, contre des distances connues (tables de navigation des Antilles)."""
    MQ, GP, GR = "guides-gp-vc-gd/martinique-1-ports-mouillages.md/", "guides-gp-vc-gd/guadeloupe-1-saintes-grande-terre.md/", "guides-gp-vc-gd/grenadines-"
    TRAJETS = [(MQ + "Cul-de-Sac du Marin : rade, La Duprey et secteur intérieur", "caraibes-gps/4.01/IGY Rodney Bay Marina", 24),
               (GP + "Marina Bas-du-Fort, Le Gosier", GP + "Bourg / Coquelet / Anse Mire", 22),
               (GP + "Bourg / Coquelet / Anse Mire", "caraibes-gps/3.36/Prince Rupert Bay", 22),
               (GR + "2-carriacou-ilots.md/Tyrrel Bay", GR + "2-carriacou-ilots.md/Port Louis Marina, St George’s, Grenade", 35),
               (GR + "1-bequia-union.md/Clifton Harbour, Union Island", GR + "2-carriacou-ilots.md/Hillsborough Bay", 8),
               ("caraibes-gps/3.25/Falmouth Harbour Marina", "guides-gp-vc-gd/guadeloupe-2-basse-terre-iles.md/Deshaies : baie et quai du bourg", 43),
               (MQ + "Cul-de-Sac du Marin : rade, La Duprey et secteur intérieur", GR + "1-bequia-union.md/Port Elizabeth / Admiralty Bay, mouillage principal", 90)]

    @classmethod
    def setUpClass(cls):
        cls.graphe = pp.charger()

    def test_trajets_connus_a_15_pour_cent(self):
        for a, b, attendu in self.TRAJETS:
            d, pas = pp.route(a, b, self.graphe)
            self.assertIsNotNone(d, (a, b))
            self.assertLess(abs(d - attendu) / attendu, 0.15, f"{a} → {b} : {d:.1f} milles, attendu {attendu}")
            self.assertGreaterEqual(d + 0.6, pp.milles(pas[0], pas[-1]))  # jamais plus court que la ligne droite

    def test_toutes_les_escales_sont_reliees(self):
        noeuds, voisins, lieux = self.graphe
        self.assertGreater(len(lieux), 290)
        principal = set(pp.composantes(voisins, len(noeuds))[0])
        # Grand Cayman, à plus d'une nuit de mer (130 milles) de toute autre escale, se relie par les arêtes du large.
        self.assertEqual(sorted(cle for cle, (n, _) in lieux.items() if n not in principal), [])

    def test_traversee_de_plusieurs_jours_au_large(self):
        # Le Marin - Gran Roque (Los Roques) : 372 milles en ligne droite. Sans arête du large, la route suivait les îles de
        # 130 milles en 130 milles : 456 milles par Los Testigos, La Blanquilla et La Orchila.
        noeuds, voisins, lieux = self.graphe
        d, pas = pp.route("guides-gp-vc-gd/martinique-1-ports-mouillages.md/Le Marin, port de plaisance", "caraibes-gps/4.45/Gran Roque", self.graphe)
        self.assertTrue(372 <= d <= 392, d)
        self.assertGreater(max(pp.milles(a, b) for a, b in zip(pas, pas[1:])), 300)  # une seule grande ligne droite
        def latitude(lon):  # là où la route coupe ce méridien
            (xa, ya), (xb, yb) = next((a, b) for a, b in zip(pas, pas[1:]) if min(a[0], b[0]) <= lon <= max(a[0], b[0]))
            return ya + (yb - ya) * (lon - xa) / (xb - xa)
        # Los Testigos (11°23'N, 63°07'W) et La Blanquilla (11°51'N, 64°36'W) restent à plus de 50 milles dans le sud.
        self.assertGreater(latitude(-63.12), 11.38 + 50 / 60)
        self.assertGreater(latitude(-64.6), 11.85 + 50 / 60)
        # Les trajets d'une journée ne changent pas : aucune arête du large n'est plus courte qu'une nuit de mer.
        longues = [l for v in voisins.values() for l in v.values() if l > pp.PALIERS[-1][0]]
        self.assertTrue(longues and max(longues) <= pp.TRAVERSEE)

    def test_route_symetrique(self):
        a, b, _ = self.TRAJETS[0]
        self.assertAlmostEqual(pp.route(a, b, self.graphe)[0], pp.route(b, a, self.graphe)[0], places=6)


class GrapheAtlantique(unittest.TestCase):
    """Graphe publié de l'Atlantique (D116) : les isthmes que la trame ouvre à tort restent fermés (corrections.csv)."""

    def test_groix_la_trinite_contourne_quiberon(self):
        # L'isthme de Penthièvre (3°08'W, 47°32'-47°33'N) est trop étroit pour la trame : la route le traversait (30/12).
        graphe = pp.charger(pp.sortie_bassin("atlantique"))
        b = "atlantique-guides/bretagne/"
        d, pas = pp.route(b + "Locmaria", b + "La Trinité-sur-Mer", graphe)
        for (xa, ya), (xb, yb) in zip(pas, pas[1:]):
            if min(xa, xb) <= -3.1385 <= max(xa, xb):
                lat = ya + (yb - ya) * (-3.1385 - xa) / (xb - xa)
                self.assertFalse(47.53 <= lat <= 47.56, f"la route traverse la presqu'île à {lat:.3f}° N")
        self.assertLess(min(y for _, y in pas), 47.48)  # passe au sud de la pointe de Conguel


if __name__ == "__main__":
    unittest.main()
