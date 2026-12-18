"""python3 -m unittest tests.test_bourse_regates  (depuis site/)

Bourse aux équipiers, lot 6 (D120) : migration 033 (régate, postes, jauge), pages /fr/regates/ ouvertes aux moteurs avec
SportsEvent seulement si la prochaine édition est datée, formulaire de publication. Base : db/essais/033_pglite.mjs.
"""
import json
import re
import sys
import unittest
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent))
import page_equipiers  # noqa: E402
import page_regates  # noqa: E402

RACINE = ICI.parent.parent
M033 = (RACINE / "db/migrations/033_annonces_regates.sql").read_text(encoding="utf-8")
JS = (ICI.parent / "assets/equipiers.js").read_text(encoding="utf-8")
EV = {"genre": "regate", "lieux": ["k/1"], "mois": [3], "quand": "fin mars", "ville": "Bequia", "lat": 13.0, "lon": -61.2,
      "texte": "Régate de Pâques.", "conseil": ""}


class Migration(unittest.TestCase):
    def test_forme(self):
        self.assertTrue(M033.startswith("-- 033") and M033.rstrip().endswith("COMMIT;"))
        self.assertTrue((RACINE / "db/essais/033_pglite.mjs").exists())

    def test_postes_communs(self):
        sql = re.findall(r"'(\w+)'", re.search(r"postes <@ ARRAY\[([^\]]*)\]", M033).group(1))
        self.assertEqual(sql, [k for k, _ in page_equipiers.POSTES_REGATE])
        for k in sql:
            self.assertIn(f"{k}:", JS)

    def test_vue_garde_029(self):
        """CREATE OR REPLACE VIEW : les colonnes de 029 dans le même ordre, les nouvelles à la fin."""
        m029 = (RACINE / "db/migrations/029_annonces.sql").read_text(encoding="utf-8")
        avant = m029[m029.index("CREATE VIEW annonces_publiques AS"):m029.index("FROM annonces a", m029.index("CREATE VIEW annonces_publiques"))]
        apres = M033[M033.index("VIEW annonces_publiques AS"):M033.index("FROM annonces a")]
        self.assertTrue(apres.replace("VIEW annonces_publiques AS", "").strip().startswith(avant.replace("CREATE VIEW annonces_publiques AS", "").strip().rstrip()))
        self.assertTrue(apres.rstrip().endswith("a.regate, a.postes, a.jauge_kg"))


class Pages(unittest.TestCase):
    def test_pages(self):
        liste = [dict(EV, id="vc/bequia-easter-regatta/admiralty-bay", nom="Bequia Easter Regatta", prochaine="2099-03-26/2099-03-29"),
                 dict(EV, id="lc/mango-bowl/rodney-bay", nom="Mango Bowl", prochaine="", genre="course_au_large"),
                 dict(EV, id="lc/carnaval/castries", nom="Carnaval", genre="carnaval", prochaine="")]
        pages = page_regates.construire({"k/1": "/fr/bequia/admiralty-bay/"}, {"k/1": "Admiralty Bay"}, liste)
        self.assertEqual([p["chemin"] for p in pages], ["fr/regates/index.html", "fr/regates/bequia-easter-regatta/index.html", "fr/regates/mango-bowl/index.html"])
        self.assertFalse(any(p["noindex"] for p in pages))
        graphe = lambda p: [n["@type"] for n in json.loads(p["json_ld"])["@graph"]]  # noqa: E731
        self.assertIn("SportsEvent", graphe(pages[1]))
        self.assertNotIn("SportsEvent", graphe(pages[2]))  # pas de date : pas de balisage
        self.assertNotIn("AggregateRating", pages[1]["json_ld"])
        html = pages[1]["contenu"]
        self.assertIn('data-regate="vc/bequia-easter-regatta/admiralty-bay"', html)
        self.assertIn('href="/fr/bequia/admiralty-bay/"', html)
        self.assertIn("regate=vc/bequia-easter-regatta/admiralty-bay&amp;sens=equipiers&amp;depart=k/1", html)

    def test_slugs_uniques_et_formulaire(self):
        evs = page_regates.regates()
        self.assertGreater(len(evs), 10)
        for ev in evs:
            self.assertRegex(ev["id"], r"^[a-z0-9-]+(/[a-z0-9-]+){1,3}$")  # le CHECK de 033
        publier = page_equipiers.publier({"url": "u", "cle": "c"})
        self.assertIn('name="regate"', publier)
        self.assertIn(f'value="{evs[0]["id"]}"', publier)
        self.assertIn("jamais un critère sur la personne", publier)


if __name__ == "__main__":
    unittest.main()
