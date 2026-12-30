"""python3 -m unittest admin/tests/test_retours.py

Vue « Retours » (D143) : lecture, ajout, correction, suppression dans la table privée retours_recus ; Supabase simulé."""
import shutil
import subprocess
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


class Base:
    """Copie d'essai de retours_recus : rend ses lignes, pose une clé sur une ligne qui n'en a pas, et écarte une cle_source
    déjà connue comme la migration 037."""

    def __init__(self, lignes=()):
        self.lignes, self.ecritures = list(lignes), []

    def appeler(self, chemin, methode="GET", corps=None, prefer=None, config=None):
        if methode == "GET":
            return [dict(x) for x in self.lignes]
        self.ecritures.append((chemin, methode, prefer))
        if methode == "PATCH":
            id_ = chemin.split("id=eq.")[1].split("&")[0]
            for x in self.lignes:
                if x["id"] == id_ and x.get("cle_source") is None:
                    x.update(corps)
            return None
        nouvelles = []
        for ligne in corps:
            if ligne["cle_source"] not in {x.get("cle_source") for x in self.lignes}:
                self.lignes.append(ligne)
                nouvelles.append(ligne)
        return nouvelles


def releve(*commentaires):
    return {"post": "https://www.facebook.com/groups/1/posts/2/", "origine": "Groupe d'essai", "sujet": "Début du post d'essai",
            "releve_le": "2026-12-30T10:00:00.000Z", "compte": "Capitaine", "commentaires": list(commentaires)}


def commentaire(id_, texte="401 anchorages?", auteur="Jane Doe", quand="3d", parent=None, mien=False, a_qui=""):
    lien = f"https://www.facebook.com/groups/1/posts/2/?comment_id={parent or id_}" + (f"&reply_comment_id={id_}" if parent else "")
    return {"id": id_, "parent": parent, "auteur": auteur, "a_qui": a_qui, "quand": quand, "texte": texte, "mien": mien, "lien": lien}


def saisie(id_, auteur, texte, canal="facebook"):
    return {"id": id_, "cle_source": None, "canal": canal, "auteur": auteur, "texte": texte}


