"""Calendrier des événements (D127) : sections par mois aux ancres neutres, bassins, rendez-vous hebdomadaires, sans doublon."""
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent))
import i18n  # noqa: E402
import page_calendrier as pc  # noqa: E402

ANT = {"cle": "antilles", "nom": {"fr": "Antilles"}}
MED = {"cle": "mediterranee", "nom": {"fr": "Méditerranée"}}


def ev(nom, mois, bassin="antilles", hebdo=False, url="/fr/martinique/le-marin/"):
    return {"nom": nom, "mois": mois, "lieu": "Le Marin", "url": url, "bassin": bassin, "hebdo": hebdo}


class Contenu(unittest.TestCase):
    EVS = [ev("Carnaval", [1, 2]), ev("Tour des Yoles", [7, 8]), ev("Fête de Saint-Tropez", [5], "mediterranee", url="/fr/france/x/"),
           ev("Bon Bini", list(range(1, 13)), hebdo=True)]
    HTML = pc.contenu(EVS, [ANT, MED])

    def test_une_ancre_par_mois_present(self):
        self.assertEqual(re.findall(r'<section class="l-section" id="(m\d+)"', self.HTML), ["m1", "m2", "m5", "m7", "m8"])
        for m in ("m1", "m2", "m5", "m7", "m8", "chaque-semaine"):
            self.assertIn(f'href="#{m}"', self.HTML)

    def test_evenement_dans_chacun_de_ses_mois(self):
        self.assertEqual(self.HTML.count(">Carnaval</a>"), 2)

    def test_hebdomadaire_hors_des_mois(self):
        self.assertEqual(self.HTML.count(">Bon Bini</a>"), 1)
        self.assertLess(self.HTML.index('id="m8"'), self.HTML.index(">Bon Bini</a>"))

    def test_bassin_en_sous_titre_et_lien_vers_la_fiche(self):
        self.assertIn('<h3 class="t-h3">Méditerranée</h3>', self.HTML)
        self.assertIn('<a href="/fr/france/x/">Fête de Saint-Tropez</a>', self.HTML)

    def test_un_seul_bassin_sans_sous_titre(self):
        self.assertNotIn("<h3", pc.contenu([ev("Carnaval", [2])], [ANT, MED]))

    def test_dates_indicatives(self):
        self.assertIn("Dates indicatives", self.HTML)


class Collecter(unittest.TestCase):
    def test_csv_l_emporte_et_pages_non_publiees_ecartees(self):
        d = {"chemins_lieux": {"k1": "/fr/mq/le-marin/", "k2": "/fr/mq/absent/"},
             "chemins": {"MQ": "/fr/martinique/", "GP": "/fr/guadeloupe/"},
             "zones": [{"ext_key": "MQ", "pays": "MQ", "niveau": "pays", "nom": "Martinique"},
                       {"ext_key": "GP", "pays": "GP", "niveau": "pays", "nom": "Guadeloupe"}]}
        csv = [{"nom": "Tour des Yoles", "mois": [7, 8], "ville": "Le Marin", "lieux": ["k1"], "zone": "MQ", "genre": "regate"},
               {"nom": "Fête absente", "mois": [3], "ville": "X", "lieux": ["k2"], "zone": "XX", "genre": "festival"}]
        zones = {"/fr/martinique/": {"evenements": [{"nom": "Tour des yoles", "mois": [7], "texte": "…"},
                                                    {"nom": "Carnaval", "mois": [2], "texte": "…"}]}}
        with mock.patch.object(pc.evenements, "lire", return_value=csv), \
                mock.patch.object(pc.donnees, "vue", return_value={"zones": d["zones"]}), \
                mock.patch.object(pc.donnees, "nom_zone", side_effect=lambda z: z["nom"]), \
                mock.patch.object(pc.page_zone, "contenu_zone", side_effect=lambda r: zones.get(r, {})):
            out = pc.collecter(d, [ANT], {"/fr/martinique/"}, {"/fr/mq/le-marin/"})
        self.assertEqual([(x["nom"], x["url"]) for x in out],
                         [("Tour des Yoles", "/fr/mq/le-marin/"), ("Carnaval", "/fr/martinique/")])


class Adresse(unittest.TestCase):
    def test_adresse_traduite_dans_chaque_langue(self):
        self.assertLessEqual(set(i18n.PAGES_TRADUITES["carte"]), set(i18n.PAGES_TRADUITES["calendrier"]))  # l'italien en plus (D125 italien)


if __name__ == "__main__":
    unittest.main()
