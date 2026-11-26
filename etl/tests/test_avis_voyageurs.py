"""Avis officiels aux voyageurs (D064) : lecture des quatre sources, rattachement des régions, écriture idempotente."""
import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import avis_voyageurs as av  # noqa: E402

# Extrait réduit de la page « Sécurité » de France Diplomatie pour le Venezuela (structure du 18/11/2026)
FR_VE = """<span>Date de mise à jour le : 18 novembre 2026</span><h3>Zones de vigilance</h3>
<h4>Zones formellement déconseillées (en rouge sur la carte)</h4><h5>Zones frontalières</h5><p>Les zones frontalières…</p>
<h4>Nord de l’État de Sucre</h4><p>Le golfe de Paria et la zone entre la Péninsule de Paria et l’île Margarita sont dangereux.</p>
<h4>Zones déconseillées sauf raison impérative (en orange sur la carte)</h4><h5>Reste du territoire vénézuélien</h5><p>Aucune zone…</p>
<h4>Zones de vigilance renforcée (en jaune sur la carte)</h4><p>Les îles Los Roques sont accessibles par avion.</p>
<h3>Risques et recommandations associées</h3><h4>Délinquance</h4>"""
FR_TT = """Date de mise à jour le : 15 septembre 2026<h3>Zones de vigilance</h3><p>L’état d’urgence…</p>
<h4>Zones déconseillées sauf raisons impératives (orange)</h4><p><strong>À Rio Claro et à Sangre Grande</strong></p><p>Éviter.</p>
<h4>Zones de vigilance renforcée (jaune)</h4><p>À Port-d’Espagne, prudence.</p><h3>Risques et recommandations associées</h3>"""
FR_CU = """Date de mise à jour le : 13 novembre 2026<h3>Zones de vigilance</h3><p>Compte tenu de la crise énergétique, les voyages
non essentiels vers l’île sont déconseillés.</p><h3>Risques encourus et recommandations associées</h3><p>Formellement déconseillé de nuit.</p>"""


class France(unittest.TestCase):
    def test_couleurs_regions_et_reste(self):
        a = av.fr_avis(FR_VE)
        self.assertEqual((a["niveau"], a["defaut_deduit"], a["date"]), (3, False, "2026-11-18"))
        self.assertEqual([(r["niveau"], r["nom"]) for r in a["regions"]],
                         [(4, "Zones frontalières"), (4, "Nord de l’État de Sucre"), (2, "")])
        self.assertIn("Los Roques", a["regions"][2]["extrait"])

    def test_pluriel_et_sous_titre_en_gras(self):
        a = av.fr_avis(FR_TT)
        self.assertEqual(a["niveau"], 2)  # le niveau le plus bas couvre le reste, déduit
        self.assertTrue(a["defaut_deduit"])
        self.assertEqual([(r["niveau"], r["nom"]) for r in a["regions"]], [(3, "À Rio Claro et à Sangre Grande")])

    def test_page_sans_carte_en_couleurs(self):
        a = av.fr_avis(FR_CU)  # la suite (« formellement déconseillé de nuit ») n'est pas lue
        self.assertEqual((a["niveau"], a["regions"]), (3, []))

    def test_page_sans_zones(self):
        self.assertIsNone(av.fr_avis("<p>rien</p>"))


class EtatsUnis(unittest.TestCase):
    ENTREES = [{"Title": "Jamaica - Level 2: Exercise Increased Caution", "Updated": "2026-06-22T00:00:00-04:00", "Link": "u",
                "Summary": "<p>Reconsider travel to:</p><ul><li>Kingston and St. Andrew Parish - August Town</li></ul>"},
               {"Title": "Bonaire - Level 1: Exercise Normal Precautions", "Updated": "2026-08-19T00:00:00-04:00", "Link": "b",
                "Summary": ""},
               {"Title": "Saba and Sint Eustatius - Level 2: Exercise Increased Caution", "Updated": "2026-08-01T00:00:00-04:00",
                "Link": "s", "Summary": ""}]

    def test_niveau_regions_date(self):
        a = av.us_avis(self.ENTREES, ("Jamaica",))
        self.assertEqual((a["niveau"], a["date"], a["url"]), (2, "2026-06-22", "u"))
        self.assertEqual([(r["niveau"], r["nom"]) for r in a["regions"]], [(3, "Kingston and St. Andrew Parish - August Town")])

    def test_plusieurs_titres_le_plus_severe(self):
        a = av.us_avis(self.ENTREES, ("Bonaire", "Saba and Sint Eustatius"))
        self.assertEqual((a["niveau"], a["date"]), (2, "2026-08-19"))
        self.assertIsNone(av.us_avis(self.ENTREES, ("Cuba",)))


