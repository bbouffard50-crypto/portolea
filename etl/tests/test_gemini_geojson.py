"""Conversion des GeoJSON Gemini du fondateur (D114)."""
import json
import tempfile
import unittest
from pathlib import Path

import gemini_geojson as g


def feature(id_, lon, lat, island, type_="anchorage", **props):
    p = {"basin": "x", "sub_basin": "y", "island": island, "name": f"Long — {id_}", "local_name": f"{id_} (île)", "type": type_,
         "depth_range_m": {"min": 3.0, "max": 8.0}, "bottom_types": ["sand", "weed"], "holding_quality": "good", "anchoring_method": "anchor_only",
         "wind_protection": {"N": "protected", "NE": "protected", "E": "tolerable", "SE": "exposed", "S": "exposed", "SW": "exposed", "W": "tolerable", "NW": "protected"},
         "swell_protection": {"N": "protected", "NE": "protected", "E": "protected", "SE": "exposed", "S": "dangerous", "SW": "exposed", "W": "protected", "NW": "protected"},
         "capacity_estimate": 8, "crowding_profile": "high_season", "dinghy_landing": {"possible": True, "type": "sandy_beach"},
         "services": {"water": "none", "fuel": "confirmed", "electricity": "none", "groceries": "seasonal", "taverna": "confirmed", "repair": "unreliable"},
         "hazards": ["texte"], "coordinate_precision": "verified_area", "confidence_score": 0.8}
    p.update(props)
    return {"type": "Feature", "id": id_, "geometry": {"type": "Point", "coordinates": [lon, lat]}, "properties": p}


class Conversion(unittest.TestCase):
    def test_pays_type_zone_et_faits_d_un_mouillage(self):
        b = g.bassin.charger("atlantique")
        [(zone, place)] = g.convertir([feature("fr-bzh-x", -3.0, 47.3, "Île de Groix")], b)
        self.assertEqual((zone, place["nom"], place["type"], place["ile"], place["region"], place["coord_status"]),
                         ({"nom": "Bretagne", "pays": "FR"}, "fr-bzh-x", "mouillage", "Île de Groix", "Bretagne", "ok"))
        self.assertEqual((place["abri_de"], place["houle_de"]), (["N", "NE", "NO"], ["SE", "S", "SO"]))
        self.assertEqual((place["profondeur"], place["fond"], place["capacite"], place["affluence"], place["amarrage"], place["debarque_mouille"]),
                         ("3–8", ["herbier", "sable"], "moyenne", "plein", ["ancre"], "oui"))
        self.assertEqual((place["svc_eau_bidons"], place["svc_gazole"], place["svc_supermarche"], place["svc_restaurant"]),
                         ("absent", "sur_place", "sur_place", "sur_place"))
        self.assertNotIn("svc_mecanique", place)  # « unreliable » : rien
        self.assertNotIn("hazards", place)  # les textes ne sont pas repris

    def test_port_places_nature_et_prefixe_uk(self):
        b = g.bassin.charger("atlantique")
        [(zone, place)] = g.convertir([feature("uk-sol-x", -1.4, 50.8, "Hampshire", "town_quay", capacity_estimate=120)], b)
        self.assertEqual((zone["pays"], place["type"], place["nature"], place["places"], place["svc_eau_quai"], place["svc_electricite_quai"]),
                         ("GB", "port_marina", "quai", "120", "absent", "absent"))
        self.assertNotIn("profondeur", place)

    def test_un_pays_sur_deux_bassins_la_position_tranche(self):
        vigo, almerimar = feature("es-gal-x", -8.7, 42.2, "Galice"), feature("es-and-x", -2.8, 36.7, "Andalousie")
        self.assertEqual([z["nom"] for z, _ in g.convertir([vigo, almerimar], g.bassin.charger("atlantique"))], ["Galice"])
        self.assertEqual([z["nom"] for z, _ in g.convertir([vigo, almerimar], g.bassin.charger("mediterranee"))], ["Espagne méditerranéenne"])

    def test_le_bassin_nomme_par_le_lieu_l_emporte(self):
        # La Rochelle (46,15° N) tombe dans le cadre de la Méditerranée : le fichier de recherche nomme son bassin
        la_rochelle = feature("fr-lr-x", -1.17, 46.15, "Charente-Maritime", basin="atlantique")
        self.assertEqual(len(g.convertir([la_rochelle], g.bassin.charger("atlantique"))), 1)
        self.assertEqual(g.convertir([la_rochelle], g.bassin.charger("mediterranee")), [])

    def test_ile_inconnue_refusee(self):
        with self.assertRaises(ValueError):
            g.convertir([feature("fr-bzh-x", -3.0, 47.3, "Atlantide")], g.bassin.charger("atlantique"))

    def test_doublons(self):
        z = {"nom": "Açores", "pays": "PT"}
        horta = {"nom": "Horta", "type": "port_marina", "lat": 38.5300, "lon": -28.6260}
        horta2 = {"nom": "HORTA", "type": "port_marina", "lat": 38.5340, "lon": -28.6300}  # 600 m, même nom : doublon
        autre = {"nom": "Porto Pim", "type": "mouillage", "lat": 38.5280, "lon": -28.6300}  # autre type : gardé
        voisin = {"nom": "Cais", "type": "port_marina", "lat": 38.5305, "lon": -28.6265}  # 70 m, autre nom : doublon
        loin = {"nom": "Marina", "type": "port_marina", "lat": 38.5340, "lon": -28.6300}  # 600 m, autre nom : gardé
        gardes, ecartes = g.dedoublonner([(z, horta), (z, horta2), (z, autre), (z, voisin), (z, loin)])
        self.assertEqual([p["nom"] for _, p in gardes], ["Horta", "Porto Pim", "Marina"])
        self.assertEqual(ecartes, [("Horta", "HORTA"), ("Horta", "Cais")])

    def test_fichier_tronque_lu_jusqu_au_dernier_lieu_complet(self):
        fc = {"type": "FeatureCollection", "features": [feature("a-x", 1, 1, "Sal"), feature("b-x", 2, 2, "Sal")]}
        texte = json.dumps(fc, indent=1)
        tronque = texte[:texte.rfind('"coordinate_precision"')]  # coupé au milieu du second lieu
        with tempfile.TemporaryDirectory() as tmp:
            chemin = Path(tmp) / "t.json"
            chemin.write_text(tronque, encoding="utf-8")
            features, est_tronque = g.lire(chemin)
            self.assertEqual(([f["id"] for f in features], est_tronque), (["a-x"], True))
            chemin.write_text(texte, encoding="utf-8")
            self.assertEqual(g.lire(chemin)[1], False)


if __name__ == "__main__":
    unittest.main()
