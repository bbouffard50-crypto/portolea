"""python3 -m unittest discover -s etl/tests

Calendrier événementiel (etl/calendrier.py) : contrôles, rattachement des lieux par distance, fusion sans défaire la relecture.
"""
import csv
import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "site"))
import evenements as ev  # noqa: E402  (site/evenements.py : lecture du CSV)

spec = importlib.util.spec_from_file_location("etl_evenements", Path(__file__).resolve().parent.parent / "calendrier.py")
etl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(etl)

CARRIACOU = "GD/archipel:Grenadines/ile:Carriacou"
LIEUX = [
    {"ext_key": "k/Tyrrel Bay", "zone_key": CARRIACOU, "type": "mouillage", "nom": "Tyrrel Bay", "lat": 12.4545, "lon": -61.4893},
    {"ext_key": "k/Hillsborough", "zone_key": CARRIACOU, "type": "mouillage", "nom": "Hillsborough Bay", "lat": 12.4836, "lon": -61.4595},
    {"ext_key": "k/Marigot", "zone_key": "LC/ile:Sainte-Lucie", "type": "mouillage", "nom": "Marigot Bay", "lat": 13.966, "lon": -61.024},
    {"ext_key": "k/Repere", "zone_key": CARRIACOU, "type": "poi", "nom": "Île", "lat": 12.48, "lon": -61.46},
]
D = {"lieux": LIEUX, "par_cle": {CARRIACOU: {}, "LC/ile:Sainte-Lucie": {}}}
REGATE = {"nom": "Carriacou Regatta", "genre": "regate", "zone": CARRIACOU, "lieux": [], "ville": "Hillsborough", "lat": 12.4836, "lon": -61.4595,
          "mois": [8, 7], "quand": "début août", "texte": "Courses de bateaux traditionnels.", "source": "x", "url": "https://x", "confiance": "haute"}


class Normaliser(unittest.TestCase):
    def test_lieux_par_distance_et_mois_tries(self):
        ligne = etl.normaliser(REGATE, D, LIEUX)
        self.assertEqual(ligne["lieux"], "k/Hillsborough;k/Tyrrel Bay")  # le plus proche d'abord, le repère et Sainte-Lucie exclus
        self.assertEqual(ligne["mois"], "7;8")
        self.assertEqual(ligne["id"], "gd/carriacou-regatta/hillsborough")
        self.assertEqual(ligne["relu"], "oui")

    def test_ecartes(self):
        self.assertIsNone(etl.normaliser(dict(REGATE, genre="kermesse"), D, LIEUX))
        self.assertIsNone(etl.normaliser(dict(REGATE, mois=[13]), D, LIEUX))
        self.assertIsNone(etl.normaliser(dict(REGATE, lat=48.8), D, LIEUX))  # hors des Antilles
        self.assertIsNone(etl.normaliser(dict(REGATE, zone="XX", lat=10.0, lon=-70.0), D, LIEUX))  # zone inconnue et aucun lieu proche
        self.assertEqual(etl.normaliser(dict(REGATE, confiance="faible"), D, LIEUX)["relu"], "non")

    def test_zone_deduite_du_lieu(self):
        self.assertEqual(etl.normaliser(dict(REGATE, zone=None), D, LIEUX)["zone"], CARRIACOU)


class Fusionner(unittest.TestCase):
    def test_le_fondateur_garde_ses_colonnes(self):
        ancienne = dict(etl.normaliser(REGATE, D, LIEUX), texte="Texte relu par le fondateur", relu="non", url="")
        nouvelle = etl.normaliser(dict(REGATE, texte="Nouveau texte", lieux=["k/Marigot"]), D, LIEUX)
        nouvelle["lieux"] = "k/Marigot"
        lignes = etl.fusionner([ancienne], [nouvelle])
        self.assertEqual(len(lignes), 1)
        self.assertEqual(lignes[0]["texte"], "Texte relu par le fondateur")
        self.assertEqual(lignes[0]["relu"], "non")
        self.assertEqual(lignes[0]["url"], "https://x")  # colonne vide complétée
        self.assertEqual(lignes[0]["lieux"], "k/Hillsborough;k/Tyrrel Bay;k/Marigot")

    def test_run_ecrit_un_csv_lisible(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "a.json"
            src.write_text(__import__("json").dumps([REGATE, dict(REGATE, genre="?")]), encoding="utf-8")
            csv_ = Path(tmp) / "evenements.csv"
            with mock.patch.object(etl.donnees, "charger", return_value=D):
                lignes, ecartes = etl.run([str(src)], csv_)
                lignes2, _ = etl.run([], csv_)  # idempotent
            self.assertEqual(len(lignes), 1)
            self.assertEqual(ecartes, ["Carriacou Regatta"])
            self.assertEqual(lignes, lignes2)
            with open(csv_, newline="", encoding="utf-8") as f:
                self.assertEqual(csv.DictReader(f).fieldnames, ev.COLONNES)
            lus = ev.lire(csv_)
            self.assertEqual(lus[0]["mois"], [7, 8])
            self.assertEqual(ev.par_lieu(lus)["k/Tyrrel Bay"][0]["nom"], "Carriacou Regatta")
            self.assertEqual(ev.publics(lus, {"k/Hillsborough": "/fr/h/"})[0]["u"], "/fr/h/")
            self.assertEqual(ev.quand_court([7, 8]), "juil.–août")
            self.assertEqual(ev.quand_court([1, 4, 7]), "janv., avr., juil.")
