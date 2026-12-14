"""Tests hors ligne de l'alarme de fraîcheur (etl/fraicheur.py) et de l'expiration des dates d'événements."""
import sys
import unittest
from datetime import date, datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import fraicheur as f  # noqa: E402
import evenements  # noqa: E402  (site/, ajouté au chemin par fraicheur)

MAINTENANT = datetime(2026, 12, 13, 12, 0, tzinfo=timezone.utc)


class Flux(unittest.TestCase):
    def test_flux_frais(self):
        p = {"produite": "2026-12-13T07:43Z", "sargasses": {"niveau": 3, "observe": "2026-12-12"}}
        self.assertEqual(f.flux(MAINTENANT, lambda: p), [])

    def test_meteo_et_sargasses_arretees(self):
        p = {"produite": "2026-12-12T13:43Z", "sargasses": {"niveau": 1, "observe": "2026-12-09"}}
        alertes = f.flux(MAINTENANT, lambda: p)
        self.assertEqual(len(alertes), 2)
        self.assertIn("Météo arrêtée", alertes[0])
        self.assertIn("2026-12-09", alertes[1])

    def test_sargasses_absentes_et_flux_illisible(self):
        self.assertIn("Sargasses absentes", f.flux(MAINTENANT, lambda: {"produite": "2026-12-13T07:43Z"})[0])

        def panne():
            raise OSError("403")
        self.assertIn("illisible", f.flux(MAINTENANT, panne)[0])


class Surveillance(unittest.TestCase):
    def test_surveillance_arretee(self):
        self.assertEqual(f.surveillance_arretee({"passage": {"date": "2026-12-12"}}, date(2026, 12, 13)), [])
        self.assertIn("arrêtée", f.surveillance_arretee({"passage": {"date": "2026-12-09"}}, date(2026, 12, 13))[0])
        self.assertIn("aucun passage", f.surveillance_arretee({}, date(2026, 12, 13))[0])


class Evenements(unittest.TestCase):
    def test_a_venir(self):
        aujourdhui = date(2026, 12, 13)
        self.assertEqual(evenements.a_venir("2026-12-13/2026-12-13", aujourdhui), "2026-12-13/2026-12-13")  # le jour même
        self.assertEqual(evenements.a_venir("2026-12-10/2026-12-14", aujourdhui), "2026-12-10/2026-12-14")  # en cours
        self.assertEqual(evenements.a_venir("2026-07-26/2026-08-02", aujourdhui), "")  # passée
        self.assertEqual(evenements.a_venir("", aujourdhui), "")

    def test_evenements_passes(self):
        liste = [{"zone": "MQ/ile:Martinique", "nom": "Tour des Yoles", "prochaine": "2026-07-26/2026-08-02"},
                 {"zone": "GD/ile:Grenade", "nom": "Sailing Week", "prochaine": "2027-01-31/2027-02-05"},
                 {"zone": "AW/ile:Aruba", "nom": "Bon Bini", "prochaine": ""}]
        self.assertEqual(f.evenements_passes(liste, date(2026, 12, 13)), ["MQ · Tour des Yoles (édition du 2026-07-26)"])


class Sources(unittest.TestCase):
    def test_mortes_et_pays_sans_veille(self):
        registre = [{"id": "a", "zone": "MQ", "url": "https://a", "suivi": "oui"},
                    {"id": "b", "zone": "MQ", "url": "https://b", "suivi": "oui"},
                    {"id": "c", "zone": "VE", "url": "https://c", "suivi": "non"}]
        etat = {"a": {"echecs": 3, "code": 404}, "b": {"echecs": 1, "code": 200}}
        mortes, sans = f.sources(registre, etat, {"MQ": 63, "GP": 67, "VE": 14, "MS": 3})
        self.assertEqual(mortes, ["MQ · https://a (3 échecs, code 404)"])
        self.assertEqual(sans, ["GP (67 escales)", "VE (14 escales)"])  # source non suivie = pas de veille ; MS trop petit

    def test_fiches_figees(self):
        registre = {"/fr/a/": {"date": "2025-01-02"}, "/fr/b/": {"date": "2026-11-01"}}
        self.assertEqual(f.fiches_figees(registre, date(2026, 12, 13)), ["/fr/a/"])


if __name__ == "__main__":
    unittest.main()
