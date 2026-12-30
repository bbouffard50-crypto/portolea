"""PYTHONPATH=tests python3 -m unittest tests.test_secteurs_traductions   (depuis site/)

Points cardinaux des traductions (sécurité de navigation) : « O » est l'ouest en français et l'est (Ost) en allemand. Aucune
ligne de data/traductions/{de,pl,en}.csv ne garde une longitude ouest écrite « O » ni une liste de secteurs qui n'est pas
l'image de celle du source ; etl/traduire.py réécrit ce qu'il peut et refuse le reste (défaut « secteurs »).
"""
import sys
import unittest
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent))
sys.path.insert(0, str(ICI.parent.parent / "etl"))
import corriger_secteurs as cs  # noqa: E402
import traduire  # noqa: E402

ABRI = "Le mouillage est abrité des secteurs N, SE, S, SO, O, NO ; la houle de NE, E y fait rouler."


class Examen(unittest.TestCase):
    def test_francais_reste_tel_quel(self):
        self.assertEqual(cs.examiner("47°34,57′ N  2°17,05′ O", "47°34,57′ N  2°17,05′ O", "de"), ("47°34,57′ N  2°17,05′ W", []))
        self.assertEqual(cs.examiner(ABRI, "Geschützt vor den Sektoren N, SE, S, SO, O, NO; Schwell aus NE, E rollt.", "de"),
                         ("Geschützt vor den Sektoren N, SE, S, SW, W, NW; Schwell aus NE, E rollt.", []))
        self.assertEqual(cs.examiner("La houle d’O et de NO entre.", "Swell from O and NO comes in.", "en"),
                         ("Swell from W and NW comes in.", []))
        self.assertEqual(cs.examiner("SO⟦0⟧⟦1⟧16⟦2⟧", "SO⟦0⟧⟦1⟧16⟦2⟧", "pl"), ("SW⟦0⟧⟦1⟧16⟦2⟧", []))
        self.assertEqual(cs.examiner("La houle vient de l’O. Réservation par téléphone.", "Der Schwell kommt aus O. Reservierung per Telefon.", "de"),
                         ("Der Schwell kommt aus W. Reservierung per Telefon.", []))
        self.assertEqual(cs.examiner("Abrité des vents du N, de l’O et du SE.", "Geschützt vor Winden aus N, O und SE.", "de"),
                         ("Geschützt vor Winden aus N, W und SE.", []))

    def test_traduction_juste_intacte(self):
        for lg, texte in (("de", "Geschützt vor den Sektoren N, SO, S, SW, W, NW; Schwell aus NO, O rollt."),  # O = Ost
                          ("de", "Geschützt vor den Sektoren N, SE, S, SW, W, NW; Schwell aus NE, E rollt."),
                          ("de", "Geschützt vor N, SO, S, SW, W und NW; bei NO- bis O-Wind rollt es."),
                          ("de", "Geschützt vor N, SO, S, SW, W, NW; Schwell aus Nordost und Ost rollt."),
                          ("pl", "Osłonięte od sektorów N, SE, S, SW, W, NW; fala z NE, E kołysze."),
                          ("en", "Sheltered from N, SE, S, SW, W and NW; NE and E swell makes it roll.")):
            self.assertEqual(cs.examiner(ABRI, texte, lg), (texte, []), texte)
        self.assertEqual(cs.examiner("12°27,09′ S  130°49,22′ E", "12°27,09′ S  130°49,22′ O", "de")[1], [])  # 130° Ost
        self.assertEqual(cs.examiner(ABRI, ABRI, "es"), (ABRI, []))  # O = oeste : l'espagnol garde la notation française

    def test_noms_propres(self):
        for nom in ("Man O War Albury Ferry Dock", "Île O Fruits", "O P'tit Barjau", "Où se trouve Te Ao O Mutu Harbour ?",
                    "Postes jusqu’à 4,5 m aux pontons O et N.", "N° 1 sur 10 mouillages classés", "Écrivez par e-mail, E-Mail.",
                    "Mouillage au S de O Grove.", "Le grand-père de O. Henry y est né.", "Appel « O Seixo » en VHF 09."):
            for lg in cs.LANGUES:
                self.assertEqual(cs.examiner(nom, nom, lg), (nom, []), nom)

    def test_ecarts(self):
        for lg, texte in (("de", "Geschützt vor den Sektoren N, SO, S, SW, W, NW; Schwell aus NNO, O rollt."),  # NNO pour NE
                          ("de", "Geschützt vor den Sektoren N, SO, S, SW, W, NW; Schwell aus NW, O rollt."),  # NW pour NE
                          ("de", "Geschützt vor den Sektoren N, SO, S, SW, W; Schwell aus NO, O rollt."),  # NO oublié
                          ("en", "Sheltered from N, SE, S, SW, W and NW; NE swell makes it roll."),  # E oublié
                          ("pl", "Osłonięte ze wszystkich sektorów; fala kołysze.")):
            corrige, ecarts = cs.examiner(ABRI, texte, lg)
            self.assertTrue(ecarts, texte)
            self.assertEqual(corrige, texte)  # une ligne à trancher n'est pas touchée

    def test_polonais_maison(self):
        self.assertEqual(cs.examiner("Abrité des secteurs N, NE, E, O, NO.", "Osłonięte od sektorów P, PN-E, W, Z, PN-Z.", "pl"),
                         ("Osłonięte od sektorów N, NE, E, W, NW.", []))  # « W » y était wschód, l'est
        texte = "O ile nie podano inaczej, osłonięte od sektorów N, NE. W zatoce fala z W."
        self.assertEqual(cs.examiner("Sauf mention contraire, abrité des secteurs N, NE. Dans la baie, houle d’O.", texte, "pl"), (texte, []))

    def test_le_traducteur_refuse(self):
        self.assertIn("secteurs", traduire.defauts(ABRI, "Geschützt vor den Sektoren N, SE, S, SO, O, NO; Schwell aus NE, E rollt.", "de"))
        self.assertIn("secteurs", traduire.defauts("2°17,05′ O", "2°17,05′ O", "de"))
        self.assertEqual(traduire.defauts(ABRI, "Geschützt vor den Sektoren N, SO, S, SW, W, NW; Schwell aus NO, O rollt.", "de"), [])
        self.assertEqual(traduire.defauts("2°17,05′ O", "2°17,05′ O", "es"), [])
        for lg in ("de", "en", "pl"):
            self.assertEqual(traduire.ROSE[lg].split(", ")[6], "W")
            self.assertIn(traduire.ROSE[lg], traduire.consigne(lg))


class Tables(unittest.TestCase):
    def test_aucune_ligne_fausse(self):
        """Chaque ligne des tables : rien à réécrire, rien à trancher. En cas d'échec : python3 etl/corriger_secteurs.py de pl en
        corrige les abréviations restées en français et liste les lignes à reprendre à la main."""
        for lg in cs.LANGUES:
            with self.subTest(langue=lg):
                _, corrigees, a_trancher = cs.passer(lg)
                self.assertEqual(sorted(corrigees)[:20], [], "abréviations françaises restées dans la traduction")
                self.assertEqual([(r["cle"], e) for r, e in a_trancher][:20], [], "secteurs qui ne sont pas l'image du source")


if __name__ == "__main__":
    unittest.main()
