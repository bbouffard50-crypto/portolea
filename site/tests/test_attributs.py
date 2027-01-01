"""python3 -m unittest discover -s site/tests

Le mouillage en bref (D016) : lecture des guides phrase par phrase, primauté du fondateur, pictos, pastilles et intro.
"""
import csv
import sys
import tempfile
import unittest
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path[:0] = [str(ICI.parent), str(ICI.parent.parent / "etl")]
import attributs_mouillage as am  # noqa: E402
import attributs_mouillages  # noqa: E402


def passage(texte, contexte=()):
    return {"titre": "Test", "colonnes": [("Amarrage, fond et vigilance", texte), ("Services", "Restaurants.")],
            "contexte": list(contexte)}


class Guides(unittest.TestCase):
    def test_modes_et_negations(self):
        a = am.lecture_guides(passage("Ancre sur sable si autorisée ; pas de bouée visiteurs. Ancrage éventuel au sud."))
        self.assertEqual(a["amarrage"], "ancre")
        a = am.lecture_guides(passage("Bouées de la ZMO fermées jusqu’au 31 décembre ; pas d’ancre dans le périmètre."))
        self.assertNotIn("amarrage", a)
        a = am.lecture_guides(passage("Ancre uniquement hors périmètre des épaves et autres zones interdites."))
        self.assertEqual(a["amarrage"], "ancre")  # « interdites » porte sur les zones, pas sur l'ancre

    def test_quai_cite_n_est_pas_un_poste(self):
        for texte in ("Pontons d’annexe signalés.", "Quai principal utilisé par les navettes.", "D’après Ti’Ponton, sable.",
                      "Laisser libre le quai de ferry."):
            self.assertNotIn("quai", am.lecture_guides(passage(texte)).get("amarrage", ""), texte)
        self.assertIn("quai", am.lecture_guides(passage("Bouées sous contrat ou quai sur réservation."))["amarrage"])
        # Palm Island (25/11) : la barre oblique ne casse pas la négation
        self.assertNotIn("quai", am.lecture_guides(passage("Ni mouillage de nuit garanti, ni passerelle/ponton visiteur confirmé.")).get("amarrage", ""))

    def test_fond_a_eviter_n_est_pas_le_fond(self):
        """« hors herbiers », « pas dans les herbiers », « éviter corail » : le fond cité pour être évité ne compte pas (25/11)."""
        for texte in ("Rester hors herbiers.", "Ancre sur le sable balisé, pas dans les herbiers.", "Sable clair, hors herbiers/corail.",
                      "Sable blanc de bonne tenue, éviter les herbiers."):
            fond = am.lecture_guides(passage(texte)).get("fond", "")
            self.assertNotIn("herbier", fond, texte)
            self.assertNotIn("corail", fond, texte)
        self.assertEqual(am.lecture_guides(passage("Fond de sable et herbier."))["fond"], "sable;herbier")

    def test_approche_n_est_pas_une_roche(self):
        """« approche », « proches », « accroche » ne sont pas un fond de roche : 55 fiches en avaient un à tort (01/01/2027)."""
        for texte in ("Sable. Approche franche sur la côte ouest.", "Sable, îlots proches.", "Sable, vérifier l’accroche."):
            self.assertEqual(am.automatique(passage(texte))["fond"], "sable", texte)
        for texte, fond in (("Fond rocheux.", "roche"), ("Sable et roches.", "sable;roche"), ("Sable, rochers au nord.", "sable;roche")):
            self.assertEqual(am.automatique(passage(texte))["fond"], fond, texte)

    def test_doute(self):
        a = am.lecture_guides(passage("Les bouées aperçues peuvent être privées."))
        self.assertEqual(a["amarrage"], "bouee?")

    def test_houle_nuit_fond_profondeur(self):
        a = am.lecture_guides(passage("Ancre de beau temps sur sable, 3 à 6 m rapportés. Houle de nord ; pas de nuit."))
        self.assertEqual((a["houle"], a["houle_de"], a["nuit"]), ("variable", "N", "non"))
        self.assertEqual((a["fond"], a["profondeur"]), ("sable", "3–6"))
        self.assertEqual(am.lecture_guides(passage("Baie ouverte, ressac."))["houle"], "rouleur")
        # un ressac lié à une houle ne vient que par moments (volume 4, 31/12 : Anse Cochon, Cumberland Bay restent des nuits)
        self.assertEqual(am.lecture_guides(passage("Abri des vents d’est, ressac par houle d’ouest/nord-ouest."))["houle"], "variable")
        self.assertNotIn("profondeur", am.lecture_guides(passage("Navires de 10–15 m sur bouée.")))

    def test_prix(self):
        self.assertEqual(am.lecture_guides(passage("Bouées payantes, 30 EC$ par nuit."))["prix"], "payant")
        martinique = [("Mouillages", ["Pour un mouillage sur ancre autorisé, aucune redevance spécifique n’a été repérée."])]
        self.assertEqual(am.lecture_guides(passage("Ancre sur sable.", martinique))["prix"], "gratuit")
        self.assertNotIn("prix", am.lecture_guides(passage("Ancre sur sable.")))

    def test_sous_reserve_n_est_pas_une_reserve(self):
        self.assertNotIn("reglemente", am.lecture_guides(passage("Ancre sous réserve par bonnes conditions.")))
        self.assertEqual(am.lecture_guides(passage("Mouillage interdit dans la réserve."))["reglemente"], "oui")


