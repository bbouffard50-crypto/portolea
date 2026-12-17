"""Tests hors ligne de la surveillance des sites de référence (etl/surveillance_sources.py)."""
import sys
import unittest
from datetime import date

sys.path.insert(0, __file__.rsplit("/tests/", 1)[0])
import surveillance_sources as s  # noqa: E402

PAGE = """<html><head><title>Marina</title><style>p{}</style></head><body><nav>Accueil Contact Réserver maintenant ici</nav>
<h1>Marina de Rivière-Sens, port de plaisance</h1><p>Tarif visiteur : 2,10 € le mètre par nuit en haute saison.</p>
<p>La capitainerie est ouverte de 8 h à 17 h du lundi au samedi.</p><p>12/12/2026</p>
<footer>Copyright 2026 tous droits réservés à la commune</footer></body></html>"""
AUJ = date(2026, 12, 14)


class Passages(unittest.TestCase):
    def test_texte_visible_seulement(self):
        p = s.passages(PAGE)
        self.assertEqual(p, ["Marina de Rivière-Sens, port de plaisance", "Tarif visiteur : 2,10 € le mètre par nuit en haute saison.",
                             "La capitainerie est ouverte de 8 h à 17 h du lundi au samedi."])

    def test_document_pdf_en_bloc(self):
        self.assertEqual(len(s.passages("%PDF-1.7 ...binaire...")), 1)

    def test_image_et_ligne_de_mise_a_jour(self):
        self.assertEqual(len(s.passages("\x89PNG\r\n\x1a\n\x00\x00" + "\n".join("ligne binaire assez longue n°%d" % i for i in range(900)))), 1)
        self.assertEqual(s.passages("<p>Last update Mon, 14 Dec 2026 12:35:10 UTC</p>"), [])

    def test_encarts_heure_et_meteo(self):
        self.assertEqual(s.passages("<p>Mon, Dec 14, 2026 at 7:48:38 am EST</p><p>Local Time in Jamaica is 07:49</p>"
                                    "<p>Up to 23 kt, gusting 33, with 4.7 ft seas in the next twelve hours.</p>"), [])

    def test_page_meteo_seulement_les_alertes(self):
        avant = [s.empreinte("Forecast: east wind 15 knots, sunny afternoon")]
        textes = ["Forecast: east wind 20 knots, showers in the afternoon", "Small Craft Advisory in effect until Tuesday"]
        self.assertEqual(s.comparer(avant, textes, s.ALERTE)[0], ["Small Craft Advisory in effect until Tuesday"])

    def test_longue_page_stable(self):
        page = "".join(f"<p>Passage numéro {i} de la très longue page</p>" for i in range(900))
        self.assertEqual(s.comparer([s.empreinte(t) for t in s.passages(page)], s.passages(page)), ([], 0))

    def test_comparer(self):
        avant = [s.empreinte(t) for t in s.passages(PAGE)]
        nouvelle = PAGE.replace("2,10 €", "2,40 €").replace("<p>12/12", "<p>Bienvenue à tous les plaisanciers du monde entier</p><p>12/12")
        pertinents, n = s.comparer(avant, s.passages(nouvelle))
        self.assertEqual(n, 2)  # le tarif changé et la phrase d'accueil
        self.assertEqual(pertinents, ["Tarif visiteur : 2,40 € le mètre par nuit en haute saison."])


class Rythme(unittest.TestCase):
    def test_intervalles(self):
        self.assertEqual(s.prochain_intervalle(7, False), 14)
        self.assertEqual(s.prochain_intervalle(56, False), 56)
        self.assertEqual(s.prochain_intervalle(28, True), 7)


