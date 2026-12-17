"""D125 : « Préparer sa croisière » par bassin, parties tirées des tables (sans construire le site)."""
import unittest

import donnees
import i18n
import page_preparer as p


class TestPreparer(unittest.TestCase):
    def test_points_cardinaux(self):
        self.assertEqual([p.point(x) for x in (0, 44, 90, 200, 247.5, 315, 359)], ["N", "NE", "E", "S", "O", "NO", "N"])

    def test_vent_le_plus_proche_par_dessus_l_antimeridien(self):
        grille = {(-18.0, 179.0): "fidji", (-18.0, 171.0): "ouest"}
        self.assertEqual(p.plus_proche(grille, -18.0, -179.5), "fidji")

    def test_formalite_officielle_et_pratique(self):
        ligne = {"declaration": "déclaration en ligne", "frais": "", "note": "port d'entrée seul.", "fiabilite": "officiel",
                 "source": "https://www.customs.govt.nz/yachts", "verifie_le": "2026-12-17"}
        texte = p.texte_formalite(ligne)
        self.assertTrue(texte.startswith("Déclaration en ligne. Port d&#x27;entrée seul."), texte)
        self.assertIn("Relevé le 17 décembre 2026 sur customs.govt.nz", texte)
        self.assertIn("récits de navigateurs", p.texte_formalite({**ligne, "fiabilite": "pratique"}))

    def test_pages_des_bassins(self):
        """Chaque bassin a sa page ; hors Antilles, ses formalités couvrent assez de pays pour être proposées aux moteurs."""
        d = donnees.charger()
        for b in donnees.bassins_publies(d):
            page = p.construire(donnees.vue(d, b))
            self.assertEqual(page["chemin"], f"fr/{b['slug']['fr']}/preparer-sa-croisiere/index.html")
            self.assertFalse(page["noindex"], b["cle"])
            self.assertNotIn("{{", page["contenu"])

    def test_adresses_traduites(self):
        corr = i18n.correspondances(donnees.charger(), "en")
        self.assertEqual(corr["/fr/antilles/preparer-sa-croisiere/"], "/en/caribbean/plan-your-cruise/")
        self.assertEqual(corr["/fr/mediterranee/preparer-sa-croisiere/"], "/en/mediterranean/plan-your-cruise/")


if __name__ == "__main__":
    unittest.main()