class Fondateur(unittest.TestCase):
    def test_le_fondateur_prime_et_efface(self):
        p = passage("Ancre sur sable ; mouillage rouleur, houle de nord.")
        self.assertEqual(am.attributs("x", p, {})["roulis"], "souvent")
        a = am.attributs("x", p, {"x": {"roulis": "-", "surete": "vigilance", "surete_note": "vols d’annexe"}})
        self.assertNotIn("roulis", a)
        self.assertEqual(a["surete"], "vigilance")
        self.assertEqual(a["_fondateur"], {"surete", "surete_note"})

    def test_formulaire_n_ecrit_que_les_ecarts(self):
        self.assertEqual(attributs_mouillages.colonne_fondateur("amarrage", "bouee;ancre", "ancre;bouee"), "")
        self.assertEqual(attributs_mouillages.colonne_fondateur("roulis", "", "certaines"), "-")
        self.assertEqual(attributs_mouillages.colonne_fondateur("surete", "aucun", ""), "aucun")
        self.assertEqual(attributs_mouillages.colonne_fondateur("fond", "sable_vaseux;dalle", ""), "sable_vaseux;dalle")
        self.assertEqual(attributs_mouillages.colonne_fondateur("svc_gazole", "proximite", ""), "proximite")
        for champ, valeur in (("surete", "<script>"), ("fond", "lave"), ("abri_de", "NNE"), ("svc_gazole", "oui")):
            with self.assertRaises(ValueError):
                attributs_mouillages.colonne_fondateur(champ, valeur, "")

    def test_corrections_ignore_les_colonnes_auto(self):
        with tempfile.TemporaryDirectory() as d:
            chemin = Path(d) / "a.csv"
            with chemin.open("w", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, ["lieu", "nom", "roulis_auto", "roulis", "relu"])
                w.writeheader()
                w.writerow({"lieu": "x", "nom": "X", "roulis_auto": "certaines", "roulis": "calme", "relu": "oui"})
            self.assertEqual(am.corrections(chemin), {"x": {"roulis": "calme", "relu": "oui"}})


