"""Recette de Portolea (D087) : le robot qui vérifie tout le site avant chaque mise en production (docs/RECETTE.md).

Usage : python3 recette/robot.py [--commit SHA] [--etapes tests,site,navigateur,en_ligne] [--url URL --cible dev|prod]
  --commit   construit et teste ce commit dans une copie propre (worktree détaché ; photos et fonds de carte liés depuis
             ce dépôt, comme la tâche de nuit les récupère) ; sans lui, le dossier courant tel quel et son dist/
             (GitHub Actions, déjà construit sur le bon commit).
  Étapes     tests       tests du site, de l'ETL, de l'admin et de la fonction des tuiles ;
             site        parcours de tout dist/ : liens et images internes, langues, sitemap, textes de remplissage ;
             navigateur  Chrome sans écran sur les pages types, en mobile (375 px) et sur ordinateur : erreurs, CSP,
                         débordement, images, carte, en-tête sur une ligne, captures ;
             en_ligne    le site publié à --url : redirections, 404, en-têtes, tuiles (206), /api/*, Lighthouse ≥ 90.
  Jeton Cloudflare Access (dev.portolea.com) : CF_ACCESS_CLIENT_ID et CF_ACCESS_CLIENT_SECRET.
  Sortie : recette/sorties/<date>-<commit>/ (rapport.md, rapport.json, captures) ; code 0 vert, 1 rouge.
"""
import argparse
import datetime
import functools
import http.server
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
SORTIES = RACINE / "recette" / "sorties"
LANGUES = ("fr", "en", "es", "de", "pl")
ETAPES = ("tests", "site", "navigateur", "en_ligne")
LIGHTHOUSE = "lighthouse@12.6.1"
SEUIL_LIGHTHOUSE = 90
MESURES_LIGHTHOUSE = 3
# La carte varie plus que les autres pages (premier dessin de MapLibre : 84 à 95 sur la même version le 10/12) : médiane de 5.
MESURES_LIGHTHOUSE_PAGE = {"carte": 5}

# Pages types (chemin français) : vérifiées dans Chrome et en ligne ; l'accueil et la fiche aussi dans les autres langues.
PAGES = [
    ("accueil", "/fr/"),
    ("pays", "/fr/grenade/"),
    ("ile", "/fr/grenade/carriacou/"),
    ("mouillage", "/fr/grenade/carriacou/tyrrel-bay/"),
    ("port", "/fr/grenade/port-louis-marina-st-georges-grenade/"),
    ("carte", "/fr/carte/"),
    ("itineraire", "/fr/itineraires/nouveau/"),
    ("recherche", "/fr/recherche/"),
    ("compte", "/fr/compte/"),
    ("proposer", "/fr/proposer-un-lieu/"),
    ("contact", "/fr/contact/"),
    ("faq", "/fr/questions-frequentes/"),
    ("preparer", "/fr/preparer-sa-croisiere/"),
    ("avertissement", "/fr/avertissement/"),
    ("credits", "/fr/credits/"),
    ("404", "/fr/page-qui-n-existe-pas/"),
]
TRADUITES = ("accueil", "mouillage")
PAGES_LIGHTHOUSE = ("accueil", "ile", "mouillage", "carte", "itineraire")
VUES = [{"nom": "mobile", "largeur": 375, "hauteur": 812, "mobile": True},
        {"nom": "ordinateur", "largeur": 1280, "hauteur": 800, "mobile": False}]
# En-tête sur ordinateur (30/12) : largeur que garde le champ de recherche, hauteur d'une seule ligne (64 px, trait, 1 px de marge).
ENTETE_RECHERCHE, ENTETE_HAUTEUR = 200, 66
# Fonctions /api/* appelées sans données ni session : elles doivent refuser proprement, sans rien envoyer ni écrire.
API = [("/api/contact", "application/x-www-form-urlencoded", "", (200, 302, 303, 400)),
       ("/api/recherche-vide", "application/json", '{"q":""}', (204,)),
       ("/api/entreprise-verification", "application/json", "{}", (400, 401)),
       ("/api/flotte-analyse", "application/json", "{}", (401,))]
# Données que la page demande et dont elle se passe (relevés AIS, météo) : leur absence masque un bloc, sans erreur.
FACULTATIVES = re.compile(r"^404 /(?:frequentation|meteo)/")
# Textes de remplissage ou valeurs vides qui ne doivent jamais apparaître sur une page.
FUITES = re.compile(r">\s*(?:None|nan|NaN|undefined|null|\[object Object\])\s*<|\{\{|\}\}|à compléter|Traceback \(most")
SCRIPT = re.compile(r"(<script\b[^>]*>).*?</script>|<style\b[^>]*>.*?</style>", re.S | re.I)
ATTRIBUT = re.compile(r'<(?:a|link|script|img|source|iframe|video|audio)\b[^>]*?\s(?:href|src)="([^"]*)"', re.I)
SRCSET = re.compile(r'\ssrcset="([^"]*)"', re.I)
NON_WEB = ("#", "mailto:", "tel:", "geo:", "sms:", "data:", "javascript:", "blob:")


