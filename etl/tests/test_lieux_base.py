"""Table des lieux en base (D103) : etl/lieux_base.py (lignes, SQL du chargement initial, envoi) et export des avis par la
clé actuelle du lieu (etl/avis_membres.py). Sans réseau : les appels à Supabase sont simulés."""
import sys
import unittest
from pathlib import Path
from unittest import mock

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "etl"))
sys.path.insert(0, str(RACINE / "site"))
import avis_membres  # noqa: E402
import lieux_base  # noqa: E402
import lieux_ids  # noqa: E402


def lieu(cle, nom="Anse", statut="publie", lat=14.5, lon=-61.1):
    return {"ext_key": cle, "nom": nom, "type": "mouillage", "zone_key": f"MQ/ile:Martinique", "lat": lat, "lon": lon,
            "statut_publication": statut}


class Lignes(unittest.TestCase):
    def test_colonnes_identifiant_pays_actif(self):
        rows = lieux_base.lignes([lieu("g/2/B", statut="archive", lat=None, lon=None), lieu("g/1/A")])
        self.assertEqual([r["ext_key"] for r in rows], ["g/1/A", "g/2/B"])
        self.assertEqual(rows[0], {"id": lieux_ids.identifiant("g/1/A"), "ext_key": "g/1/A", "nom": "Anse", "type": "mouillage",
                                   "pays": "MQ", "lat": 14.5, "lon": -61.1, "actif": True})
        self.assertFalse(rows[1]["actif"])

    def test_deux_cles_meme_identifiant_refuse(self):
        with mock.patch.object(lieux_ids, "identifiant", return_value="meme"):
            with self.assertRaises(SystemExit):
                lieux_base.lignes([lieu("a/1"), lieu("b/2")])

    def test_sources_reelles(self):
        rows = lieux_base.lignes()
        self.assertGreater(len(rows), 1000)
        self.assertTrue(all(len(r["pays"]) == 2 and r["pays"].isupper() for r in rows))
        self.assertTrue(all(1 <= len(r["nom"]) <= 200 and 3 <= len(r["ext_key"]) <= 200 for r in rows))


class Sql(unittest.TestCase):
    def test_guillemets_null_booleens(self):
        s = lieux_base.sql(lieux_base.lignes([lieu("g/1/L'Anse", nom="L'Anse d'Arlet", lat=None, lon=None)]))
        self.assertIn("'g/1/L''Anse', 'L''Anse d''Arlet', 'mouillage', 'MQ', NULL, NULL, true)", s)
        self.assertTrue(s.startswith("INSERT INTO lieux (id, ext_key, nom, type, pays, lat, lon, actif) VALUES\n"))
        self.assertTrue(s.endswith(");\n"))


class Envoi(unittest.TestCase):
    def test_upsert_puis_inactifs_par_lots(self):
        rows = lieux_base.lignes([lieu("g/1/A")])
        anciens = [{"id": f"{n:08d}-0000-5000-8000-000000000000"} for n in range(150)] + [{"id": rows[0]["id"]}]
        appels = []

        def appeler(methode, chemin, config, corps=None, prefer=None):
            appels.append((methode, chemin, corps, prefer))
            if methode == "GET":
                return anciens[:1000] if "offset=0" in chemin else []
            return None
        with mock.patch.object(lieux_base, "appeler", appeler):
            partis = lieux_base.envoyer(rows, {"url": "u", "cle": "k"})
        self.assertEqual(partis, 150)
        self.assertEqual(appels[0], ("POST", "/rest/v1/lieux?on_conflict=id", rows, "resolution=merge-duplicates,return=minimal"))
        patchs = [a for a in appels if a[0] == "PATCH"]
        self.assertEqual(len(patchs), 2, "lots de 100 identifiants")
        self.assertTrue(all(a[2] == {"actif": False} for a in patchs))
        self.assertNotIn(rows[0]["id"], "".join(a[1] for a in patchs), "un lieu des sources reste actif")


class ExportAvis(unittest.TestCase):
    def test_cle_actuelle_du_lieu(self):
        avis = [{"id": 1, "ext_key": "guides/a.md/Anse", "lieux": {"ext_key": "osm/n9"}, "note": 4, "visite": "2026-11-01",
                 "cree_le": "2026-11-20", "membre_id": None, "criteres": {}, "conditions": {}, "faits": {}},
                {"id": 2, "ext_key": "disparu/x", "lieux": None, "note": 3, "visite": None, "cree_le": "2026-11-21",
                 "membre_id": None, "criteres": {}, "conditions": {}, "faits": {}}]
        rows = avis_membres.lignes(avis, {})
        self.assertEqual({r["id"]: r["lieu"] for r in rows}, {1: "osm/n9", 2: "disparu/x"})


if __name__ == "__main__":
    unittest.main()
