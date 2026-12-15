"""Tests hors ligne de la météo marine des escales (etl/meteo.py)."""
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import meteo as m  # noqa: E402

VAGUES = """time,depth,latitude,longitude,Thgt,shgt,sper,sdir
UTC,m,degrees_north,degrees_east,meters,meters,seconds,degrees
2026-11-22T18:00:00Z,0.0,12.5,298.5,NaN,NaN,NaN,NaN
2026-11-22T18:00:00Z,0.0,12.5,299.0,1.2,0.4,9.1,40.0
2026-11-22T21:00:00Z,0.0,12.5,299.0,1.3,NaN,NaN,NaN
"""
GFS = """time,latitude,longitude,ugrd10m,vgrd10m,tmp2m,tmpsfc
UTC,degrees_north,degrees_east,m s-1,m s-1,K,K
2026-11-22T18:00:00Z,12.5,299.0,-5.0,0.0,301.15,302.05
2026-11-22T21:00:00Z,12.5,299.0,0.0,5.0,300.15,302.0
2026-11-23T00:00:00Z,12.5,299.0,NaN,NaN,300.15,302.0
"""
LIEU = {"lat": 12.45, "lon": -61.45}  # à côté des deux mailles ; celle de 298,5 est de la terre pour WaveWatch III


class Lecture(unittest.TestCase):
    def test_valeurs_manquantes(self):
        g = m.lire(VAGUES)
        self.assertIsNone(g[(12.5, 298.5)]["2026-11-22T18"]["Thgt"])
        self.assertEqual(g[(12.5, 299.0)]["2026-11-22T18"]["sper"], 9.1)

    def test_debut_au_pas_de_3h(self):
        self.assertEqual(m.debut(datetime(2026, 11, 22, 20, 44, tzinfo=timezone.utc)), datetime(2026, 11, 22, 18, tzinfo=timezone.utc))


class Calculs(unittest.TestCase):
    def test_vent_d_ou_il_vient(self):
        self.assertEqual(m.vent(-5.0, 0.0), (10, 90))  # souffle vers l'ouest : vent d'est
        self.assertEqual(m.vent(0.0, 5.0), (10, 180))  # souffle vers le nord : vent du sud

    def test_eau_ecarte_la_terre(self):
        mer = {"a": {"tmpsfc": 302.05}, "b": {"tmpsfc": 302.0}}
        terre = {"a": {"tmpsfc": 299.0}, "b": {"tmpsfc": 305.0}}
        self.assertEqual(m.temperature_eau(mer), 28.9)
        self.assertIsNone(m.temperature_eau(terre))

    def test_maille_de_mer_la_plus_proche(self):
        dist, la, lo = m.mailles_de_mer(LIEU, m.lire(VAGUES))[0]
        self.assertEqual((la, lo), (12.5, 299.0))

    def test_trop_loin(self):
        self.assertIsNone(m.prevision({"lat": 14.0, "lon": -61.0}, "GD", m.lire(VAGUES), m.lire(GFS), "x"))


class Prevision(unittest.TestCase):
    def test_pas_et_colonnes(self):
        p = m.prevision(LIEU, "GD", m.lire(VAGUES), m.lire(GFS), "2026-11-22T19:44Z")
        self.assertEqual(p["fuseau"], "America/Grenada")
        self.assertEqual(p["maille"], [12.5, -61.0])
        self.assertEqual(p["eau"], 28.9)
        self.assertEqual(p["pas"], [["2026-11-22T18", 10, 90, 0.4, 9.0, 40.0, 1.2, 28.0],
                                    ["2026-11-22T21", 10, 180, None, None, None, 1.3, 27.0]])  # sans vent : pas ignoré
        self.assertEqual(len(p["colonnes"]), len(p["pas"][0]))

    def test_maille_a_l_est_du_meridien(self):  # D109 : Méditerranée, longitudes positives
        vagues = m.lire(VAGUES.replace("298.5", "8.5").replace("299.0", "9.0"))
        gfs = m.lire(GFS.replace("299.0", "9.0"))
        self.assertEqual(m.prevision({"lat": 12.4, "lon": 9.1}, "FR", vagues, gfs, "x")["maille"], [12.5, 9.0])

    def test_une_emprise_par_bassin(self):
        """D109 : le cadre des escales de chaque bassin, élargi d'un degré, calé sur la maille ; coupé en deux au méridien 0."""
        self.assertEqual(m.emprises([("a", 14.0, -61.0), ("a", 25.7, -80.2), ("m", 41.4, 9.2), ("m", 43.3, 5.4)]),
                         ["[(13):(27)][(278.5):(300)]", "[(40):(44.5)][(4):(10.5)]"])
        self.assertEqual(m.emprises([("x", 36.1, -5.4), ("x", 39.5, 3.0)]), ["[(35):(40.5)][(353.5):(359.5)]", "[(35):(40.5)][(0):(4)]"])

    def test_chaque_pays_a_son_fuseau(self):
        import import_points_gps
        self.assertEqual(set(import_points_gps.PAYS) - set(m.FUSEAUX), set())


if __name__ == "__main__":
    unittest.main()
