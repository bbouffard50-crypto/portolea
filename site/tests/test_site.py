"""python3 -m unittest discover -s site/tests

Vérifie les chemins d'URL, la carte de l'accueil, les pages assemblées et la fiche de Tyrrel Bay
(publicité et affiliation comprises). Tout tourne hors ligne :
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
import composants  # noqa: E402
import donnees  # noqa: E402
import page_accueil  # noqa: E402
import page_lieu  # noqa: E402

D = donnees.charger()
FICHIERS = build.assembler()
PAGE = FICHIERS["fr/index.html"]
LOCAL = FICHIERS["apercu/accueil.html"]
ARTIFACT = FICHIERS["apercu/accueil-artifact.html"]
URL_FICHE = "/fr/grenade/carriacou/tyrrel-bay/"
FICHE = FICHIERS["fr/grenade/carriacou/tyrrel-bay/index.html"]
FICHE_LOCAL = FICHIERS["apercu/tyrrel-bay.html"]
FICHE_ARTIFACT = FICHIERS["apercu/tyrrel-bay-artifact.html"]
CONTENU = json.loads((ICI.parent / "contenu/lieux/tyrrel-bay.json").read_text(encoding="utf-8"))
AFFILIATION = json.loads((ICI.parent / "contenu/affiliation.json").read_text(encoding="utf-8"))
TYRREL = next(x for x in D["lieux"] if x["ext_key"] == CONTENU["lieu"])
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
        self.assertLessEqual(len(page_accueil.TITRE), 60)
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

    def test_exemple_mene_a_la_fiche(self):
        self.assertIn(f'<a href="{URL_FICHE}">Voir la fiche de Tyrrel Bay</a>', PAGE)

    def test_entete_sans_navigation(self):
        entete = re.search(r'<header class="s-entete">(.*?)</header>', PAGE, re.S).group(1)
        self.assertEqual(re.findall(r'href="([^"]+)"', entete), ["/fr/", "/en/", "/fr/compte/connexion/", "/fr/compte/inscription/"])

    def test_aucune_ressource_externe_hors_polices(self):
        externes = re.findall(r'(?:src|href)="(https?://[^"]+)"', PAGE)
        autorisees = ("https://fonts.googleapis.com", "https://fonts.gstatic.com", build.SITE_URL)
        self.assertEqual([u for u in externes if not u.startswith(autorisees)], [])

    def test_poids(self):
        for chemin, maximum in (("fr/index.html", 80), ("fr/grenade/carriacou/tyrrel-bay/index.html", 70),
                                ("assets/site.css", 50), ("assets/accueil.js", 20), ("assets/site.js", 5)):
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


def graphe(page):
    return json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', page, re.S).group(1))["@graph"]


def section(page, ident):
    """Le texte de la <section> dont le titre porte l'identifiant `ident`."""
    return re.search(rf'<section [^>]*aria-labelledby="{ident}".*?</section>', page, re.S).group(0)