def adresses_srcset(srcset):
    """Les adresses d'un `srcset`, lues comme le fait le navigateur : une adresse est une suite sans espace, qui peut contenir
    une virgule (image inscrite dans la page, `data:image/gif;base64,…`) ; la virgule qui sépare deux images termine l'adresse
    ou suit son descripteur (`480w`, `2x`)."""
    adresses = []
    while True:
        srcset = srcset.lstrip(" \t\r\n\f,")
        m = re.match(r"\S+", srcset)
        if not m:
            return adresses
        adresses.append(m.group(0).rstrip(","))
        srcset = srcset[m.end():] if m.group(0).endswith(",") else srcset[m.end():].partition(",")[2]


def constat(etape, gravite, titre, detail="", page="", capture=""):
    return {"etape": etape, "gravite": gravite, "titre": titre, "detail": detail, "page": page, "capture": capture}


# ---------------------------------------------------------------- tests

SUITES = [("site", "site", [sys.executable, "-m", "unittest", "discover", "-s", "tests"]),
          ("ETL", ".", [sys.executable, "-m", "unittest", "discover", "-s", "etl/tests"]),
          ("admin", ".", [sys.executable, "-m", "unittest", "discover", "-s", "admin/tests"]),
          ("robot de recette", ".", [sys.executable, "-m", "unittest", "discover", "-s", "recette/tests"]),
          ("fonction des tuiles", "site/tests", ["node", "--test", "*.test.mjs"])]


def echecs_unittest(sortie):
    """[(nom du test, extrait de l'erreur)] d'une sortie de unittest."""
    blocs = re.split(r"\n={50,}\n", re.split(r"\n-{50,}\nRan \d+ test", sortie)[0])
    echecs = []
    for bloc in blocs[1:]:
        m = re.match(r"(FAIL|ERROR): (\S+) \(([^)]+)\)", bloc)
        if m:
            nom = m.group(3) if m.group(3).endswith("." + m.group(2)) else f"{m.group(3)}.{m.group(2)}"  # Python ≥ 3.11 : déjà complet
            echecs.append((nom, re.split(r"\n-{50,}\n", bloc, 1)[-1].strip()[-1500:]))
    return echecs


def etape_tests(depot):
    constats, bilan = [], []
    for nom, dossier, commande in SUITES:
        if not (depot / dossier).exists() or not list((depot / dossier).glob(commande[-1])):
            continue  # commit plus ancien que cette suite
        debut = time.time()
        r = subprocess.run(commande, cwd=depot / dossier, capture_output=True, text=True, timeout=3600,
                           env=dict(os.environ, PORTOLEA_TRADUCTION_AUTO="0"))
        sortie = r.stdout + r.stderr
        total = re.search(r"Ran (\d+) tests?|ℹ tests (\d+)", sortie)
        bilan.append(f"{nom} : {(total.group(1) or total.group(2)) if total else '?'} tests, "
                     f"{'verts' if r.returncode == 0 else 'en échec'} ({time.time() - debut:.0f} s)")
        if r.returncode == 0:
            continue
        echecs = echecs_unittest(sortie) if commande[0] != "node" else []
        for test, extrait in echecs:
            constats.append(constat("tests", "bloquant", f"Test {nom} en échec : {test}", extrait))
        if not echecs:
            constats.append(constat("tests", "bloquant", f"Tests {nom} en échec", sortie[-2000:]))
    return constats, bilan


# ---------------------------------------------------------------- site (dist/)

def regles_redirection(dist):
    """[(motif, destination, code)] de dist/_redirects, motifs en expressions régulières (`*` et `:nom`)."""
    regles = []
    fichier = dist / "_redirects"
    for ligne in fichier.read_text(encoding="utf-8").splitlines() if fichier.exists() else []:
        morceaux = ligne.split()
        if len(morceaux) < 2 or ligne.lstrip().startswith("#"):
            continue
        motif = re.escape(morceaux[0]).replace(r"\*", ".*")
        motif = re.sub(r":[a-z_]+", "[^/]+", motif)
        regles.append((re.compile(motif + "$"), morceaux[1], int(morceaux[2]) if len(morceaux) > 2 else 301))
    return regles


def routes_fonctions(depot):
    """Expressions des adresses servies par les fonctions Cloudflare (functions/…/[nom].js)."""
    routes = []
    for f in sorted((depot / "functions").rglob("*.js")) if (depot / "functions").exists() else []:
        chemin = "/" + f.relative_to(depot / "functions").with_suffix("").as_posix()
        chemin = re.sub(r"/index$", "/", chemin)
        routes.append(re.compile(re.sub(r"\\\[[^/]+?\\\]", "[^/]+", re.escape(chemin)) + "$"))
    return routes


