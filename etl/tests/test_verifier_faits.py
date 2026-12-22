"""Vérification des faits des textes rédigés (D131) : consignes de correction, refus non publié, journal."""
import csv
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "etl"))
import verifier_faits as vf  # noqa: E402

FAITS = [{"affirmation": "On mouille par 4 m.", "type": "securite"}, {"affirmation": "Fort bâti en 1745.", "type": "histoire"},
         {"affirmation": "Port d'entrée.", "type": "securite"}, {"affirmation": "Eau turquoise.", "type": "autre"}]


class Consignes(unittest.TestCase):
    def test_a_corriger(self):
        v = [{"statut": "confirme", "correction": "", "url": "guide"}, {"statut": "introuvable", "correction": "", "url": ""},
             {"statut": "contredit", "correction": "Plus port d'entrée depuis 2020.", "url": "https://x"}]
        c = vf.a_corriger(FAITS[:3], v)
        self.assertEqual(len(c), 2)
        self.assertTrue(c[0].startswith("HISTOIRE NON ÉTABLI"))
        self.assertIn("Plus port d'entrée depuis 2020.", c[1])
        self.assertIn("SÉCURITÉ INTROUVABLE", vf.a_corriger(FAITS[:1], [{"statut": "introuvable", "correction": "", "url": ""}])[0])


class Traitement(unittest.TestCase):
    def test_contredit_corrige_puis_refus_journalise(self):
        texte = {"histoire": [["1745", "Fort bâti."]], "evenements": []}
        appels = []

        def appel(t, modele, systeme, schema, web):
            appels.append(modele)
            if modele == "haiku":
                return {"faits": FAITS}
            if web:
                return {"faits": [{"n": 0, "statut": "confirme", "correction": "", "url": "guide"},
                                  {"n": 1, "statut": "contredit", "correction": "Plus port d'entrée.", "url": "https://x"},
                                  {"n": 2, "statut": "introuvable", "correction": "", "url": ""}]}
            return {"histoire": [["1745", "x" * 300]], "evenements": []}  # correction trop longue, ajustement aussi : refusée
        with tempfile.TemporaryDirectory() as t:
            with mock.patch.object(vf, "CACHE", Path(t)), mock.patch.object(vf, "JOURNAL", Path(t) / "j.csv"), \
                    mock.patch.object(vf.rf, "SORTIE", Path(t) / "d.csv"):
                o = vf.traiter("test", t, "zone:x", "X", texte, [], "frise", {}, ("", [], {}), appel)
                self.assertEqual(appels, ["haiku", "opus", "opus", "sonnet"])  # trop longue : une passe d’ajustement
                self.assertEqual([f["type"] for f in o["faits"]], ["securite", "securite", "histoire"])  # sécurité d'abord, sans « autre »
                self.assertTrue(o["refus"])
                self.assertEqual(vf.traiter("test", t, "zone:x", "X", texte, [], "frise", {}, ("", [], {}), appel), o)  # cache
                self.assertEqual(len(appels), 4)
                vf.journaliser(o)
                lignes = list(csv.DictReader((Path(t) / "j.csv").open(encoding="utf-8")))
                self.assertEqual([x["statut"] for x in lignes], ["confirme", "contredit", "introuvable"])

    def test_ajustement_publie(self):
        def appel(t, modele, systeme, schema, web):
            return {"histoire": [["1745", "Fort bâti."]], "evenements": []}
        c, refus = vf.ajuster(appel, "frise", {"histoire": [["1745", "x" * 300]]}, ["histoire : 300 caractères (max 220)"], ("", [], {}))
        self.assertEqual((c["histoire"], refus), ([["1745", "Fort bâti."]], []))
        self.assertEqual(vf.ajuster(appel, "frise", {"histoire": []}, ["description : trop proche du guide"], ("", [], {}))[1],
                         ["description : trop proche du guide"])  # autre défaut : pas d'ajustement


if __name__ == "__main__":
    unittest.main()
