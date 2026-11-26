"""Traduction des avis (D042, lot 5) : sélection de ce qui manque, lots, requêtes DeepL et Haiku, écriture ; Supabase simulé."""
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import traduire_avis as ta  # noqa: E402

AVIS = [{"id": 1, "texte": "Bonne tenue.", "langue": "fr", "statut": "publie"},
        {"id": 2, "texte": "Sehr unruhig.", "langue": "de", "statut": "en_relecture"},
        {"id": 3, "texte": "Nice spot.", "langue": "en", "statut": "publie"},
        {"id": 4, "texte": "Refusé.", "langue": "fr", "statut": "refuse"},
        {"id": 5, "texte": "  ", "langue": "fr", "statut": "publie"},
        {"id": 6, "texte": "Calme.", "langue": "fr", "statut": "en_relecture"}]
LANGUES = ("fr", "en", "de")


class Selection(unittest.TestCase):
    def test_a_faire(self):
        taches = ta.a_faire(AVIS, [], LANGUES)
        self.assertEqual([(a["id"], lg) for a, lg in taches], [(1, "en"), (1, "de"), (2, "fr"), (3, "fr"), (3, "de")])
        # le cache : même hash → rien ; hash d'un ancien texte → à refaire
        cache = [{"avis_id": 1, "langue": "en", "hash_source": ta.hash_texte("Bonne tenue.")},
                 {"avis_id": 1, "langue": "de", "hash_source": ta.hash_texte("Ancien texte")}]
        self.assertEqual([(a["id"], lg) for a, lg in ta.a_faire(AVIS, cache, LANGUES)], [(1, "de"), (2, "fr"), (3, "fr"), (3, "de")])

    def test_hash_stable(self):
        self.assertEqual(ta.hash_texte(" Bonne tenue. \n"), ta.hash_texte("Bonne tenue."))
        self.assertEqual(len(ta.hash_texte("x")), 32)
        self.assertNotEqual(ta.hash_texte("a"), ta.hash_texte("b"))

    def test_lots(self):
        taches = ta.a_faire(AVIS, [], LANGUES)
        lots = ta.lots(taches, taille=1)
        self.assertEqual([(s, c, [a["id"] for a in l]) for s, c, l in lots],
                         [("de", "fr", [2]), ("en", "de", [3]), ("en", "fr", [3]), ("fr", "de", [1]), ("fr", "en", [1])])
        self.assertEqual(len(ta.lots(taches)), 5)
        self.assertEqual(ta.LOT, 50)


class Moteurs(unittest.TestCase):
    def test_requete_deepl(self):
        self.assertEqual(ta.requete_deepl(["a", "b"], "fr", "en"), {"text": ["a", "b"], "source_lang": "FR", "target_lang": "EN-GB", "preserve_formatting": True})
        self.assertEqual(ta.requete_deepl(["a"], "de", "es")["target_lang"], "ES")

    def test_haiku(self):
        prompt = ta.prompt_haiku(["Bonne tenue.", "Rouleur."], "fr", "de")
        self.assertIn("du français vers le allemand", prompt)
        self.assertTrue(prompt.endswith(json.dumps({"textes": ["Bonne tenue.", "Rouleur."]}, ensure_ascii=False)))
        self.assertEqual(ta.lire_haiku(json.dumps({"structured_output": {"traductions": ["Gute Haltung.", "Rollig."]}}), 2), ["Gute Haltung.", "Rollig."])
        self.assertEqual(ta.lire_haiku(json.dumps({"result": '{"traductions": ["x"]}'}), 1), ["x"])
        with self.assertRaises(RuntimeError):
            ta.lire_haiku(json.dumps({"structured_output": {"traductions": ["une seule"]}}), 2)
        with self.assertRaises(RuntimeError):
            ta.lire_haiku(json.dumps({"is_error": True, "result": "quota"}), 1)

    def test_enregistrer_et_moteur_absent(self):
        appels = []
        with mock.patch.object(ta, "appeler", lambda chemin, methode="GET", corps=None, prefer=None, config=None: appels.append((chemin, methode, corps, prefer))):
            n = ta.enregistrer([{"avis_id": 1, "langue": "en", "texte": "Good holding.", "moteur": "deepl", "hash_source": "h"},
                                {"avis_id": 2, "langue": "en", "texte": "  ", "moteur": "deepl", "hash_source": "h"}], {"url": "u", "service": "s"})
        self.assertEqual(n, 1)
        self.assertEqual(appels[0][:2], ("/rest/v1/avis_traductions", "POST"))
        self.assertEqual(appels[0][3], "resolution=merge-duplicates,return=minimal")
        self.assertEqual(len(appels[0][2]), 1)
        with mock.patch.object(ta.page_compte, "reglage", lambda nom, defaut="": ""), \
             mock.patch("completer_ia.trouver_cli", lambda: None):
            self.assertEqual(ta.moteur_disponible(), (None, None))
            self.assertEqual(ta.moteur_disponible("deepl"), (None, None))
        with mock.patch.object(ta.page_compte, "reglage", lambda nom, defaut="": "cle" if nom == "DEEPL_CLE" else ""):
            self.assertEqual(ta.moteur_disponible()[0], "deepl")


if __name__ == "__main__":
    unittest.main()
