"""Avis des membres dans le score et sur la fiche (D042, lot 4) : export CSV (etl/avis_membres.py), moyenne bayésienne
(evaluation.py), bloc Avis statique (page_lieu.bloc_avis), affichage en direct (avis.js)."""
import csv
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ICI = Path(__file__).resolve().parent
RACINE = ICI.parent.parent
sys.path.insert(0, str(ICI.parent))
sys.path.insert(0, str(RACINE / "etl"))
import avis_membres  # noqa: E402
import evaluation  # noqa: E402
import page_lieu  # noqa: E402

AVIS = [{"note": 4, "visite": "2026-10", "confiance": False, "criteres": {"roulis": "leger", "paysage": "tres_beau"}},
        {"note": 5, "visite": "2026-09", "confiance": True, "criteres": {"roulis": "calme"}},
        {"note": 2, "visite": "2023-01", "confiance": False, "criteres": {"roulis": "tres", "surete": "vols"}}]
AUJOURD_HUI = date(2026, 11, 25)


class Bayesien(unittest.TestCase):
    def test_poids(self):
        self.assertEqual(evaluation.poids_avis(AVIS[0], AUJOURD_HUI), 1.0)
        self.assertEqual(evaluation.poids_avis(AVIS[1], AUJOURD_HUI), 1.5)   # contributeur de confiance
        self.assertEqual(evaluation.poids_avis(AVIS[2], AUJOURD_HUI), 0.5)   # plus de 24 mois
        self.assertEqual(evaluation.poids_avis({"note": 3, "visite": ""}, AUJOURD_HUI), 1.0)

    def test_note_avec_avis(self):
        # roulis : fiche à 10 (calme) ; avis 8 (×1), 10 (×1,5), 1 (×0,5) → (5×10 + 8 + 15 + 0,5) / (5 + 3) = 9,19
        note, valeur, n = evaluation.note_avec_avis("roulis", 10, AVIS, AUJOURD_HUI)
        self.assertAlmostEqual(note, 73.5 / 8, places=3)
        self.assertEqual(n, 3)
        self.assertIn(valeur, ("leger", "calme", "tres"))  # une seule occurrence chacun : la plus citée est l'une d'elles
        # critère inconnu sur la fiche : la moyenne pondérée des avis seule, valeur la plus citée
        note, valeur, n = evaluation.note_avec_avis("surete", None, AVIS, AUJOURD_HUI)
        self.assertEqual((round(note, 1), valeur, n), (3.0, "vols", 1))
        self.assertEqual(evaluation.note_avec_avis("eau", 8, AVIS, AUJOURD_HUI), (None, None, 0))

    def test_evaluer_avec_avis(self):
        a = {"roulis": "calme", "approche": "jour", "surete": "aucun", "fond": "sable", "abri_de": "NE, E, SE"}
        sans, avec = evaluation.evaluer(a, avis=[]), evaluation.evaluer(a, avis=AVIS)
        crit = {c["cle"]: c for c in avec["criteres"]}
        self.assertEqual(crit["roulis"]["avis"], 3)
        self.assertLess(crit["roulis"]["note"], {c["cle"]: c for c in sans["criteres"]}["roulis"]["note"])
        self.assertEqual(crit["roulis"]["valeur"], "calme")          # la valeur de la fiche reste affichée
        self.assertEqual(crit["paysage"]["origine"], "avis")          # inconnu sur la fiche : pris des avis
        self.assertEqual(crit["paysage"]["valeur_libelle"], "Très beau")
        self.assertEqual(crit["eau"]["avis"], 0)
        self.assertEqual((sans["nb_avis"], avec["nb_avis"]), (0, 3))
        self.assertEqual(evaluation.evaluer({"roulis": "calme"})["nb_avis"], 0)  # sans _lieu : aucun avis cherché

    def test_resume(self):
        self.assertEqual(evaluation.resume_avis(AVIS), (3, 3.7, {5: 1, 4: 1, 3: 0, 2: 1, 1: 0}))
        self.assertEqual(evaluation.resume_avis([]), (0, None, {}))


class Export(unittest.TestCase):
    def test_lignes_et_csv(self):
        avis = [{"id": 9, "ext_key": "b", "note": 3, "visite": "2026-08-01", "cree_le": "2026-11-20T10:00:00+00:00", "membre_id": "u2", "criteres": {}},
                {"id": 7, "ext_key": "a", "note": 4, "visite": "2026-10-01", "cree_le": "2026-11-25T10:00:00+00:00", "membre_id": "u1",
                 "criteres": {"paysage": "tres_beau", "roulis": "leger"}, "texte": "jamais exporté"}]
        rows = avis_membres.lignes(avis, {"u1": "confiance"})
        self.assertEqual([r["lieu"] for r in rows], ["a", "b"])
        self.assertEqual(rows[0], {"id": 7, "lieu": "a", "note": 4, "visite": "2026-10", "cree_le": "2026-11-25", "confiance": "oui",
                                   "criteres": '{"paysage":"tres_beau","roulis":"leger"}'})
        self.assertEqual(rows[1]["confiance"], "non")
        with tempfile.TemporaryDirectory() as d:
            chemin = Path(d) / "avis.csv"
            avis_membres.ecrire(rows, chemin)
            with chemin.open(encoding="utf-8") as f:
                self.assertEqual(next(csv.reader(f)), avis_membres.COLONNES)
            lu = evaluation.lire_avis(chemin)
            self.assertEqual(lu["a"][0], {"note": 4, "visite": "2026-10", "confiance": True, "criteres": {"paysage": "tres_beau", "roulis": "leger"}})
            self.assertNotIn("jamais exporté", chemin.read_text(encoding="utf-8"))
        self.assertTrue(evaluation.AVIS_CSV.exists(), "le CSV existe, au moins vide, pour la construction")
        self.assertEqual(evaluation.lire_avis(RACINE / "nulle-part.csv"), {})


class Fiche(unittest.TestCase):
    def test_bloc_avis(self):
        vide = page_lieu.bloc_avis(True, [])
        self.assertIn("Aucun avis ni photo pour l’instant", vide)
        self.assertIn("Donner le premier avis", vide)
        self.assertIn('<div data-avis-liste></div>', vide)
        plein = page_lieu.bloc_avis(False, AVIS)
        self.assertIn("<strong>3 avis</strong> de marins, note moyenne 3,7 sur 5", plein)
        self.assertIn('class="l-avis l-avis--resume" data-avis-resume', plein)
        self.assertNotIn("n-btn", plein)
        self.assertIn("Donner mon avis", page_lieu.bloc_avis(True, AVIS))

    def test_script_affiche_les_avis_publies(self):
        js = (ICI.parent / "assets/avis.js").read_text(encoding="utf-8")
        for attendu in ("statut=eq.publie", "/rest/v1/membres_publics?select=id,pseudo,role", "/storage/v1/object/authenticated/photos/",
                        "data-avis-liste", "data-avis-resume", "afficherAvisPublies();", "l-avis-item__texte", "membre supprimé"):
            self.assertIn(attendu, js, attendu)
        self.assertNotIn("select=*&ext_key=eq.' + lieu + '&statut=eq.publie", js)  # colonnes listées : droits par colonne d'anon
        css = (ICI.parent / "assets/avis.css").read_text(encoding="utf-8")
        self.assertIn(".l-avis-liste", css)


if __name__ == "__main__":
    unittest.main()
