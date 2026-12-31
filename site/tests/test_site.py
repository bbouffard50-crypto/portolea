"""python3 -m unittest discover -s site/tests

Vérifie les chemins d'URL, la carte de l'accueil, les pages assemblées et la fiche de Tyrrel Bay
(publicité et affiliation comprises). Tout tourne hors ligne :
les icônes et le trait de côte sont dans le dépôt.
"""
import base64
import gzip
import hashlib
import html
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
import i18n  # noqa: E402
import attributs_mouillage  # noqa: E402
import page_accueil  # noqa: E402
import page_lieu  # noqa: E402
import reperes as reperes_carte  # noqa: E402  (un helper `reperes(page)` porte déjà ce nom plus bas)
import page_preparer  # noqa: E402
import page_zone  # noqa: E402
import passages  # noqa: E402
import services_port  # noqa: E402

D = donnees.charger()
V = donnees.vue(D, donnees.B)  # D109 : l'accueil parle du bassin courant ; D garde tous les bassins
FICHIERS = build.assembler()
NOYAU = FICHIERS["assets/site.js"]  # D102 : les scripts lisent window.portolea (T, esc, sb…) : les harnais Node l'évaluent d'abord


def avec_noyau(source):
    return NOYAU + "\n" + source


def _sans_litteraux(js):
    """Le script sans chaînes, gabarits, regex ni commentaires (remplacés par des espaces, les retours à la ligne gardés) et la
    liste des chaînes quotées trouvées : (ligne, texte)."""
    sortie, chaines, i, n, ligne = [], [], 0, len(js), 1
    while i < n:
        c = js[i]
        if c == "\n":
            ligne += 1
        if js.startswith("//", i):
            j = js.find("\n", i)
            i = n if j < 0 else j
            continue
        if js.startswith("/*", i):
            j = js.find("*/", i + 2)
            j = n if j < 0 else j + 2
            ligne += js.count("\n", i, j)
            sortie.append(" " * (j - i))
            i = j
            continue
        if c in "'\"`":
            j = i + 1
            while j < n and js[j] != c:
                j += 2 if js[j] == "\\" else 1
            if c != "`":
                chaines.append((ligne, js[i + 1:j]))
            ligne += js.count("\n", i, j)
            sortie.append(" " * (j + 1 - i))
            i = j + 1
            continue
        if c == "/":
            avant = "".join(sortie).rstrip()
            if not avant or avant[-1] in "(,=:[!&|?{};" or re.search(r"\b(return|typeof|case)$", avant):
                j, crochet = i + 1, False
                while j < n and (js[j] != "/" or crochet) and js[j] != "\n":
                    if js[j] == "\\":
                        j += 1
                    elif js[j] == "[":
                        crochet = True
                    elif js[j] == "]":
                        crochet = False
                    j += 1
                sortie.append(" " * (j + 1 - i))
                i = j + 1
                continue
        sortie.append(c)
        i += 1
    return "".join(sortie), chaines


def fonctions_premier_niveau(js):
    """Les noms des fonctions déclarées hors de toute autre fonction (la fermeture du script mise à part), dans l'ordre."""
    code, _ = _sans_litteraux(js)
    noms, pile, i = [], [], 0  # pile : True pour un bloc de fonction
    m0 = re.match(r"\s*\(function\s*\(\)\s*\{", code)
    if m0:
        i = m0.end()
    for m in re.finditer(r"[{}]|\bfunction\b\s*(\w+)?\s*\(|\b(?:var|let|const)\s+(\w+)\s*=\s*function\b|\b(\w+)\s*=\s*function\b", code[i:]):
        t = m.group(0)
        if t == "{":
            avant = code[i:i + m.start()].rstrip()
            pile.append(bool(re.search(r"\)\s*$", avant) and re.search(r"\bfunction\b[^{};]*$", avant)))
        elif t == "}":
            if pile:
                pile.pop()
        elif not any(pile):
            nom = m.group(1) or m.group(2) or m.group(3)
            if nom:
                noms.append(nom)
    return noms


def francais_hors_t(js):
    """Les chaînes accentuées d'un script qui ne sont pas la source d'un T('…') : (ligne, texte)."""
    accent = re.compile(r"[àâäéèêëîïôöùûüçœÀÂÄÉÈÊËÎÏÔÖÙÛÜÇŒ’«»]")
    sans_t = re.sub(r"\bT\(\s*('(?:[^'\\\n]|\\.)*'|\"(?:[^\"\\\n]|\\.)*\")", "T(''", js)
    return [(i, t) for i, t in _sans_litteraux(sans_t)[1] if accent.search(t)]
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
# Pages hors données que l'accueil et le gabarit peuvent lier (D003, D005, D039, D060) : toutes construites, sauf /en/ (D043).
PAGES_FIXES = {"/fr/", "/en/", "/fr/recherche/", "/fr/antilles/", "/fr/antilles/mouillages/", "/fr/antilles/ports/", "/fr/carte/",
               "/fr/itineraires/", "/fr/itineraires/nouveau/", "/fr/compte/", "/fr/compte/connexion/", "/fr/compte/inscription/",
               "/fr/avertissement/", "/fr/credits/", "/fr/preparer-sa-croisiere/", "/fr/questions-frequentes/", "/fr/proposer-un-lieu/",
               "/fr/qui-sommes-nous/", "/fr/contact/",
               "/fr/conditions/", "/fr/confidentialite/", "/fr/mentions-legales/"}  # pages légales (D061)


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
RESEAUX = ("https://www.linkedin.com/company/portolea/", "https://www.facebook.com/portolea", "https://www.youtube.com/@portolea")


def photo_du_fondateur(img):
    """Vrai pour une illustration de l'accueil qui est une photo du fondateur : affichée sans crédit."""
    return any(f"/assets/illustrations/{i}-" in img for i, v in page_accueil.illustrations().items() if v.get("origine") == "fondateur")