class Passage(unittest.TestCase):
    URLS = {"https://m.gp": [("lieu", "gp/riviere-sens", "Marina de Rivière-Sens", "port")],
            "https://bloque.gp": [("ile", "GP/ile:Basse-Terre", "Basse-Terre", "tourisme")]}

    def test_premier_passage_puis_changement(self):
        etat, pages = {}, {"https://m.gp": (200, PAGE), "https://bloque.gp": (999, "")}
        self.assertEqual(s.passage(self.URLS, etat, pages.get, AUJ), [])  # premier passage : référence, pas de changement
        self.assertEqual(etat["pages"]["https://m.gp"]["prochain"], "2026-12-28")  # rien à comparer : 14 jours
        self.assertEqual(etat["pages"]["https://bloque.gp"]["prochain"], "2027-02-08")  # robots.txt : 56 jours
        pages["https://m.gp"] = (200, PAGE.replace("8 h à 17 h", "8 h à 12 h"))
        c = s.passage(self.URLS, etat, pages.get, date(2026, 12, 28))
        self.assertEqual(len(c), 1)
        self.assertEqual(c[0]["fiches"], [["lieu", "gp/riviere-sens", "Marina de Rivière-Sens", "port"]])
        self.assertIn("8 h à 12 h", c[0]["extraits"][0])
        self.assertEqual(etat["pages"]["https://m.gp"]["intervalle"], 7)
        self.assertEqual(len(s.recents(etat, date(2026, 12, 30))), 1)
        self.assertEqual(s.recents(etat, date(2027, 1, 20)), [])

    def test_prix_d_une_grille_vu_avec_son_contexte(self):
        grille = "<div>Tarifs d'amarrage 2026 en euros TTC</div><div>Cat. 1 :</div><div>10 - 21 pieds</div><div>Jour/pied</div><div>{}</div>"
        etat, pages = {}, {"https://m.gp": (200, grille.format("0,69€")), "https://bloque.gp": (999, "")}
        s.passage(self.URLS, etat, pages.get, AUJ)
        pages["https://m.gp"] = (200, grille.format("0,72€"))
        c = s.passage(self.URLS, etat, pages.get, date(2026, 12, 28))
        self.assertEqual(c[0]["extraits"], ["Tarifs d'amarrage 2026 en euros TTC · Cat. 1 : · 10 - 21 pieds · Jour/pied · 0,72€"])

    def test_nouveau_decoupage_nouvelle_reference(self):
        etat, pages = {}, {"https://m.gp": (200, PAGE), "https://bloque.gp": (999, "")}
        s.passage(self.URLS, etat, pages.get, AUJ)
        etat["pages"]["https://m.gp"]["v"] = s.VERSION - 1  # empreintes d'un ancien découpage
        pages["https://m.gp"] = (200, PAGE.replace("8 h à 17 h", "8 h à 12 h"))
        self.assertEqual(s.passage(self.URLS, etat, pages.get, date(2026, 12, 28)), [])
        self.assertEqual(etat["pages"]["https://m.gp"]["v"], s.VERSION)

    def test_pas_dues_pas_relues(self):
        etat = {"pages": {"https://m.gp": {"prochain": "2026-12-20"}, "https://bloque.gp": {"prochain": "2026-12-20"}}}
        s.passage(self.URLS, etat, lambda u: self.fail("lu alors que pas dû"), AUJ)
        self.assertEqual(etat["passage"]["dues"], 0)

    def test_a_surveiller(self):
        lignes = [{"url": "https://a", "statut": "actif", "niveau": "lieu", "cle": "x", "nom": "X", "genre": "port"},
                  {"url": "https://a", "statut": "actif", "niveau": "ile", "cle": "Z", "nom": "Z", "genre": "tourisme"},
                  {"url": "https://mort", "statut": "mort", "niveau": "lieu", "cle": "x", "nom": "X", "genre": "web"}]
        self.assertEqual(list(s.a_surveiller(lignes)), ["https://a"])
        self.assertEqual(len(s.a_surveiller(lignes)["https://a"]), 2)


if __name__ == "__main__":
    unittest.main()
