"""Tests hors ligne de la météo marine des escales (etl/meteo.py) et du lecteur GRIB2 (etl/grib2.py)."""
import io
import struct
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import grib2  # noqa: E402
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
IDX = """1:0:d=2026121506:WIND:surface:3 hour fcst:
5:3048950:d=2026121506:HTSGW:surface:3 hour fcst:
9:5308439:d=2026121506:SWELL:1 in sequence:3 hour fcst:
10:5801401:d=2026121506:SWELL:2 in sequence:3 hour fcst:
"""


def message_grib2(valeurs, bitmap, ni, nj, lat1, lon1, pas, echelle_decimale=2):
    """Un message GRIB2 comme ceux de GFS-Wave : grille régulière (gabarit 3.0), valeurs des points du `bitmap` en JPEG 2000
    (gabarit 5.40) sur 16 bits, divisées par 10^échelle."""
    image = Image.new("I;16", (len(valeurs), 1))
    image.putdata(valeurs)
    j2k = io.BytesIO()
    image.save(j2k, format="JPEG2000", no_jp2=True, irreversible=False)
    s1 = struct.pack(">IB", 21, 1) + bytes(16)
    s3 = struct.pack(">IBBIBBH", 72, 3, 0, ni * nj, 0, 0, 0) + bytes(16) + struct.pack(">IIII", ni, nj, 0, 0)
    s3 += struct.pack(">iiBiiIIB", round(lat1 * 1e6), round(lon1 * 1e6), 48, round((lat1 - (nj - 1) * pas) * 1e6),
                      round((lon1 + (ni - 1) * pas) * 1e6), round(pas * 1e6), round(pas * 1e6), 0)
    s4 = struct.pack(">IBHH", 34, 4, 0, 0) + bytes(25)
    s5 = struct.pack(">IBIHfhhBBBB", 23, 5, len(valeurs), 40, 0.0, 0, echelle_decimale, 16, 0, 0, 255)
    s6 = struct.pack(">IBB", 6 + len(bitmap), 6, 0) + bitmap
    s7 = struct.pack(">IB", 5 + len(j2k.getvalue()), 7) + j2k.getvalue()
    corps = s1 + s3 + s4 + s5 + s6 + s7 + b"7777"
    return b"GRIB\0\0" + bytes([10, 2]) + struct.pack(">Q", 16 + len(corps)) + corps


class Grib2(unittest.TestCase):
    def test_index(self):
        idx = grib2.index(IDX)
        self.assertEqual(idx["HTSGW:surface"], (3048950, 5308438))
        self.assertEqual(idx["SWELL:1 in sequence"], (5308439, 5801400))
        self.assertEqual(idx["SWELL:2 in sequence"], (5801401, None))  # dernier message : jusqu'à la fin du fichier

    def test_champ_avec_bitmap(self):
        """4 × 2 points de 0,25° depuis (43,5 N ; 5 E) ; seuls les points 0, 2, 3 et 5 sont de la mer."""
        c = grib2.Champ(message_grib2([130, 59, 23, 140], bytes([0b10110100]), 4, 2, 43.5, 5.0, 0.25))
        self.assertEqual(c.valeur(43.5, 5.0), 1.3)
        self.assertIsNone(c.valeur(43.5, 5.25))
        self.assertEqual(c.valeur(43.5, 5.5), 0.59)
        self.assertEqual(c.valeur(43.5, 5.5 - 360), 0.59)  # longitude négative : même point
        self.assertEqual(c.valeur(43.5, 5.75), 0.23)
        self.assertEqual(c.valeur(43.25, 5.25), 1.4)
        self.assertIsNone(c.valeur(43.25, 5.5))
        self.assertIsNone(c.valeur(42.0, 5.0))  # hors de la grille

    def test_refuse_un_autre_codage(self):
        octets = bytearray(message_grib2([1], bytes([0b10000000]), 1, 1, 0.0, 0.0, 0.25))
        octets[16 + 21 + 72 + 34 + 9:16 + 21 + 72 + 34 + 11] = struct.pack(">H", 0)  # gabarit 5.0 : codage simple
        with self.assertRaises(ValueError):
            grib2.Champ(bytes(octets))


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

    def test_maille_gfs_de_la_maille_de_houle(self):
        """D111 : la houle est sur 0,25°, GFS sur 0,5° ; une maille de houle sans maille GFS prend la plus proche."""
        gfs = m.lire(GFS)
        self.assertIs(m.atmo_de(gfs, 12.5, 299.0), gfs[(12.5, 299.0)])
        self.assertIs(m.atmo_de(gfs, 12.75, 298.75), gfs[(12.5, 299.0)])
        self.assertEqual(m.atmo_de(gfs, 20.0, 299.0), {})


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

    def test_houle_sur_un_quart_de_degre(self):
        """D111 : maille de houle à 0,25° entre deux mailles GFS, vent de la maille GFS voisine, longitude à 2 décimales."""
        vagues = m.lire(VAGUES.replace("298.5", "298.25").replace("299.0", "298.75"))
        p = m.prevision({"lat": 12.7, "lon": -61.3}, "GD", vagues, m.lire(GFS), "x")
        self.assertEqual(p["maille"], [12.5, -61.25])
        self.assertEqual(p["pas"][0][:4], ["2026-11-22T18", 10, 90, 0.4])


