"""Type d'installation (15/12/2026) : classement par le nom, report des lignes validées dans les CSV du fondateur."""
import csv
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import reclasser_nature as rn  # noqa: E402


class ParNom(unittest.TestCase):
    def test_le_nom_suffit_quand_il_est_clair(self):
        cas = {"Base de Pesca Varadero": "peche", "Ocho Rios Cruise Ship Terminal": "commerce", "Tilloo Public Dock": "quai",
               "Jolly Harbour Marina": "marina", "Boot Key Mooring Field": "bouee", "Saint-Malo": "", "Elizabeth Harbour": ""}
        self.assertEqual({n: rn.par_nom(n) for n in cas}, cas)


class Appliquer(unittest.TestCase):
    def test_seules_les_lignes_validees_sont_reportees(self):
        with tempfile.TemporaryDirectory() as d:
            ports = Path(d) / "ports.csv"
            ports.write_bytes(b"lieu,nom,nature_auto,nature\r\na,A,marina,\r\nb,B,marina,bouees\r\nc,C,marina,\r\n")
            mouillages = Path(d) / "mouillages.csv"
            mouillages.write_text("lieu,nom,amarrage\nm,M,ancre\n", encoding="utf-8")
            lignes = [{"lieu": "a", "type": "port", "propose": "peche", "valider": "oui"},
                      {"lieu": "c", "type": "port", "propose": "quai", "valider": "non"},
                      {"lieu": "n", "type": "port", "propose": "commerce", "valider": "Oui"},  # nouveau bassin : absent du CSV
                      {"lieu": "m", "type": "mouillage", "propose": "quai", "valider": "oui"}]
            with mock.patch.object(rn.ap, "CORRECTIONS", ports), mock.patch.object(rn.am, "CORRECTIONS", mouillages):
                self.assertEqual(rn.appliquer(lignes), 3)
            self.assertIn(b"\r\n", ports.read_bytes())  # fins de ligne gardées
            p = {r["lieu"]: r["nature"] for r in csv.DictReader(ports.read_text(encoding="utf-8").splitlines())}
            self.assertEqual(p, {"a": "peche", "b": "bouee", "c": "", "n": "commerce"})
            m = list(csv.DictReader(mouillages.read_text(encoding="utf-8").splitlines()))
            self.assertEqual((m[0]["amarrage"], m[0]["nature"]), ("ancre", "quai"))


class Valider(unittest.TestCase):
    def test_les_cases_de_la_page_deviennent_oui_ou_non(self):
        with tempfile.TemporaryDirectory() as d:
            v = Path(d) / "nature-validation.json"
            v.write_text('{"oui": ["a"], "non": ["b"]}', encoding="utf-8")
            lignes = [{"lieu": "a", "valider": ""}, {"lieu": "b", "valider": "oui"}, {"lieu": "c", "valider": ""}]
            with mock.patch.object(rn, "ecrire"):
                self.assertEqual(rn.valider(lignes, v), (1, 1))
            self.assertEqual([x["valider"] for x in lignes], ["oui", "non", ""])


if __name__ == "__main__":
    unittest.main()