class Collecte(unittest.TestCase):
    def base(self, lignes=()):
        base = Base(lignes)
        faux = mock.patch.object(retours.moderation, "appeler", side_effect=base.appeler)
        self.addCleanup(faux.stop)
        faux.start()
        return base

    def test_un_commentaire_fait_une_ligne_et_le_second_passage_aucune(self):
        base, r = self.base(), releve(commentaire("10000000000000001"))
        self.assertEqual(retours.collecter(r, CONFIG), {"ajoutes": 1, "deja": 0, "rattaches": 0, "miens": 0, "sans_texte": 0, "illisibles": 0})
        self.assertEqual(base.lignes, [{"cle_source": "facebook:10000000000000001", "recu_le": "2026-12-27", "canal": "facebook",
                                        "origine": "Groupe d'essai", "sujet": "Début du post d'essai",
                                        "lien": "https://www.facebook.com/groups/1/posts/2/?comment_id=10000000000000001",
                                        "auteur": "Jane Doe", "texte": "401 anchorages?", "nature": "a_classer",
                                        "reponse": "a_repondre", "reponse_texte": "", "repondu_le": None}])
        self.assertEqual(base.ecritures, [(f"{TABLE}?on_conflict=cle_source", "POST", "resolution=ignore-duplicates,return=representation")])
        self.assertEqual(retours.collecter(r, CONFIG), {"ajoutes": 0, "deja": 1, "rattaches": 0, "miens": 0, "sans_texte": 0, "illisibles": 0})
        self.assertEqual((len(base.lignes), len(base.ecritures)), (1, 1))

    def test_la_base_ecarte_le_doublon_que_la_lecture_n_a_pas_vu(self):
        base = self.base()
        retours.collecter(releve(commentaire("11111")), CONFIG)
        with mock.patch.object(retours, "lister", return_value={"retours": []}):  # au-delà des 1 000 lignes lues
            self.assertEqual(retours.collecter(releve(commentaire("11111"), commentaire("22222")), CONFIG)["deja"], 1)
        self.assertEqual([x["cle_source"] for x in base.lignes], ["facebook:11111", "facebook:22222"])

    def test_notre_reponse_marque_le_commentaire_auquel_elle_repond(self):
        base = self.base()
        r = retours.collecter(releve(
            commentaire("11111"),
            commentaire("22222", "And for Carriacou?", "John Roe", "2d", parent="11111", a_qui=""),
            commentaire("33333", "Yes, same form.", "Capitaine Essai", "1d", parent="11111", mien=True, a_qui="John Roe"),
            commentaire("44444", "Autre fil", "John Roe"),
            commentaire("55555", "Merci, corrigé.", "Capitaine Essai", "5h", parent="44444", mien=True),
            commentaire("66666", "Troisième fil"),
            # la réponse de John Roe à laquelle nous répondons ici n'est plus sur la page : la tête de ce fil, pas son autre fil
            commentaire("77777", "Noté.", "Capitaine Essai", "2d", parent="66666", mien=True, a_qui="John Roe")), CONFIG)
        self.assertEqual((r["ajoutes"], r["miens"]), (4, 3))
        etats = {x["cle_source"]: (x["reponse"], x["reponse_texte"], x["repondu_le"]) for x in base.lignes}
        self.assertEqual(etats, {"facebook:11111": ("a_repondre", "", None),
                                 "facebook:22222": ("repondu", "Yes, same form.", "2026-12-29"),
                                 "facebook:44444": ("repondu", "Merci, corrigé.", "2026-12-30"),
                                 "facebook:66666": ("repondu", "Noté.", "2026-12-28")})

    def test_une_saisie_a_la_main_recoit_la_cle_au_lieu_d_etre_doublee(self):
        long = "Well… the form isn't online for every island: I checked “Port Essai” yesterday and it was paper only."
        base = self.base([saisie("a", "jane doe", "401  Anchorages ?"),
                          saisie("b", "John Roe", "the form isn’t online for every island : I checked"),
                          saisie("c", "John Roe", "Thanks"), saisie("d", "John Roe", "Thanks, that helps", "mail"), saisie("e", "John Roe", "👍")])
        r = releve(commentaire("11111"), commentaire("22222", "401 anchorages?", "John Roe"), commentaire("33333", long, "John Roe"),
                   commentaire("44444", "Thanks, that helps", "John Roe"), commentaire("55555", "???", "John Roe"),
                   commentaire("66666"))  # Jane Doe redit la même chose : la saisie « a » ne vaut que pour son premier commentaire
        self.assertEqual(retours.collecter(r, CONFIG), {"ajoutes": 4, "deja": 0, "rattaches": 2, "miens": 0, "sans_texte": 0, "illisibles": 0})
        self.assertEqual({x["id"]: x["cle_source"] for x in base.lignes[:5]},
                         {"a": "facebook:11111", "b": "facebook:33333", "c": None, "d": None, "e": None})
        self.assertEqual([x["cle_source"] for x in base.lignes[5:]], ["facebook:22222", "facebook:44444", "facebook:55555", "facebook:66666"])
        self.assertEqual(retours.collecter(r, CONFIG), {"ajoutes": 0, "deja": 6, "rattaches": 0, "miens": 0, "sans_texte": 0, "illisibles": 0})
        self.assertEqual(len(base.lignes), 9)

    def test_jour_du_commentaire(self):
        base = self.base()
        retours.collecter(releve(commentaire("11111", quand="5h"), commentaire("22222", quand="11h"), commentaire("33333", quand="1w"),
                                 commentaire("44444", quand="Just now"), commentaire("55555", quand="2y"), commentaire("66666", quand="40m")), CONFIG)
        self.assertEqual([x["recu_le"] for x in base.lignes], ["2026-12-30", "2026-12-29", "2026-12-23", "2026-12-30", "2024-12-30", "2026-12-30"])

    def test_ce_qui_n_est_pas_un_retour_est_compte_et_laisse(self):
        base = self.base()
        douteux = dict(commentaire("11111"), lien="https://exemple.test/?comment_id=11111")
        r = retours.collecter(releve(commentaire("22222", "  "), commentaire("pfbid0abc"), commentaire(None), commentaire(33333),
                                     commentaire("44444"), commentaire("44444"), douteux), CONFIG)
        self.assertEqual((r["ajoutes"], r["sans_texte"], r["illisibles"]), (2, 1, 3))
        self.assertEqual({x["cle_source"]: x["lien"] for x in base.lignes}["facebook:11111"], None)

    def test_rien_a_ranger_n_ecrit_rien(self):
        base = self.base()
        self.assertEqual(retours.collecter(releve(commentaire("11111", mien=True)), CONFIG)["ajoutes"], 0)
        self.assertEqual(base.ecritures, [])


class Releve(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "node absent")
    def test_le_script_de_page_sur_une_fausse_page(self):
        essai = Path(__file__).resolve().parents[2] / "outils/campagne/facebook/releve_commentaires.test.mjs"
        r = subprocess.run(["node", "--test", str(essai)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout[-2000:])


if __name__ == "__main__":
    unittest.main()
