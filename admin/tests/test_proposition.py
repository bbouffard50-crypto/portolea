"""Lieu proposé → fiche (D077) : détails du membre dans les colonnes du fondateur, agent de complétion lancé depuis l'admin."""
import csv
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent))
import proposition  # noqa: E402

CLE = "admin/essai-proposition"
MOUILLAGE = {"faits": {"fond": ["sable", "herbier"], "profondeur": "3–6", "inconnu": "x"}, "criteres": {"abri_vent": "tous_temps"},
             "conditions": {"vent": "fort"}, "services": ["restaurant", "pas_un_service"]}


def lire(chemin):
    with chemin.open(encoding="utf-8") as f:
        return {r["lieu"]: r for r in csv.DictReader(f)}


class Valeurs(unittest.TestCase):
    def test_mouillage(self):
        v = proposition.valeurs("mouillage", MOUILLAGE)
        self.assertEqual(v["fond"], "sable;herbier")
        self.assertEqual(v["profondeur"], "3–6")
        self.assertEqual(v["svc_restaurant"], "sur_place")
        for absent in ("inconnu", "vent", "svc_pas_un_service"):
            self.assertNotIn(absent, v)  # hors grille, ou condition du jour : pas sur la fiche

    def test_port_et_quai(self):
        self.assertEqual(proposition.valeurs("port_marina", {"port": {"vhf": "16", "telephone": "+596", "places": 12.0, "tirant_m": 2.5}}),
                         {"vhf": "16", "places_visiteurs": "12", "tirant_poste": "2.5"})
        self.assertEqual(proposition.valeurs("port_marina", {"port": {"genre": "quai"}}), {"nature": "quai"})


class Reporter(unittest.TestCase):
    def setUp(self):
        tmp = Path(tempfile.mkdtemp())
        self.mouillages, self.ports = tmp / "attributs.csv", tmp / "ports.csv"
        self.patches = [mock.patch.object(proposition.attributs_mouillage, "CORRECTIONS", self.mouillages),
                        mock.patch.object(proposition.attributs_mouillage.corrections, "__defaults__", (self.mouillages,)),
                        mock.patch.object(proposition.services_port, "CORRECTIONS", self.ports)]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()

    def test_mouillage_en_brouillon(self):
        with mock.patch.object(proposition, "_lieu", return_value={"type": "mouillage"}):
            r = proposition.reporter({"k": CLE, "contenu": MOUILLAGE})
            self.assertEqual(r["n"], 4)
            ligne = lire(self.mouillages)[CLE]  # fiche en brouillon : gardée dans le CSV
            self.assertEqual((ligne["fond"], ligne["abri_vent"], ligne["svc_restaurant"]), ("sable;herbier", "tous_temps", "sur_place"))
            r = proposition.reporter({"k": CLE, "contenu": {"faits": {"fond": ["roche"]}}})
            self.assertEqual(r["n"], 0)  # ce qui est déjà écrit reste
            self.assertEqual(lire(self.mouillages)[CLE]["fond"], "sable;herbier")

    def test_valeur_hors_referentiel_ecartee(self):
        with mock.patch.object(proposition, "_lieu", return_value={"type": "mouillage"}):
            r = proposition.reporter({"k": CLE, "contenu": {"faits": {"fond": ["lave"]}, "criteres": {"abri_vent": "tous_temps"}}})
        self.assertEqual((r["n"], r["refuses"]), (1, ["fond"]))

    def test_quai(self):
        with mock.patch.object(proposition, "_lieu", return_value={"type": "port_marina"}):
            r = proposition.reporter({"k": CLE, "contenu": {"port": {"genre": "quai", "vhf": "68"}}})
        self.assertEqual(r["n"], 2)
        ligne = lire(self.ports)[CLE]
        self.assertEqual((ligne["nature"], ligne["vhf"]), ("quai", "68"))


class Completer(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.patches = [mock.patch.object(proposition, "JOURNAUX", self.tmp), mock.patch.dict(proposition.EN_COURS, clear=True)]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()

    def test_lancer_puis_etat(self):
        lances = []

        def faux(cmd, **kw):
            lances.append(cmd)
            kw["stdout"].write("Anse essai : 7 propositions\n")
            return subprocess.Popen([sys.executable, "-c", "pass"])

        with mock.patch.object(proposition, "_lieu", return_value={"type": "port_marina", "lat": 14.5}):
            self.assertEqual(proposition.completer({"k": CLE, "action": "etat"})["etat"], "aucun")
            self.assertEqual(proposition.completer({"k": CLE, "action": "lancer"}, lancer=faux)["etat"], "en_cours")
            proposition.EN_COURS[CLE].wait()
            r = proposition.completer({"k": CLE, "action": "etat"})
        self.assertEqual(lances[0][-6:], ["completer_ia.py", "tous", "--lieu", CLE, "--sans-navigateur", "--ports"])
        self.assertEqual((r["etat"], r["code"]), ("fini", 0))
        self.assertIn("7 propositions", r["fin"])

    def test_refus(self):
        with mock.patch.object(proposition, "_lieu", return_value={"type": "mouillage", "lat": None}):
            with self.assertRaises(ValueError):
                proposition.completer({"k": CLE, "action": "lancer"}, lancer=lambda *a, **k: self.fail("lancé"))
            with self.assertRaises(ValueError):
                proposition.completer({"k": CLE, "action": "autre"})


if __name__ == "__main__":
    unittest.main()
