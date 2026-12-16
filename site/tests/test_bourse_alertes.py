"""python3 -m unittest tests.test_bourse_alertes  (depuis site/)

Bourse aux équipiers, lot 4 (D120) : migration 031 (alertes par trajet), bouton d'alerte de la recherche, alertes dans
« Mes annonces », annonce remplie depuis un post collé (lecture seule, rien n'est lu sur Facebook). Le comportement de la
base est vérifié par db/essais/031_pglite.mjs.
"""
import json
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent))
import page_compte  # noqa: E402
import page_equipiers  # noqa: E402

RACINE, ASSETS = ICI.parent.parent, ICI.parent / "assets"
M030 = (RACINE / "db/migrations/030_equipiers_profils_messages.sql").read_text(encoding="utf-8")
M031 = (RACINE / "db/migrations/031_alertes_trajets.sql").read_text(encoding="utf-8")
JS = ASSETS / "equipiers.js"


class Migration(unittest.TestCase):
    def test_forme(self):
        self.assertTrue(M031.startswith("-- 031") and "BEGIN;" in M031 and M031.rstrip().endswith("COMMIT;"))
        self.assertTrue((RACINE / "db/essais/031_pglite.mjs").exists())
        self.assertNotRegex(M031, r"TO anon")

    def test_courriel_sans_texte_et_plafonne(self):
        corps = M031[M031.index("FUNCTION annonce_alertes"):M031.index("CREATE TRIGGER annonce_alertes")]
        self.assertNotIn("NEW.texte", corps)
        self.assertIn("t.membre_id <> NEW.membre_id", corps)  # pas d'alerte sur sa propre annonce
        self.assertIn("< 10", corps)
        self.assertIn("pied_courriel", corps)

    def test_export_garde_030(self):
        cles = lambda t: re.findall(r"'(\w+)', \(SELECT", t)  # noqa: E731
        self.assertEqual(cles(M031[M031.index("FUNCTION mes_donnees"):]), cles(M030[M030.index("FUNCTION mes_donnees"):]) + ["alertes"])


class Pages(unittest.TestCase):
    def test_elements(self):
        config = {"url": "u", "cle": "c"}
        self.assertIn("data-alerte", page_equipiers.liste(config))
        publier = page_equipiers.publier(config)
        self.assertIn('name="post"', publier)
        self.assertIn("Rien n’est lu sur Facebook", publier)
        self.assertIn("data-alertes-liste", page_compte.espace())


@unittest.skipUnless(shutil.which("node"), "node absent")
class LirePost(unittest.TestCase):
    LIEUX = [{"k": "mq/le-marin", "n": "Le Marin", "libelle": "Le Marin (Martinique)"}, {"k": "vc/bequia", "n": "Bequia", "libelle": "Bequia"},
             {"k": "lc/rodney-bay", "n": "Rodney Bay", "libelle": "Rodney Bay"}, {"k": "gp/pap", "n": "Pointe-à-Pitre", "libelle": "Pointe-à-Pitre"}]

    def lire(self, texte):
        harnais = ("const src = require('fs').readFileSync(process.argv[1], 'utf8');"
                   "global.window = {portolea: {T: (s, v) => s.replace(/\\{(\\w+)\\}/g, (m, k) => v[k]), esc: s => s, LANGUE: 'fr', sb: {}, chemin: k => '/fr/equipiers/'}};"
                   "global.document = {querySelector: s => s === '.q-bourse' ? {getAttribute: () => null} : null};"
                   f"eval(src); console.log(JSON.stringify(window.portolea.bourse.lirePost({json.dumps(texte)}, {json.dumps(self.LIEUX)}, '2026-12-16')));")
        sortie = subprocess.run(["node", "-e", harnais, str(JS)], capture_output=True, text=True, timeout=30)
        self.assertEqual(sortie.returncode, 0, sortie.stderr)
        return json.loads(sortie.stdout)

    def test_skipper_francais(self):
        r = self.lire("Je cherche 2 équipiers de Le Marin à Bequia du 15 janvier au 22 janvier. Contact 06 12 34 56 78 ou marc@mail.fr")
        self.assertEqual((r["sens"], r["places"], r["debut"], r["fin"]), ("equipiers", 2, "2027-01-15", "2027-01-22"))
        self.assertEqual((r["depart"]["k"], r["arrivee"]["k"]), ("mq/le-marin", "vc/bequia"))
        self.assertEqual(r["retires"], 2)
        self.assertNotIn("06 12", r["texte"])
        self.assertNotIn("@", r["texte"])

    def test_equipier_anglais(self):
        r = self.lire("Looking for a boat from Rodney Bay to Pointe-a-Pitre around 03/02, flexible. www.monblog.com")
        self.assertEqual((r["sens"], r["debut"], r["depart"]["k"], r["arrivee"]["k"], r["retires"]), ("embarquement", "2027-02-03", "lc/rodney-bay", "gp/pap", 1))

    def test_dates_en_anglais_avec_annee(self):
        r = self.lire("Crew wanted! Pointe-à-Pitre → Le Marin, March 5th 2027 to March 12th 2027, 3 berths available")
        self.assertEqual((r["sens"], r["places"], r["debut"], r["fin"]), ("equipiers", 3, "2027-03-05", "2027-03-12"))

    def test_rien_de_reconnu(self):
        r = self.lire("Bonjour à tous, belle journée")
        self.assertEqual(r, {"retires": 0, "texte": "Bonjour à tous, belle journée"})


if __name__ == "__main__":
    unittest.main()
