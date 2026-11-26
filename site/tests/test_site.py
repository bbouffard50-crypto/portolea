"""python3 -m unittest discover -s site/tests

Vérifie les chemins d'URL, la carte de l'accueil, les pages assemblées et la fiche de Tyrrel Bay
(publicité et affiliation comprises). Tout tourne hors ligne :
les icônes et le trait de côte sont dans le dépôt.
"""
import base64
import gzip
import hashlib
import json
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent))
import build  # noqa: E402
import composants  # noqa: E402
import donnees  # noqa: E402
import fiche_auto  # noqa: E402
import attributs_mouillage  # noqa: E402
import page_accueil  # noqa: E402
import page_lieu  # noqa: E402
import page_zone  # noqa: E402
import services_port  # noqa: E402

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
PAGES_FIXES = {"/fr/", "/en/", "/fr/carte/", "/fr/recherche/", "/fr/antilles/", "/fr/antilles/mouillages/", "/fr/antilles/ports/", "/fr/carte/",
               "/fr/itineraires/", "/fr/itineraires/nouveau/", "/fr/compte/", "/fr/compte/connexion/", "/fr/compte/inscription/",
               "/fr/avertissement/", "/fr/credits/", "/fr/conditions/", "/fr/confidentialite/", "/fr/mentions-legales/",
               "/fr/preparer-sa-croisiere/", "/fr/questions-frequentes/", "/fr/proposer-un-lieu/",  # D060 : pages liées par l'accueil
               "/fr/qui-sommes-nous/", "/fr/contact/"}  # D039, liées par la navigation et le menu (D060)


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


# Pages de Portolea sur les réseaux (pied de page) : seuls liens sortants hors crédits ; pas une source citée (D036).
RESEAUX = ("https://www.linkedin.com/company/portolea/", "https://www.facebook.com/profile.php?id=61596853025036")


class Accueil(unittest.TestCase):
    def test_annuaire_couvre_tous_les_pays(self):
        couverts = {cle.split("/")[0] for _, _, cles in donnees.REGIONS for cle in cles} | donnees.HORS_ACCUEIL
        self.assertEqual({z["pays"] for z in D["zones"]} - couverts, set())

    def test_chiffres_viennent_des_donnees(self):
        """D060 : les chiffres du héros, chacun dans son élément (nombre gabarisé par i18n) ; la description ne promet plus le hors ligne."""
        t = donnees.totaux(D)
        hero = re.search(r'<section class="h-hero".*?</section>', PAGE, re.S).group(0)
        for texte in (f"<li>{t['mouillages']} mouillages</li>", f"<li>{t['ports']} ports et marinas</li>", f"<li>{t['pays']} pays et territoires</li>"):
            self.assertIn(texte, hero)
        self.assertIn(f"{t['pays']} pays et territoires, {t['iles']} îles.", PAGE)
        description = re.search(r'<meta name="description" content="([^"]+)"', PAGE).group(1)
        self.assertIn(f"{t['lieux']} mouillages, ports et repères", description)
        self.assertNotIn("hors ligne", description)
        self.assertNotIn("Données du", PAGE)  # CLAUDE.md §8 : la date des données n'est publique que sur la page Crédits

    def test_fichiers_versionnes_contre_le_cache(self):
        # Même version sur toutes les pages, tirée du contenu : une feuille en cache ne s'applique plus au nouveau HTML.
        versions = set(re.findall(r'/assets/(?:site\.css|recherche\.json|[a-z]+\.js)\?v=([0-9a-f]{8})"', PAGE + FICHE))
        self.assertEqual(len(versions), 1, versions)
        self.assertIn('href="/assets/site.css?v=', PAGE)
        self.assertIn('data-index="/assets/recherche.json?v=', PAGE)

    def test_heros(self):
        """D060 : un H1 visible, une seule pilule de recherche, trois photos de couverture créditées (la première prioritaire),
        deux entrées (explorer la carte, D060 lot B ; préparer un itinéraire) ; plus de carte, de panneau itinéraire, de mini-fiche
        ni de bouton Enregistrer sur l'accueil."""
        hero = re.search(r'<section class="h-hero".*?</section>', PAGE, re.S).group(0)
        self.assertEqual(len(re.findall(r'<input ', hero)), 1)
        self.assertEqual(hero.count('type="search"'), 1)
        self.assertIn('<button class="n-btn n-btn--primaire h-pilule__btn" type="submit">Chercher</button>', hero)
        self.assertRegex(hero, r'<h1 class="h-titre" id="titre">Guide nautique des Antilles&nbsp;: <span[^>]*>où mouiller ce soir&nbsp;\?</span></h1>')
        photos = re.findall(r'<img [^>]+>', hero)
        self.assertIn(len(photos), (1, 3))  # trois photos, ou une seule illustration à étiquettes (fondateur, 26/11)
        self.assertIn('fetchpriority="high"', photos[0])
        for img in photos:  # photos de couverture, ou illustrations d'etl/illustrations.py (largeurs selon la source)
            self.assertRegex(img, r'srcset="/assets/(?:photos|illustrations)/[\w-]+-480\.webp 480w, /assets/(?:photos|illustrations)/[\w-]+-960\.webp 960w')
        self.assertEqual(hero.count('class="l-photo__credit"'), len(photos))
        self.assertEqual(hero.count('h-mosaique__photo--grande'), 1)
        for texte in ('href="/fr/carte/"', 'href="/fr/itineraires/nouveau/"'):
            self.assertIn(texte, hero)
        for absent in ("btn-route", "h-panneau", "h-fiche", 'class="h-plan"', "data-fond", "h-outil", 'id="i-bookmark"', "Enregistrer"):
            self.assertNotIn(absent, PAGE)
        self.assertNotIn("/assets/carte.js", PAGE)  # la carte interactive a quitté l'accueil
        self.assertRegex(PAGE, r'<meta property="og:image" content="https://[^"]+/assets/(?:photos|illustrations)/[\w-]+-960\.webp">')
        self.assertRegex(PAGE, r'<link rel="preload" as="image" href="/assets/(?:photos|illustrations)/')

    def test_destinations_en_cartes_photo(self):
        """D060 : huit destinations en cartes-photo (nom, mouillages et ports, photo créditée hors du lien), puis l'index « Par région »
        qui lie chaque pays de l'annuaire."""
        section = re.search(r'<section class="h-section" id="destinations".*?</section>', PAGE, re.S).group(0)
        cartes = re.findall(r'<li class="h-carte">(.*?)</li>', section, re.S)
        self.assertEqual(len(cartes), len(donnees.DESTINATIONS_ACCUEIL))
        for carte, cle in zip(cartes, donnees.DESTINATIONS_ACCUEIL):
            self.assertIn(f'<a class="h-carte__lien" href="{D["chemins"][cle]}">', carte)
            self.assertIn('<img src="/assets/photos/', carte)
            self.assertLess(carte.index("</div></a>"), carte.index('class="l-photo__credit"'))  # le crédit, avec ses propres liens, hors du lien de la carte
            self.assertRegex(carte, r'<div class="h-carte__faits">(?:<span>\d+ (?:mouillages?|ports?)</span>){1,2}</div>')  # un nombre nul ne s'affiche pas
        index = re.search(r'<details class="h-index">(.*?)</details>', section, re.S).group(1)
        liens = set(re.findall(r'href="([^"]+)"', index))
        for region, _, cles in donnees.REGIONS:
            self.assertIn(f'<h3 class="t-etiquette h-index__titre">{region}</h3>', index)
            for cle in cles:
                self.assertIn(D["chemins"][cle], liens)
        self.assertNotIn("h-ile", section)  # plus de cartes d'îles sans photo sur l'accueil (elles restent sur les pages de groupement)

    def test_chaque_photo_de_l_accueil_est_creditee(self):
        images = re.findall(r'<img src="/assets/(?:photos|illustrations)/([\w-]+)-\d+\.webp"', PAGE)
        self.assertGreaterEqual(len(images), 10)
        self.assertEqual(len(images), len(set(images)))  # jamais deux fois la même image
        self.assertEqual(len(images), PAGE.count('class="l-photo__credit"'))
        for credit in re.findall(r'<p class="l-photo__credit">(.*?)</p>', PAGE):
            self.assertTrue(credit.startswith(("Photo ", "Illustration ")), credit)

    def test_hubs_a_partir_de_trois_lieux(self):
        iles = donnees.iles_phares(D)
        for h in donnees.autres_hubs(D, set()) + [t["hub"] for i in iles for t in i["types"] if t["hub"]]:
            self.assertGreaterEqual(h["n"], donnees.SEUIL_HUB)

    def test_liens_internes_connus(self):
        """Tout lien interne de l'accueil mène à une page construite (ou prévue : PAGES_FIXES) ; les crédits photo sortent vers Commons."""
        connus = PAGES_FIXES | set(D["chemins"].values()) | set(D["chemins_lieux"].values())
        connus |= {chemin + segment + "/" for chemin in D["chemins"].values() for segment, _, _ in donnees.TYPES.values()}
        connus |= {"/" + c[:-len("index.html")] for c in FICHIERS if c.endswith("index.html")}  # D043 : accueils des autres langues
        liens = re.findall(r'<a [^>]*href="([^"]+)"', PAGE)
        internes = [l.split("#")[0] for l in liens if not l.startswith(("#", "http"))]
        self.assertTrue(60 < len(internes) < 130, len(internes))
        self.assertEqual([l for l in internes if l not in connus], [])
        self.assertEqual([l for l in liens if l.startswith("http") and l not in RESEAUX
                          and not l.startswith(("https://commons.wikimedia.org/", "https://creativecommons.org/", "https://www.flickr.com/"))], [])
        for chemin in ("/fr/preparer-sa-croisiere/", "/fr/questions-frequentes/", "/fr/avertissement/", "/fr/credits/", "/fr/proposer-un-lieu/"):
            self.assertIn(chemin, internes)
            self.assertIn(chemin.strip("/") + "/index.html", FICHIERS)

    def test_balises_essentielles(self):
        self.assertEqual(len(re.findall(r"<h1[ >]", PAGE)), 1)
        self.assertLessEqual(len(page_accueil.TITRE), 60)
        description = re.search(r'<meta name="description" content="([^"]+)"', PAGE).group(1)
        self.assertLessEqual(len(description), 155)
        self.assertIn('<link rel="canonical" href="', PAGE)
        self.assertIn('<html lang="fr">', PAGE)
        self.assertNotIn("{{", PAGE)

    def test_donnees_structurees(self):
        """D060 : l'accueil porte l'organisation (logo, réseaux, fondateur), le site, la page et la liste des mieux notés ;
        les FAQPage vivent sur les pages où les questions sont visibles."""
        graphe = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', PAGE, re.S).group(1))["@graph"]
        self.assertEqual({n["@type"] for n in graphe}, {"Organization", "WebSite", "WebPage", "ItemList"})
        organisation = next(n for n in graphe if n["@type"] == "Organization")
        self.assertEqual(organisation["logo"]["url"], f"{build.SITE_URL}/assets/marque/apple-touch-icon.png")
        self.assertEqual(set(organisation["sameAs"]), set(RESEAUX))
        self.assertEqual(organisation["founder"]["@type"], "Person")
        liste = next(n for n in graphe if n["@type"] == "ItemList")
        self.assertEqual([x["position"] for x in liste["itemListElement"]], [1, 2, 3, 4, 5])
        for x in liste["itemListElement"]:
            self.assertIn(f'href="{x["url"][len(build.SITE_URL):]}"', PAGE)
        self.assertNotIn("data-faq-q", PAGE)
        for chemin, minimum in (("fr/questions-frequentes/index.html", 8), ("fr/preparer-sa-croisiere/index.html", 5)):
            page = FICHIERS[chemin]
            faq = next(n for n in graphe_de(page) if n["@type"] == "FAQPage")
            self.assertEqual(len(faq["mainEntity"]), page.count("data-faq-q"))
            self.assertGreaterEqual(len(faq["mainEntity"]), minimum)
            for q in faq["mainEntity"]:
                self.assertTrue(q["name"].endswith("?"), q["name"])
                self.assertGreater(len(q["acceptedAnswer"]["text"]), 40, q["name"])
            self.assertIn("BreadcrumbList", {n["@type"] for n in graphe_de(page)})
        self.assertIn("Bahamas : Déclaration Click2Clear", json.dumps(graphe_de(FICHIERS["fr/preparer-sa-croisiere/index.html"]), ensure_ascii=False))

    def test_exemple_mene_a_la_fiche(self):
        self.assertIn(f'<a class="n-btn h-sombre__btn" href="{URL_FICHE}">Voir la fiche de Tyrrel Bay</a>', PAGE)

    def test_mieux_notes_en_cartes(self):
        """D060 : les cinq premiers du bassin (D045) en cartes : rang, note seule dans son élément, photo ou planche de carte, lien."""
        section = re.search(r'<section class="h-section h-section--surface" id="mieux-notes".*?</section>', PAGE, re.S).group(0)
        cartes = re.findall(r'<li class="h-carte h-score">(.*?)</li>', section, re.S)
        self.assertEqual(len(cartes), 5)
        self.assertEqual([re.search(r'<span class="h-score__rang">(\d+)</span>', c).group(1) for c in cartes], ["1", "2", "3", "4", "5"])
        for carte in cartes:
            self.assertRegex(carte, r'<div class="h-score__note">\d,\d<small>/10</small></div>')
            self.assertTrue('<img src="/assets/photos/' in carte or '<svg class="h-planche"' in carte, carte[:200])
            self.assertRegex(carte, r'<a class="h-carte__lien" href="/fr/[^"]+/">')
        self.assertIn("Tout le classement des Antilles", section)
        self.assertNotIn("h-ile__top", PAGE)
        self.assertNotIn('<ol class="z-classement">', PAGE)

    def test_pages_dediees(self):
        """D060 : guide, questions fréquentes, avertissement et crédits construits, dans le plan du site et llms.txt ;
        les formalités des pages pays se lisent toujours, depuis le guide."""
        for nom, titre in (("preparer-sa-croisiere", "Préparer sa croisière aux Antilles"), ("questions-frequentes", "Questions fréquentes sur Portolea"),
                           ("avertissement", "Avertissement de navigation"), ("credits", "Crédits, sources et licences")):
            page = FICHIERS[f"fr/{nom}/index.html"]
            self.assertEqual(len(re.findall(r"<h1[ >]", page)), 1)
            self.assertIn(f'<h1 class="t-h1" id="titre">{titre}</h1>', page)
            self.assertIn(f"{build.SITE_URL}/fr/{nom}/", FICHIERS.get("sitemap-fr.xml", FICHIERS["sitemap.xml"]))
            self.assertIn(f"/fr/{nom}/", FICHIERS.get("fr/llms.txt", FICHIERS["llms.txt"]))  # D043 : la racine sert l'anglais
        guide = FICHIERS["fr/preparer-sa-croisiere/index.html"]
        for ancre in ("saison", "securite", "formalites", "redevances", "monnaies"):
            self.assertIn(f'id="{ancre}"', guide)
        self.assertEqual(len(page_zone.formalites()), 13)  # 11 lignes, dont deux à deux pays (Porto Rico et Îles Vierges, Saint-Martin et Sint Maarten)
        self.assertIn("Permis de croisière de 30 jours", FICHIERS["fr/bahamas/index.html"])
        self.assertIn(donnees.DATE_DONNEES, FICHIERS["fr/credits/index.html"])
        self.assertNotIn("Sans réseau au mouillage", PAGE)  # promesse retirée tant que le hors ligne n'existe pas

    def test_entete(self):
        """D039, D060 : quatre liens de navigation (icône seule de 900 à 1 279 px, libellé gardé), un menu <details> pour le téléphone."""
        entete = re.search(r'<header class="s-entete">(.*?)</header>', PAGE, re.S).group(1)
        nav = re.search(r'<nav class="s-entete__nav" aria-label="Portolea">(.*?)</nav>', entete, re.S).group(1)
        self.assertEqual(re.findall(r'href="([^"]+)"', nav), ["/fr/carte/", "/fr/itineraires/nouveau/", "/fr/preparer-sa-croisiere/", "/fr/qui-sommes-nous/"])
        self.assertEqual(re.findall(r'<span>([^<]+)</span></a>', nav), ["Cartes", "Créer mon itinéraire", "Préparer ma croisière", "Qui sommes-nous"])
        self.assertNotIn("aria-current", nav)  # l'accueil n'est dans aucune rubrique
        for chemin, lien in (("fr/carte/index.html", "/fr/carte/"), ("fr/antilles/index.html", "/fr/carte/"), ("fr/grenade/carriacou/tyrrel-bay/index.html", "/fr/carte/"),
                             ("fr/itineraires/nouveau/index.html", "/fr/itineraires/nouveau/"),
                             ("fr/preparer-sa-croisiere/index.html", "/fr/preparer-sa-croisiere/"), ("fr/qui-sommes-nous/index.html", "/fr/qui-sommes-nous/")):
            nav_page = re.search(r'<nav class="s-entete__nav" aria-label="Portolea">(.*?)</nav>', FICHIERS[chemin], re.S).group(1)
            self.assertEqual(re.findall(r'aria-current="page" href="([^"]+)"', nav_page), [lien], chemin)
        menu = re.search(r'<details class="s-menu">(.*?)</details>', entete, re.S).group(1)
        self.assertEqual(re.findall(r'href="([^"]+)"', menu), ["/fr/antilles/", "/fr/carte/", "/fr/itineraires/nouveau/", "/fr/preparer-sa-croisiere/",
                                                               "/fr/qui-sommes-nous/", "/fr/contact/", "/fr/compte/inscription/"])
        liens = [h for h in re.findall(r'href="([^"]+)"', entete.split("<nav")[0]) if h != "/en/"]  # D043 : lien EN dès que l'accueil anglais est publié
        self.assertEqual(liens, ["/fr/"])
        self.assertIn('href="/fr/compte/connexion/">Se connecter</a>', entete)
        self.assertIn('<a class="n-btn n-btn--discret" href="/fr/compte/" data-membre hidden>Mon espace</a>', entete)  # traduit avec la page
        self.assertIn('<a class="n-btn n-btn--discret" href="/fr/compte/" data-membre hidden>Mon espace</a>', entete)  # traduit avec la page
        pied = re.search(r'<footer class="s-pied">(.*?)</footer>', PAGE, re.S).group(1)
        for chemin in ("/fr/carte/", "/fr/preparer-sa-croisiere/", "/fr/questions-frequentes/", "/fr/contact/", "/fr/avertissement/", "/fr/credits/"):
            self.assertIn(f'href="{chemin}"', pied)

    def test_aucune_ressource_externe(self):
        """Rien ne se charge ailleurs que sur le site (scripts, feuilles, images) ; seuls des liens sortent (crédits photo, réseaux)."""
        externes = re.findall(r'(?:src|<link[^>]*href)="(https?://[^"]+)"', PAGE)
        self.assertEqual([u for u in externes if not u.startswith(build.SITE_URL) and u not in RESEAUX], [])

    def test_polices_hebergees(self):
        """Polices servies par le site et préchargées ; un repli métrique attend chacune ; les aperçus les intègrent (D023)."""
        copies = build.binaires()
        prechargees = re.findall(r'<link rel="preload" href="(/assets/polices/[^"]+)" as="font" type="font/woff2" crossorigin>', PAGE)
        self.assertEqual(len(prechargees), 2)
        declarees = re.findall(r'url\("(/assets/polices/[^"]+)"\)', FICHIERS["assets/site.css"])
        self.assertEqual(len(declarees), 3)
        for chemin in prechargees + declarees:
            self.assertIn(chemin[1:], copies)
        for famille in ("Commissioner", "Source Sans 3"):
            self.assertIn(f'font-family: "{famille} repli"', FICHIERS["assets/site.css"])
            self.assertIn(f'"{famille}", "{famille} repli"', FICHIERS["assets/site.css"])
        self.assertIn("size-adjust: ", FICHIERS["assets/site.css"])
        self.assertNotIn("/assets/polices/", LOCAL)
        self.assertEqual(LOCAL.count("data:font/woff2;base64,"), 3)

    def test_poids(self):
        # La fiche porte les repères de sa carte, icônes comprises : une fois compressée, elle reste légère.
        for chemin, maximum in (("fr/index.html", 80),
                                ("fr/grenade/carriacou/tyrrel-bay/index.html", 129),  # en-tête complet (D063) et liens du pied (D060) : 126,6 Ko
                                ("assets/site.css", 96),  # D060 : accueil en cartes-photo et pages guide ; D063 : en-tête : 94,6 Ko
                                ("assets/accueil.js", 4),  # D060 : plus que la recherche
                                ("assets/site.js", 5),
                                ("assets/lieu.js", 16),  # + lecteur vidéo en fenêtre ≈ 0,9 Ko
                                ("assets/carte.js", 6), ("assets/zone.js", 6)):
            self.assertLess(len(FICHIERS[chemin].encode("utf-8")) / 1024, maximum, chemin)
        self.assertLess(len(gzip.compress(FICHE.encode("utf-8"))) / 1024, 30)
        self.assertLess(len(gzip.compress(PAGE.encode("utf-8"))) / 1024, 20)  # D060 : accueil court, sans carte ni guide