class Site:
    """Ce que Cloudflare Pages servirait depuis dist/ : fichiers, index de dossier, redirections, fonctions."""

    def __init__(self, dist, depot):
        self.dist = dist
        self.fichiers = {"/" + p.relative_to(dist).as_posix() for p in dist.rglob("*") if p.is_file()}
        self.regles = regles_redirection(dist)
        self.fonctions = routes_fonctions(depot)
        sitemap = re.search(r"Sitemap: (https?://[^/\s]+)", (dist / "robots.txt").read_text(encoding="utf-8")) \
            if (dist / "robots.txt").exists() else None
        self.origine = sitemap.group(1) if sitemap else ""

    def fichier(self, chemin):
        """Le fichier servi pour ce chemin, ou None."""
        for candidat in (chemin, chemin.rstrip("/") + "/index.html", chemin + ".html"):
            if candidat in self.fichiers:
                return candidat
        return None

    def existe(self, chemin, profondeur=0):
        chemin = urllib.parse.unquote(chemin)
        if self.fichier(chemin) or any(r.match(chemin) for r in self.fonctions):
            return True
        for motif, destination, _ in self.regles:
            if motif.match(chemin):
                return destination.startswith("http") or (profondeur < 3 and self.existe(destination.split("?")[0], profondeur + 1))
        return False

    def interne(self, lien, page):
        """Chemin interne d'un lien de la page, ou None s'il sort du site."""
        lien = lien.strip()
        if not lien or lien.startswith(NON_WEB):
            return None
        if self.origine and lien.startswith(self.origine):
            lien = lien[len(self.origine):] or "/"
        elif lien.startswith("//") or re.match(r"[a-z]+:", lien):
            return None
        chemin = urllib.parse.urljoin(page, lien.split("#")[0].split("?")[0])
        return chemin or None


def pages_html(site):
    """Pages publiques : tout HTML hors aperçus locaux (dist/apercu, pages à ouvrir par double-clic)."""
    return sorted(f for f in site.fichiers if f.endswith(".html") and not f.startswith("/apercu/"))


def adresse(fichier):
    return fichier[:-len("index.html")] if fichier.endswith("/index.html") else fichier


def etape_site(dist, depot):
    if not (dist / "index.html").exists() and not (dist / "fr").exists():
        return [constat("site", "bloquant", "Site non construit", f"{dist} est vide")], ["dist/ absent"]
    site = Site(dist, depot)
    constats, morts, fuites, demo = [], {}, {}, []
    pages = pages_html(site)
    for fichier in ("/robots.txt", "/sitemap.xml", "/404.html", "/_headers", "/_redirects"):
        if fichier not in site.fichiers:
            constats.append(constat("site", "bloquant", f"Fichier {fichier} absent de dist/"))
    entetes = (dist / "_headers").read_text(encoding="utf-8") if (dist / "_headers").exists() else ""
    for motif in sorted({m for m in re.findall(r"(?m)^(/\S*)$", entetes) if re.findall(f"(?m)^{re.escape(m)}$", entetes)[1:]}):
        constats.append(constat("site", "a_voir", f"Bloc `{motif}` en double dans _headers",
                                "Pages n'applique que le dernier : les en-têtes des autres blocs sont perdus."))
    for entete in ("Strict-Transport-Security", "X-Content-Type-Options", "Content-Security-Policy"):
        if entete not in entetes:
            constats.append(constat("site", "bloquant", f"En-tête {entete} absent de _headers"))
    for fichier in pages:
        html = (dist / fichier.lstrip("/")).read_text(encoding="utf-8", errors="replace")
        page = adresse(fichier)
        langue = page.split("/")[1] if page.count("/") > 1 else ""
        sans_script = SCRIPT.sub(r"\1</script>", html)
        if langue in LANGUES and not re.search(f'<html[^>]* lang="{langue}', html):
            constats.append(constat("site", "bloquant", f"Langue de la page différente de son dossier /{langue}/", page=page))
        if not re.search(r"<title>[^<]+</title>", html):
            constats.append(constat("site", "bloquant", "Page sans titre", page=page))
        if 'data-supabase-url=""' in html:
            demo.append(page)
        m = FUITES.search(SCRIPT.sub("", html))
        if m and not (langue == "en" and m.group(0).strip("<> ") == "None"):  # « None » est de l'anglais (Marine services: None)
            fuites.setdefault(m.group(0).strip("<> "), []).append(page)
        liens = ATTRIBUT.findall(sans_script)
        for srcset in SRCSET.findall(sans_script):
            liens += adresses_srcset(srcset)
        for lien in liens:
            chemin = site.interne(lien, page)
            if chemin and not site.existe(chemin):
                morts.setdefault(chemin, []).append(page)
        if fichier.startswith("/404") or "/i/" in fichier:
            continue
        for lien in re.findall(r'<link rel="alternate" hreflang="[^"]+" href="([^"]+)"', html):
            chemin = site.interne(lien, page)
            if chemin and not site.existe(chemin):
                morts.setdefault(chemin, []).append(page)
    for chemin, ou in sorted(morts.items(), key=lambda x: -len(x[1])):
        constats.append(constat("site", "bloquant", f"Lien interne mort : {chemin}",
                                f"{len(ou)} page(s), dont {', '.join(sorted(set(ou))[:3])}", page=ou[0]))
    if demo:  # build sans PORTOLEA_SUPABASE_URL : comptes, itinéraires et avis en « site de test » (incident du 03/12)
        constats.append(constat("site", "bloquant", "Site sans Supabase : comptes et itinéraires en mode test",
                                f"{len(demo)} page(s), dont {', '.join(demo[:3])}", page=demo[0]))
    for texte, ou in fuites.items():
        constats.append(constat("site", "bloquant", f"Texte de remplissage visible : « {texte} »",
                                f"{len(ou)} page(s), dont {', '.join(ou[:3])}", page=ou[0]))
    sitemap = 0
    for f in sorted(dist.glob("sitemap*.xml")):
        for loc in re.findall(r"<loc>([^<]+)</loc>", f.read_text(encoding="utf-8")):
            sitemap += 1
            chemin = site.interne(loc, "/")
            if chemin and chemin.endswith(".xml") and site.fichier(chemin):
                continue  # index des sitemaps par langue
            if not chemin or not site.fichier(chemin):
                constats.append(constat("site", "bloquant", f"Adresse du sitemap sans page : {loc}", f.name))
                continue
            html = (dist / site.fichier(chemin).lstrip("/")).read_text(encoding="utf-8", errors="replace")
            if re.search(r'<meta name="robots" content="[^"]*noindex', html):
                constats.append(constat("site", "bloquant", "Page du sitemap marquée noindex", page=chemin))
            elif 'rel="canonical"' not in html:
                constats.append(constat("site", "a_voir", "Page du sitemap sans adresse canonique", page=chemin))
    return constats, [f"{len(pages)} pages parcourues, {sum(len(v) for v in morts.values())} liens morts, "
                      f"{sitemap} adresses dans les sitemaps"]