class Accueil(unittest.TestCase):
    def test_annuaire_couvre_tous_les_pays(self):
        couverts = {cle.split("/")[0] for _, _, cles in donnees.REGIONS for cle in cles} | donnees.HORS_ACCUEIL
        self.assertEqual({z["pays"] for z in V["zones"]} - couverts, set())

    def test_chiffres_viennent_des_donnees(self):
        """D060 : les chiffres du héros, chacun dans son élément (nombre gabarisé par i18n) ; la description ne promet plus le hors ligne."""
        t = donnees.totaux(V)
        hero = re.search(r'<section class="h-hero".*?</section>', PAGE, re.S).group(0)
        monde = [donnees.totaux(donnees.vue(D, b)) for b in donnees.bassins_publies(D)]  # tous les bassins, sans les pays (16/12)
        for texte in (f"<li>{sum(m['mouillages'] for m in monde)} mouillages</li>", f"<li>{sum(m['ports'] for m in monde)} ports et marinas</li>"):
            self.assertIn(texte, hero)
        # 30/12 : les champs de bouées (ancre interdite) ont leur chiffre et ne comptent plus dans « mouillages »
        champs = sum(m["bouees"] for m in monde)
        self.assertEqual(sum(m["mouillages"] for m in monde) + champs, sum(x["type"] == "mouillage" for x in D["lieux"]))
        self.assertEqual(f"<li>{donnees.nombre(champs, donnees.BOUEES)}</li>" in hero, champs > 0)
        self.assertNotIn("pays et territoires", hero)
        destinations = re.search(r'<section class="h-section" id="destinations".*?</section>', PAGE, re.S).group(0)
        self.assertNotIn("pays et territoires", destinations)  # retour du fondateur 17/12 : plus de nombre de pays ni d'îles
        self.assertNotIn(f"{t['iles']} îles", destinations)
        description = re.search(r'<meta name="description" content="([^"]+)"', PAGE).group(1)
        n = sum(donnees.totaux(donnees.vue(D, b))["lieux"] for b in donnees.bassins_publies(D))  # D109 : tous les bassins
        ou = page_accueil.ou([donnees.vue(D, b) for b in donnees.bassins_publies(D)])  # D114 : « aux Antilles, dans l'Atlantique, … »
        self.assertIn(f"{n} mouillages, ports et repères {ou}", description)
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
        # D109 : un guide de plusieurs bassins, le titre n'en nomme aucun ; le chapeau les nomme tous
        self.assertRegex(hero, r'<h1 class="h-titre" id="titre">Guide nautique&nbsp;: <span[^>]*>où mouiller ce soir&nbsp;\?</span></h1>')
        ou = page_accueil.ou([donnees.vue(D, b) for b in donnees.bassins_publies(D)])
        self.assertIn(f"pour chaque mouillage, port et marina {ou}.</p>", hero)
        photos = re.findall(r'<img [^>]+>', hero)
        self.assertIn(len(photos), (1, 3))  # trois photos, ou une seule illustration à étiquettes (fondateur, 26/11)
        self.assertIn('fetchpriority="high"', photos[0])
        for img in photos:  # photos de couverture, ou illustrations d'etl/illustrations.py (largeurs selon la source)
            self.assertRegex(img, r'srcset="/assets/(?:photos|illustrations)/[\w-]+-480\.webp 480w, /assets/(?:photos|illustrations)/[\w-]+-960\.webp 960w')
        self.assertEqual(hero.count('class="l-photo__credit"'), len(photos) - sum(map(photo_du_fondateur, photos)))
        self.assertEqual(hero.count('h-mosaique__photo--grande'), 1)
        for texte in ('href="/fr/carte/"', 'href="/fr/itineraires/nouveau/"'):
            self.assertIn(texte, hero)
        for absent in ("btn-route", "h-panneau", "h-fiche", 'class="h-plan"', "data-fond", "h-outil", 'id="i-bookmark"', "Enregistrer"):
            self.assertNotIn(absent, PAGE)
        self.assertNotIn("/assets/carte.js", PAGE)  # la carte interactive a quitté l'accueil
        self.assertRegex(PAGE, r'<meta property="og:image" content="https://[^"]+/assets/(?:photos|illustrations)/[\w-]+-(?:960|1200)\.webp">')
        self.assertRegex(PAGE, r'<link rel="preload" as="image" href="/assets/(?:photos|illustrations)/')

    def test_destinations_en_cartes_photo(self):
        """D060 : huit destinations en cartes-photo (nom, mouillages et ports, photo créditée hors du lien), prises tour à tour
        dans chaque bassin publié (17/12), puis l'index « Toutes les destinations » qui lie chaque pays de chaque bassin."""
        section = re.search(r'<section class="h-section" id="destinations".*?</section>', PAGE, re.S).group(0)
        cartes = re.findall(r'<li class="h-carte">(.*?)</li>', section, re.S)
        vues = [donnees.vue(D, b) for b in donnees.bassins_publies(D)]
        choisies = [k for _, k in page_accueil.destinations_accueil(vues)]
        self.assertEqual(len(cartes), page_accueil.CARTES)
        self.assertEqual({v["bassin"]["cle"] for v, _ in page_accueil.destinations_accueil(vues)}, {v["bassin"]["cle"] for v in vues})
        for carte, cle in zip(cartes, choisies):
            self.assertIn(f'<a class="h-carte__lien" href="{D["chemins"][cle]}">', carte)
            self.assertIn('<img src="/assets/photos/', carte)
            self.assertLess(carte.index("</div></a>"), carte.index('class="l-photo__credit"'))  # le crédit, avec ses propres liens, hors du lien de la carte
            self.assertRegex(carte, r'<div class="h-carte__faits">(?:<span>\d+ (?:mouillages?|champs? de bouées|ports?)</span>){1,3}</div>')  # un nombre nul ne s'affiche pas
        index = re.search(r'<details class="h-index">(.*?)</details>', section, re.S).group(1)
        liens = set(re.findall(r'href="([^"]+)"', index))
        for v in vues:
            self.assertIn(f'<h3 class="t-etiquette h-index__titre">{donnees.libelles(v["bassin"])["nom"]}</h3>', index)
            for region in v["bassin"]["regions"]:
                for cle in region["zones"]:
                    self.assertIn(D["chemins"][cle], liens)
        self.assertNotIn("h-ile", section)  # plus de cartes d'îles sans photo sur l'accueil (elles restent sur les pages de groupement)

    def test_chaque_photo_de_l_accueil_est_creditee(self):
        images = re.findall(r'<img src="/assets/(?:photos|illustrations)/([\w-]+)-\d+\.webp"', PAGE)
        self.assertGreaterEqual(len(images), 10)
        self.assertEqual(len(images), len(set(images)))  # jamais deux fois la même image
        sans_credit = sum(map(photo_du_fondateur, re.findall(r'<img [^>]+>', PAGE)))  # citées sur la page Crédits seulement
        self.assertEqual(len(images) - sans_credit, PAGE.count('class="l-photo__credit"'))
        for credit in re.findall(r'<p class="l-photo__credit">(.*?)</p>', PAGE):
            self.assertTrue(credit.startswith(("Photo ", "Illustration ")), credit)

    def test_autres_zones_a_partir_de_trois_escales(self):
        """D058 : plus de hub de type par zone ; l'accueil cite les autres zones (3 escales au moins) par leur page."""
        autres = donnees.autres_zones(V, {i["cle"] for i in donnees.iles_phares(V)})
        self.assertGreater(len(autres), 10)
        for z in autres:
            self.assertGreaterEqual(z["n"], donnees.SEUIL_AUTRES)
            self.assertTrue(z["url"].startswith("/fr/") and not z["url"].endswith(("/mouillages/", "/ports/")), z["url"])
        self.assertIn(", Saint-Vincent", [z["libelle"] for z in autres if z["nom"] == "Grenadines"][0])
        page = PAGE
        for b in donnees.bassins_publies(D):  # le pied cite le classement de chaque bassin (D109)
            page = page.replace(donnees.libelles(b)["url"] + "mouillages/", "")
        self.assertNotIn("/mouillages/", page)

    def test_liens_internes_connus(self):
        """Tout lien interne de l'accueil mène à une page construite (ou prévue : PAGES_FIXES) ; les crédits photo sortent vers Commons."""
        connus = PAGES_FIXES | set(D["chemins"].values()) | set(D["chemins_lieux"].values())
        connus |= {chemin + segment + "/" for chemin in D["chemins"].values() for segment, _, _ in donnees.TYPES.values()}
        connus |= {"/" + c[:-len("index.html")] for c in FICHIERS if c.endswith("index.html")}  # D043 : accueils des autres langues
        liens = re.findall(r'<a [^>]*href="([^"]+)"', PAGE)
        internes = [l.split("#")[0] for l in liens if not l.startswith(("#", "http"))]
        self.assertTrue(60 < len(internes) < 230, len(internes))  # D114 : cinq bassins au menu et au pied (133) ; 17/12 : index des destinations de tous les bassins (206) ; + vivier des mieux notés du monde et classement de chaque bassin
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
        positions = [x["position"] for x in liste["itemListElement"]]  # le vivier entier, du mieux noté au moins bien
        self.assertEqual(positions, list(range(1, len(positions) + 1)))
        self.assertGreaterEqual(len(positions), 5)
        for x in liste["itemListElement"]:
            self.assertIn(f'href="{x["url"][len(build.SITE_URL):]}"', PAGE)
        self.assertNotIn("data-faq-q", PAGE)
        for chemin, minimum in (("fr/questions-frequentes/index.html", 8), ("fr/preparer-sa-croisiere/index.html", 5),
                                ("fr/antilles/preparer-sa-croisiere/index.html", 5), ("fr/mediterranee/preparer-sa-croisiere/index.html", 3)):  # D125 : vents hors FAQ
            page = FICHIERS[chemin]
            faq = next(n for n in graphe_de(page) if n["@type"] == "FAQPage")
            self.assertEqual(len(faq["mainEntity"]), page.count("data-faq-q"))
            self.assertGreaterEqual(len(faq["mainEntity"]), minimum)
            for q in faq["mainEntity"]:
                self.assertTrue(q["name"].endswith("?"), q["name"])
                self.assertGreater(len(q["acceptedAnswer"]["text"]), 40, q["name"])
            self.assertIn("BreadcrumbList", {n["@type"] for n in graphe_de(page)})
        self.assertIn("Bahamas : Déclaration Click2Clear", json.dumps(graphe_de(FICHIERS["fr/antilles/preparer-sa-croisiere/index.html"]), ensure_ascii=False))

    def test_preparer_par_bassin(self):
        """D125 : une page « préparer » par bassin publié, liée depuis la page commune, dans le plan du site, avec son fil
        d'Ariane à trois niveaux et les formalités de chacun de ses pays, liés à leur page."""
        commune = FICHIERS["fr/preparer-sa-croisiere/index.html"]
        plan = FICHIERS.get("sitemap-fr.xml", FICHIERS["sitemap.xml"])
        for b in donnees.bassins_publies(donnees.charger()):
            chemin = page_preparer.chemin(b)
            page = FICHIERS[chemin.lstrip("/") + "index.html"]
            self.assertEqual(len(re.findall(r"<h1[ >]", page)), 1)
            self.assertIn(f'href="{chemin}"', commune)
            self.assertIn(f"{build.SITE_URL}{chemin}", plan)
            ariane = next(n for n in graphe_de(page) if n["@type"] == "BreadcrumbList")
            self.assertEqual(len(ariane["itemListElement"]), 3)
        med = FICHIERS["fr/mediterranee/preparer-sa-croisiere/index.html"]
        self.assertIn('<dt><a href="/fr/croatie/">Croatie</a></dt>', med)
        self.assertIn("Relevé le", med)
        self.assertIn('class="p-vent"', med)
        self.assertNotIn("{{", med)

    def test_exemple_mene_a_la_fiche(self):
        self.assertIn(f'<a class="n-btn h-sombre__btn" href="{URL_FICHE}">Voir la fiche de Tyrrel Bay</a>', PAGE)

    def test_mieux_notes_en_cartes(self):
        """D060 : les cinq mieux notés du monde (D045, un par bassin) en cartes : rang, note seule dans son élément, photo ou planche de carte, lien."""
        section = re.search(r'<section class="h-section h-section--surface" id="mieux-notes".*?</section>', PAGE, re.S).group(0)
        tout = re.findall(r'<li class="h-carte h-score" data-b="\d+" data-n="[\d.]+"( hidden)?>(.*?)</li>', section, re.S)
        cartes = [c for cache, c in tout if not cache]  # sans JavaScript ; accueil.js en montre d'autres du vivier chaque jour
        self.assertEqual(len(cartes), 5)
        self.assertGreater(len(tout), 5)
        self.assertEqual([re.search(r'<span class="h-score__rang">(\d+)</span>', c).group(1) for c in cartes], ["1", "2", "3", "4", "5"])
        for carte in cartes:
            self.assertRegex(carte, r'<div class="h-score__note">\d,\d<small>/10</small></div>')
            self.assertTrue('<img src="/assets/photos/' in carte or '<svg class="h-planche"' in carte, carte[:200])
            self.assertRegex(carte, r'<a class="h-carte__lien" href="/fr/[^"]+/">')
        for b in donnees.bassins_publies(D):  # le classement de chaque bassin publié
            self.assertIn(f'href="{donnees.libelles(b)["url"]}mouillages/"', section)
        self.assertNotIn("h-ile__top", PAGE)
        self.assertNotIn('<ol class="z-classement">', PAGE)

    def test_pages_dediees(self):
        """D060 : guide, questions fréquentes, avertissement et crédits construits, dans le plan du site et llms.txt ;
        les formalités des pages pays se lisent toujours, depuis le guide."""
        for nom, titre in (("preparer-sa-croisiere", "Préparer sa croisière"), ("questions-frequentes", "Questions fréquentes sur Portolea"),
                           ("avertissement", "Avertissement de navigation"), ("credits", "Crédits, sources et licences")):
            page = FICHIERS[f"fr/{nom}/index.html"]
            self.assertEqual(len(re.findall(r"<h1[ >]", page)), 1)
            self.assertIn(f'<h1 class="t-h1" id="titre">{titre}</h1>', page)
            self.assertIn(f"{build.SITE_URL}/fr/{nom}/", FICHIERS.get("sitemap-fr.xml", FICHIERS["sitemap.xml"]))
            self.assertIn(f"/fr/{nom}/", FICHIERS.get("fr/llms.txt", FICHIERS["llms.txt"]))  # D043 : la racine sert l'anglais
        guide = FICHIERS["fr/antilles/preparer-sa-croisiere/index.html"]  # D125 : le guide rédigé des Antilles, sous son bassin
        for ancre in ("saison", "securite", "formalites", "redevances", "monnaies"):
            self.assertIn(f'id="{ancre}"', guide)
        commune = FICHIERS["fr/preparer-sa-croisiere/index.html"]  # les tuiles « Avant de partir » de l'accueil y mènent toujours
        for ancre in ("saison", "securite", "formalites", "redevances"):
            self.assertIn(f'id="{ancre}"', commune)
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
        bassins = [donnees.bassin.chemin(b, "fr") for b in donnees.bassins_publies(D)]  # D114 : cinq bassins
        self.assertEqual(re.findall(r'href="([^"]+)"', menu), bassins + ["/fr/carte/", "/fr/itineraires/nouveau/", "/fr/preparer-sa-croisiere/",
                                                                         "/fr/calendrier/", "/fr/qui-sommes-nous/", "/fr/contact/", "/fr/compte/inscription/"])  # D127
        liens = [h for h in re.findall(r'href="([^"]+)"', entete.split("<nav")[0]) if h != "/en/"]  # D043 : lien EN dès que l'accueil anglais est publié
        self.assertEqual(liens, ["/fr/"])
        self.assertIn('href="/fr/compte/connexion/">Se connecter</a>', entete)
        self.assertIn('<a class="n-btn n-btn--discret" href="/fr/compte/" data-membre hidden>Mon espace</a>', entete)  # traduit avec la page
        pied = re.search(r'<footer class="s-pied">(.*?)</footer>', PAGE, re.S).group(1)
        for chemin in ("/fr/carte/", "/fr/preparer-sa-croisiere/", "/fr/questions-frequentes/", "/fr/contact/", "/fr/avertissement/", "/fr/credits/",
                       "/fr/conditions/", "/fr/confidentialite/", "/fr/mentions-legales/"):  # D061 : pages légales construites
            self.assertIn(f'href="{chemin}"', pied)

    def test_entete_une_ligne(self):
        """30/12 : dès 900 px, « Se connecter » et « Créer un compte » tiennent sur une ligne et le champ de recherche garde 200 px.
        Mesuré dans Chrome (cinq langues, visiteur et membre, barre de défilement de 17 px comprise) : « Créer un compte » s'efface
        de 900 à 1 023 px (navigation en icônes) et de 1 280 à 1 365 px (libellés), sauf quand l'en-tête n'affiche pas la recherche."""
        css = re.sub(r"\s+", " ", FICHIERS["assets/site.css"])
        self.assertIn(".s-entete__actions > .n-btn { white-space: nowrap; }", css)
        self.assertIn("@media (min-width: 900px) and (max-width: 1023px), (min-width: 1280px) and (max-width: 1365px) { "
                      ".s-entete .s-entete__inscription { display: none; } "
                      ".s-entete__rang:not(:has(.s-entete__recherche)) .s-entete__inscription, "
                      ".s-page:has(.h-hero):not(.s-entete--recherche) .s-entete__inscription { display: inline-flex; } }", css)
        # Les deux plages suivent la navigation : en icônes jusqu'à 1 279 px, en libellés ensuite.
        self.assertIn("@media (min-width: 900px) and (max-width: 1279px) { .s-entete__nav svg.lucide { display: block; }", css)
        # Dès 1 366 px tout s'affiche : les quatre libellés, « Se connecter » et « Créer un compte » laissent 200 px à la recherche
        # tant qu'ils ne dépassent pas 91 caractères en tout (89 en français). Au-delà, remesurer avant de relever ce plafond.
        for lg in i18n.LANGUES:
            page = FICHIERS.get(f"{lg}/index.html")
            if not page:
                continue
            entete = re.search(r'<header class="s-entete">(.*?)</header>', page, re.S).group(1)
            nav = re.search(r'<nav class="s-entete__nav"[^>]*>(.*?)</nav>', entete, re.S).group(1)
            compte = re.search(r'</details>(.*?)<details class="s-menu">', entete, re.S).group(1)
            liens = re.findall(r"<a [^>]*>(.*?)</a>", nav, re.S) + re.findall(r'<a class="n-btn(?![^>]*data-membre)[^>]*>(.*?)</a>', compte, re.S)
            libelles = [html.unescape(re.sub(r"<[^>]+>", "", lien)).strip() for lien in liens]  # sans l'icône ni le <span lang="fr"> d'un libellé à traduire
            self.assertEqual(len(libelles), 6, lg)
            self.assertLessEqual(sum(map(len, libelles)), 91, f"{lg} : en-tête à remesurer à 1 280 et 1 366 px, {libelles}")

    def test_entete_invite_courte(self):
        """30/12 : l'invite de la recherche de l'en-tête tient entière dans les cinq langues de 320 à 1 920 px (mesuré dans Chrome,
        visiteur et membre, barre de défilement de 17 px comprise) ; de 640 à 767 px la recherche garde sa propre ligne, sauf sur
        l'accueil. Un membre connecté ne voit « Créer un compte » ni dans l'en-tête ni dans le menu du téléphone (site.js n'en
        retirait que le premier)."""
        css = re.sub(r"\s+", " ", FICHIERS["assets/site.css"])
        self.assertIn("@media (min-width: 640px) and (max-width: 767px) { .s-page:not(:has(.h-hero)) .s-entete__rang { flex-wrap: wrap; } "
                      ".s-page:not(:has(.h-hero)) .s-entete .s-entete__recherche { order: 3; flex-basis: 100%; max-width: none; "
                      "margin: 0 0 var(--espace-2); } }", css)
        self.assertIn("inscriptions = entete.querySelectorAll('a[href$=\"/compte/inscription/\"]')", FICHIERS["assets/site.js"])
        self.assertIn("inscriptions.forEach(function (a) { a.remove(); });", FICHIERS["assets/site.js"])
        for lg in i18n.LANGUES:
            page = FICHIERS.get(f"{lg}/index.html")
            if not page:
                continue
            invite = html.unescape(re.search(r'<form class="s-entete__recherche[^>]*>.*?placeholder="([^"]*)"', page, re.S).group(1))
            if lg != "fr":
                self.assertNotEqual(invite, "Mouillage, port, île", f"{lg} : invite non traduite")
            # La plus large, « Anchorage, harbour, island » (26 caractères, 179 px), garde 28 px de marge au pire (320 px avec une
            # barre de défilement) ; au-delà de 26 caractères, remesurer de 320 à 1 920 px avant de relever ce plafond.
            self.assertLessEqual(len(invite), 26, f"{lg} : « {invite} »")

    def test_invites_courtes_hors_entete(self):
        """31/12 : les invites de la grande recherche de l'accueil, de la page Recherche et du formulaire d'itinéraire (départ,
        retour, envies) tiennent entières dès 360 px dans les cinq langues (place du texte mesurée dans Chrome de 320 à 1 280 px,
        police du site) ; le menu du téléphone polonais dit « Kontakt », comme le pied de page."""
        francais = {"q": "Lieu, île, port", "q-page": "Lieu ou coordonnées", "i-depart": "Ex. Le Marin, Ajaccio",
                    "i-retour": "Le même que le départ", "i-visiter": "Ex. les Grenadines, la Corse"}
        # Plus long texte retenu par champ, toutes langues : au-delà, remesurer de 320 à 1 280 px avant de relever un plafond.
        plafonds = {"q": 20, "q-page": 23, "i-depart": 23, "i-retour": 22, "i-visiter": 28}
        for lg in i18n.LANGUES:
            itineraire = i18n.PAGES_TRADUITES["itineraires/nouveau"].get(lg, "itineraires/nouveau")
            pages = {"q": f"{lg}/index.html", "q-page": f"{lg}/recherche/index.html"}
            pages.update(dict.fromkeys(("i-depart", "i-retour", "i-visiter"), f"{lg}/{itineraire}/index.html"))
            for champ, chemin in pages.items():
                self.assertIn(chemin, FICHIERS, f"{lg} : page absente (traduction manquante ?)")
                saisie = re.search(r'<input[^>]*\sid="%s"[^>]*>' % champ, FICHIERS[chemin]).group(0)
                invite = html.unescape(re.search(r'\splaceholder="([^"]*)"', saisie).group(1))
                if lg == "fr":
                    self.assertEqual(invite, francais[champ])
                else:
                    self.assertNotEqual(invite, francais[champ], f"{lg} : invite de {champ} non traduite")
                self.assertLessEqual(len(invite), plafonds[champ], f"{lg} : « {invite} »")
        menu = re.search(r'<nav class="s-menu__liens".*?</nav>', FICHIERS["pl/index.html"], re.S).group(0)
        self.assertIn("<span>Kontakt</span>", menu)
        self.assertNotIn("<span>Contact</span>", menu)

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
        for chemin, maximum in (("fr/index.html", 92),  # 19/12 : côte atlantique française, régions Manche et Côte atlantique (90,7 Ko)  # 17/12 : vivier de 15 mouillages du monde, 5 visibles par jour ≈ 9 Ko
                                ("fr/grenade/carriacou/tyrrel-bay/index.html", 155),  # D114 + D115 : cinq bassins au menu du téléphone et au pied, repère marina voisin (154,2 Ko)  # D099 : + module « Faire sa clearance ici » ≈ 4,5 Ko (151,5 Ko)  # D092 : vidéos en <bdi>, libellé du lien par aria-labelledby ≈ +60 o par vidéo (147,0 Ko)  # 28/11 : + prochaines éditions datées par la veille D073 (145,2 Ko)  # 27/11 : + agenda daté (Event) et date de mise à jour ≈ 1 Ko (143,9 Ko)  # 26/11 : + sélecteur de langue et menus ≈ 0,7 Ko (142,7 Ko ; 30,5 Ko compressée, sous 31)  # D060 lot B : + « Carte des Antilles » au menu du téléphone et au pied ≈ 0,4 Ko  # D060 : + menu du téléphone dans l'en-tête (7 icônes) ≈ 3 Ko  # D042 : + panneau d’avis et de suggestion ≈ 9,5 Ko (fiche à 123,3 Ko avant)
                                ("assets/site.css", 116),  # D136 : carte du monde (jauge, filtres, fond étoilé) ≈ 2 Ko (114,4 Ko)  # D125 : « préparer » par bassin, tableau des vents et cartes de bassin ≈ 1,6 Ko (112,5 Ko)  # recette 16/12 : signalement (D121) et image du globe sur téléphone (B7) ≈ 1,1 Ko (110,3 Ko)  # D109 : carte du monde, bouton « Me localiser » et point de position ≈ 1,4 Ko (109,2 Ko)  # D099 : + module « Faire sa clearance ici » ≈ 2,9 Ko (107,2 Ko)  # D088 : + invitation à créer un compte ≈ 1,3 Ko (104,3 Ko)  # 03/12 : en-tête du téléphone sur une ligne et hauteurs de la carte dès le premier affichage (103,03 Ko)  # 26/11 : + illustration du fondateur en héros de l’accueil (100,7 Ko), héros plein cadre (102,0 Ko)  # D045 : + liste classée ≈ 1 Ko, + lecteur vidéo en fenêtre ≈ 1,6 Ko, + qui sommes-nous en modules pleine largeur ≈ 2,9 Ko ; D060 : accueil en cartes-photo, menu du téléphone, pages guide ≈ +5 Ko (≈ 1 Ko compressé) ; D060 lot B : + carte des Antilles ≈ 1,5 Ko
                                ("assets/accueil.js", 4),  # D060 : plus que la recherche
                                ("assets/site.js", 14),  # D135 : + enregistrement du service worker ≈ 0,4 Ko (13,2 Ko)  # D102 : le noyau (textes, client Supabase, modale)
                                ("assets/lieu.js", 18),  # D088 : + invitation à créer un compte ≈ 1,9 Ko (17,1 Ko)  # + lecteur vidéo en fenêtre ≈ 0,9 Ko
                                ("assets/carte.js", 7),  # 27/11 : + lecture du fond par plages d'octets ≈ 0,9 Ko (6,4 Ko)
                                ("assets/zone.js", 7)):  # 19/12 : îles détourées sur la carte d'un pays (Madère, Açores) ≈ 0,9 Ko (6,2 Ko)
            self.assertLess(len(FICHIERS[chemin].encode("utf-8")) / 1024, maximum, chemin)
        self.assertLess(len(gzip.compress(FICHE.encode("utf-8"))) / 1024, 34)  # D114 + D115 : bassins au menu, repère marina voisin (33,1 Ko)  # D099 : + module « Faire sa clearance ici » (32,7 Ko)  # 27/11 : + agenda daté et date de mise à jour (31,1 Ko)  # D060 lot B : lien « Carte des Antilles » au menu et au pied (30,0 Ko)
        self.assertLess(len(gzip.compress(PAGE.encode("utf-8"))) / 1024, 22)  # D060 : accueil court, sans carte ni guide ; 17/12 : vivier des mieux notés du monde (20,5)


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
        self.assertEqual([n["@type"] for n in noeuds][:5], ["Organization", "WebSite", "BreadcrumbList", "Place", "FAQPage"])
        self.assertEqual({n["@type"] for n in noeuds[5:]}, {"Event"})  # D074 : les éditions datées de l'agenda
        fil = noeuds[2]["itemListElement"]
        self.assertEqual([x["name"] for x in fil], ["Portolea", "Grenade", "Grenadines", "Carriacou", "Tyrrel Bay"])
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
        liens = [l.split("?")[0].split("#")[0] for l in re.findall(r'<a [^>]*href="([^"]+)"', FICHE)]  # onglet de l'espace membre : même page
        self.assertEqual([l for l in liens if l and not l.startswith(("tel:", "geo:", "https://")) and l not in connus], [])
        # Liens sortants : crédits des photos, licences et vidéos, réseaux de Portolea (pied de page), rien d'autre.
        sortants = ("https://www.flickr.com/photos/", "https://commons.wikimedia.org/wiki/File:",
                    "https://creativecommons.org/licenses/", "https://www.youtube.com/") + tuple(u.split("?")[0] for u in RESEAUX)
        sortants += tuple(f["url"] for f in passages.formulaires())  # D099 : formulaires de clearance en ligne (module de la fiche)
        self.assertEqual([l for l in liens if l.startswith("https://") and not l.startswith(sortants)], [])

    def test_ordre_des_sections(self):
        """Mouillage (D022, D037, maquette du fondateur) : la colonne (en bref, météo), puis le titre, les photos et vidéos, le
        mouillage, la carte, les services, à terre, à voir, l'accès, l'avertissement, les avis, les questions, les voisins
        (D041 : plus de bloc d'affiliation)."""
        ordre = ["t-bref", "t-meteo", "t-titre", "l-galerie", "t-videos", "t-mouillage", "t-carte", "t-services", "t-terre",
                 "t-voir", "t-acces", "Informations indicatives", "t-avis", "t-questions", "t-proximite"]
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
        self.assertTrue(principal.lstrip().startswith('<div class="l-principal">\n    <header class="l-titre"><h1 class="l-titre__h1" id="t-titre">'
                                                      '<small class="t-etiquette l-bref__sur">Mouillage · Port d’entrée</small> '
                                                      '<span class="t-h1"><bdi>Tyrrel Bay</bdi></span></h1>'), principal[:260])
        self.assertIn('<h2 class="t-h2 u-masque" id="t-mouillage">Le mouillage · <bdi>Tyrrel Bay</bdi></h2>', principal)  # D084
        self.assertIn('<div class="l-fin"><section class="l-section" id="avis"', principal)  # après les vidéos sur téléphone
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
        self.assertIn("window.portolea.recherche", FICHIERS["assets/recherche.js"])
        self.assertIn("R.relier(formulaire, q)", FICHIERS["assets/accueil.js"])

    def test_aucune_source_citee(self):
        """D036 : aucune page ne nomme une source (site, guide, avis), hors crédits exigés par les licences : fond de carte
        © OpenStreetMap (légende de la carte, pied de page) et crédits photo ; les titres de vidéos restent ceux de leur auteur."""
        import referentiel
        motif = re.compile(referentiel.SOURCES_CITEES + r"|d[’']après les guides|selon (?:un|des|les) (?:avis|témoignages?|guides?)"
                           r"|Passage «", re.I)
        fautes = []
        for chemin, texte in FICHIERS.items():
            if not chemin.endswith(".html") or chemin.startswith("apercu/") or re.match(r"\w\w/(?:credits|compte|conditions|confidentialite|mentions-legales)/", chemin):  # compte et pages légales : fournisseurs de connexion et sous-traitants, à nommer (RGPD)
                continue
            t = re.sub(r"<script.*?</script>|<head>.*?</head>|<figcaption class=\"l-carte__legende\">.*?</figcaption>"
                       r"|<p class=\"l-corriger n-avis-officiel\">.*?</p>|<div class=\"n-alerte[^\"]*n-avis-officiel\".*?avant de partir\.</p></div></div>"  # D064 : avis officiels datés, organisme cité
                       r"|<div class=\"s-pied__bas\">.*?</div>|<ul class=\"s-pied__reseaux[^\"]*\"[^>]*>.*?</ul>|<section [^>]*id=\"videos\".*?</section>|data-titre=\"[^\"]*\"|data-lieu=\"[^\"]*\"|data-enregistrer=\"[^\"]*\"", "", texte, flags=re.S)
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

    def test_portolea_score(self):
        """Portolea score (D029, D031) : note globale sur 10, libellé, confiance, puis chaque critère connu avec sa valeur en clair et
        ses étoiles de mer (pas de chiffre par critère), les inconnus en une ligne ; en tête de « En bref », après les boutons."""
        score = re.search(r'<div class="l-score".*?</div>(?:<ul class="l-crits">.*?</ul></li></ul>)?(<p class="l-score__manque">.*?</p>)?'
                          r'(<p class="l-score__usages">.*?</p>)?</div>', FICHE, re.S).group(0)  # Tyrrel Bay
        self.assertIn('<p class="l-score__titre">Portolea score</p>', score)
        self.assertRegex(score, r'<span class="l-score__note">\d,\d<small>/10</small></span><span class="l-score__libelle">')
        self.assertRegex(score, r"critères sur 1[56](, dont \d+ à confirmer)?</span>")  # D148 : les faits C comptent, à confirmer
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
        self.assertEqual(pictos.count("<li"), 3)  # D029 : des faits seulement (amarrage, fond, bateaux, capacité, prix) ; marée négligeable, pas de « Bateaux » ; D148 : le fond ne venait que de Navily, retiré ; 31/12 : profondeur 15–40 m du guide (volume 4)
        self.assertNotIn("Non renseigné", pictos)
        self.assertNotIn("Marée", pictos)  # marée ou courant négligeable : pas affiché (fondateur, 25/11)
        self.assertIn('<p class="l-pictos__manque">Non renseigné&nbsp;: bateaux, capacité. '  # le picto du fond porte la profondeur
                      '<a href="/fr/compte/connexion/">Compléter</a></p>', chastanet)
        self.assertNotIn("l-pictos--long", chastanet)
        pictos = re.search(r'<ul class="l-pictos.*?</ul>', FICHE, re.S).group(0)  # Tyrrel Bay : critères du bloc « criteres » (D024)
        self.assertIn("Ancre · Bouée · Quai, à confirmer", pictos)  # D148 (règle transitoire) : un fait à source unique s'affiche « à confirmer »
        self.assertNotIn("Non renseigné", pictos)  # bateaux et capacité proposés par l'agent (D033)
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
        self.assertIn('<p class="l-avis" data-avis-resume>', schoelcher)  # D042 : avis.js remplit la liste en direct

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
        voir = section(rupert, "t-voir")  # D131 : l'histoire du lieu, ou le renvoi à celle de l'île, remplit la rubrique
        self.assertTrue('<p class="l-vide">Non renseigné. ' in voir or 'class="l-renvoi"' in voir or "Histoire</h3>" in voir)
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
        cle = "guides-gp-vc-gd/martinique-1-ports-mouillages.md/Le Carbet : Grande Anse et Le Coin"
        lieu = next(x for x in D["lieux"] if x["ext_key"] == cle)
        etof = page_lieu.etoffee(fiche_auto.construire(D, lieu, [], [], []), lieu, D["par_cle"][lieu["zone_key"]]["nom"])  # D131
        debut = etof["texte"].split("\n\n")[0][:40] if etof else "Rade au fond de sable, où l’on mouille"
        self.assertIn(debut, section(carbet, "t-mouillage"))  # D029 : le texte entier, à gauche seulement
        self.assertIn("Un restaurateur fournirait eau et glace", section(carbet, "t-mouillage"))  # la suite du texte, elle, reste
        self.assertEqual(page_lieu.sans_intro("A b. C d ; E f.", "A b. C d"), "E f.")
        self.assertEqual(page_lieu.sans_intro("Bequia : ancre. Fond.", "Bequia\u202f: ancre."), "Fond.")  # intro typographiée
        bequia = FICHIERS["fr/saint-vincent-et-les-grenadines/bequia/port-elizabeth-admiralty-bay-mouillage-principal/index.html"]
        self.assertRegex(section(bequia, "t-mouillage"), r'<div class="l-guide"><p>[^<]{80,}')  # D029 : texte entier à gauche
        self.assertNotIn("l-bref__resume", bequia)  # et rien à droite
        self.assertEqual(page_lieu.sans_references("Ancre ([Préf](https://x), [Ti](https://y)). Eau (puits)."), "Ancre. Eau (puits).")
        self.assertEqual(section(FICHE, "t-bref").count("n-rose__secteur--abrite"), 5)  # 22/12 : abri de NNW à S, relevé sur place (retours Facebook)
        faq = section(FICHE, "t-questions")
        self.assertIn("Combien coûte une nuit à Tyrrel Bay", faq)
        self.assertNotIn("demandez au gestionnaire", faq)  # la réponse rédigée (theme prix) remplace la commune
        self.assertIn("permis de croisière de la Grenade", faq)
        self.assertIn("Où faire la clearance à Carriacou", faq)
        self.assertEqual(faq.count("data-faq-q"), 8)

    def test_meteo_croisee_avec_l_abri(self):
        meteo = re.search(r'<section class="l-meteo"[^>]*>', FICHE).group(0)
        self.assertIn(' data-abri="N;NE;E;SE;S"', meteo)  # secteurs abrités de la fiche rédigée (22/12 : abri de NNW à S)
        self.assertIn("data-meteo-abri", FICHE)
        self.assertIn("T('secteur abrité')", FICHIERS["assets/meteo.js"])

    def test_meteo_et_bouton_d_avis_dans_les_cinq_langues(self):
        # Recette du 10/12 : bloc météo et « Donnez votre avis » en français sur les fiches allemandes, espagnoles, polonaises.
        # D102 : le dictionnaire par langue de meteo.js (et celui de mesure.js) est versé dans les CSV ; les scripts lisent le catalogue
        js = FICHIERS["assets/meteo.js"]
        self.assertNotIn("chapo:", js)  # plus de dictionnaire par langue (la conversion E/O des points cardinaux reste par langue)
        self.assertIn("T('Au large, à {km} km de l’escale. Prévision du {date} à {h}, heure locale.'", js)
        for lg in ("de", "es", "pl", "en"):
            catalogue = json.loads(FICHIERS[f"assets/textes.{lg}.json"])
            for nom in ("meteo.js", "mesure.js"):
                manquants = [s for s in i18n.textes_js(FICHIERS[f"assets/{nom}"]) if s not in catalogue]
                self.assertLessEqual(len(manquants), 2, (lg, nom, manquants))  # les textes neufs attendent la traduction automatique
        avis = FICHIERS["assets/avis.js"]
        self.assertNotIn(": 'Donnez votre avis'", avis)  # le libellé de la page, déjà traduit, est gardé
        self.assertIn("T('Modifier mon avis')", avis)  # D102 : traduit par le catalogue de la page

    def test_pas_deux_fonctions_du_meme_nom_dans_un_script(self):
        # Recette du 10/12 : dans avis.js, le « montrer » de la visionneuse de photos remplaçait celui du panneau d'avis,
        # qui restait vide (erreur JavaScript) pour tout le monde depuis le 27/11. Toutes les fonctions déclarées hors d'une
        # autre fonction comptent (dans un if, un try… aussi), quelle que soit l'indentation.
        for nom in build.SCRIPTS:
            noms = fonctions_premier_niveau(FICHIERS[f"assets/{nom}"])
            self.assertEqual(sorted(x for x in set(noms) if noms.count(x) > 1), [], nom)
        self.assertEqual(fonctions_premier_niveau("(function () { function a() { function b() {} } if (x) { function c() {} }\n"
                                                  "var d = function () { function e() {} }; try { function f() {} } catch (e) {} })();"), ["a", "c", "d", "f"])

    TRAITES = ["site.js", "avis.js", "compte.js", "proposer.js", "itineraire-envoi.js", "partage.js", "frequentation.js", "recherche.js", "zone.js", "lieu.js",
               "meteo.js", "carte.js", "carte-zones.js", "mesure.js", "papiers.js", "itineraire-page.js"]
    HORS_T = {"Itinéraire partagé", "«", "»"}  # mesure.js : page_title envoyé à la mesure d'audience, jamais affiché ; papiers.js : regex MRZ

    def test_noyau_unique(self):
        """D102 : un seul esc, un seul creer, un seul client Supabase (session, api, connecter), dans site.js."""
        for nom in build.SCRIPTS:
            if nom == "site.js":
                continue
            js = FICHIERS[f"assets/{nom}"]
            self.assertEqual(re.findall(r"function (esc|creer|session|api|connecter)\(", js), [], nom)
            self.assertEqual(re.findall(r"(?:var|,)\s*(esc|creer|session|api|connecter)\s*=\s*function", js), [], nom)
            self.assertNotIn("localStorage.getItem('portolea.session')", js.replace("lire('portolea.session')", ""), nom)
        for cle in ("esc", "creer", "date", "mois", "modale", "T", "sb"):
            self.assertIn(f"{cle}: {cle}", NOYAU)

    def test_scripts_sans_francais_en_dur(self):
        """D102 : les textes des scripts traités passent par T('…') ; aucune chaîne accentuée hors d'un T (les regex, les noms de
        langues et les commentaires ne comptent pas). itineraire-page.js n'est pas encore traité (STATUS)."""
        for nom in self.TRAITES:
            restes = [(i, t) for i, t in francais_hors_t(FICHIERS[f"assets/{nom}"]) if t not in i18n.NOMS.values() and t not in self.HORS_T]
            self.assertEqual(restes, [], nom)
        self.assertEqual(francais_hors_t("var a = T('Déjà') + 'ok'; /* à */ var b = 'été';  // l'été\nvar c = /[é']/;"), [(1, "été")])

    def test_catalogue_des_textes(self):
        """D102 : la page française porte un catalogue vide, chaque page traduite le catalogue des textes de ses scripts, et
        assets/textes.{lg}.json tout le catalogue de la langue ; plus aucun script par langue."""
        self.assertIn(i18n.BLOC_TEXTES, PAGE)
        self.assertNotIn(i18n.BLOC_TEXTES, LOCAL)  # l'aperçu : scripts en ligne, français
        self.assertEqual([c for c in FICHIERS if re.match(r"assets/(en|de|es|pl)/", c)], [])
        for lg in i18n.AUTRES:
            self.assertIn(f"assets/textes.{lg}.json", FICHIERS)
        sources = i18n.textes_js(FICHIERS["assets/compte.js"])
        self.assertIn("Modifier mon avis", i18n.textes_js(FICHIERS["assets/avis.js"]))
        self.assertGreater(len(sources), 100)
        en = FICHIERS.get("en/index.html")
        if en:  # publiée dès que les textes des scripts sont traduits
            m = re.search(r'<script type="application/json" id="textes">(.*?)</script>', en)
            catalogue = json.loads(m.group(1))
            self.assertTrue(set(catalogue) <= set(json.loads(FICHIERS["assets/textes.en.json"])))
            self.assertIn('<script src="/assets/site.js?v=', en)
            self.assertNotIn('src="/assets/en/', en)

    @unittest.skipUnless(shutil.which("node"), "node absent")
    def test_sb_api_echoue_apres_le_delai(self):
        """portolea.sb.api : l'appel porte AbortSignal.timeout(15000) ; quand il expire, l'erreur TimeoutError devient le message commun."""
        harnais = ("const source = require('fs').readFileSync(0, 'utf8'); const journal = {};"
                   "global.window = {alert: () => {}}; global.document = {documentElement: {lang: 'fr'}, querySelector: () => null, getElementById: () => null};"
                   "global.localStorage = {getItem: () => null, setItem: () => {}, removeItem: () => {}};"
                   "global.AbortSignal = {timeout: ms => ({ms})};"
                   "global.fetch = (url, o) => { journal.url = url; journal.ms = o.signal.ms; return new Promise((_, rejette) => setTimeout(() => {"
                   "  const e = new Error('signal timed out'); e.name = 'TimeoutError'; rejette(e); }, 5)); };"
                   "eval(source); const sb = window.portolea.sb; sb.configurer({url: 'https://x.supabase.co', cle: 'k'});"
                   "sb.api('/rest/v1/profils').then(() => console.log('{}'), e => console.log(JSON.stringify({nom: e.name, message: sb.erreur(e), ...journal})));")
        sortie = json.loads(subprocess.run(["node", "-e", harnais], input=NOYAU, capture_output=True, text=True, check=True).stdout)
        self.assertEqual(sortie["nom"], "TimeoutError")
        self.assertEqual(sortie["ms"], 15000)
        self.assertEqual(sortie["url"], "https://x.supabase.co/rest/v1/profils")
        self.assertIn("ne répond pas", sortie["message"])

    def test_carte_centree_et_noms_dans_le_cadre(self):
        self.assertIn(f'translate({page_lieu.LARGEUR / 2:.1f} {page_lieu.HAUTEUR / 2:.1f})', FICHE)
        noms = re.findall(r'<text class="c-nom-(?:eau|terre)" x="([-\d.]+)" y="([-\d.]+)"', FICHE)
        self.assertEqual(len(noms), len(CONTENU["carte"]["noms"]))
        for x, y in noms:
            self.assertTrue(20 < float(x) < page_lieu.LARGEUR - 20 and 10 < float(y) < page_lieu.HAUTEUR - 10, (x, y))

    def test_grille_de_la_carte_dans_le_bon_hemisphere(self):
        # recette 17/12 : Alimos (E) était gradué « O », Bayswater (S) « N »
        for lat, lon, bons, faux in [(37.91, 23.71, ("N<", "E<"), ("S<", "O<")), (-36.82, 174.79, ("S<", "E<"), ("N<", "O<")),
                                     (12.45, -61.48, ("N<", "O<"), ("S<", "E<"))]:
            svg, _ = page_lieu.carte(D, {**TYRREL, "lat": lat, "lon": lon}, CONTENU, [])
            textes = re.findall(r"<text [^>]*>([^<]*<)", svg)
            for x in bons:
                self.assertTrue(any(s.endswith(" " + x) for s in textes), (lat, lon, x))
            for x in faux:
                self.assertFalse(any(s.endswith(" " + x) for s in textes), (lat, lon, x))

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


