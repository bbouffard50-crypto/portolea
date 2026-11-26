"""python3 -m unittest discover -s etl/tests

CSV de relecture des ports (D052, etl/attributs_ports.py) et choix de l'admin sur le bandeau (etl/services_ports.py).
"""
import csv
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

RACINE = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(RACINE / "etl"))
sys.path.insert(0, str(RACINE / "site"))
import attributs_port  # noqa: E402
import attributs_ports  # noqa: E402
import services_port  # noqa: E402
import services_ports  # noqa: E402


class Csv(unittest.TestCase):
    def test_colonnes(self):
        self.assertEqual(attributs_ports.COLONNES[:5], ["lieu", "nom", "zone", "nature_auto", "nature"])
        self.assertIn("svc_eau_quai_tarif_auto", attributs_ports.COLONNES)
        self.assertNotIn("surete_note_auto", attributs_ports.COLONNES)
        self.assertEqual(attributs_ports.COLONNES[-1], "relu")
        self.assertEqual(len(attributs_ports.COLONNES), len(set(attributs_ports.COLONNES)))

    def test_ecrire_puis_choix_de_l_admin(self):
        """Le CSV compte toutes les fiches de port ; l'admin écrit ses cinq services dans les colonnes du fondateur, lisibles par le bandeau."""
        with tempfile.TemporaryDirectory() as tmp:
            chemin = Path(tmp) / "attributs-ports.csv"
            n = attributs_ports.ecrire({"brouillon": {"accueil": "bon"}}, chemin)
            with chemin.open(encoding="utf-8") as f:
                lignes = list(csv.DictReader(f))
            self.assertEqual((n, len(lignes)), (n, n))
            self.assertGreater(n, 100)  # 151 fiches de port avant D047, 365 après
            self.assertEqual(lignes[-1]["lieu"], "brouillon")
            self.assertEqual(lignes[-1]["accueil"], "bon")
            marin = next(r for r in lignes if r["lieu"].endswith("Le Marin, port de plaisance"))
            self.assertEqual((marin["nature_auto"], marin["clearance_auto"], marin["svc_eau_quai_auto"], marin["svc_eau_quai"]), ("marina", "oui", "sur_place", ""))
            with mock.patch.object(services_port, "CORRECTIONS", chemin), mock.patch.object(services_ports, "RACINE", Path(tmp)):
                services_ports.run({marin["lieu"]: {"eau": "non", "eau_tarif": "", "douches": "oui", "douches_tarif": "payant", "essence": "?"}})
            self.assertEqual(services_port.corrections(chemin)[marin["lieu"]], {"eau": "non", "douches": "oui", "douches_tarif": "payant"})
            self.assertEqual(attributs_port.corrections(chemin)["brouillon"], {"accueil": "bon"})
            self.assertEqual(services_ports.vers_referentiel({"eau": "", "gazole": "oui"}), {"svc_eau_quai": "", "svc_gazole": "sur_place"})


class Formulaire(unittest.TestCase):
    def test_carte_et_enregistrement(self):
        """La fiche d'un port montre faits, critères, services au ponton avec tarif ; l'enregistrement n'écrit que l'écart à l'automatique."""
        c = attributs_ports.connus()
        cle = next(k for k in c if k.endswith("Le Marin, port de plaisance"))
        nom, nom_fiche, passage, lieu = c[cle]
        h = attributs_ports.carte(cle, nom, "Martinique", nom_fiche, passage, lieu, {}, "/fr/x/")
        for marque in ('data-c="abri_bassin"', 'data-c="svc_wifi_tarif"', 'data-m="poste"', 'data-c="services_ponton"', "Portolea score", 'data-c="relu"'):
            self.assertIn(marque, h)
        self.assertNotIn('data-c="nuit"', h)
        with tempfile.TemporaryDirectory() as tmp:
            chemin = Path(tmp) / "attributs-ports.csv"
            with mock.patch.object(services_port, "CORRECTIONS", chemin):
                n = attributs_ports.enregistrer({cle: {"abri_bassin": "ferme", "nature": "marina", "svc_eau_quai": "", "poste": "catway;pendille", "relu": "oui"}})
                with self.assertRaises(ValueError):
                    attributs_ports.enregistrer({cle: {"abri_bassin": "xx"}})
                with self.assertRaises(ValueError):
                    attributs_ports.enregistrer({"inconnu": {}})
            self.assertEqual(n, 1)
            # nature = marina est l'automatique (rien à écrire), eau vidée alors que l'automatique la connaît → « - »
            self.assertEqual(attributs_port.corrections(chemin)[cle], {"abri_bassin": "ferme", "svc_eau_quai": "-", "poste": "catway;pendille", "relu": "oui"})
        self.assertEqual(attributs_ports.colonne_fondateur("poste", "pendille;catway", "catway;pendille"), "")


if __name__ == "__main__":
    unittest.main()