def graphe(page):
    return json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', page, re.S).group(1))["@graph"]


graphe_de = graphe


def section(page, ident):
    """Le texte de la <section> dont le titre porte l'identifiant `ident`."""
    return re.search(rf'<section [^>]*aria-labelledby="{ident}".*?</section>', page, re.S).group(0)


class Fiche(unittest.TestCase):
    def test_balises_essentielles(self):
        self.assertEqual(len(re.findall(r"<h1[ >]", FICHE)), 1)
        self.assertLessEqual(len(CONTENU["titre_page"]), 60)
        self.assertLessEqual(len(CONTENU["description"]), 155)
        self.assertIn(f'<link rel="canonical" href="{build.SITE_URL}{URL_FICHE}">', FICHE)
        self.assertNotIn("Vérifié le", FICHE)  # la date de vérification reste dans les données structurées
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
        connus |= {"/" + c[:-len("index.html")] for c in FICHIERS if c.endswith("index.html")}  # D043 : la même page dans les autres langues
        liens = [l.split("?")[0] for l in re.findall(r'<a [^>]*href="([^"]+)"', FICHE)]
        self.assertEqual([l for l in liens if not l.startswith(("#", "tel:", "geo:", "https://")) and l not in connus], [])
        # Liens sortants : crédits des photos, licences et vidéos, rien d'autre.
        sortants = ("https://www.flickr.com/photos/", "https://commons.wikimedia.org/wiki/File:",
                    "https://creativecommons.org/licenses/", "https://www.youtube.com/")
        self.assertEqual([l for l in liens if l.startswith("https://") and not l.startswith(sortants)], [])

    def test_ordre_des_sections(self):
        """Mouillage (D022, D037, maquette du fondateur) : la colonne (en bref, météo), puis le titre, les photos et vidéos, le
        mouillage, la carte, les services, à terre, à voir, l'accès, l'avertissement, l'affiliation, les avis, les questions, les voisins."""
        ordre = ["t-bref", "t-meteo", "t-titre", "l-galerie", "t-videos", "t-mouillage", "t-carte", "t-services", "t-terre",
                 "t-voir", "t-acces", "Informations indicatives", "t-affil", "t-avis", "t-questions", "t-proximite"]
        positions = [FICHE.index(x) for x in ordre]
        self.assertEqual(positions, sorted(positions))

    def test_deux_colonnes(self):
        """Mouillage (D031, maquette du fondateur) : genre, nom et zone ouvrent la colonne principale, le texte suit sans intertitre
        visible ; la colonne latérale s'ouvre sur Enregistrer et Partager (D037 : plus d'itinéraire) ; ni onglets ni « Position
        vérifiée » ; la position passe avec la carte, sans titre visible ni chapeau (D037)."""
        cote = re.search(r'<div class="l-cote">(.*?)<div class="l-principal">', FICHE, re.S).group(1)
        bref = re.search(r'<section class="l-bref l-bref--mouillage".*?</section>', cote, re.S).group(0)
        self.assertTrue(re.match(r'<section [^>]*><h2 class="u-masque" id="t-bref">En bref</h2><div class="n-rang l-bref__actions">', bref))
        for attendu in ('class="l-pictos', "Enregistrer", "data-partager"):
            self.assertIn(attendu, bref)
        self.assertNotIn("/fr/itineraires/nouveau/", bref)
        self.assertNotIn("<h1", bref)
        self.assertEqual(FICHE.count("<h1"), 1)
        for absent in ("Position vérifiée", "l-sommaire", 'class="n-filtre" href="#', "l-bref__resume"):
            self.assertNotIn(absent, FICHE)
        principal = FICHE[FICHE.index('<div class="l-principal">'):]
        self.assertTrue(principal.lstrip().startswith('<div class="l-principal">\n    <header class="l-titre"><p class="t-etiquette l-bref__sur">'
                                                      'Mouillage · Port d’entrée</p><h1 class="t-h1" id="t-titre">Tyrrel Bay</h1>'), principal[:200])
        self.assertIn('<h2 class="t-h2 u-masque" id="t-mouillage">Le mouillage</h2>', principal)
        self.assertIn('<div class="l-fin"><section class="s-affil"', principal)  # après les vidéos sur téléphone
        carte = section(FICHE, "t-carte")
        self.assertIn('<h2 class="t-h2 u-masque" id="t-carte">Carte</h2><p class="l-coord">', carte)
        self.assertIn("12°27,49′ N", carte)
        self.assertIn('href="geo:12.45817,-61.48728"', carte)
        port = FICHIERS["fr/saint-vincent-et-les-grenadines/bequia/port-elizabeth-admiralty-bay-mouillage-principal/index.html"]
        self.assertIn('id="t-bref"', port)

    def test_recherche_dans_l_en_tete(self):
        """D031 : hors accueil, l'en-tête porte un champ pour chercher un autre lieu (recherche.js, partagée avec l'accueil)."""
        self.assertIn("data-recherche-entete", FICHE)
        self.assertIn('id="q-entete"', FICHE)
        self.assertIn('<symbol id="i-anchor"', FICHE)
        self.assertIn("data-recherche-entete", PAGE)  # D060 : sur l'accueil aussi, montré par accueil.js une fois le héros passé
        self.assertIn("s-entete--recherche", FICHIERS["assets/accueil.js"])
        self.assertLess(FICHE.index("/assets/site.js?"), FICHE.index("/assets/recherche.js?"))
        self.assertLess(PAGE.index("/assets/recherche.js?"), PAGE.index("/assets/accueil.js?"))
        self.assertIn("window.nootic.recherche", FICHIERS["assets/recherche.js"])
        self.assertIn("R.relier(formulaire, q)", FICHIERS["assets/accueil.js"])

    def test_aucune_source_citee(self):
        """D036 : aucune page ne nomme une source (site, guide, avis), hors crédits exigés par les licences : fond de carte
        © OpenStreetMap (légende de la carte, pied de page) et crédits photo ; les titres de vidéos restent ceux de leur auteur."""
        import referentiel
        motif = re.compile(referentiel.SOURCES_CITEES + r"|d[’']après les guides|selon (?:un|des|les) (?:avis|témoignages?|guides?)"
                           r"|Passage «", re.I)
        fautes = []
        for chemin, texte in FICHIERS.items():
            if not chemin.endswith(".html") or chemin.startswith("apercu/") or re.match(r"\w\w/credits/", chemin):  # D043 : crédits traduits
                continue
            t = re.sub(r"<script.*?</script>|<head>.*?</head>|<figcaption class=\"l-carte__legende\">.*?</figcaption>"
                       r"|<div class=\"s-pied__bas\">.*?</div>|<section [^>]*id=\"videos\".*?</section>|data-titre=\"[^\"]*\"", "", texte, flags=re.S)
            fautes += [(chemin, m.group(0)) for m in motif.finditer(t)]  # « Doyle » seul est la voilerie : seul le guide est visé
        self.assertEqual(fautes[:10], [])

    def test_aucun_texte_de_guide_publie_tel_quel(self):
        """D036 : sur toute fiche, aucune colonne de passage ni texte de secteur n'est le texte du guide mot pour mot."""
        import textes_uniques
        d = donnees.charger()
        copies = []
        for lieu in fiche_auto.escales(d, set()):
            p = fiche_auto.passages().get(lieu["ext_key"])
            chemin = d["chemins_lieux"].get(lieu["ext_key"], "").strip("/") + "/index.html"
            if not p or chemin not in FICHIERS:
                continue
            for _, texte in p["colonnes"]:
                phrase = max(re.split(r"(?<=[.;])\s+", attributs_mouillage.nettoyer(texte)), key=len)
                if len(phrase) > 60 and phrase in FICHIERS[chemin] and textes_uniques.unique(texte) != texte:
                    copies.append((chemin, phrase[:60]))
        self.assertEqual(copies[:5], [])

    def test_nootik_score(self):
        """Nootik score (D029, D031) : note globale sur 10, libellé, confiance, puis chaque critère connu avec sa valeur en clair et
        ses étoiles de mer (pas de chiffre par critère), les inconnus en une ligne ; en tête de « En bref », après les boutons."""
        score = re.search(r'<div class="l-score".*?</div>(?:<ul class="l-crits">.*?</ul></li></ul>)?(<p class="l-score__manque">.*?</p>)?'
                          r'(<p class="l-score__usages">.*?</p>)?</div>', FICHE, re.S).group(0)  # Tyrrel Bay
        self.assertIn('<p class="l-score__titre">Nootik score</p>', score)
        self.assertRegex(score, r'<span class="l-score__note">\d,\d<small>/10</small></span><span class="l-score__libelle">')
        self.assertRegex(score, r"critères sur 1[56]</span>")
        self.assertNotIn("l-note", score)
        self.assertNotIn("l-crit__note", score)
        self.assertIn('<span class="l-crit__nom">Tenue</span><span class="l-crit__valeur">Excellente</span>'
                      '<span class="n-etoiles" role="img" aria-label="4,5 étoiles de mer sur 5"><span style="--n:90%"></span></span>', score)
        self.assertIn('<p class="l-crit__groupe">Sécurité</p>', score)
        self.assertRegex(score, r'<p class="l-score__manque">Non renseigné&nbsp;: [^<]*fonds marins[^<]*\. <a href="/fr/compte/connexion/">Compléter</a></p>')
        self.assertRegex(score, r'<details class="l-score__detail"><summary><svg [^>]*>.*?</svg>Détail des \d+ critères</summary>'
                                r'<ul class="l-crits">')  # D056 : le détail replié, le manque avec lui
        self.assertLess(score.index("<details"), score.index("l-score__manque"))
        self.assertLess(FICHE.index('class="l-score"'), FICHE.index('class="l-pictos'))
        # D037 : le bouton d'avis ferme le bloc du score
        self.assertRegex(FICHE.split('class="l-pictos')[0], r'<a class="n-btn n-btn--secondaire l-score__avis" href="/fr/compte/connexion/">'
                                                           r'<svg [^>]*>.*?</svg>Donnez votre avis</a></div><ul $')
        schoelcher = FICHIERS["fr/martinique/baie-de-fort-de-france/schlcher-case-navire-fond-lahaye/index.html"]
        self.assertIn("Note estimée · " if "l-score__note" in schoelcher else "Trop peu d’informations", schoelcher)  # D056
        self.assertNotIn("l-score", FICHE.split('class="l-pictos')[1])  # une seule fois
        self.assertNotIn('class="l-score"', PAGE)  # pas sur l'accueil
        self.assertIn(".n-etoiles {", FICHIERS["assets/site.css"])

    def test_score_replie_et_sans_note(self):
        """D056 : avec une note, la vigilance (sécurité sous 4/10) et les usages restent visibles, le détail se replie ;
        sans note, ni « Note estimée » ni accordéon : le nombre de critères à renseigner et l'avis en bouton principal."""
        marin = {"fond": "vase", "abri_de": "N;NE;E;SE;S;NO", "roulis": "souvent", "approche": "jour", "surete": "vigilance",
                 "calme": "anime_jour", "affluence": "plein", "paysage": "agreable", "prix_montant": "0"}
        score = page_lieu.bloc_score(marin)
        vigilance = re.search(r'<ul class="l-score__vigilance".*?</ul>', score).group(0)
        self.assertIn("<strong>Houle et roulis</strong>&nbsp;: souvent rouleur", vigilance)
        self.assertNotIn("Approche", vigilance)  # facile de jour : pas sous 4/10
        self.assertLess(score.index("l-score__vigilance"), score.index("<details"))
        self.assertIn("n-btn--secondaire l-score__avis", score)
        sans = page_lieu.bloc_score({"roulis": "calme", "paysage": "tres_beau"})
        self.assertIn('<span class="l-score__libelle">Pas encore de note</span>', sans)
        self.assertIn("Trop peu d’informations pour noter ce mouillage (2 critères sur ", sans)
        for absent in ("Note estimée", "<details", "l-score__vigilance", "l-score__note"):
            self.assertNotIn(absent, sans)
        self.assertIn('<ul class="l-crits">', sans)  # les critères connus, dépliés
        self.assertRegex(sans, r'<p class="l-score__manque">\d+ critères à renseigner\. <a href="/fr/compte/connexion/">Compléter</a></p>')
        self.assertIn("n-btn--primaire l-score__avis", sans)

    def test_pictos_connus_seulement(self):
        """Les critères non renseignés ne font pas de pictos : une ligne les nomme, à compléter (D022)."""
        chastanet = FICHIERS["fr/sainte-lucie/anse-chastanet/index.html"]  # Schœlcher complété par l'agent (25/11/2026)
        pictos = re.search(r'<ul class="l-pictos".*?</ul>', chastanet, re.S).group(0)
        self.assertEqual(pictos.count("<li"), 3)  # D029 : des faits seulement (amarrage, fond, bateaux, capacité, prix) ; marée négligeable, pas de « Bateaux »
        self.assertNotIn("Non renseigné", pictos)
        self.assertNotIn("Marée", pictos)  # marée ou courant négligeable : pas affiché (fondateur, 25/11)
        self.assertIn('<p class="l-pictos__manque">Non renseigné&nbsp;: bateaux, capacité. '
                      '<a href="/fr/compte/connexion/">Compléter</a></p>', chastanet)
        self.assertNotIn("l-pictos--long", chastanet)
        pictos = re.search(r'<ul class="l-pictos.*?</ul>', FICHE, re.S).group(0)  # Tyrrel Bay : critères du bloc « criteres » (D024)
        self.assertIn('<span class="l-picto__valeur">Ancre · Bouée · Quai</span>', pictos)
        self.assertNotIn("Non renseigné", pictos)  # bateaux et capacité proposés par l'agent (D033)
        self.assertNotIn("à confirmer", pictos)  # D036 : propositions relues par le fondateur
        anse = FICHIERS["fr/martinique/baie-de-fort-de-france/anse-a-l-ane/index.html"]
        pictos = re.search(r'<ul class="l-pictos.*?</ul>', anse, re.S).group(0)
        self.assertGreaterEqual(pictos.count("<li"), 2)  # D029 : cinq faits au plus ; la liste se replie au-delà de quatre
        if pictos.count("<li") > 4:
            self.assertIn(f'data-pictos>Les {pictos.count("<li")} critères</button>', anse)
        else:
            self.assertNotIn("l-pictos--long", pictos)

    def test_secteur_replie_et_avis(self):
        schoelcher = FICHIERS["fr/martinique/baie-de-fort-de-france/schlcher-case-navire-fond-lahaye/index.html"]
        secteur = re.search(r'<details class="l-secteur">.*?</details>', schoelcher, re.S).group(0)
        self.assertIn('<span class="l-secteur__titre">Secteur Baie de Fort-de-France</span>', secteur)  # zone recalée par le fondateur (D026)
        self.assertIn("Mouillages et secteurs, du nord Caraïbe au sud", secteur)
        self.assertIn('<p class="l-avis">', schoelcher)

    def test_gabarit_unique_des_mouillages(self):
        """D024 : fiche rédigée ou automatique, même structure. Rose d'abri, six rubriques fixes, Services / À terre / À voir
        toujours là (« Non renseigné » sinon), cinq questions communes ; la fiche rédigée remplace par thème et ajoute les siennes."""
        schoelcher = FICHIERS["fr/martinique/baie-de-fort-de-france/schlcher-case-navire-fond-lahaye/index.html"]
        for page in (FICHE, schoelcher):  # relecture du 23/11 : rose et rubriques à droite, le centre garde le texte
            bref = section(page, "t-bref")
            self.assertIn('<div class="n-rose">', bref)
            self.assertEqual(re.findall(r"<dt>([^<]+)</dt>", bref)[:3], list(page_lieu.RUBRIQUES_BREF[:3]))  # Douane, Cyclones : si connus
            self.assertNotIn('<div class="n-rose">', section(page, "t-mouillage"))
            self.assertNotIn("<dt>Type de fond</dt>", section(page, "t-mouillage"))
            for ident in ("t-services", "t-terre", "t-voir"):
                self.assertIsNotNone(section(page, ident), ident)
            questions = re.findall(r"<summary data-faq-q>(.*?)&nbsp;\?", section(page, "t-questions"))
            self.assertEqual([q.split(" ")[0] for q in questions[:5]], ["Où", "Tyrrel" if page is FICHE else "Schœlcher", "Quel", "Combien", "Quelles"])
        self.assertIn('<p class="l-source">À confirmer sur place.</p>', section(schoelcher, "t-services"))  # faits web, sans source (D036)
        self.assertIn('<p class="l-source">À confirmer sur place.</p>', section(schoelcher, "t-voir"))
        rupert = FICHIERS["fr/dominique/prince-rupert-bay/index.html"]  # pays sans collecte web : rubrique vide
        self.assertIn('<p class="l-vide">Non renseigné. ', section(rupert, "t-voir"))
        self.assertIn('<dd class="n-attributs__vide">Non renseigné</dd>', schoelcher)
        self.assertIn("<strong>Abri non renseigné</strong>", schoelcher)
        self.assertNotIn('class="l-vide"', FICHE)
        tyrrel = section(FICHE, "t-mouillage")
        self.assertIn("<dt>Tenue</dt>", tyrrel)  # attributs propres à la fiche rédigée, au centre
        self.assertIn("<dt>VHF</dt>", tyrrel)
        self.assertNotIn("<dt>Fond</dt>", tyrrel)  # déjà dans le picto « Type de fond »
        self.assertIn("<strong>Relativement abritée des alizés</strong>", section(FICHE, "t-bref"))  # rose de la fiche rédigée, à droite
        carbet = FICHIERS["fr/martinique/nord-caraibe/le-carbet-grande-anse-et-le-coin/index.html"]
        self.assertIn("<dt>Réglementation</dt><dd>Zone réglementée : ", carbet)  # D025 ; phrase du guide réécrite (D036)
        self.assertIn("<dt>Accès</dt>", carbet)
        self.assertIn("<dt>Plage et annexe</dt><dd>Petite plage", carbet)  # D029 : « plage accessible » des guides → Petite plage
        self.assertIn("<h3 class=\"t-h3\">Activités</h3>", section(carbet, "t-voir"))
        choc = FICHIERS["fr/sainte-lucie/choc-bay/index.html"]  # Dublanc complété par l'agent (25/11/2026)
        self.assertIn("<dt>Activités</dt><dd class=\"n-attributs__vide\">Non renseigné</dd>", section(choc, "t-voir"))
        for page in (carbet, schoelcher, rupert, FICHE):
            self.assertNotIn("Position approximative", page)
            self.assertNotIn("Vérifié le", page)
        self.assertNotIn("(Préfecture, secteurs du projet", carbet)  # références des guides : provenance interne
        self.assertIn("Rade au fond de sable, où l’on mouille", section(carbet, "t-mouillage"))  # D029 : le texte entier, à gauche seulement
        self.assertIn("Un restaurateur fournirait eau et glace", section(carbet, "t-mouillage"))  # la suite du texte, elle, reste
        self.assertEqual(page_lieu.sans_intro("A b. C d ; E f.", "A b. C d"), "E f.")
        self.assertEqual(page_lieu.sans_intro("Bequia : ancre. Fond.", "Bequia\u202f: ancre."), "Fond.")  # intro typographiée
        bequia = FICHIERS["fr/saint-vincent-et-les-grenadines/bequia/port-elizabeth-admiralty-bay-mouillage-principal/index.html"]
        self.assertRegex(section(bequia, "t-mouillage"), r'<div class="l-guide"><p>[^<]{80,}')  # D029 : texte entier à gauche
        self.assertNotIn("l-bref__resume", bequia)  # et rien à droite
        self.assertEqual(page_lieu.sans_references("Ancre ([Préf](https://x), [Ti](https://y)). Eau (puits)."), "Ancre. Eau (puits).")
        self.assertEqual(section(FICHE, "t-bref").count("n-rose__secteur--abrite"), 3)
        faq = section(FICHE, "t-questions")
        self.assertIn("Combien coûte une nuit à Tyrrel Bay", faq)
        self.assertNotIn("demandez au gestionnaire", faq)  # la réponse rédigée (theme prix) remplace la commune
        self.assertIn("permis de croisière de la Grenade", faq)
        self.assertIn("Où faire la clearance à Carriacou", faq)
        self.assertEqual(faq.count("data-faq-q"), 8)

    def test_meteo_croisee_avec_l_abri(self):
        meteo = re.search(r'<section class="l-meteo"[^>]*>', FICHE).group(0)
        self.assertIn(' data-abri="NE;E;SE"', meteo)  # secteurs abrités de la fiche rédigée
        self.assertIn("data-meteo-abri", FICHE)
        self.assertIn("'secteur abrité'", FICHIERS["assets/meteo.js"])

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


