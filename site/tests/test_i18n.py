"""python3 -m unittest discover -s site/tests -p "test_i18n.py"

Multilingue (D043) : découpage en blocs, marqueurs, traduction d'une page, chemins par langue, hreflang, pages omises.
Tout tourne hors ligne : la table de traduction est posée dans le test, aucun appel au modèle.
"""
import sys
import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent))
sys.path.insert(0, str(ICI.parent.parent / "etl"))
import i18n  # noqa: E402
import traduire  # noqa: E402
import traduire_comptes  # noqa: E402

PAGE = """<!doctype html>
<html lang="fr">
<head>
<title>Tyrrel Bay | Portolea</title>
<meta name="description" content="Mouiller à Tyrrel Bay : sable et herbiers.">
<link rel="canonical" href="https://portolea.example/fr/grenade/carriacou/tyrrel-bay/">
<meta property="og:locale" content="fr_FR">
<script type="application/ld+json">{"@type": "Place", "name": "Tyrrel Bay", "description": "Baie du sud-ouest.", "inLanguage": "fr", "url": "https://portolea.example/fr/grenade/carriacou/tyrrel-bay/"}</script>
</head>
<body>
<details class="s-langues"><summary aria-label="Choisir la langue"><svg><path d="M0"/></svg><span class="s-langues__code">FR</span></summary><ul class="s-langues__liste"><li><span aria-current="true">Français</span></li><li><a href="/en/" lang="en" hreflang="en">English</a></li></ul></details>
<h1>Mouillage de Tyrrel Bay</h1>
<p>Baie du sud-ouest de <a href="/fr/grenade/carriacou/">Carriacou</a>, à 2,5 M du bourg. <img src="x.webp" alt="Voiliers au mouillage"></p>
<h3 lang="en">Anchorage tour Tyrrel Bay</h3>
<ul><li>23 US$</li><li>Bouées</li></ul>
<table><tr><th title="janvier">J</th><th title="février">F</th></tr></table>
<ul class="s-pied__liens"><li><span aria-current="true">Français</span></li><li><a href="/en/" lang="en" hreflang="en">English</a></li></ul>
</body>
</html>
"""
TABLE = {
    "Tyrrel Bay | Portolea": "Tyrrel Bay | Portolea",
    "Choisir la langue": "Choose the language",
    "Mouiller à Tyrrel Bay : sable et herbiers.": "Anchoring at Tyrrel Bay: sand and seagrass.",
    "Tyrrel Bay": "Tyrrel Bay",
    "Baie du sud-ouest.": "South-west bay.",
    "Mouillage de Tyrrel Bay": "Tyrrel Bay anchorage",
    "Baie du sud-ouest de ⟦0⟧Carriacou⟦1⟧, à 2,5 M du bourg.": "South-west bay of ⟦0⟧Carriacou⟦1⟧, 2.5 M from the village.",
    "Voiliers au mouillage": "Sailing boats at anchor",
    "23 US$": "US$23",
    "Bouées": "Buoys",
    "English": "English",
    "janvier": "January",
    "février": "February",
}


def table(lg):
    return {i18n.empreinte(k): v for k, v in TABLE.items()}


class Blocs(unittest.TestCase):
    def test_marqueurs_et_entites(self):
        source, balises = i18n.marquer('Baie de <a href="/fr/x/">l&#x27;Esterre</a> &amp; co')
        self.assertEqual(source, "Baie de ⟦0⟧l'Esterre⟦1⟧ & co")
        self.assertEqual(balises, ['<a href="/fr/x/">', "</a>"])
        self.assertEqual(i18n.demarquer("Bay of ⟦0⟧l'Esterre⟦1⟧ & co", balises), 'Bay of <a href="/fr/x/">l\'Esterre</a> &amp; co')
        self.assertEqual(i18n.demarquer('Dire "non"', [], attribut=True), "Dire &quot;non&quot;")

    def test_empreinte_ignore_les_espaces(self):
        self.assertEqual(i18n.empreinte("a  b\n c"), i18n.empreinte("a b c"))
        self.assertNotEqual(i18n.empreinte("a b"), i18n.empreinte("a c"))

    def test_traduisible(self):
        self.assertTrue(i18n.traduisible("Bouées"))
        self.assertFalse(i18n.traduisible("⟦0⟧ 23 — ⟦1⟧"))


