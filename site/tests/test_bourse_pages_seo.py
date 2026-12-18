"""python3 -m unittest tests.test_bourse_pages_seo  (depuis site/)

Bourse aux équipiers, SEO (D120 § 3.2, § 3.4) : pages par zone (ouvertes aux moteurs à partir de trois annonces ou avec un texte
propre), guides bateau-stop et convoyage (FAQPage, segments traduits), bloc de maillage et bloc de l'accueil. La dernière classe
assemble le site (~80 s).
"""
import json
import re
import sys
import unittest
from datetime import date
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent))
import donnees  # noqa: E402
import i18n  # noqa: E402
import page_bourse_seo as seo  # noqa: E402
import page_trajets  # noqa: E402

D = donnees.charger()
JOUR = date(2026, 12, 16)


def port(prefixe):
    """Un port publié de la zone `prefixe` (clé de zone), avec sa fiche."""
    return next(x["ext_key"] for x in D["lieux"] if x["type"] == "port_marina" and x["zone_key"].startswith(prefixe)
                and x["ext_key"] in D["chemins_lieux"])


def annonce(i, d, r, fin="2027-01-20"):
    return {"id": i, "sens": "equipiers", "depart_cle": d, "arrivee_cle": r, "date_debut": "2027-01-10", "date_fin": fin, "places": 2,
            "statut": "publiee", "cree_le": "2026-12-01T00:00:00Z"}


BEQUIA = "VC/archipel:Grenadines/ile:Bequia"
CARRIACOU = "GD/archipel:Grenadines/ile:Carriacou"
MQ, BQ, CA = port("MQ"), port(BEQUIA), port(CARRIACOU)
ANNONCES = [annonce(1, BQ, MQ), annonce(2, BQ, MQ), annonce(3, BQ, MQ, fin="2026-12-01"), annonce(4, CA, MQ), annonce(5, MQ, "inconnu/x")]


def chemin_zone(cle):
    return seo.CHEMIN + D["chemins"][cle][len("/fr/"):]


