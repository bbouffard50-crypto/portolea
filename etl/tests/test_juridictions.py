import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import juridictions as j  # noqa: E402
import import_points_gps as ipg  # noqa: E402


def entite(couche, iso="GLP", territoire="Guadeloupe", pol_type=None, **extra):
    defaut = {"eez_internal_waters": "Internal waters", "eez_archipelagic_waters": "Archipelagic waters", "eez_12nm": "12NM", "eez": "200NM", "eez_land": "Union EEZ and country"}
    return {"couche": couche, "iso_ter1": iso, "territory1": territoire, "sovereign1": "France", "mrgid": 1,
            "pol_type": pol_type or defaut[couche], **extra}


class Requete(unittest.TestCase):
    def test_point_latitude_avant_longitude_et_une_filtre_par_couche(self):
        p = j.parametres(16.31, -61.8)
        self.assertEqual(p["version"], "1.1.0")
        self.assertEqual(p["CQL_FILTER"].count("INTERSECTS(the_geom, POINT(16.31000 -61.80000))"), 5)
        self.assertEqual(p["typeName"].split(",")[0], "MarineRegions:eez_internal_waters")
        self.assertEqual(p["propertyName"].count("("), 5)
        self.assertNotIn("the_geom", p["propertyName"])  # pas de géométrie dans la réponse

    def test_cle_de_cache_arrondie(self):
        self.assertEqual(j.cle(16.310001, -61.8), "16.31000,-61.80000")

    def test_hors_ligne_sans_cache_ne_sort_pas(self):
        self.assertIsNone(j.interroger(1.0, 2.0, {}, hors_ligne=True))


class Juridiction(unittest.TestCase):
    def test_eaux_interieures_avant_zee(self):
        r = j.juridiction([entite("eez"), entite("eez_land"), entite("eez_internal_waters")])
        self.assertEqual((r["niveau"], r["pays_mr"], r["territoire"]), ("eaux_interieures", "GP", "Guadeloupe"))

    def test_point_a_terre(self):
        r = j.juridiction([entite("eez_land", "VCT", "Saint Vincent and the Grenadines")])
        self.assertEqual((r["niveau"], r["pays_mr"]), ("terre", "VC"))

    def test_eaux_archipelagiques_avant_zee(self):
        r = j.juridiction([entite("eez", "BHS", "Bahamas"), entite("eez_archipelagic_waters", "BHS", "Bahamas")])
        self.assertEqual((r["niveau"], r["pays_mr"]), ("eaux_archipelagiques", "BS"))

    def test_mer_territoriale(self):
        r = j.juridiction([entite("eez_12nm", "DMA", "Dominica"), entite("eez", "DMA", "Dominica")])
        self.assertEqual((r["niveau"], r["pays_mr"]), ("mer_territoriale", "DM"))

    def test_revendication_concurrente_signalee(self):
        r = j.juridiction([entite("eez", "VEN", "Venezuela"),
                           entite("eez", "VEN", "Venezuela", "Overlapping claim", territory2="Aruba")])
        self.assertEqual((r["pays_mr"], r["pol_type"], r["autre_revendication"]), ("VE", "200NM", "Aruba"))

    def test_navassa_sans_iso(self):
        r = j.juridiction([entite("eez_land", None, "Navassa Island", "Overlapping claim")])
        self.assertEqual(r["pays_mr"], "UM")

    def test_aucun_polygone(self):
        self.assertEqual(j.juridiction([])["niveau"], "aucun")

    def test_tous_les_pays_du_projet_ont_un_code_marine_regions(self):
        connus = set(j.ISO2.values()) | set(j.TERRITOIRES_SANS_ISO.values())
        self.assertEqual(set(ipg.PAYS) - connus, set())


class Lignes(unittest.TestCase):
    def test_ecart_et_lieux_sans_coordonnees_ignores(self):
        zones = [{"ext_key": "GP", "pays": "GP"}, {"ext_key": "DM", "pays": "DM"}]
        lieux = [{"ext_key": "a", "nom": "A", "type": "mouillage", "lat": 16.3, "lon": -61.8, "zone_key": "GP", "statut_publication": "publie"},
                 {"ext_key": "b", "nom": "B", "type": "mouillage", "lat": 15.5, "lon": -61.4, "zone_key": "DM", "statut_publication": "publie"},
                 {"ext_key": "c", "nom": "C", "type": "poi", "lat": None, "lon": None, "zone_key": "DM", "statut_publication": "publie"}]
        cache = {j.cle(16.3, -61.8): [entite("eez_internal_waters")], j.cle(15.5, -61.4): [entite("eez", "GLP", "Guadeloupe")]}
        rows = j.lignes(lieux, zones, cache, hors_ligne=True)
        self.assertEqual([(r["ext_key"], r["ecart"], r["niveau"]) for r in rows], [("a", "non", "eaux_interieures"), ("b", "oui", "zee")])
        self.assertIn("1 écarts", j.resume(rows))
        self.assertIn("b (B)", j.resume(rows))


if __name__ == "__main__":
    unittest.main()
