"""Pages de zone complètes (retour du fondateur du 18/12) : contrôles avant écriture et format de la page."""
import sys
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "etl"))
sys.path.insert(0, str(RACINE / "site"))
import page_zone  # noqa: E402
import rediger_zones as rz  # noqa: E402

PAIRE = [["Entrée", "Le port d'entrée le plus proche est Fajardo."]]
ILE = {"nom_article": "Culebra", "description": ["Une petite île.", "Un bon mouillage.", "Le vent d'est domine."],
       "arriver": PAIRE * 3, "histoire": [["1975", "La Marine quitte l'île."]] * 2, "evenements": [],
       "saisons": [{"mois": [8, 9], "nom": "Cyclones", "texte": "Risque le plus fort.", "risque": True}],
       "sources": ["https://fr.wikipedia.org/wiki/Culebra"]}
PAYS = {**ILE, "langues": "Espagnol", "monnaie": "Dollar (USD)", "pratique": PAIRE * 2, "chiffres": PAIRE * 3}


class Controles(unittest.TestCase):
    def test_pages_propres(self):
        self.assertEqual(rz.defauts(ILE, [], False), [])
        self.assertEqual(rz.defauts(PAYS, [], True), [])

    def test_refus(self):
        self.assertTrue(rz.defauts({**ILE, "description": ILE["description"][:2]}, [], False))  # 3 paragraphes
        self.assertTrue(rz.defauts(PAYS, [], False))  # langues, monnaie… jamais sur une île
        self.assertTrue(rz.defauts({**ILE, "arriver": [["Bouées", "Voir www.exemple.com."]] * 3}, [], False))
        self.assertTrue(rz.defauts({**ILE, "arriver": [["x", "y" * 800]] * 3}, [], False))

    def test_page_valide(self):
        for c, pays in ((ILE, False), (PAYS, True)):
            page = rz.contenu(c, {"zone": "Culebra"}, pays)
            self.assertEqual(page_zone.valider(page, pays), [])
            self.assertIn("D059", page["_note"])  # remplaçable par l'agent, jamais un texte du fondateur

    def test_schema_pays(self):
        self.assertIn("chiffres", rz.schema(True)["required"])
        self.assertNotIn("chiffres", rz.schema(False)["properties"])


if __name__ == "__main__":
    unittest.main()
