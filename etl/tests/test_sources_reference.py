"""Tests hors ligne de l'inventaire des sites de référence (etl/sources_reference.py)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import sources_reference as s  # noqa: E402

PAYS = {"ext_key": "GP", "niveau": "pays", "nom": "Guadeloupe", "pays": "GP"}
ILE = {"ext_key": "GP/ile:Basse-Terre", "niveau": "ile", "nom": "Basse-Terre", "pays": "GP"}
ILE2 = {"ext_key": "GP/ile:Grande-Terre", "niveau": "ile", "nom": "Grande-Terre", "pays": "GP"}
PORT = {"ext_key": "p/Marina Rivière Sens", "zone_key": ILE["ext_key"], "type": "port_marina", "nom": "Marina Rivière Sens",
        "lat": 15.983, "lon": -61.715}
ANSE = {"ext_key": "m/Anse à la Gourde", "zone_key": ILE2["ext_key"], "type": "mouillage", "nom": "Anse à la Gourde",
        "lat": 16.247, "lon": -61.205}
D = {"par_cle": {z["ext_key"]: z for z in (PAYS, ILE, ILE2)}, "lieux_par_cle": {l["ext_key"]: l for l in (PORT, ANSE)}}


def objet(genre, url, lat, lon, nom="", origine="osm"):
    return {"genre": genre, "url": url, "lat": lat, "lon": lon, "nom": nom, "origine": origine}


class Inventaire(unittest.TestCase):
    def lignes(self, osm=(), wd=(), agents=(), reservations=None):
        return s.inventaire(D, [PORT, ANSE], list(osm), list(wd), list(agents), reservations or {}, {})

    def test_marina_proche_et_lointaine(self):
        r = self.lignes(osm=[objet("port", "https://riviere-sens.fr", 15.984, -61.716),
                             objet("port", "https://loin.fr", 16.1, -61.5)])
        self.assertEqual([(x["cle"], x["url"]) for x in r], [(PORT["ext_key"], "https://riviere-sens.fr")])

    def test_une_marina_ne_va_pas_a_un_mouillage(self):
        self.assertEqual(self.lignes(osm=[objet("port", "https://m.fr", 16.247, -61.206)]), [])

    def test_office_de_tourisme_a_10_km(self):
        r = self.lignes(osm=[objet("tourisme", "https://ot-sainte-anne.fr", 16.25, -61.25),
                             objet("tourisme", "https://loin.fr", 16.6, -61.2)])
        self.assertEqual({(x["cle"], x["genre"], x["url"]) for x in r},
                         {(ANSE["ext_key"], "tourisme", "https://ot-sainte-anne.fr")})

    def test_emprises_wikidata_par_case(self):
        e = s.emprises([PORT, {**ANSE, "lat": 43.3, "lon": 5.4}])
        self.assertEqual([x[0] for x in e], [list(s.CARAIBES), [-1, 39, 11, 51]])
        self.assertEqual(e[1][1].name, "sites-officiels-0_40.csv")

    def test_cases_osm(self):
        self.assertEqual(s.cases_osm([PORT, ANSE, {**ANSE, "lat": 16.9}]), [(15, -62), (16, -62)])
        self.assertIn("[bbox:14.9,-62.1,16.1,-60.9]", s.requete_osm((15, -62)))

    def test_parc_et_commune_pour_le_mouillage(self):
        r = self.lignes(wd=[objet("parc", "https://parc.fr", 16.25, -61.25, origine="wikidata"),
                            objet("commune", "https://saint-francois.fr", 16.25, -61.27, origine="wikidata")])
        self.assertEqual({(x["cle"], x["genre"]) for x in r}, {(ANSE["ext_key"], "parc"), (ANSE["ext_key"], "commune")})

    def test_concurrents_agregateurs_et_articles_anciens_ecartes(self):
        agents = [{"lieu": ANSE["ext_key"], "url": "https://www.navily.com/fr/mouillage/x"},
                  {"lieu": ANSE["ext_key"], "url": "https://guide-a.com/anse"},
                  {"lieu": PORT["ext_key"], "url": "https://guide-a.com/port"},  # cité pour deux îles : agrégateur
                  {"lieu": ANSE["ext_key"], "url": "https://journal.gp/2019/03/sargasses"},
                  {"lieu": ANSE["ext_key"], "url": "https://plongee-gourde.fr/"}]
        self.assertEqual([x["url"] for x in self.lignes(agents=agents)], ["https://plongee-gourde.fr/"])

    def test_douane_au_pays_administration_au_lieu(self):
        agents = [{"lieu": PORT["ext_key"], "url": "https://www.douane.gouv.fr/clearance-guadeloupe"},
                  {"lieu": PORT["ext_key"], "url": "https://www.deal.guadeloupe.gouv.fr/zmel"}]
        r = {(x["niveau"], x["cle"], x["genre"]) for x in self.lignes(agents=agents)}
        self.assertEqual(r, {("pays", "GP", "douane"), ("lieu", PORT["ext_key"], "administration")})

    def test_ile_seulement_par_un_objet_ile_du_meme_nom(self):
        wd = [objet("commune", "https://ville-basseterre.fr", 15.99, -61.72, "Basse-Terre", "wikidata"),
              objet("ile", "https://ile-basseterre.gp", 16.1, -61.65, "Basse-Terre", "wikidata")]
        r = [x for x in self.lignes(wd=wd) if x["niveau"] == "ile"]
        self.assertEqual([(x["cle"], x["url"]) for x in r], [(ILE["ext_key"], "https://ile-basseterre.gp")])

    def test_reservation_verifiee_et_pas_de_doublon(self):
        r = self.lignes(osm=[objet("port", "https://riviere-sens.fr/", 15.984, -61.716)],
                        reservations={PORT["ext_key"]: ["https://riviere-sens.fr"]})
        self.assertEqual([(x["url"], x["statut"]) for x in r], [("https://riviere-sens.fr", "verifie")])


class Recherche(unittest.TestCase):
    def test_adresses_des_agents(self):
        recherche = [{"niveau": "ile", "cle": ILE2["ext_key"], "nom": "Grande-Terre", "genre": "tourisme", "url": "https://gt.gp"},
                     {"niveau": "lieu", "cle": "inconnu", "nom": "?", "genre": "port", "url": "https://x.gp"},
                     {"niveau": "lieu", "cle": ANSE["ext_key"], "nom": "Anse", "genre": "zmel", "url": "https://www.navily.com/x"}]
        r = s.inventaire(D, [PORT, ANSE], [], [], [], {}, {}, recherche)
        self.assertEqual([(x["cle"], x["origine"]) for x in r], [(ILE2["ext_key"], "recherche")])


class Couverture(unittest.TestCase):
    def test_heritage_de_l_ile(self):
        lignes = [{"niveau": "lieu", "cle": PORT["ext_key"]}, {"niveau": "ile", "cle": ILE2["ext_key"]}]
        par_type, par_pays = s.couverture(D, [PORT, ANSE], lignes)
        self.assertEqual(par_type, {"port_marina": [1, 1, 1], "mouillage": [1, 0, 1]})
        self.assertEqual(par_pays, {"GP": [2, 1, 2]})


class Statut(unittest.TestCase):
    def test_verdicts(self):
        base = {"statut": "a_verifier", "genre": "port", "vu_le": "2026-12-14", "cite_le_lieu": "oui"}
        self.assertEqual(s.statut({**base, "code": "200"}), "actif")
        self.assertEqual(s.statut({**base, "code": "200", "cite_le_lieu": "non"}), "a_verifier")
        self.assertEqual(s.statut({**base, "genre": "commune", "code": "200", "cite_le_lieu": "non"}), "actif")  # page d'accueil
        self.assertEqual(s.statut({**base, "code": "404"}), "mort")
        self.assertEqual(s.statut({**base, "code": "0"}), "mort")
        self.assertEqual(s.statut({**base, "code": "403"}), "bloque")
        self.assertEqual(s.statut({**base, "statut": "verifie", "code": "200"}), "verifie")
        self.assertEqual(s.statut({**base, "statut": "ecarte", "code": "200"}), "ecarte")  # décision humaine gardée
        self.assertEqual(s.statut({**base, "vu_le": "", "code": ""}), "a_verifier")

    def test_les_sources_mortes_ne_couvrent_pas(self):
        lignes = [{"niveau": "lieu", "cle": PORT["ext_key"], "statut": "mort"}]
        self.assertEqual(s.couverture(D, [PORT], lignes)[0], {"port_marina": [1, 0, 0]})


class Noms(unittest.TestCase):
    def test_mots_du_nom(self):
        self.assertEqual(s.mots_du_nom("Anse à la Gourde"), ["gourde"])
        self.assertEqual(s.mots_du_nom("Marina Rivière Sens"), ["riviere", "sens"])
        self.assertEqual(s.mots_du_nom("Grande Anse"), [])


if __name__ == "__main__":
    unittest.main()
