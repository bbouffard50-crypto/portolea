"""python3 -m unittest discover -s site/tests

Vérifie les chemins d'URL, la carte de l'accueil et la page assemblée. Tout tourne hors ligne :
les icônes et le trait de côte sont dans le dépôt.
"""
import json
import re
import sys
import unittest
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent))
import build  # noqa: E402
import carte_hero  # noqa: E402
import donnees  # noqa: E402

D = donnees.charger()
FICHIERS = build.assembler()
PAGE = FICHIERS["fr/index.html"]
LOCAL = FICHIERS["apercu/accueil.html"]
ARTIFACT = FICHIERS["apercu/accueil-artifact.html"]
# Pages prévues par D003 et D005 que l'accueil peut lier sans qu'elles viennent des données.
PAGES_FIXES = {"/fr/", "/en/", "/fr/carte/", "/fr/recherche/", "/fr/antilles/", "/fr/antilles/mouillages/", "/fr/antilles/ports/",
               "/fr/itineraires/", "/fr/itineraires/nouveau/", "/fr/compte/", "/fr/compte/connexion/", "/fr/compte/inscription/",
               "/fr/avertissement/", "/fr/credits/", "/fr/conditions/", "/fr/confidentialite/", "/fr/mentions-legales/"}


class Slug(unittest.TestCase):
    def test_noms_propres(self):
        cas = {
            "Îles Vierges britanniques": "iles-vierges-britanniques",
            "Saint-Vincent-et-les-Grenadines": "saint-vincent-et-les-grenadines",
            "Nelson’s Dockyard": "nelsons-dockyard",
            "O’Brien’s Cay": "o-briens-cay",
            "L’Esterre Bay / Paradise Beach": "l-esterre-bay-paradise-beach",
            "Curaçao": "curacao",
        }
        for nom, attendu in cas.items():
            self.assertEqual(donnees.slug(nom), attendu)


class Chemins(unittest.TestCase):
    def test_ile_principale_sur_la_page_du_pays(self):
        self.assertEqual(D["chemins"]["DM/ile:Dominique"], "/fr/dominique/")
        self.assertEqual(D["chemins"]["GD/archipel:Grenadines/ile:Carriacou"], "/fr/grenade/carriacou/")

    def test_homonymes_precises(self):
        chemins = set(D["chemins"].values())
        self.assertIn("/fr/bahamas/great-guana-cay-abacos/", chemins)
        self.assertIn("/fr/bahamas/great-guana-cay-exumas/", chemins)
        self.assertIn("/fr/bahamas/eleuthera/", chemins)       # l'archipel
        self.assertIn("/fr/bahamas/eleuthera-ile/", chemins)   # l'île du même nom

    def test_profondeur_et_forme(self):
        for chemin in list(D["chemins"].values()) + list(D["chemins_lieux"].values()):
            self.assertRegex(chemin, r"^/fr(/[a-z0-9]+(-[a-z0-9]+)*){1,3}/$")

    def test_repere_d_ile_sans_page_propre(self):
        self.assertEqual(D["chemins_lieux"]["caraibes-gps/4.01/Pigeon Island"], D["chemins"]["LC/ile:Pigeon Island"])

    def test_aucun_lieu_ne_prend_la_place_d_un_hub(self):
        hubs = tuple(f"/{segment}/" for segment, _, _ in donnees.TYPES.values())
        self.assertFalse([c for c in D["chemins_lieux"].values() if c.endswith(hubs)])


class Accueil(unittest.TestCase):
    def test_annuaire_couvre_tous_les_pays(self):
        couverts = {cle.split("/")[0] for _, _, cles in donnees.REGIONS for cle in cles} | donnees.HORS_ACCUEIL
        self.assertEqual({z["pays"] for z in D["zones"]} - couverts, set())

    def test_chiffres_viennent_des_donnees(self):
        t = donnees.totaux(D)
        for cle in ("lieux", "pays", "iles"):
            self.assertIn(f"<dd>{t[cle]}</dd>", PAGE)
        self.assertIn(f"{t['lieux']} mouillages, ports et repères", PAGE)

    def test_hubs_a_partir_de_trois_lieux(self):
        iles = donnees.iles_phares(D)
        for h in donnees.autres_hubs(D, set()) + [t["hub"] for i in iles for t in i["types"] if t["hub"]]:
            self.assertGreaterEqual(h["n"], donnees.SEUIL_HUB)

    def test_liens_internes_connus(self):
        connus = PAGES_FIXES | set(D["chemins"].values()) | set(D["chemins_lieux"].values())
        connus |= {chemin + segment + "/" for chemin in D["chemins"].values() for segment, _, _ in donnees.TYPES.values()}
        liens = re.findall(r'<a [^>]*href="([^"]+)"', PAGE)
        self.assertGreater(len(liens), 80)
        self.assertEqual([l for l in liens if not l.startswith("#") and l not in connus], [])

    def test_balises_essentielles(self):
        self.assertEqual(len(re.findall(r"<h1[ >]", PAGE)), 1)
        self.assertLessEqual(len(build.TITRE), 60)
        description = re.search(r'<meta name="description" content="([^"]+)"', PAGE).group(1)
        self.assertLessEqual(len(description), 155)
        self.assertIn('<link rel="canonical" href="', PAGE)
        self.assertIn('<html lang="fr">', PAGE)
        self.assertNotIn("{{", PAGE)

    def test_donnees_structurees(self):
        graphe = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', PAGE, re.S).group(1))["@graph"]
        self.assertEqual({n["@type"] for n in graphe}, {"Organization", "WebSite", "FAQPage"})
        faq = next(n for n in graphe if n["@type"] == "FAQPage")
        self.assertEqual(len(faq["mainEntity"]), PAGE.count("data-faq-q"))
        self.assertGreaterEqual(len(faq["mainEntity"]), 10)
        for q in faq["mainEntity"]:
            self.assertTrue(q["name"].endswith("?"), q["name"])
            self.assertGreater(len(q["acceptedAnswer"]["text"]), 40, q["name"])
        self.assertIn("Bahamas : Déclaration Click2Clear", json.dumps(faq, ensure_ascii=False))

    def test_entete_sans_navigation(self):
        entete = re.search(r'<header class="s-entete">(.*?)</header>', PAGE, re.S).group(1)
        self.assertEqual(re.findall(r'href="([^"]+)"', entete), ["/fr/", "/en/", "/fr/compte/connexion/", "/fr/compte/inscription/"])

    def test_aucune_ressource_externe_hors_polices(self):
        externes = re.findall(r'(?:src|href)="(https?://[^"]+)"', PAGE)
        autorisees = ("https://fonts.googleapis.com", "https://fonts.gstatic.com", build.SITE_URL)
        self.assertEqual([u for u in externes if not u.startswith(autorisees)], [])

    def test_poids(self):
        for chemin, maximum in (("fr/index.html", 80), ("assets/site.css", 50), ("assets/accueil.js", 20)):
            self.assertLess(len(FICHIERS[chemin].encode("utf-8")) / 1024, maximum, chemin)