class Fiche(unittest.TestCase):
    def test_balises_essentielles(self):
        self.assertEqual(len(re.findall(r"<h1[ >]", FICHE)), 1)
        self.assertLessEqual(len(CONTENU["titre_page"]), 60)
        self.assertLessEqual(len(CONTENU["description"]), 155)
        self.assertIn(f'<link rel="canonical" href="{build.SITE_URL}{URL_FICHE}">', FICHE)
        self.assertIn("Vérifié le 20 novembre 2026", FICHE)
        self.assertNotIn("{{", FICHE)

    def test_donnees_structurees(self):
        noeuds = graphe(FICHE)
        self.assertEqual([n["@type"] for n in noeuds], ["Organization", "WebSite", "BreadcrumbList", "Place", "FAQPage"])
        fil = noeuds[2]["itemListElement"]
        self.assertEqual([x["name"] for x in fil], ["Nootic", "Grenade", "Grenadines", "Carriacou", "Tyrrel Bay"])
        self.assertEqual(fil[-1]["item"], f"{build.SITE_URL}{URL_FICHE}")
        self.assertAlmostEqual(noeuds[3]["geo"]["latitude"], TYRREL["lat"], places=4)
        self.assertAlmostEqual(noeuds[3]["geo"]["longitude"], TYRREL["lon"], places=4)
        faq = noeuds[4]["mainEntity"]
        self.assertEqual(len(faq), FICHE.count("data-faq-q"))
        for q in faq:
            self.assertTrue(q["name"].endswith(" ?"), q["name"])

    def test_liens_internes_connus(self):
        connus = PAGES_FIXES | set(D["chemins"].values()) | set(D["chemins_lieux"].values())
        connus |= {chemin + segment + "/" for chemin in D["chemins"].values() for segment, _, _ in donnees.TYPES.values()}
        connus |= {f"/go/{o['id']}/" for o in AFFILIATION["offres"]}
        liens = re.findall(r'<a [^>]*href="([^"]+)"', FICHE)
        self.assertEqual([l for l in liens if not l.startswith(("#", "tel:")) and l not in connus], [])

    def test_ordre_des_sections(self):
        """Ce qui conditionne l'arrivée d'abord, les à-côtés ensuite."""
        ordre = ["t-regles", "t-mouillage", "t-services", "t-terre", "t-voir", "t-affil", "t-proximite", "t-avis", "t-questions"]
        positions = [FICHE.index(f'id="{x}"') for x in ordre]
        self.assertEqual(positions, sorted(positions))

    def test_carte_centree_et_noms_dans_le_cadre(self):
        self.assertIn(f'translate({page_lieu.LARGEUR / 2:.1f} {page_lieu.HAUTEUR / 2:.1f})', FICHE)
        noms = re.findall(r'<text class="c-nom-(?:eau|terre)" x="([-\d.]+)" y="([-\d.]+)"', FICHE)
        self.assertEqual(len(noms), len(CONTENU["carte"]["noms"]))
        for x, y in noms:
            self.assertTrue(20 < float(x) < page_lieu.LARGEUR - 20 and 10 < float(y) < page_lieu.HAUTEUR - 10, (x, y))

    def test_carte_ne_pointe_que_les_positions_verifiees(self):
        vue, pointes = page_lieu.carte(D, TYRREL, CONTENU, page_lieu.voisins(D, TYRREL))
        self.assertEqual(vue.count('class="c-point '), len(pointes))
        self.assertEqual({x["coord_status"] for x in pointes}, {"ok"})

    def test_voisins(self):
        proches = page_lieu.voisins(D, TYRREL)
        self.assertTrue(0 < len(proches) <= page_lieu.NB_VOISINS)
        ecarts = [composants.milles((TYRREL["lat"], TYRREL["lon"]), (x["lat"], x["lon"])) for x in proches]
        self.assertEqual(ecarts, sorted(ecarts))
        self.assertLessEqual(ecarts[-1], page_lieu.RAYON)
        self.assertNotIn(TYRREL, proches)
        self.assertEqual({x["type"] for x in proches} - {"mouillage", "port_marina"}, set())

    def test_distance(self):
        a = {"lat": 12.0, "lon": -61.0, "coord_status": "ok"}
        b = {"lat": 12.0, "lon": -61.1, "coord_status": "ok"}
        self.assertEqual(page_lieu.distance(a, b), "5,9\u00a0M")  # espaces insécables : le nombre reste avec son unité
        self.assertEqual(page_lieu.distance(a, {**b, "coord_status": "approx"}), "≈\u00a06\u00a0M")