class ClassementFiche(unittest.TestCase):
    """D045 : badge « Top mouillage » sous le titre, ligne de rang dans le bloc score, note des voisins."""
    def test_badge_sur_les_tops_de_martinique(self):
        fiches = {k: v for k, v in FICHIERS.items() if k.startswith("fr/martinique/") and 'class="l-score"' in v}
        tops = [k for k, v in fiches.items() if "n-badge--top" in v]
        self.assertTrue(1 <= len(tops) <= 10, tops)
        page = next(fiches[k] for k in tops if re.search(r"Top (mouillage|champ de bouées) ·", fiches[k]))  # un port peut aussi porter « Top port » (D148 : notes recalculées)
        self.assertRegex(page, r'<a class="n-badge n-badge--top" href="/fr/martinique/#palmares">.*?Top (mouillage|champ de bouées) · n° \d+ · Martinique</a>')
        self.assertRegex(page, r'<a class="l-score__rang" href="/fr/martinique/#palmares">N° \d+( ex æquo)? sur \d+ mouillages( et champs de bouées)? classés · Martinique</a>')
        classes = [k for k, v in fiches.items() if "l-score__rang" in v]
        self.assertGreater(len(classes), len(tops))  # les autres classés ont le rang sans le badge
        self.assertTrue(any('class="l-voisins__note"' in v for v in fiches.values()))

    def test_classement_du_bassin(self):
        """D058 : plus de hub par zone ; le classement vit sur la page des mouillages des Antilles, liste classée, numéros, note."""
        self.assertNotIn("fr/martinique/mouillages/index.html", FICHIERS)
        self.assertNotIn("fr/iles-vierges-americaines/st-thomas/ports/index.html", FICHIERS)
        bassins = tuple(donnees.libelles(b)["url"].lstrip("/") for b in donnees.bassins_publies(D))  # un classement par bassin (D109)
        self.assertFalse([c for c in FICHIERS if c.endswith(("/mouillages/index.html", "/ports/index.html")) and not c.startswith((*bassins, "en/", "de/", "es/", "pl/"))])
        bassin = FICHIERS["fr/antilles/mouillages/index.html"]
        rangs = re.findall(r'<li class="z-rang"><span class="z-rang__n">(\d+)</span>', bassin)
        self.assertGreaterEqual(len(rangs), 10)
        self.assertEqual(rangs[0], "1")
        self.assertEqual(rangs, sorted(rangs, key=int))
        self.assertRegex(bassin, r'<span class="z-rang__note">\d,\d<small>/10</small></span>')
        self.assertIn("Top mouillage · Martinique", bassin)
        self.assertIn("toutes îles confondues", bassin)
        self.assertIn("Tous les mouillages, pays par pays", bassin)

    def test_champs_de_bouees_nommes_dans_le_classement(self):
        """30/12 (fondateur : « classés ensemble, dit clairement ») : un champ de bouées garde son rang parmi les mouillages, sous son
        nom : chapô du classement du bassin, ligne de rang et badge de sa fiche ; le chapô se traduit dans chaque langue."""
        hub = FICHIERS["fr/antilles/mouillages/index.html"]
        chapo = html.unescape(re.search(r">(\d[^<]* classés par Portolea score[^<]*)<", hub).group(1))
        pages = [FICHIERS.get(D["chemins_lieux"][x["ext_key"]].strip("/") + "/index.html", "") for x in V["lieux"] if donnees.genre_compte(x) == donnees.BOUEES]
        classees = [p for p in pages if "l-score__rang" in p]
        self.assertEqual("champ" in chapo.split(" classés par ")[0], bool(classees), chapo)
        for p in classees:
            self.assertRegex(p, r'class="l-score__rang"[^>]*>N° \d+( ex æquo)? sur \d+ (mouillages et )?champs de bouées classés · ')
            self.assertNotIn("Top mouillage · n°", p)
        for lg in i18n.AUTRES:
            traduit = i18n.Traducteur(lg).chercher(chapo)
            self.assertIsNotNone(traduit, (lg, chapo))
            self.assertEqual(sorted(i18n.NOMBRE.findall(traduit)), sorted(i18n.NOMBRE.findall(chapo)), (lg, traduit))

    def test_champs_de_bouees_comptes_a_part(self):
        """30/12 : un champ de bouées (ancre interdite) garde le type mouillage mais ne compte plus dans « mouillages » : l'annuaire
        du bassin et son hub des mouillages annoncent mouillages, champs de bouées et ports à part, dans chaque langue."""
        from collections import Counter
        escales = [x for x in V["lieux"] if x["type"] in page_zone.ESCALES]
        n = Counter(donnees.genre_compte(x) for x in escales)
        self.assertEqual(n["mouillage"] + n[donnees.BOUEES], sum(x["type"] == "mouillage" for x in escales))
        annuaire = FICHIERS["fr/antilles/index.html"]
        self.assertIn(f"{donnees.decompte(n)} répertoriés, dont ", annuaire)
        au_mouillage = Counter(donnees.genre_compte(x) for x in escales
                               if x["type"] == "mouillage" and D["par_cle"][x["zone_key"]]["pays"] not in donnees.HORS_ACCUEIL)
        self.assertIn(f"{donnees.decompte(au_mouillage)} répertoriés, dont ", FICHIERS["fr/antilles/mouillages/index.html"])
        chapo = html.unescape(re.search(r">(\d[^<]* répertoriés, dont [^<]*)<", annuaire).group(1))
        for lg in i18n.AUTRES:
            traduit = i18n.Traducteur(lg).chercher(chapo)
            self.assertIsNotNone(traduit, (lg, chapo))
            self.assertEqual(sorted(i18n.NOMBRE.findall(traduit)), sorted(i18n.NOMBRE.findall(chapo)), (lg, traduit))
        if "en/caribbean/index.html" in FICHIERS:  # la page anglaise, que lit outils/visuels-zones/generer.mjs
            self.assertIn(html.escape(i18n.Traducteur("en").chercher(chapo), quote=False), FICHIERS["en/caribbean/index.html"])

    def test_zone_groupement_cartes_d_iles(self):
        """D053 : un pays, un archipel ou une région dont les sous-zones ont des escales montre une carte par sous-zone
        (nom, niveau, mieux noté, marina ou port, nombres), du nord au sud, ses escales hors sous-zone à part, et replie la liste."""
        page = FICHIERS["fr/iles-vierges-americaines/index.html"]
        cartes = re.findall(r'<li class="h-ile"><h3 class="h-ile__nom"><a href="(/fr/[^"]+)">([^<]+)</a></h3><p class="h-ile__zone">(\w+)</p>', page)
        self.assertEqual([c[1] for c in cartes], ["St John", "St Thomas", "Water Island", "Buck Island (St Croix)", "St Croix"])  # du nord au sud
        self.assertEqual({c[2] for c in cartes}, {"Île"})
        self.assertIn('<p class="h-ile__top">Marina&nbsp;: <a href="/fr/iles-vierges-americaines/st-thomas/', page)
        self.assertIn("et 2 autres</p>", page)
        self.assertRegex(page, r'<a href="/fr/iles-vierges-americaines/st-john/#escales" aria-label="St John : \d+ mouillages">')
        self.assertIn('<a href="/fr/iles-vierges-americaines/st-croix/#escales" aria-label="St Croix : 1 mouillage">1 mouillage</a>', page)  # D058 : la page de l'île
        self.assertNotIn("<span>1 mouillage</span>", page)
        self.assertNotIn("autres escales</h3>", page)  # aucune escale hors des trois îles
        grenadines = FICHIERS["fr/saint-vincent-et-les-grenadines/grenadines/index.html"]
        self.assertRegex(grenadines, r'<li class="h-ile"><h3 class="h-ile__nom"><a href="/fr/saint-vincent-et-les-grenadines/bequia/">Bequia</a></h3>'
                                     r'<p class="h-ile__zone">Île</p><p class="h-ile__top">Mieux noté&nbsp;: <a href="[^"]+">[^<]+</a> \d,\d/10</p>')
        self.assertIn('Mieux noté&nbsp;: <a href="/fr/saint-vincent-et-les-grenadines/mustique/', grenadines)
        self.assertNotIn(">Mustique</a> 6,", grenadines)  # « Mustique : Britannia Bay » -> « Britannia Bay » : l'île titre déjà la carte
        ouvert, replie = grenadines.split('<details class="z-liste">')
        self.assertIn('<h3 class="t-h3">Grenadines : autres escales</h3>', ouvert)  # Palm Island… n'ont pas d'île en base
        self.assertIn("Union Island</a></h3>", ouvert)  # Union Island a une île en base (lot du 04/12) : sa carte
        self.assertIn("Chatham Bay, Union Island", replie)  # ses escales vont dans sa liste repliée
        self.assertIn("Voir la liste des 20 escales", replie)  # 29 moins les 4 déjà visibles ; Bougainvilla Dock ajouté (15/12) ; 30/12, audit des mouillages : 2 archivées, 3 passées en repère
        bahamas = FICHIERS["fr/bahamas/index.html"]
        self.assertIn('<p class="h-ile__zone">Archipel</p>', bahamas)
        # D054 : la carte interactive juste sous « Découvrir », avant les cartes d'îles ; photos et vidéos empruntées aux escales ;
        # plus d'accroche ni d'onglets ; « Cinnamon Bay – St John » dans les meilleurs spots
        self.assertLess(page.index('<figure class="l-carte z-carte"'), page.index('<ul class="h-iles">'))
        self.assertIn('<ul class="l-galerie__defile" tabindex="0" aria-label="Photos de Îles Vierges américaines">', page)
        self.assertGreaterEqual(page.count('<li class="l-photo">'), 3)
        self.assertIn('<li class="l-video', page)
        self.assertNotIn("Territoire américain", page)
        self.assertNotIn("l-sommaire", page)
        self.assertRegex(page, r'<span class="z-top__nom">Cinnamon Bay<span class="z-top__ile">St John</span></span>')
        self.assertEqual(page.count("<dt>Indicatif"), 1)
        self.assertNotIn('<ul class="h-iles">', FICHIERS["fr/grenade/carriacou/index.html"])  # une île : la liste, comme avant

    def test_zone_mieux_notes_et_pilules(self):
        page = FICHIERS["fr/martinique/index.html"]
        # D046 : les 10 mieux notés dans la colonne de droite, rang, nom et note, chacun lié à sa fiche
        top = re.search(r'<section class="l-bref" id="palmares".*?<ol class="z-top">(.*?)</ol>', page, re.S).group(1)
        self.assertEqual(top.count("<li>"), 10)
        self.assertNotIn("z-top__est", top)  # Martinique : dix mouillages classés, aucune estimée dans son palmarès
        self.assertRegex(top, r'<li><span class="z-top__n">1</span><a href="/fr/martinique/[^"]+"><svg class="n-repere__svg n-repere--liste".*?</svg>'
                              r'<span class="z-top__nom">[^<]+<span class="z-top__ile">[^<]+</span></span></a><span class="z-top__note">\d,\d<small>/10</small></span></li>')
        self.assertIn('<h2 class="t-h2" id="t-palmares">Les meilleurs spots</h2>', page)
        self.assertNotIn("Tout le classement", page)
        self.assertRegex(page, r'<span class="h-lien__n">(Mouillage à l’ancre|Mouillage sur bouées|Ancre ou bouées) · \d,\d/10</span>')  # D115 : le libellé du repère
        self.assertRegex(page, r'"q":\d\.\d')  # la note dans les points de la carte (bulle, zone.js)

    def test_zone_palmares_montserrat_inclut_les_estimees(self):
        """Rendu complet de la page : Montserrat a deux mouillages classés (Rendezvous Bay en tête depuis les critères tirés
        d'une vidéo, gardés par le fondateur le 14/12/2026), puis la note estimée, marquée « estimée » et sans numéro de rang (D091)."""
        page = FICHIERS["fr/montserrat/index.html"]
        top = re.search(r'<section class="l-bref" id="palmares".*?<ol class="z-top">(.*?)</ol>', page, re.S).group(1)
        items = re.findall(r"<li>(.*?)</li>", top, re.S)
        self.assertEqual([re.search(r'<span class="z-top__nom">([^<]+)', x).group(1) for x in items],
                         ["Rendezvous Bay", "Little Bay", "Carr’s Bay"])
        self.assertEqual([x.count('<span class="z-top__est">estimée</span>') for x in items], [0, 0, 1])
        self.assertEqual([re.search(r'<span class="z-top__n">([^<]+)', x).group(1) for x in items], ["1", "2", "–"])
        self.assertRegex(items[1], r'<span class="z-top__note">5,8<small>/10</small></span>')  # 6,1 avec la sûreté et l'affluence venues de Navily (D148 : retirées)
        self.assertRegex(items[2], r'<span class="z-top__note">8,0<small>/10</small><span class="z-top__est">estimée</span></span>')
        self.assertIn("Une note estimée n’entre pas dans le classement.", page)

    def test_recherche_filtre_top(self):
        self.assertIn('data-filtre="top"', FICHIERS["fr/recherche/index.html"])

    def test_estimee_sans_rang(self):
        for k, v in FICHIERS.items():
            if "Note estimée" in v and 'class="l-score"' in v:
                self.assertNotIn("l-score__rang", v, k)

    def test_bloc_titre(self):
        rang = {"rang": 2, "n": 33, "ex_aequo": False, "top": True, "zone": "MQ", "zone_nom": "Martinique", "url": "/fr/martinique/#palmares"}
        titre = page_lieu.bloc_titre({"etiquette": "Mouillage", "nom": "Anse"}, "Martinique", rang)
        self.assertIn('Top mouillage · n° 2 · Martinique</a>', titre)
        self.assertNotIn("n-badge--top", page_lieu.bloc_titre({"etiquette": "Mouillage", "nom": "Anse"}, "Martinique", {**rang, "top": False}))
        self.assertNotIn("l-titre__rang", page_lieu.bloc_titre({"etiquette": "Mouillage", "nom": "Anse"}, "Martinique"))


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
        self.assertNotIn("Donner le premier avis", FICHE)  # l'avis se donne depuis le Portolea score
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
        ecrites = {v["id"] for v in CONTENU["videos"]}  # plus les vidéos validées dans l'admin (page_lieu les ajoute)
        toutes = CONTENU["videos"] + [v for v in fiche_auto.videos_validees().get(TYRREL["ext_key"], []) if v["id"] not in ecrites]
        for v in toutes:
            self.assertIn(f'data-video="{v["id"]}"', videos)
            self.assertIn(f'src="https://i.ytimg.com/vi/{v["id"]}/hqdefault.jpg"', videos)
        self.assertEqual(videos.count('loading="lazy"'), len(toutes))
        self.assertIn('href="https://www.youtube.com/shorts/hgEGvYiluWk"', videos)
        self.assertIn("16:54", videos)
        self.assertIn("14 juillet 2026", videos)

    def test_aucun_lecteur_avant_le_clic(self):
        self.assertNotIn("<iframe", FICHE)
        self.assertNotIn("youtube-nocookie", FICHE)
        self.assertIn("https://www.youtube-nocookie.com/embed/", FICHIERS["assets/lieu.js"])

    def test_titre_etranger_signale(self):
        self.assertRegex(FICHE, r'<h3 class="l-video__titre" id="lv-[\w-]+" lang="en"><bdi>Anchorage tour Tyrrel Bay in Carriacou!</bdi></h3>')
        self.assertRegex(FICHE, r'<h3 class="l-video__titre" id="lv-[\w-]+"><bdi>0109 Carriacou visite de Tyrrel Bay</bdi></h3>')

    def test_video_sans_texte_a_traduire(self):  # D092 : titre et chaîne en <bdi>, libellé du lien écrit une fois
        self.assertEqual(FICHE.count('<span id="lv-lire" hidden>Lire la vidéo</span>'), 1)
        self.assertNotIn('aria-label="Lire la vidéo', FICHE)
        self.assertRegex(FICHE, r'aria-labelledby="lv-lire lv-[\w-]+"')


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
    """D060 lot B, D109 : la carte du monde sur /fr/carte/ (le globe, puis le fond de chaque bassin), bibliothèques et données servies
    par le site."""
    PAGE = FICHIERS["fr/carte/index.html"]

    def test_page(self):
        page = self.PAGE
        self.assertEqual(len(re.findall(r"<h1[ >]", page)), 1)
        self.assertIn('<h1 class="m-titre">Carte des mouillages et des ports</h1>', page)
        self.assertIn("<title>Carte des mouillages et des ports | Portolea</title>", page)
        self.assertIn('<div class="m-plan" data-fond="/assets/carte/monde.pmtiles" data-terre="/assets/carte/terre.pmtiles" '
                      'data-polices="/assets/carte/polices/" role="region"', page)  # le globe, sans cadre (D136 : plus de nuages)
        publies = donnees.bassins_publies(D)
        self.assertGreaterEqual(len(publies), 2)
        for b in publies:  # chaque bassin publié : son fond et ses zones, lus par carte-zones.js
            self.assertRegex(page, rf'data-bassin="{b["cle"]}" data-fond="/assets/carte/{b["fond"]}\.pmtiles" '
                                   rf'data-zones="/assets/zones(-{b["cle"]})?\.json\?v=[0-9a-f]{{8}}"')
            self.assertIn(f"assets/carte/{b['fond']}.pmtiles", build.binaires())
        for fond in ("monde", "terre"):
            self.assertIn(f"assets/carte/{fond}.pmtiles", build.binaires())
        # Recette B7 : le globe en image fixe d'abord (LCP), MapLibre au premier geste sur téléphone ; une image par écran.
        self.assertIn('<div class="m-plan__vue"></div>\n<picture class="m-plan__affiche"><source media="(min-width: 900px)" '
                      'srcset="/assets/carte/globe-ordi-960.webp"><img class="m-plan__globe" src="/assets/carte/globe-640.webp"', page)
        for image in ("globe-640", "globe-960", "globe-ordi-960"):
            self.assertIn(f"assets/carte/{image}.webp", build.binaires())
        self.assertIn("assets/carte/etoiles.svg", build.binaires())  # D136 : le ciel étoilé derrière le globe, fond CSS de .m-plan
        # Les escales de l'index sur la carte : deux filtres (un repère de chaque genre en légende) et les images des repères.
        self.assertIn('<div class="m-filtres" role="group" aria-label="Montrer sur la carte">', page)
        for t, c in (("mouillage", "ancre"), ("port", "port")):
            self.assertIn(f'<button class="n-filtre m-filtre" type="button" data-filtre="{t}" aria-pressed="true">'
                          f'<svg class="n-repere__svg" width="22" height="22" viewBox="0 0 64 64" aria-hidden="true" focusable="false">'
                          f'<use href="/assets/reperes.svg#{c}-s"/></svg>', page)
        icones = json.loads(re.search(r'<script type="application/json" data-icones>(.*?)</script>', page, re.S).group(1))
        self.assertEqual(set(icones), {f"{c}{v}" for c in reperes_carte.CLES for v in ("", "-s")})
        self.assertTrue(all(i.startswith('<svg xmlns="http://www.w3.org/2000/svg"') for i in icones.values()))
        for script in ("carte.js", "carte-zones.js"):
            self.assertRegex(page, rf'<script src="/assets/{re.escape(script)}\?v=[0-9a-f]{{8}}" defer></script>')
        regions = sum(len(donnees.destinations(donnees.vue(D, b))) for b in publies)
        self.assertEqual(page.count('<section class="h-region">'), regions)  # l'annuaire de tous les bassins : robots, clavier
        self.assertIn(f"{build.SITE_URL}/fr/carte/", FICHIERS.get("sitemap-fr.xml", FICHIERS["sitemap.xml"]))
        self.assertIn("/fr/carte/", FICHIERS.get("fr/llms.txt", FICHIERS["llms.txt"]))
        self.assertNotIn("apercu/carte.html", FICHIERS)

    def test_carte_d_un_bassin_ouverte_sur_lui(self):
        """D109 (15/12) : une seule carte ; /fr/mediterranee/carte/ est la même, ouverte sur son bassin."""
        med = FICHIERS["fr/mediterranee/carte/index.html"]
        self.assertIn('<h1 class="m-titre">Carte de Méditerranée</h1>', med)  # « de Méditerranée » : complément du bassin
        self.assertIn('data-cadre="mediterranee"', med)
        self.assertNotIn("m-plan__globe", med)  # ouverte sur son bassin : pas d'image fixe du globe
        self.assertEqual(re.findall(r'data-bassin="([a-z]+)"', med), re.findall(r'data-bassin="([a-z]+)"', self.PAGE))

    def test_carte_de_zone_sur_le_fond_de_son_bassin(self):
        """D109 : des escales sur plusieurs archives de groupe prennent le fond de leur bassin, pas celui des Antilles."""
        self.assertIn('data-zone-fond="/assets/carte/mediterranee.pmtiles"', FICHIERS["fr/france/corse/index.html"])

    def test_legende_de_zone_traduite(self):
        """Recette du 15/12 (D112) : la légende de la carte de zone et son indication sont traduites ; l'indication a sa ligne."""
        fr, en = FICHIERS["fr/martinique/cote-sud/index.html"], FICHIERS["en/martinique/cote-sud/index.html"]
        self.assertIn('<li><span class="n-repere n-repere--legende">', fr)
        self.assertIn('<span class="z-legende__aide">Touchez un repère pour ouvrir sa fiche</span>', fr)
        self.assertIn('<span class="z-legende__aide">Tap a marker to open its page</span>', en)
        self.assertIn("Fishing harbour", en)  # « Port de pêche » de la légende de la Côte sud
        self.assertNotIn("touchez un repère", en)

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
        # D114 : de loin, les destinations des régions du bassin ; une zone seule de son pays dans la région porte le nom (Floride,
        # Bretagne, Açores, Baléares), plusieurs zones d'un pays portent le sien (Portugal) ou celui de la région quand elle est à lui
        # seul (Maroc atlantique) ; le nom d'un pays n'est plus posé au milieu de l'océan, ni répété d'un bassin à l'autre.
        self.assertEqual([(z["n"], z["nv"]) for z in zones if z["u"] == "/fr/etats-unis/floride/"], [("Floride", "seul")])
        self.assertEqual([z for z in zones if z["u"] == "/fr/etats-unis/"], [])
        atlantique = json.loads(FICHIERS["assets/zones-atlantique.json"])
        loin = {z["u"]: z for z in atlantique if z["nv"] in ("pays", "seul")}
        self.assertEqual({(u, z["n"]) for u, z in loin.items()},
                         {("/fr/royaume-uni/", "Royaume-Uni"), ("/fr/irlande/", "Irlande"), ("/fr/france/bretagne/", "Bretagne"),
                          ("/fr/espagne/galice/", "Galice"), ("/fr/portugal/", "Portugal"), ("/fr/portugal/acores/", "Açores"),
                          ("/fr/espagne/iles-canaries/", "Îles Canaries"), ("/fr/maroc/cote-atlantique-du-maroc/", "Côte atlantique du Maroc"), ("/fr/cap-vert/", "Cap-Vert"),
                          ("/fr/guernesey/", "Guernesey"), ("/fr/jersey/", "Jersey"), ("/fr/france/", "Côte atlantique française"),
                          ("/fr/espagne/", "Côte cantabrique"), ("/fr/portugal/madere/", "Madère")})  # D122
        self.assertEqual(loin["/fr/france/bretagne/"]["nv"], "seul")  # nommée de loin comme un pays, de près comme une île
        self.assertTrue(36.9 < loin["/fr/portugal/"]["ce"][0] < 42 and -10 < loin["/fr/portugal/"]["ce"][1] < -7, loin["/fr/portugal/"])  # le continent, pas l'océan
        self.assertEqual([z["n"] for z in atlantique if z["u"] == "/fr/portugal/algarve/"], ["Algarve"])  # les régions du Portugal, de près
        mediterranee = json.loads(FICHIERS["assets/zones-mediterranee.json"])
        self.assertEqual({z["n"] for z in mediterranee if z["nv"] in ("pays", "seul")},
                         {"Corse", "Provence-Alpes-Côte d’Azur", "Occitanie", "Espagne méditerranéenne", "Îles Baléares", "Italie tyrrhénienne", "Turquie", "Côte méditerranéenne du Maroc",
                          "Sardaigne et Sicile", "Monaco", "Gibraltar", "Malte", "Slovénie", "Croatie", "Monténégro", "Albanie", "Grèce", "Chypre", "Tunisie"})  # D122 ; Chypre et Tunisie (recherche du 17/12)
        en = json.loads(FICHIERS["assets/zones.en.json"])
        self.assertEqual([z["u"] for z in en if z["n"] == "Grenada"], ["/en/grenada/", "/en/grenada/"])
        self.assertNotIn("/fr/", FICHIERS["assets/zones.en.json"])

    def test_scripts_sans_ressource_exterieure(self):
        """Aucun script du site ne charge rien hors du site (CLAUDE.md §4) : ne restent que des liens et des adresses ouvertes au
        clic (attribution OpenStreetMap et Protomaps, réseaux, licences des photos, vidéos YouTube et leurs vignettes)."""
        autorises = {"www.openstreetmap.org", "protomaps.com", "creativecommons.org", "www.youtube.com", "www.youtube-nocookie.com", "i.ytimg.com"}
        autorises |= {re.match(r"https://([^/]+)", u).group(1) for u in RESEAUX}
        autorises.add("www.exemple.com")  # exemple de saisie dans un message d'erreur de compte.js, jamais chargé
        autorises.add("www.googletagmanager.com")  # D078 : gtag.js, chargé par mesure.js après « Accepter » seulement
        scripts = {nom: texte for nom, texte in FICHIERS.items() if nom.startswith("assets/") and nom.endswith(".js")}
        self.assertIn("assets/carte-zones.js", scripts)
        self.assertEqual([n for n in scripts if re.match(r"assets/[a-z]{2}/", n)], [])  # D102 : plus de copie par langue
        for nom, texte in scripts.items():
            self.assertNotIn("cdn.jsdelivr.net", texte, nom)
            self.assertEqual(set(re.findall(r"https://([a-z0-9.-]+\.[a-z]{2,})", texte)) - autorises, set(), nom)


