"""python3 -m unittest discover -s site/tests

Véracité des faits (D148, site/veracite.py) : type d'une source d'après son adresse, indépendance, concordance des valeurs,
grade A/B/C/X/0, amorçage de la table depuis les propositions d'agents et les avis (sans les sources interdites).
"""
import csv
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent))
import veracite as v  # noqa: E402

J = date(2026, 12, 29)


def src(type_, valeur, url="", date_="2026-11", vu_le=""):
    return {"type": type_, "valeur": valeur, "url": url, "date": date_, "vu_le": vu_le}


class Sources(unittest.TestCase):
    def test_type_selon_le_domaine(self):
        self.assertIsNone(v.typer("https://www.noonsite.com/place/x"))
        self.assertIsNone(v.typer("https://vps5588.waterwayguide.com/x"))
        self.assertIsNone(v.typer(""))  # connaissance du modèle : pas d'adresse
        self.assertEqual(v.typer("https://www.douane.gouv.fr/x.pdf"), "O")
        self.assertEqual(v.typer("https://customs.gov.vc/contact"), "O")
        self.assertEqual(v.typer("https://www.igymarinas.com/marinas/rodney-bay-marina/"), "E")
        self.assertEqual(v.typer("https://www.port-royan.com/tarifs"), "E")
        self.assertEqual(v.typer("https://www.openstreetmap.org/copyright"), "D")
        self.assertEqual(v.typer("https://doyleguides.com/windward-updated-guides/"), "P")
        self.assertEqual(v.typer("https://www.youtube.com/watch?v=x"), "C")
        # sources-reference.csv connaît le genre du domaine
        self.assertEqual(v.typer("https://www.tobagocays.org/regulations-fees/", {"tobagocays.org": "parc"}), "O")
        self.assertEqual(v.typer("https://www.exemple.org/", {"exemple.org": "web"}), "C")

    def test_domaine_et_independance(self):
        self.assertEqual(v.domaine("https://www.portsducalvados.fr/a"), "portsducalvados.fr")
        self.assertEqual(v.domaine("https://customs.gov.vc/contact"), "customs.gov.vc")
        self.assertEqual(v.independants([src("O", "a", "https://x.gov.vc/1"), src("O", "a", "https://x.gov.vc/2")]), 1)
        self.assertEqual(v.independants([src("M", "a"), src("M", "a", date_="2026-10")]), 2)


class Valeurs(unittest.TestCase):
    def test_concordance(self):
        self.assertEqual(v.concorde("tirant_max", "4,3", "4.3 m"), "oui")
        self.assertEqual(v.concorde("profondeur", "3–6", "3-6"), "oui")
        self.assertEqual(v.concorde("profondeur", "3–6", "2-4"), "non")
        self.assertEqual(v.concorde("fond", "sable;herbier", "herbier;sable"), "oui")
        self.assertEqual(v.concorde("nature", "bouee", "bouees"), "oui")  # pluriel d'une valeur permise
        self.assertEqual(v.concorde("clearance", "oui", "non"), "non")
        self.assertEqual(v.concorde("clearance_detail", "douane au quai", "bureau au quai des ferries"), "")  # texte libre : pas comparable


