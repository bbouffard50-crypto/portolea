"""python3 -m unittest discover -s etl/tests

Le test d'intégration ne tourne que si TEST_DATABASE_URL pointe vers une base
PostGIS vide où db/migrations/001_init_places.sql a été appliqué.
"""
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import import_points_gps as m  # noqa: E402


def point(**kw):
    row = {"volume": "1", "fiche": "1.01", "secteur": "Montserrat", "spot": "Little Bay",
           "latitude_wgs84": "16.80183", "longitude_wgs84": "-62.20367",
           "type": "Marina", "note": "", "avertissement": "Repère seulement"}
    row.update(kw)
    return row


def prov(**kw):
    row = {"fiche": "1.01", "spot": "Little Bay", "source": "GeoNames", "url_source": "https://x"}
    row.update(kw)
    return row


def zone(**kw):
    row = {"fiche": "1.01", "spot": "Little Bay", "pays": "MS", "region": "", "archipel": "", "ile": "Montserrat"}
    row.update(kw)
    return row


class BuildRecords(unittest.TestCase):
    def test_nominal(self):
        zones, [r] = m.build_records([point()], [prov()], [zone()])
        self.assertEqual(r["ext_key"], "caraibes-gps/1.01/Little Bay")
        self.assertEqual((r["type"], r["coord_status"], r["source"]), ("port_marina", "ok", "GeoNames"))
        self.assertEqual((r["lat"], r["lon"]), (16.80183, -62.20367))
        self.assertEqual(r["zone_key"], "MS/ile:Montserrat")
        self.assertEqual([z["niveau"] for z in zones], ["pays", "ile"])

    def test_hierarchie_sans_ile(self):
        # Cas Méditerranée / continent : pays › région, sans île
        zones, [r] = m.build_records([point()], [prov()], [zone(pays="US", region="Floride", ile="")])
        self.assertEqual(r["zone_key"], "US/region:Floride")
        self.assertEqual(zones[1]["parent"], "US")

    def test_zones_partagees(self):
        rows = [point(), point(spot="Carr’s Bay")]
        zones, _ = m.build_records(rows, [], [zone(), zone(spot="Carr’s Bay")])
        self.assertEqual(len(zones), 2)

    def test_source_facultative(self):
        _, [r] = m.build_records([point()], [], [zone()])
        self.assertIsNone(r["source"])

    def test_point_nc_sans_geom(self):
        _, [r] = m.build_records([point(latitude_wgs84="", longitude_wgs84="")], [prov()], [zone()])
        self.assertEqual((r["lat"], r["lon"], r["coord_status"]), (None, None, "nc"))

    def test_rejets(self):
        cas = [
            ([point(latitude_wgs84="")], [zone()]),          # une seule coordonnée
            ([point(longitude_wgs84="62.2")], [zone()]),     # signe de longitude oublié
            ([point(type="Bouée")], [zone()]),               # type inconnu
            ([point()], [zone(spot="Autre")]),               # zone manquante
            ([point()], [zone(pays="XX")]),                  # pays inconnu
            ([point(), point()], [zone()]),                  # doublon
        ]
        for rows, zones in cas:
            with self.subTest(rows=rows[0], zones=zones[0]):
                with self.assertRaises(ValueError):
                    m.build_records(rows, [prov()], zones)

    def test_hash_stable_et_sensible(self):
        h = lambda **kw: m.build_records([point()], [prov()], [zone(**kw)])[1][0]["source_hash"]
        self.assertEqual(h(), h())
        self.assertNotEqual(h(), h(ile="Autre île"))


def georef(**kw):
    row = {"guide": "g.md", "section": "Mayreau", "escale": "Saline Bay, ouest", "pays": "VC",
           "archipel": "Grenadines", "ile": "Mayreau", "statut": "auto", "osm_nom": "Saline Bay",
           "osm_nature": "natural=bay", "osm_id": "w1", "lat": "12.635", "lon": "-61.39", "autres_candidats": ""}
    row.update(kw)
    return row


