"""python3 -m unittest discover -s etl/tests

Veille du calendrier (etl/veille_evenements.py) : dates par règle, iCalendar, JSON-LD, API Tribe, rapprochement des noms,
passage complet sans réseau (le calendrier et l'état restent dans un dossier temporaire).
"""
import csv
import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import veille_evenements as v  # noqa: E402

AUJ = date(2026, 11, 27)


def ev(id_, nom, mois, quand, prochaine="", zone="LC/ile:Sainte-Lucie", url=""):
    return {"id": id_, "nom": nom, "genre": "festival", "zone": zone, "lieux": "", "ville": "", "lat": "14", "lon": "-61",
            "mois": mois, "quand": quand, "prochaine": prochaine, "texte": "t", "conseil": "", "source": "", "url": url,
            "confiance": "haute", "date": "2026-11-25", "relu": "oui"}


class Regles(unittest.TestCase):
    def p(self, quand):
        return v.prochaine_par_regle(quand, AUJ)

    def test_paques(self):
        self.assertEqual(v.paques(2027), date(2027, 3, 28))
        self.assertEqual(v.paques(2026), date(2026, 4, 5))

    def test_dates_fixes(self):
        self.assertEqual(self.p("29 juin (saint Pierre)"), "2027-06-29/2027-06-29")
        self.assertEqual(self.p("12 et 13 décembre (veille et jour de la sainte Lucie)"), "2026-12-12/2026-12-13")
        self.assertEqual(self.p("du 16 au 24 décembre, chaque matin avant l'aube"), "2026-12-16/2026-12-24")
        self.assertEqual(self.p("31 décembre à minuit"), "2026-12-31/2026-12-31")
        self.assertEqual(self.p("22 mai, jour férié"), "2027-05-22/2027-05-22")

    def test_jours_du_mois(self):
        self.assertEqual(self.p("premier dimanche de janvier"), "2027-01-03/2027-01-03")
        self.assertEqual(self.p("dernier samedi de juillet"), "2027-07-31/2027-07-31")
        self.assertEqual(self.p("dernier week-end de février"), "2027-02-27/2027-02-28")
        self.assertEqual(self.p("premier week-end de juillet"), "2027-07-03/2027-07-04")
        self.assertIsNone(self.p("premier week-end d'août (fête de l'Émancipation)"))  # 1er août 2027 un dimanche : ambigu
        self.assertIsNone(self.p("dernier week-end de juillet"))  # samedi 31 juillet 2027, dimanche en août

    def test_fetes_mobiles(self):
        self.assertEqual(self.p("du Vendredi saint au lundi de Pâques"), "2027-03-26/2027-03-29")
        self.assertEqual(self.p("lundi et mardi gras (février ou début mars)"), "2027-02-08/2027-02-09")
        self.assertEqual(self.p("week-end de la Pentecôte"), "2027-05-15/2027-05-17")

    def test_phrases_vagues_sans_regle(self):
        for q in ("29 juin (saint Pierre et saint Paul) ou le dimanche le plus proche", "du 9 au 19 décembre environ",
                  "dernier dimanche de novembre et 1er décembre", "dernier week-end d'octobre, trois jours", "tous les vendredis soir",
                  "fin juillet, après le carnaval national", "15 août (Assomption) et jours suivants", "mai des années paires"):
            self.assertIsNone(self.p(q), q)

    def test_edition_de_cette_annee_pas_encore_finie(self):
        self.assertEqual(v.prochaine_par_regle("du 16 au 24 décembre", date(2026, 12, 20)), "2026-12-16/2026-12-24")


