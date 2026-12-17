"""Tests hors ligne de la couverture des sites de référence par fiche (etl/couverture_sources.py)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import couverture_sources as c  # noqa: E402

PAR_CLE = {"GP": {"parent": None, "pays": "GP"}, "GP/ile:BT": {"parent": "GP", "pays": "GP"}}
PORT = {"ext_key": "p", "nom": "Port", "type": "port_marina", "zone_key": "GP/ile:BT"}
ANSE = {"ext_key": "a", "nom": "Anse", "type": "mouillage", "zone_key": "GP/ile:BT"}


def ligne(cle, genre, statut, niveau="lieu"):
    return {"niveau": niveau, "cle": cle, "genre": genre, "statut": statut}


class Couverture(unittest.TestCase):
    def test_heritage_de_l_ile_et_du_pays(self):
        r = c.couverture([PORT, ANSE], PAR_CLE, [ligne("GP/ile:BT", "tourisme", "actif", "ile"),
                                                 ligne("GP", "evenements", "valide", "pays")])
        self.assertEqual([(x["port"], x["tourisme"], x["evenements"]) for x in r],
                         [("absent", "ok", "ok"), ("", "ok", "ok")])

    def test_le_site_du_port_ne_s_herite_pas(self):
        r = c.couverture([PORT], PAR_CLE, [ligne("GP", "port", "actif", "pays")])
        self.assertEqual(r[0]["port"], "absent")

    def test_meilleur_statut_et_ecarte_ignore(self):
        r = c.couverture([PORT], PAR_CLE, [ligne("p", "port", "mort"), ligne("p", "port", "bloque"),
                                           ligne("GP", "tourisme", "ecarte", "pays")])
        self.assertEqual((r[0]["port"], r[0]["tourisme"]), ("bloque", "absent"))
        r = c.couverture([PORT], PAR_CLE, [ligne("p", "port", "mort"), ligne("p", "port", "verifie")])
        self.assertEqual(r[0]["port"], "ok")


if __name__ == "__main__":
    unittest.main()
