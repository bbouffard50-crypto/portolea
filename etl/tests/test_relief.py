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
        self.assertEqual({z for z, _, _ in terre}, set(range(5, 11)))
        self.assertIn((10,) + relief.tuile(-60.87, 14.47, 10), terre)
        self.assertLessEqual(len([t for t in terre if t[0] == 10]), 2 * 25)   # 5 × 5 tuiles au zoom 10 par escale, au plus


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