PHOTOS = CONTENU["photos"] + [x["photo"] for x in CONTENU["a_voir"] if x.get("photo")]


class Photos(unittest.TestCase):
    def test_galerie_sous_le_titre(self):
        """Mouillage (D037) : photos et vidéos sous le titre, un seul bouton pour en ajouter ; plus de bouton photo en bas."""
        galerie = re.search(r'<figure class="l-galerie">.*?</figure>', FICHE, re.S).group(0)
        media = re.search(r'</header>\s*<section class="l-media".*?</div></section>', FICHE, re.S).group(0)
        self.assertIn(galerie, media)
        self.assertIn('id="t-videos"', media)
        self.assertIn("Ajouter une photo ou une vidéo</a>", media)
        self.assertNotIn("Ajouter une photo</a>", FICHE)
        self.assertNotIn("Donner le premier avis", FICHE)  # l'avis se donne depuis le Nootik score
        self.assertIn("Donner le premier avis</a>", FICHIERS["fr/sint-maarten/port-de-plaisance/index.html"])  # les ports le gardent
        self.assertNotIn("l-galerie", re.search(r'<div class="l-cote">.*?<div class="l-principal">', FICHE, re.S).group(0))
        images = re.findall(r"<img [^>]*>", galerie)
        self.assertEqual(len(images), len(CONTENU["photos"]))
        for i, img in enumerate(images):
            self.assertRegex(img, r'alt="[^"]{20,}"')
            self.assertRegex(img, r'width="\d+" height="\d+"')  # place réservée : la page ne bouge pas
            self.assertIn('srcset="/assets/photos/', img)
            self.assertIn('fetchpriority="high"' if i == 0 else 'loading="lazy"', img)

    def test_chaque_photo_est_creditee_sous_licence_libre(self):
        for p in PHOTOS:
            self.assertRegex(p["licence"], r"^(CC0 1\.0|domaine public|CC BY(-SA)? \d\.\d)$")  # D009
            self.assertIn(f'<a href="{p["page"]}">{composants.e(p["auteur"])}</a>', FICHE)
            self.assertIn(f'<a href="{p["licence_url"]}" rel="license">{p["licence"]}</a>', FICHE)

    def test_photos_preparees_et_copiees(self):
        copies = build.binaires()
        for p in PHOTOS:
            for largeur in (480, 960):
                self.assertIn(f'assets/photos/{p["id"]}-{largeur}.webp', copies)

    def test_partage_et_donnees_structurees(self):
        image = f'{build.SITE_URL}/assets/photos/{CONTENU["photos"][0]["id"]}-960.webp'
        self.assertIn(f'<meta property="og:image" content="{image}">', FICHE)
        self.assertEqual(graphe(FICHE)[3]["image"][0], image)

    def test_a_voir_photo_sinon_carte(self):
        voir = re.search(r'<ul class="l-voir">.*?</ul>', section(FICHE, "t-voir"), re.S).group(0)
        items = {re.search(r'<h3 class="l-voir__nom">(?:<a [^>]*>)?([^<]+)', li).group(1): li
                 for li in re.findall(r"<li>.*?</li>", voir, re.S)}
        self.assertIn("<img ", items["Sandy Island"])
        self.assertIn("<img ", items["Hillsborough"])
        self.assertIn('class="n-carte__terre"', items["Windward"])

    def test_sans_photo_la_carte_reste_dans_sa_section(self):
        with mock.patch.object(page_lieu, "index_photos", return_value={}):
            page = page_lieu.construire(D, "tyrrel-bay")["contenu"]
        self.assertNotIn("l-galerie", page)
        self.assertIn('<figure class="l-carte"', section(page, "t-carte"))
        self.assertNotIn("og:image", page)

    def test_apercu_integre_les_photos(self):
        self.assertIn('src="data:image/webp;base64,', FICHE_LOCAL)
        self.assertNotIn("srcset=", FICHE_LOCAL)


