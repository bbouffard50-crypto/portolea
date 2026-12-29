"""python3 -m unittest admin/tests/test_retours.py

Vue « Retours » (D143) : lecture, ajout, correction, suppression dans la table privée retours_recus ; Supabase simulé."""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import retours  # noqa: E402

CONFIG = {"url": "https://x.supabase.co", "service": "secret"}
ID = "11111111-1111-1111-1111-111111111111"
TABLE = "/rest/v1/retours_recus"


class Retours(unittest.TestCase):
    def simuler(self, reponse):
        faux = mock.patch.object(retours.moderation, "appeler", return_value=reponse)
        self.addCleanup(faux.stop)
        return faux.start()

    def test_lister_du_plus_recent_au_plus_ancien(self):
        appeler = self.simuler([{"id": ID}])
        self.assertEqual(retours.lister(CONFIG), {"retours": [{"id": ID}]})
        appeler.assert_called_once_with(f"{TABLE}?select=*&order=recu_le.desc,cree_le.desc&limit=1000", config=CONFIG)
        self.simuler(None)
        self.assertEqual(retours.lister(CONFIG), {"retours": []})

    def test_ajouter_ne_garde_que_les_champs_connus(self):
        appeler = self.simuler([{"id": ID, "texte": "401 anchorages?"}])
        r = retours.enregistrer({"canal": "facebook", "nature": "critique", "auteur": "  Jane Doe ", "texte": " 401 anchorages? ", "lien": "",
                                 "recu_le": "", "repondu_le": "", "cree_le": "2020-01-01", "role": "admin"}, CONFIG)
        self.assertEqual(r, {"retour": {"id": ID, "texte": "401 anchorages?"}})
        appeler.assert_called_once_with(TABLE, "POST", {"canal": "facebook", "nature": "critique", "auteur": "Jane Doe",
                                                         "texte": "401 anchorages?", "lien": None, "repondu_le": None},
                                        "return=representation", CONFIG)

    def test_ajouter_sans_texte_est_refuse_avant_la_base(self):
        appeler = self.simuler([])
        with self.assertRaisesRegex(ValueError, "Collez le texte"):
            retours.enregistrer({"canal": "mail", "nature": "question", "texte": "  "}, CONFIG)
        appeler.assert_not_called()

    def test_corriger_la_reponse_et_la_suite(self):
        appeler = self.simuler([{"id": ID, "reponse": "repondu"}])
        r = retours.enregistrer({"id": ID, "reponse": "repondu", "reponse_texte": "Merci, corrigé.", "repondu_le": "", "suite": "utilise",
                                 "suite_note": "Fiche corrigée"}, CONFIG)
        self.assertEqual(r["retour"]["reponse"], "repondu")
        appeler.assert_called_once_with(f"{TABLE}?id=eq.{ID}", "PATCH", {"reponse": "repondu", "reponse_texte": "Merci, corrigé.",
                                                                          "repondu_le": None, "suite": "utilise", "suite_note": "Fiche corrigée"},
                                        "return=representation", CONFIG)

    def test_retour_inconnu(self):
        appeler = self.simuler([])
        with self.assertRaisesRegex(ValueError, "Retour inconnu"):
            retours.enregistrer({"id": ID, "suite": "utilise"}, CONFIG)
        for mauvais in ("1", f"{ID}&select=*", 12):
            appeler.reset_mock()
            with self.assertRaisesRegex(ValueError, "Retour inconnu"):
                retours.enregistrer({"id": mauvais, "supprimer": True}, CONFIG)
            appeler.assert_not_called()
        with self.assertRaisesRegex(ValueError, "Retour inconnu"):
            retours.enregistrer({"supprimer": True}, CONFIG)

    def test_supprimer(self):
        appeler = self.simuler(None)
        self.assertEqual(retours.enregistrer({"id": ID, "supprimer": True}, CONFIG), {"supprime": ID})
        appeler.assert_called_once_with(f"{TABLE}?id=eq.{ID}", "DELETE", config=CONFIG)


if __name__ == "__main__":
    unittest.main()
