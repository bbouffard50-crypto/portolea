"""Tests hors ligne du risque de sargasses des escales (etl/sargasses.py)."""
import io
import sys
import unittest
import zipfile
from datetime import date
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import sargasses as s  # noqa: E402


def segment(niveau, points):
    coords = " ".join(f"{lon},{lat}" for lat, lon in points)
    return (f'<Placemark><ExtendedData><SchemaData><SimpleData name="risk">{niveau}</SimpleData>'
            f'<SimpleData name="date">20261212</SimpleData></SchemaData></ExtendedData>'
            f'<LineString><coordinates>{coords}</coordinates></LineString></Placemark>')


# Côte au vent de la Grande-Terre (fort), côte sous le vent de la Basse-Terre (faible), un niveau inconnu ignoré.
KML = "<kml>" + segment(3, [(16.25, -61.20), (16.26, -61.19)]) + segment(0, [(16.20, -61.79)]) + segment(9, [(16.0, -61.5)]) + "</kml>"


class Lecture(unittest.TestCase):
    def setUp(self):
        self.index = s.lire(KML)

    def test_sommets_indexes_sans_niveau_inconnu(self):
        points = [p for liste in self.index.values() for p in liste]
        self.assertEqual(len(points), 3)
        self.assertEqual({p[2] for p in points}, {0, 3})

    def test_cote_la_plus_proche(self):
        self.assertEqual(s.niveau(self.index, 16.24, -61.22), 3)  # Saint-François, côte au vent
        self.assertEqual(s.niveau(self.index, 16.19, -61.78), 0)  # Pigeon, sous le vent

    def test_trop_loin(self):
        self.assertIsNone(s.niveau(self.index, 15.6, -61.4))  # en mer, à plus de 15 km de toute côte observée

    def test_par_dela_une_case_de_l_index(self):
        # 16,39 et 16,41 tombent dans deux cases voisines de 0,2° : la recherche doit franchir la frontière.
        index = s.lire(segment(2, [(16.41, -61.5)]))
        self.assertEqual(s.niveau(index, 16.39, -61.5), 2)


class Telechargement(unittest.TestCase):
    def test_rapport_le_plus_recent_publie(self):
        tampon = io.BytesIO()
        with zipfile.ZipFile(tampon, "w") as z:
            z.writestr("KML/Risk_20261212.kml", KML)
        demandees = []

        def ouvrir(requete, timeout):
            demandees.append(requete.full_url)
            if "20261213" in requete.full_url:
                raise OSError("pas encore publié")
            return mock.MagicMock(__enter__=lambda self: mock.Mock(read=lambda: tampon.getvalue()))

        with mock.patch.object(s.urllib.request, "urlopen", ouvrir), mock.patch.object(s.time, "sleep"):
            observe, kml = s.telecharger(date(2026, 12, 13))
        self.assertEqual(observe, "2026-12-12")
        self.assertIn('name="risk">3', kml)
        self.assertEqual(len(demandees), 2)

    def test_rien_de_publie(self):
        with mock.patch.object(s.urllib.request, "urlopen", side_effect=OSError), mock.patch.object(s.time, "sleep"):
            self.assertIsNone(s.telecharger(date(2026, 12, 13)))


if __name__ == "__main__":
    unittest.main()
