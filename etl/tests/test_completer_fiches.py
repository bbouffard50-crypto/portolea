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


class Anciennes(unittest.TestCase):
    def test_lignes_reecrites_gardees(self):
        import tempfile
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "ia.csv"
            ent = "lieu,champ,valeur,confiance,source,url,justification,date,relu\r\n"
            f.write_bytes((ent + "a,fond,sable,haute,web,u,j,2026-11-25,oui\r\na,bouees,5,moyenne,web,u,j,2026-11-25,oui\r\n"
                           "b,fond,vase,haute,web,u,j,2026-11-25,oui\r\n").encode())
            avant = cf.lignes_ia(f, "a")
            f.write_bytes((ent + "b,fond,vase,haute,web,u,j,2026-11-25,oui\r\na,fond,roche,haute,web,u,j,2026-12-19,oui\r\n").encode())
            self.assertEqual(cf.garder_anciennes(f, "a", avant), 1)  # bouees revient ; fond garde la nouvelle valeur
            rows = {(r["lieu"], r["champ"]): r["valeur"] for r in cf.lignes_ia(f, "a")}
            self.assertEqual(rows, {("a", "fond"): "roche", ("a", "bouees"): "5"})
            self.assertNotIn(b"\n\n", f.read_bytes().replace(b"\r\n", b"\n").replace(b"\n\n\n", b""))


if __name__ == "__main__":
    unittest.main()