class Page(unittest.TestCase):
    def setUp(self):
        i18n.lire.cache_clear()

    def test_nom_propre_en_bdi_non_traduit(self):
        """D084 : une seule traduction de « Services · ⟦0⟧§⟦1⟧ » sert pour toutes les fiches ; le nom reste tel quel."""
        t = {i18n.empreinte("Services · ⟦0⟧§⟦1⟧"): "Services · ⟦0⟧§⟦1⟧", i18n.empreinte("À terre · ⟦0⟧§⟦1⟧"): "Ashore · ⟦0⟧§⟦1⟧"}
        with mock.patch.object(i18n, "lire", lambda lg: t):
            tr = i18n.Traducteur("en")
            self.assertEqual(tr.fragment("À terre · <bdi>Tyrrel Bay</bdi>"), "Ashore · <bdi>Tyrrel Bay</bdi>")
            self.assertEqual(tr.fragment("À terre · <bdi>Le Marin &amp; co</bdi>"), "Ashore · <bdi>Le Marin &amp; co</bdi>")
            self.assertEqual(tr.fragment("Services · <bdi>Anse Mitan</bdi>"), "Services · <bdi>Anse Mitan</bdi>")
        self.assertEqual(tr.manquants, {})

    def test_page_traduite(self):
        with mock.patch.object(i18n, "lire", table):
            tr = i18n.Traducteur("en")
            t = tr.html(PAGE)
        self.assertIsNotNone(t, tr.manquants)
        self.assertIn('<html lang="en">', t)
        self.assertIn('<meta property="og:locale" content="en_US">', t)
        self.assertIn("<title>Tyrrel Bay | Portolea</title>", t)
        self.assertIn('content="Anchoring at Tyrrel Bay: sand and seagrass."', t)
        self.assertIn('<p>South-west bay of <a href="/fr/grenade/carriacou/">Carriacou</a>, 2.5 M from the village. '
                      '<img src="x.webp" alt="Sailing boats at anchor"></p>', t)
        self.assertIn("<li>US$23</li><li>Buoys</li>", t)
        self.assertIn('<th title="January">J</th><th title="February">F</th>', t)  # initiales des mois
        self.assertIn('<h3 lang="en">Anchorage tour Tyrrel Bay</h3>', t)  # texte déjà en anglais : laissé tel quel
        self.assertIn('"description": "South-west bay.", "inLanguage": "en"', t)
        self.assertIn('<svg><path d="M0"/></svg>', t)  # opaque intact
        self.assertEqual(tr.manquants, {})

    def test_quelques_blocs_manquants_restent_en_francais(self):
        table = {i18n.empreinte("Un"): "One"}
        page = '<html lang="fr"><body>' + "<p>Un</p>" * 60 + "<p>Deux</p></body></html>"
        with mock.patch.object(i18n, "lire", lambda lg: table), mock.patch.object(i18n, "gabarits", lambda lg: {}):
            tr = i18n.Traducteur("en")
            t = tr.html(page)
            self.assertIn('<p><span lang="fr">Deux</span></p>', t)
            self.assertEqual(t.count("<p>One</p>"), 60)
            self.assertIn("Deux", tr.manquants)  # relevé quand même : traduit au passage suivant
            self.assertIsNone(tr.html(page.replace("</body>", "<p>Trois</p></body>")))  # 2 manquants sur 62 : trop

    def test_un_nombre_change_reprend_la_traduction(self):
        lignes = [("⟦0⟧Martinique⟦1⟧67⟦2⟧ lieux⟦3⟧", "⟦0⟧Martinique⟦1⟧67⟦2⟧ places⟦3⟧"),
                  ("Les 3 ports et 13 mouillages", "The 3 ports and 13 anchorages"),
                  ("2 ports, dont 2 avec fiche", "2 harbours, both with a page"),  # nombre répété : écarté
                  ("1102 lieux", "1,102 places")]  # forme changée : écartée
        with tempfile.TemporaryDirectory() as dossier:
            csv_en = Path(dossier) / "en.csv"
            with csv_en.open("w", encoding="utf-8", newline="") as f:
                w = csv.writer(f)
                w.writerow(i18n.COLONNES)
                w.writerows([i18n.empreinte(a), a, b, "", ""] for a, b in lignes)
            with mock.patch.object(i18n, "fichier", lambda lg: csv_en):
                i18n.gabarits.cache_clear()
                self.assertEqual(len(i18n.gabarits("en")), 2)
                with mock.patch.object(i18n, "lire", lambda lg: {}):
                    tr = i18n.Traducteur("en")
                    self.assertEqual(tr.bloc("⟦0⟧Martinique⟦1⟧68⟦2⟧ lieux⟦3⟧"), "⟦0⟧Martinique⟦1⟧68⟦2⟧ places⟦3⟧")
                    self.assertEqual(tr.bloc("Les 13 ports et 3 mouillages"), "The 13 ports and 3 anchorages")
                    self.assertIsNone(tr.bloc("1103 lieux"))
                i18n.gabarits.cache_clear()

    def test_bloc_manquant_omet_la_page_et_le_releve(self):
        courte = {k: v for k, v in TABLE.items() if k != "Bouées"}
        with mock.patch.object(i18n, "lire", lambda lg: {i18n.empreinte(k): v for k, v in courte.items()}):
            tr = i18n.Traducteur("en")
            tr.page = "fr/x/index.html"
            self.assertIsNone(tr.html(PAGE))
        self.assertEqual(tr.manquants, {"Bouées": {"n": 1, "exemple": "fr/x/index.html"}})

    def test_bascule_et_hreflang(self):
        versions = {"fr": "/fr/grenade/carriacou/tyrrel-bay/", "en": "/en/grenada/carriacou/tyrrel-bay/"}
        liens = i18n.hreflang(versions, versions["fr"], "https://portolea.example")
        self.assertIn('<link rel="alternate" hreflang="en" href="https://portolea.example/en/grenada/carriacou/tyrrel-bay/">', liens)
        self.assertIn('hreflang="x-default" href="https://portolea.example/en/grenada/carriacou/tyrrel-bay/"', liens)
        self.assertIn('hreflang="x-default" href="https://portolea.example/"', i18n.hreflang({"fr": "/fr/"}, "/fr/", "https://portolea.example"))
        fr = i18n.bascule(PAGE, "fr", versions)
        self.assertEqual(fr.count('<li><a href="/en/grenada/carriacou/tyrrel-bay/" lang="en" hreflang="en">English</a></li>'), 2)  # en-tête, pied
        en = i18n.bascule(PAGE, "en", versions)
        self.assertEqual(en.count('<li><span aria-current="true">English</span></li>'), 2)
        self.assertIn('<span class="s-langues__code">EN</span>', en)
        sans = i18n.bascule(PAGE, "fr", {"fr": "/fr/grenade/carriacou/tyrrel-bay/"}, publiees={"/fr/"})  # anglais non publié
        self.assertNotIn('hreflang="en"', sans)
        self.assertNotIn("<li></li>", sans)
        self.assertIn('<li><span aria-current="true">Français</span></li></ul>', sans)
        accueil = i18n.bascule(PAGE, "fr", {"fr": "/fr/grenade/carriacou/tyrrel-bay/"}, publiees={"/fr/", "/en/"})
        self.assertEqual(accueil.count('<a href="/en/" lang="en" hreflang="en">English</a>'), 2)
        self.assertEqual(en.count('<li><a href="/fr/grenade/carriacou/tyrrel-bay/" lang="fr" hreflang="fr">Français</a></li>'), 2)