class Lectures(unittest.TestCase):
    def test_ics(self):
        t = ("BEGIN:VCALENDAR\r\nBEGIN:VEVENT\r\nDTSTART:20261025T090000Z\r\nDTEND:20261026T020000Z\r\nSUMMARY:Creole Day (Jounen\r\n"
             "  Kwéyòl)\r\nSTATUS:CONFIRMED\r\nEND:VEVENT\r\nBEGIN:VEVENT\r\nDTSTART;VALUE=DATE:20270629\r\nDTEND;VALUE=DATE:20270630\r\n"
             "SUMMARY:Fête\\, pêcheurs\r\nSTATUS:CANCELLED\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n")
        a, b = v.lire_ics(t)
        self.assertEqual((a["nom"], a["debut"], a["fin"]), ("Creole Day (Jounen Kwéyòl)", date(2026, 10, 25), date(2026, 10, 25)))
        self.assertEqual((b["nom"], b["debut"], b["fin"], b["statut"]), ("Fête, pêcheurs", date(2027, 6, 29), date(2027, 6, 29), "annule"))

    def test_jsonld(self):
        page = ('<script type="application/ld+json">{"@type":"BreadcrumbList"}</script><script type="application/ld+json">'
                '{"@graph":[{"@type":"MusicEvent","name":"Jazz &amp; Arts","startDate":"2027-04-30T19:00:00-04:00",'
                '"endDate":"2027-05-09","eventStatus":"https://schema.org/EventCancelled","location":{"name":"Pigeon Island"}}]}</script>')
        (e,) = v.lire_jsonld(page)
        self.assertEqual((e["nom"], e["debut"], e["fin"], e["statut"], e["lieu"]),
                         ("Jazz & Arts", date(2027, 4, 30), date(2027, 5, 9), "annule", "Pigeon Island"))

    def test_tribe(self):
        rep = {"events": [{"title": "Carriacou Regatta Festival", "start_date": "2027-07-30 00:00:00", "end_date": "2027-08-02 23:59:59",
                           "url": "https://x/e", "venue": {"venue": "Carriacou", "geo_lat": "12.48", "geo_lng": "-61.45"}}]}
        (e,) = v.lire_tribe(rep)
        self.assertEqual((e["debut"], e["fin"], e["lat"]), (date(2027, 7, 30), date(2027, 8, 2), 12.48))

    def test_liens_ics_du_meme_site(self):
        page = '<a href="/a.ics">x</a><a href="https://autre.org/b.ics">y</a><a href="/a.ics">z</a>'
        self.assertEqual(v.liens_ics(page, "https://stlucia.org/fetes/"), ["https://stlucia.org/a.ics"])

    def test_empreinte_ignore_scripts(self):
        self.assertEqual(v.empreinte("<p>Agenda</p><script>var t=1</script>"), v.empreinte("<p>Agenda</p>  <script>var t=2</script>"))
        self.assertNotEqual(v.empreinte("<p>Agenda</p>"), v.empreinte("<p>Agenda 2027</p>"))


class Rapprochement(unittest.TestCase):
    CONNUS = [ev("gd/regatta", "Carriacou Regatta Festival", "7;8", "début août", zone="GD"),
              ev("gd/carnival", "Carriacou Carnival (Kayak Mas)", "2;3", "février", zone="GD"),
              ev("gd/sailing", "Pure Grenada Sailing Week", "1;2", "fin janvier", zone="GD")]

    def r(self, nom, debut, fin):
        x = v.rapprocher({"nom": nom, "debut": debut, "fin": fin}, self.CONNUS)
        return x and x["id"]

    def test_nom_et_mois(self):
        self.assertEqual(self.r("Carriacou Regatta Festival 2027", date(2027, 7, 30), date(2027, 8, 2)), "gd/regatta")
        self.assertEqual(self.r("Pure Grenada Sailing Week 2027", date(2027, 1, 25), date(2027, 1, 30)), "gd/sailing")

    def test_nom_voisin_mais_autre_evenement(self):
        self.assertIsNone(self.r("Carriacou Carnival Cooldown", date(2027, 2, 12), date(2027, 2, 16)))

    def test_mois_different(self):
        self.assertIsNone(self.r("Carriacou Regatta Festival", date(2027, 3, 1), date(2027, 3, 2)))


class FauxLecteur:
    def __init__(self, pages):
        self.pages = pages

    def lire(self, url):
        base = url.split("?")[0]
        return (200, self.pages[base]) if base in self.pages else (404, "")