# ---------------------------------------------------------------- navigateur (Chrome sans écran)

def lire_entetes(dist):
    """En-têtes du bloc `/*` de _headers à rejouer localement (la CSP en rapport seulement, pour voir ses violations)."""
    texte = (dist / "_headers").read_text(encoding="utf-8") if (dist / "_headers").exists() else ""
    m = re.search(r"Content-Security-Policy(?:-Report-Only)?: (.+)", texte)
    return {"Content-Security-Policy-Report-Only": m.group(1)} if m else {}


class Serveur(http.server.SimpleHTTPRequestHandler):
    """dist/ servi comme par Cloudflare Pages : `/` → /fr/, redirections de _redirects, 404.html, plages d'octets (206)."""
    site = None
    entetes = {}

    def log_message(self, *args):
        pass

    def end_headers(self):
        for nom, valeur in self.entetes.items():
            self.send_header(nom, valeur)
        super().end_headers()

    def send_head(self):
        chemin = urllib.parse.unquote(urllib.parse.urlsplit(self.path).path)
        if not chemin.endswith("/") and chemin not in self.site.fichiers and chemin + "/index.html" in self.site.fichiers:
            return self.rediriger(chemin + "/", 301)
        fichier = self.site.fichier(chemin)
        if fichier is None:
            for motif, destination, code in self.site.regles:
                if motif.match(chemin):
                    if code != 200:
                        return self.rediriger(destination, code)
                    fichier = self.site.fichier(destination)
                    break
        if fichier is None:
            return self.servir(self.site.dist / "404.html", 404)
        return self.servir(self.site.dist / fichier.lstrip("/"), 200)

    def rediriger(self, destination, code):
        self.send_response(code)
        self.send_header("Location", destination)
        self.send_header("Content-Length", "0")
        self.end_headers()
        return io.BytesIO(b"")

    def servir(self, fichier, code):
        donnees = fichier.read_bytes()
        plage = re.match(r"bytes=(\d*)-(\d*)$", self.headers.get("Range", ""))
        if plage and code == 200:
            debut = int(plage.group(1) or 0)
            fin = min(int(plage.group(2)) if plage.group(2) else len(donnees) - 1, len(donnees) - 1)
            self.send_response(206)
            self.send_header("Content-Range", f"bytes {debut}-{fin}/{len(donnees)}")
            donnees = donnees[debut:fin + 1]
        else:
            self.send_response(code)
        self.send_header("Content-Type", self.guess_type(str(fichier)))
        self.send_header("Content-Length", str(len(donnees)))
        self.send_header("Accept-Ranges", "bytes")
        self.end_headers()
        return io.BytesIO(donnees)


class ServeurLocal(http.server.ThreadingHTTPServer):
    def handle_error(self, request, client_address):
        pass  # Chrome et Lighthouse coupent des connexions en cours de route


def servir(dist, depot):
    """Serveur local de dist/ sur un port libre, dans un fil ; à arrêter par .shutdown()."""
    Serveur.site, Serveur.entetes = Site(dist, depot), lire_entetes(dist)
    serveur = ServeurLocal(("127.0.0.1", 0), functools.partial(Serveur, directory=str(dist)))
    threading.Thread(target=serveur.serve_forever, daemon=True).start()
    return serveur


