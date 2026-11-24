"""python3 -m unittest discover -s etl/tests

Zones réglementées et espaces protégés tirés d'OpenStreetMap / OpenSeaMap (etl/reglementation.py) : classement, anneaux
des relations, simplification, objets écartés.
"""
import sys
import unittest
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path[:0] = [str(ICI.parent), str(ICI.parent.parent / "site")]
import reglementation as r  # noqa: E402


def chemin(*pts):
    return [{"lat": la, "lon": lo} for lo, la in pts]


A, B, C, D = (-61.0, 14.5), (-61.0, 14.51), (-60.99, 14.51), (-60.99, 14.5)


class Classement(unittest.TestCase):
    def test_restrictions(self):
        self.assertEqual(r.classer({"seamark:type": "restricted_area", "seamark:restricted_area:restriction": "no_anchoring"})[0], "mouillage_interdit")
        self.assertEqual(r.classer({"seamark:type": "restricted_area", "seamark:restricted_area:restriction": "no_entry",
                                    "seamark:restricted_area:category": "military"}), ("acces_interdit", "Zone militaire, accès interdit"))
        self.assertEqual(r.classer({"seamark:type": "restricted_area", "name": "Limit of Port of X"})[1], "Limites administratives du port")
        self.assertEqual(r.classer({"seamark:type": "anchorage", "seamark:anchorage:category": "small_craft"})[0], "mouillage_zone")
        self.assertEqual(r.classer({"seamark:type": "mooring", "seamark:mooring:category": "buoy"})[0], "bouee")

    def test_espaces_proteges(self):
        self.assertEqual(r.classer({"boundary": "protected_area", "name": "Îlet X", "protection_title": "Arrêté de protection de biotope"}),
                         ("protege", "Arrêté de protection de biotope"))
        self.assertIsNone(r.classer({"boundary": "protected_area"}), "membre sans nom d'un grand parc")
        self.assertIsNone(r.classer({"boundary": "protected_area", "name": "Parc naturel marin de la Martinique", "protect_class": "5"}))
        self.assertIsNone(r.classer({"boundary": "protected_area", "name": "Sanctuaire Agoa", "protect_class": "98"}))
        self.assertIsNone(r.classer({"boundary": "protected_area", "name": "RBI du Prêcheur", "protection_title": "Réserve biologique intégrale"}))
        self.assertIsNone(r.classer({"man_made": "pier"}))


class Geometrie(unittest.TestCase):
    def test_anneau_de_relation_recolle(self):
        # Trois chemins « outer » dans le désordre, le dernier à l'envers : un seul anneau fermé.
        membres = [{"role": "outer", "geometry": chemin(C, D, A)}, {"role": "outer", "geometry": chemin(A, B)},
                   {"role": "outer", "geometry": chemin(C, B)}]
        anneaux = r.anneaux(membres)
        self.assertEqual(len(anneaux), 1)
        self.assertEqual(anneaux[0][0], anneaux[0][-1])
        self.assertEqual(len(anneaux[0]), 5)

    def test_relation_incomplete_ecartee(self):
        self.assertEqual(r.anneaux([{"role": "outer", "geometry": chemin(A, B, C)}]), [])
        self.assertIsNone(r.geometrie({"type": "relation", "id": 1, "members": [{"role": "outer", "geometry": chemin(A, B, C)}]}))

    def test_chemin_ferme_et_ouvert(self):
        self.assertEqual(r.geometrie({"type": "way", "id": 1, "geometry": chemin(A, B, C, D, A)})["type"], "Polygon")
        self.assertEqual(r.geometrie({"type": "way", "id": 1, "geometry": chemin(A, B)})["type"], "LineString")
        self.assertEqual(r.geometrie({"type": "node", "id": 1, "lat": 14.5, "lon": -61.0})["coordinates"], [-61.0, 14.5])

    def test_simplification(self):
        droite = [[-61.0, 14.5], [-60.99999, 14.50001], [-60.99, 14.51]]  # le point du milieu est sur la corde
        self.assertEqual(r.simplifier(droite), [droite[0], droite[-1]])
        self.assertEqual(r.simplifier([list(A), list(B), list(C), list(D), list(A)]), [list(A), list(B), list(C), list(D), list(A)])

    def test_features(self):
        fs = r.features([
            {"type": "way", "id": 7, "tags": {"seamark:type": "restricted_area", "seamark:restricted_area:restriction": "no_anchoring",
                                              "source": "GAN 12 11 170"}, "geometry": chemin(A, B, C, D, A)},
            {"type": "way", "id": 8, "tags": {"boundary": "protected_area"}, "geometry": chemin(A, B, C, D, A)},
            {"type": "node", "id": 9, "lat": 14.5, "lon": -61.0, "tags": {"seamark:type": "anchorage"}}])
        self.assertEqual([f["properties"]["k"] for f in fs], ["mouillage_interdit", "mouillage_zone"])
        self.assertEqual(fs[0]["properties"], {"k": "mouillage_interdit", "t": "Mouillage interdit", "n": "", "c": r.COULEURS["mouillage_interdit"],
                                               "s": "OSM way 7 · GAN 12 11 170"})


if __name__ == "__main__":
    unittest.main()
