import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import noms_zones as n  # noqa: E402


def element(lat=None, lon=None, libelles=(), alias=()):
    e = {"labels": {lg: {"value": v} for lg, v in libelles}, "aliases": {}}
    for lg, v in alias:
        e["aliases"].setdefault(lg, []).append({"value": v})
    if lat is not None:
        e["claims"] = {"P625": [{"mainsnak": {"datavalue": {"value": {"latitude": lat, "longitude": lon}}}}]}
    return e


class Choix(unittest.TestCase):
    def test_homonyme_lointain_ecarte(self):
        # « Pigeon Island » : Wikidata en connaît plusieurs ; seule celle près des escales de la zone est gardée.
        elements = {"Q1": element(16.3, -61.8, [("en", "Pigeon Island")]), "Q2": element(14.09, -60.97, [("en", "Pigeon Island")]),
                    "Q3": element(libelles=[("en", "Pigeon Island")]),
                    "Q4": element(14.08, -60.95, [("fr", "aéroport de Pigeon Island National Landmark Park")])}
        self.assertEqual(n.choisir(["Q3", "Q4", "Q1", "Q2"], elements, (14.08, -60.95), 25, "Pigeon Island"), "Q2")
        self.assertIsNone(n.choisir(["Q1", "Q3", "Q4"], elements, (14.08, -60.95), 25, "Pigeon Island"))

    def test_noms_sans_doublon_ni_code(self):
        e = element(libelles=[("fr", "Îles Vierges britanniques"), ("en", "British Virgin Islands"), ("de", "Britische Jungferninseln")],
                    alias=[("en", "BVI"), ("en", "VG"), ("fr", "îles vierges britanniques"), ("en", "Virgin Islands, British"),
                           ("en", "ISO 3166-1:VG"), ("fr", "Culture des îles Vierges"), ("en", "Virgin Is.")])
        res = n.noms(e, "Îles Vierges britanniques")
        self.assertEqual(res["libelles"]["en"], "British Virgin Islands")
        self.assertEqual(res["alias"], ["Virgin Islands, British"])  # codes et sigles écartés, la casse ne fait pas un autre nom

    def test_libelle_commun_a_toutes_les_langues(self):
        # Q52636 : Wikidata a retiré le libellé es « Menorca », rangé dans « mul » ; la page espagnole écrivait « Minorque ».
        res = n.noms(element(libelles=[("mul", "Menorca"), ("fr", "Minorque"), ("pl", "Minorka")]), "Minorque")["libelles"]
        self.assertEqual({lg: res.get(lg) for lg in ("es", "fr", "pl", "mul")}, {"es": "Menorca", "fr": "Minorque", "pl": "Minorka", "mul": None})
        self.assertEqual(n.noms(element(libelles=[("en", "Hog Cay")]), "Hog Cay")["libelles"], {"en": "Hog Cay"})  # ni es ni mul : rien


class Centres(unittest.TestCase):
    def test_centre_des_escales_sous_zones_comprises(self):
        d = {"par_cle": {"GD": {"parent": None}, "GD/ile:Carriacou": {"parent": "GD"}},
             "lieux": [{"zone_key": "GD/ile:Carriacou", "lat": 12.4, "lon": -61.5}, {"zone_key": "GD", "lat": 12.0, "lon": -61.7},
                       {"zone_key": "GD", "lat": None, "lon": None}]}
        c = n.centres(d)
        self.assertEqual(c["GD/ile:Carriacou"], (12.4, -61.5))
        self.assertAlmostEqual(c["GD"][0], 12.2)
        self.assertAlmostEqual(c["GD"][1], -61.6)


if __name__ == "__main__":
    unittest.main()
