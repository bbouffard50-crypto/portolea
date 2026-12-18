"""python3 -m unittest etl.tests.test_completer_fiches

Agent de complétion (D130) : choix des fiches sous le seuil, et refus par code des sources non admises (concurrents, réseaux).
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import completer_fiches as cf  # noqa: E402

ROWS = [{"lieu": "a", "nom": "Uvala A", "url": "/fr/croatie/x/a/", "complete": "", "admise": "", "manque": "source"},
        {"lieu": "b", "nom": "Anse B", "url": "/fr/france/y/b/", "complete": "", "admise": "oui", "manque": "texte"},
        {"lieu": "c", "nom": "Port C", "url": "/fr/croatie/x/c/", "complete": "oui", "admise": "oui", "manque": ""}]


class Choix(unittest.TestCase):
    def test_seulement_sous_le_seuil(self):
        self.assertEqual([r["lieu"] for r in cf.choisir(ROWS)], ["a", "b"])

    def test_pays_lieu_production_part(self):
        self.assertEqual([r["lieu"] for r in cf.choisir(ROWS, pays={"croatie"})], ["a"])
        self.assertEqual([r["lieu"] for r in cf.choisir(ROWS, lieu="anse")], ["b"])
        self.assertEqual([r["lieu"] for r in cf.choisir(ROWS, production=True)], ["b"])
        self.assertEqual([r["lieu"] for r in cf.choisir(ROWS, part="2/2")], ["b"])


class Sources(unittest.TestCase):
    def test_refus_par_code(self):
        for url in ("https://www.navily.com/port/x", "https://www.facebook.com/x", "ftp://x.hr/", "pas une adresse"):
            self.assertFalse(cf.garder({"url": url}, set()), url)
        self.assertFalse(cf.garder({"url": "https://pp-telascica.hr/"}, {"https://pp-telascica.hr/"}))
        self.assertTrue(cf.garder({"url": "https://pp-telascica.hr/pravila/"}, set()))


if __name__ == "__main__":
    unittest.main()
