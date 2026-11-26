"""Flotte d'une entreprise tirée de son site (D055) : reconnaissance des modèles, fiche détaillée, parcours poli, file Supabase.
Tout hors ligne : un faux site en mémoire et un catalogue réduit."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import flotte_entreprise as f  # noqa: E402

MODELES = [
    {"cle": "lagoon-42", "nom": "Lagoon 42", "type": "cata", "longueur_m": 12.8, "largeur_m": 7.7, "tirant_m": 1.25},
    {"cle": "lagoon-450-f", "nom": "Lagoon 450 F", "alias": ["Lagoon 450"], "type": "cata", "longueur_m": 13.96, "tirant_m": 1.3},
    {"cle": "bali-4-6", "nom": "Bali 4.6", "type": "cata", "longueur_m": 13.92, "tirant_m": 1.2},
    {"cle": "oceanis-40-1", "nom": "Oceanis 40.1", "type": "mono", "longueur_m": 12.43, "tirant_m": 2.15},
]
SITE = "https://www.loueur.example/"
PORTS = [{"ext_key": "mq/le-marin", "nom": "Le Marin, port de plaisance", "chemin": "/fr/martinique/cote-sud/le-marin-port-de-plaisance/"},
         {"ext_key": "lc/rodney-bay", "nom": "Rodney Bay Marina", "chemin": "/fr/sainte-lucie/rodney-bay-marina/"},
         {"ext_key": "cu/hemingway", "nom": "Marina Hemingway", "chemin": "/fr/cuba/marina-hemingway/"}]
ACCUEIL = """<html><head><title>Loueur Antilles</title><script>var x = "Lagoon 42 2099";</script></head><body>
<nav><a href="/notre-flotte/">Notre flotte</a> <a href="/blog/">Blog</a> <a href="https://autre.example/lagoon-42">ailleurs</a>
<a href="/photo.jpg">photo</a> <a href="mailto:a@b.c">écrire</a></nav><p>Croisières aux Grenadines depuis Le Marin.</p></body></html>"""
FLOTTE = """<html><head><title>Notre flotte | Loueur</title></head><body><h1>Nos bateaux</h1><ul>
<li><a href="/bateaux/lagoon-42-belle-ile/">Lagoon 42 « Belle Île » (2021)</a></li>
<li><a href="/bateaux/bali-46/">Bali 4.6 – 2023</a></li>
<li>Lagoon 420 (ancien modèle)</li><li>Oceanis 40 de 2008</li></ul></body></html>"""
LAGOON = """<html><head><title>Lagoon 42 Belle Île – 2021</title></head><body><h1>Lagoon 42 – 2021</h1>
<p>Un catamaran spacieux pour 10 personnes, idéal en famille.</p>
<dl><dt>Longueur</dt><dd>12,80 m</dd><dt>Largeur</dt><dd>7,70 m</dd><dt>Tirant d'eau</dt><dd>1,25 m</dd>
<dt>Cabines</dt><dd>4 cabines doubles</dd><dt>Couchettes</dt><dd>10</dd><dt>Salles d'eau</dt><dd>4</dd>
<dt>Moteurs</dt><dd>2 x 57 CV</dd><dt>Eau</dt><dd>600 l</dd><dt>Gasoil</dt><dd>2 × 300 l</dd></dl></body></html>"""
BALI = """<html><head><title>Bali 4.6 | Loueur</title></head><body><h1>Bali 4.6</h1><p>Year: 2023. Length overall 13.92 m,
beam 7.79 m, draft 1.2 m. 4 cabins, sleeps 10, 4 heads. Engines 2 x 60 HP. Fresh water 760 L, fuel 700 L.</p></body></html>"""
INTERDIT = "<html><head><title>Privé</title></head><body>Lagoon 450 de 2019</body></html>"
ROBOTS = "User-agent: *\nDisallow: /prive/\n"


class FauxSite:
    def __init__(self, pages):
        self.pages, self.lus = pages, []

    def __call__(self, url):
        self.lus.append(url)
        if url in self.pages:
            corps = self.pages[url]
            return 200, "text/plain" if url.endswith("robots.txt") else "text/html; charset=utf-8", url, corps
        return 404, "text/html", url, ""


def site(**autres):
    pages = {SITE: ACCUEIL, SITE + "notre-flotte/": FLOTTE, SITE + "bateaux/lagoon-42-belle-ile/": LAGOON,
             SITE + "bateaux/bali-46/": BALI, SITE + "robots.txt": ROBOTS, SITE + "prive/": INTERDIT}
    pages.update(autres)
    return FauxSite(pages)


class Catalogue(unittest.TestCase):
    def setUp(self):
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as t:
            json.dump(MODELES, t)
        self.cat = f.charger_catalogue(t.name)

    def test_motifs(self):
        cles = lambda t: [m["cle"] for m, _, _ in f.trouver(f.normaliser(t), self.cat)]  # noqa: E731
        self.assertEqual(cles("Lagoon 42 et Lagoon 420"), ["lagoon-42"])  # 420 n'est pas un 42
        self.assertEqual(cles("LAGOON-42"), ["lagoon-42"])
        self.assertEqual(cles("Bali 4,6 puis Bali 4.6X"), ["bali-4-6"])
        self.assertEqual(cles("Océanis 40.1 / Oceanis 40"), ["oceanis-40-1"])
        self.assertEqual(cles("Lagoon 450 F"), ["lagoon-450-f"])  # un seul bateau, pas aussi « Lagoon 450 »
        self.assertEqual(cles("Lagoon 450 de 2019"), ["lagoon-450-f"])  # alias

    def test_fiche_francais_et_anglais(self):
        fr = f.fiche_detaillee(f.normaliser(f.lire_page(LAGOON).texte()))
        self.assertEqual(fr, {"longueur_m": 12.8, "largeur_m": 7.7, "tirant_m": 1.25, "cabines": 4, "couchettes": 10, "salles_eau": 4,
                              "eau_l": 600, "gasoil_l": 600, "moteurs": "2 × 57 ch"})  # 2 × 300 l
        en = f.fiche_detaillee(f.normaliser(f.lire_page(BALI).texte()))
        self.assertEqual(en, {"longueur_m": 13.92, "largeur_m": 7.79, "tirant_m": 1.2, "cabines": 4, "couchettes": 10, "salles_eau": 4,
                              "eau_l": 760, "gasoil_l": 700, "moteurs": "2 × 60 ch"})
        self.assertEqual(f.fiche_detaillee("longueur 120 m, tirant d'eau 9 m, 40 cabines"), {})  # hors bornes : rien

    def test_parcours(self):
        faux = site()
        bateaux, lues = f.parcourir(SITE, self.cat, lire=faux, pause=0)
        self.assertEqual([(b["modele"], b["annee"]) for b in bateaux],
                         [("Bali 4.6", 2023), ("Beneteau Oceanis 40", 2008), ("Lagoon 42", 2021), ("Lagoon 420", None)])  # hors catalogue : ajoutés
        lagoon = bateaux[2]
        self.assertEqual(lagoon["fiche"], {"largeur_m": 7.7, "cabines": 4, "couchettes": 10, "salles_eau": 4, "eau_l": 600, "gasoil_l": 600,
                                           "moteurs": "2 × 57 ch"})
        self.assertEqual((lagoon["longueur_m"], lagoon["tirant_m"], lagoon["type"]), (12.8, 1.25, "cata"))
        self.assertEqual(lagoon["source_url"], SITE + "bateaux/lagoon-42-belle-ile/")
        self.assertNotIn("Belle", json.dumps(bateaux, ensure_ascii=False))  # jamais le nom du bateau ni de texte
        self.assertEqual(set(lagoon), {"modele_cle", "modele", "annee", "type", "fiche", "source_url", "longueur_m", "tirant_m"})
        self.assertEqual(faux.lus[:3], [SITE + "robots.txt", SITE, SITE + "notre-flotte/"])  # la flotte avant le blog
        self.assertNotIn(SITE + "photo.jpg", faux.lus)
        self.assertFalse(any("autre.example" in u for u in faux.lus))
        self.assertEqual(lues, 5)

    def test_robots_et_limite(self):
        faux = site(**{SITE: ACCUEIL.replace("</nav>", '<a href="/prive/">privé</a></nav>')})
        bateaux, _ = f.parcourir(SITE, self.cat, lire=faux, pause=0)
        self.assertNotIn(SITE + "prive/", faux.lus)
        self.assertNotIn("Lagoon 450 F", [b["modele"] for b in bateaux])
        faux = site(**{SITE + "robots.txt": "User-agent: PortoleaBot\nDisallow: /\n"})
        self.assertEqual(f.parcourir(SITE, self.cat, lire=faux, pause=0), ([], 0))
        self.assertEqual(f.parcourir(SITE, self.cat, lire=site(), pause=0, pages_max=1)[1], 1)
        with self.assertRaises(ValueError):
            f.parcourir("javascript:alert(1)", self.cat, lire=site(), pause=0)

    def test_sans_annee_garde_si_seul(self):
        page = "<html><head><title>Flotte</title></head><body>Lagoon 42 et Lagoon 42 de 2019, Bali 4.6</body></html>"
        bateaux, _ = f.parcourir(SITE, self.cat, lire=FauxSite({SITE: page}), pause=0)
        self.assertEqual([(b["modele"], b["annee"]) for b in bateaux], [("Bali 4.6", None), ("Lagoon 42", 2019)])

    def test_annee_de_saison_ecartee(self):
        """Pages de tarifs : « avril 2026 » est une saison, une année à venir n'est pas une construction."""
        page = ("<html><head><title>Tarifs</title></head><body><p>Lagoon 42 – 7 jours en avril 2026</p><p>Bali 4.6 2099</p>"
                "<p>Lagoon 450 F (2019)</p><p>Oceanis 40.1 – tarif 2025</p></body></html>")
        bateaux, _ = f.parcourir(SITE, self.cat, lire=FauxSite({SITE: page}), pause=0)
        self.assertEqual([(b["modele"], b["annee"]) for b in bateaux], [("Bali 4.6", None), ("Lagoon 42", None), ("Lagoon 450 F", 2019), ("Oceanis 40.1", None)])

    def test_modeles_hors_catalogue(self):
        """Un chantier connu suivi d'un numéro plausible : ajouté au catalogue « à vérifier », chiffres de sa fiche s'il en a une."""
        liste = ("<html><head><title>Flotte</title></head><body><p>Lagoon 55 (2022)</p><p>Bali 4.8</p><p>Tanna 47</p>"
                 "<p>Lagoon 42 – 7 jours</p><p>Lagoon 7 jours</p><p>Excess 15 6 personnes</p><p>Leopard 45 PC</p></body></html>")
        fiche = ("<html><head><title>Fountaine Pajot Tanna 47</title></head><body><h1>Tanna 47</h1>"
                 "<p>Longueur 14,30 m, largeur 7,92 m, tirant d'eau 1,40 m, 4 cabines.</p></body></html>")
        pages = {SITE: liste.replace("<p>Tanna 47</p>", '<p><a href="/tanna-47/">Tanna 47</a></p>'), SITE + "tanna-47/": fiche}
        bateaux, _ = f.parcourir(SITE, self.cat, lire=FauxSite(pages), pause=0)
        nouveaux = {m["nom"]: m for m in self.cat if m.get("_nouveau")}
        self.assertEqual(sorted(nouveaux), ["Bali 4.8", "Excess 15", "Fountaine Pajot Tanna 47", "Lagoon 55", "Leopard 45 PC"])  # pas « Lagoon 7 »
        tanna = nouveaux["Fountaine Pajot Tanna 47"]
        self.assertEqual((tanna["cle"], tanna["type"], tanna["longueur_m"], tanna["largeur_m"], tanna["tirant_m"], tanna["a_verifier"]),
                         ("fountaine-pajot-tanna-47", "cata", 14.3, 7.92, 1.4, True))
        self.assertEqual(nouveaux["Leopard 45 PC"]["type"], "moteur_semi")
        self.assertIsNone(nouveaux["Lagoon 55"]["longueur_m"])  # cité dans une liste : pas de chiffres inventés
        self.assertIn("à vérifier chez le chantier", tanna["doute"])
        self.assertIn(("Lagoon 55", 2022), [(b["modele"], b["annee"]) for b in bateaux])
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as t:
            json.dump(MODELES, t)
            chemin = t.name
        self.assertEqual(f.enregistrer_catalogue(self.cat, chemin), 5)
        ecrit = json.loads(Path(chemin).read_text(encoding="utf-8"))
        self.assertEqual(len(ecrit), len(MODELES) + 5)
        self.assertEqual(ecrit[:len(MODELES)], MODELES)  # les entrées existantes ne sont pas réécrites
        self.assertFalse(any("motifs" in m or "_nouveau" in m for m in ecrit))
        self.assertEqual(f.enregistrer_catalogue(f.charger_catalogue(chemin), chemin), 0)  # relu : rien de nouveau, rien de réécrit

    def test_marque_et_bases(self):
        """Logo candidat (jamais SVG ni logo de partenaire), couleur de thème, base reconnue après un mot d'ancrage seulement."""
        accueil = ("<html><head><title>Loueur</title><meta name='theme-color' content='#D81C3B'><link rel='apple-touch-icon' href='/icone.png'></head><body>"
                   "<img class='normal-logo' alt='LOUEUR' src='/img/logo.png'><img alt='logo partenaire' src='/img/logo-partner.gif'>"
                   "<img class='logo' src='/img/logo.svg'><img src='/img/plage.jpg' alt='plage'>"
                   "<p>Depuis notre base nautique du Marin en Martinique, cap sur les Grenadines et Rodney Bay.</p>"
                   "<p>Escale à la marina de Rodney Bay puis retour.</p><p>Nous rejoindre : port de plaisance du Marin, bassin Tortue.</p></body></html>")
        releve = {}
        f.parcourir(SITE, self.cat, lire=FauxSite({SITE: accueil}), pause=0, releve=releve, ports=PORTS)
        self.assertEqual(releve["logos"], [SITE + "img/logo.png", SITE + "icone.png"])
        self.assertEqual(releve["theme"], "#D81C3B")
        self.assertEqual(sorted(b["nom"] for b in releve["bases"].values()), ["Le Marin, port de plaisance", "Rodney Bay Marina"])
        sans = {}
        f.parcourir(SITE, self.cat, lire=FauxSite({SITE: "<html><body><p>Croisière vers Le Marin et Rodney Bay.</p></body></html>"}), pause=0, releve=sans, ports=PORTS)
        self.assertNotIn("bases", sans)  # une escale citée n'est pas une base
        self.assertEqual(f.couleurs_marque("#D81C3B", ["#d81830", "#1848a8", "#ffffff"]), ("#d81c3b", "#1848a8"))  # accent distinct de la principale
        self.assertEqual(f.couleurs_marque("#ffffff", ["#1848a8"]), ("#1848a8", None))
        self.assertEqual(f.couleurs_marque(None, []), (None, None))
        self.assertEqual((f.couleur("#ABC"), f.couleur("rouge"), f.noyau("Le Marin, port de plaisance")), ("#aabbcc", None, ("marin",)))

    def test_logo_png(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("Pillow absent")
        import io
        img = Image.new("RGB", (1200, 300), (255, 255, 255))
        for x in range(100, 700):
            for y in range(50, 250):
                img.putpixel((x, y), (24, 72, 168))
        brut = io.BytesIO()
        img.save(brut, "JPEG")
        png, couleurs = f.preparer_logo(brut.getvalue())
        self.assertEqual(png[:8], b"\x89PNG\r\n\x1a\n")
        sortie = Image.open(io.BytesIO(png))
        self.assertLessEqual(sortie.width, 600)
        self.assertLessEqual(sortie.height, 240)
        self.assertEqual(len(couleurs), 1)  # le bleu ; le blanc du fond n'est pas une couleur de marque
        self.assertLess(f.distance(couleurs[0], "#1848a8"), 60)
        self.assertIsNone(f.preparer_logo(b"<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>"))
        self.assertIsNone(f.preparer_logo(b""))

    def test_file_marque_bases_et_courriel(self):
        appels, courriels = [], []

        def appeler(config, chemin, methode="GET", corps=None):
            appels.append((methode, chemin, corps))
            if chemin.startswith("/rest/v1/flotte_analyses?statut"):
                return [{"id": 9, "entreprise_id": "e1", "demande_par": "u1", "entreprises": {"site_web": SITE, "analyse_site": True}}]
            return []
        page = ("<html><head><title>Loueur</title><meta name='theme-color' content='#d81c3b'></head><body>"
                "<p>Lagoon 42 (2021)</p><p>Notre base du Marin vous accueille.</p></body></html>")
        ancien, f.appeler = f.appeler, appeler
        try:
            with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as t:
                json.dump(MODELES, t)
            f.traiter_file({"url": "u", "service": "s"}, self.cat, lire=FauxSite({SITE: page}), pause=0, chemin=t.name, ports=PORTS,
                           octets=lambda url: b"", courriel=lambda config, a, resume: courriels.append((a["demande_par"], resume)) or True)
        finally:
            f.appeler = ancien
        marque = next(c for m, ch, c in appels if m == "PATCH" and ch.startswith("/rest/v1/entreprises"))["marque_proposee"]
        self.assertEqual((marque["couleur_principale"], "logo_chemin" in marque), ("#d81c3b", False))
        bases = next(c for m, ch, c in appels if m == "POST" and ch == "/rest/v1/entreprise_bases")
        self.assertEqual([(b["ext_key"], b["statut"], b["source"]) for b in bases], [("mq/le-marin", "propose", "site")])
        self.assertEqual(courriels, [("u1", "1 nouveau(x) bateau(x) proposé(s), couleurs trouvé(s), 1 base(s) proposée(s).")])
        self.assertIn({"notifie_le": mock.ANY}, [c for m, ch, c in appels if m == "PATCH"])

    def test_nouveaux_seulement(self):
        props = [{"modele": "Lagoon 42", "annee": 2021}, {"modele": "Bali 4.6", "annee": None}]
        self.assertEqual(f.nouveaux(props, [{"modele": "lagoon 42", "annee": 2021}]), [props[1]])

    def test_file_supabase(self):
        appels = []

        def appeler(config, chemin, methode="GET", corps=None):
            appels.append((methode, chemin, corps))
            if chemin.startswith("/rest/v1/flotte_analyses?statut"):
                return [{"id": 7, "entreprise_id": "e1", "entreprises": {"site_web": SITE, "analyse_site": True}},
                        {"id": 8, "entreprise_id": "e2", "entreprises": {"site_web": SITE, "analyse_site": False}}]
            if chemin.startswith("/rest/v1/flotte?"):
                return [{"modele": "Bali 4.6", "annee": 2023}]
            return []
        ancien, f.appeler = f.appeler, appeler
        try:
            with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as t:
                json.dump(MODELES, t)
            f.traiter_file({"url": "u", "service": "s"}, self.cat, lire=site(), pause=0, chemin=t.name,  # jamais le vrai catalogue
                           ports=PORTS, octets=lambda url: b"", courriel=lambda *a: False)
        finally:
            f.appeler = ancien
        ajout = next(c for m, ch, c in appels if m == "POST")
        self.assertEqual([(b["modele"], b["entreprise_id"], b["source"], b["statut"]) for b in ajout],
                         [("Beneteau Oceanis 40", "e1", "site", "propose"), ("Lagoon 42", "e1", "site", "propose"), ("Lagoon 420", "e1", "site", "propose")])
        fins = [c for m, ch, c in appels if m == "PATCH" and c.get("statut") != "en_cours"]
        self.assertEqual((fins[0]["statut"], fins[0]["trouves"]), ("fini", 4))  # dont deux modèles hors catalogue
        self.assertIn("désactivée", fins[1]["message"])


if __name__ == "__main__":
    unittest.main()