class Chemins(unittest.TestCase):
    D = {
        "zones": [{"ext_key": "GD", "niveau": "pays", "pays": "GD", "nom": "Grenade"},
                  {"ext_key": "GD/ile:Grenade", "niveau": "ile", "pays": "GD", "parent": "GD", "nom": "Grenade"},
                  {"ext_key": "GD/archipel:Grenadines", "niveau": "archipel", "pays": "GD", "parent": "GD", "nom": "Grenadines"},
                  {"ext_key": "GD/archipel:Grenadines/ile:Carriacou", "niveau": "ile", "pays": "GD", "parent": "GD/archipel:Grenadines", "nom": "Carriacou"}],
        "chemins": {"GD": "/fr/grenade/", "GD/ile:Grenade": "/fr/grenade/", "GD/archipel:Grenadines": "/fr/grenade/grenadines/",
                    "GD/archipel:Grenadines/ile:Carriacou": "/fr/grenade/carriacou/"},
        "lieux": [{"ext_key": "L1", "zone_key": "GD/archipel:Grenadines/ile:Carriacou", "nom": "Tyrrel Bay", "sous_type": "Mouillage"},
                  {"ext_key": "L2", "zone_key": "GD/archipel:Grenadines/ile:Carriacou", "nom": "Hillsborough", "sous_type": "Port"}],
        "chemins_lieux": {"L1": "/fr/grenade/carriacou/tyrrel-bay/", "L2": "/fr/grenade/carriacou/hillsborough/"},
    }
    D["par_cle"] = {z["ext_key"]: z for z in D["zones"]}
    NOMS = {"GD": {"libelles": {"en": "Grenada", "es": "Granada"}}, "GD/archipel:Grenadines": {"libelles": {"en": "Grenadines"}}}

    def test_chemins_et_correspondances(self):
        with mock.patch.object(i18n, "noms_zones", lambda: self.NOMS):
            corr = i18n.correspondances(self.D, "en")
        self.assertEqual(corr["/fr/grenade/"], "/en/grenada/")
        self.assertEqual(corr["/fr/grenade/carriacou/"], "/en/grenada/carriacou/")  # pas de libellé : nom français
        self.assertNotIn("/fr/grenade/carriacou/mouillages/", corr)  # D058 : plus de hub par zone
        self.assertEqual(corr["/fr/antilles/ports/"], "/en/caribbean/ports/")
        self.assertEqual(corr["/fr/grenade/carriacou/tyrrel-bay/"], "/en/grenada/carriacou/tyrrel-bay/")
        self.assertEqual(i18n.traduire_chemin("/fr/contact/", "en", corr), "/en/contact/")
        # D108 : cinq pages fixes ont une adresse traduite, ancres comprises
        self.assertEqual(i18n.traduire_chemins('href="/fr/preparer-sa-croisiere/#formalites"', "en", corr), 'href="/en/plan-your-cruise/#formalites"')
        self.assertEqual(corr["/fr/itineraires/nouveau/"], "/en/itineraries/new/")
        with mock.patch.object(i18n, "noms_zones", lambda: self.NOMS):
            self.assertEqual(i18n.correspondances(self.D, "de")["/fr/carte/"], "/de/karte/")
        texte = 'href="/fr/grenade/" et https://portolea.example/fr/grenade/carriacou/tyrrel-bay/#carte'
        self.assertEqual(i18n.traduire_chemins(texte, "en", corr),
                         'href="/en/grenada/" et https://portolea.example/en/grenada/carriacou/tyrrel-bay/#carte')
        with mock.patch.object(i18n, "noms_zones", lambda: self.NOMS):
            self.assertEqual(i18n.chemins_zones(self.D, "es")["GD/ile:Grenade"], "/es/granada/")  # île principale : page du pays

    def test_pays_homonymes_dans_la_langue(self):
        """D084 : en espagnol, Saint-Martin et Sint Maarten s'appellent « San Martín » ; chacun garde son segment français."""
        d = {"zones": [{"ext_key": "MF", "niveau": "pays", "pays": "MF", "nom": "Saint-Martin"},
                       {"ext_key": "SX", "niveau": "pays", "pays": "SX", "nom": "Sint Maarten"}],
             "chemins": {"MF": "/fr/saint-martin/", "SX": "/fr/sint-maarten/"}}
        noms = {"MF": {"libelles": {"es": "San Martín"}}, "SX": {"libelles": {"es": "San Martín"}}}
        with mock.patch.object(i18n, "noms_zones", lambda: noms):
            self.assertEqual(i18n.chemins_zones(d, "es"), {"MF": "/es/saint-martin/", "SX": "/es/sint-maarten/"})


