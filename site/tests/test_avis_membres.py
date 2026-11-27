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
        # roulis (sécurité) : fiche à 10 (calme) ; avis 8 (×1 ×2, plus bas), 10 (×1,5), 1 (×0,5 ×2) → (5×10 + 16 + 15 + 1) / (5 + 4,5)
        note, valeur, n = evaluation.note_avec_avis("roulis", 10, AVIS, AUJOURD_HUI)
        self.assertAlmostEqual(note, 82 / 9.5, places=3)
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


class Ponderation(unittest.TestCase):
    """D072 : poids de la fiche selon sa source, sécurité asymétrique, conditions, faits, écarts à arbitrer."""
    def avis(self, criteres=None, faits=None, conditions=None, note=4):
        return {"note": note, "visite": "2026-11", "confiance": False, "criteres": criteres or {}, "faits": faits or {}, "conditions": conditions or {}}

    def test_poids_de_la_fiche_selon_sa_source(self):
        a = {"_fondateur": {"roulis"}}
        self.assertEqual([evaluation.n0_fiche(a, "roulis", "saisi"), evaluation.n0_fiche(a, "eau", "saisi"),
                          evaluation.n0_fiche(a, "tenue", "calcule"), evaluation.n0_fiche(a, "plage", None)], [10, 5, 3, 0])
        avis = [self.avis({"plage": "remarquable"})]
        fondateur = evaluation.evaluer({"plage": "belle", "_fondateur": {"plage"}}, avis)
        guides = evaluation.evaluer({"plage": "belle"}, avis)
        note = lambda s: {c["cle"]: c["note"] for c in s["criteres"]}["plage"]  # noqa: E731
        self.assertEqual((note(fondateur), note(guides)), (round(90 / 11, 1), round(50 / 6, 1)))  # (10×8 + 10)/11, (5×8 + 10)/6

    def test_securite_baisse_des_un_avis_hausse_a_deux(self):
        self.assertEqual(evaluation.note_avec_avis("approche", 8, [self.avis({"approche": "nuit"})], AUJOURD_HUI), (None, None, 0))
        note, _, n = evaluation.note_avec_avis("approche", 8, [self.avis({"approche": "nuit"})] * 2, AUJOURD_HUI)
        self.assertEqual((round(note, 3), n), (round(60 / 7, 3), 2))
        note, _, _ = evaluation.note_avec_avis("approche", 8, [self.avis({"approche": "delicate"})], AUJOURD_HUI)
        self.assertAlmostEqual(note, (5 * 8 + 2 * 3) / 7)  # un avis plus bas pèse double
        note, _, _ = evaluation.note_avec_avis("eau", 8, [self.avis({"eau": "cristalline"})], AUJOURD_HUI)
        self.assertAlmostEqual(note, 50 / 6)  # confort : symétrique

    def test_conditions_du_sejour(self):
        gros_temps = {"houle": "forte"}
        note, _, _ = evaluation.note_avec_avis("roulis", 8, [self.avis({"roulis": "tres"}, conditions=gros_temps)], AUJOURD_HUI)
        self.assertAlmostEqual(note, (5 * 8 + 1 * 1) / 6)  # × 0,5 (gros temps) × 2 (sécurité plus basse)
        note, _, _ = evaluation.note_avec_avis("roulis", None, [self.avis({"roulis": "calme"}, conditions={"force": "tres_fort"}),
                                                              self.avis({"roulis": "certaines"})], AUJOURD_HUI)
        self.assertAlmostEqual(note, (1.5 * 10 + 5) / 2.5)

    def test_ancre(self):
        tenu, derape = self.avis(faits={"tenue_experience": "bonne"}), self.avis(faits={"tenue_experience": "derapages"})
        self.assertEqual(evaluation.criteres_avis(derape), {"tenue": "incertaine"})
        self.assertEqual(evaluation.note_avec_avis("tenue", 10, [tenu], AUJOURD_HUI), (None, None, 0))  # « a tenu » ne baisse pas 10
        self.assertAlmostEqual(evaluation.note_avec_avis("tenue", 10, [derape], AUJOURD_HUI, n0=3)[0], (3 * 10 + 2 * 4) / 5)
        self.assertEqual(evaluation.etat_avis("tenue", "excellente", "bonne"), "confirme")

    def test_etat(self):
        self.assertEqual([evaluation.etat_avis("eau", None, "claire"), evaluation.etat_avis("eau", "claire", "claire"),
                          evaluation.etat_avis("eau", "claire", "cristalline"), evaluation.etat_avis("eau", "claire", "trouble"),
                          evaluation.etat_avis("surete", "aucun", "vigilance")], ["complete", "confirme", "ecart", "conflit", "conflit"])

    def test_faits_des_avis(self):
        f = evaluation.faits_avis([self.avis(faits={"profondeur_m": 4, "fond": ["sable"], "prix_montant": 20, "prix_devise": "XCD", "prix_unite": "nuit"}),
                                   self.avis(faits={"profondeur_m": 5, "amarrage": "bouee", "prix_montant": 90, "prix_unite": "bateau"})])
        self.assertEqual(f, {"profondeur": ("4–5", True), "fond": ("sable", False), "amarrage": ("bouee", False),
                             "prix_montant": ("20", False), "prix_devise": ("XCD", False)})
        self.assertEqual(evaluation.faits_avis([self.avis(faits={"profondeur_m": 3}), self.avis(faits={"profondeur_m": 12})])["profondeur"],
                         ("3–12", False))  # trop dispersé pour confirmer

    def test_ecarts(self):
        a = {"roulis": "leger", "eau": "claire", "fond": "sable", "amarrage": "ancre?;bouee?", "profondeur": "3-5", "approche": "jour",
             "surete": "aucun", "abri_de": "NE;E;SE"}
        avis = ([self.avis({"roulis": "tres", "eau": "trouble"}, {"fond": ["corail"], "profondeur_m": 12, "amarrage": "ancre"}, note=1)]
                + [self.avis({"eau": "trouble"}, note=1)] * 2)
        e = {(x["cle"], x["type"]): x for x in evaluation.ecarts(a, avis, aujourd_hui=AUJOURD_HUI)}
        self.assertEqual(set(e), {("roulis", "securite"), ("eau", "confort"), ("fond", "fait"), ("profondeur", "fait"), ("etoiles", "etoiles")})
        self.assertEqual((e["eau", "confort"]["valeur"], e["eau", "confort"]["n"], e["eau", "confort"]["fiche"]), ("trouble", 3, "Claire"))
        self.assertEqual(e["roulis", "securite"]["avis"], "Très rouleur")
        self.assertEqual(evaluation.ecarts(a, avis[1:], aujourd_hui=AUJOURD_HUI), [])  # deux avis : le confort attend le troisième
        vieux = [{**x, "visite": "2023-01"} for x in avis]
        self.assertEqual([x["type"] for x in evaluation.ecarts(a, vieux, aujourd_hui=AUJOURD_HUI)], ["etoiles"])  # seuls les récents


