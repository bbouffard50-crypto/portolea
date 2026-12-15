"""python3 -m unittest discover -s site/tests -p "test_bassin.py"

Bassin en données (D101) : chargement du bassin antilles et d'un bassin fictif sans lieu, emprise de contrôle, langues partagées,
et plus aucun « Antilles » / « Caraïbes » écrit en dur dans le Python du site et de l'ETL (docstrings et commentaires exceptés).
"""
import ast
import io
import sys
import tokenize
import unittest
from pathlib import Path

ICI = Path(__file__).resolve().parent
RACINE = ICI.parent.parent
sys.path.insert(0, str(ICI.parent))
sys.path.insert(0, str(RACINE / "etl"))
import bassin  # noqa: E402
import donnees  # noqa: E402
import i18n  # noqa: E402
import import_points_gps as imp  # noqa: E402
import noms_zones  # noqa: E402

MOTS = ("Antilles", "Caraïbes")


class Antilles(unittest.TestCase):
    def test_bassin_courant(self):
        b = bassin.courant()
        self.assertEqual((b["cle"], b["slug"]["fr"], b["nom"]["fr"]), ("antilles", "antilles", "Antilles"))
        self.assertEqual(len(b["pays"]), 32)  # Panama (D110)
        self.assertEqual(b["emprise"], {"lat": (5.0, 30.0), "lon": (-90.0, -55.0)})
        self.assertEqual(bassin.chemin(b, "en"), "/en/caribbean/")
        self.assertEqual(donnees.BASSIN, "antilles")
        self.assertEqual((donnees.DU_BASSIN, donnees.AU_BASSIN, donnees.ETENDUE_MAJ), ("des Antilles", "aux Antilles", "De Miami au Venezuela"))
        self.assertEqual(len(donnees.REGIONS), 7)  # Panama : San Blas (D110)
        self.assertEqual({c.split("/")[0] for _, _, cles in donnees.REGIONS for c in cles} | donnees.HORS_ACCUEIL, set(b["pays"]))

    def test_pays_depuis_la_table(self):
        """Les 31 pays du bassin viennent de data/ref/pays.csv ; leurs noms français (ils font les URL) sont inchangés."""
        self.assertEqual(set(imp.PAYS), set(bassin.courant()["pays"]))
        self.assertEqual(imp.PAYS["BQ"], "Pays-Bas caribéens")
        self.assertEqual(imp.PAYS["VG"], "Îles Vierges britanniques")
        self.assertEqual(bassin.noms_pays("en", ["MQ", "VC"]), {"MQ": "Martinique", "VC": "Saint Vincent and the Grenadines"})
        self.assertGreater(len(bassin.pays()), 200)  # la table couvre le monde, pas seulement le bassin

    def test_segments_et_langues(self):
        self.assertEqual(i18n.SEGMENTS["antilles"], {"en": "caribbean", "de": "karibik", "es": "caribe", "pl": "karaiby"})
        self.assertEqual(i18n.LANGUES, tuple(bassin.langues()["site"]))
        self.assertTrue(set(i18n.LANGUES) <= set(noms_zones.LANGUES))  # une seule liste de langues (data/ref/langues.json)
        self.assertEqual(i18n.NOMS["pl"], "Polski")


class Essai(unittest.TestCase):
    """Un bassin fictif, fichier seul : un pays, zéro lieu."""

    def setUp(self):
        self.dossier = bassin.DOSSIER
        bassin.DOSSIER = ICI / "bassins"
        bassin.charger.cache_clear()

    def tearDown(self):
        bassin.DOSSIER = self.dossier
        bassin.charger.cache_clear()

    def test_se_charge(self):
        b = bassin.charger("essai")
        self.assertEqual((b["cle"], b["pays"], b["fond"]), ("essai", ["FR"], "essai"))
        self.assertEqual(bassin.chemin(b, "pl"), "/pl/proba/")
        self.assertEqual(sum(b["rose_des_vents"].values()), 100)
        self.assertEqual(b["regions"][0]["zones"], ["FR"])
        self.assertIn("essai", bassin.slugs())

    def test_fichier_invalide(self):
        with self.assertRaises(FileNotFoundError):
            bassin.charger("atlantide")


class Emprise(unittest.TestCase):
    def test_bassin_refuse_hors_emprise(self):
        b = bassin.courant()
        bassin.verifier_position(14.6, -61.05, b, "x")  # Fort-de-France
        with self.assertRaises(ValueError):
            bassin.verifier_position(43.3, 5.4, b, "x")  # Marseille
        with self.assertRaises(ValueError):
            imp.parse_coord("43.3", "lat", "x")

    def test_sans_bassin_le_monde(self):
        bassin.verifier_position(43.3, 5.4)
        bassin.verifier_position(-45.0, 170.0)
        self.assertEqual(bassin.emprise(), bassin.MONDE)
        with self.assertRaises(ValueError):
            bassin.verifier_position(91.0, 0.0)


class RienEnDur(unittest.TestCase):
    def test_aucun_nom_de_bassin_dans_le_code(self):
        """site/*.py et etl/*.py : les mots du bassin n'apparaissent plus que dans les docstrings et les commentaires."""
        fautes = []
        for chemin in sorted(list((RACINE / "site").glob("*.py")) + list((RACINE / "etl").glob("*.py"))):
            source = chemin.read_text(encoding="utf-8")
            if not any(m in source for m in MOTS):
                continue
            doc = set()
            for noeud in ast.walk(ast.parse(source)):
                if isinstance(noeud, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and ast.get_docstring(noeud, clean=False) is not None:
                    premier = noeud.body[0].value
                    doc.update(range(premier.lineno, premier.end_lineno + 1))
            for tok in tokenize.generate_tokens(io.StringIO(source).readline):
                if tok.type == tokenize.STRING and any(m in tok.string for m in MOTS) and tok.start[0] not in doc:
                    fautes.append(f"{chemin.relative_to(RACINE)}:{tok.start[0]}")
        self.assertEqual(fautes, [])


if __name__ == "__main__":
    unittest.main()
