"""python3 -m unittest discover -s site/tests -p test_clearance_fiche.py

Module « Faire sa clearance ici » des fiches (D099, revu le 14/12) : bureau de la baie, horaires lisibles, démarches
dans l'ordre avec leur bouton, Bateau et équipage mis en avant, renvoi depuis la ligne Douane de « En bref ».
"""
import sys
import unittest
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent))
import page_lieu  # noqa: E402
import passages  # noqa: E402


def lieu(cle, lat, lon):
    return {"ext_key": cle, "lat": lat, "lon": lon}


class ClearanceFiche(unittest.TestCase):
    def test_horaires_lisibles(self):
        self.assertEqual(page_lieu.texte_horaires("lun-ven 08:00-12:00,14:00-17:00; sam-dim 08:00-12:00"),
                         "Lun–ven 8 h–12 h, 14 h–17 h · sam–dim 8 h–12 h")
        self.assertEqual(page_lieu.texte_horaires("tlj 07:00-18:30"), "Tous les jours 7 h–18 h 30")

    def test_bureau_de_la_baie(self):
        fort_louis = next(c for c in passages.clearance() if c["cle"] == "marigot-fort-louis")
        siege = lieu(fort_louis["lieu"], 18.07, -63.085)
        baie = lieu("baie", 18.068, -63.088)  # à 0,2 mille : même baie
        loin = lieu("loin", 18.0, -63.0)
        d = {"lieux_par_cle": {siege["ext_key"]: siege}}
        bureau, formulaires = page_lieu.formulaires_fiche(d, baie, "MF")
        self.assertEqual(bureau["cle"], "marigot-fort-louis")
        self.assertTrue(bureau["horaires_texte"])
        self.assertTrue(any(f["type"] == "port" for f in formulaires))  # la clairance du port de Marigot
        bureau, formulaires = page_lieu.formulaires_fiche(d, loin, "MF")
        self.assertIsNone(bureau)
        self.assertFalse(any(f["type"] == "port" for f in formulaires))  # le pays seulement

    def test_module(self):
        self.assertEqual(page_lieu.bloc_clearance(None, []), "")
        bureau = {"nom": "Marigot, capitainerie", "horaires_texte": "lun-ven 08:00-12:00"}
        formulaires = [
            {"nom": "SailClear", "url": "https://www.sailclear.com/", "statut": "conseille", "type": "bateau_equipage",
             "fiabilite": "pratique", "note": "Abonnement payant", "verifie_le": "2026-12-13"},
            {"nom": "Douane", "url": "https://exemple.gouv.fr/", "statut": "obligatoire", "type": "bateau_equipage",
             "fiabilite": "officiel", "note": "", "verifie_le": "2026-12-12"}]
        h = page_lieu.bloc_clearance(bureau, formulaires)
        self.assertIn('id="clearance"', h)
        self.assertIn("Lun–ven 8 h–12 h", h)
        self.assertLess(h.index("Douane"), h.index("SailClear"))  # l'obligatoire d'abord
        self.assertEqual(h.count(">Remplir"), 2)
        self.assertIn("service privé", h)
        self.assertIn('href="/fr/compte/#papiers"', h)  # Bateau et équipage, en évidence
        self.assertIn("vérifiés le 13/12/2026", h)

    def test_douane_renvoie_au_module(self):
        fiche = {"attributs": []}
        rubriques = [("Douane", "Clearance sur place", "")]
        self.assertIn('href="#clearance"', page_lieu.bloc_rubriques_bref(fiche, rubriques, True))
        self.assertNotIn('href="#clearance"', page_lieu.bloc_rubriques_bref(fiche, rubriques))


if __name__ == "__main__":
    unittest.main()