class Export(unittest.TestCase):
    def test_lignes_et_csv(self):
        avis = [{"id": 9, "ext_key": "b", "note": 3, "visite": "2026-08-01", "cree_le": "2026-11-20T10:00:00+00:00", "membre_id": "u2", "criteres": {}},
                {"id": 7, "ext_key": "a", "note": 4, "visite": "2026-10-01", "cree_le": "2026-11-25T10:00:00+00:00", "membre_id": "u1",
                 "criteres": {"paysage": "tres_beau", "roulis": "leger"}, "texte": "jamais exporté"}]
        rows = avis_membres.lignes(avis, {"u1": "confiance"})
        self.assertEqual([r["lieu"] for r in rows], ["a", "b"])
        self.assertEqual(rows[0], {"id": 7, "lieu": "a", "note": 4, "visite": "2026-10", "cree_le": "2026-11-25", "confiance": "oui",
                                   "criteres": '{"paysage":"tres_beau","roulis":"leger"}', "conditions": "{}", "faits": "{}"})
        self.assertEqual(rows[1]["confiance"], "non")
        with tempfile.TemporaryDirectory() as d:
            chemin = Path(d) / "avis.csv"
            avis_membres.ecrire(rows, chemin)
            with chemin.open(encoding="utf-8") as f:
                self.assertEqual(next(csv.reader(f)), avis_membres.COLONNES)
            lu = evaluation.lire_avis(chemin)
            self.assertEqual(lu["a"][0], {"id": 7, "note": 4, "visite": "2026-10", "confiance": True, "criteres": {"paysage": "tres_beau", "roulis": "leger"},
                                         "conditions": {}, "faits": {}})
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
