"""Points au large du cinéma 3D (D086) : etl/points_au_large.py. Demandent le fond antilles.pmtiles (hors Git) et Pillow."""
import os, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
FOND = Path(__file__).resolve().parents[2] / 'site/assets/carte/antilles.pmtiles'
try:
    import points_au_large as large
except ImportError:   # Pillow absent
    large = None

@unittest.skipUnless(large and FOND.exists(), 'Pillow ou fond de carte absent')
class PointsAuLarge(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.t = large.Terre(str(FOND), (-61.6, 12.8, -60.6, 14.7))

    def test_port_dessine_dans_la_terre(self):   # Le Marin : le nœud du port est sur la terre du fond au zoom 7
        self.assertLess(large.degagement(self.t, -60.8666, 14.4682), 1)
        lo, la, g = large.au_large(self.t, -60.8666, 14.4682)
        self.assertGreaterEqual(g, 5)
        self.assertGreaterEqual(large.degagement(self.t, lo, la), 4.9)
        self.assertLess(abs(lo + 60.8666) + abs(la - 14.4682), 0.15)   # le plus proche, pas l'autre côté de l'île

    def test_au_large_rien_a_faire(self):   # au milieu du canal de Sainte-Lucie
        self.assertIsNone(large.au_large(self.t, -61.13, 13.75))

    def test_detour_par_l_eau(self):   # du nord-ouest au sud-ouest de Sainte-Lucie : le segment droit coupe l'île
        a, b = (-61.06, 14.12), (-61.12, 13.70)
        w = large.detour(self.t, a, b)
        pts = [a] + [x[:2] for x in w] + [b]
        self.assertTrue(all(not self.t.coupe(p, q) for p, q in zip(pts, pts[1:])))

    def test_deterministe(self):
        self.assertEqual(large.au_large(self.t, -61.0714, 14.467), large.au_large(self.t, -61.0714, 14.467))

if __name__ == '__main__': unittest.main()