class Site(unittest.TestCase):
    """multilingue() sur un site de deux pages : l'une traduisible, l'autre non."""
    SITE = "https://portolea.example"
    AUTRE = PAGE.replace("Tyrrel Bay", "Hillsborough").replace("tyrrel-bay", "hillsborough").replace("<li>Bouées</li>", "<li>Quai</li>")

    def fichiers(self):
        return {"fr/grenade/carriacou/tyrrel-bay/index.html": PAGE.replace("</body>", i18n.BLOC_TEXTES + '<script src="/assets/site.js?v=1" defer></script></body>'),
                "fr/grenade/carriacou/hillsborough/index.html": self.AUTRE,
                "fr/index.html": PAGE.replace("/fr/grenade/carriacou/tyrrel-bay/", "/fr/"), "404.html": "<html lang=\"fr\"><p>Bouées</p></html>",
                "assets/site.js": "x.href = '/fr/compte/';", "assets/recherche.json": '[{"n": "Grenade", "s": "Pays", "u": "/fr/grenade/", "t": "zone"}]',
                "llms.txt": "# Portolea\n\n- [Tyrrel Bay](https://portolea.example/fr/grenade/carriacou/tyrrel-bay/)",
                "sitemap.xml": "".join(f"<url><loc>{self.SITE}{u}</loc><lastmod>2026-11-20</lastmod></url>"
                                       for u in ("/fr/", "/fr/grenade/carriacou/tyrrel-bay/", "/fr/grenade/carriacou/hillsborough/")),
                "robots.txt": "User-agent: *\nDisallow: /fr/proposer-un-lieu/\n", "_redirects": "/ /fr/ 302\n"}

    def test_site_en_deux_langues(self):
        table = dict(TABLE, **{"Hillsborough | Portolea": "Hillsborough | Portolea", "Mouillage de Hillsborough": "Hillsborough anchorage",
                               "Pays": "Country", "# Portolea": "# Portolea", "⟦0⟧Tyrrel Bay⟦1⟧": "⟦0⟧Tyrrel Bay⟦1⟧",
                               "- [Tyrrel Bay](https://portolea.example/fr/grenade/carriacou/tyrrel-bay/)": "- [Tyrrel Bay](https://portolea.example/fr/grenade/carriacou/tyrrel-bay/)"})
        with mock.patch.object(i18n, "lire", lambda lg: {i18n.empreinte(k): v for k, v in table.items()} if lg == "en" else {}), \
                mock.patch.object(i18n, "noms_zones", lambda: Chemins.NOMS):
            fichiers, rapport = i18n.multilingue(self.fichiers(), Chemins.D, self.SITE, {"site.js": "x.href = '/fr/compte/'; T('Bouées'); T(\"Quai\");"})
        self.assertEqual(rapport["en"]["publiees"], 3)  # accueil, Tyrrel Bay, 404 ; Hillsborough omise (« Quai » manque)
        self.assertEqual(rapport["en"]["omises"], ["/fr/grenade/carriacou/hillsborough/"])
        self.assertEqual(rapport["en"]["manquants"]["Quai"]["n"], 2)  # la page de Hillsborough et le script (D102)
        self.assertEqual(rapport["de"]["publiees"], 0)
        en = fichiers["en/grenada/carriacou/tyrrel-bay/index.html"]
        self.assertIn('<html lang="en">', en)
        self.assertIn('<link rel="alternate" hreflang="fr" href="https://portolea.example/fr/grenade/carriacou/tyrrel-bay/">', en)
        self.assertIn('<link rel="alternate" hreflang="en" href="https://portolea.example/en/grenada/carriacou/tyrrel-bay/">', en)
        self.assertIn('<link rel="canonical" href="https://portolea.example/en/grenada/carriacou/tyrrel-bay/">', en)
        self.assertIn('href="/en/grenada/carriacou/"', en)  # lien interne traduit
        fr = fichiers["fr/grenade/carriacou/tyrrel-bay/index.html"]
        self.assertIn('hreflang="en" href="https://portolea.example/en/grenada/carriacou/tyrrel-bay/"', fr)
        self.assertNotIn('hreflang="de"', fr)
        self.assertIn('hreflang="x-default" href="https://portolea.example/en/grenada/carriacou/tyrrel-bay/"', fr)
        self.assertNotIn("en/grenada/carriacou/hillsborough/index.html", fichiers)
        self.assertIn("<sitemap><loc>https://portolea.example/sitemap-en.xml</loc></sitemap>", fichiers["sitemap.xml"])
        self.assertIn("<loc>https://portolea.example/en/grenada/carriacou/tyrrel-bay/</loc>", fichiers["sitemap-en.xml"])
        self.assertNotIn("hillsborough", fichiers["sitemap-en.xml"])
        self.assertIn("/en/grenada/carriacou/hillsborough/ /fr/grenade/carriacou/hillsborough/ 302", fichiers["_redirects"])
        self.assertIn("/de/* /fr/:splat 302", fichiers["_redirects"])
        self.assertFalse(any(ligne.startswith("/ ") for ligne in fichiers["_redirects"].split("\n")))  # la racine n'est plus redirigée
        self.assertIn('<a href="/en/" lang="en" hreflang="en">English</a>', fichiers["index.html"])
        self.assertNotIn('hreflang="de"', fichiers["index.html"])
        self.assertIn("Disallow: /en/proposer-un-lieu/", fichiers["robots.txt"])
        # D102 : un seul jeu de scripts ; le catalogue des textes des scripts par langue, et celui de la page dans la page
        self.assertNotIn("assets/en/site.js", fichiers)
        self.assertEqual(json.loads(fichiers["assets/textes.en.json"]), {"Bouées": "Buoys"})  # « Quai » manque : absent, le français restera
        self.assertEqual(rapport["en"]["manquants"]["Quai"]["n"], 2)  # la page de Hillsborough et le script
        en = fichiers["en/grenada/carriacou/tyrrel-bay/index.html"]
        self.assertIn('<script type="application/json" id="textes">{"Bouées":"Buoys"}</script><script src="/assets/site.js?v=1" defer></script>', en)
        self.assertEqual(i18n.textes_js("T('a\\'b'); T(\"c\"); T('a\\'b'); T(x)"), ["a'b", "c"])
        self.assertIn('"n":"Grenada","s":"Country","u":"/en/grenada/"', fichiers["assets/recherche.en.json"])
        self.assertIn("(https://portolea.example/en/grenada/carriacou/tyrrel-bay/)", fichiers["en/llms.txt"])
        self.assertEqual(fichiers["llms.txt"], fichiers["en/llms.txt"])  # racine : version anglaise
        self.assertTrue(fichiers["fr/llms.txt"].startswith("# Portolea"))
        self.assertIn("<p>Buoys</p>", fichiers["en/404.html"])

    def test_page_fixe_traduite(self):
        """D108 : la carte a son adresse traduite (/en/map/), liée par hreflang ; l'ancienne (/en/carte/) redirige en 301."""
        fichiers = self.fichiers()
        fichiers["fr/carte/index.html"] = PAGE.replace("/fr/grenade/carriacou/tyrrel-bay/", "/fr/carte/")
        fichiers["fr/index.html"] += '<a href="/fr/carte/">'
        with mock.patch.object(i18n, "lire", lambda lg: {i18n.empreinte(k): v for k, v in TABLE.items()} if lg == "en" else {}), \
                mock.patch.object(i18n, "noms_zones", lambda: Chemins.NOMS):
            fichiers, _ = i18n.multilingue(fichiers, Chemins.D, self.SITE, {})
        self.assertNotIn("en/carte/index.html", fichiers)
        carte = fichiers["en/map/index.html"]
        self.assertIn('<link rel="canonical" href="https://portolea.example/en/map/">', carte)
        self.assertIn('hreflang="fr" href="https://portolea.example/fr/carte/"', carte)
        self.assertIn('href="/en/map/"', fichiers["en/index.html"])
        self.assertIn("/en/carte/ /en/map/ 301", fichiers["_redirects"])
        self.assertIn("/en/carte /en/map/ 301", fichiers["_redirects"])
        self.assertNotIn("/en/faq", fichiers["_redirects"])  # page absente du site : aucune règle


