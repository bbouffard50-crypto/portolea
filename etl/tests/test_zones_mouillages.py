"""python3 -m unittest discover -s etl/tests

D026 : nature du repère, zone de mouillage (un ou plusieurs polygones) et ponton d'annexe (etl/corrections.py), import d'un
GeoJSON ou d'un KML Google Earth (etl/zones_mouillages.py), géométrie affichée par la fiche (site/geometrie.py).
"""
import sys
import tempfile
import unittest
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path[:0] = [str(ICI.parent), str(ICI.parent.parent / "site")]
import corrections as c  # noqa: E402
import geometrie  # noqa: E402
import import_points_gps as imp  # noqa: E402
import zones_mouillages as zm  # noqa: E402

CARRE = [[-61.0, 14.5], [-61.0, 14.51], [-60.99, 14.51], [-60.99, 14.5]]
CARRE2 = [[-60.98, 14.5], [-60.98, 14.51], [-60.97, 14.51], [-60.97, 14.5]]  # même aire, 2 km plus à l'est


def entree(**champs):
    return {"nom": "Anse Test", "sous_type": "Point de mouillage publié", "zone_key": "MQ", "lat": 14.5, "lon": -61.0,
            "coord_status": "approx", "statut_publication": "publie", **champs}


class ModeleD026(unittest.TestCase):
    ZONES = {"MQ": {"ext_key": "MQ", "niveau": "pays", "pays": "MQ", "nom": "Martinique"}}

    def test_zone_recentre_le_point_sauf_pour_un_repere(self):
        v = c.verifier_lieu(entree(zone=CARRE + CARRE[:1]), None, self.ZONES)  # un seul anneau, fermé : accepté, rangé dans une liste
        self.assertEqual(v["zone"], [CARRE])
        self.assertEqual((v["lat"], v["lon"], v["coord_status"]), (14.505, -60.995, "ok"))
        v = c.verifier_lieu(entree(zone=CARRE, nature_repere="repere"), None, self.ZONES)
        self.assertEqual((v["lat"], v["lon"], v["coord_status"], v["nature_repere"]), (14.5, -61.0, "approx", "repere"))
        self.assertIsNone(c.verifier_lieu(entree(), None, self.ZONES)["zone"])
        v = c.verifier_lieu(entree(zone=[CARRE, CARRE2]), None, self.ZONES)  # deux polygones : le point au milieu des deux
        self.assertEqual((v["zone"], v["lat"], v["lon"]), ([CARRE, CARRE2], 14.505, -60.985))
        for mauvaise in ([[-61.0, 14.5], [-61.0, 14.51]], [[-61.0, 99]], "polygone", [[1, 2, 3]], [CARRE, [[-61.0, 14.5]]]):
            with self.assertRaises(ValueError):
                c.verifier_lieu(entree(zone=mauvaise), None, self.ZONES)
        with self.assertRaises(ValueError):
            c.verifier_lieu(entree(nature_repere="bourg"), None, self.ZONES)

    def test_reperes(self):
        """Autant de repères que voulu, chacun nommé ; le genre se lit dans le nom ; l'ancien « ponton » en donne un."""
        r = c.verifier_lieu(entree(reperes=[{"nom": "Ponton du bourg", "lon": -61.0359, "lat": 14.5405},
                                            {"nom": "Épave du Nahoon", "lon": -61.03, "lat": 14.54}]), None, self.ZONES)["reperes"]
        self.assertEqual([(x["genre"], x["lon"]) for x in r], [("ponton", -61.0359), ("epave", -61.03)])
        self.assertIsNone(c.verifier_lieu(entree(), None, self.ZONES)["reperes"])
        self.assertEqual(c.verifier_lieu(entree(ponton=[-61.0359, 14.5405]), None, self.ZONES)["reperes"],
                         [{"nom": "Ponton d’annexe", "genre": "ponton", "lon": -61.0359, "lat": 14.5405}])
        for mauvais in ([{"nom": "x", "lon": -61.0}], [{"nom": "x", "lon": -61.0, "lat": 99}], [{"genre": "golf", "lon": -61.0, "lat": 14.5}], "Ponton"):
            with self.assertRaises(ValueError):
                c.verifier_lieu(entree(reperes=mauvais), None, self.ZONES)

    def test_centroide(self):
        self.assertEqual(c.centroide([CARRE]), (14.505, -60.995))
        self.assertEqual(c.centroide([[[0, 0], [1, 0], [2, 0]]]), (0.0, 1.0))  # dégénéré : moyenne des sommets


