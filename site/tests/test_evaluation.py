"""python3 -m unittest discover -s site/tests

Nootik score (D029, docs/ALGORITHME-SCORE.md) : critères calculés, groupes, score du lieu, plafonds, nuit, usages.
"""
import sys
import unittest
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent))
import evaluation as ev  # noqa: E402
import referentiel  # noqa: E402

# L'exemple du Marin (docs/ALGORITHME-SCORE.md §8)
MARIN = {"fond": "vase", "abri_de": "N;NE;E;SE;S;NO", "roulis": "calme", "approche": "jour", "surete": "vigilance", "calme": "anime_jour",
         "affluence": "plein", "eau": "trouble", "nuisances": "ponctuelles", "_ponton": True, "plage": "sans_objet",
         "svc_supermarche": "sur_place", "svc_boulangerie": "sur_place", "svc_restaurant": "sur_place", "svc_eau_quai": "sur_place",
         "svc_gazole": "sur_place", "svc_mecanique": "sur_place", "svc_shipchandler": "sur_place", "fonds_marins": "pauvres",
         "paysage": "agreable", "prix_montant": "0"}


def notes(s):
    return {c["cle"]: c["note"] for c in s["criteres"]}


class Calcules(unittest.TestCase):
    def test_tenue_du_fond(self):
        """Barème du fondateur ; fonds mêlés : meilleur fond − 1 par fond médiocre (au plus − 3), jamais sous le pire."""
        self.assertEqual(ev.tenue({"fond": "sable"}), ("excellente", 10))
        self.assertEqual(ev.tenue({"fond": "sable;herbier"}), ("excellente", 9))
        self.assertEqual(ev.tenue({"fond": "sable;herbier;roche"}), ("bonne", 8))
        self.assertEqual(ev.tenue({"fond": "vase;roche"}), ("correcte", 6))
        self.assertEqual(ev.tenue({"fond": "dalle"}), ("dangereuse", 0))
        self.assertEqual(ev.tenue({"fond": "sable", "tenue_experience": "derapages"}), ("incertaine", 3))
        self.assertEqual(ev.tenue({"fond": "herbier", "tenue_experience": "bonne"}), ("bonne", 8))
        self.assertEqual(ev.tenue({"fond": "sable", "profondeur": "18–25"}), ("excellente", 9))
        self.assertEqual(ev.tenue({}), (None, None))

    def test_abri_du_vent(self):
        self.assertEqual(ev.abri_vent({"abri_de": "NE;E;SE"}), ("alizes", 8.0))
        self.assertEqual(ev.abri_vent({"abri_de": "NE;E;SE", "vent_irregulier": "oui"}), ("partiel", 6.0))
        self.assertEqual(ev.abri_vent({"abri_de": ";".join(referentiel.SECTEURS)}), ("tous_temps", 10.0))
        self.assertEqual(ev.abri_vent({"abri_de": "O"}), ("expose", 0.2))

    def test_debarquement_avitaillement_services_prix(self):
        self.assertEqual(ev.debarquement({"_ponton": True, "trajet_annexe": "long"}), ("ponton", 8))
        self.assertEqual(ev.debarquement({"plage": "belle", "roulis": "leger", "debarque_mouille": "oui"}), ("plage_facile", 7))
        self.assertEqual(ev.debarquement({"plage": "belle", "roulis": "souvent"}), (None, None))
        self.assertEqual(ev.avitaillement({"svc_restaurant": "sur_place"}), ("restaurant", 5))
        self.assertEqual(ev.avitaillement({"svc_supermarche": "absent"}), ("sans_objet", None))
        self.assertEqual(ev.services_nautiques({"svc_eau_quai": "sur_place", "svc_gazole": "proximite"}), ("essentiels", 8))
        self.assertEqual(ev.prix({"prix_montant": "40", "prix_devise": "XCD"}), ("moyen", 6))
        self.assertEqual(ev.prix({"prix_montant": "0"}), ("gratuit", 10))
        self.assertEqual(ev.prix({"prix_montant": "60", "prix_devise": "USD"}), ("tres_cher", 1))

    def test_valeur_forcee(self):
        """Le fondateur force un critère calculé : sa valeur prime ; un débarquement saisi garde les retraits du trajet."""
        self.assertEqual(ev.critere({"fond": "sable", "tenue": "incertaine"}, "tenue"), ("incertaine", 4, "saisi"))
        self.assertEqual(ev.critere({"fond": "sable"}, "tenue"), ("excellente", 10, "calcule"))
        self.assertEqual(ev.critere({"debarquement": "ressac", "trajet_annexe": "moyen"}, "debarquement"), ("ressac", 4, "saisi"))