class Verification(unittest.TestCase):
    def test_defauts(self):
        self.assertEqual(traduire.defauts("Baie de ⟦0⟧Carriacou⟦1⟧, à 2,5 M", "Bay of ⟦0⟧Carriacou⟦1⟧, 2.5 M away"), [])
        self.assertIn("marqueurs", traduire.defauts("⟦0⟧Carriacou⟦1⟧", "Carriacou"))
        self.assertIn("nombres", traduire.defauts("23 US$ la nuit", "US$25 a night"))
        self.assertIn("adresses", traduire.defauts("Voir https://a.example/x", "See https://b.example/x"))
        self.assertIn("balise", traduire.defauts("Bouées", "<b>Buoys</b>"))
        self.assertIn("inchangé", traduire.defauts("Les bouées sont payantes dans la baie", "Les bouées sont payantes dans la baie"))
        self.assertEqual(traduire.defauts("Marina", "Marina"), [])
        self.assertEqual(traduire.defauts("Le Fruit de la Patience", "Le Fruit de la Patience"), [])  # nom d'un restaurant
        self.assertEqual(traduire.defauts("⟦0⟧XIXe siècle⟦1⟧", "⟦0⟧19th century⟦1⟧"), [])
        self.assertIn("nombres", traduire.defauts("Au XIXe siècle, 3 forts", "In the 19th century, 4 forts"))
        # refusées à chaque passage jusqu'au 27/11 : heures écrites autrement, 24/7, siècles, « 1er », décennies
        for source, texte in (("Ancre tolérée jusqu'à 72 heures", "Kotwica tolerowana do 72 godzin"),
                              ("Bureaux de 8 h à 17 h", "Biura od 8 do 17"), ("2,75 BSD ; 5,25 en bout", "2,75 BSD; 5,25 am Stegende"),
                              ("Accès libre 24 h/24", "Open access 24/7"), ("Ouvert 24 h sur 24", "Otwarte całodobowo"), ("Le XVIe siècle", "The 16th century"),
                              ("⟦0⟧1ère moitié du XXe siècle⟦1⟧", "⟦0⟧First half of the 20th century⟦1⟧"),
                              ("Saba Rock 30 $ (1er arrivé)", "Saba Rock $30 (first come)"), ("Dans les années 1970", "W latach 70."),
                              ("338 personnes en 1820.", "1820 338 Menschen."), ("À parité avec l’USD", "Im Kurs 1:1 zum USD")):
            self.assertEqual(traduire.defauts(source, texte), [], source)
        self.assertIn("nombres", traduire.defauts("jusqu'à 72 heures", "do 27 godzin"))
        self.assertIn("nombres", traduire.defauts("Le XVIe siècle", "The 17th century"))
        self.assertIn("nombres", traduire.defauts("Dans les années 1970", "W latach 80."))
        self.assertEqual(traduire.defauts("x", ""), ["vide"])
        # heures, adresse suivie d'une parenthèse, « < » déjà dans le source
        self.assertEqual(traduire.defauts("Lun–sam 8 h–12 h et 14 h–17 h 30, 32 places", "Mon–Sat 8:00–12:00 and 2:00–5:30 p.m., 32 berths"), [])
        self.assertIn("nombres", traduire.defauts("Ouvert 8 h–17 h, 32 places", "Open 8 a.m.–5 p.m., 30 berths"))
        self.assertEqual(traduire.defauts("[Camana Bay : port](https://x.example/fr/a/) : amarrage", "[Camana Bay: harbour](https://x.example/fr/a/): berthing"), [])
        self.assertEqual(traduire.defauts("50 EC$ (<20 GRT) la nuit", "EC$50 (<20 GRT) a night"), [])
        self.assertEqual(traduire.defauts("2 ports répertoriés, dont 2 avec leur fiche, 7 j/7", "2 harbours listed, both with their page, 7 days a week"), [])
        self.assertEqual(traduire.defauts("Ouvert de 8 à 17 heures, souvent à 8 heures 30 ; 24 h plus tôt, 1102 lieux, 7 j/7",
                                          "Open 8 a.m. to 5 p.m., often at 8:30 a.m.; 24 hours earlier, 1,102 places, 7 days a week"), [])
        self.assertEqual(traduire.defauts("Auberge de la Roche d'Or", "Auberge de la Roche d'Or"), [])  # un titre court peut rester tel quel

    def test_reparer_les_marqueurs_de_bord(self):
        self.assertEqual(traduire.reparer("⟦0⟧Envoyer", "Send"), "⟦0⟧Send")
        self.assertEqual(traduire.reparer("⟦0⟧Fin du XIXe siècle⟦1⟧", "Late 19th century"), "⟦0⟧Late 19th century⟦1⟧")
        self.assertEqual(traduire.reparer("⟦0⟧Depuis Marigot Bay, y aller en taxi.", "⟦0⟧From Marigot Bay, go by taxi.⟦1⟧"), "⟦0⟧From Marigot Bay, go by taxi.")
        self.assertEqual(traduire.reparer("⟦0⟧Prix⟦1⟧ : ⟦2⟧10 $⟦3⟧", "Price ⟦2⟧$10⟦3⟧"), "Price ⟦2⟧$10⟦3⟧")  # marqueurs au milieu : rien
        self.assertEqual(traduire.reparer("Bouées", "Buoys"), "Buoys")
        self.assertEqual(traduire.reparer("Tél. ⟦0⟧+590 1⟦1⟧", "Tel. <0>⟦0⟧+590 1⟦1⟧</1>"), "Tel. ⟦0⟧+590 1⟦1⟧")
        self.assertEqual(traduire.reparer("composez le ⟦0⟧+596 596 74 83 83⟦1⟧ avant", "dial +596 596 74 83 83 before"), "dial ⟦0⟧+596 596 74 83 83⟦1⟧ before")

    def test_quota_epuise(self):
        self.assertTrue(traduire.quota_epuise(RuntimeError("You've hit your session limit · resets 6:40pm (Europe/Paris)")))
        self.assertFalse(traduire.quota_epuise(RuntimeError("code 1")))

    def test_en_attente_ignore_les_refus(self):
        with tempfile.TemporaryDirectory() as d:
            refus = Path(d) / "defauts.csv"
            refus.write_text("langue,source,texte,defauts,date\nen,Quai,Quai,inchangé,2026-11-26\n", encoding="utf-8")
            rapport = {"en": {"manquants": {"Quai": {"n": 1}, "Bouées": {"n": 2}}}, "de": {"manquants": {"Quai": {"n": 1}}}}
            with mock.patch.object(i18n, "DEFAUTS", refus):
                self.assertEqual(i18n.en_attente(rapport), {"en": {"Bouées": {"n": 2}}, "de": {"Quai": {"n": 1}}})

    def traduction_auto(self, appeler, etats):
        """Lance traduire.auto avec un faux build (un rapport par assemblage) ; renvoie le faux build."""
        def assembler():
            i18n.RAPPORT = etats.pop(0) if len(etats) > 1 else etats[0]
            return {}
        faux = mock.Mock(assembler=mock.Mock(side_effect=assembler), ecrire=mock.Mock())
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(sys.modules, {"build": faux}), \
                mock.patch.object(traduire, "VERROU", Path(d) / "verrou"), mock.patch.object(i18n, "DEFAUTS", Path(d) / "defauts.csv"), \
                mock.patch.object(traduire, "trouver_cli", lambda: "claude"), mock.patch.object(traduire, "appeler", appeler), \
                mock.patch.object(i18n, "ecrire"), mock.patch.object(traduire, "ecrire_defauts"), mock.patch("builtins.print"):
            traduire.auto("haiku", 1, 100)
        return faux

    def test_traduction_automatique(self):
        """Les blocs en attente sont traduits, puis le site est reconstruit une fois ; rien en attente : rien ne bouge."""
        faux = self.traduction_auto(lambda cli, lg, lot, modele: {0: "Buoys"},
                                    [{"en": {"manquants": {"Bouées": {"n": 1}}}}, {"en": {"manquants": {}}}])
        faux.ecrire.assert_called_once()
        faux = self.traduction_auto(lambda cli, lg, lot, modele: {0: "Buoys"}, [{"en": {"manquants": {}}}])
        faux.ecrire.assert_not_called()

    def test_traduction_automatique_sans_claude(self):
        """Claude injoignable (bac à sable, hors ligne) : arrêt après trois échecs d'affilée, site inchangé."""
        appels = []
        def appeler(cli, lg, lot, modele):
            appels.append(lot)
            raise RuntimeError("code 1")
        manquants = {s: {"n": 1} for s in ("Bouées", "Quai", "Plage", "Phare", "Église")}
        faux = self.traduction_auto(appeler, [{"en": {"manquants": manquants}}])
        self.assertEqual(len(appels), 3)
        faux.ecrire.assert_not_called()

    def test_lots_les_plus_partages_d_abord(self):
        manquants = {"a": {"n": 1}, "b": {"n": 9}, "c": {"n": 3}}
        self.assertEqual(traduire.lots(manquants, 2), [["b", "c"], ["a"]])
        self.assertEqual(traduire.lots({"un deux trois": {"n": 1}, "quatre": {"n": 1}}, 9, mots_max=3), [["quatre"], ["un deux trois"]])


