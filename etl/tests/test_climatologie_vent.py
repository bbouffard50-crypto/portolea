"""python3 -m unittest discover -s etl/tests

Vent moyen ICOADS (D040) : direction d'où vient le vent, lecture de la réponse ERDDAP, cases de terre écartées.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import climatologie_vent as cv  # noqa: E402

REPONSE = """time,latitude,longitude,uwnd,vwnd,wspd
UTC,degrees_north,degrees_east,m/s,m/s,m/s
0000-12-30T00:00:00Z,15.0,-61.0,-7.0,-1.5,8.0
0000-12-30T00:00:00Z,15.0,-63.0,NaN,NaN,NaN
0001-01-30T00:00:00Z,15.0,-61.0,-6.5,-1.0,7.5
"""


class Vent(unittest.TestCase):
    def test_provenance(self):
        self.assertEqual(cv.provenance(-5, 0), 90)  # souffle vers l'ouest : vent d'est
        self.assertEqual(cv.provenance(0, -5), 0)
        self.assertEqual(cv.provenance(5, 5), 225)

    def test_lecture(self):
        self.assertEqual(cv.lire(REPONSE), [(15.0, -61.0, 1, 78, 15.6), (15.0, -61.0, 2, 81, 14.6)])


if __name__ == "__main__":
    unittest.main()