class Passage(unittest.TestCase):
    def setUp(self):
        self.dossier = Path(tempfile.mkdtemp())
        self.lignes = [
            ev("lc/jazz", "Saint Lucia Jazz & Arts Festival", "4;5", "fin avril – début mai", "2027-04-16/2027-04-25",
               url="https://stlucia.org/fetes/"),
            ev("lc/rose", "Fête de La Rose", "8", "30 août (fête de sainte Rose de Lima)", "2025-08-30/2025-08-30"),
            ev("lc/mango", "Mango Bowl Regatta", "11", "dernier week-end de novembre, à confirmer", "2025-11-28/2025-11-30"),
            ev("lc/arc", "Arrivée de l'ARC", "12", "du 9 au 19 décembre environ", "2026-12-09/2026-12-19", url="https://mort.org/"),
        ]
        self.registre = [
            {"id": "stlucia", "zone": "LC", "url": "https://stlucia.org/fetes/", "format": "page", "suivi": "oui"},
            {"id": "mort", "zone": "LC", "url": "https://mort.org/", "format": "page", "suivi": "oui"},
            {"id": "presse", "zone": "LC", "url": "https://presse.lc/2024/x", "format": "page", "suivi": "non"},
        ]
        jsonld = ('<script type="application/ld+json">[{"@type":"Event","name":"Saint Lucia Jazz and Arts Festival 2027",'
                  '"startDate":"2027-04-30","endDate":"2027-05-09"},{"@type":"Event","name":"Creole Heritage Month Launch",'
                  '"startDate":"2027-10-01"}]</script>')
        self.lecteur = FauxLecteur({"https://stlucia.org/fetes/": jsonld})

    def test_passage(self):
        etat = {"sources": {"mort": {"echecs": 1}}}
        bilan = v.passage(self.lignes, self.registre, etat, self.lecteur, AUJ)
        par_id = {x["id"]: x for x in self.lignes}
        self.assertEqual(par_id["lc/jazz"]["prochaine"], "2027-04-30/2027-05-09")  # lue sur la source
        self.assertEqual(par_id["lc/jazz"]["date"], AUJ.isoformat())
        self.assertEqual(par_id["lc/rose"]["prochaine"], "2027-08-30/2027-08-30")  # règle
        self.assertEqual(par_id["lc/rose"]["date"], "2026-11-25")
        self.assertEqual(par_id["lc/mango"]["prochaine"], "")  # passée, sans règle : retirée
        self.assertEqual(par_id["lc/arc"]["prochaine"], "2026-12-09/2026-12-19")  # à venir : gardée
        self.assertEqual([c["nom"] for c in etat["candidats"]], ["Creole Heritage Month Launch"])
        self.assertEqual([s["type"] for s in etat["signalements"]], ["source injoignable", "date déplacée"])  # 16/04 → 30/04
        self.assertEqual(etat["signalements"][0]["evenements"], ["lc/arc"])
        self.assertNotIn("presse", etat["sources"])
        self.assertEqual((bilan["changements"], bilan["lues"], bilan["sources"]), (3, 1, 2))

    def test_page_changee_sans_donnees_a_lire(self):
        lecteur = FauxLecteur({"https://stlucia.org/fetes/": "<p>Agenda 2027</p>", "https://mort.org/": "<p>ARC</p>"})
        etat = {"sources": {}}
        v.passage(self.lignes, self.registre, etat, lecteur, AUJ)
        self.assertFalse(etat["sources"]["stlucia"].get("a_lire"))  # premier passage : référence
        lecteur.pages["https://stlucia.org/fetes/"] = "<p>Agenda 2027, nouvelles dates</p>"
        bilan = v.passage(self.lignes, self.registre, etat, lecteur, AUJ)
        self.assertTrue(etat["sources"]["stlucia"]["a_lire"])
        self.assertFalse(etat["sources"]["mort"].get("a_lire"))
        self.assertEqual(bilan["a_lire"], 1)

    def test_run_ecrit_calendrier_et_etat(self):
        cal, reg, etat = self.dossier / "ev.csv", self.dossier / "sources.csv", self.dossier / "etat.json"
        with open(cal, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=v.evenements.COLONNES)
            w.writeheader()
            w.writerows(self.lignes)
        v.ecrire_registre(self.registre, reg)
        v.run([], chemin_ev=cal, registre_csv=reg, etat_json=etat, lecteur=self.lecteur)
        with open(cal, newline="", encoding="utf-8") as f:
            self.assertEqual({x["id"]: x["prochaine"] for x in csv.DictReader(f)}["lc/rose"], "2027-08-30/2027-08-30")
        self.assertEqual(json.loads(etat.read_text(encoding="utf-8"))["passage"]["candidats"], 1)


