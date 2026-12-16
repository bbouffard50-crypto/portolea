"""Bloc « Marées » des fiches (D118, page_lieu.bloc_marees) et faits « Marée » et « Courant » séparés."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import attributs_mouillage  # noqa: E402
import attributs_port  # noqa: E402
import page_lieu  # noqa: E402
import referentiel  # noqa: E402


class BlocMarees(unittest.TestCase):
    def setUp(self):
        self.m = page_lieu.constantes_marees()
        self.fort = next(k for k, v in self.m.items() if v["marnage"] >= 3)
        self.faible = next(k for k, v in self.m.items() if v["marnage"] < 0.6)

    def test_grand_marnage(self):
        b = page_lieu.bloc_marees(self.fort, {}, None)
        self.assertIn('data-maree hidden', b)
        self.assertIn('data-maree-donnees>{"c":[', b)
        self.assertIn("annuaire des marées officiel", b)

    def test_faible_marnage_sauf_maree_oui(self):
        self.assertEqual(page_lieu.bloc_marees(self.faible, {}, None), "")
        self.assertEqual(page_lieu.bloc_marees(self.faible, {"courant": "oui"}, None), "")
        self.assertIn("data-maree", page_lieu.bloc_marees(self.faible, None, {"maree": "oui"}))
        self.assertEqual(page_lieu.bloc_marees("inconnu/lieu", {"maree": "oui"}), "")

    def test_fenetre_d_acces(self):
        self.assertIn('"acces":2.5', page_lieu.bloc_marees(self.fort, None, {"acces_maree": "ecluse", "acces_fenetre": "2,5"}))
        self.assertNotIn('"acces"', page_lieu.bloc_marees(self.fort, None, {"acces_maree": "non", "acces_fenetre": "2"}))
        self.assertNotIn('"acces"', page_lieu.bloc_marees(self.fort, None, {"acces_maree": "seuil", "acces_fenetre": "selon"}))


class Faits(unittest.TestCase):
    def test_deux_faits(self):
        for genre in ("mouillage", "port"):
            cles = [c for c, _, _ in referentiel.champs(genre)]
            self.assertIn("maree", cles)
            self.assertIn("courant", cles)
            self.assertIn("courant_detail", cles)

    def test_picto_et_faits_du_port(self):
        bateaux = next(p for p in attributs_mouillage.pictos({"courant": "oui", "courant_detail": "fort dans la passe"}) if p[0] == "bateaux")
        self.assertIn("Courant : fort dans la passe", bateaux[3])
        self.assertNotIn("Marée", bateaux[3])
        self.assertIn(("Courant", "fort dans la passe"), attributs_port.faits_fiche({"courant": "oui", "courant_detail": "fort dans la passe"}))
        self.assertIn(("Marée", "À prendre en compte"), attributs_port.faits_fiche({"maree": "oui"}))

    def test_assechement_et_acces(self):
        for genre in ("mouillage", "port"):
            cles = [c for c, _, _ in referentiel.champs(genre)]
            self.assertTrue({"assechement", "acces_maree", "acces_fenetre", "acces_detail"} <= set(cles), genre)
        a = {"assechement": "oui", "acces_maree": "seuil", "acces_fenetre": "1.5", "acces_detail": "Seuil à 2 m.", "_web": {"acces_detail"}}
        bateaux = next(p for p in attributs_mouillage.pictos(a) if p[0] == "bateaux")
        self.assertEqual(bateaux[3], "Assèche à basse mer · Seuil : accès de PM − 1 h 30 à PM + 1 h 30 · Seuil à 2 m, à confirmer")
        self.assertEqual(attributs_port.faits_fiche({"assechement": "non", "acces_maree": "non"}), [])
        self.assertEqual(attributs_port.faits_fiche({"acces_maree": "ecluse", "acces_fenetre": "2"}),
                         [("Marée et accès", "Écluse : accès de PM − 2 h à PM + 2 h")])


if __name__ == "__main__":
    unittest.main()
