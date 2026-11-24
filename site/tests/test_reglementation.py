"""python3 -m unittest discover -s site/tests

Couche « réglementation » des fiches (D027) : zones réglementées, espaces protégés et mouillages balisés tirés
d'OpenStreetMap / OpenSeaMap (site/contenu/reglementation/*.geojson), gardés autour du lieu, légende et données embarquées.
"""
import sys
import unittest
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent))
import donnees  # noqa: E402
import fiche_auto  # noqa: E402
import page_lieu  # noqa: E402

D = donnees.charger()
CAFARD = {"lat": 14.4687, "lon": -61.0429}  # Anse Cafard, face au Rocher du Diamant


class Reglementation(unittest.TestCase):
    def test_objets_proches_seulement(self):
        fc = page_lieu.reglementation(CAFARD)
        noms = {f["properties"]["n"] for f in fc["features"]}
        self.assertIn("Rocher du Diamant", noms)
        self.assertNotIn("Réserve naturelle de la presqu'île de la Caravelle", noms)
        self.assertTrue(all("s" not in f["properties"] for f in fc["features"]), "la provenance reste hors des pages publiques")
        self.assertEqual(page_lieu.reglementation({"lat": 12.45, "lon": -61.48})["features"], [])  # Tyrrel Bay : rien de connu

    def test_legende(self):
        html = page_lieu.bloc_reglementation(page_lieu.reglementation(CAFARD))
        self.assertIn("Espace protégé", html)
        self.assertIn("font foi", html)
        self.assertNotIn("Mouillage interdit", html)
        fdf = page_lieu.bloc_reglementation(page_lieu.reglementation({"lat": 14.60, "lon": -61.07}))  # baie de Fort-de-France
        self.assertIn("Accès interdit", fdf)
        self.assertIn("Zone de mouillage balisée", fdf)

    def test_fiche(self):
        lieu = next(x for x in D["lieux"] if x["nom"].startswith("Anse Cafard") and x["lat"] is not None)
        proches = [(v, page_lieu.distance(lieu, v)) for v in page_lieu.voisins(D, lieu)]
        fiche = fiche_auto.construire(D, lieu, proches, [], [])
        page = page_lieu.construire(D, fiche_auto.nom_fiche(D, lieu), fiche, apercu=False)["contenu"]
        self.assertIn('class="l-carte__regl"', page)
        self.assertIn('class="l-plan l-plan--regl"', page)
        self.assertIn("Rocher du Diamant", page.split('class="l-carte__regl"')[1])
        tyrrel = page_lieu.construire(D, "tyrrel-bay", apercu=False)["contenu"]
        self.assertNotIn("l-carte__regl", tyrrel)


if __name__ == "__main__":
    unittest.main()
