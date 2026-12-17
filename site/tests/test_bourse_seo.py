"""python3 -m unittest tests.test_bourse_seo  (depuis site/)

Bourse aux équipiers, lot 8 (D120 § 3.2, § 3.4) : segments d'adresse traduits (/en/crew/…), pages par trajet et par port de
départ depuis l'instantané (ouvertes aux moteurs à partir de trois annonces), bloc « Embarquer ici » des fiches.
"""
import json
import os
import sys
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent))
import i18n  # noqa: E402
import page_lieu  # noqa: E402
import page_trajets  # noqa: E402

LIEUX = {"k/marin": {"nom": "Le Marin, Martinique", "lat": 14.47, "lon": -60.87}, "k/bequia": {"nom": "Admiralty Bay", "lat": 13.0, "lon": -61.24},
         "k/rodney": {"nom": "Rodney Bay", "lat": None, "lon": None}}
CHEMINS = {"k/marin": "/fr/antilles/martinique/le-marin/", "k/bequia": "/fr/antilles/bequia/admiralty-bay/", "k/rodney": "/fr/antilles/sainte-lucie/rodney-bay/"}


def annonce(i, d="k/marin", r="k/bequia", fin="2027-01-20", statut="publiee"):
    return {"id": i, "sens": "equipiers", "depart_cle": d, "arrivee_cle": r, "date_debut": "2027-01-10", "date_fin": fin, "places": 2,
            "statut": statut, "cree_le": "2026-12-01T00:00:00Z"}


class Segments(unittest.TestCase):
    def test_traduire_chemin(self):
        self.assertEqual(i18n.traduire_chemin("/fr/equipiers/annonce/12-a--b/", "en", {}), "/en/crew/annonce/12-a--b/")
        self.assertEqual(i18n.traduire_chemin("/fr/regates/mango-bowl/", "de", {}), "/de/regatten/mango-bowl/")
        self.assertEqual(i18n.traduire_chemin("/fr/emplois-en-mer/", "es", {}), "/es/trabajo-en-barco/")
        self.assertEqual(i18n.traduire_chemin("/fr/equipiers/", "fr", {}), "/fr/equipiers/")
        self.assertEqual(i18n.traduire_chemin("/fr/equipiersx/", "en", {}), "/en/equipiersx/")  # pas un préfixe de rubrique
        self.assertEqual(i18n.prefixe("equipiers", "pl"), "/pl/zaloga/")

    def test_segments_uniques(self):
        for lg in i18n.AUTRES:
            pris = [i18n.prefixe(fr, lg) for fr in i18n.PREFIXES_TRADUITS] + [f"/{lg}/{t[lg]}/" for t in i18n.PAGES_TRADUITES.values() if lg in t]
            self.assertEqual(len(pris), len(set(pris)), lg)

    def test_gabarit(self):
        gabarit = (ICI.parent / "pages/gabarit.html").read_text(encoding="utf-8")
        self.assertIn('<meta name="portolea-chemins" content="/fr/equipiers/ /fr/regates/ /fr/emplois-en-mer/">', gabarit)
        self.assertIn("var BASES = ['equipiers', 'regates', 'missions'];", (ICI.parent / "assets/site.js").read_text(encoding="utf-8"))