class Geometrie(unittest.TestCase):
    def test_feature_zone_approx_ou_rien(self):
        f = geometrie.feature({"zone": [CARRE], "lat": 14.505, "lon": -60.995})
        self.assertEqual((f["properties"]["genre"], f["geometry"]["type"], f["geometry"]["coordinates"][0][-1]), ("zone", "Polygon", CARRE[0]))
        self.assertEqual(geometrie.emprise(f), (-61.0, 14.5, -60.99, 14.51))
        f = geometrie.feature({"zone": [CARRE, CARRE2], "lat": 14.505, "lon": -60.985})
        self.assertEqual((f["geometry"]["type"], len(geometrie.anneaux(f))), ("MultiPolygon", 2))
        self.assertEqual(geometrie.emprise(f), (-61.0, 14.5, -60.97, 14.51))
        f = geometrie.feature({"nature_repere": "repere", "lat": 14.5, "lon": -61.0})
        self.assertEqual(f["properties"]["genre"], "approx")
        o, s, e, n = geometrie.emprise(f)
        self.assertAlmostEqual((n - s) * 111320 / 2, geometrie.RAYON_APPROX, delta=2)
        self.assertIsNone(geometrie.feature({"lat": 14.5, "lon": -61.0}))
        self.assertIn("secteur de mouillage non délimité", geometrie.note_position({"nature_repere": "repere"}))
        self.assertIn("Centre de la zone", geometrie.note_position({"zone": [CARRE]}))


