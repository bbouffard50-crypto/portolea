"""python3 -m unittest tests.test_croisieres_reference  (depuis site/)

Croisières de référence (décision du 29/12/2026) : `data/raw/passages/croisieres-reference.csv` garde chaque programme
public entier (une entrée par nuit). Le test vérifie les colonnes, que chaque clé d'`escales` est un lieu du moteur
d'itinéraire (ou `MER` / `?`), que `nuits` égale le nombre d'entrées et que `escales_texte` a le même nombre d'entrées.
Les lignes `ecarte-<site>` (source écartée) n'ont ni escales ni nuits.
"""
import csv
import sys
import unittest
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent))
import donnees  # noqa: E402
import itineraire_donnees  # noqa: E402

CSV = ICI.parent.parent / "data" / "raw" / "passages" / "croisieres-reference.csv"
COLONNES = ["id", "operateur", "url", "genre", "depart", "retour", "nuits", "skipper", "nuit_en_mer",
            "escales", "escales_texte", "bassin", "releve_le", "notes"]
SEP = " ; "


def lignes():
    with CSV.open(encoding="utf-8", newline="") as f:
        lecteur = csv.DictReader(f)
        return lecteur.fieldnames, list(lecteur)


class CroisieresReference(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.colonnes, cls.lignes = lignes()
        D, _ = itineraire_donnees.construire(donnees.charger())
        cls.cles = {l["k"] for l in D["lieux"]}

    def programmes(self):
        return [l for l in self.lignes if not l["id"].startswith("ecarte-")]

    def test_colonnes(self):
        self.assertEqual(self.colonnes, COLONNES)

    def test_au_moins_douze_programmes(self):
        self.assertGreaterEqual(len(self.programmes()), 12)
        self.assertEqual(len({l["id"] for l in self.lignes}), len(self.lignes), "identifiants uniques")

    def test_cles_des_escales(self):
        for l in self.programmes():
            for cle in l["escales"].split(SEP):
                self.assertTrue(cle in ("MER", "?") or cle in self.cles, f"{l['id']} : clé inconnue « {cle} »")
            for cle in (l["depart"], l["retour"]):
                self.assertIn(cle, self.cles, f"{l['id']} : port inconnu « {cle} »")

    def test_nuits_egales_aux_escales(self):
        for l in self.programmes():
            n = int(l["nuits"])
            self.assertTrue(7 <= n <= 15, f"{l['id']} : {n} nuits")
            self.assertEqual(n, len(l["escales"].split(SEP)), l["id"])
            self.assertEqual(n, len(l["escales_texte"].split(SEP)), l["id"])

    def test_valeurs(self):
        for l in self.programmes():
            self.assertIn(l["genre"], ("loueur", "cabine", "journal"), l["id"])
            self.assertIn(l["skipper"], ("pro", "non"), l["id"])
            self.assertIn(l["nuit_en_mer"], ("oui", "non"), l["id"])
            self.assertEqual(l["bassin"], "antilles", l["id"])
            self.assertTrue(l["url"].startswith("https://"), l["id"])
            self.assertEqual("?" in l["escales"].split(SEP), "?" in l["notes"], f"{l['id']} : un « ? » se justifie dans notes")

    def test_sources_ecartees(self):
        for l in self.lignes:
            if l["id"].startswith("ecarte-"):
                self.assertEqual((l["escales"], l["nuits"]), ("", ""), l["id"])
                self.assertTrue(l["notes"], l["id"])


if __name__ == "__main__":
    unittest.main()