class Monetisation(unittest.TestCase):
    def test_offres_de_la_zone_seulement(self):
        self.assertEqual([o["categorie"] for o in page_lieu.offres(D, TYRREL, AFFILIATION)], ["bateau", "hebergement", "activites"])
        ailleurs = {"offres": [{"id": "x", "zones": ["BS"], "categorie": "bateau"}]}
        self.assertEqual(page_lieu.offres(D, TYRREL, ailleurs), [])

    def test_liens_affilies_signales(self):
        """Le bloc n'est plus affiché (D041) ; s'il revient, chaque lien reste `rel="sponsored"` et marqué « Lien affilié »."""
        html = page_lieu.bloc_affiliation(page_lieu.offres(D, TYRREL, AFFILIATION), "Grenadines", composants.typo(AFFILIATION["mention"]))
        liens = re.findall(r'<a [^>]*href="/go/[^"]+"[^>]*>', html)
        self.assertEqual(len(liens), 3)
        for lien in liens:
            self.assertIn('rel="sponsored noopener"', lien)
        self.assertEqual(html.count('<span class="s-offre__mention">Lien affilié</span>'), len(liens))
        self.assertIn(composants.typo(AFFILIATION["mention"]), html)

    def test_pas_d_affiliation_sur_la_fiche(self):
        """D041 : site gratuit, sans publicité ni affiliation pour l'instant."""
        for texte in ("/go/", 'class="s-affil"', "Lien affilié", "Préparer votre escale"):
            self.assertNotIn(texte, FICHE)

    def test_publicite_dans_l_apercu(self):
        emplacements = re.findall(r'data-pub="([^"]+)"', FICHE_LOCAL)
        self.assertEqual(sorted(emplacements), sorted(page_lieu.EMPLACEMENTS))
        self.assertLessEqual(len(emplacements), 3)
        self.assertEqual(FICHE_LOCAL.count('<p class="s-pub__mention">Publicité</p>'), len(emplacements))
        principal = FICHE_LOCAL[FICHE_LOCAL.index('<div class="l-principal">'):]
        self.assertGreater(principal.index("data-pub="), principal.index('id="t-services"'))  # jamais avant règles et mouillage
        if (page_lieu.METEO / "grenade/carriacou/tyrrel-bay.json").exists():  # l'aperçu n'a la météo qu'avec data/meteo/ (hors Git)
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