def chrome():
    for chemin in (os.environ.get("CHROME", ""), "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                   shutil.which("google-chrome") or "", shutil.which("chromium") or ""):
        if chemin and Path(chemin).exists():
            return chemin
    return None


def pages_a_visiter(site):
    """Pages types et, pour l'accueil et la fiche, leurs versions dans les autres langues (hreflang)."""
    pages = []
    for nom, chemin in PAGES:
        pages.append({"nom": nom, "chemin": chemin})
        fichier = site.fichier(chemin)
        if nom in TRADUITES and fichier:
            html = (site.dist / fichier.lstrip("/")).read_text(encoding="utf-8")
            for langue, lien in re.findall(r'<link rel="alternate" hreflang="([a-z]{2})" href="([^"]+)"', html):
                if langue != "fr":
                    pages.append({"nom": f"{nom}-{langue}", "chemin": site.interne(lien, chemin)})
    return pages


def etape_navigateur(dist, depot, sortie):
    executable = chrome()
    if not executable:
        return [constat("navigateur", "bloquant", "Chrome introuvable (variable CHROME)")], ["Chrome absent"]
    site = Site(dist, depot)
    constats = []
    for nom, chemin in PAGES:
        if nom != "404" and not site.fichier(chemin):
            constats.append(constat("navigateur", "bloquant", f"Page type « {nom} » absente de dist/", page=chemin))
    serveur = servir(dist, depot)
    travail = {"chrome": executable, "base": f"http://127.0.0.1:{serveur.server_address[1]}",
               "pages": pages_a_visiter(site), "vues": VUES, "sortie": str(sortie / "captures"),
               "ignorer": [r.pattern for r in site.fonctions]}
    (sortie / "captures").mkdir(parents=True, exist_ok=True)
    (sortie / "navigateur-travail.json").write_text(json.dumps(travail, ensure_ascii=False, indent=1), encoding="utf-8")
    r = subprocess.run(["node", str(RACINE / "recette" / "navigateur.mjs"), str(sortie / "navigateur-travail.json")],
                       capture_output=True, text=True, timeout=1800)
    serveur.shutdown()
    if r.returncode != 0:
        return constats + [constat("navigateur", "bloquant", "Le pilote de Chrome a échoué", (r.stdout + r.stderr)[-2000:])], []
    resultats = json.loads(r.stdout)
    (sortie / "navigateur.json").write_text(json.dumps(resultats, ensure_ascii=False, indent=1), encoding="utf-8")
    constats += constats_navigateur(resultats)
    return constats, [f"{len(resultats)} vues de page ({len(travail['pages'])} pages × {len(VUES)} formats)"]


def constats_navigateur(resultats):
    constats = []
    for v in resultats:
        ou = dict(page=v["chemin"], capture=v.get("capture", ""))
        suffixe = f" ({v['vue']})"
        if v.get("echec"):
            constats.append(constat("navigateur", "bloquant", "Page non chargée" + suffixe, v["echec"], **ou))
            continue
        if v["statut"] != (404 if v["nom"] == "404" else 200):
            constats.append(constat("navigateur", "bloquant", f"Réponse {v['statut']}" + suffixe, **ou))
        for erreur in v["erreurs"]:
            constats.append(constat("navigateur", "bloquant", "Erreur JavaScript" + suffixe, erreur, **ou))
        for requete in v["requetes_echouees"]:
            if FACULTATIVES.search(requete):
                constats.append(constat("navigateur", "a_voir", "Donnée facultative absente (bloc masqué)" + suffixe, requete, **ou))
            else:
                constats.append(constat("navigateur", "bloquant", "Ressource introuvable" + suffixe, requete, **ou))
        for violation in v["violations"]:
            constats.append(constat("navigateur", "a_voir", "Violation de la CSP" + suffixe, violation, **ou))
        if v["debordement"] > 1:
            constats.append(constat("navigateur", "bloquant", "La page déborde en largeur" + suffixe,
                                    f"{v['debordement']} px de trop ; élément : {v.get('deborde_par', '?')}", **ou))
        for image in v["images_cassees"]:
            constats.append(constat("navigateur", "bloquant", "Image cassée" + suffixe, image, **ou))
        if v["cartes"] and not v["cartes_dessinees"]:
            constats.append(constat("navigateur", "bloquant", "Carte non dessinée" + suffixe, **ou))
        if v["vue"] == "ordinateur":  # une seule ligne de 64 px et son trait ; en mobile la recherche a sa propre ligne
            etroit = []
            if v["entete_liens_coupes"]:
                etroit.append(", ".join(f"« {lien} »" for lien in v["entete_liens_coupes"]) + " sur plus d'une ligne")
            if v["entete_recherche"] is not None and v["entete_recherche"] < ENTETE_RECHERCHE:
                etroit.append(f"recherche de {v['entete_recherche']} px ({ENTETE_RECHERCHE} au moins)")
            if v["entete_hauteur"] > ENTETE_HAUTEUR:
                etroit.append(f"hauteur de {v['entete_hauteur']} px ({ENTETE_HAUTEUR} au plus)")
            if etroit:
                constats.append(constat("navigateur", "bloquant", "En-tête à l'étroit" + suffixe, " ; ".join(etroit), **ou))
    return constats


# ---------------------------------------------------------------- en ligne

def acces():
    i, s = os.environ.get("CF_ACCESS_CLIENT_ID"), os.environ.get("CF_ACCESS_CLIENT_SECRET")
    return {"CF-Access-Client-Id": i, "CF-Access-Client-Secret": s} if i and s else {}


def curl(url, entetes=None, methode="GET", corps=None):
    """(code, en-têtes en minuscules, corps) sans suivre les redirections (curl : urllib échoue en TLS sur ce Mac)."""
    commande = ["curl", "-sS", "--max-time", "30", "-D", "-", "-o", "-", "-X", methode]
    for nom, valeur in (entetes or {}).items():
        commande += ["-H", f"{nom}: {valeur}"]
    if corps is not None:
        commande += ["--data-binary", corps]
    r = subprocess.run(commande + [url], capture_output=True, timeout=60)
    brut = r.stdout
    tete, _, corps_recu = brut.partition(b"\r\n\r\n")
    while re.match(rb"HTTP/\S+ 100", tete):
        tete, _, corps_recu = corps_recu.partition(b"\r\n\r\n")
    lignes = tete.decode("latin-1").split("\r\n")
    m = re.match(r"HTTP/\S+ (\d+)", lignes[0]) if lignes else None
    if not m:
        return 0, {}, r.stderr.decode("utf-8", "replace")
    entetes_recus = {}
    for ligne in lignes[1:]:
        nom, _, valeur = ligne.partition(":")
        entetes_recus[nom.strip().lower()] = valeur.strip()
    return int(m.group(1)), entetes_recus, corps_recu


def constats_base_avis(lignes, code_video, seed_texte):
    """La base des avis accepte tout ce que le formulaire propose : chaque valeur du seed du commit en base (le 16/12, les 44 valeurs
    des ports manquaient et tout avis de port détaillé était refusé), et la colonne avis.video lisible (migration 026)."""
    sys.path.insert(0, str(RACINE / "site"))
    import verifier_supabase
    constats = []
    if lignes is None:
        constats.append(constat("en_ligne", "bloquant", "Valeurs permises des avis illisibles dans Supabase"))
    else:
        manquantes = verifier_supabase.valeurs_manquantes(lignes, verifier_supabase.valeurs_du_seed(seed_texte))
        if manquantes:
            constats.append(constat("en_ligne", "bloquant", f"{len(manquantes)} valeurs des avis absentes de la base : les avis qui les utilisent sont refusés",
                                    "Exécuter db/seeds/valeurs_permises.sql dans Supabase. " + ", ".join(manquantes[:10])))
    if code_video != 200:
        constats.append(constat("en_ligne", "bloquant", f"Colonne avis.video absente (réponse {code_video})",
                                "Exécuter db/migrations/026_avis_video.sql dans Supabase."))
    return constats


def base_avis(url, jeton, depot):
    """Supabase tel que la fiche port l'appelle (attributs du panneau d'avis), comparé au seed du commit."""
    _, _, page = curl(url + dict(PAGES)["port"], jeton)
    u, k = re.search(rb'data-supabase-url="([^"]*)"', page or b""), re.search(rb'data-supabase-cle="([^"]*)"', page or b"")
    if not u or not k or not u.group(1):
        return [constat("en_ligne", "bloquant", "Panneau d'avis sans Supabase sur la fiche port", page=dict(PAGES)["port"])]
    base, cle = u.group(1).decode(), k.group(1).decode()
    entetes = {"apikey": cle, "Authorization": f"Bearer {cle}"}
    code, _, corps = curl(base + "/rest/v1/valeurs_permises?select=bloc,champ,valeur", entetes)
    try:
        lignes = json.loads(corps) if code == 200 else None
    except ValueError:
        lignes = None
    code_video = curl(base + "/rest/v1/avis?select=video&limit=1", entetes)[0]
    seed = (Path(depot) / "db/seeds/valeurs_permises.sql").read_text(encoding="utf-8")
    return constats_base_avis(lignes, code_video, seed)


def etape_en_ligne(url, cible, sortie, depot, perf_indicative=False):
    url = url.rstrip("/")
    jeton = acces()
    code, entetes, _ = curl(url + "/fr/", jeton)
    if code in (302, 303) and "cloudflareaccess.com" in entetes.get("location", ""):
        return [constat("en_ligne", "bloquant", "Cloudflare Access refuse le robot",
                        "Jeton de service absent ou non autorisé (CF_ACCESS_CLIENT_ID et CF_ACCESS_CLIENT_SECRET).")], []
    constats = []
    code, entetes, corps = curl(url + "/", jeton)  # Pages sert dist/index.html (renvoi vers /fr/) avant _redirects
    if not (code in (301, 302) and entetes.get("location", "").rstrip("/").endswith("/fr") or code == 200 and b"/fr/" in corps):
        constats.append(constat("en_ligne", "bloquant", f"La racine ne mène pas à /fr/ (réponse {code})", page="/"))
    for nom, chemin in PAGES:
        code, entetes, _ = curl(url + chemin, jeton)
        attendu = 404 if nom == "404" else 200
        if code != attendu:
            constats.append(constat("en_ligne", "bloquant", f"Réponse {code} au lieu de {attendu}", page=chemin))
        if nom == "accueil":
            for entete in ("strict-transport-security", "x-content-type-options", "x-frame-options"):
                if entete not in entetes:
                    constats.append(constat("en_ligne", "bloquant", f"En-tête {entete} absent", page=chemin))
            if "content-security-policy" not in entetes and "content-security-policy-report-only" not in entetes:
                constats.append(constat("en_ligne", "bloquant", "Aucune CSP", page=chemin))
            noindex = "noindex" in entetes.get("x-robots-tag", "")
            if noindex != (cible == "dev"):
                constats.append(constat("en_ligne", "bloquant",
                                        "dev ouvert aux moteurs de recherche" if cible == "dev" else "prod en noindex", page=chemin))
    code, _, _ = curl(url + "/fr/i/recette-robot/", jeton)  # itinéraire partagé : réécriture 200 de _redirects
    if code != 200:
        constats.append(constat("en_ligne", "bloquant", f"Lien d'itinéraire partagé en {code} au lieu de 200", page="/fr/i/recette-robot/"))
    for fichier in ("/robots.txt", "/sitemap.xml"):
        code, _, corps = curl(url + fichier, jeton)
        if code != 200:
            constats.append(constat("en_ligne", "bloquant", f"Réponse {code}", page=fichier))
        elif cible == "prod" and fichier == "/sitemap.xml" and url.encode() not in corps:
            constats.append(constat("en_ligne", "bloquant", "Le sitemap ne cite pas les adresses de ce site", page=fichier))
    for essai in range(3):  # code 0 = coupure réseau côté robot (message curl en guise de corps, B8 du 16/12) : on remesure
        code, _, corps = curl(url + "/assets/carte/carriacou.pmtiles", dict(jeton, Range="bytes=0-15"))
        if code:
            break
        time.sleep(5)
    if code != 206 or len(corps) != 16:
        constats.append(constat("en_ligne", "bloquant", f"Tuiles : réponse {code} et {len(corps)} octets au lieu de 206 et 16",
                                page="/assets/carte/carriacou.pmtiles"))
    for chemin, type_, corps_envoye, attendus in API:
        code, _, corps = curl(url + chemin, dict(jeton, **{"Content-Type": type_}), "POST", corps_envoye)
        if code not in attendus:
            constats.append(constat("en_ligne", "bloquant", f"{chemin} répond {code} (attendu : {', '.join(map(str, attendus))})",
                                    corps[:300].decode("utf-8", "replace") if isinstance(corps, bytes) else corps, page=chemin))
    constats += base_avis(url, jeton, depot)
    constats += lighthouse(url, cible, sortie, jeton, perf_indicative)
    return constats, [f"{len(PAGES)} pages, {len(API)} fonctions, la base des avis et {len(PAGES_LIGHTHOUSE)} mesures Lighthouse sur {url}"]


def lighthouse(url, cible, sortie, jeton, perf_indicative=False):
    """perf_indicative : la performance ne bloque pas (GitHub Actions : processeur lent, téléphone simulé plus lent que la réalité)."""
    constats = []
    dossier = sortie / "lighthouse"
    dossier.mkdir(parents=True, exist_ok=True)
    (dossier / "entetes.json").write_text(json.dumps(jeton), encoding="utf-8")
    chemins = dict(PAGES)
    for nom in PAGES_LIGHTHOUSE:
        notes, titres, erreur = {}, {}, ""
        for essai in range(MESURES_LIGHTHOUSE_PAGE.get(nom, MESURES_LIGHTHOUSE)):  # la performance varie d'un passage à l'autre : médiane
            rapport = dossier / f"{nom}-{essai + 1}.json"
            commande = ["npx", "--yes", LIGHTHOUSE, url + chemins[nom], "--quiet", "--output=json", f"--output-path={rapport}",
                        "--only-categories=performance,accessibility,best-practices,seo",
                        # --disable-quic : mesure en HTTP/2. Le simulateur de Lighthouse ne connaît pas HTTP/3 (il le compte comme HTTP/1.1,
                        # une connexion par fichier) : selon le protocole que Chrome choisit, la même page vaut 96 ou 90 (30/12, dix mesures).
                        "--chrome-flags=--headless=new --no-sandbox --disable-quic", f"--extra-headers={dossier / 'entetes.json'}"]
            if cible == "dev":
                commande.append("--skip-audits=is-crawlable,robots-txt")  # dev : noindex voulu ; robots.txt lu sans le jeton Access
            if chrome():
                os.environ.setdefault("CHROME_PATH", chrome())
            r = subprocess.run(commande, capture_output=True, text=True, timeout=600)
            if r.returncode != 0 or not rapport.exists():
                erreur = r.stderr[-1000:]
                continue
            for cle, categorie in json.loads(rapport.read_text(encoding="utf-8"))["categories"].items():
                notes.setdefault(cle, []).append(round((categorie.get("score") or 0) * 100))
                titres[cle] = categorie["title"]
        if not notes:
            constats.append(constat("en_ligne", "bloquant", f"Lighthouse n'a pas pu mesurer « {nom} »", erreur, page=chemins[nom]))
        for cle, valeurs in notes.items():
            note = sorted(valeurs)[len(valeurs) // 2]
            if note < SEUIL_LIGHTHOUSE:
                gravite = "a_voir" if perf_indicative and cle == "performance" else "bloquant"
                constats.append(constat("en_ligne", gravite, f"Lighthouse mobile {titres[cle]} : {note} < {SEUIL_LIGHTHOUSE}",
                                        f"mesures {', '.join(map(str, valeurs))} ; rapports : lighthouse/{nom}-*.json", page=chemins[nom]))
    (dossier / "entetes.json").unlink()
    return constats


# ---------------------------------------------------------------- copie propre et rapport

def copie_propre(commit):
    """Worktree détaché sur ce commit, photos et fonds de carte (hors Git) liés depuis ce dépôt."""
    sys.path.insert(0, str(RACINE / "etl"))
    import binaires  # noqa: E402
    dossier = Path(tempfile.mkdtemp(prefix="portolea-recette-"))
    subprocess.run(["git", "worktree", "add", "-q", "--detach", str(dossier), commit], cwd=RACINE, check=True)
    if (RACINE / ".env").exists():  # réglages du Mac (Supabase, fournisseurs) : le build local ressemble à celui de GitHub
        (dossier / ".env").symlink_to(RACINE / ".env")
    for sous_dossier, motif in binaires.MOTIFS:
        for source in (RACINE / sous_dossier).glob(motif):
            cible = dossier / sous_dossier / source.name
            if not cible.exists():
                cible.parent.mkdir(parents=True, exist_ok=True)
                cible.symlink_to(source)
    return dossier


def construire(depot):
    r = subprocess.run([sys.executable, "site/build.py"], cwd=depot, capture_output=True, text=True, timeout=1800,
                       env=dict(os.environ, PORTOLEA_TRADUCTION_AUTO="0"))
    if r.returncode != 0:
        return [constat("site", "bloquant", "Le build a échoué", (r.stdout + r.stderr)[-3000:])]
    return []


GRAVITES = (("bloquant", "Bloquant"), ("a_voir", "À voir"))


def rapport(sortie, commit, bilans, constats, duree):
    rouge = any(c["gravite"] == "bloquant" for c in constats)
    lignes = [f"# Recette du {datetime.date.today():%d/%m/%Y}, commit {commit}", "",
              f"**{'ROUGE' if rouge else 'VERT'}** : {sum(c['gravite'] == 'bloquant' for c in constats)} bloquant(s), "
              f"{sum(c['gravite'] == 'a_voir' for c in constats)} à voir ({duree / 60:.0f} min).", ""]
    for etape, bilan in bilans.items():
        lignes.append(f"- {etape} : {'; '.join(bilan) or 'non lancé'}")
    for gravite, titre in GRAVITES:
        choisis = [c for c in constats if c["gravite"] == gravite]
        if choisis:
            lignes += ["", f"## {titre}", ""]
        groupes = {}
        for c in choisis:  # même défaut sur plusieurs pages : une ligne
            groupes.setdefault((c["etape"], c["titre"], c["detail"]), []).append(c)
        for (_, _, _), semblables in groupes.items():
            c = semblables[0]
            ligne = f"- [{c['etape']}] {c['titre']}"
            if c["page"]:
                ligne += f" — `{c['page']}`" + (f" et {len(semblables) - 1} autre(s)" if len(semblables) > 1 else "")
            if c["capture"]:
                ligne += f" — [capture]({c['capture']})"
            lignes.append(ligne)
            if c["detail"]:
                lignes.append("  ```\n  " + c["detail"].strip().replace("\n", "\n  ")[:1500] + "\n  ```")
    (sortie / "rapport.md").write_text("\n".join(lignes) + "\n", encoding="utf-8")
    (sortie / "rapport.json").write_text(json.dumps({"commit": commit, "vert": not rouge, "bilans": bilans,
                                                    "constats": constats}, ensure_ascii=False, indent=1), encoding="utf-8")
    return not rouge


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--commit")
    p.add_argument("--etapes", default="tests,site,navigateur")
    p.add_argument("--url")
    p.add_argument("--cible", choices=("dev", "prod"), default="dev")
    p.add_argument("--sortie")
    p.add_argument("--garder", action="store_true", help="garder la copie propre (pour l'agent de recette)")
    p.add_argument("--perf-indicative", action="store_true", help="Lighthouse : la performance est « à voir », pas bloquante (CI)")
    a = p.parse_args(argv)
    etapes = [e for e in a.etapes.split(",") if e]
    inconnues = set(etapes) - set(ETAPES)
    if inconnues or ("en_ligne" in etapes and not a.url):
        p.error(f"étapes inconnues : {inconnues}" if inconnues else "en_ligne demande --url")
    debut = time.time()
    depot = copie_propre(a.commit) if a.commit else RACINE
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=depot, capture_output=True, text=True).stdout.strip()
    sortie = Path(a.sortie) if a.sortie else SORTIES / f"{datetime.datetime.now():%Y-%m-%d-%H%M}-{commit}"
    sortie.mkdir(parents=True, exist_ok=True)
    constats, bilans = [], {}
    try:
        if a.commit and ({"site", "navigateur"} & set(etapes)):
            constats += construire(depot)
        for etape in etapes:
            print(f"… {etape}", flush=True)
            if etape == "tests":
                c, b = etape_tests(depot)
            elif etape == "site":
                c, b = etape_site(depot / "dist", depot)
            elif etape == "navigateur":
                c, b = etape_navigateur(depot / "dist", depot, sortie)
            else:
                c, b = etape_en_ligne(a.url, a.cible, sortie, depot, a.perf_indicative)
            constats += c
            bilans[etape] = b
    finally:
        if a.commit and not a.garder:
            subprocess.run(["git", "worktree", "remove", "--force", str(depot)], cwd=RACINE)
    vert = rapport(sortie, commit, bilans, constats, time.time() - debut)
    for c in constats:  # lisible dans le journal de GitHub Actions sans télécharger le rapport
        if c["gravite"] == "bloquant":
            print(f"BLOQUANT [{c['etape']}] {c['titre']} {c['page']} {c['detail'][:300]!r}")
            if os.environ.get("GITHUB_ACTIONS"):  # annotation : en tête de l'exécution sur GitHub
                print(f"::error title=Recette rouge::{c['titre']} {c['page']}".replace("\n", " ")[:400])
    print(f"{'VERT' if vert else 'ROUGE'} : {sortie / 'rapport.md'}" + (f" (copie propre : {depot})" if a.garder and a.commit else ""))
    return 0 if vert else 1


if __name__ == "__main__":
    sys.exit(main())