class ImportGeoJSON(unittest.TestCase):
    def test_pose_la_zone_dans_les_corrections(self):
        _, lieux = imp.load()
        lieu = next(x for x in lieux if x["type"] == "mouillage" and x["lat"] is not None and not x.get("zone"))
        la, lo = lieu["lat"], lieu["lon"]
        anneau = [[lo - 0.002, la - 0.002], [lo + 0.002, la - 0.002], [lo + 0.002, la + 0.002], [lo - 0.002, la + 0.002], [lo - 0.002, la - 0.002]]
        geojson = {"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {"cle": lieu["ext_key"]},
                                                              "geometry": {"type": "Polygon", "coordinates": [anneau]}}]}
        with tempfile.TemporaryDirectory() as tmp:
            chemin = Path(tmp) / "corrections.json"
            chemin.write_text(c.FICHIER.read_text(encoding="utf-8") if c.FICHIER.exists() else "{}", encoding="utf-8")
            self.assertEqual(zm.importer(geojson, chemin), ([lieu["ext_key"]], []))
            corr = c.lire(chemin)
            self.assertEqual(corr["lieux"][lieu["ext_key"]]["zone"], [[[round(v, 7) for v in p] for p in anneau[:-1]]])
            autre = [[lo + 0.01, la], [lo + 0.012, la], [lo + 0.012, la + 0.002]]
            _, a_rattacher = zm.importer({"features": [{"properties": {"cle": "x/inconnu"}, "geometry": {"type": "Polygon", "coordinates": [autre]}}]}, chemin)
            self.assertEqual(len(a_rattacher), 1)  # un lieu inconnu n'arrête plus rien : le tracé attend dans l'admin
            self.assertEqual(c.lire(chemin)["a_rattacher"][0]["id"], a_rattacher[0]["id"])
            self.assertEqual(zm.importer({"features": [{"properties": {"cle": "x/inconnu"}, "geometry": {"type": "Polygon", "coordinates": [autre]}}]},
                                         chemin)[1], [])  # réimporté : déjà en attente, pas en double

    def test_raccordement_des_noms(self):
        """Nom exact, segment d'un nom composé, préfixe « Mouillage » / « Ponton », table de correspondance ; inconnu ou ambigu : erreur."""
        courants = {"a": {"nom": "Pointe du Bout, rade extérieure / Anse Mitan"}, "b": {"nom": "Anse à l’Âne"},
                    "c": {"nom": "Sainte-Luce, bourg / Corps de Garde"}, "d": {"nom": "Anse Noire"}, "e": {"nom": "Grande Anse Noire"}, "x": {"nom": "Bourg des Trois-Îlets"}}
        for nom, cle in (("Mouillage Anse Mitan", "a"), ("Mouilage anse a l'ane", "b"), ("Ponton Sainte Luce", "c"), ("Anse Noire", "d"),
                         ("Mouillage les Trois-Îlets", "x")):
            self.assertEqual(zm._trouver(nom, courants, {"mouillage les trois ilets": "x"}), cle)
        for nom in ("Polygone sans titre", "Mouillage Anse"):
            with self.assertRaises(ValueError):
                zm._trouver(nom, courants)

    def test_kml_google_earth(self):
        """Deux polygones et un point : sans nom, ils attendent d'être rattachés ; avec --lieu, deux polygones de zone et un repère."""
        _, lieux = imp.load()
        lieu = next(x for x in lieux if x["type"] == "mouillage" and x["lat"] is not None and x.get("nature_repere") == "repere")
        la, lo = lieu["lat"], lieu["lon"]
        carre = lambda dx: " ".join(f"{lo + dx + x},{la + y},0" for x, y in ((0, 0), (0.002, 0), (0.002, 0.002), (0, 0.002), (0, 0)))  # noqa: E731
        pm = lambda nom, corps: f"<Placemark><name>{nom}</name>{corps}</Placemark>"  # noqa: E731
        poly = lambda dx: f"<Polygon><outerBoundaryIs><LinearRing><coordinates>{carre(dx)}</coordinates></LinearRing></outerBoundaryIs></Polygon>"  # noqa: E731
        kml = (f'<?xml version="1.0" encoding="UTF-8"?><kml xmlns="http://www.opengis.net/kml/2.2"><Document><Folder>'
               f'{pm("Polygone sans titre", poly(0))}{pm("Polygone sans titre", poly(0.004))}'
               f'{pm("Ponton", f"<Point><coordinates>{lo},{la + 0.001},0</coordinates></Point>")}</Folder></Document></kml>')
        geojson = zm.lire_kml(kml)
        self.assertEqual([f["geometry"]["type"] for f in geojson["features"]], ["Polygon", "Polygon", "Point"])
        for obtenu, attendu in zip(geojson["features"][2]["geometry"]["coordinates"], [lo, la + 0.001]):
            self.assertAlmostEqual(obtenu, attendu, places=7)  # flottants : 25.587916500000002 selon le lieu tiré
        with tempfile.TemporaryDirectory() as tmp:
            chemin = Path(tmp) / "corrections.json"
            chemin.write_text(c.FICHIER.read_text(encoding="utf-8") if c.FICHIER.exists() else "{}", encoding="utf-8")
            faites, a_rattacher = zm.importer(geojson, chemin)  # « Polygone sans titre », « Ponton » : aucun lieu à ce nom
            self.assertEqual((faites, [t["raison"] for t in a_rattacher][:2]), ([], ["sans nom", "sans nom"]))
            self.assertEqual(zm.importer(geojson, chemin, lieu=lieu["nom"].upper())[0], [lieu["ext_key"]])  # nom, casse ignorée
            v = c.lire(chemin)["lieux"][lieu["ext_key"]]
            self.assertEqual((len(v["zone"]), len(v["zone"][1]), v["reperes"]),
                             (2, 4, [{"nom": "Ponton", "genre": "ponton", "lon": lo, "lat": round(la + 0.001, 7)}]))
            _, apres = imp.load(c.lire(chemin))
            apres = next(x for x in apres if x["ext_key"] == lieu["ext_key"])
            self.assertEqual((apres["lat"], apres["lon"], apres["reperes"]), (la, lo, v["reperes"]))  # un repère garde son point


if __name__ == "__main__":
    unittest.main()