class Grade(unittest.TestCase):
    def test_a_b_c_0(self):
        self.assertEqual(v.grade("places", "253", [], J)[0], "0")
        self.assertEqual(v.grade("places", "253", [src("E", "253", "https://igymarinas.com/x")], J)[0], "B")
        self.assertEqual(v.grade("places", "253", [src("E", "253", "https://igymarinas.com/x"), src("P", "253", "https://tyha.co.uk/x")], J)[0], "A")
        self.assertEqual(v.grade("places", "253", [src("E", "253", "https://igymarinas.com/x"), src("E", "253", "https://igymarinas.com/y")], J)[0], "B")
        self.assertEqual(v.grade("fond", "sable", [src("C", "sable", "https://blog.x/1")], J)[0], "C")
        self.assertEqual(v.grade("fond", "sable", [src("C", "sable", "https://blog.x/1"), src("M", "sable")], J)[0], "B")

    def test_fraicheur_des_faits_perissables(self):
        vieille = [src("E", "20", "https://marina.x/tarifs", "2023-01")]
        self.assertEqual(v.grade("prix_montant", "20", vieille, J)[0], "C")  # périssable, source de plus de 24 mois
        self.assertEqual(v.grade("profondeur", "5", [src("E", "5", "https://marina.x/plan", "2023-01")], J)[0], "B")  # durable
        revue = [src("E", "20", "https://marina.x/tarifs", "2023-01", vu_le="2026-12")]
        self.assertEqual(v.grade("prix_montant", "20", revue, J)[0], "B")  # page officielle encore en ligne
        anciennes = [src("C", "sable", "https://a.x/1", "2022-01"), src("C", "sable", "https://b.x/1", "2022-01")]
        self.assertEqual(v.grade("fond", "sable", anciennes, J)[0], "C")  # deux non officielles mais pas récentes

    def test_contradictions(self):
        g, detail = v.grade("clearance", "non", [src("O", "oui", "https://customs.gov.x/ports", "2026-12")], J)
        self.assertEqual((g, detail["officiel"]), ("X", "oui"))
        # une officielle plus récente concordante tranche : la contradiction ancienne ne compte plus
        g, _ = v.grade("clearance", "oui", [src("O", "oui", "https://customs.gov.x/ports", "2026-12"), src("E", "non", "https://marina.x/faq", "2025-01")], J)
        self.assertEqual(g, "B")
        # une officielle plus récente qui contredit l'emporte sur une concordante
        g, detail = v.grade("places", "300", [src("E", "300", "https://marina.x/old", "2024-01"), src("E", "253", "https://igy.x/new", "2026-11")], J)
        self.assertEqual((g, detail["officiel"]), ("X", "253"))
        # deux sources comparables qui se contredisent, sans officielle : X
        self.assertEqual(v.grade("fond", "sable", [src("C", "sable", "https://a.x/1"), src("C", "vase", "https://b.x/1")], J)[0], "X")