class Amorcer(unittest.TestCase):
    def test_presse_non_suivie_et_lignes_gardees(self):
        lignes = [ev("a", "A", "1", "q", url="https://rci.fm/martinique/x"), ev("b", "B", "1", "q", url="https://stlucia.org/fetes/"),
                  ev("c", "C", "1", "q", url="https://www.govt.lc/news/x"), ev("d", "D", "1", "q", url="https://stlucia.org/fetes/")]
        garde = {"id": "x", "zone": "LC", "url": "https://stlucia.org/fetes/", "format": "page", "suivi": "non", "note": "à la main"}
        reg = {x["url"]: x for x in v.amorcer(lignes, [garde])}
        self.assertEqual(reg["https://rci.fm/martinique/x"]["suivi"], "non")
        self.assertEqual(reg["https://www.govt.lc/news/x"]["suivi"], "non")
        self.assertEqual(reg["https://stlucia.org/fetes/"]["note"], "à la main")
        self.assertIn(v.AGENDAS[0]["url"], reg)
        self.assertEqual(len(reg), 4)



# ---- Lot 2 : Gemini (faux appels, aucun réseau) ----
import veille_gemini as g  # noqa: E402

PAGE = ("<html><head><title>x</title></head><body><h1>Events</h1><p>Bequia Music Festival : January 14-17, 2027, Lower Bay.</p>"
        "<p>Easterval Union Island, 3 April 2027</p><p>Rien d'autre.</p></body></html>")
GOUYAVE = {"ext_key": "k/Gouyave", "zone_key": "GD/ile:Grenade", "type": "mouillage", "nom": "Gouyave Anchorage", "lat": 12.17, "lon": -61.73}
D = {"lieux": [GOUYAVE, {"ext_key": "k/Port Elizabeth", "zone_key": "VC/ile:Bequia", "type": "port_marina", "nom": "Port Elizabeth",
                         "lat": 13.01, "lon": -61.24}],
     "par_cle": {"GD": {"nom": "Grenade"}, "GD/ile:Grenade": {"nom": "Grenade"}, "VC": {"nom": "Saint-Vincent"},
                 "VC/ile:Bequia": {"nom": "Bequia"}}}


class FausseIA:
    """Réponses de Gemini rangées par genre de demande ; compte les appels."""

    def __init__(self, editions=None, redaction=None):
        self.reponses = {"editions": {"editions": editions or []}, "redaction": redaction}
        self.vus = []

    def __call__(self, cle, modele, consigne, schema):
        genre = "editions" if "editions" in schema["properties"] else "redaction"
        self.vus.append(genre)
        return self.reponses[genre]


REDACTION = {"pertinent": True, "genre": "gastronomie", "quand": "fin janvier", "conseil": "",  "ville": "Gouyave",
             "texte": "Une soirée de poissons grillés et de musique dans le village de pêcheurs, ouverte à tous."}