class Videos(unittest.TestCase):
    def test_vignette_et_lien_vers_youtube(self):
        videos = section(FICHE, "t-videos")
        for v in CONTENU["videos"]:
            self.assertIn(f'data-video="{v["id"]}"', videos)
            self.assertIn(f'src="https://i.ytimg.com/vi/{v["id"]}/hqdefault.jpg"', videos)
        self.assertEqual(videos.count('loading="lazy"'), len(CONTENU["videos"]))
        self.assertIn('href="https://www.youtube.com/shorts/hgEGvYiluWk"', videos)
        self.assertIn("16:54", videos)
        self.assertIn("14 juillet 2026", videos)

    def test_aucun_lecteur_avant_le_clic(self):
        self.assertNotIn("<iframe", FICHE)
        self.assertNotIn("youtube-nocookie", FICHE)
        self.assertIn("https://www.youtube-nocookie.com/embed/", FICHIERS["assets/lieu.js"])

    def test_titre_etranger_signale(self):
        self.assertIn('<h3 class="l-video__titre" lang="en">Anchorage tour Tyrrel Bay in Carriacou!</h3>', FICHE)
        self.assertIn('<h3 class="l-video__titre">0109 Carriacou visite de Tyrrel Bay</h3>', FICHE)


def reperes(page):
    return re.search(r'<template class="l-carte__reperes">(.*?)</template>', page, re.S).group(1)


