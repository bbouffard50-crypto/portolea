"""Rédaction des îles sans texte (D059) : contrôles avant écriture et format de la page."""
import sys
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "etl"))
sys.path.insert(0, str(RACINE / "site"))
import page_zone  # noqa: E402
import rediger_iles as ri  # noqa: E402

GUIDE = ["Honda : chenal d’entrée à suivre avec attention, plan d’eau abrité de 3 à 7 m sur vase et sable ; bonne protection contre la houle et les vents d’est."]
BON = {"nom_article": "Culebra",
       "description": ["Culebra est une petite île à l'est de Porto Rico, entre Vieques et Saint-Thomas, avec un seul village, Dewey.",
                       "Ensenada Honda est le mouillage le mieux protégé ; on y entre par une passe balisée, avec prudence."],
       "arriver": [["Entrée", "Le port d'entrée le plus proche est Fajardo."]],
       "histoire": [["1975", "La Marine quitte l'île."]],
       "evenements": [{"mois": [7], "nom": "Fêtes patronales", "texte": "Procession et musique à Dewey."}],
       "sources": ["https://fr.wikipedia.org/wiki/Culebra"], "_tours": 5}


class Controles(unittest.TestCase):
    def test_texte_propre_accepte(self):
        self.assertEqual(ri.defauts(BON, GUIDE), [])

    def test_refus(self):
        copie = {**BON, "arriver": [["Honda", "Chenal d’entrée à suivre avec attention, plan d’eau abrité de 3 à 7 m sur vase et sable."]]}
        self.assertTrue(any("trop proche du guide" in x for x in ri.defauts(copie, GUIDE)))
        for mauvais in ("On mouille par 18° 18′ N.", "Voir www.exemple.com pour les bouées.", "Selon les guides, le fond tient bien.",
                        "Position 18.30412, -65.30117."):
            c = {**BON, "description": [BON["description"][0], mauvais]}
            self.assertTrue(ri.defauts(c, GUIDE), mauvais)
        self.assertIn("description : 2 ou 3 paragraphes", ri.defauts({**BON, "description": BON["description"][:1]}, GUIDE))
        self.assertTrue(ri.defauts({**BON, "evenements": [{"mois": [13], "nom": "x", "texte": "y"}]}, GUIDE))
        self.assertTrue(ri.defauts({**BON, "description": [BON["description"][0], "Navily le recommande."]}, GUIDE))
        self.assertIn("description : mot interne « dossier »",
                      ri.defauts({**BON, "description": [BON["description"][0], "Le dossier retient trois mouillages."]}, GUIDE))

    def test_nom_de_la_zone(self):
        self.assertEqual(ri.nom_article("Saint-Jean", "St John"), "St John")
        for propose, zone in (("Margarita", "Isla Margarita"), ("Tintamarre", "Île Tintamarre"), ("les Colorados", "Los Colorados"),
                              ("la Dominique", "Dominique"), ("les Anses-d’Arlet et le Diamant", "Anses-d’Arlet et Diamant")):
            self.assertEqual(ri.nom_article(propose, zone), propose)

    def test_contenu_est_une_page_valide(self):
        c = ri.contenu(BON, {}, "haiku")
        self.assertEqual(page_zone.valider(c, False), [])
        self.assertNotIn("sources", c)
        self.assertIn("https://fr.wikipedia.org/wiki/Culebra", c["_note"])  # provenance interne, jamais affichée
        self.assertEqual(c["arriver"], [["Entrée", "Le port d’entrée le plus proche est Fajardo."]])  # apostrophe typographique


if __name__ == "__main__":
    unittest.main()
