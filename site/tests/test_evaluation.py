"""python3 -m unittest discover -s site/tests

Portolea score (D029, docs/ALGORITHME-SCORE.md) : critères calculés, groupes, score du lieu, plafonds, nuit, usages.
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


# Grille port (D052, docs/REFERENTIEL-PORT.md) : trois ports types
MARIN_PORT = {"nature": "marina", "visiteurs": "oui", "abri_bassin": "ferme", "approche": "jour", "installations": "bonnes", "surete": "vigilance",
              "svc_eau_quai": "sur_place", "svc_electricite_quai": "sur_place", "svc_gazole": "sur_place", "svc_douches": "sur_place",
              "svc_wifi": "sur_place", "sanitaires": "corrects", "svc_travel_lift": "sur_place", "svc_mecanique": "sur_place",
              "svc_shipchandler": "sur_place", "accueil": "bon", "disponibilite": "reserver", "calme": "anime_jour", "proprete": "correcte",
              "nuisances": "ponctuelles", "svc_supermarche": "sur_place", "svc_boulangerie": "sur_place", "svc_restaurant": "sur_place",
              "aeroport_min": "45", "svc_taxi": "sur_place", "svc_location_voiture": "sur_place", "paysage": "agreable",
              "prix_montant": "2.2", "prix_devise": "USD", "prix_unite": "pied"}
QUAI = {"nature": "quai", "visiteurs": "oui", "abri_bassin": "calme", "approche": "jour", "installations": "vetustes", "svc_eau_quai": "absent",
        "svc_electricite_quai": "absent", "svc_douches": "absent", "svc_mecanique": "absent", "prix_montant": "0"}
BOUEES = {"nature": "bouees", "poste": "bouee", "visiteurs": "oui", "abri_bassin": "ferme", "approche": "jour", "installations": "bonnes",
          "surete": "aucun", "svc_eau_quai": "sur_place", "svc_douches": "sur_place", "svc_electricite_quai": "absent",
          "prix_montant": "25", "prix_devise": "USD", "prix_unite": "nuit"}


class Ports(unittest.TestCase):
    def test_marina_du_marin(self):
        """Tout connu : 8,6 × 30 + 9,2 × 25 + 6,8 × 20 + 9 × 15 + 3 × 10 = 7,9 ; 2,2 $/ft la nuit = 80 € pour 12 m, « cher »."""
        s = ev.evaluer(MARIN_PORT, genre="port")
        self.assertEqual((s["note"], s["libelle"], s["confiance"], s["nuit"]), (7.9, "Bon", "elevee", None))
        self.assertEqual({g["cle"]: g["note"] for g in s["groupes"]}, {"securite": 8.6, "services": 9.2, "confort": 6.8, "terre": 9.0, "prix": 3.0})
        calcules = {c["cle"]: c["valeur"] for c in s["criteres"] if c["origine"] == "calcule"}
        self.assertEqual(calcules, {"services_ponton": "complets", "technique": "complet", "avitaillement": "bourg", "desserte": "base", "prix": "cher"})
        self.assertAlmostEqual(referentiel.prix_euros(MARIN_PORT), 79.7, places=1)
        usages = {u["cle"]: u["note"] for u in s["usages"]}
        self.assertEqual((usages["escale"], usages["technique"], usages["base"], usages["budget"]), (7.5, 10.0, 9.3, 6.2))
        self.assertIn("Base de départ", s["adapte"])

    def test_quai_sans_service(self):
        """Un port sans service est noté bas (Aucun 1 et 2), pas « sans objet » ; sanitaires absents : sans objet ; gratuit."""
        s = ev.evaluer(QUAI, genre="port")
        self.assertEqual((s["note"], s["libelle"], s["confiance"]), (5.1, "Correct", "moyenne"))
        self.assertEqual({g["cle"]: g["note"] for g in s["groupes"]}, {"securite": 6.5, "services": 1.4, "confort": None, "terre": None, "prix": 10.0})
        valeurs = {c["cle"]: c["valeur"] for c in s["criteres"] if c["valeur"]}
        self.assertEqual((valeurs["services_ponton"], valeurs["technique"], valeurs["prix"]), ("aucun", "aucun", "gratuit"))
        self.assertIn(("Escale technique", "aucun service technique"), s["deconseille"])
        self.assertEqual(next(u["note"] for u in s["usages"] if u["cle"] == "budget"), 7.2)

    def test_champ_de_bouees(self):
        s = ev.evaluer(BOUEES, genre="port")
        self.assertEqual((s["note"], s["libelle"]), (7.3, "Bon"))
        self.assertEqual({g["cle"]: g["note"] for g in s["groupes"]}, {"securite": 9.0, "services": 5.0, "confort": None, "terre": None, "prix": 8.0})
        self.assertEqual(ev.services_ponton(BOUEES), ("partiels", 5))  # l'eau au ponton d'annexe, pas d'électricité

    def test_ferme_plafonds_et_exclusions(self):
        s = ev.evaluer(dict(MARIN_PORT, visiteurs="non"), genre="port")
        self.assertEqual((s["interdit"], s["note"], s["libelle"]), (True, None, "Pas de place visiteurs"))
        self.assertTrue(all(u["exclu"] == "pas de place visiteurs" for u in s["usages"]))
        self.assertEqual(ev.evaluer(dict(MARIN_PORT, abri_bassin="intenable"), genre="port")["plafond"], "intenable par houle")
        self.assertEqual(ev.evaluer(dict(MARIN_PORT, installations="dangereuses"), genre="port")["note"], 4.0)
        cyclonique = next(u for u in ev.evaluer(dict(MARIN_PORT, abri_cyclonique="non"), genre="port")["usages"] if u["cle"] == "cyclonique")
        self.assertEqual((cyclonique["note"], cyclonique["exclu"]), (None, "à quitter en cas d’alerte"))
        self.assertEqual(ev.evaluer(dict(MARIN_PORT, approche="technique"), genre="port")["debutant"], ["approche délicate"])

    def test_calcules(self):
        self.assertEqual(ev.services_ponton({"svc_eau_quai": "proximite", "svc_wifi": "sur_place"}), ("minimaux", 3))  # à proximité ≠ au quai
        self.assertEqual(ev.services_ponton({}), (None, None))
        self.assertEqual(ev.technique({"svc_grue": "sur_place"}), ("partiel", 7))
        self.assertEqual(ev.technique({"svc_voilerie": "proximite"}), ("depannage", 4))
        self.assertEqual(ev.desserte({"svc_taxi": "sur_place"}), ("limitee", 5))
        self.assertEqual(ev.desserte({"aeroport_min": "20", "svc_location_voiture": "proximite"}), ("base", 10))
        self.assertEqual(ev.desserte({"svc_taxi": "absent", "aeroport_min": "90"}), ("isolee", 2))
        self.assertEqual(ev.desserte({}), (None, None))
        self.assertEqual(ev.prix_port({"prix_montant": "4", "prix_devise": "EUR", "prix_unite": "metre"}), ("moyen", 6))  # 48 €
        self.assertEqual(ev.prix_port({"prix_montant": "0"}), ("gratuit", 10))

    def test_grille_coherente(self):
        """Groupes et critères se couvrent, poids à 100 ; une clé commune aux deux grilles garde libellé et valeurs du mouillage."""
        self.assertEqual(sorted(c for _, _, _, poids in referentiel.GROUPES_PORT for c in poids), sorted(c[0] for c in referentiel.CRITERES_PORT))
        self.assertEqual(sum(g[2] for g in referentiel.GROUPES_PORT), 100)
        self.assertTrue(all(sum(p.values()) == 100 for _, _, _, p in referentiel.GROUPES_PORT))
        self.assertEqual((len(referentiel.SAISIS_PORT), len(referentiel.CALCULES_PORT)), (11, 5))
        communs = [c for c in referentiel.PAR_CLE_PORT if c in referentiel.PAR_CLE]
        self.assertEqual(sorted(communs), ["approche", "avitaillement", "calme", "nuisances", "paysage", "prix", "surete"])
        for c in communs:
            self.assertEqual(referentiel.PAR_CLE_PORT[c][4], referentiel.PAR_CLE[c][4])
        faits = {c: v for c, _, _, v in referentiel.FAITS}
        for c, _, _, v in referentiel.FAITS_PORT:
            if c in faits and c != "prix_montant":
                self.assertEqual(v, faits[c], c)
        champs = dict((c, v) for c, _, v in referentiel.champs("port"))
        self.assertEqual(champs["svc_wifi_tarif"], ("compris", "gratuit", "payant"))
        self.assertNotIn("svc_shipchandler_tarif", champs)
        self.assertNotIn("nuit", champs)
        self.assertEqual(referentiel.champs(), referentiel.champs("mouillage"))


if __name__ == "__main__":
    unittest.main()