class Affichage(unittest.TestCase):
    def test_pictos_des_faits(self):
        """D029 : les pictos ne portent que des faits ; les critères notés sont dans le Portolea score."""
        o = am.pictos({"amarrage": "ancre;bouee?", "fond": "sable;herbier", "profondeur": "3–8", "capacite": "petite",
                       "prix_montant": "40", "prix_devise": "XCD"})
        self.assertEqual([x[0] for x in o], ["amarrage", "fond", "bateaux", "capacite", "prix"])
        self.assertEqual([x[3] for x in o], ["Ancre", "Sable, herbier · 3–8 m", "Non renseigné", "1 à 3 bateaux", "40 EC$ par nuit"])
        self.assertEqual(o[2][4], "inconnu")
        self.assertEqual(am.pictos({"prix_montant": "0"})[4][3], "Gratuit")

    def test_sources_du_web_et_de_la_fiche_redigee(self):
        """D024 : guides < web (« à confirmer ») < fiche rédigée (anciens champs, convertis) < fondateur."""
        web = {"x": {"fond": "sable", "profondeur": "5–8", "prix": "gratuit"}}
        a = am.attributs("x", passage("Ancre."), fondateur={}, faits_web=web, rubriques_web={})
        self.assertEqual(a["_web"], {"fond", "profondeur", "prix_montant"})
        self.assertEqual(am.pictos(a)[1][3:], ("Sable · 5–8 m, à confirmer", "moyen"))
        a = am.attributs("x", passage("Ancre."), fondateur={"x": {"prix_montant": "-"}}, redige={"fond": "vase", "houle": "abrite"},
                         faits_web=web, rubriques_web={})
        self.assertEqual((a["fond"], a["roulis"], a.get("prix_montant"), a["_web"]), ("vase", "calme", None, {"profondeur"}))
        rubriques = {"x": {"services": [("Station-service à terre, pas de pompe à flot connue (1)", "osm")],
                           "terre": [("Boulangerie (2) : Chez Paul", "osm")]}}
        a = am.attributs("x", passage("Ancre."), fondateur={}, faits_web={}, rubriques_web=rubriques)
        self.assertEqual((a["svc_gazole"], a["svc_boulangerie"]), ("sur_place", "sur_place"))
        self.assertIn("svc_gazole", a["_web"])
        self.assertEqual(am.rose_secteurs({"abri_de": "NE;E", "roulis": "certaines", "houle_de": "N;E"}), ({"NE", "E"}, {"N"}))
        self.assertEqual(am.rose_secteurs({"roulis": "calme", "houle_de": "N"}), (set(), set()))
        self.assertEqual(am.tri({"S", "N", "O"}), ["N", "S", "O"])

    def test_guides_vers_le_referentiel(self):
        """D029 : les anciens critères lus dans les guides deviennent des champs du référentiel ; faits nouveaux par mots déclencheurs."""
        a = am.automatique(passage("Ancre sur sable. Passe entre les récifs, approche de jour. Mouillage interdit dans la réserve ; "
                                   "plage de sable où débarquer en annexe. Snorkeling et sentier vers le fort. Rafales en soirée.",
                                   ))
        self.assertEqual((a["approche"], a["plage"], a["activites"], a["vent_irregulier"]), ("delicate", "petite", "randonnee;visite", "oui"))
        self.assertEqual((a["statut"], a["statut_detail"]), ("restreint", "Mouillage interdit dans la réserve"))
        a = am.automatique(passage("Accès facile. Plage privée, débarquement difficile sur les rochers. Sillages des navettes."))
        self.assertEqual((a["approche"], a["plage"], a["debarquement"], a["roulis"]), ("jour", "sans_objet", "difficile", "certaines"))
        a = am.automatique(passage("Ancre, gratuit. Trou à cyclone soumis à arrêté. Place pour deux bateaux maximum.",))
        self.assertEqual((a["prix_montant"], a["abri_cyclonique"], a["capacite"]), ("0", "reglemente", "petite"))
        a = am.automatique({"titre": "T", "colonnes": [("Amarrage", "Ancre."), ("Services", "Gazole au ponton ; pas de laverie. Boulangerie.")],
                            "contexte": []})
        self.assertEqual((a["svc_gazole"], a["svc_laverie"], a["svc_boulangerie"]), ("sur_place", "absent", "sur_place"))

    def test_conversion_des_anciens_champs(self):
        import referentiel
        a = referentiel.depuis_ancien({"houle": "rouleur", "securite": "risque", "ambiance": "anime", "affluence": "forte",
                                       "annexe": "oui", "acces": "facile", "arrivee_nuit": "possible", "reglemente": "oui",
                                       "reglemente_detail": "Réserve", "tenue": "mediocre", "nuit": "non", "prix": "payant",
                                       "prix_detail": "bouée 30 EC$", "activites": "snorkeling;observation", "houle_de": "N"})
        self.assertEqual(a, {"roulis": "souvent", "surete": "vols", "calme": "anime_jour", "affluence": "plein", "debarquement": "ponton",
                             "approche": "nuit", "statut": "restreint", "statut_detail": "Réserve", "tenue_experience": "derapages",
                             "nuit": "jour", "prix_detail": "bouée 30 EC$", "prix_montant": "30", "prix_devise": "XCD",
                             "activites": "observation", "houle_de": "N"})
        self.assertEqual(referentiel.depuis_ancien({"houle": "-", "acces": "?"}), {"roulis": "-"})

    def test_pastilles(self):
        self.assertEqual([p[2] for p in am.pastilles({"statut": "restreint", "nuit": "jour", "abri_cyclonique": "oui", "clearance": "oui"})],
                         ["Zone réglementée", "Mouillage de jour", "Trou à cyclone", "Clearance sur place"])
        self.assertEqual([p[2] for p in am.pastilles({"statut": "interdit", "roulis": "calme", "fond": "sable", "abri_de": "NE;E;SE"})],
                         ["Mouillage interdit", "Nuit agréable"])

    def test_intro(self):
        p = passage("Crocus : ancre sur sable selon permis. Little Bay : bouée du parc, pas de nuit ([parc](https://x.org)).")
        self.assertEqual(am.intro(p, "Little Bay"), "Little Bay : bouée du parc, pas de nuit.")
        p = passage("Quai et bouées payants ; ancre à l’extérieur. Deux avis Navily citent 52 USD.")
        self.assertNotIn("Navily", am.intro(p))


if __name__ == "__main__":
    unittest.main()
