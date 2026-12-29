"""python3 -m unittest etl/tests/test_fiabilite.py

Fiabilité des fiches (D142) : note A à D, raisons lisibles, ordre de la liste « à vérifier », lecture des faits proposés.
"""
import csv
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ICI = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ICI), str(ICI.parent / "site")]
import fiabilite  # noqa: E402

AUJOURDHUI = date(2026, 12, 23)
PAR_CLE = {"GD": {"niveau": "pays", "pays": "GD"}, "GD/carriacou": {"niveau": "ile", "pays": "GD", "parent": "GD"}}
LIEUX = [{"ext_key": "p1", "nom": "Port A", "type": "port_marina", "zone_key": "GD/carriacou", "statut_publication": "publie"},
         {"ext_key": "p2", "nom": "Port B", "type": "port_marina", "zone_key": "GD/carriacou", "statut_publication": "publie"},
         {"ext_key": "m1", "nom": "Mouillage C", "type": "mouillage", "zone_key": "GD/carriacou", "statut_publication": "brouillon"},
         {"ext_key": "m2", "nom": "Mouillage D", "type": "mouillage", "zone_key": "GD", "statut_publication": "publie"}]
SOURCES = [{"cle": "p1", "genre": "port", "statut": "verifie"}, {"cle": "GD/carriacou", "genre": "tourisme", "statut": "actif"},
           {"cle": "GD", "genre": "evenements", "statut": "actif"}, {"cle": "p2", "genre": "port", "statut": "mort"},
           {"cle": "GD", "genre": "tourisme", "statut": "bloque"}]
VIDE = {"attente": 0, "attente_site": 0, "acceptes": 0, "refuses": 0, "site_acceptee_le": None}


def calcul(ia=None, corr=None, relues=(), sources=SOURCES):
    return fiabilite.calculer(LIEUX, PAR_CLE, sources, ia or {}, corr or {}, set(relues), None, AUJOURDHUI)


class Notes(unittest.TestCase):
    def test_a_sources_completes_et_verifiee(self):
        r = calcul(corr={"p1": {"verifiee_le": "2026-06-01"}})
        f = {x["k"]: x for x in r["fiches"]}
        self.assertEqual((f["p1"]["note"], f["p1"]["raisons"]), ("A", []))

    def test_b_sans_verification_ou_proposition_en_attente(self):
        f = {x["k"]: x for x in calcul()["fiches"]}
        self.assertEqual((f["p1"]["note"], f["p1"]["raisons"]), ("B", ["jamais vérifiée"]))
        r = calcul(ia={"p1": {**VIDE, "attente": 2, "attente_site": 2}}, corr={"p1": {"verifiee_le": "2026-06-01"}})
        f = {x["k"]: x for x in r["fiches"]}
        self.assertEqual((f["p1"]["note"], f["p1"]["raisons"]), ("B", ["2 propositions du site en attente"]))

    def test_verification_de_plus_de_12_mois_ne_compte_plus(self):
        f = {x["k"]: x for x in calcul(corr={"p1": {"verifiee_le": "2025-11-01"}})["fiches"]}
        self.assertEqual(f["p1"]["note"], "B")
        self.assertIn("il y a plus de 12 mois", f["p1"]["raisons"][0])

    def test_c_source_manquante_ou_morte(self):
        f = {x["k"]: x for x in calcul(relues=["m1"])["fiches"]}
        self.assertEqual(f["p2"]["note"], "C")
        self.assertEqual(f["p2"]["raisons"][0], "site du port : lien mort")
        self.assertEqual(f["m1"]["note"], "A")  # mouillage : pas de site de port ; office et agenda hérités ; fiche relue

    def test_d_aucune_source_ouverte(self):
        f = {x["k"]: x for x in calcul(sources=[s for s in SOURCES if s["cle"] != "GD" or s["genre"] != "evenements"])["fiches"]}
        self.assertEqual(f["m2"]["note"], "D")  # office du pays bloqué, agenda absent
        self.assertEqual(f["m2"]["raisons"][:2], ["office de tourisme : lien bloqué", "agenda : absent"])

    def test_proposition_du_site_acceptee_vaut_verification(self):
        f = {x["k"]: x for x in calcul(ia={"p1": {**VIDE, "acceptes": 1, "site_acceptee_le": "2026-12-15"}})["fiches"]}
        self.assertEqual((f["p1"]["note"], f["p1"]["verifiee_le"]), ("A", "2026-12-15"))