class RoyaumeUni(unittest.TestCase):
    def test_reste_du_pays_et_regions(self):
        doc = {"public_updated_at": "2026-11-18T11:13:15+00:00",
               "details": {"alert_status": ["avoid_all_travel_to_parts", "avoid_all_but_essential_travel_to_parts"],
                           "parts": [{"body": "<h2>Areas where FCDO advises against all travel</h2><h3>Amazonas</h3><p>x</p>"
                                              "<p>The FCDO advises against all but essential travel to the remaining areas of Venezuela.</p>"}]}}
        a = av.uk_avis(doc)
        self.assertEqual((a["niveau"], a["date"]), (3, "2026-11-18"))
        self.assertEqual([(r["niveau"], r["nom"]) for r in a["regions"]], [(4, "Amazonas")])

    def test_sans_avis_contre_le_voyage(self):
        a = av.uk_avis({"public_updated_at": "2026-05-28T00:00:00Z", "details": {"alert_status": [], "parts": [{"body": "<p>x</p>"}]}})
        self.assertEqual((a["niveau"], a["regions"]), (1, []))


class Canada(unittest.TestCase):
    def test_niveau_et_avertissement_regional(self):
        entree = {"advisory-state": 1, "date-published": {"date": "2026-11-26 11:27:32"},
                  "fra": {"url-slug": "trinite-et-tobago", "advisory-text": "Faites preuve d’une grande prudence"}}
        detail = {"advisories": '<div class="AdvisoryContainer ExHigh"><h3>x</h3></div><div class="AdvisoryContainer RegionalAdv">'
                                '<h3>Avertissement r&eacute;gional - &Eacute;vitez tout voyage non essentiel</h3><ul><li>Laventille;</li>'
                                '<li>Sea Lots.</li></ul></div>'}
        a = av.ca_avis(entree, detail)
        self.assertEqual((a["niveau"], a["date"], a["url"]), (2, "2026-11-26", "https://voyage.gc.ca/destinations/trinite-et-tobago"))
        self.assertEqual([(r["niveau"], r["nom"]) for r in a["regions"]], [(3, "Laventille"), (3, "Sea Lots")])


class Rattachement(unittest.TestCase):
    def test_motif_zones_et_a_relire(self):
        avis = {"VE": {"fr": {"regions": [{"nom": "Nord de l’État de Sucre", "extrait": ""}, {"nom": "", "extrait": "Les îles Los Roques…"},
                                          {"nom": "Inconnue", "extrait": ""}]}}}
        table = [{"source": "fr", "pays": "VE", "motif": "nord de l’état de sucre", "zones": "VE/region:Sucre"},
                 {"source": "fr", "pays": "VE", "motif": "Los Roques", "zones": "VE/archipel:Los Roques"},
                 {"source": "uk", "pays": "VE", "motif": "Inconnue", "zones": "VE"}]
        r = av.rattacher(avis, table)["VE"]["fr"]["regions"]
        self.assertEqual([x["zones"] for x in r], [["VE/region:Sucre"], ["VE/archipel:Los Roques"], []])
        self.assertEqual([x.get("a_relire") for x in r], [None, None, True])

    def test_table_du_projet_lisible(self):
        lignes = av.lire_correspondance()
        self.assertTrue(lignes)
        self.assertTrue(all(set(x) == {"source", "pays", "motif", "zones", "note"} for x in lignes))


class Ecriture(unittest.TestCase):
    def test_idempotente(self):
        with tempfile.TemporaryDirectory() as dossier:
            chemin = Path(dossier) / "avis.json"
            avis = {"VE": {"fr": {"niveau": 3}}}
            self.assertTrue(av.ecrire(avis, date(2026, 11, 26), chemin))
            self.assertFalse(av.ecrire(avis, date(2026, 11, 27), chemin))  # rien n'a changé : la date de collecte reste
            self.assertEqual(json.loads(chemin.read_text(encoding="utf-8"))["collecte"], "2026-11-26")
            self.assertTrue(av.ecrire({"VE": {"fr": {"niveau": 4}}}, date(2026, 11, 27), chemin))


if __name__ == "__main__":
    unittest.main()