class CarteInteractive(unittest.TestCase):
    def test_douane_commerces_et_visites(self):
        gabarit = reperes(FICHE)
        self.assertIn('data-c="formalites" data-zoom="11" data-lat="12.45266" data-lon="-61.48742">'
                      '<button class="n-marqueur n-marqueur--petit n-marqueur--regle" type="button" '
                      'aria-label="Douane et immigration">', gabarit)
        categories = set(re.findall(r'data-c="([a-z_]+)"', gabarit))
        self.assertEqual(categories, {"lieu", "formalites", "services", "commerces", "restaurants", "plongee", "a_voir",
                                      "mouillages"})
        self.assertIn('aria-label="Dive Carriacou"', gabarit)  # nom corrigé par la fiche
        self.assertNotIn("Cariiacou", gabarit)

    def test_filtres(self):
        filtres = re.search(r'<div class="n-filtres l-carte__filtres".*?</div>', FICHE, re.S).group(0)
        self.assertEqual(re.findall(r'data-filtre="([a-z_]+)"', filtres),
                         ["formalites", "services", "commerces", "restaurants", "plongee", "a_voir", "mouillages"])
        self.assertIn('aria-pressed="false" data-filtre="restaurants"', filtres)  # nombreux : à la demande

    def test_cadre_dans_le_fond(self):
        cadre = [float(v) for v in re.search(r'data-cadre="([^"]+)"', FICHE).group(1).split(",")]
        limites = [float(v) for v in re.search(r'data-limites="([^"]+)"', FICHE).group(1).split(",")]
        self.assertTrue(limites[0] < cadre[0] <= TYRREL["lon"] <= cadre[2] < limites[2])
        self.assertTrue(limites[1] < cadre[1] <= TYRREL["lat"] <= cadre[3] < limites[3])

    def test_fond_et_polices_servis_par_le_site(self):
        self.assertIn('data-fond="/assets/carte/carriacou.pmtiles" data-polices="/assets/carte/polices/"', FICHE)
        copies = build.binaires()
        self.assertIn("assets/carte/carriacou.pmtiles", copies)
        for police in page_lieu.POLICES_APERCU:
            self.assertIn(f"assets/carte/polices/{police}/0-255.pbf", copies)

    def test_zone_ou_secteur_approximatif(self):
        """D026 : un simple repère (bourg, pointe) porte un cercle pointillé de 250 m ; une zone tracée, un polygone ; Tyrrel Bay, rien."""
        carbet = FICHIERS["fr/martinique/nord-caraibe/le-carbet-grande-anse-et-le-coin/index.html"]  # repère : le bourg
        forme = json.loads(re.search(r'<script type="application/json" class="l-carte__zone">(.*?)</script>', carbet).group(1))
        self.assertEqual((forme["properties"]["genre"], len(forme["geometry"]["coordinates"][0])), ("approx", 37))
        self.assertIn('<path class="c-zone c-zone--approx" d="M', carbet)
        self.assertIn("secteur de mouillage non délimité, pas un point d’approche", carbet)
        self.assertIn("Ce point est un repère à proximité, pas le mouillage lui-même", section(carbet, "t-questions"))
        self.assertNotIn("l-carte__zone", FICHE)
        self.assertIn("Repère WGS 84, pas un point d’approche", FICHE)
        lieu = {**TYRREL, "zone": [[[-61.49, 12.45], [-61.48, 12.45], [-61.48, 12.46]], [[-61.47, 12.45], [-61.46, 12.45], [-61.46, 12.46]]],
                "nature_repere": "mouillage", "reperes": [{"nom": "Ponton d’annexe", "genre": "ponton", "lon": -61.485, "lat": 12.455},
                                                          {"nom": "Épave", "genre": "epave", "lon": -61.475, "lat": 12.452}]}
        # deux polygones (de part et d'autre d'un îlet) et deux repères du fondateur, un ponton et une épave
        svg, _ = page_lieu.carte(D, lieu, CONTENU, [])
        self.assertEqual(svg.count('<rect class="c-ponton"'), 2)
        trace = re.search(r'<path class="c-zone c-zone--zone" d="(M[^"]*)"', svg).group(1)
        self.assertEqual(trace.count(" Z"), 2)
        self.assertIn('<rect class="c-ponton"', svg)
        self.assertIn("Centre de la zone de mouillage tracée", page_lieu.geometrie.note_position(lieu))
        # Ponton d'annexe posé par le fondateur (bourg des Trois-Îlets) : repère toujours visible sur la carte interactive
        trois_ilets = FICHIERS["fr/martinique/baie-de-fort-de-france/bourg-des-trois-ilets/index.html"]
        self.assertIn('<div class="l-repere" data-c="ponton" data-lat="14.54053" data-lon="-61.03585">', trois_ilets)
        self.assertIn("Ponton d’annexe", trois_ilets)

    def test_carte_fixe_sans_javascript(self):
        self.assertIn('<div class="l-carte__fixe" role="img" aria-label="Carte de Tyrrel Bay', FICHE)

    def test_apercu_autonome(self):
        self.assertIn('data-fond="#fond-carriacou" data-polices="#polices-carte"', FICHE_LOCAL)
        archive = re.search(r'<script type="text/plain" id="fond-carriacou">([^<]+)</script>', FICHE_LOCAL).group(1)
        self.assertTrue(base64.b64decode(archive).startswith(b"PMTiles"))
        polices = json.loads(re.search(r'<script type="application/json" id="polices-carte">([^<]+)</script>', FICHE_LOCAL).group(1))
        self.assertEqual(sorted(polices), sorted(f"{p}/0-255" for p in page_lieu.POLICES_APERCU))

    def test_bibliotheques_figees_et_verifiees(self):
        """D010, D060 lot B : versions et empreintes figées dans carte.js ; les fichiers sont hébergés par le site (etl/vendor.py,
        copiés dans /assets/vendor/) et correspondent à ces empreintes."""
        script = FICHIERS["assets/carte.js"]  # partagé par la carte des Antilles, les pages de zone et les fiches
        for version in ("maplibre-gl@5.24.0", "pmtiles@4.5.0", "@protomaps/basemaps@5.7.2"):
            self.assertRegex(script, re.escape(version) + r"/dist/[\w.-]+', 'sha256-[A-Za-z0-9+/]{43}=")
        self.assertIn("var CDN = '/assets/vendor/';", script)
        copies = build.binaires()
        libs = re.findall(r"\['([^']+)', '(sha256-[^']+)'\]", script)
        self.assertEqual(len(libs), 3)
        for chemin, empreinte in libs:
            self.assertIn(f"assets/vendor/{chemin}", copies)
            octets = copies[f"assets/vendor/{chemin}"].read_bytes()
            self.assertEqual("sha256-" + base64.b64encode(hashlib.sha256(octets).digest()).decode("ascii"), empreinte, chemin)

    def test_styles_de_carte_sans_feuille_exterieure(self):
        # L'aperçu refuse les feuilles de style extérieures : sans ces règles, les repères quittent leur place au zoom.
        for nom in ("lieu.js", "carte.js", "carte-zones.js", "accueil.js"):
            self.assertNotIn(".css", FICHIERS[f"assets/{nom}"])
        css = re.sub(r"\s+", " ", FICHIERS["assets/site.css"])
        self.assertIn(".maplibregl-canvas, .maplibregl-marker, .maplibregl-popup, .maplibregl-boxzoom { position: absolute; top: 0; left: 0; }", css)
        for element in ("ctrl-top-right", "ctrl-zoom-in", "ctrl-attrib-button", "popup-tip", "cooperative-gesture-screen", "pseudo-fullscreen"):
            self.assertIn(".maplibregl-" + element, css)


class Carte(unittest.TestCase):
    """D060 lot B : la carte des Antilles sur sa page /fr/carte/, bibliothèques et données servies par le site."""
    PAGE = FICHIERS["fr/carte/index.html"]

    def test_page(self):
        page = self.PAGE
        self.assertEqual(len(re.findall(r"<h1[ >]", page)), 1)
        self.assertIn('<h1 class="m-titre">Carte des Antilles</h1>', page)
        self.assertIn("<title>Carte des Antilles | Portolea</title>", page)
        self.assertRegex(page, r'<div class="m-plan" data-fond="/assets/carte/antilles\.pmtiles" data-polices="/assets/carte/polices/" '
                               r'data-zones="/assets/zones\.json\?v=[0-9a-f]{8}"')
        self.assertIn("assets/carte/antilles.pmtiles", build.binaires())
        for script in ("carte.js", "carte-zones.js"):
            self.assertRegex(page, rf'<script src="/assets/{re.escape(script)}\?v=[0-9a-f]{{8}}" defer></script>')
        self.assertEqual(page.count('<section class="h-region">'), len(donnees.destinations(D)))  # l'annuaire de /fr/antilles/ : robots, clavier
        self.assertIn(f"{build.SITE_URL}/fr/carte/", FICHIERS.get("sitemap-fr.xml", FICHIERS["sitemap.xml"]))
        self.assertIn("/fr/carte/", FICHIERS.get("fr/llms.txt", FICHIERS["llms.txt"]))
        self.assertNotIn("apercu/carte.html", FICHIERS)

    def test_zones(self):
        """zones.json : nom, page, niveau d'affichage et centre de chaque zone placée. L'île principale d'un pays « seul » n'est pas
        nommée deux fois au même point ; celle d'un pays à plusieurs pages l'est de près. Version anglaise : noms et chemins traduits."""
        zones = json.loads(FICHIERS["assets/zones.json"])
        chemins = set(D["chemins"].values())
        self.assertGreater(len(zones), 150)
        for z in zones:
            self.assertEqual(sorted(z), ["ce", "n", "nv", "u"])
            self.assertIn(z["u"], chemins)
            self.assertIn(z["nv"], {"pays", "seul", "ile", "archipel", "region"})
            self.assertTrue(4 <= z["ce"][0] <= 32 and -92 <= z["ce"][1] <= -52, z)
        self.assertEqual(len({(z["u"], z["nv"]) for z in zones}), len(zones))
        self.assertEqual([z["nv"] for z in zones if z["u"] == "/fr/dominique/"], ["seul"])
        self.assertEqual([z["nv"] for z in zones if z["u"] == "/fr/jamaique/"], ["pays", "ile"])  # même centre : de loin, puis de près
        self.assertEqual([z["nv"] for z in zones if z["u"] == "/fr/grenade/"], ["pays", "ile"])
        self.assertEqual([z["n"] for z in zones if z["u"] == "/fr/grenade/carriacou/"], ["Carriacou"])
        en = json.loads(FICHIERS["assets/zones.en.json"])
        self.assertEqual([z["u"] for z in en if z["n"] == "Grenada"], ["/en/grenada/", "/en/grenada/"])
        self.assertNotIn("/fr/", FICHIERS["assets/zones.en.json"])

    def test_scripts_sans_ressource_exterieure(self):
        """Aucun script du site ne charge rien hors du site (CLAUDE.md §4) : ne restent que des liens et des adresses ouvertes au
        clic (attribution OpenStreetMap et Protomaps, réseaux, licences des photos, vidéos YouTube et leurs vignettes)."""
        autorises = {"www.openstreetmap.org", "protomaps.com", "creativecommons.org", "www.youtube.com", "www.youtube-nocookie.com", "i.ytimg.com"}
        autorises |= {re.match(r"https://([^/]+)", u).group(1) for u in RESEAUX}
        scripts = {nom: texte for nom, texte in FICHIERS.items() if nom.startswith("assets/") and nom.endswith(".js")}
        self.assertIn("assets/carte-zones.js", scripts)
        self.assertIn("assets/en/carte-zones.js", scripts)
        for nom, texte in scripts.items():
            self.assertNotIn("cdn.jsdelivr.net", texte, nom)
            self.assertEqual(set(re.findall(r"https://([a-z0-9.-]+\.[a-z]{2,})", texte)) - autorises, set(), nom)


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
        for ident in ("t-acces", "t-mouillage", "t-services"):
            self.assertNotIn("/go/", section(FICHE, ident))
        self.assertGreater(FICHE.index('class="s-affil"'), FICHE.index('id="t-voir"'))

    def test_publicite_dans_l_apercu(self):
        emplacements = re.findall(r'data-pub="([^"]+)"', FICHE_LOCAL)
        self.assertEqual(sorted(emplacements), sorted(page_lieu.EMPLACEMENTS))
        self.assertLessEqual(len(emplacements), 3)
        self.assertEqual(FICHE_LOCAL.count('<p class="s-pub__mention">Publicité</p>'), len(emplacements))
        principal = FICHE_LOCAL[FICHE_LOCAL.index('<div class="l-principal">'):]
        self.assertGreater(principal.index("data-pub="), principal.index('id="t-services"'))  # jamais avant règles et mouillage
        self.assertGreater(FICHE_LOCAL.index('data-pub="colonne"'), FICHE_LOCAL.index("data-meteo="))  # en bas de la colonne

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
            self.assertIn(f"<loc>{canonique}</loc>", FICHIERS["sitemap-fr.xml"])  # D043 : un sitemap par langue

    def test_pages_de_destination(self):
        """Chaque pays, île, archipel et hub a sa page, et aucun lien de fil d'Ariane ne mène à une page absente."""
        for z in D["zones"]:
            if z["pays"] in donnees.HORS_ACCUEIL:
                continue
            self.assertIn(D["chemins"][z["ext_key"]].strip("/") + "/index.html", FICHIERS)
            for type_ in ("mouillage", "port_marina"):
                h = donnees.hub(D, z["ext_key"], type_)
                if h:
                    self.assertIn(h["url"].strip("/") + "/index.html", FICHIERS)
        for chemin in ("fr/antilles/index.html", "fr/antilles/mouillages/index.html", "fr/antilles/ports/index.html"):
            self.assertIn(chemin, FICHIERS)
        for chemin, texte in FICHIERS.items():
            fil = re.search(r'<nav class="l-fil".*?</nav>', texte, re.S) if chemin.endswith(".html") else None
            for url in re.findall(r'href="(/fr/[^"]*)"', fil.group(0)) if fil else []:
                self.assertIn(url.strip("/") + "/index.html", FICHIERS, f"{chemin} → {url}")
        guadeloupe = FICHIERS["fr/guadeloupe/index.html"]
        self.assertIn("avec leur fiche", guadeloupe)
        self.assertIn('href="/fr/guadeloupe/basse-terre/deshaies-baie-et-quai-du-bourg/"', guadeloupe)
        martinique = FICHIERS["fr/martinique/index.html"]
        self.assertIn("Côte sud", martinique)
        self.assertIn("avec leur fiche", martinique)

    def test_fichiers_de_l_hebergeur(self):
        self.assertFalse([l for l in FICHIERS["_redirects"].splitlines() if l.startswith("/ ")])  # D043 : la racine est la page x-default
        self.assertIn("X-Robots-Tag: noindex", FICHIERS["_headers"])  # domaine pas encore choisi
        self.assertIn("Cette page n’existe pas encore", FICHIERS["404.html"])
        self.assertNotIn("404", FICHIERS["sitemap-fr.xml"])
        self.assertFalse(any(c.startswith("apercu/404") for c in FICHIERS))

    def test_resume_pour_ia(self):
        texte = FICHIERS["fr/llms.txt"]  # D043 : la racine porte la version anglaise dès qu'elle existe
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
        self.assertIn("<title>Accueil Portolea</title>", ARTIFACT[:400])

    def test_liens_entre_apercus(self):
        self.assertIn('<a class="n-btn h-sombre__btn" href="tyrrel-bay.html">Voir la fiche de Tyrrel Bay</a>', LOCAL)
        self.assertIn('<a href="accueil.html">Nootic</a>', FICHE_LOCAL)  # fil d'Ariane
        self.assertIn(f'href="{URL_FICHE}"', PAGE)  # le site publié garde ses vraies adresses

    def test_fiche_sans_fichier_externe(self):
        self.assertTrue(FICHE_LOCAL.startswith("<!doctype html>\n<html lang=\"fr\">"))
        self.assertFalse(re.search(r"<!doctype|<(?:html|head|body)[\s>]", FICHE_ARTIFACT, re.I))
        self.assertIn("<title>Fiche Tyrrel Bay</title>", FICHE_ARTIFACT[:400])
        for page in (FICHE_LOCAL, FICHE_ARTIFACT):
            self.assertIn("<style>", page)
            self.assertFalse(re.search(r'(?:src|href)="/assets/', page))
            self.assertNotIn("window.NOOTIC_INDEX = ", page)  # la fiche n'embarque pas l'index de recherche
            self.assertNotIn("{{", page)


