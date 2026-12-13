"""Identifiants stables des lieux (D103) : site/lieux_ids.py, alias, attributs des fiches, lectures des scripts par lieu_id.
Sans construction du site."""
import csv
import re
import sys
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest import mock

ICI = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ICI))
import donnees  # noqa: E402
import lieux_ids  # noqa: E402
import panneau_avis  # noqa: E402

ASSETS = ICI / "assets"


def avec_alias(lignes):
    """lieux_ids.alias() lu depuis un fichier temporaire de lignes (cle, origine)."""
    f = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8", newline="")
    w = csv.writer(f)
    w.writerow(["cle", "origine"])
    w.writerows(lignes)
    f.close()
    lieux_ids.alias.cache_clear()
    return mock.patch.object(lieux_ids, "ALIAS", Path(f.name))


class Identifiants(unittest.TestCase):
    def tearDown(self):
        lieux_ids.alias.cache_clear()

    def test_deterministe_et_uuid(self):
        i = lieux_ids.identifiant("caraibes-gps/4.14/Wallilabou Bay")
        self.assertEqual(i, lieux_ids.identifiant("caraibes-gps/4.14/Wallilabou Bay"))
        self.assertEqual(uuid.UUID(i).version, 5)
        # Valeur figée : changer l'espace de noms changerait l'identifiant de tous les lieux en base.
        self.assertEqual(i, "b4387f02-b05b-5233-a135-641640f6f422")

    def test_alias_garde_l_identifiant_meme_en_chaine(self):
        avant = lieux_ids.identifiant("guides/a.md/Anse")
        with avec_alias([("osm/n9", "guides/b.md/Anse"), ("guides/b.md/Anse", "guides/a.md/Anse")]):
            self.assertEqual(lieux_ids.identifiant("osm/n9"), avant)
            self.assertEqual(lieux_ids.identifiant("guides/b.md/Anse"), avant)

    def test_alias_en_boucle_refuse(self):
        with avec_alias([("a/1", "b/2"), ("b/2", "a/1")]):
            with self.assertRaises(ValueError):
                lieux_ids.alias()

    def test_lieux_des_sources_ont_des_identifiants_uniques(self):
        lieux = donnees.imp.load()[1]
        ids = [lieux_ids.identifiant(x["ext_key"]) for x in lieux]
        self.assertEqual(len(ids), len(set(ids)))

    def test_fichier_d_alias_coherent(self):
        cles = {x["ext_key"] for x in donnees.imp.load()[1]}
        with open(lieux_ids.ALIAS, encoding="utf-8", newline="") as f:
            r = csv.DictReader(f)
            self.assertEqual(r.fieldnames, ["cle", "origine"])
            for ligne in r:
                self.assertIn(ligne["cle"], cles, "un alias vise une clé actuelle des sources")
                self.assertNotIn(ligne["origine"], cles, "l'ancienne clé ne doit plus être un lieu : deux lieux auraient le même identifiant")


class Pages(unittest.TestCase):
    def test_panneau_d_avis_porte_l_identifiant(self):
        cle = "caraibes-gps/4.14/Wallilabou Bay"
        h = panneau_avis.html("Wallilabou", cle, "mouillage", config={"url": "https://x.supabase.co", "cle": "k"})
        self.assertIn(f'data-lieu-id="{lieux_ids.identifiant(cle)}"', h)

    def test_bouton_enregistrer_porte_l_identifiant(self):
        source = (ICI / "page_lieu.py").read_text(encoding="utf-8")
        self.assertIn('data-lieu-id="{lieux_ids.identifiant(lieu["ext_key"])}"', source)


class Scripts(unittest.TestCase):
    def test_lectures_par_identifiant_ecritures_par_cle(self):
        avis = (ASSETS / "avis.js").read_text(encoding="utf-8")
        compte = (ASSETS / "compte.js").read_text(encoding="utf-8")
        lectures = re.findall(r"/rest/v1/(?:avis|photos|lieux_sauvegardes)\?[^']*", avis)
        self.assertTrue(lectures)
        for url in lectures:
            self.assertNotIn("ext_key=eq.", url, url)
        self.assertEqual(len(re.findall(r"lieu_id=eq\.", avis)), 5)
        self.assertIn("corps: { liste_id: id, ext_key: cle }", avis)       # la base déduit lieu_id de la clé
        self.assertIn("lieu_inconnu", avis)
        self.assertNotIn("ext_key=eq.", compte)
        self.assertIn("lieux(ext_key,nom)", compte)


if __name__ == "__main__":
    unittest.main()
