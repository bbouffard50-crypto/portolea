"""Tests hors ligne de la fréquentation AIS des mouillages (etl/frequentation_ais.py)."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import frequentation_ais as fa  # noqa: E402

# Zone carrée d'environ 1 km de côté autour de 14,435 N / 60,889 W (Sainte-Anne), anneaux [lon, lat] non fermés comme en base.
CARRE = [[-60.894, 14.430], [-60.884, 14.430], [-60.884, 14.440], [-60.894, 14.440]]
ZONE = {"ext_key": "k/zone", "nom": "Zone", "lat": 14.435, "lon": -60.889, "zone": [CARRE], "pays": "MQ"}
REPERE = {"ext_key": "k/repere", "nom": "Repère", "lat": 14.60, "lon": -61.00, "nature_repere": "repere", "pays": "MQ"}
SIMPLE_POINT = {"ext_key": "k/point", "nom": "Point", "lat": 14.500, "lon": -60.950, "pays": "MQ"}  # ni zone ni repère : secteur de 250 m
LOIN = {"ext_key": "k/loin", "nom": "Loin", "lat": 17.0, "lon": -61.8, "zone": [[[-61.81, 16.99], [-61.79, 16.99], [-61.79, 17.01], [-61.81, 17.01]]], "pays": "AG"}
EMPRISE = (-61.5, 14.0, -60.5, 15.0)


def pos(mmsi, lon, lat, sog=0.0, t="2026-11-24T14:00:00Z"):
    return json.dumps({"mmsi": mmsi, "lat": lat, "lon": lon, "sog": sog, "t": t})


class Normalisation(unittest.TestCase):
    def test_aisstream(self):
        brut = {"MessageType": "PositionReport", "MetaData": {"MMSI": 227000001, "latitude": 14.435, "longitude": -60.889,
                "time_utc": "2026-11-24 14:03:12.123456789 +0000 UTC"}, "Message": {"PositionReport": {"Sog": 0.3, "Cog": 120}}}
        p = fa.normaliser(json.dumps(brut))
        self.assertEqual((p["mmsi"], p["lat"], p["lon"], p["sog"]), (227000001, 14.435, -60.889, 0.3))
        self.assertEqual(p["t"].strftime("%H:%M:%S"), "14:03:12")
        statique = {"MessageType": "ShipStaticData", "MetaData": {"MMSI": 227000001}, "Message": {"ShipStaticData": {
            "Type": 36, "Name": "TORTUGA", "Dimension": {"A": 8, "B": 5, "C": 2, "D": 2}}}}
        self.assertEqual(fa.normaliser(json.dumps(statique)), {"mmsi": 227000001, "statique": True, "type": 36, "longueur": 13})
        classe_b = {"MessageType": "StaticDataReport", "MetaData": {"MMSI": 227000002}, "Message": {"StaticDataReport": {
            "PartNumber": True, "ReportB": {"ShipType": 37, "Dimension": {"A": 0, "B": 0, "C": 0, "D": 0}}}}}
        self.assertEqual(fa.normaliser(json.dumps(classe_b)), {"mmsi": 227000002, "statique": True, "type": 37, "longueur": None})
        self.assertIsNone(fa.normaliser(json.dumps({"MessageType": "BaseStationReport", "MetaData": {"MMSI": 1}})))

    def test_ais_catcher(self):
        p = fa.normaliser('{"class":"AIS","type":18,"mmsi":227000002,"lat":14.43,"lon":-60.88,"speed":102.3,"rxtime":"20261124140500"}')
        self.assertEqual(p["mmsi"], 227000002)
        self.assertIsNone(p["sog"])  # 102,3 = vitesse inconnue
        self.assertEqual(p["t"].strftime("%Y-%m-%d %H:%M"), "2026-11-24 14:05")
        self.assertEqual(fa.normaliser('{"class":"AIS","type":5,"mmsi":227000002,"shiptype":70,"to_bow":100,"to_stern":40,"shipname":"X"}'),
                         {"mmsi": 227000002, "statique": True, "type": 70, "longueur": 140})
        self.assertIsNone(fa.normaliser('{"class":"AIS","type":4,"mmsi":2}'))  # station de base

    def test_categories_et_tailles(self):
        self.assertEqual([fa.categorie(c) for c in (36, 37, 30, 60, 44, 70, 80, 52, 0, None)],
                         ["voilier", "moteur", "peche", "passagers", "passagers", "commerce", "commerce", "commerce", None, None])
        self.assertEqual([fa.taille(m) for m in (None, 0, 9, 11.9, 12, 17, 18, 45)], [None, None, "petit", "petit", "moyen", "moyen", "grand", "grand"])

    def test_rejets(self):
        self.assertIsNone(fa.normaliser("pas du json"))
        self.assertIsNone(fa.normaliser('{"mmsi": 1, "lat": 95, "lon": 0}'))
        self.assertIsNone(fa.normaliser('{"lat": 14, "lon": -60}'))  # sans MMSI, pas de dédoublonnage possible


class Filtrage(unittest.TestCase):
    def forme(self, lieu):
        return fa.geometrie.feature(lieu)

    def test_point_dans_polygone(self):
        f = self.forme(ZONE)
        self.assertTrue(fa.dans_zone(-60.889, 14.435, f))
        self.assertFalse(fa.dans_zone(-60.870, 14.435, f))  # à l'est, dehors
        self.assertFalse(fa.dans_zone(-60.889, 14.445, f))  # au nord, dehors

    def test_multipolygone(self):
        deux = dict(ZONE, zone=[CARRE, [[-60.880, 14.450], [-60.870, 14.450], [-60.870, 14.460], [-60.880, 14.460]]])
        f = self.forme(deux)
        self.assertEqual(f["geometry"]["type"], "MultiPolygon")
        self.assertTrue(fa.dans_zone(-60.875, 14.455, f))
        self.assertFalse(fa.dans_zone(-60.875, 14.445, f))  # entre les deux

    def test_vitesse(self):
        self.assertTrue(fa.au_mouillage([{"lon": -60.889, "lat": 14.435, "sog": 0.8}]))
        self.assertFalse(fa.au_mouillage([{"lon": -60.889, "lat": 14.435, "sog": 4.2}]))  # en transit

    def test_sans_vitesse(self):
        stable = [{"lon": -60.8890, "lat": 14.4350, "sog": None}, {"lon": -60.8892, "lat": 14.4352, "sog": None}]  # ~30 m
        derive = [{"lon": -60.8890, "lat": 14.4350, "sog": None}, {"lon": -60.8930, "lat": 14.4350, "sog": None}]  # ~430 m
        self.assertTrue(fa.au_mouillage(stable))
        self.assertFalse(fa.au_mouillage(derive))

    def test_derniere_position_fait_foi(self):
        # Entré dans la zone à 6 nd à 13 h 50, arrêté à 14 h : au mouillage. L'inverse, parti : non.
        arrive = [fa.normaliser(pos(1, -60.880, 14.432, 6.0, "2026-11-24T13:50:00Z")), fa.normaliser(pos(1, -60.889, 14.435, 0.1))]
        parti = [fa.normaliser(pos(2, -60.889, 14.435, 0.1, "2026-11-24T13:50:00Z")), fa.normaliser(pos(2, -60.870, 14.435, 5.0))]
        navires = fa.par_navire(arrive + parti)
        self.assertEqual(fa.releve_zone(self.forme(ZONE), navires, {}), [[-60.889, 14.435, None, None]])


class Releve(unittest.TestCase):
    POSITIONS = [fa.normaliser(l) for l in (
        pos(1, -60.889, 14.435, 0.0, "2026-11-24T13:40:00Z"), pos(1, -60.8891, 14.4351, 0.2),  # au mouillage, reçu deux fois
        pos(2, -60.886, 14.437, 0.5),  # au mouillage
        pos(3, -60.890, 14.433, 7.5),  # traverse la zone
        pos(4, -60.950, 14.500, 0.0),  # au mouillage ailleurs, dans l'emprise mais hors zone
    )]
    STATIQUES = {1: {"type": 36, "longueur": 13}, 3: {"type": 70, "longueur": 140}}  # le 2 n'a pas émis ses données statiques

    def test_releves(self):
        r = fa.relever([ZONE, REPERE, SIMPLE_POINT, LOIN], self.POSITIONS, EMPRISE, "test", self.STATIQUES)
        self.assertEqual(set(r), {"k/zone", "k/repere", "k/point"})  # hors emprise : pas de relevé
        z = r["k/zone"]
        self.assertEqual(z["navires"], 2)
        # un point par navire, le dernier reçu ; type et taille joints par MMSI, absents quand rien n'a été reçu
        self.assertEqual(z["positions"], [[-60.8891, 14.4351, "voilier", "moyen"], [-60.886, 14.437, None, None]])
        self.assertEqual((z["releve"], z["fenetre_min"], z["source"], z["fuseau"], z["zone"]), ("2026-11-24T14:00Z", 20, "test", "America/Martinique", "zone"))
        self.assertEqual((r["k/repere"]["navires"], r["k/repere"]["zone"], r["k/repere"]["positions"]), (0, "approx", []))
        # un simple point reçoit le même secteur de 250 m : le navire 4, à l'ancre dessus, compte
        self.assertEqual((r["k/point"]["navires"], r["k/point"]["zone"], r["k/point"]["positions"]), (1, "approx", [[-60.95, 14.5, None, None]]))
        self.assertIsNone(fa.secteur({"ext_key": "k/nul", "nom": "Sans coordonnées", "lat": None, "lon": None}))

    def test_rien_de_personnel(self):
        texte = json.dumps(fa.relever([ZONE], self.POSITIONS, EMPRISE, "test", self.STATIQUES))
        for mot in ("mmsi", "nom", "cap", "cog", "sog", "TORTUGA", "longueur"):
            self.assertNotIn(mot, texte)

    def test_lecture_joint_les_statiques(self):
        import tempfile
        lignes = [pos(1, -60.889, 14.435), json.dumps({"mmsi": 1, "statique": True, "type": 36, "longueur": 13}),
                  json.dumps({"mmsi": 1, "statique": True, "type": 36, "longueur": None}),  # un second message sans dimensions n'efface pas
                  json.dumps({"mmsi": 2, "statique": True, "type": 37, "longueur": 9})]  # statique sans position : ignoré au relevé
        with tempfile.NamedTemporaryFile("w", suffix=".ndjson", delete=False, encoding="utf-8") as f:
            f.write("\n".join(lignes) + "\n")
        positions, statiques = fa.lire(f.name)
        self.assertEqual(len(positions), 1)
        self.assertEqual(statiques, {1: {"type": 36, "longueur": 13}, 2: {"type": 37, "longueur": 9}})

    def test_zone_hors_portee(self):
        # Antigua est dans l'emprise demandée, mais rien n'a été reçu à moins de 30 km : pas de relevé, surtout pas « 0 navire »
        large = (-62.5, 14.0, -60.5, 17.5)
        r = fa.relever([ZONE, LOIN], self.POSITIONS, large, "test")
        self.assertEqual(set(r), {"k/zone"})
        proche = self.POSITIONS + [fa.normaliser(pos(9, -61.9, 17.1, 8.0))]  # un navire en route à ~15 km d'Antigua : couverture constatée
        self.assertEqual(fa.relever([LOIN], proche, large, "test")["k/loin"]["navires"], 0)

    def test_flux_muet(self):
        self.assertEqual(fa.relever([ZONE], [], EMPRISE, "test"), {})

    def test_plusieurs_cadres(self):
        """D109 : une écoute par bassin ; un lieu compte s'il est dans l'un des cadres."""
        loin = (100.0, 40.0, 101.0, 41.0)
        self.assertEqual(set(fa.relever([ZONE], self.POSITIONS, [loin, EMPRISE], "test", self.STATIQUES)), {"k/zone"})
        self.assertEqual(fa.relever([ZONE], self.POSITIONS, [loin], "test", self.STATIQUES), {})

    def test_cadre_de_chaque_bassin(self):
        lieux = [{"pays": "MQ", "lon": -61.0, "lat": 14.5}, {"pays": "GD", "lon": -61.7, "lat": 12.0}, {"pays": "FR", "lon": 9.2, "lat": 41.4}]
        self.assertEqual(sorted(fa.emprises(lieux)), [(-62.2, 11.5, -60.5, 15.0), (8.7, 40.9, 9.7, 41.9)])


if __name__ == "__main__":
    unittest.main()
