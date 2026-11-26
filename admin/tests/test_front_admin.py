"""python3 -m unittest discover -s admin/tests

Toute fiche du site se retrouve dans l'admin, sur les vraies données : par sa clé, dans son tableau, et par la recherche
(nom sans ponctuation, chemin ou URL de la fiche). Un lieu du site absent de l'admin ne peut plus passer inaperçu.
"""
import json
import subprocess
import sys
import unittest
from pathlib import Path

ICI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ICI))
import serveur  # noqa: E402

DIST = ICI.parent / "dist"
TABLES = {"mouillage", "port_marina"}  # les tableaux Mouillages et Ports et marinas


class FrontDansAdmin(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.etat = serveur.etat()
        cls.d = serveur.donnees.charger()
        cls.urls = {x["url"]: x for x in cls.etat["lieux"] if x["url"]}

    def test_chaque_fiche_a_son_lieu(self):
        cles = {x["k"] for x in self.etat["lieux"]}
        manquants = [u for k, u in self.d["chemins_lieux"].items() if k not in cles or u not in self.urls]
        self.assertEqual(manquants, [])

    def test_chaque_mouillage_et_port_est_dans_son_tableau(self):
        t = serveur.tableau()["lieux"]
        manquants = [self.d["chemins_lieux"][x["ext_key"]] for x in self.d["lieux"] if x["type"] in TABLES and x["ext_key"] not in t]
        self.assertEqual(manquants, [])

    def test_site_construit(self):
        """Les fiches du site construit (dist/) : une fiche retirée des données mais encore en ligne se voit ici."""
        index = DIST / "assets/recherche.json"
        if not index.exists():
            self.skipTest("site non construit")
        en_ligne = [i["u"] for i in json.loads(index.read_text(encoding="utf-8")) if i.get("f") and i["t"] != "zone"]
        absents = [u for u in en_ligne if u not in self.urls]
        self.assertEqual(absents, [], "fiches en ligne sans lieu dans l'admin : relancer « Mettre à jour le site »")

    def test_recherche_trouve_chaque_fiche(self):
        """norm() et les deux recherches de lieux (carte, tableaux), jouées par node depuis les scripts de l'admin."""
        if subprocess.run(["which", "node"], capture_output=True).returncode != 0:
            self.skipTest("node absent")
        harnais = r"""
const fs = require('fs');
const admin = fs.readFileSync(process.argv[1], 'utf8'), tableaux = fs.readFileSync(process.argv[2], 'utf8');
eval(admin.match(/^const norm = .*$/m)[0] + ';global.norm = norm;');
const ou = () => '';
const cribles = [admin, tableaux].map(s => eval('x => ' + s.match(/norm\((`\$\{x\.nom\}[^`]*`)\)\.includes\(q\)/)[1]));
const lieux = JSON.parse(fs.readFileSync(0, 'utf8')), perdus = [];
for (const x of lieux) {
  const slug = x.url.split('/').filter(Boolean).pop();
  for (const q of [x.nom, x.nom.replace(/[^\p{L}\p{N}]+/gu, ' '), slug, slug.replace(/-/g, ' '), x.url, 'http://localhost:8000' + x.url])
    cribles.forEach((c, i) => { if (!norm(c(x)).includes(norm(q))) perdus.push([['carte', 'tableaux'][i], q]); });
}
console.log(JSON.stringify(perdus));
"""
        lieux = [x for x in self.urls.values() if x["type"] in TABLES]
        sortie = subprocess.run(["node", "-e", harnais, str(ICI / "admin.js"), str(ICI / "tableaux.js")],
                                input=json.dumps(lieux), capture_output=True, text=True, check=True).stdout
        self.assertEqual(json.loads(sortie), [])


if __name__ == "__main__":
    unittest.main()