class Zones(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.trajets = page_trajets.construire(ANNONCES, D["lieux_par_cle"], D["chemins_lieux"], JOUR)
        cls.pages = {p["chemin"]: p for p in seo.zones(D, ANNONCES, cls.trajets, JOUR)}

    def page(self, cle):
        return self.pages.get(chemin_zone(cle).strip("/") + "/index.html")

    def test_arbre_et_nombre(self):
        pays = {z["ext_key"] for z in D["zones"] if z["niveau"] == "pays" and D["total"][z["ext_key"]]}
        self.assertTrue(all(self.page(k) for k in pays))  # tous les pays du guide
        self.assertEqual(chemin_zone("MQ"), "/fr/equipiers/martinique/")
        self.assertIsNotNone(self.page(BEQUIA))  # île avec annonces
        self.assertIsNone(self.page("GP/ile:Grande-Terre"))  # ni annonce ni texte : pas de page
        self.assertLess(len(self.pages), 120)
        for c in self.pages:
            self.assertNotIn(c.split("/")[2], seo.RESERVES)

    def test_seuil_et_texte(self):
        self.assertFalse(self.page(BEQUIA)["noindex"])  # trois annonces sur douze mois (une passée comprise)
        self.assertTrue(self.page(CARRIACOU)["noindex"])  # une seule annonce
        self.assertFalse(self.page("MQ")["noindex"])  # texte propre, aucune annonce au départ
        self.assertTrue(self.page("BS")["noindex"])  # Bahamas : ni annonce ni texte
        self.assertFalse(self.page("VC")["noindex"])  # le pays compte les annonces de ses îles
        self.assertIn("Le Marin", self.page("MQ")["contenu"])

    def test_contenu(self):
        bq = self.page(BEQUIA)["contenu"]
        self.assertIn("3 annonces au départ", bq)
        self.assertIn('href="/fr/equipiers/annonce/1/"', bq)
        self.assertNotIn('href="/fr/equipiers/annonce/4/"', bq)  # Carriacou n'est pas dans Bequia
        depart = f'{page_trajets.DEPART}{page_trajets._slug(D["chemins_lieux"][BQ])}/'
        self.assertIn(f'href="{depart}"', bq)
        self.assertIn(f'href="{D["chemins"][BEQUIA]}"', bq)  # la page du guide
        for lien in ("/fr/regates/", "/fr/emplois-en-mer/", "/fr/bateau-stop/", "/fr/convoyage-bateau/", "/fr/equipiers/publier/"):
            self.assertIn(f'href="{lien}"', bq)
        self.assertIn("non destinées à la navigation", bq)
        vc = self.page("VC")["contenu"]
        self.assertIn(f'href="{chemin_zone("VC/archipel:Grenadines")}"', vc)  # le pays lie ses zones qui ont une page,
        self.assertNotIn(f'href="{chemin_zone(BEQUIA)}"', vc)  # l'archipel lie ses îles
        self.assertIn(f'href="{chemin_zone(BEQUIA)}"', self.page("VC/archipel:Grenadines")["contenu"])
        self.assertIn("/fr/regates/", self.page("MQ")["contenu"])
        self.assertIn("Aucune annonce", self.page("MQ")["contenu"])
        graphe = json.loads(self.page(BEQUIA)["json_ld"])["@graph"]
        self.assertIn("BreadcrumbList", [n["@type"] for n in graphe])
        self.assertEqual(next(n for n in graphe if n["@type"] == "ItemList")["numberOfItems"], 3)

    def test_sans_instantane(self):
        pages = seo.zones(D, [], (), JOUR)
        self.assertEqual(sorted(p["bourse"]["libelle"] for p in pages if not p["noindex"]),
                         sorted(donnees.nom_zone(D["par_cle"][k]) for k in seo.TEXTES))


class Guides(unittest.TestCase):
    def test_guides(self):
        for p, slug in ((seo.bateau_stop(), "bateau-stop"), (seo.convoyage(), "convoyage-bateau")):
            self.assertEqual(p["chemin"], f"fr/{slug}/index.html")
            self.assertFalse(p["noindex"])
            graphe = json.loads(p["json_ld"])["@graph"]
            faq = next(n for n in graphe if n["@type"] == "FAQPage")
            self.assertGreaterEqual(len(faq["mainEntity"]), 4)
            self.assertEqual(len(faq["mainEntity"]), p["contenu"].count("data-faq-q"))
            self.assertIn("non destinées à la navigation", p["contenu"])
            self.assertNotRegex(p["contenu"].lower(), r"gratuit|pour toujours")  # D120 : jamais « gratuit pour toujours »
            self.assertIn('href="/fr/equipiers/"', p["contenu"])
            self.assertIn('href="/fr/emplois-en-mer/"', p["contenu"])
            self.assertLessEqual(len(p["description"]), 160)
        self.assertIn("1er juin au 30 novembre", seo.bateau_stop()["contenu"])
        self.assertIn('href="/fr/regates/"', seo.bateau_stop()["contenu"])

    def test_segments_traduits(self):
        attendus = {"en": "/en/boat-hitchhiking/", "de": "/de/hand-gegen-koje/", "es": "/es/barco-stop/", "pl": "/pl/autostop-jachtowy/",
                    "it": "/it/imbarco-in-barca/"}
        for lg, c in attendus.items():
            self.assertEqual(i18n.traduire_chemin("/fr/bateau-stop/", lg, {}), c)
        self.assertEqual(i18n.traduire_chemin("/fr/convoyage-bateau/", "en", {}), "/en/yacht-delivery/")
        self.assertEqual(i18n.traduire_chemin("/fr/convoyage-bateau/", "de", {}), "/de/ueberfuehrungstoern/")
        self.assertEqual(i18n.traduire_chemin("/fr/equipiers/martinique/", "en", {}), "/en/crew/martinique/")
        self.assertTrue(i18n.couvre("/fr/bateau-stop/", "it"))
        self.assertTrue(i18n.couvre("/fr/convoyage-bateau/", "it"))
        self.assertTrue(i18n.couvre("/fr/equipiers/martinique/", "it"))


class Maillage(unittest.TestCase):
    def test_bloc(self):
        trajets = page_trajets.construire(ANNONCES, D["lieux_par_cle"], D["chemins_lieux"], JOUR)
        pages = trajets + seo.construire(D, ANNONCES, trajets, JOUR)
        html = seo.maillage(pages)
        for lien in ("/fr/regates/", "/fr/emplois-en-mer/", "/fr/bateau-stop/", "/fr/convoyage-bateau/",
                     "/fr/equipiers/martinique/", chemin_zone(BEQUIA)):
            self.assertIn(f'href="{lien}"', html)
        ouverts = [p for p in trajets if not p["noindex"]]
        fermes = [p for p in trajets if p["noindex"]]
        self.assertTrue(ouverts and fermes)
        for p in ouverts:
            self.assertIn(f'href="/{p["chemin"][:-len("index.html")]}"', html)
        for p in fermes:
            self.assertNotIn(f'href="/{p["chemin"][:-len("index.html")]}"', html)
        self.assertLess(html.index(chemin_zone(BEQUIA)), html.index("/fr/equipiers/bahamas/") if "/fr/equipiers/bahamas/" in html else len(html))

    def test_accueil(self):
        html = seo.bloc_accueil(D)
        self.assertIn('href="/fr/equipiers/martinique/"', html)
        self.assertEqual(html.count("<a "), len(seo.TEXTES))


class Assemblage(unittest.TestCase):
    """Le site assemblé (sans instantané) : guides et zones à texte dans le plan du site, les autres en noindex, bloc de l'accueil."""
    @classmethod
    def setUpClass(cls):
        import build  # noqa: PLC0415
        cls.f = build.assembler()

    def test_pages_et_plan(self):
        plan = self.f["sitemap.xml"] if "sitemap-fr.xml" not in self.f else self.f["sitemap-fr.xml"]
        for c in ("/fr/bateau-stop/", "/fr/convoyage-bateau/", "/fr/equipiers/martinique/"):
            self.assertIn(f"fr{c[3:]}index.html", self.f)
            self.assertIn(f"{c}</loc>", plan)
        self.assertIn('<meta name="robots" content="noindex, follow">', self.f["fr/equipiers/bahamas/index.html"])
        self.assertNotIn("/fr/equipiers/bahamas/</loc>", plan)
        self.assertNotIn('content="noindex', self.f["fr/bateau-stop/index.html"])

    def test_accueil(self):
        accueil = self.f["fr/index.html"]
        self.assertIn('id="embarquer"', accueil)
        for lien in ("/fr/equipiers/", "/fr/bateau-stop/", "/fr/convoyage-bateau/", "/fr/regates/", "/fr/emplois-en-mer/",
                     "/fr/equipiers/martinique/"):
            self.assertIn(f'href="{lien}"', accueil)
        self.assertLess(accueil.index('id="preparer"'), accueil.index('id="embarquer"'))

    def test_redirections(self):
        self.assertIn("/en/bateau-stop/* /en/boat-hitchhiking/:splat 301", self.f["_redirects"])
        self.assertTrue(re.search(r"^/de/convoyage-bateau/\* /de/ueberfuehrungstoern/:splat 301$", self.f["_redirects"], re.M))


if __name__ == "__main__":
    unittest.main()