class Recherche(unittest.TestCase):
    def test_index(self):
        index = donnees.index_recherche(D)
        for item in index:
            self.assertTrue(item["n"] and item["s"] and item["u"].startswith("/fr/") and item["t"] in ("zone", "mouillage", "port", "chantier", "repere"))
        zones = [i["u"] for i in index if i["t"] == "zone"]
        self.assertEqual(len(zones), len(set(zones)))
        self.assertTrue(any("la" in i for i in index))

    def test_mini_fiche_des_zones(self):
        # La carte de l'accueil montre, au survol d'une zone : drapeau, pavillon, mouillages, ports, monnaie, langues.
        index = json.loads(FICHIERS["assets/recherche.json"])
        zones = {i["u"]: i for i in index if i["t"] == "zone" and "ce" in i}
        self.assertGreaterEqual(len(zones), 100)
        drapeaux = {f.stem for f in (Path(build.__file__).parent / "assets/drapeaux").glob("*.png")}
        for z in zones.values():
            self.assertNotIn("la", z)  # une zone n'est jamais une étape d'itinéraire
            self.assertEqual(len(z["ce"]), 2)
            self.assertIn(z["nv"], ("pays", "seul", "region", "archipel", "ile"))
            self.assertIn(z["p"], drapeaux)
            self.assertGreater(z["m"] + z["po"], 0)
            self.assertTrue(z["mo"] and len(z["mo"]) <= 45, z["mo"])
            self.assertTrue(set(z["lg"]) <= {"EN", "FR", "ES", "NL"} and set(z["lg"]) <= drapeaux, z)
        dominique = zones["/fr/dominique/"]
        self.assertEqual((dominique["p"], dominique.get("cp"), dominique["lg"], dominique["mo"], dominique["nv"]),
                         ("DM", None, ["EN"], "Dollar EC (XCD)", "seul"))  # l'île partage la page du pays
        self.assertEqual(zones["/fr/anguilla/"]["cp"], "GB")  # territoire britannique : Red Ensign
        self.assertEqual(zones["/fr/pays-bas-caribeens/bonaire/"]["p"], "NL")  # pas de drapeau propre
        self.assertEqual(zones["/fr/bahamas/"]["nv"], "pays")
        self.assertNotIn("cp", zones["/fr/bahamas/"])  # pays indépendant : son drapeau est le pavillon
        self.assertEqual(zones["/fr/saint-barthelemy/"]["cp"], "FR")
        self.assertEqual(zones["/fr/guadeloupe/"]["lg"], ["FR"])  # Wikidata ne donne aucune langue : le texte rédigé
        self.assertEqual(zones["/fr/porto-rico/"]["lg"], ["EN", "ES"])

    def test_recherche_ne_propose_que_des_fiches_existantes(self):
        index = json.loads(FICHIERS["assets/recherche.json"])
        fiches = [i["u"] for i in index if i.get("f")]
        self.assertGreaterEqual(len(fiches), 216)
        for url in fiches + [x["url"] for x in donnees.exemples(D)]:
            self.assertIn(url.strip("/") + "/index.html", FICHIERS)

    def test_iles_et_pays_proposes(self):
        """Les pages d'île et de pays se cherchent comme les fiches ; La Navasse (fermée au public) n'a pas de page."""
        zones = {i["n"]: i for i in json.loads(FICHIERS["assets/recherche.json"]) if i["t"] == "zone"}
        self.assertEqual((zones["Martinique"].get("f"), zones["Bequia"].get("f"), zones["Grenadines"].get("f")), (1, 1, 1))
        self.assertNotIn("f", zones["La Navasse"])

    def lancer(self, requetes):
        """recherche.js, lancé par node sur l'index construit : {requête: noms trouvés, ou position et lieux proches}."""
        harnais = ("const [index, source, requetes] = JSON.parse(require('fs').readFileSync(0, 'utf8'));"
                   "global.window = {nootic: {}, NOOTIC_INDEX: index};"
                   "global.document = {documentElement: {lang: 'fr'}, querySelector: s => s === '.s-page' ? {querySelector: () => null} : null};"
                   "eval(source);"
                   "const R = window.nootic.recherche, f = x => x.f === 1;"
                   "R.charger().then(() => console.log(JSON.stringify(requetes.map(q => { const p = R.coordonnees(q);"
                   "  return p ? [p.la, p.lo, R.proches(p, f, 1)[0].x.n] : R.chercher(q, f).map(x => [x.n, x.s, x.g || []]); }))));")
        entree = json.dumps([json.loads(FICHIERS["assets/recherche.json"]), FICHIERS["assets/recherche.js"], requetes])
        sortie = subprocess.run(["node", "-e", harnais], input=entree, capture_output=True, text=True, check=True).stdout
        return dict(zip(requetes, json.loads(sortie)))

    @unittest.skipUnless(shutil.which("node"), "node absent")
    def test_fautes_de_frappe(self):
        """Îles, fautes, abréviations, mots dans le désordre, lieux de l'île saisie après l'île elle-même."""
        requetes = ["martiniqe", "gwadeloupe", "st barth", "beqia", "tyrel bay", "bay tyrrel", "mari galante", "carriacou", "zzqxw"]
        resultats = self.lancer(requetes)
        premiers = [resultats[q][0][0] if resultats[q] else None for q in requetes]
        self.assertEqual(premiers, ["Martinique", "Guadeloupe", "Saint-Barthélemy", "Bequia", "Tyrrel Bay", "Tyrrel Bay",
                                    "Marie-Galante", "Carriacou", None])
        self.assertIn("Tyrrel Bay", [n for n, _, _ in resultats["carriacou"]])  # nom sans « Carriacou » : trouvé par son île

    @unittest.skipUnless(shutil.which("node"), "node absent")
    def test_synonymes_usages_et_coordonnees(self):
        r = self.lancer(["grenada", "curazao", "bvi", "anchorage grenada", "saint lucia", "bahia honda", "snorkeling martinique", "gazole grenadines",
                         "14°28.5'N 61°05'W", "N12 27.5 W061 29", "12,45 ; -61,48", "14.47 61.08"])
        self.assertEqual([r[q][0][0] for q in ("grenada", "curazao", "bvi")], ["Grenade", "Curaçao", "Îles Vierges britanniques"])
        self.assertTrue(all("Grenade" in ou for _, ou, _ in r["anchorage grenada"][:5]))  # autres noms du pays, pour ses lieux
        self.assertEqual(r["saint lucia"][0][0], "Sainte-Lucie")  # saint = sainte (synonymes de toutes les langues)
        self.assertEqual(r["bahia honda"][0][0], "Bahia Honda Key")
        for nom, ou, usages in r["snorkeling martinique"]:
            self.assertTrue("Martinique" in ou and "snorkeling" in usages, nom)
        self.assertTrue(r["gazole grenadines"] and all("gazole" in g and "Grenadines" in s for _, s, g in r["gazole grenadines"]))
        self.assertAlmostEqual(r["14°28.5'N 61°05'W"][0], 14.475)
        self.assertAlmostEqual(r["14°28.5'N 61°05'W"][1], -61.08333, places=4)
        self.assertEqual(r["N12 27.5 W061 29"][2], "Tyrrel Bay")
        self.assertEqual(r["12,45 ; -61,48"][2], "Tyrrel Bay")  # virgule décimale
        self.assertEqual(r["14.47 61.08"][:2], [14.47, -61.08])  # sans signe ni lettre : nord et ouest (Antilles)

    def test_index_enrichi(self):
        index = json.loads(FICHIERS["assets/recherche.json"])
        self.assertEqual(sorted(i["ph"] for i in index if "ph" in i), [1, 2, 3, 4, 5])  # îles phares de l'accueil, champ vide
        tyrrel = next(i for i in index if i["u"] == URL_FICHE)
        self.assertIsInstance(tyrrel["q"], float)  # Nootik score : départage à égalité
        self.assertTrue({"nuit", "entree"} <= set(tyrrel["g"]))  # usage adapté, clearance sur place
        usages = {g for i in index for g in i.get("g", [])}
        self.assertTrue({"snorkeling", "gazole", "eau", "entree"} <= usages, usages)
        self.assertEqual(donnees.alias_zone({"libelles": {"fr": "Grenade", "en": "Grenada", "es": "Granada", "de": "Grenada"},
                                             "alias": ["Grenada", "Isle of Spice"]}, "Grenade"),
                         ["Grenada", "Granada", "Isle of Spice"])

    def test_page_de_resultats(self):
        """/fr/recherche/ : formulaire, filtres et liste remplis par recherche.js ; hors plan du site et des moteurs."""
        page = FICHIERS["fr/recherche/index.html"]
        self.assertIn("data-resultats", page)
        self.assertIn('data-filtre="mouillage"', page)
        self.assertIn("data-autour", page)
        self.assertNotIn("data-recherche-entete", page)  # un seul champ sur la page
        self.assertIn('action="/fr/recherche/" data-recherche-entete', FICHE)  # « Entrée » mène aux résultats
        self.assertIn("Disallow: /fr/recherche/", FICHIERS["robots.txt"])
        self.assertNotIn("/fr/recherche/", FICHIERS["sitemap.xml"])

    @unittest.skipUnless(shutil.which("node"), "node absent")
    def test_compte_des_recherches_sans_resultat(self):
        """functions/api/recherche-vide.js (Cloudflare Pages) : texte normalisé et compteur par langue, rien d'autre."""
        harnais = ("const {onRequestPost} = await import(process.argv[1]); const kv = new Map();"
                   "const env = {RECHERCHES: {get: async k => kv.get(k) ?? null, put: async (k, v, o) => kv.set(k, [v, o.metadata.n])}};"
                   "const envoi = b => onRequestPost({env, request: new Request('https://n/api', {method: 'POST', body: b})});"
                   "const codes = [];"
                   "for (const b of ['{\"q\":\"Îlet Chancél\",\"l\":\"fr\"}', '{\"q\":\"ilet  chancel !\"}', '{\"q\":\"ab\"}',"
                   "                 '{\"q\":\"Wreck\",\"l\":\"zz\"}', 'pas du json']) codes.push((await envoi(b)).status);"
                   "console.log(JSON.stringify([codes, [...kv]]));")
        module = (ICI.parent.parent / "functions/api/recherche-vide.js").as_uri()
        sortie = subprocess.run(["node", "--input-type=module", "-e", harnais, module], capture_output=True, text=True, check=True).stdout
        codes, kv = json.loads(sortie)
        self.assertEqual(codes, [204, 204, 204, 204, 400])
        self.assertEqual(dict(kv), {"fr:ilet chancel": ["2", 2], "fr:wreck": ["1", 1]})


