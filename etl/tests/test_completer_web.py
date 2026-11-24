"""python3 -m unittest discover -s etl/tests

Faits tirés des sources ouvertes (D024) : lecture des réponses OpenStreetMap, Wikidata et EMODnet, sans réseau,
et complétude des fiches de mouillage.
"""
import sys
import unittest
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path[:0] = [str(ICI.parent), str(ICI.parent.parent / "site")]
import completer_web as cw  # noqa: E402
import completude_mouillages as cm  # noqa: E402

LAT, LON = 14.5020, -61.0890


def noeud(ident, tags, dlat=0.0, dlon=0.0):
    return {"type": "node", "id": ident, "lat": LAT + dlat, "lon": LON + dlon, "tags": tags}


class OpenStreetMap(unittest.TestCase):
    def test_bouees_zone_et_fond_completent_les_guides(self):
        reponse = {"elements": [
            noeud(1, {"seamark:type": "mooring", "seamark:mooring:category": "buoy"}),
            noeud(2, {"seamark:type": "mooring", "seamark:mooring:category": "buoy"}, 0.002),
            noeud(3, {"seamark:type": "anchorage", "seamark:anchorage:category": "small_craft"}),
            noeud(4, {"seamark:type": "seabed_area", "seamark:seabed_area:surface": "sand;weed"}),
            noeud(5, {"seamark:type": "restricted_area", "seamark:restricted_area:restriction": "no_anchoring"}),
            noeud(6, {"seamark:type": "mooring"}, 0.02),  # 2 km : hors du mouillage
        ]}
        faits = dict(cw.faits_osm({}, LAT, LON, reponse, auto={}))
        self.assertEqual(faits["amarrage"], "bouee?")
        self.assertEqual(faits["fond"], "sable;herbier")
        self.assertEqual(faits["reglemente"], "oui")
        services = [v for c, v in cw.faits_osm({}, LAT, LON, reponse, auto={}) if c == "services"]
        self.assertIn("2 bouées de mouillage cartographiées, gestionnaire et tarif à confirmer", services)
        self.assertIn("Zone de mouillage cartographiée sur OpenSeaMap (small_craft)", services)
        # Les guides ont déjà parlé : le web ne contredit pas.
        faits = dict(cw.faits_osm({}, LAT, LON, reponse, auto={"amarrage": "ancre", "fond": "vase", "reglemente": "non"}))
        self.assertNotIn("amarrage", faits)
        self.assertNotIn("fond", faits)
        self.assertNotIn("reglemente", faits)

    def test_commerces_et_services_avec_leurs_noms(self):
        reponse = {"elements": [
            noeud(1, {"amenity": "restaurant", "name": "Bidjoul"}), noeud(2, {"amenity": "restaurant"}),
            noeud(3, {"shop": "convenience", "name": "La Providence"}), noeud(4, {"amenity": "fuel", "name": "Total"}),
            noeud(5, {"amenity": "drinking_water"}), noeud(6, {"tourism": "viewpoint", "name": "Morne Champagne"}),
            {"type": "way", "id": 7, "center": {"lat": LAT, "lon": LON}, "tags": {"natural": "beach", "name": "Grande Anse"}},
        ]}
        faits = cw.faits_osm({}, LAT, LON, reponse, auto={})
        self.assertIn(("terre", "Restaurants et snacks (2) : Bidjoul"), faits)
        self.assertIn(("terre", "Supérette, épicerie ou marché : La Providence"), faits)
        self.assertIn(("terre", "Plage : Grande Anse"), faits)
        self.assertIn(("services", "Station-service à terre, pas de pompe à flot connue : Total"), faits)
        self.assertIn(("services", "Eau potable à terre (point d’eau cartographié)"), faits)
        self.assertIn(("voir", "Point de vue : Morne Champagne"), faits)
        self.assertEqual(cw.faits_osm({}, LAT, LON, None, {}), [])
        self.assertIn(("plage", "?"), faits)  # D025 : plage cartographiée, débarquement à confirmer
        faits = cw.faits_osm({}, LAT, LON, {"elements": [noeud(1, {"amenity": "dive_centre"}), noeud(2, {"historic": "fort"})]}, auto={})
        self.assertIn(("activites", "plongee;visite"), faits)
        self.assertNotIn(("activites", "plongee;visite"), cw.faits_osm({}, LAT, LON, {"elements": [noeud(1, {"amenity": "dive_centre"})]}, auto={"activites": "peche"}))


class WikidataEtEmodnet(unittest.TestCase):
    def test_lieux_a_voir_avec_article(self):
        def b(nom, genre, dist):
            return {"itemLabel": {"value": nom}, "typeLabel": {"value": genre}, "dist": {"value": str(dist)}}
        reponse = {"results": {"bindings": [b("Grande Anse d'Arlet", "anse", 0.17), b("avenue Robert-Deloy", "avenue", 0.53),
                                            b("Q27729540", "pointe", 0.94), b("église Saint-Henri", "église", 1.56),
                                            b("Les Anses-d'Arlet", "commune française", 1.53), b("Cap Salomon", "aire protégée", 1.24),
                                            b("Cap Salomon", "pointe", 1.37)]}}
        self.assertEqual(cw.faits_wikidata(reponse), [("voir", "Grande Anse d'Arlet (anse, 0,2 km)"), ("voir", "église Saint-Henri (église, 1,6 km)"),
                                                      ("voir", "Cap Salomon (aire protégée, 1,2 km)")])
        self.assertEqual(cw.faits_wikidata(None), [])

    def test_profondeur_seulement_si_elle_est_de_mouillage(self):
        self.assertEqual(cw.fait_emodnet({"min": -30.35, "max": -10.08}, {}), [("profondeur", "10–30")])
        self.assertEqual(cw.fait_emodnet({"min": -30.35, "max": -10.08}, {"profondeur": "4–10"}), [])  # les guides priment
        self.assertEqual(cw.fait_emodnet({"min": -80, "max": -40}, {}), [])  # trop profond : pas un mouillage
        self.assertEqual(cw.fait_emodnet({"min": -3, "max": 2}, {}), [])  # à terre
        self.assertEqual(cw.fait_emodnet({"message": "erreur"}, {}), [])


class Completude(unittest.TestCase):
    def test_resume(self):
        rows = [{"zone": "Martinique · Sud", "redigee": "", "relu": "", **{c: "oui" for c in cm.RUBRIQUES}},
                {"zone": "Martinique · Nord", "redigee": "oui", "relu": "oui", **{c: "" for c in cm.RUBRIQUES}}]
        texte = cm.resume(rows)
        self.assertIn("2 mouillages, 1 fiches rédigées, 1 relues.", texte)
        self.assertIn("amarrage          1/2   50 %", texte)
        self.assertIn("Martinique 1/2", texte)


if __name__ == "__main__":
    unittest.main()