class PurGemini(unittest.TestCase):
    def test_date_dans_texte(self):
        t = g.texte_visible(PAGE)
        self.assertTrue(g.date_dans_texte(date(2027, 1, 14), t))
        self.assertTrue(g.date_dans_texte(date(2027, 4, 3), t))
        self.assertFalse(g.date_dans_texte(date(2027, 1, 15), t))
        self.assertTrue(g.date_dans_texte(date(2027, 6, 29), "le 29 juin, bénédiction des barques"))
        self.assertTrue(g.date_dans_texte(date(2027, 6, 29), "2027-06-29"))
        self.assertTrue(g.date_dans_texte(date(2027, 3, 5), "March 5th"))

    def test_texte_visible_et_extrait(self):
        t = g.texte_visible(PAGE)
        self.assertNotIn("<", t)
        self.assertEqual(t.splitlines()[0], "Events")
        self.assertIn("January 14-17", g.extrait(t))

    def test_controles_de_redaction(self):
        genres = {"gastronomie": 1}
        self.assertIsNone(g.controle_redaction(REDACTION, PAGE, genres))
        self.assertEqual(g.controle_redaction(dict(REDACTION, pertinent=False), PAGE, genres), "hors sujet")
        self.assertEqual(g.controle_redaction(dict(REDACTION, texte="Selon l'office, une fête."), PAGE, genres), "texte cite une source")
        copie = dict(REDACTION, texte="Bequia Music Festival : January 14-17, 2027, Lower Bay, une fête.")
        self.assertEqual(g.controle_redaction(copie, "Bequia Music Festival January 14-17, 2027, Lower Bay.", genres), "texte recopie la page")
        self.assertEqual(g.controle_redaction(dict(REDACTION, genre="cricket"), PAGE, genres), "genre inconnu")


class ClientGemini(unittest.TestCase):
    def setUp(self):
        self.cache = Path(tempfile.mkdtemp()) / "ia.json"

    def test_cache_et_dates_verifiees(self):
        faux = FausseIA(editions=[{"nom": "Bequia Music Festival", "debut": "2027-01-14", "fin": "2027-01-17", "statut": "prevue"},
                                  {"nom": "Inventé", "debut": "2027-02-02", "fin": "2027-02-02", "statut": "prevue"}])
        ia = g.Gemini("k", cache=self.cache, appel=faux, pause=0)
        lues, ecartees = ia.extraire("VC", [], g.texte_visible(PAGE), AUJ)
        self.assertEqual([e["nom"] for e in lues], ["Bequia Music Festival"])
        self.assertEqual([e["nom"] for e in ecartees], ["Inventé"])
        ia.enregistrer()
        ia2 = g.Gemini("k", cache=self.cache, appel=faux, pause=0)
        ia2.extraire("VC", [], g.texte_visible(PAGE), AUJ)
        self.assertEqual((faux.vus, ia2.appels), (["editions"], 0))  # deuxième fois : le cache répond

    def test_quota_puis_arret(self):
        essais = []

        def quota(*_):
            essais.append(1)
            raise RuntimeError("429")
        ia = g.Gemini("k", cache=self.cache, appel=quota, pause=0)
        self.assertEqual(ia.extraire("VC", [], "x", AUJ), (None, []))
        self.assertEqual((len(essais), ia.arret), (2, "Gemini : 429"))  # un nouvel essai, puis plus rien ce passage
        self.assertEqual(ia.rediger({}, "x", {"regate": 1}), (None, "Gemini : 429"))
        self.assertEqual(len(essais), 2)