class Amorcage(unittest.TestCase):
    def test_agents_sans_les_sources_interdites(self):
        with tempfile.TemporaryDirectory() as tmp:
            chemin = Path(tmp) / "ia.csv"
            with chemin.open("w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, ["lieu", "champ", "valeur", "confiance", "source", "url", "justification", "date", "relu"])
                w.writeheader()
                w.writerow({"lieu": "l1", "champ": "places", "valeur": "253", "source": "web", "url": "https://www.igymarinas.com/x", "date": "2026-11-25", "relu": "oui"})
                w.writerow({"lieu": "l1", "champ": "visiteurs", "valeur": "non", "source": "web", "url": "https://www.noonsite.com/x", "date": "2026-11-25", "relu": "oui"})
                w.writerow({"lieu": "l1", "champ": "fond", "valeur": "sable", "source": "connaissance", "url": "", "date": "2026-11-25", "relu": "oui"})
                w.writerow({"lieu": "l1", "champ": "vhf", "valeur": "16", "source": "web", "url": "https://www.marina.x/", "date": "2026-11-25", "relu": "non"})
            lignes, interdites = v.lignes_agents((chemin,), {})
        self.assertEqual([(l["champ"], l["type"], l["date"]) for l in lignes], [("places", "E", "2026-11-25")])
        self.assertEqual(interdites, [{"lieu": "l1", "champ": "visiteurs", "valeur": "non", "domaine": "noonsite.com"}])

    def test_membres(self):
        avis = {"l1": [{"visite": "2026-11", "faits": {"fond": ["sable", "herbier"], "amarrage": "ancre", "profondeur_m": 5,
                                                         "prix_montant": 0, "prix_unite": "nuit"}}]}
        lignes = {(l["champ"], l["valeur"]) for l in v.lignes_membres(avis)}
        self.assertEqual(lignes, {("fond", "herbier;sable"), ("amarrage", "ancre"), ("profondeur", "5"), ("prix_montant", "0"), ("prix_devise", "EUR")})
        self.assertTrue(all(l["type"] == "M" and l["date"] == "2026-11" for l in v.lignes_membres(avis)))

    def test_table_lue_et_ecrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            chemin = Path(tmp) / "faits-sources.csv"
            v.ecrire([{"lieu": "l1", "champ": "places", "valeur": "253", "type": "E", "url": "https://igy.x/", "date": "2026-11", "vu_le": "", "concorde": "oui"}], chemin)
            table = v.lire(chemin)
        self.assertEqual(list(table), [("l1", "places")])
        self.assertEqual(table[("l1", "places")][0]["type"], "E")

    def test_calcul_d_une_fiche(self):
        lieux = [{"ext_key": "l1", "nom": "Port X", "type": "port_marina", "zone_key": "z", "statut_publication": "publie"}]
        vues = {"l1": {"places": "253", "clearance": "non", "svc_wifi": "sur_place"}}
        table = {("l1", "places"): [src("E", "253", "https://igy.x/")], ("l1", "clearance"): [src("O", "oui", "https://customs.gov.x/", "2026-12")]}
        interdites = [{"lieu": "l1", "champ": "svc_wifi", "valeur": "sur_place", "domaine": "noonsite.com"}]
        res = v.calculer(lieux, vues, table, interdites, J, {"l1": "LC"}, antilles={"LC"})
        f = res["fiches"][0]
        self.assertEqual(f["grades"], {"A": 0, "B": 1, "C": 0, "X": 1, "0": 1})
        self.assertEqual((f["x"][0]["champ"], f["x"][0]["officiel"]), ("clearance", "oui"))
        self.assertEqual(f["interdites"], [{"champ": "svc_wifi", "valeur": "sur_place", "domaine": "noonsite.com"}])
        self.assertEqual(res["antilles"]["decision"]["0"], 0)
        self.assertEqual(res["indicateurs"]["interdites"], 1)

    def test_json_de_l_admin_en_ligne(self):
        """Ce que la nuit écrit sur `donnees` et que admin/veracite.js lit tel quel (/api/veracite du Worker)."""
        import json
        lieux = [{"ext_key": "l1", "nom": "Port É", "type": "port_marina", "zone_key": "z", "statut_publication": "publie"}]
        table = {("l1", "clearance"): [src("O", "oui", "https://customs.gov.x/", "2026-12"), src("C", "non", "https://forum.x/")]}
        res = v.calculer(lieux, {"l1": {"clearance": "non"}}, table, [], J, {"l1": "LC"}, {"l1": "/ports/x/"}, {"LC": "Sainte-Lucie"}, {"LC"})
        with tempfile.TemporaryDirectory() as dos:
            chemin = Path(dos) / "veracite.json"
            v.ecrire_json(res, chemin)
            texte = chemin.read_text(encoding="utf-8")
        self.assertEqual(json.loads(texte), res)
        self.assertNotIn(", ", texte[:200])  # compact : servi sans être relu
        self.assertIn("Port É", texte)  # UTF-8, pas d'échappement \\u
        self.assertEqual(set(res), {"date", "indicateurs", "antilles", "fiches"})
        f = res["fiches"][0]
        for cle in ("k", "nom", "type", "pays_nom", "publie", "antilles", "faits", "grades", "x", "zero_decision", "interdites"):
            self.assertIn(cle, f)  # les champs que lit la vue
        self.assertEqual((f["pays_nom"], f["url"], f["x"][0]["champ"]), ("Sainte-Lucie", "/ports/x/", "clearance"))
        self.assertEqual({"type", "valeur", "url", "date"}, set(f["x"][0]["sources"][0]))
        self.assertEqual(res["antilles"]["x"], 1)


if __name__ == "__main__":
    unittest.main()


class Publication(unittest.TestCase):
    """D148 lot 3 : la page montre A et B, marque C « à confirmer » hors du score, dit « sources divergentes » pour un X de décision,
    retire les autres X et tous les 0."""
    A = {"places": "253", "vhf": "16", "svc_wifi": "sur_place", "fond": "sable", "clearance": "non", "tirant_entree": "4", "nature": "marina",
         "_fondateur": {"places", "svc_wifi"}, "_auto": {"fond"}, "_web": set(), "_lieu": "l1"}
    G = {"places": "A", "vhf": "B", "svc_wifi": "C", "fond": "0", "clearance": "0", "tirant_entree": "X", "nature": "X"}

    def test_publier(self):
        p = v.publier(self.A, "l1", "", J, grades=self.G)
        self.assertEqual({k: x for k, x in p.items() if not k.startswith("_")}, {"places": "253", "vhf": "16", "svc_wifi": "sur_place"})
        self.assertEqual((p["_web"], p["_c"], p["_x"]), ({"svc_wifi"}, {"svc_wifi"}, {"tirant_entree", "nature"}))  # deux faits de décision en X
        self.assertEqual((p["_fondateur"], p["_auto"]), ({"places", "svc_wifi"}, set()))
        self.assertIsNone(v.publier(None))
        p = v.publier({"statut": "bouees", "statut_detail": "Ancre interdite", "fond": "sable"}, "l1", "", J, grades={"statut": "0", "statut_detail": "X", "fond": "0"})
        self.assertEqual((sorted(k for k in p if not k.startswith("_")), p["_web"], p["_x"]), (["statut", "statut_detail"], {"statut", "statut_detail"}, set()))  # la sécurité reste

    def test_incoherences(self):
        a = {"amarrage": "ancre;bouee", "statut": "bouees", "clearance": "non", "svc_laverie": "sur_place", "svc_eau": "sur_place"}
        o = v.incoherences(a, "Port d’entrée : douane au quai. Pas de laverie au village ; eau au ponton.")
        self.assertEqual(set(o), {"amarrage", "clearance", "svc_laverie"})
        self.assertEqual(v.incoherences({"amarrage": "bouee", "statut": "bouees"}, ""), {})
        p = v.publier(a, "l1", "Port d’entrée : douane au quai.", J, grades={"clearance": "B", "amarrage": "A", "statut": "A"})
        self.assertNotIn("clearance", p)  # contredit par le texte : X de décision
        self.assertIn("clearance", p["_x"])

    def test_divergent(self):
        picto = ("bateaux", "sailboat", "Bateaux", "Non renseigné", "inconnu")
        self.assertEqual(v.divergent(picto, {"_x": {"tirant_entree"}}, {"bateaux": ("tirant_poste", "tirant_entree")})[3], v.SOURCES_DIVERGENTES)
        self.assertEqual(v.divergent(picto, {"_x": set()}, {"bateaux": ("tirant_entree",)}), picto)
        self.assertEqual(v.divergent(("vhf", "radio", "VHF", "Canal 16", "info"), {"_x": {"vhf"}}, {"vhf": ("vhf",)})[3], "Canal 16")

    def test_score_avec_les_c_plafonne(self):
        import evaluation
        a = {"abri_vent": "alizes", "roulis": "calme", "_c": {"roulis"}, "_lieu": "x"}
        s = evaluation.evaluer(a)
        self.assertIsNotNone(next(c for c in s["criteres"] if c["cle"] == "roulis")["valeur"])  # règle transitoire : les C notent
        self.assertEqual(s["a_confirmer"], 1)
        self.assertNotEqual(s["confiance"], "elevee")

    def test_grades_fiche_sans_source_vaut_c(self):
        a = {"fond": "sable", "places": "12", "svc_wifi": "sur_place", "_web": {"svc_wifi"}}
        g = v.grades_fiche("l1", a, J, table_={}, interdites=[("places", "12")])
        self.assertEqual(g, {"fond": "C", "places": "0", "svc_wifi": "0"})  # guide = C ; source interdite et agent non relu = 0
        g = v.grades_fiche("l1", dict(a, _guide={"places"}), J, table_={}, interdites=[("places", "12")])
        self.assertEqual(g["places"], "C")  # le guide donne aussi la valeur : la source interdite ne l'efface pas
        g = v.grades_fiche("l1", a, J, table_={}, interdites=[], gemini={"svc_wifi": "sur_place", "fond": "roche"})
        self.assertEqual((g["svc_wifi"], g["fond"]), ("C", "C"))  # fichier Gemini du fondateur : C comme le guide, même non relu
        g = v.grades_fiche("l1", a, J, table_={}, interdites=[], gemini={"svc_wifi": "absent"})
        self.assertEqual(g["svc_wifi"], "0")  # la valeur affichée n'est pas celle du fichier : agent non relu, 0