class Carte(unittest.TestCase):
    def test_itineraire_reste_en_mer(self):
        self.assertEqual(carte_hero.obstacles(carte_hero.iles()), [])

    def test_un_troncon_a_terre_est_detecte(self):
        a_travers_bequia = [(13.008, -61.245), (13.008, -61.200)]
        self.assertTrue(carte_hero.obstacles(carte_hero.iles(), a_travers_bequia))

    def test_itineraire_dans_le_cadre(self):
        for point in carte_hero.ROUTE:
            x, y = carte_hero.xy(point[0], point[1])
            self.assertTrue(0 < x < carte_hero.LARGEUR and 0 < y < carte_hero.HAUTEUR)

    def test_chronologie_croissante(self):
        passages, arrivees, departs = carte_hero.chronologie()
        instants = [p[0] for p in passages]
        self.assertEqual(instants, sorted(instants))
        self.assertEqual(passages[-1][3], 1.0)
        self.assertEqual(len(arrivees), len(carte_hero.ESCALES))
        self.assertEqual(len(departs), len(carte_hero.etapes()))

    def test_une_fiche_par_escale(self):
        self.assertEqual(PAGE.count('class="h-fiche '), len(carte_hero.ESCALES))
        self.assertEqual(PAGE.count('class="h-etape '), len(carte_hero.etapes()) + 2)  # départ, étapes, bilan


class Robots(unittest.TestCase):
    def test_robots_et_plan_du_site(self):
        self.assertIn(f"Sitemap: {build.SITE_URL}/sitemap.xml", FICHIERS["robots.txt"])
        self.assertIn("Disallow: /apercu/", FICHIERS["robots.txt"])
        canonique = re.search(r'<link rel="canonical" href="([^"]+)"', PAGE).group(1)
        self.assertIn(f"<loc>{canonique}</loc>", FICHIERS["sitemap.xml"])

    def test_resume_pour_ia(self):
        texte = FICHIERS["llms.txt"]
        self.assertTrue(texte.startswith("# Nootic\n\n> "))
        for _, _, destinations in donnees.destinations(D):
            for x in destinations:
                self.assertIn(f"({build.SITE_URL}{x['url']})", texte)

    def test_apercu_non_indexe(self):
        self.assertIn('<meta name="robots" content="noindex">', LOCAL[:600])


class Apercu(unittest.TestCase):
    def test_sans_fichier_externe(self):
        for page in (LOCAL, ARTIFACT):
            self.assertIn("<style>", page)
            self.assertIn(" data-apercu", page)
            self.assertIn("window.NOOTIC_INDEX = [", page)
            self.assertFalse(re.search(r'(?:src|href)="/assets/', page))  # styles, script et index sont dans la page
            self.assertNotIn("{{", page)

    def test_page_qui_s_ouvre_directement(self):
        self.assertTrue(LOCAL.startswith("<!doctype html>\n<html lang=\"fr\">"))
        self.assertIn('<meta charset="utf-8">', LOCAL[:300])
        self.assertTrue(LOCAL.rstrip().endswith("</html>"))

    def test_fragment_pour_artifact(self):
        self.assertFalse(re.search(r"<!doctype|<(?:html|head|body)[\s>]", ARTIFACT, re.I))
        self.assertIn("<title>Accueil Nootic</title>", ARTIFACT[:400])


class Recherche(unittest.TestCase):
    def test_index(self):
        index = donnees.index_recherche(D)
        for item in index:
            self.assertTrue(item["n"] and item["s"] and item["u"].startswith("/fr/") and item["t"] in ("zone", "mouillage", "port", "chantier", "repere"))
        zones = [i["u"] for i in index if i["t"] == "zone"]
        self.assertEqual(len(zones), len(set(zones)))
        self.assertTrue(any("la" in i for i in index))


if __name__ == "__main__":
    unittest.main()