class Comptes(unittest.TestCase):
    def test_chaque_forme_de_la_phrase_de_compte_est_traduite(self):
        """30/12 : mouillages, champs de bouées et ports comptés à part. Toute forme que page_zone.compte écrit (genre absent,
        singulier, pluriel ; une ou plusieurs fiches ; date de chaque bassin ; hub des mouillages et ses classés) a sa traduction dans chaque
        langue, nombres recopiés : sinon le chapô reste en français et la page de zone peut être omise. Une forme manque
        (nouveau mois de données, phrase retouchée) : python3 etl/traduire_comptes.py --ecrire."""
        import itertools
        import bassin
        import donnees
        import page_zone
        self.assertEqual({lg: len(traduire_comptes.manquantes(lg)) for lg in i18n.AUTRES}, {lg: 0 for lg in i18n.AUTRES})
        genres = {"mouillage": {"type": "mouillage", "sous_type": None}, "bouees": {"type": "mouillage", "sous_type": "Champ de bouées"},
                  "port_marina": {"type": "port_marina", "sous_type": "Marina"}}
        classes_par = " classés par Portolea score, du mieux noté au moins bien, toutes îles confondues. "
        dates = {b.get("date_donnees") or donnees.DATE_DONNEES for b in bassin.tous()}
        for lg in i18n.AUTRES:
            tr = i18n.Traducteur(lg)
            for ns in itertools.product((0, 1, 3), repeat=3):
                lieux = [{**genres[g], "ext_key": f"{g}{i}"} for g, n in zip(genres, ns) for i in range(n)]
                d = {"chemins_lieux": {x["ext_key"]: f"/fr/{x['ext_key']}/" for x in lieux}}
                for date, publiees in itertools.product(dates, (set(), {"/fr/port_marina0/", "/fr/bouees0/"}, set(d["chemins_lieux"].values()))):
                    phrase = page_zone.compte(lieux, publiees, {**d, "bassin": {"date_donnees": date}})
                    # Le hub des mouillages (sans port) : ses classés en tête, mouillages et champs de bouées nommés à part
                    hub = [donnees.decompte({"mouillage": a, donnees.BOUEES: b}) + classes_par + phrase
                           for a, b in itertools.product((0, 1, 3), repeat=2) if (a or b) and a <= ns[0] and b <= ns[1] and not ns[2]]
                    for source in [phrase, *hub] if lieux else ():
                        t = tr.chercher(source)
                        self.assertIsNotNone(t, (lg, source))
                        self.assertEqual(sorted(i18n.NOMBRE.findall(t)), sorted(i18n.NOMBRE.findall(source)), (lg, source, t))

    def test_bloc_du_classement_derive_du_bloc_sans_champs_de_bouees(self):
        """Un bloc du classement qui nomme les champs de bouées prend la traduction du même bloc sans eux : seul le nom change,
        dans son morceau ; rien à dériver, bloc d'avant non traduit ou nom introuvable : None (le bloc reste à etl/traduire.py)."""
        class Faux:
            LIGNES = {"⟦0⟧Bon⟦1⟧⟦2⟧N° 2 sur 33 mouillages classés · Martinique⟦3⟧": "⟦0⟧Good anchorages⟦1⟧⟦2⟧No. 2 of 33 ranked anchorages · Martinique⟦3⟧",
                      "Top mouillage · n° 2 · Martinique": "Top anchorage · no. 2 · Martinique", "Top mouillage · Corse": "Best spot · Corsica"}

            def chercher(self, source):
                return self.LIGNES.get(source)
        derive = lambda bloc: traduire_comptes.deriver("en", bloc, Faux())  # noqa: E731
        self.assertEqual(derive("⟦0⟧Bon⟦1⟧⟦2⟧N° 2 sur 33 mouillages et champs de bouées classés · Martinique⟦3⟧"),
                         "⟦0⟧Good anchorages⟦1⟧⟦2⟧No. 2 of 33 ranked anchorages and mooring fields · Martinique⟦3⟧")
        self.assertEqual(derive("Top champ de bouées · n° 2 · Martinique"), "Top mooring field · no. 2 · Martinique")
        self.assertIsNone(derive("Top champ de bouées · Corse"))  # « anchorage » introuvable dans la traduction d'avant
        self.assertIsNone(derive("Top champ de bouées · Sardaigne"))  # bloc d'avant non traduit
        self.assertIsNone(derive("Anse Mitan"))


