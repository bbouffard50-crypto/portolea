"""python3 -m unittest admin/tests/test_sources.py

Vue « Sources » : toute collecte vers un site extérieur est déclarée, ses pages se retrouvent, etl/lancer.py tient le journal.
"""
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ICI = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ICI), str(ICI.parent / "etl"), str(ICI.parent / "site")]
import donnees  # noqa: E402
import lancer  # noqa: E402
import sources  # noqa: E402

ETL = ICI.parent / "etl"
# scripts qui appellent l'extérieur sans collecter de données : bibliothèques de carte, images générées de l'accueil,
# signalement des pages publiées à Bing (IndexNow)
HORS_COLLECTE = {"vendor.py", "illustrations.py", "lancer.py", "indexnow.py", "videos_validation.py",
                "fraicheur.py", "annuaires_textes.py"}  # mail Resend (et flux météo du site pour fraicheur.py), rien de collecté ; annuaires_textes.py : adresses des annuaires, textes à la main
HOTES_PROPRES = re.compile(r"https?://(localhost|portolea\.com|www\.exemple\.com|www\.openstreetmap\.org)")


class Registre(unittest.TestCase):
    def test_scripts_declares_existent(self):
        manquants = [x for s in sources.SOURCES for x in s["scripts"] if not (ETL / x).exists()]
        self.assertEqual(manquants, [])

    def test_toute_collecte_exterieure_est_declaree(self):
        declares = {x for s in sources.SOURCES for x in s["scripts"]}
        oublies = []
        for p in ETL.glob("*.py"):
            texte = HOTES_PROPRES.sub("", p.read_text(encoding="utf-8"))
            if p.name not in declares | HORS_COLLECTE and re.search(r"https?://[a-z]", texte):
                oublies.append(p.name)
        self.assertEqual(sorted(oublies), [])

    def test_identifiants_uniques(self):
        ids = [s["id"] for s in sources.SOURCES]
        self.assertEqual(len(ids), len(set(ids)))


class Etat(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = donnees.charger()
        cls.r = sources.etat(cls.d)

    def test_une_entree_par_source(self):
        self.assertEqual([s["id"] for s in self.r["sources"]], [s["id"] for s in sources.SOURCES])

    def test_pages_sont_des_adresses_du_site(self):
        adresses = set(self.d["chemins_lieux"].values()) | set(self.d["chemins"].values())
        for s in self.r["sources"]:
            for u in (s.get("impact") or {}).get("liste", []):
                self.assertIn(u, adresses, s["id"])

    def test_cle_de_fichier(self):
        idx = sources._index_pages(self.d)
        url = next(u for u in self.d["chemins_lieux"].values() if u.count("/") == 5)  # /fr/pays/ile/fiche/
        brut = url.strip("/").split("/", 1)[1]
        meteo = sources.RACINE / "data/meteo" / f"{brut}.json"
        osm = sources.RACINE / f"data/raw/osm/points-{brut.replace('/', '-')}.json"
        web = sources.RACINE / f"data/raw/web/{brut.replace('/', '-')}.emodnet.json"
        self.assertEqual(idx[sources._cle_fichier(meteo, "data/meteo")], url)
        self.assertEqual(idx[sources._cle_fichier(osm, None)], url)
        self.assertEqual(idx[sources._cle_fichier(web, None)], url)

    def test_planif_inactive_sans_prochaine_date(self):
        for s in self.r["sources"]:
            if "planif" in s and not s["planif"]["actif"]:
                self.assertIsNone(s["planif"]["prochain"], s["id"])


class Journal(unittest.TestCase):
    def test_lancer_note_le_passage(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            script = t / "essai.py"
            script.write_text(f"open({str(t / 'sortie' / 'a.json')!r}, 'w').write('{{}}')\n", encoding="utf-8")
            (t / "sortie").mkdir()
            ancien = lancer.JOURNAL, lancer.SUIVIS
            lancer.JOURNAL, lancer.SUIVIS = t / "executions.jsonl", (str(t / "sortie"),)
            try:
                self.assertEqual(lancer.lancer(str(script), ["x"]), 0)
            finally:
                lancer.JOURNAL, lancer.SUIVIS = ancien
            ligne = json.loads((t / "executions.jsonl").read_text(encoding="utf-8"))
            self.assertEqual((ligne["args"], ligne["code"], ligne["fichiers"]), (["x"], 0, 1))


if __name__ == "__main__":
    unittest.main()