if __name__ == "__main__":
    unittest.main()


class FichesAuto(unittest.TestCase):
    """Une fiche par escale placée : rédigée pour Tyrrel Bay, tirée des guides pour les autres (fiche_auto)."""
    ESCALES = [x for x in D["lieux"] if x["type"] in ("mouillage", "port_marina") and x["lat"] is not None]

    def page(self, lieu):
        return FICHIERS[D["chemins_lieux"][lieu["ext_key"]].strip("/") + "/index.html"]

    def test_une_page_par_escale(self):
        self.assertEqual(len(self.ESCALES), 292)  # dont 65 en Martinique (9 fiches créées le 24/11 depuis les tracés Google Earth du fondateur)
        for lieu in self.ESCALES:
            self.assertIn(D["chemins_lieux"][lieu["ext_key"]].strip("/") + "/index.html", FICHIERS)

    def test_chaque_fiche_reprend_son_passage(self):
        for lieu in self.ESCALES:
            if lieu is not TYRREL:
                page = self.page(lieu)  # la colonne amarrage du guide, ou toute entière en intro quand elle est courte (D025)
                self.assertTrue('id="t-mouillage"' in page or 'class="l-bref__resume"' in page, lieu["ext_key"])

    def test_description_reecrite(self):
        """D025 : la description réécrite (data/review/descriptions.csv) remplace le guide à l'affichage, pas pour les critères ;
        refusée (relu = non) ou périmée (le guide a changé), elle est ignorée."""
        cle = "guides-gp-vc-gd/martinique-1-ports-mouillages.md/Le Carbet : Grande Anse et Le Coin"
        source = fiche_auto.passages()[cle]
        ligne = {"lieu": cle, "mouillage": "Rade de sable où l’on mouille par mer calme.", "terre": "Restaurants de plage.",
                 "source": fiche_auto.empreinte(source), "relu": ""}
        p = fiche_auto.reecrit(source, ligne)
        self.assertEqual([x for _, x in p["colonnes"]], ["Rade de sable où l’on mouille par mer calme.", "Restaurants de plage."])
        self.assertIs(fiche_auto.reecrit(source, {**ligne, "relu": "non"}), source)
        self.assertIs(fiche_auto.reecrit(source, {**ligne, "source": "autre"}), source)
        carbet = FICHIERS["fr/martinique/nord-caraibe/le-carbet-grande-anse-et-le-coin/index.html"]
        # D029 : un seul texte, à gauche, lu en entier ; plus d'introduction dans la colonne de droite
        self.assertIn("Rade au fond de sable, où l’on mouille à l’ancre par mer calme seulement", section(carbet, "t-mouillage"))
        self.assertNotIn('class="l-bref__resume"', carbet)
        self.assertIn("Zone réglementée : ", carbet)  # les critères restent tirés du guide ; la phrase est réécrite (D036)

    def test_passage_aligne_sur_l_index(self):
        dinner = next(x for x in self.ESCALES if x["nom"] == "Dinner Key Marina")
        self.assertIn("32,03", self.page(dinner))
        self.assertNotIn("Passage «", self.page(dinner))  # D036 : la page ne dit pas d'où vient son texte

    def test_port_dans_l_ordre_des_questions(self):
        """Port (D018), sur la grille du mouillage depuis le 25/11 : titre, le port, carte, services, avis, questions, voisins."""
        dinner = self.page(next(x for x in self.ESCALES if x["nom"] == "Dinner Key Marina"))
        ordre = ["t-bref", "t-titre", "t-mouillage", "t-carte", "t-services", "t-avis", "t-questions", "t-proximite"]
        positions = [dinner.index(x) for x in ordre]
        self.assertEqual(positions, sorted(positions))
        self.assertNotIn("l-sommaire", dinner)  # plus d'onglets
        bref = re.search(r'<section class="l-bref.*?</section>', dinner, re.S).group(0)
        self.assertIn('aria-label="Services du port"', bref)
        self.assertIn("<dt>Places</dt><dd>Plus de 580</dd>", bref)  # fiche technique tirée du guide
        self.assertIn("Port d’entrée", bref)

    def test_chiffres_du_port(self):
        """Un chiffre n'est retenu que s'il est seul de son genre dans une ligne qui porte le nom du port."""
        ligne = lambda titre, texte: {"titre": titre, "colonnes": [("Amarrage", texte)]}
        self.assertEqual(services_port.chiffres(ligne("Port X", "Environ **400 places**, tirant d’eau jusqu’à **4 m**. "
                                                      "Port d’entrée."), "Port X"),
                         ([("Places", "Environ 400"), ("Tirant d’eau max", "4 m")], True))
        self.assertEqual(services_port.chiffres(ligne("Port X / Port Y", "150 places à X, 220 places à Y. Pas un port d’entrée."),
                                                "Port X"), ([], False))
        self.assertEqual(services_port.chiffres(ligne("Port Y", "400 places"), "Port X"), ([], False))

    def test_sections_sans_source_absentes(self):
        dinner = self.page(next(x for x in self.ESCALES if x["nom"] == "Dinner Key Marina"))
        self.assertNotIn('id="t-voir"', dinner)  # vidéos : validées (videos-escales.json)
        self.assertNotIn('href="#voir"', dinner)  # le sommaire ne mène qu'aux sections présentes
        for presente in ("t-mouillage", "t-services", "t-proximite", "t-questions"):
            self.assertIn(f'id="{presente}"', dinner)

    def test_titres_et_descriptions_courts(self):
        for lieu in self.ESCALES:
            page = self.page(lieu)
            titre = re.search(r"<title>([^<]*)</title>", page).group(1)
            description = re.search(r'<meta name="description" content="([^"]*)"', page).group(1)
            self.assertLessEqual(len(titre), 60 + 6, titre)  # entités HTML comprises
            self.assertLessEqual(len(description.replace("&amp;", "&").replace("&#x27;", "'")), 160, description)

    def test_apercus_limites(self):
        apercus = {k for k in FICHIERS if k.startswith("apercu/") and not k.endswith("-artifact.html")}
        attendus = {"apercu/accueil.html", "apercu/tyrrel-bay.html"} | {f"apercu/{n}.html" for n in build.ECHANTILLONS}
        self.assertEqual(apercus, attendus)

    def test_videos_validees_affichees(self):
        """Une vidéo de site/contenu/videos-escales.json apparaît sur la fiche automatique, lecteur au clic."""
        import fiche_auto
        lieu = next(x for x in self.ESCALES if x["nom"] == "Dinner Key Marina")
        video = {"id": "abcdefghijk", "format": "video", "titre": "Dinner Key Marina tour", "langue": "en",
                 "chaine": "Une chaîne", "date": "2025-03-01", "duree": 253}
        fiche = fiche_auto.construire(D, lieu, [], [], [video])
        contenu = page_lieu.construire(D, fiche_auto.nom_fiche(D, lieu), fiche, apercu=False)["contenu"]
        self.assertIn('id="t-videos"', contenu)
        self.assertIn('data-video="abcdefghijk"', contenu)
        self.assertIn("Une chaîne · ", contenu)
        self.assertIn("4:13", contenu)
        self.assertNotIn("<iframe", contenu)
        self.assertEqual(contenu.count('<dialog class="l-lecteur"'), 1)  # une seule fenêtre de lecture, remplie au clic

    def test_reperes_osm_plafonnes(self):
        for lieu in self.ESCALES:
            categories = re.findall(r'class="l-repere" data-c="(\w+)"', self.page(lieu))
            for c in set(categories) - {"mouillages", "a_voir"}:
                self.assertLessEqual(categories.count(c), page_lieu.MAX_PAR_CATEGORIE, (lieu["nom"], c))


