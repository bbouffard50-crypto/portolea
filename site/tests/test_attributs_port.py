"""python3 -m unittest discover -s site/tests

Attributs d'un port (D052, site/attributs_port.py) : guides, OpenStreetMap, tables de l'itinéraire, fondateur, pont vers le bandeau.
"""
import csv
import sys
import tempfile
import unittest
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent))
import attributs_port as ap  # noqa: E402
import evaluation  # noqa: E402
import referentiel  # noqa: E402
import services_port  # noqa: E402

PASSAGE = {"titre": "Port X, marina", "contexte": "", "colonnes": [
    ("Amarrage", "Environ **400 places**, tirant d’eau jusqu’à **3,5 m**. Capitainerie VHF 09. Carburant au ponton, douches payantes, pas de laverie."),
    ("Services", "Supermarché et boulangerie à 300 m, mécanique et shipchandler sur place. Trou à cyclone reconnu.")]}
OSM = [{"tags": {"leisure": "marina", "power_supply": "yes", "internet_access": "wlan", "internet_access:fee": "no", "sanitary_dump_station": "yes",
                 "vhf": "16", "seamark:harbour:category": "marina"}},
       {"tags": {"amenity": "fuel", "fuel:diesel": "yes"}}, {"tags": {"leisure": "slipway"}},
       {"tags": {"seamark:small_craft_facility:category": "boat_hoist;chandler"}}]
CLEARANCE = [{"lieu": "p1", "cle": "x"}]
AVITAILLEMENT = [{"lieu": "p1", "type": "supermarche", "fiabilite": "pratique"}, {"lieu": "p1", "type": "eau", "fiabilite": "officiel"},
                 {"lieu": "p1", "type": "laverie", "fiabilite": "non_verifie"}, {"lieu": "p2", "type": "rien", "fiabilite": "pratique"}]


class Sources(unittest.TestCase):
    def test_guide(self):
        o = ap.selon_guide(PASSAGE, "Port X")
        self.assertEqual((o["places"], o["tirant_poste"], o["vhf"]), ("400", "3.5", "09"))
        self.assertEqual((o["svc_gazole"], o["svc_douches"], o["svc_douches_tarif"], o["svc_laverie"]), ("sur_place", "sur_place", "payant", "absent"))
        self.assertEqual((o["svc_supermarche"], o["svc_mecanique"], o["svc_shipchandler"], o["abri_cyclonique"]), ("sur_place", "sur_place", "sur_place", "oui"))
        self.assertEqual(ap.selon_guide(None), {})

    def test_osm(self):
        o = ap.selon_osm(OSM)
        self.assertEqual((o["svc_electricite_quai"], o["svc_wifi"], o["svc_wifi_tarif"], o["svc_eaux_noires"]), ("sur_place", "sur_place", "gratuit", "sur_place"))
        self.assertEqual((o["vhf"], o["nature"], o["svc_gazole"]), ("16", "marina", "sur_place"))
        self.assertEqual((o["svc_cale"], o["svc_travel_lift"], o["svc_shipchandler"]), ("sur_place", "sur_place", "sur_place"))

    def test_tables(self):
        self.assertEqual(ap.selon_tables("p1", CLEARANCE, AVITAILLEMENT), {"clearance": "oui", "svc_supermarche": "sur_place", "svc_eau_quai": "sur_place"})
        self.assertEqual(ap.selon_tables("p2", CLEARANCE, AVITAILLEMENT), {"svc_supermarche": "absent", "svc_boulangerie": "absent", "svc_marche": "absent"})

    def test_automatique(self):
        """Le guide d'abord, OSM complète sans contredire, le site officiel prime sur eux, les tables ajoutent, le sous-type nomme la nature."""
        lieu = {"ext_key": "p1", "sous_type": "Port / quai"}
        o = ap.automatique(lieu, PASSAGE, "", officiel={"douches": "non", "eau_tarif": "gratuit"}, elements=OSM, clearance_=CLEARANCE,
                           avitaillement_=AVITAILLEMENT, nom="Port X")
        self.assertEqual((o["vhf"], o["nature"], o["svc_douches"], o["svc_eau_quai"], o["svc_eau_quai_tarif"]), ("09", "marina", "absent", "sur_place", "gratuit"))
        self.assertEqual((o["clearance"], o["svc_wifi"], o["places"]), ("oui", "sur_place", "400"))
        self.assertTrue(set(o) <= ap.CLES)
        o = ap.automatique(lieu, None, "", elements=[], clearance_=[], avitaillement_=[])
        self.assertEqual(o, {"nature": "plaisance_public"})


