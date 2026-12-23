"""Relief du cinéma 3D (D086) : etl/relief.py. Les tuiles se fabriquent en mémoire : aucun téléchargement."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import relief  # noqa: E402

try:
    from PIL import Image, ImageMath
    PILLOW = hasattr(ImageMath, "lambda_eval")
except ImportError:
    PILLOW = False


def altitude(px):
    r, g, b = px[:3]
    return r * 256 + g + b / 256 - 32768


def terrarium(metres):
    v = int(metres) + 32768
    return (v >> 8, v & 255, 0)


class Listes(unittest.TestCase):
    def test_cadre_et_voisinage(self):
        cadre, mer, terre = relief.listes([(-60.87, 14.47), (-61.24, 13.01)])   # Le Marin, Bequia
        self.assertEqual(cadre, (-61.24 - 1.5, 13.01 - 1.5, -60.87 + 1.5, 14.47 + 1.5))
        self.assertEqual({z for z, _, _ in mer}, set(range(9)))
        self.assertEqual({z for z, _, _ in terre}, set(range(5, 12)))
        self.assertIn((10,) + relief.tuile(-60.87, 14.47, 10), terre)
        self.assertLessEqual(len([t for t in terre if t[0] == 10]), 2 * 25)   # 5 × 5 tuiles au zoom 10 par escale, au plus
        # le zoom 11 (≈ 75 m par pixel) seulement autour des escales : la caméra du cinéma en demande jusqu'à 4 tuiles du bateau
        self.assertIn((11,) + relief.tuile(-61.24, 13.01, 11), terre)
        self.assertEqual(len([t for t in terre if t[0] == 11]), 2 * (2 * relief.RAYONS[11] + 1) ** 2)

    def test_tuiles_plates_omises(self):
        # la tuile plate (0 m), la page la fabrique sans requête : elle n'entre pas dans l'archive
        self.assertEqual(relief.sans_plates({1: b"plate", 2: b"ilet", 3: b"plate"}, b"plate"), {2: b"ilet"})

    def test_decoupage_sous_la_limite(self):
        # 40 tuiles de 10 octets et 30 tuiles plates identiques : chaque partie tient sous 100 octets, les plates comptent une fois
        tuiles = {t: bytes([t]) * 10 for t in range(40)}
        tuiles.update({t: b"zero" for t in range(40, 70)})
        debuts = relief.decouper(tuiles, 100)
        self.assertEqual(debuts[0], 0)
        self.assertEqual(debuts, sorted(debuts))
        bornes = debuts + [70]
        for a, b in zip(bornes, bornes[1:]):
            self.assertLessEqual(sum(len(d) for d in {tuiles[t] for t in range(a, b)}), 100)
        self.assertEqual(len(debuts), 5)   # 4 parties de 10 tuiles, la dernière avec les 30 plates (4 octets)
        self.assertEqual(relief.decouper({5: b"x"}, 100), [5])


@unittest.skipUnless(PILLOW, "Pillow 11 absent")
class Tuiles(unittest.TestCase):
    def test_aiguille_retiree_pente_gardee(self):
        im = Image.new("RGB", (16, 16))
        for x in range(16):
            for y in range(16):
                im.putpixel((x, y), terrarium(300 + 40 * x))   # une pente qui monte de 40 m par pixel : réelle
        im.putpixel((8, 8), terrarium(1500))   # un pixel 860 m au-dessus de ses voisins : la donnée, pas un morne
        out = relief.sans_pics(im)
        self.assertEqual(altitude(out.getpixel((8, 8))), 300 + 40 * 8)
        self.assertEqual([altitude(out.getpixel((x, 3))) for x in range(1, 15)], [300 + 40 * x for x in range(1, 15)])

    def test_grappe_retiree_en_deux_passes(self):
        # une grappe de rebut au ras de l'eau, comme au sud d'Hispaniola au zoom 11 (12 615 m) : une passe en laissait 700 m
        im = Image.new("RGB", (16, 16), terrarium(0))
        grappe = {(7, 7): 940, (8, 7): 3000, (6, 8): 640, (7, 8): 700, (8, 8): 12000, (7, 9): 280, (8, 9): 900}
        for p, h in grappe.items():
            im.putpixel(p, terrarium(h))
        out = relief.sans_pics(im, 11)
        self.assertLessEqual(max(altitude(out.getpixel(p)) for p in grappe), 120)

    def test_ilets_et_pitons_gardes_au_zoom_11(self):
        im = Image.new("RGB", (32, 32), terrarium(0))
        for x, y, h in [(4, 4, 40), (5, 4, 40), (4, 5, 40), (5, 5, 40)]:   # îlet de 2 × 2 pixels (150 m), 40 m
            im.putpixel((x, y), terrarium(h))
        for x in range(10, 13):
            for y in range(4, 7):
                im.putpixel((x, y), terrarium(90 if (x, y) == (11, 5) else 60))   # îlet de 3 × 3 pixels, 90 m au sommet
        for x in range(12, 29):
            for y in range(12, 29):   # un piton : un cône de 740 m, 100 m de moins par pixel de 75 m (53°)
                im.putpixel((x, y), terrarium(max(0, 740 - 100 * ((x - 20) ** 2 + (y - 20) ** 2) ** 0.5)))
        out = relief.sans_pics(im, 11)
        self.assertEqual(list(out.getdata()), list(Image.merge("RGB", im.split()[:2] + (Image.new("L", im.size, 0),)).getdata()))

    def test_seuil_double_aux_zooms_grossiers(self):
        im = Image.new("RGB", (16, 16), terrarium(500))
        for x in range(7, 10):
            for y in range(7, 10):
                im.putpixel((x, y), terrarium(600))
        im.putpixel((8, 8), terrarium(1000))   # 400 m au-dessus de ses voisins : un sommet au zoom 8 (600 m par pixel)
        self.assertEqual(altitude(relief.sans_pics(im, 8).getpixel((8, 8))), 1000)
        self.assertEqual(altitude(relief.sans_pics(im, 10).getpixel((8, 8))), 600)   # une aiguille au zoom 10

    def test_jeu_terre_met_la_mer_a_zero(self):
        im = Image.new("RGB", (16, 16), terrarium(-1500))
        for x in range(3, 8):
            for y in range(3, 8):
                im.putpixel((x, y), terrarium(250))   # un îlet de 5 × 5 pixels (≈ 750 m au zoom 10)
        out = relief.tuile_preparee(im, 10, 470, mer=False)
        self.assertEqual(out.getpixel((0, 0)), relief.ZERO)
        self.assertEqual(altitude(out.getpixel((5, 5))), 250)

    def test_jeu_mer_met_la_terre_a_zero_et_lisse(self):
        im = Image.new("RGB", (16, 16), terrarium(-40))
        im.putpixel((5, 5), terrarium(-400))   # un point du quadrillage : lissé
        im.putpixel((12, 12), terrarium(500))  # la terre : 0 m (puis lissée avec ses voisins sous l'eau)
        out = relief.tuile_preparee(im, 8, 116, mer=True)
        self.assertGreater(altitude(out.getpixel((5, 5))), -400 + 100)
        self.assertLessEqual(max(altitude(out.getpixel((x, y))) for x in range(16) for y in range(16)), 0)
        self.assertEqual({out.getpixel((x, y))[2] for x in range(16) for y in range(16)}, {0})   # au mètre près


if __name__ == "__main__":
    unittest.main()
