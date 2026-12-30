"""Recoupement automatique des faits de décision (D148 lot 4) : passages, garde-fous, lignes de sources, fusion dans la table."""
import csv
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "etl"))
sys.path.insert(0, str(RACINE / "site"))
import recouper_faits as rf  # noqa: E402
import veracite as V  # noqa: E402

AUJOURDHUI = date(2026, 12, 30)
LIEU = {"lieu": "nootic/abc", "nom": "Marina Bas-du-Fort", "type": "port_marina", "zone": "Guadeloupe", "zone_key": "GP-GT", "pays": "GP",
        "faits": [("tirant_entree", "3,5", "0"), ("clearance", "oui", "0"), ("vhf", "9", "C"), ("statut_detail", "Mouillage interdit dans le chenal", "0")]}
PAGE = ("Bienvenue à la Marina Bas-du-Fort, Pointe-à-Pitre. Le menu du restaurant change chaque jour.\n"
        "Tirant d'eau à l'entrée : 3,5 m ; 1 000 places. Veille VHF canal 9. Les formalités de douane se font à la capitainerie (clearance).\n"
        "Il est interdit de mouiller dans le chenal d'accès.")


class Pages(unittest.TestCase):
    def test_texte_de(self):
        t = rf.texte_de("<html><head><title>x</title></head><body><script>a=1</script><p>Tirant d&#39;eau 3 m</p><div>VHF 16</div></body></html>")
        self.assertEqual(t, "Tirant d'eau 3 m\nVHF 16")

    def test_passages_garde_les_phrases_utiles(self):
        p = rf.passages(PAGE, ["tirant_entree", "vhf"])
        self.assertIn("Tirant d'eau à l'entrée", p)
        self.assertIn("VHF canal 9", p)
        self.assertNotIn("restaurant", p)
        self.assertEqual(rf.passages("Le menu du restaurant change chaque jour.", ["vhf"]), "")

    def test_nomme(self):
        self.assertTrue(rf.nomme(PAGE, "Marina Bas-du-Fort"))
        self.assertFalse(rf.nomme(PAGE, "Marina de Rivière-Sens"))
        self.assertTrue(rf.nomme("ilet a cabrit : 20 bouees", "Îlet à Cabrit"))  # un mot du nom, sans ses accents dans la page, suffit

    def test_passages_pres_du_nom_sur_une_page_de_liste(self):
        page = ("Anse Cafard : 4 - 10 m, sable. Les bouées officielles couvrent la baie des Anses-d'Arlet. "
                "Petite Anse d'Arlet : 3 - 8 m, sable ; " + "x" * 1600 + ". Grande Anse d'Arlet : 5 - 12 m.")
        self.assertTrue(rf.liste_de_lieux(page, ["Petite Anse d'Arlet", "Grande Anse d'Arlet", "Anse Cafard", "Anse Noire"]))
        self.assertFalse(rf.liste_de_lieux("Marina Bas-du-Fort, 1 000 places.", ["Petite Anse d'Arlet", "Grande Anse d'Arlet"]))
        p = rf.passages(page, ["profondeur", "amarrage"], nom="Petite Anse d'Arlet", fenetre=True)
        self.assertIn("Petite Anse d'Arlet : 3 - 8 m", p)
        self.assertNotIn("Anse Cafard : 4 - 10 m", p)
        self.assertNotIn("Grande Anse", p)  # trop loin après la mention
        self.assertIn("Anse Cafard : 4 - 10 m", rf.passages(page, ["profondeur"], nom="Petite Anse d'Arlet"))  # sans fenêtre : tout

    def test_dans_la_plage(self):
        self.assertTrue(rf.dans_la_plage("profondeur", "3–6", "6 m"))
        self.assertTrue(rf.dans_la_plage("profondeur", "3–6", "4 à 5 m"))
        self.assertFalse(rf.dans_la_plage("profondeur", "3–6", "8 m"))
        self.assertFalse(rf.dans_la_plage("statut_detail", "3–6", "6"))
        # un « contredit » dans la plage devient une confirmation de la valeur affichée
        x = {**LIEU, "faits": [("tirant_entree", "3–3,5", "0")]}
        lignes, compte = rf.lignes_de(x, "https://www.marinaguadeloupe.com/infos", {"faits": [{"champ": "tirant_entree", "verdict": "contredit", "valeur": "3,5 m"}]}, PAGE, AUJOURDHUI)
        self.assertEqual((lignes[0]["valeur"], lignes[0]["concorde"], compte["confirmes"]), ("3–3,5", "oui", 1))

    def test_nombres_presents(self):
        self.assertTrue(rf.nombres_presents("3,5", PAGE))
        self.assertTrue(rf.nombres_presents("2–3,5", PAGE))
        self.assertFalse(rf.nombres_presents("4,2", PAGE))
        self.assertFalse(rf.nombres_presents("inconnu", PAGE))

    def test_date(self):
        self.assertEqual(rf._date("2026-11"), "2026-11")
        self.assertEqual(rf._date("2026-11-03"), "2026-11")
        self.assertEqual(rf._date("novembre 2026"), "")
        self.assertEqual(rf._date("2026-13"), "")