class Fondateur(unittest.TestCase):
    def test_attributs(self):
        auto = {"nature": "marina", "svc_eau_quai": "sur_place", "svc_douches": "sur_place", "vhf": "09", "pont": "Ouvert 8 h selon Navily"}
        fondateur = {"p1": {"nature": "-", "svc_wifi": "sur_place", "svc_wifi_tarif": "compris", "accueil": "bon", "relu": "oui", "inconnu": "x"}}
        a = ap.attributs("p1", None, auto=auto, fondateur=fondateur)
        self.assertNotIn("nature", a)
        self.assertEqual((a["svc_wifi"], a["accueil"], a["_lieu"], a["pont"]), ("sur_place", "bon", "p1", "Ouvert 8 h"))
        self.assertEqual((a["_fondateur"], a["_auto"]), ({"svc_wifi", "svc_wifi_tarif", "accueil"}, {"svc_eau_quai", "svc_douches", "vhf", "pont"}))
        self.assertNotIn("inconnu", a)
        self.assertEqual(evaluation.critere(a, "services_ponton", "port")[0], "partiels")

    def test_pont_vers_le_bandeau(self):
        """Les cinq services du bandeau (D013) se lisent dans le CSV au référentiel : sur_place → oui, compris → gratuit."""
        a = {"svc_eau_quai": "sur_place", "svc_eau_quai_tarif": "compris", "svc_gazole": "absent", "svc_douches": "sur_place"}
        self.assertEqual(ap.services_legacy(a), {"essence": ("", ""), "gazole": ("non", ""), "eau": ("oui", "gratuit"), "douches": ("oui", ""), "toilettes": ("", "")})
        with tempfile.TemporaryDirectory() as tmp:
            chemin = Path(tmp) / "attributs-ports.csv"
            with chemin.open("w", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, ["lieu", "nom", "zone", "svc_eau_quai_auto", "svc_eau_quai", "svc_toilettes", "svc_toilettes_tarif", "accueil"])
                w.writeheader()
                w.writerow({"lieu": "p1", "nom": "Port X", "svc_eau_quai_auto": "sur_place", "svc_eau_quai": "absent", "svc_toilettes": "sur_place",
                            "svc_toilettes_tarif": "payant", "accueil": "bon"})
                w.writerow({"lieu": "p2", "nom": "Port Y", "svc_eau_quai_auto": "sur_place"})
            self.assertEqual(services_port.corrections(chemin), {"p1": {"eau": "non", "toilettes": "oui", "toilettes_tarif": "payant"}})
            self.assertEqual(ap.corrections(chemin)["p1"], {"svc_eau_quai": "absent", "svc_toilettes": "sur_place", "svc_toilettes_tarif": "payant", "accueil": "bon"})
        self.assertEqual(services_port.CORRECTIONS.name, "attributs-ports.csv")

    def test_champs_du_csv(self):
        """Toutes les colonnes du fondateur sont des champs du référentiel port ; les tarifs n'existent qu'au ponton."""
        self.assertIn("svc_eau_quai_tarif", ap.CLES)
        self.assertNotIn("svc_supermarche_tarif", ap.CLES)
        self.assertEqual(ap.PERMIS["svc_wifi_tarif"], tuple(v for v, _ in referentiel.TARIF_PONTON))
        self.assertEqual(ap.PERMIS["places"], None)
        self.assertFalse(ap.CORRECTIONS.parent.joinpath("services-ports.csv").exists(), "fondu dans attributs-ports.csv (D052)")


if __name__ == "__main__":
    unittest.main()