class Georef(unittest.TestCase):
    def test_auto(self):
        zones, [r] = m.build_georef_records([georef()])
        self.assertEqual((r["type"], r["coord_status"], r["source"]), ("mouillage", "ok", "OpenStreetMap w1"))
        self.assertEqual(r["zone_key"], "VC/archipel:Grenadines/ile:Mayreau")

    def test_a_verifier_et_sans_match(self):
        _, [a, n] = m.build_georef_records([
            georef(escale="Grand-Bourg : bassin plaisance / port de pêche et de navettes", statut="a_verifier", osm_nature="place=town", osm_nom="Grand-Bourg"),
            georef(escale="Tyrell Bay Marina & Boatyard", statut="sans_match", osm_nature="", osm_id="", lat="", lon="")])
        self.assertEqual((a["coord_status"], a["type"]), ("approx", "port_marina"))
        self.assertIn("Grand-Bourg", a["note"])
        self.assertEqual((n["coord_status"], n["lat"], n["source"], n["type"]), ("nc", None, None, "port_marina"))

    def test_types(self):
        self.assertEqual(m.georef_type("West Cay, Big Cay", "natural=coastline"), "poi")
        self.assertEqual(m.georef_type("Pointe du Fer à Cheval, Port-Louis", "natural=cape"), "poi")
        self.assertEqual(m.georef_type("Port Elizabeth / Admiralty Bay, mouillage principal", "place=town"), "mouillage")
        self.assertEqual(m.georef_type("Port Louis Marina, St George’s", "leisure=marina"), "port_marina")

    def test_rejets(self):
        for row in (georef(statut="peut-etre"), georef(lat=""), georef(pays="XX")):
            with self.subTest(row=row):
                with self.assertRaises(ValueError):
                    m.build_georef_records([row])


class VraisFichiers(unittest.TestCase):
    def test_csv_complet(self):
        zones, recs = m.load()
        self.assertEqual(len(recs), 649 + len(m.read_csv(m.CSV_GEOREF)))
        self.assertEqual(len({r["ext_key"] for r in recs}), len(recs))
        cles = {z["ext_key"] for z in zones}
        self.assertTrue(all(r["zone_key"] in cles for r in recs))
        # Saint-Martin : deux pays sur la même île
        par_nom = {r["nom"]: r["zone_key"] for r in recs}
        self.assertEqual(par_nom["Marina Royale"], "MF/ile:Saint-Martin")
        self.assertEqual(par_nom["Simpson Bay Marina"], "SX/ile:Sint Maarten")


@unittest.skipUnless(os.environ.get("TEST_DATABASE_URL"), "TEST_DATABASE_URL non défini")
class Integration(unittest.TestCase):
    def test_import_deux_fois(self):
        import psycopg
        zones, recs = m.load()
        with psycopg.connect(os.environ["TEST_DATABASE_URL"]) as conn:
            m.import_records(conn, zones, recs)
            second = m.import_records(conn, zones, recs)
            self.assertEqual(second, {"inserted": 0, "updated": 0, "unchanged": len(recs)})
            n_place, n_zone, n_geom = conn.execute(
                "SELECT (SELECT count(*) FROM place), (SELECT count(*) FROM zone),"
                " (SELECT count(*) FROM place WHERE geom IS NOT NULL)").fetchone()
            n_avec_geom = sum(r["coord_status"] != "nc" for r in recs)
            self.assertEqual((n_place, n_zone, n_geom), (len(recs), len(zones), n_avec_geom))
            # longitude bien en X : Little Bay (Montserrat) est à l'ouest de Greenwich
            x, = conn.execute("SELECT ST_X(geom) FROM place WHERE ext_key = %s",
                              ("caraibes-gps/3.33/Little Bay, port",)).fetchone()
            self.assertAlmostEqual(x, -62.20367, places=5)


if __name__ == "__main__":
    unittest.main()