class Italien(unittest.TestCase):
    """Lot 9 : l'italien, langue partielle, pour la bourse seulement (validation du 16/12, Q1)."""
    def test_partielle(self):
        self.assertIn("it", i18n.LANGUES)
        self.assertEqual(i18n.PARTIELLES["it"], ("equipiers", "regates", "emplois-en-mer", "bateau-stop", "convoyage-bateau"))
        self.assertNotIn("it", i18n.COMPLETES)
        self.assertTrue(i18n.couvre("/fr/equipiers/annonce/", "it"))
        self.assertTrue(i18n.couvre("/fr/regates/mango-bowl/", "it"))
        self.assertFalse(i18n.couvre("/fr/antilles/martinique/", "it"))
        self.assertFalse(i18n.couvre("/fr/", "it"))
        self.assertTrue(i18n.couvre("/fr/antilles/", "en"))
        self.assertEqual(i18n.correspondances({}, "it"), {})  # ni zones ni fiches en italien
        self.assertEqual(i18n.traduire_chemin("/fr/emplois-en-mer/mission/", "it", {}), "/it/lavoro-in-barca/mission/")

    def test_selecteur(self):
        """La langue partielle ne paraît que sur les pages qui ont leur version italienne."""
        lien = '<li><a href="/it/" lang="it" hreflang="it">Italiano</a></li>'
        self.assertNotIn("Italiano", i18n.bascule(lien, "fr", {"fr": "/fr/antilles/"}, {"/fr/", "/en/"}))
        self.assertIn('href="/it/equipaggi/"', i18n.bascule(lien, "fr", {"fr": "/fr/equipiers/", "it": "/it/equipaggi/"}, {"/fr/"}))

    def test_glossaire_et_traduire(self):
        import csv
        with open(ICI.parent.parent / "data/traductions/glossaire.csv", encoding="utf-8") as f:
            lignes = list(csv.DictReader(f))
        self.assertTrue(all(x["it"] for x in lignes))
        self.assertIn('"it": "italien"', (ICI.parent.parent / "etl/traduire.py").read_text(encoding="utf-8"))


class Trajets(unittest.TestCase):
    def pages(self, annonces):
        return {p["chemin"]: p for p in page_trajets.construire(annonces, LIEUX, CHEMINS, date(2026, 12, 16))}

    def test_seuil(self):
        p = self.pages([annonce(1), annonce(2), annonce(3, fin="2026-12-01", statut="pourvue"), annonce(4, d="k/bequia", r="k/marin")])
        trajet = p["fr/equipiers/trajets/le-marin--admiralty-bay/index.html"]
        self.assertFalse(trajet["noindex"])  # trois annonces sur douze mois
        self.assertTrue(p["fr/equipiers/trajets/admiralty-bay--le-marin/index.html"]["noindex"])
        self.assertIn("Le Marin → Admiralty Bay", trajet["titre"])
        self.assertIn("91 milles", trajet["contenu"])
        self.assertIn('href="/fr/antilles/bequia/admiralty-bay/"', trajet["contenu"])
        self.assertIn("(passée)", trajet["contenu"])
        self.assertLess(trajet["contenu"].index("/annonce/1/"), trajet["contenu"].index("/annonce/3/"))  # ouvertes d'abord
        self.assertEqual(json.loads(trajet["json_ld"])["@graph"][-1]["numberOfItems"], 3)
        self.assertFalse(p["fr/equipiers/depart/le-marin/index.html"]["noindex"])

    def test_sans_fiche_ni_position(self):
        p = self.pages([annonce(1, r="k/inconnu"), annonce(2, d="k/rodney")])
        self.assertEqual(sorted(p), ["fr/equipiers/depart/rodney-bay/index.html", "fr/equipiers/trajets/rodney-bay--admiralty-bay/index.html"])
        self.assertNotIn("milles", p["fr/equipiers/trajets/rodney-bay--admiralty-bay/index.html"]["contenu"])

    def test_instantane_hors_ligne(self):
        with mock.patch.dict(os.environ, {"PORTOLEA_BOURSE_INSTANTANE": ""}):
            self.assertEqual(page_trajets.instantane(), [])
        self.assertNotIn("texte", page_trajets.CHAMPS.split(","))
        self.assertNotIn("auteur", page_trajets.CHAMPS.split(","))


class Embarquer(unittest.TestCase):
    def test_bloc(self):
        html = page_lieu.bloc_embarquer({"type": "port_marina", "ext_key": "k/marin", "nom": "Le Marin, Martinique"})
        self.assertIn('data-embarquer="k/marin"', html)
        self.assertIn('data-embarquer-nom="Le Marin"', html)
        self.assertNotIn("Le Marin<", html)  # texte identique sur toutes les fiches : une seule traduction
        self.assertEqual(page_lieu.bloc_embarquer({"type": "plongee", "ext_key": "x", "nom": "x"}), "")


if __name__ == "__main__":
    unittest.main()