class Monetisation(unittest.TestCase):
    def test_offres_de_la_zone_seulement(self):
        self.assertEqual([o["categorie"] for o in page_lieu.offres(D, TYRREL, AFFILIATION)], ["bateau", "hebergement", "activites"])
        ailleurs = {"offres": [{"id": "x", "zones": ["BS"], "categorie": "bateau"}]}
        self.assertEqual(page_lieu.offres(D, TYRREL, ailleurs), [])

    def test_liens_affilies_signales(self):
        liens = re.findall(r'<a [^>]*href="/go/[^"]+"[^>]*>', FICHE)
        self.assertEqual(len(liens), 3)
        for lien in liens:
            self.assertIn('rel="sponsored noopener"', lien)
        self.assertEqual(FICHE.count('<span class="s-offre__mention">Lien affilié</span>'), len(liens))
        self.assertIn(composants.typo(AFFILIATION["mention"]), FICHE)

    def test_affiliation_hors_des_consignes(self):
        for ident in ("t-regles", "t-mouillage", "t-services"):
            self.assertNotIn("/go/", section(FICHE, ident))
        self.assertGreater(FICHE.index('class="s-affil"'), FICHE.index('id="t-voir"'))

    def test_publicite_dans_l_apercu(self):
        emplacements = re.findall(r'data-pub="([^"]+)"', FICHE_LOCAL)
        self.assertEqual(sorted(emplacements), sorted(page_lieu.EMPLACEMENTS))
        self.assertLessEqual(len(emplacements), 3)
        self.assertEqual(FICHE_LOCAL.count('<p class="s-pub__mention">Publicité</p>'), len(emplacements))
        self.assertGreater(FICHE_LOCAL.index("data-pub="), FICHE_LOCAL.index('id="t-services"'))  # jamais avant règles et mouillage

    def test_publicite_seulement_avec_une_regie(self):
        self.assertEqual("data-pub" in FICHE, page_lieu.PUB_ACTIVE)

    def test_go_non_indexe(self):
        self.assertIn("Disallow: /go/", FICHIERS["robots.txt"])


class Composants(unittest.TestCase):
    def test_date_fr(self):
        self.assertEqual(composants.date_fr("2026-11-20"), "20 novembre 2026")
        self.assertEqual(composants.date_fr("2026-11-01"), "1er novembre 2026")

    def test_typo(self):
        self.assertEqual(composants.typo("Appelez « Port » : canal 16 ; ok ?"), "Appelez «\u00a0Port\u00a0»\u00a0: canal 16\u00a0; ok\u00a0?")
        self.assertEqual(composants.typo({"lieu": "a.md/Tyrrel Bay : port", "texte": "x : y"}),
                         {"lieu": "a.md/Tyrrel Bay : port", "texte": "x\u00a0: y"})

    def test_coordonnees(self):
        self.assertEqual(composants.degres_minutes(12.4581674, -61.4872764), "12°27,49′ N\u00a0\u00a061°29,24′ O")


class Robots(unittest.TestCase):
    def test_robots_et_plan_du_site(self):
        self.assertIn(f"Sitemap: {build.SITE_URL}/sitemap.xml", FICHIERS["robots.txt"])
        self.assertIn("Disallow: /apercu/", FICHIERS["robots.txt"])
        for page in (PAGE, FICHE):
            canonique = re.search(r'<link rel="canonical" href="([^"]+)"', page).group(1)
            self.assertIn(f"<loc>{canonique}</loc>", FICHIERS["sitemap.xml"])

    def test_resume_pour_ia(self):
        texte = FICHIERS["llms.txt"]
        self.assertTrue(texte.startswith("# Nootic\n\n> "))
        for _, _, destinations in donnees.destinations(D):
            for x in destinations:
                self.assertIn(f"({build.SITE_URL}{x['url']})", texte)
        self.assertIn(f"({build.SITE_URL}{URL_FICHE})", texte)

    def test_apercu_non_indexe(self):
        for page in (LOCAL, FICHE_LOCAL):
            self.assertIn('<meta name="robots" content="noindex">', page[:600])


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

    def test_liens_entre_apercus(self):
        self.assertIn('<a href="tyrrel-bay.html">Voir la fiche de Tyrrel Bay</a>', LOCAL)
        self.assertIn('<a href="accueil.html">Nootic</a>', FICHE_LOCAL)  # fil d'Ariane
        self.assertIn(f'<a href="{URL_FICHE}">', PAGE)  # le site publié garde ses vraies adresses

    def test_fiche_sans_fichier_externe(self):
        self.assertTrue(FICHE_LOCAL.startswith("<!doctype html>\n<html lang=\"fr\">"))
        self.assertFalse(re.search(r"<!doctype|<(?:html|head|body)[\s>]", FICHE_ARTIFACT, re.I))
        self.assertIn("<title>Fiche Tyrrel Bay</title>", FICHE_ARTIFACT[:400])
        for page in (FICHE_LOCAL, FICHE_ARTIFACT):
            self.assertIn("<style>", page)
            self.assertFalse(re.search(r'(?:src|href)="/assets/', page))
            self.assertNotIn("NOOTIC_INDEX", page)  # la fiche n'embarque pas l'index de recherche
            self.assertNotIn("{{", page)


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
