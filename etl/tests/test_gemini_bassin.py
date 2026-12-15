import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import gemini_bassin as g  # noqa: E402


def objet(nom, nature, lat, lon):
    return {"id": "n1", "nom": nom, "nature": nature, "lat": lat, "lon": lon}


class Rapprochement(unittest.TestCase):
    def test_meme_nom_tout_pres_verifie(self):
        lieu = {"type": "mouillage", "lat": 41.4711, "lon": 9.2669, "nom": "Baie de Rondinara "}
        o, d, ok = g.rapprocher(lieu, [objet("Plage de Rondinara", "natural=beach", 41.4720, 9.2672)])
        self.assertTrue(ok)
        self.assertLess(d, 300)

    def test_autre_nom_ou_trop_loin_a_verifier(self):
        lieu = {"type": "mouillage", "lat": 42.3458, "lon": 8.6119, "nom": "Anse de Girolata "}
        _, _, ok = g.rapprocher(lieu, [objet("Cala di Tuara", "natural=bay", 42.3460, 8.6125)])
        self.assertFalse(ok)  # tout près, mais pas le même lieu
        _, d, ok = g.rapprocher(lieu, [objet("Girolata", "natural=bay", 42.36, 8.6119)])
        self.assertFalse(ok)
        self.assertGreater(d, 300)

    def test_meme_nom_jusqu_a_1500_m_donne_sa_position(self):
        lieu = {"type": "port_marina", "lat": -19.2500, "lon": 146.8290, "nom": "Townsville "}  # position Gemini à deux décimales
        o, d, etat = g.rapprocher(lieu, [objet("Breakwater Marina Townsville", "leisure=marina", -19.2530, 146.8330)])
        self.assertEqual(etat, "deplace")  # D114 : la position de l'objet OSM remplace celle du fichier
        self.assertTrue(300 < d < 1500)

    def test_port_sans_nom_propre_et_autre_nature(self):
        lieu = {"type": "port_marina", "lat": 43.2951, "lon": 5.3745, "nom": "Vieux-Port de Marseille "}
        self.assertTrue(g.rapprocher(lieu, [objet("Vieux Port", "seamark:type=harbour", 43.2955, 5.3740)])[2])
        self.assertEqual(g.rapprocher(lieu, [objet("Vieux Port", "natural=bay", 43.2955, 5.3740)]), (None, None, False))


class Zones(unittest.TestCase):
    def test_corse_ile_et_iles_entre_parentheses(self):
        self.assertEqual(g.zone_du_lieu("Port de Cargèse", {"nom": "Corse"}), ("", "", "Corse", "Port de Cargèse"))
        self.assertEqual(g.zone_du_lieu("Anse de Port-Man (Île de Port-Cros)", {"nom": "Côte d'Azur & Provence"}),
                         ("Provence-Alpes-Côte d’Azur", "Îles d’Hyères", "Port-Cros", "Anse de Port-Man"))
        self.assertEqual(g.zone_du_lieu("Port Vauban (Antibes)", {"nom": "Côte d'Azur & Provence"}),
                         ("Provence-Alpes-Côte d’Azur", "", "", "Port Vauban (Antibes)"))


class SurLEau(unittest.TestCase):
    """D109 : un repère posé à terre revient sur l'eau la plus proche, par l'eau, avec de l'eau autour de lui."""

    def masque(self):  # terre à gauche de la colonne 400, une jetée en terre (ligne 300, colonnes 400 à 500)
        return [[1 if i < 400 or (j == 300 and i < 500) else 0 for i in range(768)] for j in range(768)]

    def test_a_terre_vers_l_eau_degagee(self):
        i, j = g.sur_l_eau(self.masque(), (390, 100), 10)
        self.assertEqual((i, j), (409, 100))  # 10 pixels de la dernière case de terre (399)

    def test_deja_sur_l_eau(self):
        self.assertEqual(g.sur_l_eau(self.masque(), (600, 600), 10), (600, 600))

    def test_tout_a_terre(self):
        self.assertIsNone(g.sur_l_eau([[1] * 768 for _ in range(768)], (10, 10), 5))

    def test_pontons(self):
        p = [{"lat": 41.3890 + k * 1e-4, "lon": 9.1600} for k in range(3)] + [{"lat": 41.5, "lon": 9.16}]
        la, lo = g.centre_pontons(41.3875, 9.1583, p)
        self.assertAlmostEqual(la, 41.3891, places=4)
        self.assertIsNone(g.centre_pontons(41.3875, 9.1583, p[:2]))

    def test_homonyme(self):
        objets = [objet("Golfe de Girolata", "natural=bay", 42.36, 8.61), objet("Première Courtade", "natural=beach", 43.0039, 6.2112),
                  objet("Port de Porquerolles", "leisure=marina", 43.0, 6.2)]
        self.assertEqual(g.homonyme({"escale": "Baie de la Courtade", "lat": "43.0058", "lon": "6.2389"}, objets), (43.0039, 6.2112))
        self.assertIsNone(g.homonyme({"escale": "Anse de Girolata", "lat": "42.3458", "lon": "8.6119"}, objets))  # golfe : trop vaste
        self.assertIsNone(g.homonyme({"escale": "Baie de la Courtade", "lat": "43.1", "lon": "6.2389"}, objets))  # 11 km


if __name__ == "__main__":
    unittest.main()
