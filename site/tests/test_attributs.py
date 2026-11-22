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
        a = am.automatique(passage("Ancre sur sable si autorisée ; pas de bouée visiteurs. Ancrage éventuel au sud."))
        self.assertEqual(a["amarrage"], "ancre")
        a = am.automatique(passage("Bouées de la ZMO fermées jusqu’au 31 décembre ; pas d’ancre dans le périmètre."))
        self.assertNotIn("amarrage", a)
        a = am.automatique(passage("Ancre uniquement hors périmètre des épaves et autres zones interdites."))
        self.assertEqual(a["amarrage"], "ancre")  # « interdites » porte sur les zones, pas sur l'ancre

    def test_quai_cite_n_est_pas_un_poste(self):
        for texte in ("Pontons d’annexe signalés.", "Quai principal utilisé par les navettes.", "D’après Ti’Ponton, sable.",
                      "Laisser libre le quai de ferry."):
            self.assertNotIn("quai", am.automatique(passage(texte)).get("amarrage", ""), texte)
        self.assertIn("quai", am.automatique(passage("Bouées sous contrat ou quai sur réservation."))["amarrage"])

    def test_doute(self):
        a = am.automatique(passage("Les bouées aperçues peuvent être privées."))
        self.assertEqual(a["amarrage"], "bouee?")

    def test_houle_nuit_fond_profondeur(self):
        a = am.automatique(passage("Ancre de beau temps sur sable, 3 à 6 m rapportés. Houle de nord ; pas de nuit."))
        self.assertEqual((a["houle"], a["houle_de"], a["nuit"]), ("variable", "N", "non"))
        self.assertEqual((a["fond"], a["profondeur"]), ("sable", "3–6"))
        self.assertEqual(am.automatique(passage("Baie ouverte, ressac."))["houle"], "rouleur")
        self.assertNotIn("profondeur", am.automatique(passage("Navires de 10–15 m sur bouée.")))

    def test_prix(self):
        self.assertEqual(am.automatique(passage("Bouées payantes, 30 EC$ par nuit."))["prix"], "payant")
        martinique = [("Mouillages", ["Pour un mouillage sur ancre autorisé, aucune redevance spécifique n’a été repérée."])]
        self.assertEqual(am.automatique(passage("Ancre sur sable.", martinique))["prix"], "gratuit")
        self.assertNotIn("prix", am.automatique(passage("Ancre sur sable.")))

    def test_sous_reserve_n_est_pas_une_reserve(self):
        self.assertNotIn("reglemente", am.automatique(passage("Ancre sous réserve par bonnes conditions.")))
        self.assertEqual(am.automatique(passage("Mouillage interdit dans la réserve."))["reglemente"], "oui")


class Fondateur(unittest.TestCase):
    def test_le_fondateur_prime_et_efface(self):
        p = passage("Ancre sur sable ; houle de nord.")
        a = am.attributs("x", p, {"x": {"houle": "-", "securite": "vigilance", "securite_note": "vols d’annexe"}})
        self.assertNotIn("houle", a)
        self.assertEqual(a["securite"], "vigilance")

    def test_formulaire_n_ecrit_que_les_ecarts(self):
        self.assertEqual(attributs_mouillages.colonne_fondateur("amarrage", "bouee;ancre", "ancre;bouee"), "")
        self.assertEqual(attributs_mouillages.colonne_fondateur("houle", "", "variable"), "-")
        self.assertEqual(attributs_mouillages.colonne_fondateur("securite", "sur", ""), "sur")
        with self.assertRaises(ValueError):
            attributs_mouillages.colonne_fondateur("securite", "<script>", "")

    def test_corrections_ignore_les_colonnes_auto(self):
        with tempfile.TemporaryDirectory() as d:
            chemin = Path(d) / "a.csv"
            with chemin.open("w", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, ["lieu", "nom", "houle_auto", "houle", "relu"])
                w.writeheader()
                w.writerow({"lieu": "x", "nom": "X", "houle_auto": "variable", "houle": "abrite", "relu": "oui"})
            self.assertEqual(am.corrections(chemin), {"x": {"houle": "abrite", "relu": "oui"}})


class Affichage(unittest.TestCase):
    def test_huit_pictos_et_inconnus(self):
        o = am.pictos({"amarrage": "ancre;bouee?", "houle": "rouleur", "houle_de": "N;NO"})
        self.assertEqual([x[0] for x in o], ["amarrage", "houle", "fond", "bateaux", "prix", "securite", "ambiance", "affluence"])
        self.assertEqual(o[0][3:], ("Ancre", "info"))
        self.assertEqual(o[1][3:], ("Rouleur, exposé au N, NO", "mauvais"))
        self.assertTrue(all(x[4] == "inconnu" for x in o[2:]))

    def test_pastilles(self):
        self.assertEqual([p[2] for p in am.pastilles({"nuit": "non", "reglemente": "oui", "annexe": "oui"})],
                         ["Jour seulement", "Zone réglementée", "Ponton d’annexe"])

    def test_intro(self):
        p = passage("Crocus : ancre sur sable selon permis. Little Bay : bouée du parc, pas de nuit ([parc](https://x.org)).")
        self.assertEqual(am.intro(p, "Little Bay"), "Little Bay : bouée du parc, pas de nuit.")
        p = passage("Quai et bouées payants ; ancre à l’extérieur. Deux avis Navily citent 52 USD.")
        self.assertNotIn("Navily", am.intro(p))


if __name__ == "__main__":
    unittest.main()
