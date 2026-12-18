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
        clearance = {c["cle"]: c for c in passages.clearance()}
        fort_louis, galisbay = clearance["marigot-fort-louis"], clearance["marigot-galisbay"]
        marina = lieu(fort_louis["lieu"], 18.0695, -63.08769)
        baie = lieu(galisbay["lieu"], 18.06733, -63.09024)
        voisin = lieu("voisin", 18.069, -63.089)  # dans la baie, plus près de la marina que du mouillage
        loin = lieu("loin", 18.0, -63.0)
        d = {"lieux_par_cle": {marina["ext_key"]: marina, baie["ext_key"]: baie}}
        self.assertEqual(page_lieu.formulaires_fiche(d, marina, "MF")[0]["cle"], "marigot-fort-louis")
        for escale in (baie, voisin):  # au mouillage : le port de commerce, jamais le bureau de la marina (14/12)
            bureau, formulaires = page_lieu.formulaires_fiche(d, escale, "MF")
            self.assertEqual(bureau["cle"], "marigot-galisbay")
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
        self.assertEqual(h.count('data-sortie="clearance">Remplir'), 2)  # D119 : chaque bouton compté par /api/sortie
        self.assertIn("service privé", h)
        self.assertIn('href="/fr/compte/#papiers"', h)  # Bateau et équipage, en évidence
        self.assertIn("vérifiés le 13/12/2026", h)

    def test_douane_renvoie_au_module(self):
        fiche = {"attributs": []}
        rubriques = [("Douane", "Clearance sur place", "")]
        self.assertIn('href="#clearance"', page_lieu.bloc_rubriques_bref(fiche, rubriques, True))
        self.assertNotIn('href="#clearance"', page_lieu.bloc_rubriques_bref(fiche, rubriques))
        # sans ligne Douane (ports, fiches sans fait rédigé) : elle est posée, avec le bureau et le renvoi (14/12)
        h = page_lieu.bloc_rubriques_bref(fiche, [("Accès", "Annexe", "")], {"nom": "Marigot, port de commerce de Galisbay"})
        self.assertIn("Galisbay", h)
        self.assertEqual(h.count('href="#clearance"'), 1)
        self.assertIn("Formalités en ligne", page_lieu.ligne_douane(None))


if __name__ == "__main__":
    unittest.main()