class PassageAvecGemini(unittest.TestCase):
    def setUp(self):
        self.cache = Path(tempfile.mkdtemp()) / "ia.json"
        self.registre = [{"id": "bequia", "zone": "VC", "url": "https://bequia.travel/events.html", "format": "page", "suivi": "oui"},
                         {"id": "grenade", "zone": "GD", "url": "https://puregrenada.com/api", "format": "tribe", "suivi": "oui"}]
        self.lignes = [ev("vc/music", "Bequia Music Festival", "1;2", "dernière semaine de janvier", "2026-01-28/2026-02-01",
                          zone="VC/ile:Bequia")]  # édition passée : la date lue par Gemini la remplace

    def lecteur(self, page):
        tribe = json.dumps({"events": [{"title": "Gouyave Fish Friday Special", "start_date": "2027-01-29 18:00:00",
                                        "end_date": "2027-01-29 23:00:00", "url": "https://puregrenada.com/e/fish",
                                        "description": "<p>Grilled fish and music in Gouyave.</p>", "venue": {"venue": "Gouyave"}}]})
        return FauxLecteur({"https://bequia.travel/events.html": page, "https://puregrenada.com/api": tribe})

    def test_page_changee_lue_et_nouvel_evenement_publie(self):
        etat = {"sources": {"bequia": {"empreinte": "ancienne"}}}
        faux = FausseIA(editions=[{"nom": "Bequia Music Festival", "debut": "2027-01-14", "fin": "2027-01-17", "statut": "prevue"}],
                        redaction=REDACTION)
        ia = g.Gemini("k", cache=self.cache, appel=faux, pause=0)
        bilan = v.passage(self.lignes, self.registre, etat, self.lecteur(PAGE), AUJ, ia=ia, charger=lambda: D)
        par_id = {x["id"]: x for x in self.lignes}
        self.assertEqual(par_id["vc/music"]["prochaine"], "2027-01-14/2027-01-17")  # lue par Gemini, date vérifiée dans la page
        self.assertFalse(etat["sources"]["bequia"]["a_lire"])
        nouveau = par_id["gd/gouyave-fish-friday-special/gouyave"]
        self.assertEqual((nouveau["genre"], nouveau["lieux"], nouveau["relu"], nouveau["prochaine"]),
                         ("gastronomie", "k/Gouyave", "oui", "2027-01-29/2027-01-29"))  # position par l'escale qui nomme Gouyave
        self.assertEqual(bilan["nouveaux"], 1)
        self.assertNotIn("description", etat["candidats"][0])
        self.assertEqual(sorted(faux.vus), ["editions", "redaction"])

    def test_gemini_ne_remplace_pas_une_edition_annoncee(self):
        self.lignes.append(ev("vc/easterval", "Easterval", "4", "week-end de Pâques", "2027-03-26/2027-03-29", zone="VC/ile:Union"))
        etat = {"sources": {"bequia": {"empreinte": "ancienne"}}}
        faux = FausseIA(editions=[{"nom": "Easterval", "debut": "2027-04-03", "fin": "2027-04-03", "statut": "prevue"}])
        ia = g.Gemini("k", cache=self.cache, appel=faux, pause=0)
        v.passage(self.lignes, [self.registre[0]], etat, self.lecteur(PAGE), AUJ, ia=ia, charger=lambda: D)
        self.assertEqual(self.lignes[1]["prochaine"], "2027-03-26/2027-03-29")
        self.assertEqual([s["type"] for s in etat["signalements"]], ["date à vérifier"])

    def test_sans_position_pas_de_publication(self):
        faux = FausseIA(redaction=dict(REDACTION, ville="Sauteurs"))
        ia = g.Gemini("k", cache=self.cache, appel=faux, pause=0)
        reg = [self.registre[1]]
        lecteur = self.lecteur("")
        lecteur.pages["https://puregrenada.com/api"] = lecteur.pages["https://puregrenada.com/api"].replace("Gouyave", "Sauteurs")
        etat = {"sources": {}}
        v.passage(self.lignes, reg, etat, lecteur, AUJ, ia=ia, charger=lambda: D)
        self.assertEqual(etat["candidats"][0]["raison"], "position inconnue")
        self.assertEqual(len(self.lignes), 1)

    def test_sans_cle_rien_n_est_demande(self):
        etat = {"sources": {"bequia": {"empreinte": "ancienne"}}}
        bilan = v.passage(self.lignes, self.registre, etat, self.lecteur(PAGE), AUJ)
        self.assertTrue(etat["sources"]["bequia"]["a_lire"])
        self.assertEqual((bilan["appels_ia"], bilan["nouveaux"]), (0, 0))

if __name__ == "__main__":
    unittest.main()
