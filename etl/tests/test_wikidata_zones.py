import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import wikidata_zones as w  # noqa: E402


def affirmation(valeur, rang="normal", annee=None):
    a = {"rank": rang, "mainsnak": {"datavalue": {"value": valeur}}}
    if annee:
        a["qualifiers"] = {"P585": [{"datavalue": {"value": {"time": f"+{annee}-01-01T00:00:00Z"}}}]}
    return a


class Faits(unittest.TestCase):
    def test_population_la_plus_recente_et_valeurs_depreciees_ecartees(self):
        element = {"claims": {
            "P1082": [affirmation({"amount": "+71000"}, annee=2011), affirmation({"amount": "+74656"}, annee=2023),
                      affirmation({"amount": "+90000"}, "deprecated", 2024)],
            "P2046": [affirmation({"amount": "+750.6"})],
            "P36": [affirmation({"id": "Q36262"})],
            "P38": [affirmation({"id": "Q4"}), affirmation({"id": "Q5"}, "preferred")]}}
        f = w.faits(element)
        self.assertEqual((f["population"], f["population_annee"]), (74656, 2023))
        self.assertEqual(f["superficie_km2"], 751)
        self.assertEqual(f["capitale"], ["Q36262"])
        self.assertEqual(f["monnaies"], ["Q5"])  # le rang préféré l'emporte
        self.assertIsNone(f["indicatif"])

    def test_libelle_francais_sinon_anglais(self):
        self.assertEqual(w.libelle({"labels": {"en": {"value": "Roseau"}}}), "Roseau")
        self.assertEqual(w.libelle({"labels": {"fr": {"value": "Saint-Georges"}, "en": {"value": "St. George's"}}}), "Saint-Georges")


if __name__ == "__main__":
    unittest.main()
