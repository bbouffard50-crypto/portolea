"""python3 -m unittest etl.tests.test_escales_osm"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import escales_osm as eo  # noqa: E402


def el(id_, lat, lon, **tags):
    return {"type": "node", "id": id_, "lat": lat, "lon": lon, "tags": tags}


def lieu(cle, nom, lat, lon, type_="mouillage", sous_type=None, zone="VG/ile:Tortola"):
    return {"ext_key": cle, "nom": nom, "lat": lat, "lon": lon, "type": type_, "sous_type": sous_type, "zone_key": zone}


class Classement(unittest.TestCase):
    def test_classer(self):
        self.assertEqual(eo.classer({"seamark:type": "anchorage"}), ("mouillage", "seamark:type=anchorage"))
        self.assertEqual(eo.classer({"leisure": "marina", "name": "x"}), ("port_marina", "leisure=marina"))
        self.assertEqual(eo.classer({"leisure": "marina", "name": "South Mooring area"}), ("mouillage", "leisure=marina (bouées)"))
        self.assertEqual(eo.classer({"seamark:type": "harbour", "seamark:harbour:category": "marina"}), ("port_marina", "seamark:harbour:category=marina"))
        self.assertEqual(eo.classer({"harbour": "fishing"}), ("port_marina", "harbour=fishing"))
        self.assertEqual(eo.classer({"seamark:type": "mooring"}), (None, None))
        self.assertEqual(eo.classer({"leisure": "marina", "name": "Ashton Marina (Abandoned)"}), (None, None))
        self.assertEqual(eo.classer({"leisure": "marina", "disused": "yes"}), (None, None))

    def test_nom(self):
        self.assertEqual(eo.nom_de({"seamark:name": " Great  Harbour "}), "Great Harbour")
        self.assertEqual(eo.nom_de({"name": "Cane Garden Bay", "seamark:name": "x"}), "Cane Garden Bay")
        self.assertEqual(eo.nom_de({"seamark:type": "anchorage"}), "")

    def test_point_centre_des_voies(self):
        self.assertEqual(eo.point({"type": "way", "id": 1, "center": {"lat": 18.4, "lon": -64.6}}), (18.4, -64.6))
        self.assertEqual(eo.point({"type": "way", "id": 1}), (None, None))


class Tri(unittest.TestCase):
    LIEUX = [lieu("caraibes-gps/2.47/Cane Garden Bay", "Cane Garden Bay", 18.4275, -64.6611, "poi", "Repère de baie / plan d’eau"),
             lieu("caraibes-gps/2.48/Sandy Cay", "Sandy Cay", 18.4420, -64.7030, "poi", "Repère d’île / îlot"),
             lieu("caraibes-gps/2.49/Road Harbour", "Road Harbour", 18.4200, -64.6150, "port_marina", "Port / quai"),
             lieu("caraibes-gps/2.50/Pointe Loin", "Pointe Loin", 18.4500, -64.7030, "poi", "Repère géographique")]  # à 1,2 km du n2 : un point exige 600 m

    def test_tri(self):
        elements = [el(1, 18.4278, -64.6613, **{"seamark:type": "anchorage", "name": "Cane Garden Bay anchorage"}),  # 40 m : doublon
                    el(2, 18.4390, -64.7000, **{"seamark:type": "anchorage"}),  # sans nom, à 450 m de Sandy Cay : requalifie l'île
                    el(3, 18.4100, -64.6300, **{"leisure": "marina", "name": "Nanny Cay Marina"}),  # nouveau port
                    el(4, 18.4102, -64.6302, **{"harbour": "yes", "name": "Nanny Cay  Marina"}),  # doublon du précédent (OSM)
                    el(5, 18.4150, -64.6200, **{"name": "Road Harbour", "harbour": "yes"}),  # même nom à 700 m : doublon
                    el(6, 18.9000, -64.3000, **{"seamark:type": "anchorage", "name": "Loin"}),  # 50 km : hors zone
                    el(7, 18.4300, -64.6500, **{"seamark:type": "mooring"}),  # hors classe
                    el(9, 18.4000, -64.6000, **{"harbour": "yes", "name": "Harbour"}),  # nom générique : comme sans nom
                    {"type": "way", "id": 8, "center": {"lat": 18.4350, "lon": -64.6400}, "tags": {"seamark:type": "anchorage", "name": "Brewers Bay"}}]
        escales, recl, comptes = eo.trier(elements, self.LIEUX)
        self.assertEqual([(e["osm_id"], e["nom"], e["type"], e["zone_key"]) for e in escales],
                         [("n3", "Nanny Cay Marina", "port_marina", "VG/ile:Tortola"), ("w8", "Brewers Bay", "mouillage", "VG/ile:Tortola")])
        self.assertEqual(escales[0]["pays"], "VG")
        self.assertEqual(recl, [{"fiche": "2.48", "spot": "Sandy Cay", "osm_id": "n2", "distance_m": "460", "lat": "18.439000", "lon": "-64.700000"}])
        self.assertEqual(comptes, {"elements": 9, "hors_classe": 1, "reperes": 1, "sans_nom": 1, "doublons": 3, "hors_zone": 1})

    def test_relance_sans_l_import_precedent(self):
        deja = lieu("osm/n3", "Nanny Cay Marina", 18.4100, -64.6300, "port_marina", "leisure=marina")
        requalifie = {**self.LIEUX[1], "type": "mouillage"}  # Sandy Cay déjà passé en mouillage par la relance précédente
        elements = [el(3, 18.4100, -64.6300, **{"leisure": "marina", "name": "Nanny Cay Marina"}), el(2, 18.4390, -64.7000, **{"seamark:type": "anchorage"})]
        escales, recl, comptes = eo.trier(elements, [self.LIEUX[0], requalifie, self.LIEUX[2], deja])
        self.assertEqual([e["osm_id"] for e in escales], ["n3"])
        self.assertEqual([r["spot"] for r in recl], ["Sandy Cay"])

    def test_sans_lieu_connu(self):
        escales, recl, comptes = eo.trier([el(1, 18.4, -64.6, **{"seamark:type": "anchorage", "name": "X"})], [])
        self.assertEqual((escales, recl, comptes["hors_zone"]), ([], [], 1))


if __name__ == "__main__":
    unittest.main()