class PagesFixes(unittest.TestCase):
    """D039 : qui sommes-nous et contact, pages sans données, dans le plan du site."""

    def test_qui_sommes_nous(self):
        page = FICHIERS["fr/qui-sommes-nous/index.html"]
        self.assertIn("<title>Qui sommes-nous | Portolea</title>", page)
        self.assertEqual(len(re.findall(r"<h1[ >]", page)), 1)
        # La signature mène au LinkedIn du fondateur ; ni son père ni sa société (fondateur, 02/12 : « fils à papa »)
        self.assertIn('<p class="i-fondateur__signature"><a href="https://www.linkedin.com/in/benoit-bouffard-19587b1b/" target="_blank" rel="noopener" aria-label="Benoit Bouffard sur LinkedIn">Benoit</a></p>', page)
        for absent in ("Star Voyage", "mon père", "société de location"):
            self.assertNotIn(absent, page)
        self.assertIn('href="/fr/avertissement/"', page)
        self.assertIn('href="/fr/contact/"', page)
        self.assertIn('href="/fr/credits/"', page)
        self.assertEqual(re.findall(r'src="/assets/photos-fondateur/fondateur-\d\.webp"', page), ['src="/assets/photos-fondateur/fondateur-2.webp"'])  # une seule photo
        self.assertEqual(re.findall(r'href="(https://www\.youtube\.com/[^"]+)"', page), [RESEAUX[2]] * 2)  # vidéos retirées : seule la chaîne Portolea
        self.assertIn('<ul class="s-pied__reseaux i-reseaux" aria-label="Suivre Portolea">', page)
        for reseau in RESEAUX:
            self.assertEqual(page.count(f'href="{reseau}"'), 2)  # bloc « Prenez part » + pied de page
        chiffres = dict(re.findall(r"<dt>([^<]+)</dt><dd>(\d+)</dd>", page))
        self.assertEqual(set(chiffres), {"fiches d’escale", "pays et territoires", "photos créditées", "vidéos"})
        redigees = {json.loads((build.ICI / "contenu/lieux" / f"{nom}.json").read_text(encoding="utf-8"))["lieu"] for nom in build.fiches()}
        self.assertEqual(int(chiffres["fiches d’escale"]), len(redigees) + len(fiche_auto.escales(donnees.charger(), redigees)))
        self.assertGreater(int(chiffres["pays et territoires"]), 20)
        self.assertGreater(int(chiffres["photos créditées"]), 100)

    def test_formulaire_de_contact(self):
        page = FICHIERS["fr/contact/index.html"]
        form = re.search(r'<form class="i-form"[^>]*>', page).group(0)
        self.assertIn('action="/api/contact"', form)
        self.assertIn('method="post"', form)
        for champ in ("email", "message"):
            self.assertRegex(page, rf'<(input|textarea)[^>]* name="{champ}"[^>]* required')
        sujets = re.findall(r'<option value="([^"]+)"', page)
        fonction = (build.RACINE / "functions/api/contact.js").read_text(encoding="utf-8")
        self.assertIn("new Set(['" + "', '".join(sujets) + "'])", fonction)  # mêmes sujets des deux côtés
        self.assertIn('name="site" tabindex="-1"', page)  # champ piège
        for ancre in ("envoye", "erreur"):  # retours de la fonction, affichés par :target
            self.assertIn(f'id="{ancre}"', page)
            self.assertIn(f"/fr/contact/#${{ancre}}", fonction)

    def test_plan_du_site(self):
        for url in ("/fr/qui-sommes-nous/", "/fr/contact/", "/fr/conditions/", "/fr/confidentialite/", "/fr/mentions-legales/"):
            self.assertIn(f"<loc>{build.SITE_URL}{url}</loc>", FICHIERS["sitemap-fr.xml"])

    def test_pages_legales(self):
        """D061 : conditions et confidentialité existent, portent la version acceptée à l'inscription, la licence sur les
        contributions, l'avertissement de navigation et l'ancre #suppression ; le pied et l'inscription y mènent."""
        import page_compte
        conditions, confidentialite = FICHIERS["fr/conditions/index.html"], FICHIERS["fr/confidentialite/index.html"]
        mentions = FICHIERS["fr/mentions-legales/index.html"]
        self.assertIn("<title>Conditions d’utilisation | Portolea</title>", conditions)
        for page in (conditions, confidentialite):
            self.assertIn(f"Version {page_compte.CGU_VERSION}", page)
            self.assertNotIn("{{", page)
        self.assertIn('id="licence"', conditions)
        licence = re.search(r'id="licence".*?<h2', conditions, re.S).group(0)
        for mot in ("non exclusive", "gratuite", "afficher", "traduire", "reproduire"):
            self.assertIn(mot, licence)
        self.assertIn("être l’auteur du texte et des photos", conditions)
        self.assertIn("sans nom d’auteur", licence)  # photos de membres sans crédit (fondateur, 26/11)
        self.assertNotIn("credit", (build.ICI / "assets/avis.js").read_text(encoding="utf-8"))
        self.assertIn("ne sont pas destinées à la navigation", conditions)
        self.assertIn('href="/fr/avertissement/"', conditions)
        self.assertIn("15 ans", conditions)
        self.assertIn('id="signaler"', conditions)  # DSA : notification et action
        self.assertIn('id="suppression"', confidentialite)
        self.assertIn("un an", confidentialite)  # messages de contact, functions/api/contact.js
        self.assertIn("CNIL", confidentialite)
        for prestataire in ("Supabase", "Cloudflare", "Resend", "YouTube"):
            self.assertIn(prestataire, confidentialite)
        self.assertIn('href="/fr/confidentialite/#suppression"', conditions)
        self.assertNotIn('class="g-a-completer"', mentions)  # D082 : éditeur non professionnel, hébergeurs nommés
        self.assertIn("Cloudflare, Inc.", mentions)
        pied = re.search(r'<footer class="s-pied">.*?</footer>', PAGE, re.S).group(0)
        for url in ("/fr/conditions/", "/fr/confidentialite/", "/fr/mentions-legales/"):
            self.assertIn(f'href="{url}"', pied)
            self.assertIn(url.strip("/") + "/index.html", FICHIERS)
        self.assertIn('href="/fr/conditions/#licence"', FICHE)  # rappel près de l'envoi d'un avis et des photos
        self.assertIn("En publiant, vous confirmez être l’auteur de ces contenus", FICHE)


class Marque(unittest.TestCase):
    """D050 : symbole, favicon et baseline traduite."""

    def test_favicons(self):
        for lien in ('<link rel="icon" href="/assets/marque/favicon.ico" sizes="48x48">',
                     '<link rel="icon" href="/assets/marque/portolea-symbole.svg" type="image/svg+xml">',
                     '<link rel="apple-touch-icon" href="/assets/marque/apple-touch-icon.png">'):
            self.assertIn(lien, PAGE)
        for nom in ("favicon.ico", "portolea-symbole.svg", "apple-touch-icon.png"):
            self.assertIn(f"assets/marque/{nom}", build.binaires())

    def test_logo_et_baseline(self):
        entete = re.search(r'<header class="s-entete">(.*?)</header>', PAGE, re.S).group(1)
        self.assertIn('<img class="s-marque__symbole" src="/assets/marque/portolea-symbole.svg" width="36" height="36" alt="">', entete)
        self.assertIn('<small class="s-marque__baseline">Chaque mouillage, cartographié ensemble</small>', entete)
        self.assertIn("<p>Chaque mouillage, cartographié ensemble</p>", PAGE)  # pied de page
        self.assertIn('src="data:image/svg+xml;base64,', LOCAL)  # aperçu sans fichier à côté

    def test_baseline_anglaise(self):
        marque = re.search(r'<a class="s-marque".*?</a>', PAGE, re.S).group(0)
        tr = i18n.Traducteur("en")
        self.assertIn('<small class="s-marque__baseline">Every Anchorage, Mapped Together</small>',
                      tr.html(f'<html lang="fr"><body>{marque}<p>Chaque mouillage, cartographié ensemble</p></body></html>'))
        self.assertEqual(tr.manquants, {})


class Robots(unittest.TestCase):
    def test_robots_et_plan_du_site(self):
        self.assertIn(f"Sitemap: {build.SITE_URL}/sitemap.xml", FICHIERS["robots.txt"])
        self.assertIn("Disallow: /apercu/", FICHIERS["robots.txt"])
        for page in (PAGE, FICHE):
            canonique = re.search(r'<link rel="canonical" href="([^"]+)"', page).group(1)
            self.assertIn(f"<loc>{canonique}</loc>", FICHIERS["sitemap-fr.xml"])  # D043 : un sitemap par langue

    def test_pages_de_destination(self):
        """Chaque pays, île et archipel a sa page, et aucun lien de fil d'Ariane ne mène à une page absente."""
        for z in D["zones"]:
            if z["pays"] in donnees.HORS_ACCUEIL:
                continue
            self.assertIn(D["chemins"][z["ext_key"]].strip("/") + "/index.html", FICHIERS)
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
        lignes = FICHIERS["_redirects"].splitlines()
        fixes = [l for l in lignes if "*" not in l.split()[0]]  # limites de Cloudflare Pages : 2 000 fixes, 100 avec « * »
        self.assertLessEqual(len(fixes), 2000)  # les 301 D124 passent avant les 302 des pages omises
        self.assertLessEqual(len(lignes) - len(fixes), 100)
        self.assertEqual(lignes[:len(fixes)], fixes)  # toutes les fixes d'abord : après une « * », Cloudflare les compte en dynamiques (limite 100)
        self.assertIn("/fr/croatie/comitat-de-zadar/ /fr/croatie/dalmatie-du-nord/ 301", lignes)  # D128
        self.assertIn("/fr/croatie/comitat-de-sibenik-knin/ /fr/croatie/dalmatie-du-nord/ 301", lignes)  # D128, zone fusionnée
        self.assertIn("Choose your language", FICHIERS["index.html"])
        self.assertIn("X-Robots-Tag: noindex", FICHIERS["_headers"])  # domaine pas encore choisi
        self.assertEqual(re.findall(r"(?m)^/\*$", FICHIERS["_headers"]), ["/*"])  # un seul bloc `/*` : Pages ne garde que le dernier
        self.assertIn("Cette page n’existe pas encore", FICHIERS["404.html"])
        self.assertNotIn("404", FICHIERS["sitemap-fr.xml"])
        self.assertFalse(any(c.startswith("apercu/404") for c in FICHIERS))

    def test_resume_pour_ia(self):
        texte = FICHIERS["fr/llms.txt"]  # D043 : la racine porte la version anglaise dès qu'elle existe
        self.assertTrue(texte.startswith("# Portolea\n\n> "))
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
            self.assertIn("window.PORTOLEA_INDEX = [", page)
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
        self.assertIn('<a href="accueil.html">Portolea</a>', FICHE_LOCAL)  # fil d'Ariane
        self.assertIn(f'href="{URL_FICHE}"', PAGE)  # le site publié garde ses vraies adresses

    def test_fiche_sans_fichier_externe(self):
        self.assertTrue(FICHE_LOCAL.startswith("<!doctype html>\n<html lang=\"fr\">"))
        self.assertFalse(re.search(r"<!doctype|<(?:html|head|body)[\s>]", FICHE_ARTIFACT, re.I))
        self.assertIn("<title>Fiche Tyrrel Bay</title>", FICHE_ARTIFACT[:400])
        for page in (FICHE_LOCAL, FICHE_ARTIFACT):
            self.assertIn("<style>", page)
            self.assertFalse(re.search(r'(?:src|href)="/assets/', page))
            self.assertNotIn("window.PORTOLEA_INDEX = ", page)  # la fiche n'embarque pas l'index de recherche
            self.assertNotIn("{{", page)