class Lignes(unittest.TestCase):
    def reponse(self, **verdicts):
        return {"faits": [{"champ": c, "verdict": v[0], "valeur": v[1], "date": "2026-10"} for c, v in verdicts.items()]}

    def test_confirme_et_contredit(self):
        url = "https://www.marinaguadeloupe.com/infos"
        r = self.reponse(tirant_entree=("confirme", ""), clearance=("contredit", "non"), vhf=("absent", ""), statut_detail=("confirme", ""))
        lignes, compte = rf.lignes_de(LIEU, url, r, PAGE, AUJOURDHUI)
        self.assertEqual(compte, {"confirmes": 2, "contredits": 1, "absents": 1, "rejetes": 0})
        par = {l["champ"]: l for l in lignes}
        self.assertEqual(par["tirant_entree"]["valeur"], "3,5")  # la valeur affichée, pas une reformulation
        self.assertEqual((par["tirant_entree"]["type"], par["tirant_entree"]["date"], par["tirant_entree"]["vu_le"], par["tirant_entree"]["concorde"]),
                         ("E", "2026-10", "2026-12-30", "oui"))
        self.assertEqual((par["clearance"]["valeur"], par["clearance"]["concorde"]), ("non", "non"))
        self.assertEqual(par["statut_detail"]["concorde"], "oui")
        self.assertNotIn("vhf", par)

    def test_garde_fous(self):
        url = "https://www.marinaguadeloupe.com/infos"
        # un nombre confirmé qui n'est pas dans les passages : rejeté
        lignes, compte = rf.lignes_de({**LIEU, "faits": [("tirant_entree", "4,2", "0")]}, url, self.reponse(tirant_entree=("confirme", "")), PAGE, AUJOURDHUI)
        self.assertEqual((lignes, compte["rejetes"]), ([], 1))
        # une valeur contredite chiffrée absente des passages : rejetée aussi
        lignes, compte = rf.lignes_de(LIEU, url, self.reponse(tirant_entree=("contredit", "2,8")), PAGE, AUJOURDHUI)
        self.assertEqual((lignes, compte["rejetes"]), ([], 1))
        # la page ne nomme pas le lieu : rien ne compte…
        lignes, compte = rf.lignes_de({**LIEU, "nom": "Marina de Rivière-Sens"}, url, self.reponse(clearance=("confirme", "")), PAGE, AUJOURDHUI)
        self.assertEqual((lignes, compte["rejetes"]), ([], 1))
        # …sauf une liste des ports d'entrée : pour la clearance, et pour le port d'entrée le plus proche si elle le nomme
        x = {**LIEU, "nom": "Marina de Rivière-Sens", "faits": LIEU["faits"] + [("clearance_detail", "Marina Bas-du-Fort (douane)", "0")]}
        r = self.reponse(clearance=("contredit", "non"), vhf=("confirme", ""), clearance_detail=("confirme", ""))
        lignes, compte = rf.lignes_de(x, url, r, PAGE, AUJOURDHUI, exception_entree=True)
        self.assertEqual(sorted(l["champ"] for l in lignes), ["clearance", "clearance_detail"])
        self.assertEqual(compte["rejetes"], 1)
        lignes, _ = rf.lignes_de({**x, "faits": [("clearance_detail", "Marina de Saint-François", "0")]}, url, self.reponse(clearance_detail=("confirme", "")), PAGE, AUJOURDHUI, exception_entree=True)
        self.assertEqual(lignes, [])
        # une adresse interdite ne donne aucune ligne
        lignes, _ = rf.lignes_de(LIEU, "https://www.noonsite.com/place/guadeloupe", self.reponse(clearance=("confirme", "")), PAGE, AUJOURDHUI)
        self.assertEqual(lignes, [])
        # un champ qui n'est pas dans la fiche, ou un verdict inconnu : ignorés
        lignes, _ = rf.lignes_de(LIEU, url, {"faits": [{"champ": "places", "verdict": "confirme", "valeur": ""}, {"champ": "vhf", "verdict": "peut-être", "valeur": ""}]}, PAGE, AUJOURDHUI)
        self.assertEqual(lignes, [])

    def test_candidats(self):
        refs = {("lieu", "nootic/abc"): [{"url": "https://www.marinaguadeloupe.com/", "genre": "port"}],
                ("ile", "GP-GT"): [{"url": "https://www.guadeloupe-parcnational.fr/", "genre": "parc"}, {"url": "https://www.lesilesdeguadeloupe.com/", "genre": "tourisme"}],
                ("pays", "GP"): [{"url": "https://www.douane.gouv.fr/plaisance", "genre": "douane"}, {"url": "https://meteofrance.gp/", "genre": "meteo"}]}
        connues = {"nootic/abc": ["https://www.noonsite.com/x", "https://www.marinaguadeloupe.com/", "https://www.doyleguides.com/bas-du-fort"]}
        c = rf.candidats(LIEU, refs, connues)
        self.assertEqual(c, [("https://www.marinaguadeloupe.com/", "lieu"), ("https://www.doyleguides.com/bas-du-fort", "lieu"),
                             ("https://www.guadeloupe-parcnational.fr/", "ile"), ("https://www.douane.gouv.fr/plaisance", "pays")])
        # sans fait de clearance ni de statut : les pages du lieu seulement
        c = rf.candidats({**LIEU, "faits": [("vhf", "9", "C")]}, refs, connues)
        self.assertEqual([n for _, n in c], ["lieu", "lieu"])
        self.assertEqual(len(rf.candidats(LIEU, refs, {"nootic/abc": [f"https://www.doyleguides.com/p{i}" for i in range(20)]}, maximum=(5, 0, 0))), 5)

    def test_cibles_recherche_ports_d_abord(self):
        m = {**LIEU, "lieu": "m", "nom": "Anse", "type": "mouillage", "faits": [("clearance", "non", "0"), ("profondeur", "3", "0"), ("maree", "non", "0")]}
        p = {**LIEU, "lieu": "p", "nom": "Port", "faits": [("tirant_entree", "3", "C")]}
        c = rf.cibles_recherche([m, p, {**LIEU, "lieu": "r", "faits": [("maree", "non", "0")]}])
        self.assertEqual([x["lieu"] for x in c], ["p", "m"])  # le port d'abord ; le lieu sans fait prioritaire n'y est pas
        self.assertEqual([f[0] for f in c[1]["faits"]], ["clearance", "profondeur"])

    def test_fusionner_remplace_la_ligne_de_la_meme_page(self):
        with tempfile.TemporaryDirectory() as t:
            chemin = Path(t) / "faits.csv"
            V.ecrire([{"lieu": "nootic/abc", "champ": "vhf", "valeur": "9", "type": "E", "url": "https://www.marinaguadeloupe.com/", "date": "", "vu_le": "", "concorde": "oui"},
                      {"lieu": "nootic/abc", "champ": "vhf", "valeur": "9", "type": "P", "url": "https://www.doyleguides.com/x", "date": "", "vu_le": "", "concorde": "oui"}], chemin)
            n = rf.fusionner([{"lieu": "nootic/abc", "champ": "vhf", "valeur": "16", "type": "E", "url": "https://www.marinaguadeloupe.com/", "date": "2026-10",
                               "vu_le": "2026-12-30", "concorde": "non"}], chemin)
            self.assertEqual(n, 2)
            with open(chemin, encoding="utf-8") as f:
                lignes = list(csv.DictReader(f))
            self.assertEqual({(l["url"], l["valeur"], l["vu_le"]) for l in lignes},
                             {("https://www.marinaguadeloupe.com/", "16", "2026-12-30"), ("https://www.doyleguides.com/x", "9", "")})

    def test_sources_trouvees_relit_la_page(self):
        class Lecteur:
            def lire(self, url):
                return (200, PAGE) if "marinaguadeloupe" in url else (403, "")
        r = {"sources": [{"champ": "tirant_entree", "url": "https://www.marinaguadeloupe.com/infos", "verdict": "confirme", "valeur": ""},
                         {"champ": "clearance", "url": "https://www.noonsite.com/g", "verdict": "confirme", "valeur": ""},
                         {"champ": "vhf", "url": "https://www.bateaux.com/bas-du-fort", "verdict": "confirme", "valeur": ""}]}
        lignes, compte = rf.sources_trouvees(LIEU, r, Lecteur(), AUJOURDHUI)
        self.assertEqual([l["champ"] for l in lignes], ["tirant_entree"])
        self.assertEqual(compte, {"confirmes": 1, "contredits": 0, "absents": 0, "rejetes": 2})


