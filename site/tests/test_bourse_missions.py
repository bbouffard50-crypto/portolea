"""python3 -m unittest tests.test_bourse_missions  (depuis site/)

Bourse aux équipiers, lot 7 (D120, P4, P5, M1, M2) : migration 034 (missions, candidatures), pages /fr/emplois-en-mer/,
JobPosting écrit par missions.js, « Mes missions » dans l'espace. Base : db/essais/034_pglite.mjs.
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
import page_bourse_compte  # noqa: E402
import page_compte  # noqa: E402
import page_missions  # noqa: E402

RACINE, ASSETS = ICI.parent.parent, ICI.parent / "assets"
M031 = (RACINE / "db/migrations/031_alertes_trajets.sql").read_text(encoding="utf-8")
M034 = (RACINE / "db/migrations/034_missions_emplois.sql").read_text(encoding="utf-8")
JS = ASSETS / "missions.js"


def liste_sql(motif):
    return re.findall(r"'(\w+)'", re.search(motif, M034).group(1))


class Migration(unittest.TestCase):
    def test_forme(self):
        self.assertTrue(M034.startswith("-- 034") and M034.rstrip().endswith("COMMIT;"))
        self.assertTrue((RACINE / "db/essais/034_pglite.mjs").exists())

    def test_listes_communes(self):
        self.assertEqual(liste_sql(r"genre IN \(([^)]*)\)"), [k for k, _ in page_missions.GENRES])
        self.assertEqual(liste_sql(r"poste IN \(([^)]*)\)"), [k for k, _ in page_missions.POSTES])
        self.assertEqual(liste_sql(r"contrat IN \(([^)]*)\)"), [k for k, _ in page_missions.CONTRATS])
        self.assertEqual(liste_sql(r"unite IN \(([^)]*)\)"), [k for k, _ in page_missions.UNITES])
        diplomes = liste_sql(r"diplomes <@ ARRAY\[([^\]]*)\]")
        self.assertEqual(diplomes, [k for k, _ in page_missions.DIPLOMES])
        self.assertTrue(set(diplomes) <= {k for k, _ in page_bourse_compte.PAPIERS})  # un diplôme demandé se lit dans le profil (030)

    def test_garde_fous(self):
        self.assertIn("membre_verifie(NEW.membre_id)", M034)
        self.assertIn("diplome_valide(NEW.membre_id, d)", M034)
        apres = M034[M034.index("FUNCTION candidature_apres"):M034.index("CREATE TRIGGER candidature_apres")]
        self.assertNotIn("NEW.message", apres)  # l'e-mail ne cite pas la candidature
        self.assertNotIn("email", M034[M034.index("CREATE VIEW missions_publiques"):M034.index("GRANT SELECT ON missions_publiques")])
        for g in re.findall(r"GRANT [^;]*TO anon[^;]*;", M034):
            self.assertIn("missions_publiques", g)

    def test_export_garde_031(self):
        cles = lambda t: re.findall(r"'(\w+)', \(SELECT", t)  # noqa: E731
        self.assertEqual(cles(M034[M034.index("FUNCTION mes_donnees"):]), cles(M031[M031.index("FUNCTION mes_donnees"):]) + ["missions", "candidatures"])

    def test_refus_traduits(self):
        js = JS.read_text(encoding="utf-8") + (ASSETS / "bourse-compte.js").read_text(encoding="utf-8")
        for cle in set(re.findall(r"RAISE EXCEPTION '([a-z_]+)'", M034)) - {"anonyme", "membre_inconnu", "statut_reserve"}:
            self.assertIn(cle, js, cle)
        self.assertIn("diplome_manquant_", js)


class Pages(unittest.TestCase):
    def test_pages(self):
        pages = page_missions.construire()
        self.assertEqual([(p["chemin"], p["noindex"]) for p in pages], [("fr/emplois-en-mer/index.html", False),
                         ("fr/emplois-en-mer/mission/index.html", True), ("fr/emplois-en-mer/publier/index.html", True)])
        for p in pages:
            self.assertLess(p["scripts"].index("equipiers.js"), p["scripts"].index("missions.js"))
        redirections, entetes = page_missions.regles_hebergeur({"fr/emplois-en-mer/mission/index.html": ""})
        self.assertIn("/fr/emplois-en-mer/mission/* /fr/emplois-en-mer/mission/ 200", redirections)
        self.assertIn("X-Robots-Tag: noindex", entetes)
        self.assertIn("data-missions-liste", page_compte.espace())
        self.assertIn("data-candidatures-liste", page_compte.espace())


@unittest.skipUnless(shutil.which("node"), "node absent")
class JobPosting(unittest.TestCase):
    M = {"statut": "ouverte", "valide_jusqu": "2027-01-10", "titre": "Convoyage Le Marin → Grenade", "texte": "", "cree_le": "2026-12-16T10:00:00Z",
         "contrat": "mission", "employeur": "Voiles du Sud", "employeur_site": "https://voiles.example", "depart_nom": "Le Marin", "depart_pays": "MQ",
         "depart_lat": 14.47, "depart_lon": -60.87, "remuneration_min": 200, "remuneration_max": 250, "devise": "EUR", "unite": "jour"}

    def lancer(self, m, jour="2026-12-16"):
        code = f"console.log(JSON.stringify(require({json.dumps(str(JS))}).jobPosting({json.dumps(m)}, 'https://p/m/1/', '{jour}')))"
        r = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_complet(self):
        j = self.lancer(self.M)
        self.assertEqual((j["@type"], j["employmentType"], j["validThrough"], j["datePosted"]), ("JobPosting", "CONTRACTOR", "2027-01-10T23:59:59", "2026-12-16"))
        self.assertEqual(j["baseSalary"]["value"], {"@type": "QuantitativeValue", "minValue": 200, "maxValue": 250, "unitText": "DAY"})
        self.assertEqual(j["hiringOrganization"], {"@type": "Organization", "name": "Voiles du Sud", "sameAs": "https://voiles.example"})
        self.assertEqual(j["description"], self.M["titre"])  # Google exige une description

    def test_retire(self):
        self.assertIsNone(self.lancer(dict(self.M, statut="pourvue")))
        self.assertIsNone(self.lancer(self.M, jour="2027-01-11"))
        sans = self.lancer(dict(self.M, remuneration_min=None, remuneration_max=None))
        self.assertNotIn("baseSalary", sans)
        self.assertNotIn("unitText", self.lancer(dict(self.M, unite="mission"))["baseSalary"]["value"])


if __name__ == "__main__":
    unittest.main()
