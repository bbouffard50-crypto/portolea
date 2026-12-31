"""Tests du robot de recette (D087) : python3 -m unittest discover -s recette/tests"""
import http.client
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import robot  # noqa: E402

PAGE = """<!doctype html><html lang="{langue}"><head><title>{titre}</title>{tete}</head><body>{corps}</body></html>"""


def ecrire(racine, chemin, texte):
    f = racine / chemin
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(texte, encoding="utf-8")


class FauxSite(unittest.TestCase):
    """Un petit dist/ et son dépôt : 2 langues, une redirection, une fonction, un sitemap."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.depot = Path(self.tmp.name)
        self.dist = self.depot / "dist"
        ecrire(self.depot, "functions/api/contact.js", "")
        ecrire(self.depot, "functions/assets/carte/[nom].js", "")
        ecrire(self.dist, "robots.txt", "Sitemap: https://portolea.example/sitemap.xml\n")
        ecrire(self.dist, "_redirects", "/ /fr/ 302\n/fr/i/* /fr/i/index.html 200\n/vieux/* /fr/ 301\n")
        ecrire(self.dist, "_headers", "/*\n  Strict-Transport-Security: max-age=1\n  X-Content-Type-Options: nosniff\n"
                                      "  Content-Security-Policy-Report-Only: default-src 'self'\n")
        ecrire(self.dist, "404.html", PAGE.format(langue="fr", titre="404", tete="", corps="Introuvable"))
        ecrire(self.dist, "index.html", "<title>Portolea</title><meta http-equiv=refresh content='0;/fr/'>")
        ecrire(self.dist, "fr/i/index.html", PAGE.format(langue="fr", titre="Partage", tete="", corps=""))
        ecrire(self.dist, "assets/carte/a.pmtiles", "0123456789")
        ecrire(self.dist, "sitemap.xml", "<sitemapindex><sitemap><loc>https://portolea.example/sitemap-fr.xml</loc></sitemap></sitemapindex>")
        ecrire(self.dist, "sitemap-fr.xml", "<urlset><url><loc>https://portolea.example/fr/</loc></url></urlset>")
        self.page("fr/index.html", "fr", '<link rel="canonical" href="https://portolea.example/fr/">'
                  '<link rel="alternate" hreflang="en" href="https://portolea.example/en/">',
                  '<a href="/vieux/x">ancien</a><a href="/api/contact">api</a><img src="/assets/carte/a.pmtiles">'
                  '<a href="tel:+1">tel</a><a href="https://ailleurs.org/">sortie</a>'
                  '<script>var x = \'<a href="/dans-le-script/">\';</script>')
        self.page("en/index.html", "en", "", "<span>Marine services</span><span>None</span>")

    def tearDown(self):
        self.tmp.cleanup()

    def page(self, chemin, langue, tete, corps):
        ecrire(self.dist, chemin, PAGE.format(langue=langue, titre="T", tete=tete, corps=corps))

    def titres(self):
        constats, _ = robot.etape_site(self.dist, self.depot)
        return [c["titre"] for c in constats]


class TestSite(FauxSite):
    def test_site_propre(self):
        self.assertEqual(self.titres(), [])

    def test_bloc_en_double_dans_headers(self):
        ecrire(self.dist, "_headers", (self.dist / "_headers").read_text() + "/*\n  X-Robots-Tag: noindex\n")
        self.assertEqual(self.titres(), ["Bloc `/*` en double dans _headers"])

    def test_site_sans_supabase(self):
        self.page("fr/compte/index.html", "fr", "", '<div data-supabase-url="" data-supabase-cle=""></div>')
        self.assertEqual(self.titres(), ["Site sans Supabase : comptes et itinéraires en mode test"])

    def test_lien_mort_relatif_et_srcset(self):
        self.page("fr/ile/index.html", "fr", "", '<a href="../absent/">x</a><img srcset="/a.webp 1x, /assets/carte/a.pmtiles 2x">')
        self.assertEqual(sorted(self.titres()), ["Lien interne mort : /a.webp", "Lien interne mort : /fr/absent/"])

    def test_srcset_lu_comme_le_navigateur(self):
        # Une image inscrite dans la page (data:…;base64,…) porte une virgule qui ne sépare rien : la page itinéraire (D147)
        # en pose une et le robot y voyait un lien mort. La virgule qui sépare deux images suit l'adresse ou son descripteur.
        vide = "data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7"
        self.page("fr/ile/index.html", "fr", "", f'<picture><source media="(min-width: 1000px)" srcset="{vide}">'
                  '<img src="/assets/carte/a.pmtiles" srcset="/b.webp 480w,/assets/carte/a.pmtiles 960w,\n /c.webp"></picture>')
        self.assertEqual(sorted(self.titres()), ["Lien interne mort : /b.webp", "Lien interne mort : /c.webp"])
        self.assertEqual(robot.adresses_srcset(f"{vide} 1x, /d.webp 2x"), [vide, "/d.webp"])
        self.assertEqual(robot.adresses_srcset(" /e.webp, /f.webp 2x ,"), ["/e.webp", "/f.webp"])

    def test_hreflang_mort(self):
        self.page("en/index.html", "en", '<link rel="alternate" hreflang="de" href="https://portolea.example/de/">', "")
        self.assertEqual(self.titres(), ["Lien interne mort : /de/"])

    def test_textes_de_remplissage(self):
        self.page("fr/a/index.html", "fr", "", "<p>Entrée : <mark>à compléter</mark></p>")
        self.page("de/index.html", "de", "", "<span>None</span>")
        self.assertEqual(sorted(self.titres()), ["Texte de remplissage visible : « None »",
                                                 "Texte de remplissage visible : « à compléter »"])

    def test_langue_et_titre(self):
        ecrire(self.dist, "en/b/index.html", '<html lang="fr"><body></body></html>')
        self.assertEqual(sorted(self.titres()), ["Langue de la page différente de son dossier /en/", "Page sans titre"])

    def test_sitemap(self):
        ecrire(self.dist, "sitemap-fr.xml", "<urlset><loc>https://portolea.example/fr/</loc><loc>https://portolea.example/fr/x/</loc>"
                                             "<loc>https://portolea.example/en/</loc></urlset>")
        self.page("en/index.html", "en", '<meta name="robots" content="noindex">', "")
        self.assertEqual(self.titres(), ["Adresse du sitemap sans page : https://portolea.example/fr/x/", "Page du sitemap marquée noindex"])


class TestServeur(FauxSite):
    def setUp(self):
        super().setUp()
        self.serveur = robot.servir(self.dist, self.depot)
        self.addCleanup(self.serveur.shutdown)

    def get(self, chemin, **entetes):
        c = http.client.HTTPConnection("127.0.0.1", self.serveur.server_address[1])
        c.request("GET", chemin, headers=entetes)
        r = c.getresponse()
        return r.status, r.getheader("Location"), r.read(), r.getheader("Content-Security-Policy-Report-Only")

    def test_comme_cloudflare_pages(self):
        self.assertEqual(self.get("/")[0], 200)  # index.html passe avant `/ /fr/ 302`, comme sur Pages
        self.assertEqual(self.get("/fr")[:2], (301, "/fr/"))
        self.assertEqual(self.get("/vieux/a")[:2], (301, "/fr/"))
        self.assertEqual(self.get("/fr/i/abc")[0], 200)
        statut, _, corps, csp = self.get("/fr/rien/")
        self.assertEqual((statut, b"Introuvable" in corps, csp), (404, True, "default-src 'self'"))

    def test_plage_d_octets(self):
        statut, _, corps, _ = self.get("/assets/carte/a.pmtiles", Range="bytes=2-5")
        self.assertEqual((statut, corps), (206, b"2345"))


class TestComptesRendus(unittest.TestCase):
    def test_echecs_unittest(self):
        sortie = ("..F\n" + "=" * 70 + "\nFAIL: test_a (test_site.TestFiche)\n" + "-" * 70 + "\nTraceback\nAssertionError: 1 != 2\n\n"
                  + "=" * 70 + "\nERROR: test_b (test_seo.TestSeo.test_b)\n" + "-" * 70 + "\nKeyError: 'x'\n\n"
                  + "-" * 70 + "\nRan 3 tests in 1s\n\nFAILED (failures=1, errors=1)\n")
        self.assertEqual(robot.echecs_unittest(sortie), [("test_site.TestFiche.test_a", "Traceback\nAssertionError: 1 != 2"),
                                                         ("test_seo.TestSeo.test_b", "KeyError: 'x'")])

    def test_constats_navigateur(self):
        vue = {"nom": "mouillage", "chemin": "/fr/a/", "vue": "mobile", "statut": 200, "erreurs": ["TypeError: x"],
               "requetes_echouees": ["404 /frequentation/a.json", "404 /assets/x.js"], "violations": ["script-src"],
               "debordement": 12, "deborde_par": "table", "images_cassees": [], "cartes": 1, "cartes_dessinees": False,
               "capture": "captures/a.jpg"}
        constats = robot.constats_navigateur([vue])
        self.assertEqual([(c["gravite"], c["titre"]) for c in constats], [
            ("bloquant", "Erreur JavaScript (mobile)"),
            ("a_voir", "Donnée facultative absente (bloc masqué) (mobile)"),
            ("bloquant", "Ressource introuvable (mobile)"),
            ("a_voir", "Violation de la CSP (mobile)"),
            ("bloquant", "La page déborde en largeur (mobile)"),
            ("bloquant", "Carte non dessinée (mobile)")])
        self.assertEqual({c["capture"] for c in constats}, {"captures/a.jpg"})

    def test_entete_a_l_etroit(self):
        """30/12 : à 1 280 px, deux liens de l'en-tête passaient sur deux lignes sans que la page déborde."""
        vue = {"nom": "mouillage", "chemin": "/fr/a/", "vue": "ordinateur", "statut": 200, "erreurs": [], "requetes_echouees": [],
               "violations": [], "debordement": 0, "images_cassees": [], "cartes": 0, "cartes_dessinees": False,
               "entete_liens_coupes": ["Se connecter", "Créer un compte"], "entete_recherche": 172, "entete_hauteur": 65}

        def constats(**mesures):
            return [(c["gravite"], c["titre"], c["detail"]) for c in robot.constats_navigateur([dict(vue, **mesures)])]

        self.assertEqual(constats(), [("bloquant", "En-tête à l'étroit (ordinateur)",
                                       "« Se connecter », « Créer un compte » sur plus d'une ligne ; recherche de 172 px (200 au moins)")])
        self.assertEqual(constats(entete_liens_coupes=[], entete_recherche=440, entete_hauteur=89),
                         [("bloquant", "En-tête à l'étroit (ordinateur)", "hauteur de 89 px (66 au plus)")])
        # Rien à dire : recherche de 200 px, ou masquée (accueil, avant de défiler), sur une ligne de 64 px et son trait.
        self.assertEqual(constats(entete_liens_coupes=[], entete_recherche=200, entete_hauteur=66), [])
        self.assertEqual(constats(entete_liens_coupes=[], entete_recherche=None), [])
        # En mobile la recherche passe sous le logo : deux rangs, c'est voulu.
        self.assertEqual(constats(vue="mobile", entete_liens_coupes=[], entete_recherche=343, entete_hauteur=113), [])