class Recherche(unittest.TestCase):
    def test_index(self):
        index = donnees.index_recherche(D)
        for item in index:
            self.assertTrue(item["n"] and item["s"] and item["u"].startswith("/fr/") and item["t"] in ("zone", "mouillage", "port", "chantier", "repere"))
        zones = [i["u"] for i in index if i["t"] == "zone"]
        self.assertEqual(len(zones), len(set(zones)))
        self.assertTrue(any("la" in i for i in index))
        escales = [i for i in index if i["t"] in ("mouillage", "port") and "la" in i]
        self.assertGreaterEqual(len(escales), 500)
        for i in escales:  # la carte du monde pose chaque escale avec son repère (D112) ; sa famille suit les attributs,
            self.assertIn(i["r"], reperes_carte.CLES)  # pas le type (D115 : un port « sur bouées », un mouillage « à quai »)
        self.assertFalse(any("r" in i for i in index if i["t"] in ("zone", "chantier", "repere")))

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
            self.assertTrue(set(z["lg"]) <= {"EN", "FR", "ES", "NL", "PT", "IT", "TR", "ID", "GR", "HR", "SI", "AL", "ME", "MT", "MG", "TH", "MY"}
                            and set(z["lg"]) <= drapeaux, z)  # D114, D122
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
                   "global.window = {portolea: {}, PORTOLEA_INDEX: index, alert: () => {}};"
                   "const page = {hasAttribute: () => false, classList: {add: () => {}}, querySelector: () => null, querySelectorAll: () => [], addEventListener: () => {}};"
                   "global.document = {documentElement: {lang: 'fr'}, querySelector: s => s === '.s-page' ? page : null};"
                   "eval(source);"
                   "const R = window.portolea.recherche, f = x => x.f === 1;"
                   "R.charger().then(() => console.log(JSON.stringify(requetes.map(q => { const p = R.coordonnees(q);"
                   "  return p ? [p.la, p.lo, R.proches(p, f, 1)[0].x.n] : R.chercher(q, f).map(x => [x.n, x.s, x.g || []]); }))));")
        entree = json.dumps([json.loads(FICHIERS["assets/recherche.json"]), avec_noyau(FICHIERS["assets/recherche.js"]), requetes])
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
                         "14°28.5'N 61°05'W", "N12 27.5 W061 29.2", "12,45 ; -61,48", "14.47 61.08"])
        self.assertEqual([r[q][0][0] for q in ("grenada", "curazao", "bvi")], ["Grenade", "Curaçao", "Îles Vierges britanniques"])
        self.assertTrue(all("Grenade" in ou for _, ou, _ in r["anchorage grenada"][:5]))  # autres noms du pays, pour ses lieux
        self.assertEqual(r["saint lucia"][0][0], "Sainte-Lucie")  # saint = sainte (synonymes de toutes les langues)
        self.assertEqual(r["bahia honda"][0][0], "Bahia Honda Key")
        for nom, ou, usages in r["snorkeling martinique"]:
            self.assertTrue("Martinique" in ou and "snorkeling" in usages, nom)
        self.assertTrue(r["gazole grenadines"] and all("gazole" in g and "Grenadines" in s for _, s, g in r["gazole grenadines"]))
        self.assertAlmostEqual(r["14°28.5'N 61°05'W"][0], 14.475)
        self.assertAlmostEqual(r["14°28.5'N 61°05'W"][1], -61.08333, places=4)
        # À W061 29, la marina de Tyrell Bay (placée le 13/12) est aussi proche que le mouillage : point pris dans la baie
        self.assertEqual(r["N12 27.5 W061 29.2"][2], "Tyrrel Bay")
        self.assertEqual(r["12,45 ; -61,48"][2], "Tyrrel Bay")  # virgule décimale
        self.assertEqual(r["14.47 61.08"][:2], [14.47, -61.08])  # sans signe ni lettre : nord et ouest (Antilles)

    def test_index_enrichi(self):
        index = json.loads(FICHIERS["assets/recherche.json"])
        self.assertEqual(sorted(i["ph"] for i in index if "ph" in i), [1, 2, 3, 4, 5])  # îles phares de l'accueil, champ vide
        tyrrel = next(i for i in index if i["u"] == URL_FICHE)
        self.assertIsInstance(tyrrel["q"], float)  # Portolea score : départage à égalité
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
        self.assertNotIn("Disallow: /fr/recherche/", FICHIERS["robots.txt"])  # le moteur doit lire le noindex
        self.assertIn('<meta name="robots" content="noindex, follow">', page)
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
        self.assertEqual(len(self.ESCALES), 2107)  # 31/12 : Careenage (Barbade) archivé, doublon de The Careenage ; 30/12 : audit des mouillages des Caraïbes validé par le fondateur, 9 fiches archivées et 11 passées en repère ; 23/12 : Trouville-sur-Mer ajoutée, séparée de Deauville ; 22/12 : Linton Bay et Portobelo (côte de Colón, Panama, retours Facebook) ; 22/12 : main (côte atlantique française, Méditerranée orientale) + 75 mouillages de Croatie et d’Occitanie (recherche du 18/12) ; 224 escales de Crète, Grèce, Chypre, Malte, Tunisie, Slovénie, Monténégro et Albanie (recherche du 17/12, 31 doublons de D122 écartés) ; 585 escales OpenStreetMap validées par le fondateur (D122, 16/12, Caen et La Roche-Bernard écartées le 17/12), 68 de Bretagne nord, du Cotentin et des îles Anglo-Normandes (17/12) ; 184 escales de l'Atlantique, de la Méditerranée élargie, de l'océan Indien et du Pacifique (D112, 15/12) ; 13 escales de San Blas, Panama (D110, 15/12) ; Clifton – Bougainvilla Dock (Union Island) ajouté (15/12) ; 39 escales de Corse et de la Côte d'Azur (D109, 15/12) ; doublon OSM de Marina Casa de Campo archivé, Tyrell Bay Marina placée (13/12) ; 48 îles sans escale pourvues (D084, 03/12) ; The Baths (Virgin Gorda) ajoutée (D084, 03/12) ; osm/w375459494 archivé par le fondateur dans l'admin en ligne (28/11) ; lieux archivés par le fondateur dans l'admin (27/11, Guadeloupe surtout, Sainte-Luce) ; Privateer Bay (Norman Island) ajoutée par le fondateur (26/11) ; D047 (25/11) ; Anse Mabouyas retirée (interdit), Tobago Cays, Palm Island et PSV en mouillages (25/11) : repères de baie requalifiés, escales OpenStreetMap ; 292 la veille ; Salt Whistle Bay et Petite Martinique placées (D040)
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
        etof = page_lieu.etoffee(fiche_auto.construire(D, lieu := next(x for x in D["lieux"] if x["ext_key"] == cle), [], [], []), lieu,
                                 D["par_cle"][lieu["zone_key"]]["nom"])  # D131 : le texte étoffé passe devant
        attendu = etof["texte"].split("\n\n")[0][:60] if etof else "Rade au fond de sable, où l’on mouille à l’ancre par mer calme seulement"
        self.assertIn(attendu, section(carbet, "t-mouillage"))
        self.assertNotIn('class="l-bref__resume"', carbet)
        self.assertIn("Zone réglementée : ", carbet)  # les critères restent tirés du guide ; la phrase est réécrite (D036)

    def test_guide_d_un_autre_bassin(self):
        """D114 : data/raw/<bassin>/guides/<guide>.md donne son passage à l'escale <jeu_guides>/<guide>/<escale>."""
        cle = "pacifique-guides/fidji/Port Denarau"
        self.assertEqual([t for t, _ in fiche_auto.passages()[cle]["colonnes"]],
                         ["Amarrage, accès et formalités", "Services et chantier", "À terre"])
        page = self.page(D["lieux_par_cle"][cle])
        self.assertIn("port d’entrée officiel", section(page, "t-mouillage"))
        self.assertIn("travelift de 30", section(page, "t-services"))
        self.assertNotIn("denaraumarina.com/arriving", page)  # la provenance reste interne
        self.assertNotIn("Une marina de Viti Levu", page)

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
        self.assertIn('aria-label="Le port en bref"', bref)  # D052 : pictos du référentiel port, plus de bandeau des cinq services
        self.assertIn('<span class="l-picto__nom">Places</span><span class="l-picto__valeur">580 places', bref)  # chiffre du guide, puis l'amarrage (D059)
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
        voir = section(dinner, "t-voir") if 'aria-labelledby="t-voir"' in dinner else None  # vidéos : validées (videos-escales.json) ; D131 : seule l'histoire ou son renvoi
        self.assertTrue(voir is None or (("l-renvoi" in voir or "Histoire</h3>" in voir) and "lucide" not in voir), (voir or "")[:300])
        self.assertNotIn('href="#voir"', dinner)  # le sommaire ne mène qu'aux sections présentes
        for presente in ("t-mouillage", "t-services", "t-proximite", "t-questions"):
            self.assertIn(f'id="{presente}"', dinner)

    def test_titres_et_descriptions_courts(self):
        for lieu in self.ESCALES:
            page = self.page(lieu)
            titre = re.search(r"<title>([^<]*)</title>", page).group(1)
            description = re.search(r'<meta name="description" content="([^"]*)"', page).group(1)
            self.assertLessEqual(len(html.unescape(titre)), 60, titre)  # texte affiché (deux apostrophes : Port du Château-d'Oléron (Île d'Oléron))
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
        self.assertIn("<bdi>Une chaîne</bdi> · ", contenu)
        self.assertIn("4:13", contenu)
        self.assertNotIn("<iframe", contenu)
        self.assertEqual(contenu.count('<dialog class="l-lecteur"'), 1)  # une seule fenêtre de lecture, remplie au clic

    def test_bouton_reserver_une_place(self):
        """D061 : un port dont l'exploitant a un formulaire de réservation en ligne (data/review/reservations-ports.csv) porte
        « Réserver une place » sous le fait Réservation de « Le port », qui dit alors « En ligne » (lien dans un nouvel onglet) ;
        sans adresse, rien ; jamais sur un mouillage ni dans la barre de droite (fondateur, 26/11)."""
        import fiche_auto
        port = next(x for x in self.ESCALES if x["nom"] == "Dinner Key Marina")
        url = "https://www.example.com/reservations/"
        nom, fiche = fiche_auto.nom_fiche(D, port), fiche_auto.construire(D, port, [], [], [])
        with mock.patch.object(page_lieu, "reservations_ports", return_value={port["ext_key"]: url}):
            page = page_lieu.construire(D, nom, fiche, apercu=False)["contenu"]
        ligne = re.search(r'<div class="n-attributs__avec-action"><dt>Réservation</dt><dd>(.*?)</dd></div>', section(page, "t-mouillage"), re.S).group(1)
        self.assertTrue(ligne.startswith('En ligne<a class="n-btn n-btn--primaire n-attributs__action" '  # le référentiel disait téléphone
                                         f'href="{url}" rel="noopener nofollow" target="_blank" data-sortie="reservation"><svg'), ligne)  # D119
        self.assertIn("Réserver une place</a>", ligne)
        self.assertNotIn("Réserver une place", section(page, "t-bref"))
        with mock.patch.object(page_lieu, "reservations_ports", return_value={}):
            sans = page_lieu.construire(D, nom, fiche, apercu=False)["contenu"]
        self.assertNotIn("Réserver une place", sans)
        self.assertNotIn("Réserver une place", FICHE)  # Tyrrel Bay, mouillage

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

    def test_balisage_des_mouillages(self):
        """27/11 : la carte d'un mouillage dessine le balisage et le chenal d'etl/plan_port.py, sans ouvrages ni bouton « Plan du port » ;
        sans marque, rien."""
        import fiche_auto
        lieu = next(x for x in FichesAuto.ESCALES if x["type"] == "mouillage")
        nom, fiche = fiche_auto.nom_fiche(D, lieu), fiche_auto.construire(D, lieu, [], [], [])
        marque = {"type": "node", "id": 1, "lat": lieu["lat"], "lon": lieu["lon"] + 0.001,
                  "tags": {"seamark:type": "buoy_lateral", "seamark:buoy_lateral:category": "port"}}
        ponton = {"type": "way", "id": 2, "tags": {"man_made": "pier"},
                  "geometry": [{"lat": lieu["lat"], "lon": lieu["lon"]}, {"lat": lieu["lat"] + 0.001, "lon": lieu["lon"]}]}
        with mock.patch.object(page_lieu, "objets_plan", return_value=[marque, ponton]):
            carte = section(page_lieu.construire(D, nom, fiche, apercu=False)["contenu"], "t-carte")
        self.assertIn('class="l-carte__plan"', carte)
        self.assertIn(page_lieu.LATERALES["green"], carte)
        self.assertIn("Balisage indicatif", carte)
        self.assertNotIn("Pontons", carte)
        self.assertNotIn("data-plan=", carte)
        with mock.patch.object(page_lieu, "objets_plan", return_value=[ponton]):
            self.assertNotIn("l-carte__plan", page_lieu.construire(D, nom, fiche, apercu=False)["contenu"])

    def test_courses_sur_commande(self):
        """D062 : la fiche d'une escale, port ou mouillage, ferme « À terre » sur les courses livrées à bord et les drives d'avitaillement.csv,
        avec le délai de commande et le lien vers le site du service ; un service non vérifié n'y est pas ; rien sans service."""
        import fiche_auto
        import passages
        port = next(x for x in FichesAuto.ESCALES if x["nom"] == "Dinner Key Marina")
        nom, fiche = fiche_auto.nom_fiche(D, port), fiche_auto.construire(D, port, [], [], [])
        livre = {"lieu": port["ext_key"], "type": "livraison", "nom": "Avitailleur du quai", "horaires": "", "delai": "3 jours avant",
                 "fiabilite": "officiel", "note": "Courses rangées à bord ; paiement à la livraison", "site": "https://www.example.com/courses/"}
        lignes = [livre, {**livre, "type": "drive", "nom": "Magasin du port", "horaires": "lun-sam 8 h-20 h", "delai": "", "fiabilite": "pratique",
                          "note": "", "site": ""},
                  {**livre, "nom": "Service non vérifié", "fiabilite": "non_verifie"}, {**livre, "type": "supermarche", "nom": "Supermarché du port"}]
        with mock.patch.object(passages, "avitaillement", return_value=lignes):
            terre = section(page_lieu.construire(D, nom, fiche, apercu=False)["contenu"], "t-terre")
        bloc = terre[terre.index('<div class="l-documents"><h3 class="t-h3">Courses sur commande</h3>'):]
        self.assertTrue(bloc.endswith("</ul></div></section>"), bloc)  # la dernière chose dite « À terre »
        self.assertIn("<span><strong>Courses livrées</strong> Avitailleur du quai, à commander 3 jours avant. Courses rangées à bord ; paiement "
                      'à la livraison. <a href="https://www.example.com/courses/" rel="noopener nofollow" target="_blank">Voir le site</a></span>', bloc)
        self.assertIn("<span><strong>Drive</strong> Magasin du port (lun-sam 8 h-20 h)</span>", bloc)
        self.assertEqual(bloc.count("<li>"), 2)  # ni le service non vérifié, ni le supermarché
        with mock.patch.object(passages, "avitaillement", return_value=[]):
            self.assertNotIn("Courses sur commande", page_lieu.construire(D, nom, fiche, apercu=False)["contenu"])
        connus = {r["lieu"] for r in passages.avitaillement() if r["type"] in page_lieu.COURSES and r["fiabilite"] != "non_verifie"}
        for lieu in FichesAuto.ESCALES:  # sur le site assemblé : les escales qui ont un service, mouillages compris, elles seules
            self.assertEqual("Courses sur commande</h3>" in FichesAuto.page(None, lieu), lieu["ext_key"] in connus, lieu["nom"])

    def test_fiches_de_port(self):
        """D052 : un port a son Portolea score et ses pictos (installation, places, bateaux, eau, sanitaires, wifi, électricité, carburant,
        VHF, prix) dans « En bref », à la place du bandeau des cinq services ; ses pastilles avant la note ; ses services par catégorie."""
        ports = [x for x in FichesAuto.ESCALES if x["type"] == "port_marina"]
        for lieu in ports:
            page = FichesAuto.page(None, lieu)
            bref = section(page, "t-bref")
            self.assertIn('class="l-score"', bref, lieu["nom"])
            self.assertTrue('class="l-pictos' in bref or "l-pictos__manque" in bref, lieu["nom"])
            self.assertNotIn('class="l-essentiel"', page)
            self.assertNotIn("Faites confirmer tarifs et services sur place", page)
            self.assertIn('data-genre="port"', page)
        marin = FichesAuto.page(None, next(x for x in ports if x["nom"] == "Le Marin, port de plaisance"))
        self.assertIn('<a href="tel:+596596748383">+596 596 74 83 83</a>', marin)  # dans le texte du guide (intro ou section)
        pictos = re.search(r'<ul class="l-pictos.*?</ul>', marin, re.S).group(0)
        self.assertIn('<span class="l-picto__nom">Places</span><span class="l-picto__valeur">830 places', pictos)  # D148 : « 200 visiteurs » venait de Noonsite
        self.assertIn('<span class="l-picto__nom">VHF</span><span class="l-picto__valeur">Canal 09</span>', pictos)
        self.assertIn('<span class="l-picto__nom">Carburant</span><span class="l-picto__valeur">Gazole</span>', pictos)  # la station du port ne vend pas d'essence (D148, 29/12)
        self.assertIn("Port d’entrée</span>", marin)
        self.assertIn('<li><strong>Au ponton</strong>&nbsp;: ', marin)
        self.assertIn('class="l-score__note"', marin)  # D057 : les critères de l'agent notent le port sans relecture
        aruba = FichesAuto.page(None, next(x for x in ports if x["nom"] == "Aruba Nautical Club"))  # port OpenStreetMap sans guide
        self.assertIn("Non renseigné&nbsp;: ", section(aruba, "t-bref"))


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


class PaysAPlusieursBassins(unittest.TestCase):
    """D114 : un pays à deux côtes (France, Espagne, Maroc) a une seule page, qui montre les zones de chaque bassin sous son nom."""

    @classmethod
    def setUpClass(cls):
        import classement
        import page_zone
        par_bassin = {b["cle"]: (donnees.vue(D, b), classement.VIDE) for b in donnees.bassin.tous()}
        cls.pages = []
        for v, r in par_bassin.values():
            cls.pages += page_zone.construire(v, set(D["chemins_lieux"].values()), r, par_bassin)

    def zones(self, relatif):
        c = next(p for p in self.pages if p["relatif"] == relatif)["contenu"]
        return re.findall(r'z-bassin">([^<]+)', c), re.findall(r'h-ile__nom"><a href="[^"]+">([^<]+)', c)

    def test_une_seule_page_par_chemin(self):
        relatifs = [p["relatif"] for p in self.pages]
        self.assertEqual(len(relatifs), len(set(relatifs)))

    def test_france_bretagne_et_corse(self):
        bassins, zones = self.zones("/fr/france/")
        self.assertEqual(bassins, ["Atlantique", "Méditerranée"])
        self.assertIn("Bretagne", zones)
        self.assertIn("Corse", zones)

    def test_espagne_deux_cotes(self):
        bassins, zones = self.zones("/fr/espagne/")
        self.assertEqual(bassins, ["Atlantique", "Méditerranée"])
        self.assertTrue({"Galice", "Îles Canaries", "Catalogne", "Îles Baléares"} <= set(zones))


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
        # La grille des fiches (D046, D054) : colonne de côté (carte d'identité : pavillon, monnaie… puis faits), puis la principale
        # (titre, parties, sans onglets)
        ordre = [c.index(x) for x in ('class="l-cote"', 'id="identite"', 'class="z-puces"', 'class="z-dl"', 'class="l-principal"',
                                      "<h1", 'id="decouvrir"', 'id="escales"', 'id="histoire"', 'id="arriver"', 'id="saison"')]
        self.assertEqual(ordre, sorted(ordre))
        self.assertNotIn('id="bref"', c)  # un seul bloc « Carte d'identité »
        self.assertNotIn("l-sommaire", c)
        self.assertNotIn("/fr/dominique/mouillages/", c)  # D046 : plus de lien vers les hubs depuis la page de zone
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


