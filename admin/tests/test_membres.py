"""python3 -m unittest discover -s admin/tests

Vue « Membres » (D075) : comptes, contributions, chiffres, blocage et suppression ; Supabase simulé."""
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import membres  # noqa: E402

CONFIG = {"url": "https://x.supabase.co", "service": "secret"}
MAINTENANT = datetime(2026, 11, 27, 12, tzinfo=timezone.utc)
U1, U2, U3 = "11111111-1111-1111-1111-111111111111", "22222222-2222-2222-2222-222222222222", "33333333-3333-3333-3333-333333333333"


class Simulateur:
    def __init__(self, itineraires_lisibles=True):
        self.appels, self.itineraires_lisibles = [], itineraires_lisibles

    def __call__(self, chemin, methode="GET", corps=None, prefer=None, config=None):
        self.appels.append((methode, chemin, corps))
        if chemin.startswith("/auth/v1/admin/users?"):
            return {"users": [
                {"id": U1, "email": "ben@x.fr", "created_at": "2026-11-25T10:00:00Z", "last_sign_in_at": "2026-11-26T10:00:00.06292+00:00",
                 "app_metadata": {"provider": "google"}},
                {"id": U2, "email": "klaus@x.de", "created_at": "2026-08-01T10:00:00Z", "last_sign_in_at": "2026-08-01T10:00:00Z",
                 "banned_until": "2126-08-01T10:00:00Z", "app_metadata": {"provider": "apple"}},
                {"id": U3, "email": "seul@x.fr", "created_at": "2026-11-27T09:00:00Z", "last_sign_in_at": None}]}
        if chemin.startswith(f"/auth/v1/admin/users/{U3}") and methode == "GET":
            return {"id": U3, "email": "seul@x.fr"}
        if chemin.startswith("/auth/v1/admin/users/"):
            return {}
        if chemin.startswith("/rest/v1/profils?select=id,"):
            return [{"id": U1, "pseudo": "Ben", "role": "membre", "langue": "fr"}, {"id": U2, "pseudo": "Klaus", "role": "confiance", "langue": "de"}]
        if chemin.startswith("/rest/v1/profils?select=pseudo,role&id=eq."):
            return {U1: [{"pseudo": "Ben", "role": "membre"}], U2: [{"pseudo": "Klaus", "role": "admin"}]}.get(chemin.split("eq.")[1], [])
        if chemin.startswith("/rest/v1/avis?"):
            return [{"membre_id": U1, "statut": "publie", "id": 7}, {"membre_id": U1, "statut": "refuse", "id": 8},
                    {"membre_id": U2, "statut": "publie", "id": 9}]
        if chemin.startswith("/rest/v1/photos?"):
            return [{"membre_id": U1, "statut": "publie", "id": 3}]
        if chemin.startswith("/rest/v1/signalements?select=objet,"):
            return [{"objet": "avis", "objet_id": "9"}, {"objet": "avis", "objet_id": "9"}, {"objet": "lieu", "objet_id": "mq/x"}]
        if chemin.startswith("/rest/v1/signalements?"):
            return [{"membre_id": U1}]
        if chemin.startswith("/rest/v1/itineraires?"):
            if not self.itineraires_lisibles:
                raise ValueError("Supabase répond 403 : permission denied for table itineraires")
            return [{"auteur_id": U3}]
        return []


class TestLister(unittest.TestCase):
    def lister(self, sim):
        with mock.patch.object(membres.moderation, "appeler", sim):
            return membres.lister(CONFIG, MAINTENANT)

    def test_membres_et_contributions(self):
        r = self.lister(Simulateur())
        m = {x["id"]: x for x in r["membres"]}
        self.assertEqual([x["id"] for x in r["membres"]], [U3, U1, U2])  # plus récent en tête
        self.assertEqual(m[U1]["contributions"]["avis"], {"total": 2, "publie": 1})
        self.assertEqual(m[U1]["publiees"], 2)
        self.assertEqual(m[U1]["contributions"]["signalements"]["total"], 1)
        self.assertEqual(m[U1]["fournisseur"], "google")
        self.assertEqual(m[U2]["signale"], 2)  # deux signalements sur son avis 9
        self.assertTrue(m[U2]["bloque"])
        self.assertEqual(m[U3]["pseudo"], "")
        self.assertEqual(m[U3]["contributions"]["itineraires"]["total"], 1)

    def test_chiffres(self):
        r = self.lister(Simulateur())
        self.assertEqual(r["chiffres"], {"total": 3, "crees_7j": 2, "crees_30j": 2, "actifs_30j": 1, "bloques": 1, "sans_profil": 1,
                                         "contributeurs": 2})
        self.assertEqual(r["par_mois"], [("2026-08", 1), ("2026-11", 2)])
        self.assertEqual(r["manques"], [])

    def test_table_illisible(self):
        r = self.lister(Simulateur(itineraires_lisibles=False))
        self.assertEqual(r["manques"], ["itineraires"])
        self.assertEqual(r["chiffres"]["total"], 3)

    def test_pages(self):
        pleine = [{"membre_id": U1, "statut": "publie", "id": i} for i in range(membres.PAGE)]
        sim = mock.Mock(side_effect=[pleine, [{"membre_id": U1, "statut": "publie", "id": -1}]])
        with mock.patch.object(membres.moderation, "appeler", sim):
            self.assertEqual(len(membres._tout("/rest/v1/avis?select=membre_id", CONFIG)), membres.PAGE + 1)
        self.assertIn("offset=1000", sim.call_args_list[1].args[0])


class TestAgir(unittest.TestCase):
    def agir(self, entree):
        sim = Simulateur()
        with mock.patch.object(membres.moderation, "appeler", sim):
            membres.agir(entree, CONFIG)
        return [(m, c, x) for m, c, x in sim.appels if c.startswith("/auth/")]

    def test_bloquer_debloquer(self):
        self.assertEqual(self.agir({"id": U1, "action": "bloquer"}), [("PUT", f"/auth/v1/admin/users/{U1}", {"ban_duration": membres.BLOCAGE})])
        self.assertEqual(self.agir({"id": U1, "action": "debloquer"})[0][2], {"ban_duration": "none"})

    def test_supprimer_exige_le_pseudo(self):
        with self.assertRaises(ValueError):
            self.agir({"id": U1, "action": "supprimer", "confirmation": "autre"})
        self.assertEqual(self.agir({"id": U1, "action": "supprimer", "confirmation": " ben "}), [("DELETE", f"/auth/v1/admin/users/{U1}", None)])

    def test_supprimer_sans_profil_par_l_adresse(self):
        with self.assertRaises(ValueError):
            self.agir({"id": U3, "action": "supprimer", "confirmation": ""})
        self.assertEqual(self.agir({"id": U3, "action": "supprimer", "confirmation": "seul@x.fr"})[-1][0], "DELETE")

    def test_equipe_protegee(self):
        for action in ("bloquer", "supprimer"):
            with self.assertRaises(ValueError):
                self.agir({"id": U2, "action": action, "confirmation": "Klaus"})

    def test_entree_invalide(self):
        for entree in ({"id": U1, "action": "effacer"}, {"id": "x", "action": "bloquer"}):
            with self.assertRaises(ValueError):
                self.agir(entree)


if __name__ == "__main__":
    unittest.main()
