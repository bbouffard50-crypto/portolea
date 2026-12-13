"""python3 -m unittest admin/tests/test_publications.py

Vue « Publications » (D095) : le bouton « Mettre en production » ne s'allume que si la recette du commit de dev est verte.
"""
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ICI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ICI))
import publications as p  # noqa: E402

DEV = {"sha": "a" * 40, "court": "aaaaaaa"}
PROD = {"sha": "b" * 40, "court": "bbbbbbb"}
VERT = {"fichier": "2026-12-07-aaaaaaa.md", "verdict": "VERT"}
RUN = {"id": 1, "name": "Promouvoir en production", "status": "in_progress", "conclusion": None, "event": "push",
       "created_at": "2026-12-07T20:00:00Z", "run_started_at": "2026-12-07T20:00:05Z", "updated_at": "2026-12-07T20:01:00Z",
       "head_sha": "a" * 40, "html_url": "https://github.com/x/y/actions/runs/1"}


class Garde(unittest.TestCase):
    def test_pret_seulement_avec_une_recette_verte(self):
        self.assertEqual(p.blocages(DEV, PROD, VERT, []), [])
        self.assertIn("pas faite", p.blocages(DEV, PROD, None, [])[0])
        self.assertIn("pas verte", p.blocages(DEV, PROD, {**VERT, "verdict": "ROUGE"}, [])[0])
        self.assertIn("pas verte", p.blocages(DEV, PROD, {**VERT, "verdict": None}, [])[0])

    def test_rien_a_promouvoir(self):
        self.assertEqual(len(p.blocages(DEV, DEV, VERT, [])), 1)
        self.assertEqual(len(p.blocages(None, PROD, VERT, [])), 1)

    def test_dev_en_retard_sur_la_production(self):  # dev déjà contenu dans prod : pas de recette réclamée
        self.assertIn("contient déjà", p.blocages(DEV, PROD, None, [], [])[0])
        self.assertIn("pas faite", p.blocages(DEV, PROD, None, [], [{"court": "aaaaaaa"}])[0])

    def test_attendre_une_publication_de_prod_en_cours(self):
        self.assertIn("attendre", p.blocages(DEV, PROD, VERT, [p.resumer(RUN)])[0])
        self.assertEqual(p.blocages(DEV, PROD, VERT, [p.resumer({**RUN, "name": "Déployer dev"})]), [])
        self.assertEqual(p.blocages(DEV, PROD, VERT, [p.resumer({**RUN, "status": "completed", "conclusion": "failure"})]), [])

    def test_github_muet_ne_leve_pas_la_garde(self):
        self.assertEqual(p.blocages(DEV, PROD, VERT, None), [])
        self.assertTrue(p.blocages(DEV, PROD, None, None))

    def test_le_serveur_refuse_sans_rien_pousser(self):
        pousses, mesurer, git = [], p.mesurer, p.git
        p.git = lambda *a, **k: pousses.append(a) or ""
        try:
            etat = {"a_jour": True, "blocages": ["La recette n'est pas faite."], "dev": {"commit": DEV}}
            p.mesurer = lambda **k: etat
            self.assertRaises(ValueError, p.promouvoir, {"sha": DEV["sha"]})  # recette absente
            etat["blocages"] = []
            self.assertRaises(ValueError, p.promouvoir, {"sha": PROD["sha"]})  # dev a changé depuis l'affichage
            etat["a_jour"] = False
            self.assertRaises(ValueError, p.promouvoir, {"sha": DEV["sha"]})  # GitHub muet
            self.assertEqual(pousses, [])
            etat["a_jour"] = True
            self.assertEqual(p.promouvoir({"sha": DEV["sha"]})["commit"], "aaaaaaa")
            self.assertEqual(pousses[-1][-1], "a" * 40 + ":refs/heads/promouvoir")
        finally:
            p.mesurer, p.git = mesurer, git

    def test_verdict(self):
        self.assertEqual(p.verdict("# Recette\n\n**VERDICT : VERT** : aucun défaut"), "VERT")
        self.assertEqual(p.verdict("**VERDICT : ROUGE (passage incomplet)**"), "ROUGE")
        self.assertIsNone(p.verdict("Recette en cours"))

    def test_proces_verbal_du_commit(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "2026-12-04-aaaaaaa.md").write_text("**VERDICT : ROUGE** : 2 défauts", encoding="utf-8")
            (d / "2026-12-07-aaaaaaa.md").write_text("# Recette\n**VERDICT : VERT** : rien", encoding="utf-8")
            (d / "2026-12-07-ccccccc.md").write_text("**VERDICT : VERT**", encoding="utf-8")
            self.assertEqual(p.recette("a" * 40, d)["verdict"], "VERT")  # le dernier passage compte
            self.assertEqual(p.recette("a" * 40, d)["fichier"], "2026-12-07-aaaaaaa.md")
            self.assertIsNone(p.recette("d" * 40, d))


class Lecture(unittest.TestCase):
    def test_execution(self):
        r = p.resumer(RUN)
        self.assertEqual((r["etat"], r["cible"], r["fin"], r["commit"], r["par"]), ("en cours", "prod", None, "aaaaaaa", "l'admin"))
        self.assertEqual(p.resumer({**RUN, "status": "queued"})["etat"], "en file")
        self.assertIsNone(p.resumer({**RUN, "event": "workflow_dispatch"})["commit"])
        self.assertEqual(p.resumer({**RUN, "status": "completed", "conclusion": "success"})["etat"], "réussi")
        # run-name de promouvoir.yml : le commit promu au bout du nom, lancée à la main comme par le bouton
        titre = {**RUN, "name": "Promouvoir en production f181472a9cb3", "event": "workflow_dispatch"}
        self.assertEqual((p.resumer(titre)["nom"], p.resumer(titre)["commit"]), ("Promouvoir en production", "f181472"))
        self.assertIn("attendre", p.blocages(DEV, PROD, VERT, [p.resumer(titre)])[0])

    def test_workflows_suivis_existent(self):
        noms = {re.search(r"^name: (.+)$", f.read_text(encoding="utf-8"), re.M).group(1).strip()
                for f in (ICI.parent / ".github/workflows").glob("*.yml")}
        self.assertEqual(set(p.WORKFLOWS) - noms, set())

    def test_le_bouton_a_son_declencheur(self):
        w = (ICI.parent / ".github/workflows/promouvoir.yml").read_text(encoding="utf-8")
        self.assertIn("branches: [promouvoir]", w)
        self.assertIn("github.sha", w)  # le commit poussé, pas celui de dev à l'heure du workflow

    def test_ecart_entre_deux_commits(self):
        with tempfile.TemporaryDirectory() as d:
            g = lambda *a: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=d, check=True, capture_output=True)
            g("init", "-q")
            for n in ("un", "deux", "trois"):
                g("commit", "-q", "--allow-empty", "-m", n)
            self.assertEqual([x["titre"] for x in p.ecart("HEAD~2", "HEAD", racine=d)], ["trois", "deux"])
            self.assertEqual(p.ecart("HEAD", "HEAD", racine=d), [])
            self.assertEqual(p.commit("HEAD", racine=d)["titre"], "trois")
            self.assertIsNone(p.commit("inconnu", racine=d))


class Page(unittest.TestCase):
    def test_la_page_porte_les_reperes_du_script(self):
        page = (ICI / "index.html").read_text(encoding="utf-8")
        for repere in set(re.findall(r"\$\('([\w-]+)'\)", (ICI / "publications.js").read_text(encoding="utf-8"))):
            self.assertIn(f'id="{repere}"', page)


if __name__ == "__main__":
    unittest.main()
