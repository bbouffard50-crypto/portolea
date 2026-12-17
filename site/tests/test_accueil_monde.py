"""L'accueil montre les mieux notés du monde : un vivier par bassin, dont accueil.js montre chaque jour un mouillage par bassin."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import page_accueil  # noqa: E402


class Vivier(unittest.TestCase):
    def test_les_premiers_de_chaque_bassin_pays_differents_d_abord(self):
        palmares = [["a1", "a2", "a3", "a4"], ["m1", "m2"], [], ["p1"]]
        pays = {"a1": "TT", "a2": "TT", "a3": "MQ", "a4": "GP", "m1": "FR", "m2": "FR", "p1": "NC"}.get
        notes = dict.fromkeys(["a1", "a2", "a3", "a4", "m1", "m2", "p1"], 8.0)
        # a2 cède sa place : Trinité-et-Tobago y est déjà ; m2 reste, faute d'un autre pays en Méditerranée ; un bassin vide disparaît
        self.assertEqual(page_accueil.vivier(palmares, notes, pays, 3), [["a1", "a3", "a4"], ["m1", "m2"], ["p1"]])

    def test_un_autre_pays_moins_bien_note_ne_passe_pas_devant(self):
        palmares = [["corse1", "corse2", "corse3", "grece"]]
        notes = {"corse1": 8.1, "corse2": 7.8, "corse3": 7.7, "grece": 6.9}
        pays = {"corse1": "FR", "corse2": "FR", "corse3": "FR", "grece": "GR"}.get
        self.assertEqual(page_accueil.vivier(palmares, notes, pays, 3), [["corse1", "corse2", "corse3"]])

    def test_garde_l_ordre_du_palmares(self):
        # le palmarès met les classés avant les estimés : le premier du bassin reste le classé
        self.assertEqual(page_accueil.vivier([["classe", "estime"]], {"classe": 7.0, "estime": 9.0}, lambda k: k, 3), [["classe", "estime"]])


if __name__ == "__main__":
    unittest.main()