class PlanEtServices(unittest.TestCase):
    """Fiches de port : services en un coup d'œil (services_port) et plan OpenStreetMap / OpenSeaMap (page_lieu.plan_port)."""

    @staticmethod
    def passage(texte):
        return {"colonnes": [("Services", texte)]}

    def test_guide_oui_non_a_confirmer(self):
        import services_port as s
        r = s.selon_guide(self.passage("Eau potable et sanitaires au ponton. Gasoil au quai ; pour essence SP, faire confirmer."))
        self.assertEqual((r["eau"][0], r["toilettes"][0], r["douches"][0], r["gazole"][0], r["essence"][0]),
                         ("oui", "oui", "oui", "oui", "?"))
        self.assertEqual(s.selon_guide(self.passage("Pas d’eau ni de carburant sur place."))["eau"][0], "non")
        self.assertEqual(s.selon_guide(self.passage("Douches gratuites pour les clients."))["douches"], ("oui", "gratuit"))
        self.assertEqual(s.selon_guide(self.passage("Eau à 0,10 US$/gal."))["eau"], ("oui", "payant"))

    def test_eau_du_paysage_ignoree(self):
        import services_port as s
        self.assertNotIn("eau", s.selon_guide(self.passage("Plan d’eau abrité, eau turquoise et mise à l’eau possible.")))

    def test_osm_et_tarifs(self):
        import services_port as s
        r = s.selon_osm([{"tags": {"amenity": "shower", "fee": "yes"}}, {"tags": {"amenity": "toilets", "fee": "no"}},
                         {"tags": {"amenity": "fuel", "fuel:diesel": "yes"}}])
        self.assertEqual(r, {"douches": ("oui", "payant"), "toilettes": ("oui", "gratuit"), "gazole": ("oui", "")})

    def test_fondateur_prime(self):
        import services_port as s
        liste = s.services("x", self.passage("Eau potable au quai."), "inexistant", {"x": {"eau": "non", "douches": "oui",
                                                                                           "douches_tarif": "gratuit"}})
        par_cle = {c: (v, t) for c, _, _, v, t in liste}
        self.assertEqual(par_cle["eau"], ("non", ""))
        self.assertEqual(par_cle["douches"], ("oui", "gratuit"))

    def test_plan_iala_b(self):
        plan = page_lieu.plan_port([
            {"type": "node", "id": 1, "lat": 14.1, "lon": -61.1, "tags": {"seamark:type": "buoy_lateral",
                                                                         "seamark:buoy_lateral:category": "starboard"}},
            {"type": "way", "id": 2, "tags": {"man_made": "pier"}, "geometry": [{"lat": 14.1, "lon": -61.1}, {"lat": 14.2, "lon": -61.1}]}])
        marque, ponton = plan["features"]
        self.assertEqual((marque["properties"]["c"], marque["properties"]["t"]),
                         (page_lieu.COULEURS["red"], page_lieu.LATERALES["red"]))
        self.assertEqual((ponton["properties"]["k"], ponton["geometry"]["type"]), ("ponton", "LineString"))
        self.assertIn("Pontons", page_lieu.bloc_plan(plan, {"lat": 14.1, "lon": -61.1}))

    def test_fiches_de_port(self):
        ports = [x for x in FichesAuto.ESCALES if x["type"] == "port_marina"]
        for lieu in ports:
            page = FichesAuto.page(None, lieu)
            self.assertIn('class="l-essentiel"', section(page, "t-bref"), lieu["nom"])
            self.assertNotIn("Faites confirmer tarifs et services sur place", page)
        mouillage = FichesAuto.page(None, next(x for x in FichesAuto.ESCALES if x["type"] == "mouillage"))
        self.assertNotIn('class="l-essentiel"', mouillage)
        marin = FichesAuto.page(None, next(x for x in ports if x["nom"] == "Le Marin, port de plaisance"))
        self.assertIn('<a href="tel:+596596748383">+596 596 74 83 83</a>', marin)  # dans le texte du guide (intro ou section)


class CorrectionsAdmin(unittest.TestCase):
    """Corrections saisies dans l'admin locale (etl/corrections.py) : l'adresse tient, le texte de l'île s'affiche."""

    def test_renommer_ne_change_pas_l_adresse(self):
        import page_zone
        carriacou = "GD/archipel:Grenadines/ile:Carriacou"
        corr = {"lieux": {TYRREL["ext_key"]: {"nom": "Tyrrel Bay, la baie des chantiers"}},
                "zones": {carriacou: {"nom": "Carriacou et Petite Martinique", "texte": "Île sœur de la Grenade.\n\nDeuxième."}}}
        with mock.patch.object(donnees.imp, "load", lambda charger=donnees.imp.load: charger(corr)):
            d = donnees.charger()
        self.assertEqual(d["chemins_lieux"][TYRREL["ext_key"]], URL_FICHE)
        self.assertEqual(d["chemins"][carriacou], D["chemins"][carriacou])
        page = next(p for p in page_zone.construire(d, set()) if p["relatif"] == D["chemins"][carriacou])
        self.assertIn("Carriacou et Petite Martinique", page["contenu"])
        self.assertIn("<p>Île sœur de la Grenade.</p><p>Deuxième.</p>", page["contenu"])

    def test_brouillons_et_archives_hors_du_site(self):
        import corrections  # les corrections réelles (fiches créées par le fondateur comprises), plus Tyrrel Bay archivée
        corr = corrections.lire()
        corr["lieux"][TYRREL["ext_key"]] = {**corr["lieux"].get(TYRREL["ext_key"], {}), "statut_publication": "archive"}
        with mock.patch.object(donnees.imp, "load", lambda charger=donnees.imp.load: charger(corr)):
            d = donnees.charger()
        self.assertNotIn(TYRREL["ext_key"], d["chemins_lieux"])
        self.assertEqual(len(d["lieux"]), len(D["lieux"]) - 1)


class FrequentationAIS(unittest.TestCase):
    def test_fiche_avec_zone_annonce_le_releve(self):
        # Sainte-Anne a une zone tracée (D026) : sa carte sait où lire le relevé du jour, la ligne reste cachée sans lui.
        page = FICHIERS["fr/martinique/cote-sud/sainte-anne-pointe-marin-les-boucaniers-bourg/index.html"]
        self.assertIn(' data-ais="/frequentation/martinique/cote-sud/sainte-anne-pointe-marin-les-boucaniers-bourg.json"', page)
        self.assertIn('<p class="l-carte__ais" hidden></p>', page)
        self.assertIn("frequentation.js", page)
        self.assertIn(' data-ais="/frequentation/grenade/carriacou/tyrrel-bay.json"', FICHE)  # Tyrrel Bay : simple point, secteur de 250 m
        self.assertIn(' data-ais="/frequentation/dominique/massacre.json"', FICHIERS["fr/dominique/massacre/index.html"])  # sans fond de carte : la ligne reste
        for mot in ("estimation partielle", "sans émetteur AIS ne sont pas comptés", "relevé ancien", "voiliers", "12 à 18 m"):
            self.assertIn(mot, FICHIERS["assets/frequentation.js"])
        # un picto par catégorie, fourni par la page et posé sur la carte en couche symbole (pas de simple point)
        pictos = json.loads(re.search(r'class="l-carte__ais-icones">(.*?)</script>', page).group(1))
        self.assertEqual(set(pictos), {"voilier", "moteur", "commerce", "passagers", "peche", "inconnu"})
        self.assertTrue(all("<path" in v for v in pictos.values()))
        self.assertIn("'icon-image': ['concat', 'ais-', ['get', 'c']]", FICHIERS["assets/frequentation.js"])

    def test_sans_releve_demande_rien(self):
        html = page_lieu.bloc_carte({"nom": "X", "carte": {"fond": "carriacou"}}, TYRREL, [], "", [], False, ais=None)
        self.assertNotIn("data-ais", html)
        self.assertNotIn("l-carte__ais", html)


class Meteo(unittest.TestCase):
    def test_fiche_lit_la_prevision_cachee_sans_elle(self):
        self.assertIn('data-meteo="/meteo/grenade/carriacou/tyrrel-bay.json" hidden', FICHE)
        self.assertNotIn("data-meteo-donnees>", FICHE)

    def test_apercu_integre_la_prevision(self):
        import tempfile
        with tempfile.TemporaryDirectory() as dossier:
            with mock.patch.object(page_lieu, "METEO", Path(dossier)):
                self.assertEqual(page_lieu.bloc_meteo(URL_FICHE, True), "")  # pas de prévision : pas de section
                (Path(dossier) / "grenade/carriacou").mkdir(parents=True)
                (Path(dossier) / "grenade/carriacou/tyrrel-bay.json").write_text('{"pas":[]}', encoding="utf-8")
                self.assertIn('<script type="application/json" data-meteo-donnees>{"pas":[]}</script>',
                              page_lieu.bloc_meteo(URL_FICHE, True))


class PagesDePays(unittest.TestCase):
    """Pages de pays et d'îles (D019) : drapeau et faits sous le titre, escales, arrivée, saison, découverte, identité."""

    @classmethod
    def setUpClass(cls):
        import page_zone
        cls.pz = page_zone
        pages = {p["relatif"]: p for p in page_zone.construire(D, set(D["chemins_lieux"].values()))}
        cls.dominique, cls.grenade, cls.floride = pages["/fr/dominique/"], pages[D["chemins"]["GD"]], pages[D["chemins"]["US"]]
        cls.guadeloupe = pages[D["chemins"]["GP"]]

    def test_dominique_dans_l_ordre_d_un_equipage(self):
        c = self.dominique["contenu"]
        self.assertIn('<img class="z-drapeau" src="/assets/drapeaux/DM.png"', c)
        self.assertIn("<dt>Pavillon de courtoisie</dt>", c)
        # La grille des fiches (D046) : colonne de côté (en bref, identité), puis la principale (titre, sommaire, parties)
        ordre = [c.index(x) for x in ('class="l-cote"', 'id="bref"', 'class="z-puces"', 'id="identite"', 'class="l-principal"',
                                      "<h1", 'class="l-sommaire"', 'id="escales"', 'id="arriver"', 'id="saison"', 'id="decouvrir"', 'id="histoire"')]
        self.assertEqual(ordre, sorted(ordre))
        sommaire = re.search(r'class="l-sommaire".*?</nav>', c).group(0)
        self.assertEqual(re.findall(r'href="#(\w+)"', sommaire), ["escales", "arriver", "saison", "decouvrir", "histoire"])
        self.assertIn("<dt>Capitale</dt><dd>Roseau</dd>", c)
        self.assertEqual(self.dominique["scripts"][-2:], ["carte.js", "zone.js"])
        points = json.loads(re.search(r"<script type=\"application/json\" data-points>(.*?)</script>", c).group(1))
        self.assertIn("Prince Rupert Bay", {p["n"] for p in points})
        self.assertTrue(all(p["u"].startswith("/fr/dominique/") for p in points))

    def test_territoire_pavillon_de_l_etat(self):
        self.assertIn('<img class="z-drapeau" src="/assets/drapeaux/FR.png"', self.guadeloupe["contenu"])
        self.assertIn("Drapeau français", self.guadeloupe["contenu"])

    def test_pays_sans_texte_redige(self):
        import tempfile
        with tempfile.TemporaryDirectory() as vide, mock.patch.object(self.pz, "CONTENU", Path(vide)):
            pages = self.pz.construire(D, set(D["chemins_lieux"].values()))
        c = next(p for p in pages if p["relatif"] == D["chemins"]["GD"])["contenu"]
        self.assertIn("Petite Martinique n’est pas un port d’entrée", c)  # formalités de l'accueil
        self.assertIn('id="identite"', c)
        self.assertNotIn('id="histoire"', c)
        self.assertNotIn('id="saison"', c)

    def test_ile_reprend_le_pays_sans_doublon(self):
        bequia = next(p for p in self.pz.construire(D, set()) if p["relatif"] == "/fr/saint-vincent-et-les-grenadines/bequia/")["contenu"]
        self.assertEqual(bequia.count(">Régate de Pâques à Bequia</th>"), 1)
        self.assertIn(">Saison cyclonique</th>", bequia)  # saison du pays
        self.assertIn("<dt>Langues</dt>", bequia)

    def test_floride_sans_les_chiffres_des_etats_unis(self):
        self.assertNotIn("<dt>Habitants</dt>", self.floride["contenu"])
        self.assertNotIn("hawaïen", self.floride["contenu"].lower())

    def test_textes_rediges_au_bon_format(self):
        pays = {D["chemins"][z["ext_key"]] for z in D["zones"] if z["niveau"] == "pays"}
        chemins = {r.strip("/").split("/", 1)[1].replace("/", "-"): r for r in set(D["chemins"].values()) if r.count("/") > 2}
        for f in sorted(self.pz.CONTENU.glob("*.json")):
            self.assertIn(f.stem, chemins, f"{f.name} : aucune page à ce chemin")
            self.assertEqual(self.pz.valider(json.loads(f.read_text(encoding="utf-8")), chemins[f.stem] in pays), [], f.name)

    def test_saison(self):
        html = self.pz.bloc_saison({"saisons": [{"mois": [6, 7, 8, 9, 10, 11], "nom": "Cyclones", "texte": "Risque.", "risque": True}],
                                    "evenements": [{"mois": [11, 12, 1], "nom": "Baleines", "texte": "Saison."}]})
        self.assertEqual(html.count('class=z-on'), 9)
        self.assertIn("<tr class=z-risque><th scope=\"row\">Cyclones</th>", html)
        self.assertIn('<span class="z-quand">nov.–janv.</span>', html)
        self.assertEqual(self.pz.quand([7]), "juillet")