class AnciennesAdresses(unittest.TestCase):
    """D124 : une adresse publiée qui change redirige en 301 vers la nouvelle, dans sa langue."""
    D = {"chemins": {"svg": "/fr/svg/", "union": "/fr/svg/union-island/"},
         "chemins_lieux": {"clifton": "/fr/svg/union-island/clifton/"}}
    VERSIONS = {"/fr/svg/union-island/clifton/": {"fr": "/fr/svg/union-island/clifton/", "es": "/es/svg/union/clifton/"},
                "/fr/svg/": {"fr": "/fr/svg/", "es": "/es/svg/"}, "/fr/carte/": {"fr": "/fr/carte/"}}

    def test_redirige_vers_la_nouvelle_adresse_de_la_langue(self):
        connues = {"/es/svg/granadinas/clifton/": "l:clifton", "/fr/svg/grenadines/clifton/": "l:clifton"}
        publiees = {c for v in self.VERSIONS.values() for c in v.values()}
        lignes, registre = i18n.anciennes_adresses(self.VERSIONS, self.D, publiees, connues)
        self.assertEqual(lignes, ["/es/svg/granadinas/clifton/ /es/svg/union/clifton/ 301",
                                  "/fr/svg/grenadines/clifton/ /fr/svg/union-island/clifton/ 301"])
        self.assertEqual(registre["/es/svg/union/clifton/"], "l:clifton")  # l'adresse actuelle entre au registre
        self.assertEqual(registre["/fr/svg/"], "z:svg")
        self.assertNotIn("/fr/carte/", registre)  # pages fixes : D108 s'en occupe

    def test_adresse_encore_publiee_ou_sans_cible_ne_redirige_pas(self):
        connues = {"/es/svg/": "l:clifton", "/de/svg/alt/clifton/": "l:clifton", "/fr/vieux/": "l:disparu"}
        publiees = {c for v in self.VERSIONS.values() for c in v.values()}
        lignes, _ = i18n.anciennes_adresses(self.VERSIONS, self.D, publiees, connues)
        self.assertEqual(lignes, [])  # publiée ; langue sans version ; lieu supprimé (404 voulu)

    def test_zone_fusionnee(self):
        """D128 : la page de l'ancien comitat de Šibenik-Knin redirige vers la Dalmatie du Nord, qui l'a absorbé."""
        d = {"chemins": {"HR/region:Comitat de Zadar": "/fr/croatie/dalmatie-du-nord/"}, "chemins_lieux": {}}
        versions = {"/fr/croatie/dalmatie-du-nord/": {"fr": "/fr/croatie/dalmatie-du-nord/", "en": "/en/croatia/north-dalmatia/"}}
        connues = {"/en/croatia/comitat-de-sibenik-knin/": "z:HR/region:Comitat de Šibenik-Knin"}
        lignes, _ = i18n.anciennes_adresses(versions, d, set(versions["/fr/croatie/dalmatie-du-nord/"].values()), connues)
        self.assertEqual(lignes, ["/en/croatia/comitat-de-sibenik-knin/ /en/croatia/north-dalmatia/ 301"])


if __name__ == "__main__":
    unittest.main()
