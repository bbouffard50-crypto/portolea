"""Marées (D118) : le calcul de site/assets/maree.js (lancé par node) face aux prédictions de la NOAA, les constantes EOT20
des escales (data/marees/constantes.json, etl/marees.py) et la séparation marée / courant (etl/separer_maree_courant.py)."""
import json
import shutil
import subprocess
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(RACINE / "etl"))
sys.path.insert(0, str(RACINE / "site"))
import attributs_mouillage as am  # noqa: E402
import separer_maree_courant as smc  # noqa: E402

# Boston (NOAA 8443970, domaine public) : constantes harmoniques publiées (m, degrés GMT) et premières pleines et basses
# mers prédites par la NOAA pour janvier 2027 (heure UTC, hauteur au-dessus du niveau moyen).
BOSTON = [["M2", 1.371, 109.2], ["S2", 0.208, 146.2], ["N2", 0.305, 76.7], ["K1", 0.143, 205.6], ["M4", 0.023, 29.0],
          ["O1", 0.116, 187.1], ["2N2", 0.041, 53.7], ["S1", 0.005, 131.6], ["J1", 0.01, 210.0], ["Ssa", 0.022, 97.5],
          ["Sa", 0.049, 136.3], ["Q1", 0.019, 172.1], ["T2", 0.018, 120.1], ["P1", 0.047, 204.8], ["K2", 0.059, 146.1]]
NOAA = [["2027-01-05T02:19Z", "H", 0.934], ["2027-01-05T08:04Z", "L", -1.139], ["2027-01-05T14:23Z", "H", 1.371],
        ["2027-01-05T20:51Z", "L", -1.456], ["2027-01-06T03:03Z", "H", 0.958], ["2027-01-06T08:49Z", "L", -1.169],
        ["2027-01-06T15:05Z", "H", 1.402], ["2027-01-06T21:32Z", "L", -1.493]]


@unittest.skipUnless(shutil.which("node"), "node absent")
class Calcul(unittest.TestCase):
    def node(self, code):
        entete = f"require({json.dumps(str(RACINE / 'site/assets/maree.js'))}); const M = globalThis.portolea.maree;\n"
        return json.loads(subprocess.run(["node", "-e", entete + code], capture_output=True, text=True, check=True).stdout)

    def test_pleines_et_basses_mers_de_la_noaa(self):
        x = self.node(f"const r = M.extremes({{c: {json.dumps(BOSTON)}}}, Date.parse('2027-01-05T00:00Z'), Date.parse('2027-01-07T00:00Z'));"
                      "process.stdout.write(JSON.stringify(r));")
        self.assertEqual([e["haute"] for e in x], [n[1] == "H" for n in NOAA])
        for e, (t, _, h) in zip(x, NOAA):
            ecart = abs(e["t"] / 1000 - datetime.strptime(t, "%Y-%m-%dT%H:%MZ").replace(tzinfo=timezone.utc).timestamp()) / 60
            self.assertLess(ecart, 12, t)              # minutes
            self.assertLess(abs(e["h"] - h), 0.12, t)  # mètres

    def test_z0_decale_les_hauteurs(self):
        x = self.node(f"const c = {json.dumps(BOSTON)}, t = Date.parse('2027-03-01T00:00Z');"
                      "process.stdout.write(JSON.stringify([M.hauteur({c}, t), M.hauteur({c, z0: 2}, t), M.hauteur({c}, t, M.termes(t))]));")
        self.assertAlmostEqual(x[1] - x[0], 2, places=9)
        self.assertAlmostEqual(x[2], x[0], places=12)


class Constantes(unittest.TestCase):
    def test_constantes_des_escales(self):
        m = json.loads((RACINE / "data/marees/constantes.json").read_text(encoding="utf-8"))
        self.assertGreater(len(m), 500)
        for cle, v in m.items():
            self.assertEqual(len(v["c"]), 17, cle)
            self.assertTrue(v["fuseau"] and 0 <= v["km"] <= 30 and v["z0"] > 0 and v["marnage"] >= 0, cle)
        saint_malo = [v for k, v in m.items() if "Saint-Malo" in k]
        self.assertTrue(saint_malo and all(v["marnage"] > 10 for v in saint_malo))  # parmi les plus grandes marées d'Europe


class Separation(unittest.TestCase):
    def test_courant_de_maree_est_un_courant(self):
        self.assertEqual(smc.proposer([("guide", "Courant de marée fort dans la passe.")], 0.4)[:2], (False, True))

    def test_marnage_et_texte(self):
        self.assertEqual(smc.proposer([("guide", "Profondeur de 2 m à marée basse.")], 0.4)[:2], (True, False))
        self.assertEqual(smc.proposer([("agent", "Accès possible à toute marée ; courants de 1 nœud.")], 0.9)[:2], (False, True))
        self.assertEqual(smc.proposer([], 3.2)[:2], (True, False))
        self.assertTrue(smc.proposer([], 0.3)[2])  # ancien « oui » sans texte : à trancher

    def test_extraction_automatique(self):
        def passage(texte):
            return {"titre": "Essai", "colonnes": [("Mouillage", texte)], "contexte": []}
        a = am.automatique(passage("Courant de marée fort dans le chenal, caler le passage sur l'étale."))
        self.assertEqual((a.get("maree"), a.get("courant")), (None, "oui"))
        a = am.automatique(passage("Le mouillage assèche à marée basse."))
        self.assertEqual(a.get("maree"), "oui")


if __name__ == "__main__":
    unittest.main()
