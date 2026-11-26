"""python3 -m unittest tests.test_avis_officiels (depuis site/)

Avis officiels aux voyageurs (D064) : niveau par zone, règle des deux avis, effet sur la sûreté et le classement, encadré.
"""
import sys
import unittest
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent))
import avis_officiels as ao  # noqa: E402
import classement  # noqa: E402
import evaluation as ev  # noqa: E402

AVIS = {"niveaux": {"1": "Vigilance normale", "2": "Vigilance renforcée", "3": "Déconseillé sauf raison impérative",
                    "4": "Formellement déconseillé"},
        "sources": {s: {"organisme": s.upper()} for s in ao.ORDRE},
        "pays": {"VE": {"fr": {"niveau": 3, "date": "2026-11-18", "url": "f", "regions": [
                            {"nom": "Nord de l’État de Sucre", "niveau": 4, "extrait": "", "zones": ["VE/region:Sucre"]},
                            {"nom": "", "niveau": 2, "extrait": "Les îles Los Roques", "zones": ["VE/archipel:Los Roques"]}]},
                        "us": {"niveau": 3, "date": "2026-06-26", "url": "u", "regions": []},
                        "uk": {"niveau": 3, "date": "2026-11-18", "url": "k", "regions": []},
                        "ca": {"niveau": 4, "date": "2026-10-13", "url": "c", "regions": []}},
                 "PR": {"ca": {"niveau": 1, "date": "2026-11-13", "url": "c", "regions": []}}}}


class Niveaux(unittest.TestCase):
    def test_region_plus_severe_ou_plus_douce_que_le_pays(self):
        sucre = ao.par_source("VE/region:Sucre", AVIS)
        self.assertEqual((sucre["fr"]["niveau"], sucre["fr"]["region"]), (4, "Nord de l’État de Sucre"))
        roque = ao.par_source("VE/archipel:Los Roques/ile:Gran Roque", AVIS)  # sous-zone : la région vaut pour elle
        self.assertEqual((roque["fr"]["niveau"], roque["ca"]["niveau"]), (2, 4))
        self.assertEqual(list(roque), ["fr", "us", "uk", "ca"])

    def test_deux_avis_concordants(self):
        self.assertEqual(ao.retenu("VE/archipel:Los Roques/ile:Gran Roque", AVIS)["niveau"], 3)  # 2, 3, 3, 4
        self.assertEqual(ao.retenu("VE/region:Sucre", AVIS)["niveau"], 4)  # 4, 3, 3, 4
        self.assertEqual(ao.retenu("PR", AVIS)["niveau"], 1)  # un seul avis : le sien
        self.assertIsNone(ao.retenu("MQ", AVIS))


class Effets(unittest.TestCase):
    def test_hors_classement_a_partir_de_3(self):
        base = {"note": 8.0, "interdit": False, "confiance": "elevee", "avis_officiel": None}
        self.assertTrue(classement.eligible(base))
        self.assertTrue(classement.eligible({**base, "avis_officiel": {"niveau": 2}}))
        self.assertFalse(classement.eligible({**base, "avis_officiel": {"niveau": 3}}))

    def test_surete_plafonnee_et_raisons(self):
        a = {"fond": "sable", "abri_de": "N;NE;E;SE", "roulis": "calme", "approche": "jour", "surete": "aucun",
             "_lieu": "caraibes-gps/4.46.2/Mochima"}
        s = ev.evaluer(a, avis=[])
        if s["avis_officiel"] is None or s["avis_officiel"]["niveau"] < 4:
            self.skipTest("avis du projet : Mochima n'est plus formellement déconseillé")
        surete = next(c for c in s["criteres"] if c["cle"] == "surete")
        self.assertEqual((surete["note"], surete["valeur"]), (0.0, "avis_officiel"))
        self.assertTrue(surete["valeur_libelle"].startswith("Avis officiels"))
        self.assertIn(("Nuit sûre", ev.RAISON_AVIS), s["deconseille"])
        self.assertLessEqual(s["note"], 4.0)

    def test_sans_avis_rien_ne_change(self):
        a = {"fond": "sable", "roulis": "calme", "approche": "jour", "surete": "aucun"}
        self.assertIsNone(ev.evaluer(a, avis=[])["avis_officiel"])


class Encadre(unittest.TestCase):
    def test_niveaux(self):
        ao._DONNEES[ao.AVIS_JSON] = AVIS  # le module lit ce jeu à la place du fichier du projet
        try:
            self.assertEqual(ao.encadre("PR"), "")
            sucre = ao.encadre("VE/region:Sucre")
            self.assertIn("n-alerte--danger", sucre)
            self.assertIn("formellement déconseillé (Nord de l’État de Sucre), avis du 18 novembre 2026", sucre)
            self.assertIn("avis du 13 octobre 2026", sucre)
            self.assertIn("n-alerte--attention", ao.encadre("VE"))
        finally:
            ao._DONNEES.pop(ao.AVIS_JSON)


if __name__ == "__main__":
    unittest.main()
