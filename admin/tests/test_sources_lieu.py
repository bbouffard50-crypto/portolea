"""python3 -m unittest admin/tests/test_sources_lieu.py

Sources d'une fiche dans l'admin : la fiche, puis ses zones et son pays ; une adresse ajoutée est suivie par la surveillance
et gardée par l'inventaire ; retirer, ne plus suivre, suivre de nouveau.
"""
import csv
import shutil
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ICI = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ICI), str(ICI.parent / "etl")]
import sources_lieu  # noqa: E402
import sources_reference  # noqa: E402
import surveillance_sources  # noqa: E402

ZONES = {"GP": {"niveau": "pays", "nom": "Guadeloupe"}, "GP/ile:Les Saintes": {"niveau": "ile", "nom": "Les Saintes"}}
LIEUX = {"lieu/test": {"nom": "Anse Test"}}
ETAT = {"pages": {"https://exemple.org/port": {"vu": "2026-12-14", "code": 200, "prochain": "2026-12-28", "change": "2026-12-10"}},
        "changements": [{"date": "2026-12-10", "url": "https://exemple.org/port", "extraits": ["Tarif 2026 : 2 € le pied" * 30]}]}


class SourcesLieu(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.d)
        self.anciens = sources_lieu.SOURCES, sources_lieu.RECHERCHE
        self.addCleanup(lambda: setattr(sources_lieu, "SOURCES", self.anciens[0]) or setattr(sources_lieu, "RECHERCHE", self.anciens[1]))
        sources_lieu.SOURCES, sources_lieu.RECHERCHE = self.d / "s.csv", self.d / "r.csv"
        sources_lieu.ecrire_csv(sources_lieu.SOURCES, sources_lieu.COLONNES, [
            {"niveau": "pays", "cle": "GP", "nom": "Guadeloupe", "genre": "douane", "url": "https://douane.example/", "origine": "agents",
             "statut": "actif", "code": "200", "cite_le_lieu": "", "vu_le": "2026-12-14"},
            {"niveau": "ile", "cle": "GP/ile:Les Saintes", "nom": "Les Saintes", "genre": "tourisme", "url": "https://saintes.example/",
             "origine": "recherche", "statut": "actif", "code": "200", "cite_le_lieu": "", "vu_le": "2026-12-14"},
            {"niveau": "lieu", "cle": "lieu/autre", "nom": "Autre", "genre": "port", "url": "https://autre.example/", "origine": "osm",
             "statut": "actif", "code": "200", "cite_le_lieu": "oui", "vu_le": "2026-12-14"},
            {"niveau": "lieu", "cle": "lieu/test", "nom": "Anse Test", "genre": "port", "url": "https://exemple.org/port", "origine": "osm",
             "statut": "actif", "code": "200", "cite_le_lieu": "oui", "vu_le": "2026-12-14"}])
        sources_lieu.ecrire_csv(sources_lieu.RECHERCHE, sources_lieu.COLONNES_RECHERCHE, [
            {"niveau": "ile", "cle": "GP/ile:Les Saintes", "nom": "Les Saintes", "genre": "tourisme", "url": "https://saintes.example/",
             "justification": "office", "trouve_le": "2026-12-14"}])
        self.cles = ["lieu/test", "GP/ile:Les Saintes", "GP"]

    def agir(self, **e):
        return sources_lieu.agir({"cles": self.cles, **e}, ZONES, LIEUX, date(2026, 12, 18))["sources"]

    def test_fiche_puis_ile_puis_pays_avec_la_surveillance(self):
        s = sources_lieu.lire(self.cles, etat=ETAT)
        self.assertEqual([x["cle"] for x in s], self.cles)
        port = s[0]
        self.assertEqual((port["vu"], port["prochain"], port["change"]), ("2026-12-14", "2026-12-28", "2026-12-10"))
        self.assertEqual(port["changement"]["date"], "2026-12-10")
        self.assertEqual(len(port["changement"]["extrait"]), 300)
        self.assertIsNone(s[1]["vu"])

    def test_ajout_suivi_par_la_surveillance_et_garde_par_l_inventaire(self):
        s = self.agir(action="ajouter", cle="lieu/test", url="https://port-test.example/tarifs", genre="port")
        neuve = next(x for x in s if x["url"] == "https://port-test.example/tarifs")
        self.assertEqual((neuve["niveau"], neuve["statut"], neuve["origine"]), ("lieu", "valide", "recherche"))
        lignes = sources_lieu.lire_csv(sources_lieu.SOURCES)
        self.assertEqual(lignes, sorted(lignes, key=sources_lieu.rang))  # l'ordre de l'inventaire
        self.assertIn("https://port-test.example/tarifs", surveillance_sources.a_surveiller(lignes))  # relue au prochain passage
        r = sources_lieu.lire_csv(sources_lieu.RECHERCHE)[-1]  # relue par l'inventaire (D106)
        self.assertEqual((r["cle"], r["nom"], r["justification"], r["trouve_le"]), ("lieu/test", "Anse Test", sources_lieu.AJOUTEE, "2026-12-18"))
        self.assertEqual(sources_lieu.COLONNES, sources_reference.COLONNES)
        with self.assertRaisesRegex(ValueError, "déjà"):
            self.agir(action="ajouter", cle="lieu/test", url="https://port-test.example/tarifs/", genre="port")
        with open(sources_lieu.SOURCES, newline="", encoding="utf-8") as f:
            self.assertTrue(f.read().endswith("\r\n"))  # comme csv.DictWriter de l'inventaire

    def test_ajout_au_pays_et_refus(self):
        s = self.agir(action="ajouter", cle="GP", url="https://pays.example/", genre="evenements")
        self.assertIn(("pays", "https://pays.example/"), [(x["niveau"], x["url"]) for x in s])
        for e, motif in (({"cle": "inconnue"}, "inconnu"), ({"url": "ftp://x.example"}, "invalide"), ({"genre": "plage"}, "Genre")):
            with self.assertRaisesRegex(ValueError, motif):
                self.agir(**{"action": "ajouter", "cle": "lieu/test", "url": "https://x.example/", "genre": "port", **e})

    def test_ne_plus_suivre_puis_suivre(self):
        s = self.agir(action="ne_plus_suivre", cle="lieu/test", url="https://exemple.org/port")
        self.assertEqual(s[0]["statut"], "ecarte")
        self.assertNotIn("https://exemple.org/port", surveillance_sources.a_surveiller(sources_lieu.lire_csv(sources_lieu.SOURCES)))
        self.assertEqual(sources_reference.statut({"statut": "ecarte"}), "ecarte")  # l'inventaire garde la décision
        s = self.agir(action="suivre", cle="lieu/test", url="https://exemple.org/port")
        self.assertEqual(s[0]["statut"], "valide")

    def test_retirer_seulement_une_adresse_des_recherches(self):
        with self.assertRaisesRegex(ValueError, "Ne plus suivre"):
            self.agir(action="retirer", cle="lieu/test", url="https://exemple.org/port")
        s = self.agir(action="retirer", cle="GP/ile:Les Saintes", url="https://saintes.example/")
        self.assertNotIn("https://saintes.example/", [x["url"] for x in s])
        self.assertEqual(sources_lieu.lire_csv(sources_lieu.RECHERCHE), [])
        with open(sources_lieu.SOURCES, newline="", encoding="utf-8") as f:
            self.assertEqual(len(list(csv.DictReader(f))), 3)


if __name__ == "__main__":
    unittest.main()