class Score(unittest.TestCase):
    def test_marin(self):
        s = ev.evaluer(MARIN)
        self.assertEqual((s["note"], s["libelle"], s["confiance"]), (7.5, "Bon", "elevee"))
        self.assertEqual({g["cle"]: g["note"] for g in s["groupes"]}, {"securite": 8.5, "confort": 4.5, "terre": 10.0, "nature": 4.3, "prix": 10.0})
        usages = {u["cle"]: u["note"] for u in s["usages"]}
        self.assertEqual((usages["technique"], usages["nuit"], usages["snorkeling"]), (9.9, 8.4, 3.6))
        self.assertIn("Escale technique", s["adapte"])
        self.assertEqual(s["nuit"], "calme")  # tenue 7 : pas « agréable »
        plage = next(c for c in s["criteres"] if c["cle"] == "plage")
        self.assertEqual((plage["sans_objet"], plage["valeur_libelle"], plage["note"]), (True, "Pas de plage", None))

    def test_manque_et_confiance(self):
        """Un critère inconnu sort de la moyenne ; un groupe vide sort du score ; la confiance baisse."""
        s = ev.evaluer({k: v for k, v in MARIN.items() if k not in ("prix_montant", "eau")})
        self.assertEqual((s["note"], s["confiance"]), (7.4, "elevee"))
        self.assertEqual(next(g["note"] for g in s["groupes"] if g["cle"] == "prix"), None)
        s = ev.evaluer({"roulis": "calme", "paysage": "tres_beau"})
        self.assertEqual((s["note"], s["libelle"]), (None, "Pas encore de note"))  # un seul critère de sécurité
        s = ev.evaluer({})
        self.assertEqual((s["note"], s["confiance"], s["nuit"]), (None, "estimee", None))

    def test_plafonds_et_interdit(self):
        beau = dict(MARIN, fond="dalle")
        s = ev.evaluer(beau)
        self.assertEqual((s["note"], s["plafond"]), (5.0, "tenue mauvaise"))
        s = ev.evaluer(dict(MARIN, surete="graves"))
        self.assertEqual((s["note"], s["plafond"]), (4.0, "incidents graves"))
        s = ev.evaluer(dict(MARIN, statut="interdit"))
        self.assertEqual((s["interdit"], s["note"], s["libelle"]), (True, None, "Interdit"))
        self.assertTrue(all(u["exclu"] == "mouillage interdit" for u in s["usages"]))

    def test_nuit_usages_et_debutant(self):
        calme = {"roulis": "calme", "fond": "sable", "abri_de": "NE;E;SE", "calme": "calme", "approche": "technique"}
        s = ev.evaluer(calme)
        self.assertEqual(s["nuit"], "agreable")
        self.assertEqual(s["debutant"], ["approche délicate"])
        s = ev.evaluer(dict(calme, roulis="souvent"))
        self.assertEqual(s["nuit"], "jour")
        self.assertIn(("Nuit sûre", "mouillage de jour"), s["deconseille"])
        self.assertIn(("Famille, jeunes enfants", "rouleur"), s["deconseille"])
        self.assertEqual(ev.evaluer(dict(calme, nuit="calme"))["nuit"], "calme")  # forcée

    def test_referentiel_coherent(self):
        self.assertEqual(sorted(c for _, _, _, poids in referentiel.GROUPES for c in poids), sorted(c[0] for c in referentiel.CRITERES))
        self.assertEqual(sum(g[2] for g in referentiel.GROUPES), 100)
        self.assertEqual(len(referentiel.SAISIS), 10)
        self.assertEqual(len(referentiel.CALCULES), 6)
        for cle, *_ in referentiel.CRITERES:
            self.assertTrue(all(c in ev.R.PAR_CLE for c in [cle]))


if __name__ == "__main__":
    unittest.main()