class Lighthouse(unittest.TestCase):
    def test_carte_mesuree_cinq_fois_et_mediane(self):
        """La carte varie plus : 5 mesures, médiane ; 84 et 88 sur 5 ne la font plus échouer."""
        notes = {"carte": iter([84, 95, 88, 95, 94])}
        lancees = []

        def faux_lighthouse(commande, **_):
            page = next(n for n, c in robot.PAGES if commande[3].endswith(c))
            lancees.append(page)
            note = next(notes[page]) if page in notes else 99
            sortie = Path(next(x for x in commande if x.startswith("--output-path=")).split("=", 1)[1])
            sortie.write_text('{"categories": {"performance": {"score": %s, "title": "Performance"}}}' % (note / 100))
            return type("R", (), {"returncode": 0, "stderr": ""})()

        vrai, robot.subprocess.run = robot.subprocess.run, faux_lighthouse
        try:
            with tempfile.TemporaryDirectory() as d:
                constats = robot.lighthouse("https://exemple.test", "dev", Path(d), {})
        finally:
            robot.subprocess.run = vrai
        self.assertEqual(lancees.count("carte"), 5)
        self.assertEqual(lancees.count("accueil"), 3)
        self.assertEqual(constats, [])

    def test_mesure_en_http2(self):
        """Lighthouse simule HTTP/3 comme HTTP/1.1 : la même page perd 6 points quand Chrome le choisit. Toutes les mesures se font sans."""
        drapeaux = []

        def faux_lighthouse(commande, **_):
            drapeaux.append(next(x for x in commande if x.startswith("--chrome-flags=")).split("=", 1)[1].split())
            sortie = Path(next(x for x in commande if x.startswith("--output-path=")).split("=", 1)[1])
            sortie.write_text('{"categories": {"performance": {"score": 0.99, "title": "Performance"}}}')
            return type("R", (), {"returncode": 0, "stderr": ""})()

        vrai, robot.subprocess.run = robot.subprocess.run, faux_lighthouse
        try:
            with tempfile.TemporaryDirectory() as d:
                robot.lighthouse("https://exemple.test", "prod", Path(d), {})
        finally:
            robot.subprocess.run = vrai
        self.assertEqual(len(drapeaux), sum(robot.MESURES_LIGHTHOUSE_PAGE.get(n, robot.MESURES_LIGHTHOUSE) for n in robot.PAGES_LIGHTHOUSE))
        self.assertTrue(all("--disable-quic" in d for d in drapeaux), drapeaux[:2])


if __name__ == "__main__":
    unittest.main()


class BaseDesAvis(unittest.TestCase):
    """Incident du 16/12 : les valeurs des ports manquaient en base, tout avis de port détaillé était refusé."""
    SEED = "INSERT INTO valeurs_permises (bloc, champ, valeur) VALUES\n  ('criteres', 'roulis', 'calme'),\n  ('criteres', 'accueil', 'bon');\n"

    def test_base_complete(self):
        lignes = [{"bloc": "criteres", "champ": "roulis", "valeur": "calme"}, {"bloc": "criteres", "champ": "accueil", "valeur": "bon"}]
        self.assertEqual(robot.constats_base_avis(lignes, 200, self.SEED), [])

    def test_valeur_manquante_et_video_absente(self):
        constats = robot.constats_base_avis([{"bloc": "criteres", "champ": "roulis", "valeur": "calme"}], 400, self.SEED)
        self.assertEqual([c["gravite"] for c in constats], ["bloquant", "bloquant"])
        self.assertIn("criteres.accueil=bon", constats[0]["detail"])
        self.assertIn("026_avis_video.sql", constats[1]["detail"])
        self.assertEqual(len(robot.constats_base_avis(None, 200, self.SEED)), 1)