class Compte(unittest.TestCase):
    """Compte membre par un tiers (D038) : pages de connexion, d'inscription et espace membre."""
    CONNEXION = FICHIERS["fr/compte/connexion/index.html"]
    INSCRIPTION = FICHIERS["fr/compte/inscription/index.html"]
    ESPACE = FICHIERS["fr/compte/index.html"]

    def test_pages_hors_moteurs(self):
        self.assertNotIn("Disallow: /fr/compte/", FICHIERS["robots.txt"])  # le moteur doit lire le noindex
        for page in (self.CONNEXION, self.INSCRIPTION, self.ESPACE):
            self.assertIn('<meta name="robots" content="noindex, follow">', page)
            canonique = re.search(r'<link rel="canonical" href="([^"]+)"', page).group(1)
            self.assertNotIn(canonique, FICHIERS["sitemap.xml"])
            self.assertIn('<script src="/assets/compte.js?v=', page)
            self.assertRegex(page, r'<link rel="stylesheet" href="/assets/compte\.css\?v=[0-9a-f]{8}">')  # feuille propre, hors site.css
            self.assertNotIn("{{", page)
        self.assertNotIn(".k-", FICHIERS["assets/site.css"])
        self.assertLess(len(FICHIERS["assets/compte.css"].encode("utf-8")) / 1024, 9)  # 9 Ko depuis les cartes des lieux sauvegardés (13/12)
        self.assertFalse(any(c.startswith("apercu/compte") or c.startswith("apercu/connexion") for c in FICHIERS))

    def test_fournisseurs_tiers_seulement(self):
        """Trois boutons (Microsoft retiré le 03/12, pas de TikTok), aucun champ de mot de passe."""
        for page, verbe in ((self.CONNEXION, "Continuer avec"), (self.INSCRIPTION, "S’inscrire avec")):
            for nom in ("google", "facebook", "linkedin_oidc"):
                self.assertIn(f'data-fournisseur="{nom}"', page)
            self.assertEqual(page.count("k-tiers__logo"), 3)
            self.assertNotIn('data-fournisseur="azure"', page)
            self.assertNotIn("tiktok", page.lower())
            self.assertIn(f"{verbe} Google", page)
            self.assertNotIn('type="password"', page)
            self.assertNotIn('type="email"', page)
            self.assertNotIn('data-fournisseur="google" data-bientot', page)  # Google branché ; les autres selon .env
            self.assertIn("Nous recevons seulement votre adresse e-mail et votre nom", page)
        self.assertIn('href="/fr/compte/inscription/">Créer un compte</a>', self.CONNEXION)
        self.assertIn('href="/fr/compte/connexion/">Se connecter</a>', self.INSCRIPTION)

    def test_configuration_au_build(self):
        """Sans variables : démo (adresse vide) ; avec : adresse, clé publique et fournisseurs actifs posés sur la racine."""
        import page_compte
        with mock.patch.dict("os.environ", {"PORTOLEA_SUPABASE_URL": "", "PORTOLEA_SUPABASE_CLE": "", "PORTOLEA_FOURNISSEURS": ""}, clear=False):
            self.assertEqual(page_compte.configuration(), {"url": "", "cle": "", "fournisseurs": []})
        with mock.patch.dict("os.environ", {"PORTOLEA_SUPABASE_URL": "https://x.supabase.co", "PORTOLEA_SUPABASE_CLE": "cle-anon",
                                            "PORTOLEA_FOURNISSEURS": "google,tiktok,inconnu"}):  # inconnus écartés
            page = page_compte.page_connexion(page_compte.configuration())["contenu"]
        self.assertIn('data-supabase-url="https://x.supabase.co" data-supabase-cle="cle-anon" data-fournisseurs="google"', page)
        self.assertIn(f'data-cgu-version="{page_compte.CGU_VERSION}"', page)
        self.assertIn('data-fournisseur="google">', page)
        self.assertNotIn("tiktok", page.lower())
        self.assertIn('data-fournisseur="facebook" data-bientot="1"', page)
        with mock.patch.object(page_compte, "ENV", Path("/nulle/part/.env")), mock.patch.dict("os.environ", {}, clear=True):
            self.assertEqual(page_compte.configuration()["url"], "")  # ni variable ni .env : démo

    def test_consentement_a_la_finalisation(self):
        """Une seule case obligatoire : 15 ans, CGU et confidentialité (D097) ; annuler efface la connexion créée."""
        form = re.search(r'<form class="k-form" data-form-finaliser.*?</form>', self.ESPACE, re.S).group(0)
        self.assertIn('name="pseudo" type="text" minlength="3" maxlength="30"', form)
        self.assertIn('<input type="checkbox" name="cgu" required>', form)
        self.assertIn('href="/fr/conditions/"', form)
        self.assertIn('href="/fr/confidentialite/"', form)
        self.assertEqual(form.count('type="checkbox"'), 1)  # D097 : ni case d'âge à part, ni alerte e-mail (réglée dans « Mon profil »)
        self.assertIn("J’ai 15 ans ou plus", form)
        self.assertIn("data-annuler-inscription", form)
        self.assertNotIn("CGV", self.ESPACE)  # rien n'est vendu au membre

    def test_espace_membre(self):
        for onglet in ("apercu", "avis", "photos", "lieux", "itineraires", "bateaux", "suggestions", "profil", "connexions", "donnees"):
            self.assertIn(f'data-onglet="{onglet}"', self.ESPACE)
            self.assertIn(f'data-panneau="{onglet}"', self.ESPACE)
        self.assertNotIn('id="profil"', self.ESPACE)  # pas d'ancre : le navigateur ne saute pas au panneau
        self.assertIn('id="mb-tirant" name="tirant_m"', self.ESPACE)  # D120 : le tirant d'eau se saisit dans Mes bateaux
        for lg, nom in (("fr", "Français"), ("en", "English"), ("de", "Deutsch"), ("es", "Español"), ("pl", "Polski")):
            self.assertEqual(self.ESPACE.count(f'<option value="{lg}" translate="no">{nom}</option>'), 1)  # profil seul : l'inscription prend la langue du site (D097)
        self.assertIn("data-exporter", self.ESPACE)
        self.assertIn("data-supprimer-compte disabled", self.ESPACE)
        self.assertIn("membre supprimé", self.ESPACE)
        self.assertIn("data-deconnexion-partout", self.ESPACE)
        self.assertIn("Vous n’êtes pas connecté.", self.ESPACE)

    @unittest.skipUnless(shutil.which("node"), "node absent")
    def test_compte_js(self):
        """compte.js, lancé par node : sans configuration, la démo s'affiche ; règles du pseudo."""
        harnais = ("const [source, etat] = JSON.parse(require('fs').readFileSync(0, 'utf8'));"
                   "const attrs = {'data-compte': etat, 'data-supabase-url': '', 'data-supabase-cle': '', 'data-fournisseurs': '', 'data-cgu-version': '2026-11'};"
                   "const demo = {hidden: true}, erreur = {hidden: true, textContent: ''}, etats = [];"
                   "const racine = {getAttribute: k => attrs[k], addEventListener: () => {},"
                   "  querySelector: s => s === '.k-erreur' ? erreur : null,"
                   "  querySelectorAll: s => s === '.k-demo' ? [demo] : s === '[data-etat]' ? [{getAttribute: () => 'anonyme', set hidden(v) { etats.push(v); }}] : []};"
                   "global.window = {portolea: {dire: () => {}}, addEventListener: () => {}, alert: () => {}}; global.localStorage = {getItem: () => null};"
                   "global.location = {hash: '', pathname: '/fr/compte/'};"
                   "global.document = {documentElement: {lang: 'fr'}, querySelector: s => s === '.k-compte' ? racine : null};"
                   "eval(source);"
                   "console.log(JSON.stringify({demo: demo.hidden, erreur: erreur.textContent, etats,"
                   "  pseudos: ['Benoît B.', 'ab', 'Marin_des-Îles.2', 'x'.repeat(31), 'a<b>c'].map(window.portolea.compte.pseudoValide)}));")
        def lancer(etat):
            entree = json.dumps([avec_noyau(FICHIERS["assets/compte.js"]), etat])
            return json.loads(subprocess.run(["node", "-e", harnais], input=entree, capture_output=True, text=True, check=True).stdout)
        connexion = lancer("connexion")
        self.assertFalse(connexion["demo"])  # la démo est montrée
        self.assertEqual(connexion["pseudos"], [True, False, True, False, False])
        espace = lancer("espace")
        self.assertEqual(espace["etats"], [False])  # « Vous n'êtes pas connecté » montré
        self.assertIn("pas encore activée", espace["erreur"])

    @unittest.skipUnless(shutil.which("node"), "node absent")
    def test_retour_apres_liaison(self):
        """« #connexions#access_token=… » (retour de « Lier un compte ») : session gardée, ancre conservée, jetons effacés."""
        harnais = ("const [source, hash] = JSON.parse(require('fs').readFileSync(0, 'utf8'));"
                   "const attrs = {'data-compte': 'espace', 'data-supabase-url': 'https://x.supabase.co', 'data-supabase-cle': 'k',"
                   "  'data-fournisseurs': 'google', 'data-cgu-version': '2026-11'};"
                   "const stock = {}, adresses = [];"
                   "const racine = {getAttribute: k => attrs[k], addEventListener: () => {}, querySelector: () => null, querySelectorAll: () => []};"
                   "global.window = {addEventListener: () => {}, alert: () => {}};"
                   "global.localStorage = {getItem: k => stock[k] || null, setItem: (k, v) => { stock[k] = v; }, removeItem: k => { delete stock[k]; }};"
                   "global.sessionStorage = {getItem: () => null, setItem: () => {}, removeItem: () => {}};"
                   "global.history = {replaceState: (a, b, url) => adresses.push(url)};"
                   "global.location = {hash: hash, pathname: '/fr/compte/', origin: 'http://localhost:8000'};"
                   "global.fetch = () => new Promise(() => {});"
                   "global.document = {documentElement: {lang: 'fr'}, querySelector: s => s === '.k-compte' ? racine : null};"
                   "eval(source);"
                   "console.log(JSON.stringify({session: JSON.parse(stock['portolea.session'] || stock['nootic.session'] || 'null'), adresses}));")
        entree = json.dumps([avec_noyau(FICHIERS["assets/compte.js"]), "#connexions#access_token=abc&refresh_token=r&expires_in=3600"])
        sortie = json.loads(subprocess.run(["node", "-e", harnais], input=entree, capture_output=True, text=True, check=True).stdout)
        self.assertEqual(sortie["session"]["access_token"], "abc")
        self.assertEqual(sortie["session"]["refresh_token"], "r")
        self.assertIn("/fr/compte/#connexions", sortie["adresses"])

    def test_verifier_supabase(self):
        """Le rapport de site/verifier_supabase.py : projet injoignable, fournisseur manquant, migration absente, tout prêt."""
        import verifier_supabase as v
        config = {"url": "https://x.supabase.co", "cle": "k", "fournisseurs": ["google", "linkedin_oidc"]}
        lignes, ok = v.analyser(config, None, 0)
        self.assertFalse(ok)
        self.assertIn("ne répond pas", lignes[0])
        lignes, ok = v.analyser(config, {"external": {"google": True, "linkedin_oidc": False}, "disable_signup": False}, 404)
        self.assertFalse(ok)
        self.assertIn("✓ Google activé", lignes)
        self.assertTrue(any(l.startswith("✗ LinkedIn pas encore activé") for l in lignes))
        self.assertTrue(any("002_comptes.sql" in l for l in lignes))
        lignes, ok = v.analyser(config, {"external": {"google": True, "linkedin_oidc": True}}, 200)
        self.assertTrue(ok)
        self.assertNotIn("✗", "".join(lignes))