class GfsWave(unittest.TestCase):
    T0 = datetime(2026, 12, 15, 9, tzinfo=timezone.utc)

    def test_fichier_et_echeances(self):
        cycle = datetime(2026, 12, 15, 6, tzinfo=timezone.utc)
        self.assertEqual(m.fichier_vagues(cycle, 3),
                         "https://noaa-gfs-bdp-pds.s3.amazonaws.com/gfs.20261215/06/wave/gridded/gfswave.t06z.global.0p25.f003.grib2")
        self.assertEqual(m.echeances(cycle, self.T0)[:3], [3, 6, 9])
        self.assertEqual(m.echeances(cycle, self.T0)[-1], 171)  # 7 jours de prévision à partir de t0
        self.assertEqual(m.echeances(cycle - timedelta(hours=12), self.T0)[0], 15)

    def test_cycle_le_plus_recent_en_ligne(self):
        """Le passage de 6 h n'est pas encore publié : celui de 0 h sert."""
        en_ligne = {m.fichier_vagues(datetime(2026, 12, 15, 0, tzinfo=timezone.utc), 177) + ".idx"}
        original = m.telecharger
        m.telecharger = lambda url, octets=None: b"" if url in en_ligne else None
        try:
            self.assertEqual(m.cycle_vagues(self.T0), datetime(2026, 12, 15, 0, tzinfo=timezone.utc))
        finally:
            m.telecharger = original

    def test_grille_dans_la_forme_de_lire(self):
        """Les champs des deux échéances sont lus sur les points du cadre, avec les noms de PacIOOS."""
        message = message_grib2([130, 59, 23, 140], bytes([0b10110100]), 4, 2, 43.5, 5.0, 0.25)
        cycle = datetime(2026, 12, 15, 6, tzinfo=timezone.utc)
        idx = "\n".join(f"{i}:{i * 10}:d=2026121506:{cle}:3 hour fcst:" for i, cle in enumerate(m.CHAMPS_VAGUES)).encode()
        original = (m.telecharger, m.cycle_vagues, m.HORIZON)
        m.telecharger = lambda url, octets=None: idx if url.endswith(".idx") else message
        m.cycle_vagues, m.HORIZON = lambda t0: cycle, 3
        try:
            grille = m.vagues_gfs_wave(self.T0, [(43.25, 43.5, 5.0, 5.75)])
        finally:
            m.telecharger, m.cycle_vagues, m.HORIZON = original
        self.assertEqual(sorted(grille), [(43.25, 5.0), (43.25, 5.25), (43.25, 5.5), (43.25, 5.75), (43.5, 5.0), (43.5, 5.25), (43.5, 5.5), (43.5, 5.75)])
        self.assertEqual(sorted(grille[(43.5, 5.5)]), ["2026-12-15T09", "2026-12-15T12"])
        self.assertEqual(grille[(43.5, 5.5)]["2026-12-15T09"], {"Thgt": 0.59, "shgt": 0.59, "sper": 0.59, "sdir": 0.59})
        self.assertEqual(grille[(43.5, 5.25)]["2026-12-15T09"]["Thgt"], None)
        self.assertEqual(len(m.mailles_de_mer({"lat": 43.4, "lon": 5.4}, grille)), 4)

    def test_chaque_pays_a_son_fuseau(self):
        import import_points_gps
        self.assertEqual(set(import_points_gps.PAYS) - set(m.FUSEAUX), set())


if __name__ == "__main__":
    unittest.main()
