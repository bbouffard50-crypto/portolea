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


if __name__ == "__main__":
    unittest.main()