class CompteEntreprise(unittest.TestCase):
    """Compte entreprise et itinéraires partagés (D048) : migration 006, onglet « Mon entreprise », envoi du code, page /fr/i/."""
    MIGRATION = (ICI.parent.parent / "db/migrations/006_entreprises.sql").read_text(encoding="utf-8")
    ESPACE = FICHIERS["fr/compte/index.html"]
    PARTAGE = FICHIERS["fr/i/index.html"]
    TABLES = ("entreprises", "entreprise_membres", "invitations", "codes_verification", "itineraires", "partages")

    def test_migration_rls_et_droits(self):
        m = self.MIGRATION
        self.assertTrue(m.startswith("-- 006") and "BEGIN;" in m and m.rstrip().endswith("COMMIT;"))
        for table in self.TABLES:
            self.assertIn(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;", m)
        self.assertIn("REVOKE ALL ON " + ", ".join(self.TABLES) + " FROM anon, authenticated;", m)  # GRANT explicites ensuite
        self.assertNotRegex(m, r"GRANT [^;]*ON codes_verification")  # codes jamais lisibles depuis le site
        self.assertNotRegex(m, r"GRANT UPDATE \([^)]*(verifiee_le|email_verifie|verification)")  # la vérification ne s'écrit pas à la main
        self.assertIn("membre_id     uuid NOT NULL UNIQUE REFERENCES profils(id)", m)  # une entreprise par membre
        self.assertIn("GRANT EXECUTE ON FUNCTION demander_code(uuid, text) TO service_role;", m)
        self.assertNotRegex(re.search(r"GRANT EXECUTE ON FUNCTION domaine_grand_public.*?TO authenticated;", m, re.S).group(0), "demander_code")
        self.assertIn("GRANT EXECUTE ON FUNCTION itineraire_partage(text) TO anon;", m)
        # Haché seulement : codes et invitations ; 15 minutes et 5 essais
        self.assertIn("extensions.digest(e.id::text || ':' || code, 'sha256')", m)
        self.assertIn("extensions.digest(j, 'sha256')", m)
        self.assertIn("interval '15 minutes'", m)
        self.assertIn("c.essais >= 5", m)
        # Logos : PNG ou WebP, 1 Mo, jamais de SVG
        self.assertIn("('logos', 'logos', true, 1048576, ARRAY['image/png', 'image/webp'])", m)
        self.assertNotIn("image/svg", m)

    def test_partage_ne_renvoie_que_les_champs_publics(self):
        f = re.search(r"CREATE FUNCTION itineraire_partage.*?END \$\$;", self.MIGRATION, re.S).group(0)
        self.assertIn("revoque_le IS NULL AND (expire_le IS NULL OR expire_le > now())", f)
        self.assertIn("verifiee_le IS NOT NULL", f)  # marque seulement vérifiée
        cles = set(re.findall(r"'([a-z_]+)', [a-z]\.", f))
        self.assertEqual(cles, {"titre", "langue", "message", "resultat", "cree_le", "modifie_le", "expire_le", "nom", "logo_chemin",
                                "couleur_principale", "couleur_accent", "site_web", "telephone", "email_contact", "ville", "texte_accueil"})
        for prive in ("parametres", "auteur_id", "email_verifie", "jeton", "vues"):
            self.assertNotIn(f"'{prive}'", f)

    def test_domaines_grand_public(self):
        """La règle SQL (expression rationnelle, même syntaxe en Python ici) : messageries grand public refusées, sous-domaines d'entreprise acceptés."""
        motif = "".join(re.findall(r"'([^']*)'", re.search(r"SELECT lower\(p_domaine\) ~ \((.*?)\);", self.MIGRATION, re.S).group(1))).replace("\\\\", "\\")
        for d in ("gmail.com", "hotmail.fr", "outlook.com", "yahoo.fr", "icloud.com", "orange.fr", "wanadoo.fr", "live.co.uk", "gmx.de", "proton.me"):
            self.assertRegex(d, motif)
        for d in ("starvoyage.com", "mail.starvoyage.com", "web.loueur.fr", "sunsail.co.uk", "gmail.starvoyage.com"):
            self.assertNotRegex(d, motif)

    def test_onglet_mon_entreprise(self):
        e = self.ESPACE
        self.assertIn('data-onglet="entreprise"', e)
        for attr in ("data-form-creer-entreprise", "data-form-rejoindre", "data-ent=\"invitation\"", "data-form-marque", "data-form-code-envoyer",
                     "data-form-code-verifier", "data-equipe", "data-inviter", "data-quitter-entreprise", "data-supprimer-entreprise disabled"):
            self.assertIn(attr, e)
        self.assertIn('accept="image/png,image/webp"', e)
        self.assertNotIn("svg", re.search(r'<input class="k-fichier"[^>]*>', e).group(0))
        self.assertIn('name="texte_accueil" maxlength="300"', e)
        self.assertIn("les messageries grand public (Gmail, Outlook, Yahoo…) ne sont pas acceptées", e)
        self.assertIn('autocomplete="one-time-code"', e)

    def test_page_de_partage(self):
        p = self.PARTAGE
        self.assertIn("Informations indicatives, non destinées à la navigation.", p)  # écrit au build, pas par l'entreprise
        self.assertIn('Réalisé avec <a href="/fr/">Portolea</a>', p)
        for attr in ("data-imprimer", "data-gpx", "data-partager", "data-carte", 'href="/fr/compte/inscription/" data-invite-compte>Créer mon compte gratuit'):
            self.assertIn(attr, p)
        self.assertIn("/assets/partage.css?v=", p)
        self.assertIn("/assets/partage.js?v=", p)
        self.assertIn("@media print", FICHIERS["assets/partage.css"])
        self.assertNotIn("/fr/i/", FICHIERS["sitemap.xml"])
        self.assertIn("Disallow: /fr/i/", FICHIERS["robots.txt"])
        redirections = FICHIERS["_redirects"].split("\n")
        self.assertEqual([r for r in redirections if "*" in r][0], "/fr/i/* /fr/i/ 200")  # en tête des règles à « * » (les fixes ne la croisent pas)
        self.assertIn("/fr/i/*\n  X-Robots-Tag: noindex\n  Referrer-Policy: no-referrer", FICHIERS["_headers"])
        js = FICHIERS["assets/partage.js"]
        self.assertNotIn("innerHTML", js)  # tout ce qui vient de la base est écrit en texte
        self.assertIn("rel = 'noopener noreferrer nofollow'", js)

    def test_bouton_enregistrer_envoyer(self):
        self.assertIn("data-enregistrer>' + ico('send') + T('Enregistrer / Envoyer')", FICHIERS["assets/itineraire-page.js"])
        self.assertIn("/assets/itineraire-envoi.js?v=", FICHIERS["fr/itineraires/nouveau/index.html"])
        envoi = FICHIERS["assets/itineraire-envoi.js"]
        self.assertIn("parametres: courant.demande, resultat: copiePublique(courant)", envoi)

    @unittest.skipUnless(shutil.which("node"), "node absent")
    def test_contraste_des_couleurs(self):
        harnais = ("const src = require('fs').readFileSync(0, 'utf8'); global.window = {portolea: {}, alert: () => {}};"
                   "const racine = {getAttribute: () => '', querySelector: () => ({textContent: ''}), querySelectorAll: () => [], addEventListener: () => {}};"
                   "global.document = {documentElement: {lang: 'fr'}, querySelector: s => s === '.p-partage' ? racine : null};"
                   "global.location = {pathname: '/fr/i/'}; eval(src);"
                   "const l = window.portolea.partage.lisible;"
                   "console.log(JSON.stringify(['#0b4f6c', '#ffff00', '#FFFFFF', 'rouge', '#ff7f50'].map(l)));")
        sortie = json.loads(subprocess.run(["node", "-e", harnais], input=avec_noyau(FICHIERS["assets/partage.js"]), capture_output=True, text=True, check=True).stdout)
        self.assertEqual(sortie[0], "#0b4f6c")  # déjà lisible : inchangée
        self.assertIsNone(sortie[3])

        def contraste(h):
            c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
            lum = sum(k * (v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4) for k, v in zip((0.2126, 0.7152, 0.0722), c))
            return 1.05 / (lum + 0.05)
        for h in (sortie[1], sortie[2], sortie[4]):
            self.assertGreaterEqual(contraste(h), 4.5)

    @unittest.skipUnless(shutil.which("node"), "node absent")
    def test_envoi_du_code(self):
        """functions/api/entreprise-verification.js par node : non configuré, session refusée, refus de la base, envoi par Resend."""
        harnais = (
            "const {onRequestPost} = await import(process.argv[1]); const appels = [];"
            "let rpc = {ok: true, json: async () => '042917'};"
            "globalThis.fetch = async (url, o = {}) => { appels.push([url, o.headers, o.body ? JSON.parse(o.body) : null]);"
            "  if (url.endsWith('/auth/v1/user')) return o.headers.Authorization === 'Bearer bon' ? {ok: true, json: async () => ({id: 'u1'})} : {ok: false};"
            "  if (url.endsWith('/rpc/demander_code')) return rpc; return {ok: true}; };"
            "const env = {SUPABASE_URL: 'https://x.supabase.co/', SUPABASE_SERVICE: 'eyJservice', RESEND_CLE: 'r', VERIFICATION_EXPEDITEUR: 'Portolea <code@portolea.com>'};"
            "const envoi = (e, jeton) => onRequestPost({env: e, request: new Request('https://p/api', {method: 'POST',"
            "  body: JSON.stringify({email: 'Contact@Starvoyage.com'}), headers: {Authorization: 'Bearer ' + jeton}})});"
            "const r = []; let x;"
            "x = await envoi({}, 'bon'); r.push([x.status, (await x.json()).erreur]);"
            "x = await envoi(env, 'mauvais'); r.push([x.status]);"
            "rpc = {ok: false, json: async () => ({message: 'Le domaine de l’adresse doit être celui du site web déclaré'})};"
            "x = await envoi(env, 'bon'); r.push([x.status, (await x.json()).message]);"
            "rpc = {ok: true, json: async () => '042917'}; appels.length = 0;"
            "x = await envoi(env, 'bon'); r.push([x.status]);"
            "console.log(JSON.stringify({r, appels}));")
        fonction = ICI.parent.parent / "functions/api/entreprise-verification.js"
        sortie = json.loads(subprocess.run(["node", "--input-type=module", "-e", harnais, fonction.as_uri()], capture_output=True, text=True, check=True).stdout)
        r, appels = sortie["r"], sortie["appels"]
        self.assertEqual(r[0], [503, "envoi_non_configure"])
        self.assertEqual(r[1], [401])
        self.assertEqual(r[2][0], 400)
        self.assertIn("site web déclaré", r[2][1])
        self.assertEqual(r[3], [200])
        self.assertEqual(appels[1][0], "https://x.supabase.co/rest/v1/rpc/demander_code")
        self.assertEqual(appels[1][2], {"p_membre": "u1", "p_email": "Contact@Starvoyage.com"})
        self.assertEqual(appels[1][1]["apikey"], "eyJservice")
        courriel = appels[2]
        self.assertEqual(courriel[0], "https://api.resend.com/emails")
        self.assertEqual(courriel[2]["to"], ["contact@starvoyage.com"])
        self.assertEqual(courriel[2]["from"], "Portolea <code@portolea.com>")
        self.assertIn("042917", courriel[2]["text"])


class Flotte(unittest.TestCase):
    """Flotte du loueur (D055) : migration 007, « Ma flotte », choix du bateau, fiche dans le dossier, relance de l'analyse."""
    MIGRATION = (ICI.parent.parent / "db/migrations/007_flotte.sql").read_text(encoding="utf-8")

    def test_migration(self):
        m = self.MIGRATION
        self.assertTrue(m.startswith("-- 007") and "BEGIN;" in m and m.rstrip().endswith("COMMIT;"))
        for table in ("flotte", "flotte_analyses"):
            self.assertIn(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;", m)
        self.assertIn("REVOKE ALL ON flotte, flotte_analyses FROM anon, authenticated;", m)
        self.assertIn("ADD COLUMN analyse_site boolean NOT NULL DEFAULT true", m)  # le pro coupe l'analyse de son site
        self.assertIn("GRANT UPDATE (analyse_site) ON entreprises TO authenticated;", m)
        self.assertNotRegex(m, r"GRANT (INSERT|UPDATE)[^;]*ON flotte_analyses TO authenticated")  # la file passe par la fonction
        self.assertNotRegex(m, r"GRANT INSERT \([^)]*source")  # « trouvé sur le site » : seul le script l'écrit
        self.assertIn(">= 3 THEN", m)  # trois analyses par jour
        self.assertIn("AFTER UPDATE OF site_web, analyse_site ON entreprises", m)  # analyse au lancement
        for absent in ("photo", "nom_bateau", "description"):
            self.assertNotIn(absent, re.search(r"CREATE TABLE flotte \(.*?\);", m, re.S).group(0))

    def test_ma_flotte(self):
        e = FICHIERS["fr/compte/index.html"]
        for attr in ("data-flotte ", 'name="analyse_site"', "data-relancer-analyse", "data-flotte-liste", "data-form-bateau", 'list="modeles-bateaux"'):
            self.assertIn(attr, e)
        self.assertIn("Ni photo de bateau ni texte", e)
        self.assertIn("data-valider-flotte hidden", e)  # tout valider d'un coup, pas bateau par bateau
        modeles = json.loads(FICHIERS["assets/modeles-bateaux.json"])
        self.assertGreaterEqual(len(modeles), 20)
        self.assertEqual(len({m["cle"] for m in modeles}), len(modeles))
        for m in modeles:
            self.assertIn(m["type"], ("cata", "mono", "moteur_lent", "moteur_semi", "moteur_rapide"))
            self.assertRegex(m["cle"], r"^[a-z0-9-]{2,60}$")  # contrainte de flotte.modele_cle
            if m.get("tirant_m"):
                self.assertTrue(0.5 <= m["tirant_m"] <= 3.5, m)
            if m.get("longueur_m"):
                self.assertTrue(8 <= m["longueur_m"] <= 25, m)

    def test_parcours_pro(self):
        """Plus de question pro à l'inscription (D097) : l'entreprise se crée au premier envoi ou dans « Créer mon entreprise », où le
        pro donne son nom commercial, son site, et autorise ou non la lecture du site."""
        e = FICHIERS["fr/compte/index.html"]
        form = re.search(r'<form class="k-form" data-form-finaliser.*?</form>', e, re.S).group(0)
        for absent in ('name="pro"', 'name="pro_nom"', "data-pro"):
            self.assertNotIn(absent, form)
        pro = re.search(r'<form class="k-groupe" data-form-creer-entreprise.*?</form>', e, re.S).group(0)
        for champ in ('name="pro_nom"', 'name="pro_site" type="url"', '<input type="checkbox" name="pro_analyse">'):
            self.assertIn(champ, pro)
        self.assertNotIn('name="pro_analyse" checked', e)  # accord explicite : jamais coché d'avance
        self.assertNotIn('name="pro_analyse" required', e)  # et jamais exigé pour créer le compte
        self.assertIn("Rien n’est publié sans votre validation", pro)
        self.assertIn("vous coupez cette lecture quand vous voulez", pro)
        for attr in ("data-marque-proposee hidden", "data-ignorer-marque", "data-bases hidden", "data-valider-bases hidden"):
            self.assertIn(attr, e)
        self.assertNotIn("data-trouve", e)  # un seul bloc logo et couleurs : la proposition du site le préremplit
        self.assertEqual(e.count('name="couleur_principale"'), 1)
        js = FICHIERS["assets/compte.js"]
        self.assertIn("document: 'analyse_site', version: cfg.cgu, accepte: true", js)  # preuve de l'accord
        self.assertIn("racine.hasAttribute('data-courriel')", js)  # l'e-mail n'est promis que s'il peut partir

    def test_migration_parcours_pro(self):
        m = (ICI.parent.parent / "db/migrations/008_parcours_pro.sql").read_text(encoding="utf-8")
        self.assertTrue(m.startswith("-- 008") and "BEGIN;" in m and m.rstrip().endswith("COMMIT;"))
        self.assertIn("ALTER COLUMN analyse_site SET DEFAULT false", m)
        self.assertIn("'alertes_email', 'analyse_site')", m)
        self.assertIn("ALTER TABLE entreprise_bases ENABLE ROW LEVEL SECURITY;", m)
        self.assertIn("REVOKE ALL ON entreprise_bases FROM anon, authenticated;", m)
        self.assertNotRegex(m, r"GRANT [^;]*TO anon")  # rien de public : l'affichage des bases sur les cartes reste à décider
        self.assertNotRegex(m, r"GRANT INSERT \([^)]*source")  # « trouvé sur le site » : seul le script l'écrit

    def test_choix_et_dossier(self):
        envoi = FICHIERS["assets/itineraire-envoi.js"]
        self.assertIn("/rest/v1/flotte?statut=eq.valide", envoi)  # seuls les bateaux validés sont proposés
        self.assertIn("T('Bateau de la flotte de {nom}', { nom: entreprise.nom })", envoi)  # libellé raccourci par D070, traduit (D102)
        self.assertIn("['largeur_m', 'cabines', 'couchettes', 'salles_eau', 'moteurs', 'eau_l', 'gasoil_l']", envoi)  # fiche : faits choisis
        self.assertIn("bateau: ficheBateau(bateauChoisi)", envoi)
        partage = FICHIERS["fr/i/index.html"]
        self.assertIn('data-bateau hidden><h2 class="t-h2">Votre bateau</h2>', partage)
        self.assertIn("à confirmer avec le loueur avant le départ", partage)
        self.assertNotIn("innerHTML", FICHIERS["assets/partage.js"])

    @unittest.skipUnless(shutil.which("node"), "node absent")
    def test_relance_de_l_analyse(self):
        harnais = (
            "const {onRequestPost} = await import(process.argv[1]); const appels = []; let rpc = {ok: true, status: 200, json: async () => 12};"
            "globalThis.fetch = async (url, o = {}) => { appels.push([url, o.headers]);"
            "  if (url.includes('/rpc/demander_analyse_flotte')) return rpc; return {status: 204}; };"
            "const env = {SUPABASE_URL: 'https://x.supabase.co', SUPABASE_SERVICE: 's'};"
            "const envoi = (e, jeton = 'jwt') => onRequestPost({env: e, request: new Request('https://p/api', {method: 'POST', headers: jeton ? {Authorization: 'Bearer ' + jeton} : {}})});"
            "const r = []; let x;"
            "x = await envoi({}); r.push([x.status, (await x.json()).erreur]);"
            "x = await envoi(env, ''); r.push([x.status]);"
            "x = await envoi(env); r.push([x.status, await x.json(), appels.length]);"
            "x = await envoi({...env, GITHUB_JETON: 'g', GITHUB_DEPOT: 'portolea/site'}); r.push([x.status, (await x.json()).lance]);"
            "rpc = {ok: false, status: 400, json: async () => ({message: 'Trois analyses par jour au plus'})}; const avant = appels.length;"
            "x = await envoi({...env, GITHUB_JETON: 'g', GITHUB_DEPOT: 'portolea/site'}); r.push([x.status, (await x.json()).message, appels.length - avant]);"
            "console.log(JSON.stringify({r, appels}));")
        fonction = ICI.parent.parent / "functions/api/flotte-analyse.js"
        sortie = json.loads(subprocess.run(["node", "--input-type=module", "-e", harnais, fonction.as_uri()], capture_output=True, text=True, check=True).stdout)
        r, appels = sortie["r"], sortie["appels"]
        self.assertEqual(r[0], [503, "non_configure"])
        self.assertEqual(r[1], [401])
        self.assertEqual(r[2], [200, {"ok": True, "id": 12, "lance": False}, 1])  # sans GitHub : en file seulement
        self.assertEqual(appels[0][1]["Authorization"], "Bearer jwt")  # au nom du membre : la base vérifie équipe et débit
        self.assertEqual(r[3], [200, True])
        self.assertEqual(appels[2][0], "https://api.github.com/repos/portolea/site/actions/workflows/flotte.yml/dispatches")
        self.assertEqual(r[4], [400, "Trois analyses par jour au plus", 1])  # refusé : le workflow n'est pas lancé


class Agenda(unittest.TestCase):
    """Calendrier événementiel (D039) : CSV cohérent, section « Quand venir » sur les fiches concernées, calendrier du générateur d'itinéraire."""
    import evenements as ev
    LISTE = ev.lire()
    PAR_LIEU = ev.par_lieu(LISTE)

    def test_csv_coherent(self):
        cles = {x["ext_key"] for x in D["lieux"]}
        ids = [x["id"] for x in self.LISTE]
        self.assertEqual(len(ids), len(set(ids)))
        for x in self.LISTE:
            self.assertIn(x["genre"], self.ev.GENRES, x["id"])
            self.assertTrue(x["mois"] and all(1 <= m <= 12 for m in x["mois"]), x["id"])
            self.assertIn(x["zone"], D["par_cle"], x["id"])
            self.assertTrue(set(x["lieux"]) <= cles, x["id"])
            self.assertTrue(x["texte"] and x["quand"], x["id"])
            if x["prochaine"]:
                self.assertRegex(x["prochaine"], r"^\d{4}-\d{2}-\d{2}(/\d{4}-\d{2}-\d{2})?$", x["id"])

    def test_fiche_avec_agenda(self):
        if not self.PAR_LIEU:
            self.skipTest("aucun événement rattaché")
        cle, liste = max(self.PAR_LIEU.items(), key=lambda kv: len(kv[1]))
        page = FICHIERS[D["chemins_lieux"][cle].strip("/") + "/index.html"]
        self.assertIn('<section class="l-section" id="agenda"', page)
        self.assertIn("Quand venir : régates, fêtes et festivals", page)
        self.assertIn('<ul class="z-detail l-agenda">', page)
        for ev in liste:
            self.assertIn(composants.e(ev["nom"]), page)
            self.assertNotIn(ev["url"], page)  # D036 : jamais de source sur la page
        self.assertEqual(page.count("<tr><th scope=\"row\">"), len(liste))  # une bande par événement
        dates = [ev for ev in liste if ev["prochaine"]]
        self.assertEqual(page.count('"@type": "Event"'), len(dates))
        # L'index de recherche porte les mois
        index = json.loads(FICHIERS["assets/recherche.json"])
        item = next(x for x in index if x["u"] == D["chemins_lieux"][cle])
        self.assertEqual(item["ev"], sorted({m for ev in liste for m in ev["mois"]}))

    def test_fiche_sans_agenda(self):
        sans = next(x for x in D["lieux"] if x["type"] in ("mouillage", "port_marina") and x["lat"] is not None
                    and x["ext_key"] not in self.PAR_LIEU)
        page = FICHIERS[D["chemins_lieux"][sans["ext_key"]].strip("/") + "/index.html"]
        agenda = section(page, "t-agenda") if 'aria-labelledby="t-agenda"' in page else ""  # D131 : sans fête du lieu, renvoi aux fêtes de l'île ou « aucune connue »
        self.assertNotIn('<tr><th scope="row">', agenda)
        self.assertTrue("#saison" in agenda or "Aucune fête" in agenda, agenda[:300])

    def test_calendrier_du_generateur(self):
        agenda = json.loads(FICHIERS["assets/evenements.json"])
        self.assertEqual(len(agenda), len(self.LISTE))
        for x in agenda:
            self.assertEqual(set(x) - {"u", "p", "j", "c"}, {"i", "n", "g", "m", "q", "v", "la", "lo"})  # D074 : dates, jours, conseil
            self.assertNotIn("source", x)
        # D060 : le panneau itinéraire a quitté l'accueil ; le calendrier se choisit sur la page du générateur
        self.assertNotIn('id="mois"', PAGE)
        self.assertRegex(PAGE, r'data-evenements="/assets/evenements\.json\?v=[0-9a-f]{8}"')
        self.assertIn("window.PORTOLEA_EVENEMENTS = [", LOCAL)
        self.assertNotIn("window.PORTOLEA_EVENEMENTS", FICHE)


class PointsCardinauxTraduits(unittest.TestCase):
    def test_ouest_hors_des_tables(self):
        """Sécurité de navigation (CLAUDE.md §8) : « O » est l'ouest en français, l'est (Ost) en allemand. Sur chaque page
        allemande, anglaise et polonaise, ce que les tables ne voient pas (SVG opaques, data-copier) suit la rose de la langue
        (i18n.ROSE) : lettres de la rose d'abri, graduations de longitude de la carte du même côté que les coordonnées
        affichées, bouton « Copier » qui copie les coordonnées affichées en lettres internationales (l'est allemand affiché
        « O » est copié « E »), coordonnées jamais laissées en français."""
        coord = re.compile(r'<span class="t-donnee">([^<]*)</span><button\b[^>]*?\sdata-copier="([^"]*)"')
        rose = re.compile(r'<text class="n-rose__cardinal"[^>]*>([^<]*)</text>')
        graduation = re.compile(r"<text [^>]*>(\d+)°\d+′ ([EOW])</text>")
        for lg in ("de", "en", "pl"):
            cardinaux = i18n.ROSE[lg].split(", ")[::2]  # de : N, O, S, W ; en, pl : N, E, S, W
            cote = {"N": "N", "S": "S", "E": "E", "W": "W", cardinaux[1]: "E"}  # ce que la lettre dit dans la langue (de : O = Ost)
            lettre = re.compile(r"(′\s?)([NSEOW])(?=\s|$)")
            vus = {"copie": 0, "rose": 0, "graduation": 0}
            for chemin in FICHIERS:
                if not (chemin.startswith(f"{lg}/") and chemin.endswith(".html")):
                    continue
                page = FICHIERS[chemin]
                lettres = rose.findall(page)
                if lettres:
                    vus["rose"] += 1
                    self.assertEqual(lettres, cardinaux * (len(lettres) // 4), chemin)
                self.assertNotRegex(page, r'<span lang="fr"><span class="t-donnee">[^<]*′', chemin)  # coordonnées sans leur ligne
                affiches = coord.findall(page)
                for affiche, copie in affiches:
                    vus["copie"] += 1
                    attendu = lettre.sub(lambda x: x.group(1) + cote.get(x.group(2), "?"), html.unescape(affiche))
                    self.assertEqual(html.unescape(copie), attendu, chemin)
                graduations = [x for d, x in graduation.findall(page) if d != "0"]  # près du méridien 0, des deux côtés
                if graduations:
                    vus["graduation"] += 1
                    if lg != "de":
                        self.assertNotIn("O", graduations, chemin)
                    if affiches:
                        lon = re.search(r"′ ([EOW])$", html.unescape(affiches[0][0]))
                        if lon and lon.group(1) in cote:
                            self.assertEqual({cote.get(x) for x in graduations}, {cote[lon.group(1)]}, chemin)
            self.assertTrue(all(n > 50 for n in vus.values()), (lg, vus))