class Verdict(unittest.TestCase):
    def test_annuaire_vaut_source_communautaire(self):
        self.assertEqual(V.typer("https://ports.marinelink.com/ports/port/anse-dufour"), "C")
        self.assertEqual(V.typer("https://www.marinaguadeloupe.com/"), "E")


    def test_grade_suit_le_verdict_relu(self):
        # un champ libre : par code, une autre formulation ne contredit pas ; une relecture (vu_le) qui dit « non » fait un X
        l = {"type": "E", "valeur": "Mouillage toléré", "url": "https://www.marinaguadeloupe.com/", "date": "", "vu_le": "", "concorde": "non"}
        self.assertEqual(V.grade("statut_detail", "Mouillage interdit dans le chenal", [l], AUJOURDHUI)[0], "0")
        self.assertEqual(V.grade("statut_detail", "Mouillage interdit dans le chenal", [{**l, "vu_le": "2026-12-30"}], AUJOURDHUI)[0], "X")
        self.assertEqual(V.grade("statut_detail", "Mouillage interdit dans le chenal", [{**l, "vu_le": "2026-12-30", "concorde": "oui"}], AUJOURDHUI)[0], "B")


if __name__ == "__main__":
    unittest.main()


class Compatibles(unittest.TestCase):
    def test_compatible(self):
        self.assertTrue(rf.compatible("longueur_max", "46", "150 pieds (45,7 m)"))  # unité métrique seule, 10 % près
        self.assertTrue(rf.compatible("places", "580", "587 places"))
        self.assertFalse(rf.compatible("longueur_max", "80", "24.4 m (80 ft)"))  # 80 pieds affichés comme 80 m : vraie contradiction
        self.assertTrue(rf.compatible("visiteurs", "oui", "reservation"))
        self.assertTrue(rf.compatible("amarrage", "ancre;bouee?", "bouee"))
        self.assertTrue(rf.compatible("nature", "ancre_bouee", "bouee"))
        self.assertFalse(rf.compatible("nature", "ancre", "marina"))
        self.assertFalse(rf.compatible("amarrage", "ancre", "bouee"))

    def test_absurde(self):
        self.assertTrue(rf.absurde("tirant_entree", "240 m"))
        self.assertFalse(rf.absurde("profondeur", "14.6 m (48 pieds)"))
        self.assertFalse(rf.absurde("longueur_max", "61 m (200 ft)"))


class Arbitrage(unittest.TestCase):
    ligne = {"lieu": "l", "champ": "profondeur", "valeur": "12 ft", "type": "C", "url": "https://x.org/p", "date": "", "vu_le": "2026-12-30", "concorde": "non"}

    def test_compatible_devient_confirmation(self):
        r = rf.appliquer_arbitrage(self.ligne, {"verdict": "compatible", "valeur": "", "motif": ""}, "3–4")
        self.assertEqual((r["concorde"], r["valeur"]), ("oui", "3–4"))

    def test_hors_sujet_retire(self):
        self.assertIsNone(rf.appliquer_arbitrage(self.ligne, {"verdict": "hors_sujet", "valeur": "", "motif": ""}, "3–4"))

    def test_contradiction_gardee_valeur_nettoyee(self):
        r = rf.appliquer_arbitrage(self.ligne, {"verdict": "contradiction", "valeur": "3,7 m", "motif": ""}, "2–3")
        self.assertEqual((r["concorde"], r["valeur"]), ("non", "3,7 m"))
        r = rf.appliquer_arbitrage(self.ligne, {"verdict": "contradiction", "valeur": "", "motif": ""}, "2–3")
        self.assertEqual(r["valeur"], "12 ft")