class Liste(unittest.TestCase):
    def test_ordre_a_verifier(self):
        r = calcul(corr={"p1": {"verifiee_le": "2026-06-01"}}, sources=[s for s in SOURCES if s["cle"] != "GD" or s["genre"] != "evenements"])
        # sans agenda : m2 D ; p2 C, port publié jamais vérifié ; p1 C, port publié vérifié ; m1 C, brouillon
        self.assertEqual([f["k"] for f in fiabilite.a_verifier(r["fiches"])], ["m2", "p2", "p1", "m1"])
        self.assertEqual(len(fiabilite.a_verifier(r["fiches"], 1)), 1)

    def test_indicateurs(self):
        i = calcul(corr={"p1": {"verifiee_le": "2026-06-01"}}, ia={"p2": {**VIDE, "attente": 3, "attente_site": 1}})["indicateurs"]
        self.assertEqual((i["fiches"], i["notes"], i["completes"], i["ports"], i["ports_site"]), (4, {"A": 1, "B": 1, "C": 2, "D": 0}, 2, 2, 1))
        self.assertEqual(i["liens"], {"total": 5, "confirmes": 1, "actifs": 2, "a_verifier": 0, "bloques": 1, "morts": 1, "ecartes": 0})
        self.assertEqual((i["verifiees"], i["jamais_verifiees"], i["attente_site"], i["attente_faits"]), (1, 3, 1, 3))
        self.assertIsNone(i["surveillance"])


class Lectures(unittest.TestCase):
    def test_lire_ia(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "ia.csv"
            with p.open("w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=["lieu", "champ", "valeur", "confiance", "source", "url", "justification", "date", "relu"])
                w.writeheader()
                w.writerow({"lieu": "p1", "champ": "vhf", "valeur": "16", "source": "site", "date": "2026-12-10", "relu": "oui"})
                w.writerow({"lieu": "p1", "champ": "places", "valeur": "40", "source": "site", "date": "2026-12-20", "relu": "oui"})
                w.writerow({"lieu": "p1", "champ": "prix", "valeur": "2", "source": "site", "date": "2026-12-21", "relu": ""})
                w.writerow({"lieu": "p1", "champ": "fond", "valeur": "sable", "source": "gemini", "date": "2026-12-21", "relu": " "})
                w.writerow({"lieu": "p1", "champ": "eau", "valeur": "oui", "source": "web", "date": "2026-12-01", "relu": "non"})
            self.assertEqual(fiabilite.lire_ia([p, Path(t) / "absent.csv"]),
                             {"p1": {"attente": 2, "attente_site": 1, "acceptes": 2, "refuses": 1, "site_acceptee_le": "2026-12-20"}})

    def test_resumer_surveillance(self):
        etat = {"pages": {"a": {"prochain": "2026-12-20", "echecs": 0}, "b": {"prochain": "2026-12-30", "echecs": 2}},
                "passage": {"date": "2026-12-23", "lues": 2, "dues": 2}, "changements": [{"date": "2026-12-22"}, {"date": "2026-11-01"}]}
        self.assertEqual(fiabilite.resumer_surveillance(etat, AUJOURDHUI),
                         {"date": "2026-12-23", "pages": 2, "lues": 2, "dues": 2, "changements_7j": 1, "en_retard": 1, "en_echec": 1})
        self.assertIsNone(fiabilite.resumer_surveillance({}, AUJOURDHUI))


if __name__ == "__main__":
    unittest.main()
