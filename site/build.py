"""Assemble le site statique.

Usage : python3 site/build.py
  dist/fr/…/index.html, dist/assets/…    le site, tel qu'il sera hébergé (il lui faut un serveur web)
  dist/robots.txt, sitemap.xml, llms.txt   pour les moteurs de recherche et les assistants d'IA
  dist/apercu/<page>.html                  chaque page en un seul fichier, à ouvrir directement (double-clic) ;
                                           les liens vers une autre page assemblée mènent à son aperçu
  dist/apercu/<page>-artifact.html         la même, sans doctype ni <head> ni <body>, pour la publier en artifact
  dist/assets/photos/, dist/assets/carte/  photos des fiches (etl/photos.py), fonds de carte et polices, copiés tels quels

Pages : l'accueil (page_accueil.py), une fiche par fichier de site/contenu/lieux/ (page_lieu.py), une fiche
automatique pour chaque autre escale placée (fiche_auto.py), les pages du compte (page_compte.py, D038). Aperçus : l'accueil, les fiches rédigées et ECHANTILLONS.
Les fichiers de site/pages/ sont des modèles avec des champs {{…}} : ils ne s'affichent pas seuls.

Les pages sont du HTML, du CSS et du JavaScript sans dépendance ; ce script ne fait que les assembler
avec les données (comptages, liens, carte). Il sera remplacé par le générateur du site (Astro, CLAUDE.md §4).
"""
import base64
import hashlib
import json
import re
import os
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

ICI = Path(__file__).resolve().parent
RACINE = ICI.parent
sys.path.insert(0, str(ICI))
import disque  # noqa: E402  (audit P-E1 : fichiers construits sur disque)
import donnees  # noqa: E402
import fiche_auto  # noqa: E402
import page_accueil  # noqa: E402
import page_compte  # noqa: E402
import panneau_avis  # noqa: E402
import page_proposer  # noqa: E402
import page_itineraire  # noqa: E402  (D040 : générateur d'itinéraire)
import page_carte  # noqa: E402  (D060 lot B : carte du bassin)
import page_calendrier  # noqa: E402  (D127 : calendrier des événements)
import page_partage  # noqa: E402  (D048 : itinéraire partagé, /fr/i/{jeton}/)
import page_equipiers  # noqa: E402  (D120 : bourse aux équipiers)
import page_regates  # noqa: E402  (D120 lot 6 : une page par régate)
import page_missions  # noqa: E402  (D120 lot 7 : missions et emplois en mer)
import page_trajets  # noqa: E402  (D120 lot 8 : pages par trajet et par port de départ)
import page_bourse_seo  # noqa: E402  (D120 : pages par zone, guides bateau-stop et convoyage, maillage)
import page_preparer  # noqa: E402  (D125 : préparer sa croisière, par bassin)
import classement  # noqa: E402
import page_lieu  # noqa: E402
import page_zone  # noqa: E402
import reperes  # noqa: E402  (D112 : repères de carte)
import taginfo  # noqa: E402  (D133 : tags OSM lus, pour Taginfo)
import evenements  # noqa: E402
import maj_fiches  # noqa: E402  (D076 : date de mise à jour des fiches)
sys.path.append(str(ICI.parent / "etl"))
import indexnow  # noqa: E402  (D084)
import i18n  # noqa: E402  (D043 : versions dans les autres langues)
from composants import SITE_URL, e, icones, json_ld, noeuds_site, questions_reponses, remplir  # noqa: E402,F401  (SITE_URL : lu par les tests)
import build_tokens as tokens  # noqa: E402  (chemin ajouté par composants)

DIST = RACINE / "dist"
ESBUILD = RACINE / "outils/minification/node_modules/.bin/esbuild"  # D105 : minification de dist/
# Polices (woff2, OFL) hébergées avec le site : déclarées dans design-system/project/tokens.json, préchargées par les pages.
POLICES = "\n".join(f'<link rel="preload" href="{e(p)}" as="font" type="font/woff2" crossorigin>' for p in tokens.preloads())
SCRIPTS = ["site.js", "recherche.js", "carte.js", "carte-zones.js", "accueil.js", "lieu.js", "meteo.js", "maree.js", "frequentation.js", "zone.js", "compte.js", "papiers.js", "avis.js", "proposer.js",
           "itineraire.js", "itineraire-page.js", "itineraire-envoi.js", "partage.js", "mesure.js", "equipiers.js", "bourse-compte.js", "missions.js"]  # D040 : le moteur de calcul, puis sa page ; D048 : envoi, partage ; D078 : mesure d'audience
SYMBOLES_RECHERCHE = ("anchor", "sailboat", "hammer", "map-pin")  # dessinées par recherche.js
# Champ de recherche de l'en-tête (D031), avec les icônes que recherche.js dessine dans ses suggestions.
RECHERCHE_ENTETE = (
    f'<form class="s-entete__recherche h-recherche" role="search" action="/{donnees.LANGUE}/recherche/" data-recherche-entete>'
    + icones.svg("search") + '<div class="h-combo"><input id="q-entete" class="h-recherche__saisie" type="search" name="q" '
    'placeholder="Chercher un mouillage, un port, une île" aria-label="Chercher un mouillage, un port ou une île" autocomplete="off">'
    '</div><svg class="s-symboles" aria-hidden="true" focusable="false">'
    + "".join(f'<symbol id="i-{n}" viewBox="0 0 24 24">{icones.chemins(n)}</symbol>' for n in SYMBOLES_RECHERCHE)
    + "</svg></form>")
# Fichiers binaires copiés tels quels : (dossier source, dossier dans dist/, motif).
COPIES = [(ICI / "contenu/photos", "assets/photos", "*.webp"), (ICI / "assets/carte", "assets/carte", "*"),
          (ICI / "assets/vendor", "assets/vendor", "*.js"),  # bibliothèques de carte (etl/vendor.py), chargées par carte.js
          (ICI / "assets/vendor/tesseract", "assets/vendor/tesseract", "*"),  # D099 : lecture des photos de papiers, sur l’appareil
          (ICI / "assets/polices", "assets/polices", "*.woff2"),
          (ICI / "assets/photos-fondateur", "assets/photos-fondateur", "*.webp"),  # D039 : qui sommes-nous, licence Portolea
          (ICI / "contenu/illustrations", "assets/illustrations", "*.webp"),  # D060 : héros de l'accueil (etl/illustrations.py)
          (ICI / "assets/drapeaux", "assets/drapeaux", "*.png"),  # etl/drapeaux.py
          (ICI / "assets/marque", "assets/marque", "*"),  # D050 : symbole, favicon, icône iOS
          (RACINE / "data/meteo", "meteo", "*.json"),  # prévisions de etl/meteo.py (PORTOLEA_METEO : servies ailleurs)
          (RACINE / "data/frequentation", "frequentation", "*.json")]  # relevés AIS de etl/frequentation_ais.py (PORTOLEA_FREQUENTATION)


SYMBOLE = "assets/marque/portolea-symbole.svg"  # logo de l'en-tête et du pied (D050), intégré aux aperçus

# Fiches automatiques dont on produit aussi l'aperçu (fond de carte intégré) : une par grande zone.
ECHANTILLONS = ["guadeloupe-basse-terre-deshaies-baie-et-quai-du-bourg",
                "saint-vincent-et-les-grenadines-bequia-port-elizabeth-admiralty-bay-mouillage-principal",
                "sainte-lucie-marigot-bay"]


def fiches():
    """Les fiches rédigées, dans l'ordre alphabétique de leur fichier."""
    return sorted(p.stem for p in (ICI / "contenu/lieux").glob("*.json"))


def robots():
    return "\n".join(["User-agent: *", "Allow: /", "Disallow: /apercu/", "Disallow: /go/",
                      f"Disallow: /{donnees.LANGUE}/proposer-un-lieu/",  # compte et recherche : noindex, lisible par les moteurs (17/12/2026)
                      *(f"Disallow: /{lg}/i/" for lg in i18n.LANGUES),
                      "", f"Sitemap: {SITE_URL}/sitemap.xml", ""])


def plan_du_site(pages):
    """lastmod : la date de mise à jour de la fiche (D076), sinon celle des données."""
    lignes = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    lignes += [f"  <url><loc>{e(p['url'])}</loc><lastmod>{p.get('maj') or donnees.DATE_DONNEES_ISO}</lastmod></url>" for p in pages if not p.get("noindex")]
    return "\n".join(lignes + ["</urlset>", ""])


def resume_pour_ia(d, t, pages_lieux):
    """llms.txt : présentation du site, de ses destinations et de ses fiches, en Markdown, pour les assistants d'IA."""
    o = ["# Portolea", "",
         f"> Guide nautique collaboratif {donnees.DU_BASSIN}, {donnees.ETENDUE} : mouillages, ports et marinas. Pour chaque "
         f"lieu, le fond, l’abri, les règles et les services à terre. {t['lieux']} lieux dans {t['pays']} pays et "
         f"territoires, données vérifiées le {donnees.DATE_DONNEES}.", "",
         "Informations indicatives, non destinées à la navigation : les coordonnées sont des repères, pas des points "
         "d’approche. Consultez les cartes marines et les bulletins officiels.", "",
         f"- [{page_carte.TITRE}]({SITE_URL}{page_carte.CHEMIN}) : toutes les destinations sur une carte, un clic ouvre la page d’une île ou d’un pays.", ""]
    for region, texte, destinations in donnees.destinations(d):
        o += [f"## {region}", "", texte, ""]
        o += [f"- [{x['nom']}]({SITE_URL}{x['url']}) : {x['n']} {'lieu' if x['n'] == 1 else 'lieux'}" for x in destinations]
        o.append("")
    if pages_lieux:
        o += ["## Fiches", ""] + [f"- [{p['titre'].split(' | ')[0]}]({p['url']}) : {p['description']}" for p in pages_lieux] + [""]
    o += ["## Informations", "", f"- [Préparer sa croisière]({SITE_URL}/fr/preparer-sa-croisiere/)",
          f"- [Questions fréquentes]({SITE_URL}/fr/questions-frequentes/)", f"- [Avertissement de navigation]({SITE_URL}/fr/avertissement/)",
          f"- [Crédits et sources]({SITE_URL}/fr/credits/)", ""]
    return "\n".join(o)


def page_introuvable():
    """Page servie par l'hébergeur pour toute adresse sans fichier (pages légales et compte pas encore construits)."""
    contenu = "\n".join([
        '<div class="s-contenu">', '<section class="s-section">', '<header class="s-section__tete">',
        '<p class="t-etiquette">Erreur 404</p>', '<h1 class="t-h1">Cette page n’existe pas encore</h1>',
        '<p class="t-lead s-section__chapo">Cette page est en préparation. Cherchez une escale depuis l’accueil, '
        f'ou parcourez <a href="/{donnees.LANGUE}/{donnees.BASSIN}/">toutes les destinations</a>.</p>', '</header>',
        f'<p><a class="n-btn n-btn--primaire" href="/{donnees.LANGUE}/">Chercher une escale</a></p>', '</section>', '</div>'])
    return {"nom": "404", "chemin": "404.html", "url": f"{SITE_URL}/404", "titre": "Page introuvable | Portolea",
            "description": "Cette page n’existe pas encore sur Portolea.", "json_ld": json_ld(noeuds_site()),
            "contenu": contenu, "contenu_apercu": None, "symboles": "", "scripts": ["site.js"], "index": False}


def page_recherche():
    """Résultats d'une recherche (?q=…), remplis par recherche.js : filtres par type, lieux proches d'une position.
    Hors plan du site et des moteurs (noindex) ; l'en-tête n'a pas son propre champ sur cette page."""
    filtres = (("", "Tout"), ("zone", "Îles et pays"), ("mouillage", "Mouillages"), ("top", "Top mouillages"), ("port", "Ports"))
    contenu = "\n".join([
        '<div class="s-contenu">', '<section class="s-section r-page" data-resultats>',
        '<h1 class="t-h1">Recherche</h1>',
        f'<form class="r-form" action="/{donnees.LANGUE}/recherche/" method="get" role="search">',
        '<div class="n-recherche h-combo">' + icones.svg("search")
        + '<input id="q-page" class="n-champ__saisie" type="search" name="q" autocomplete="off" spellcheck="false" '
        'enterkeyhint="search" placeholder="Un lieu, une île, un port, des coordonnées" aria-label="Chercher un lieu, une île ou un port"></div>',
        '<button class="n-btn n-btn--primaire" type="submit">Chercher</button>',
        '<button class="n-btn n-btn--secondaire r-autour" type="button" data-autour>' + icones.svg("locate-fixed") + "Autour de moi</button>",
        "</form>",
        '<div class="n-filtres" role="group" aria-label="Type de lieu">'
        + "".join(f'<button class="n-filtre" type="button" data-filtre="{t}" aria-pressed="{str(not t).lower()}">{e(n)}</button>'
                  for t, n in filtres) + "</div>",
        '<p class="r-compte" aria-live="polite"></p>', '<ol class="r-liste"></ol>',
        f'<p class="r-proposer">Vous ne trouvez pas un mouillage, un port ou un quai&nbsp;? '  # D077
        f'<a class="n-btn n-btn--secondaire" href="/{donnees.LANGUE}/proposer-un-lieu/">{icones.svg("map-pin-plus")}Proposer un lieu</a></p>',
        f'<noscript><p>La recherche a besoin de JavaScript. Parcourez <a href="/{donnees.LANGUE}/{donnees.BASSIN}/">toutes les destinations</a>.</p></noscript>',
        '<svg class="s-symboles" aria-hidden="true" focusable="false">'
        + "".join(f'<symbol id="i-{n}" viewBox="0 0 24 24">{icones.chemins(n)}</symbol>' for n in SYMBOLES_RECHERCHE) + "</svg>",
        "</section>", "</div>"])
    return {"nom": "recherche", "chemin": f"{donnees.LANGUE}/recherche/index.html", "url": f"{SITE_URL}/{donnees.LANGUE}/recherche/",
            "titre": "Recherche | Portolea", "description": f"Chercher un mouillage, un port ou une île {donnees.DU_BASSIN} sur Portolea.",
            "json_ld": json_ld(noeuds_site()), "contenu": contenu, "contenu_apercu": None, "symboles": "", "scripts": ["site.js"],
            "index": False, "noindex": True}


def page_fixe(nom, titre, description, valeurs=None, graphe=None):
    """Page sans données, écrite dans site/pages/<nom>.html (D039 : qui sommes-nous, contact ; D060 : guide, questions fréquentes,
    avertissement, crédits). Sans aperçu. `graphe(contenu, url)` : les nœuds JSON-LD propres à la page, après ceux du site."""
    contenu = remplir((ICI / "pages" / f"{nom}.html").read_text(encoding="utf-8"), valeurs or {})
    url = f"{SITE_URL}/{donnees.LANGUE}/{nom}/"
    return {"nom": nom, "chemin": f"{donnees.LANGUE}/{nom}/index.html", "url": url,
            "titre": f"{titre} | Portolea", "description": description,
            "json_ld": json_ld(noeuds_site() + (graphe(contenu, url) if graphe else [])), "contenu": contenu,
            "contenu_apercu": None, "symboles": "", "scripts": ["site.js"], "index": False}


def ariane(titre, url):
    """Fil d'Ariane d'une page fixe en données structurées : Portolea › la page."""
    return {"@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "Portolea", "item": f"{SITE_URL}/{donnees.LANGUE}/"},
        {"@type": "ListItem", "position": 2, "name": titre, "item": url}]}


def questions(titre):
    """Nœuds JSON-LD d'une page à questions visibles (data-faq-q / data-faq-r, D060) : FAQPage et fil d'Ariane."""
    def graphe(contenu, url):
        return [{"@type": "FAQPage", "@id": url, "url": url, "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": r}} for q, r in questions_reponses(contenu)]},
            ariane(titre, url)]
    return graphe


def chiffres_du_site(d, a_construire, photos, videos):
    """Qui sommes-nous : fiches publiées, pays et territoires couverts, photos et vidéos qu'elles affichent."""
    cles = {json.loads((ICI / "contenu/lieux" / f"{nom}.json").read_text(encoding="utf-8"))["lieu"] if fiche is None else fiche["lieu"]
            for nom, fiche, _ in a_construire}
    pays = {l["zone_key"].split("/")[0] for l in d["lieux"] if l["ext_key"] in cles}
    return {"n_fiches": str(len(a_construire)), "n_pays": str(len(pays)),
            "n_photos": str(sum(len(photos.get(c, [])) for c in cles)), "n_videos": str(sum(len(videos.get(c, [])) for c in cles))}


def modeles_bateaux():
    """Catalogue des modèles de location (D055) pour l'espace membre : nom, alias, type et dimensions du chantier."""
    cles = ("cle", "nom", "alias", "type", "longueur_m", "largeur_m", "tirant_m")
    modeles = json.loads((ICI / "contenu/modeles-bateaux.json").read_text(encoding="utf-8"))
    return json.dumps([{k: m[k] for k in cles if m.get(k) is not None} for m in modeles], ensure_ascii=False, separators=(",", ":"))


CINE3D = ("ciel", "mer", "vent", "bateau", "scene")  # D086 : l'ordre compte, la scène branche les quatre autres


def cine3d():
    """Le cinéma 3D en un fichier (D086), chargé au clic sur « Dérouler le voyage » : les modules de site/assets/cine3d/."""
    tete = "/* Portolea — cinéma 3D : ciel, mer, vent, bateau, scène (site/assets/cine3d/, docs/CINEMA-3D.md). */\n"
    return tete + "\n".join((ICI / "assets/cine3d" / f"{m}.js").read_text(encoding="utf-8") for m in CINE3D)


def itineraire_large(moteur):
    """Points au large du pion 3D (D086, etl/points_au_large.py), liés au graphe de navigation : relus tant que le graphe
    ne change pas, recalculés sinon (environ 75 s sur 8 cœurs). Sans Pillow ni fond de carte, l'ancien fichier reste et la
    page garde la 2D (elle compare le nombre de nœuds)."""
    cle = hashlib.sha256(json.dumps([moteur["noeuds"], moteur["aretes"]], separators=(",", ":")).encode("utf-8")).hexdigest()[:16]
    chemin = ICI / "contenu/itineraire-large.json"
    try:
        actuel = json.loads(chemin.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        actuel = {}
    if actuel.get("cle") != cle:
        try:
            import points_au_large
            actuel = dict(points_au_large.calculer(moteur, ICI / f"assets/carte/{donnees.B['fond']}.pmtiles"), cle=cle)
            chemin.write_text(json.dumps(actuel, separators=(",", ":")) + "\n", encoding="utf-8")
        except (ImportError, OSError) as err:
            print(f"Points au large non recalculés ({err}) : le cinéma reste en 2D", file=sys.stderr)
    return json.dumps(actuel, separators=(",", ":"))


def hebergeur():
    """Fichiers lus par Cloudflare Pages : la racine mène à l'accueil ; tant que le domaine n'est pas choisi,
    le site en ligne reste hors des moteurs de recherche (ses adresses canoniques pointent vers portolea.example)."""
    fichiers = {"_redirects": f"/ /{donnees.LANGUE}/ 302\n"}
    if SITE_URL.endswith(".example"):
        fichiers["_headers"] = "/*\n  X-Robots-Tag: noindex\n"
    return fichiers


def securite(fichiers):
    """D082 : en-têtes de sécurité de toutes les pages. CSP bloquante depuis le 07/12/2026 (recettes sans violation,
    mesure d'audience vérifiée en production) ; le robot de recette la rejoue en rapport seulement pour en lister les
    violations. Scripts en ligne autorisés par leur empreinte."""
    en_ligne = sorted({base64.b64encode(hashlib.sha256(s.encode("utf-8")).digest()).decode()
                       for c, v in fichiers.items() if c.endswith(".html") and isinstance(v, str)
                       for s in re.findall(r"<script>(.*?)</script>", v, re.S)})
    ailleurs = " ".join(sorted({re.match(r"https://[^/]+", u).group(0) for u in
                                (page_compte.configuration()["url"], page_lieu.METEO_URL, page_lieu.FREQUENTATION_URL)
                                if u.startswith("https://")}))
    ga = "https://www.googletagmanager.com https://*.google-analytics.com https://*.analytics.google.com"
    turnstile = "https://challenges.cloudflare.com"  # anti-robots du formulaire de contact (audit D100)
    csp = "; ".join([
        "default-src 'self'", "script-src 'self' 'wasm-unsafe-eval' " + " ".join(f"'sha256-{h}'" for h in en_ligne) + f" {ga} {turnstile}",
        "style-src 'self' 'unsafe-inline'", f"img-src 'self' data: blob: https://i.ytimg.com {ailleurs} {ga}",
        f"connect-src 'self' {ailleurs} {ga} {turnstile}", "worker-src 'self' blob:", f"frame-src https://www.youtube-nocookie.com {turnstile}",
        "font-src 'self'", "object-src 'none'", "base-uri 'self'", "form-action 'self'", "frame-ancestors 'self'"])
    return ("/*\n  Strict-Transport-Security: max-age=31536000; includeSubDomains\n  X-Content-Type-Options: nosniff\n"
            "  X-Frame-Options: SAMEORIGIN\n"  # Referrer-Policy : défaut des navigateurs ; un doublon s'ajouterait au no-referrer des partages
            "  Permissions-Policy: geolocation=(self), camera=(), microphone=(), payment=(), usb=()\n"
            f"  Content-Security-Policy: {re.sub(' +', ' ', csp)}\n")


def feuille():
    """Une seule feuille de styles : tokens, composants, site."""
    composants = (RACINE / "design-system/project/components/bundle.css").read_text(encoding="utf-8")
    composants = re.sub(r'^@import url\("[^"]+"\);\n', "", composants)  # polices : @font-face de tokens.css
    return "\n".join([tokens.build_css(), composants, (ICI / "assets/site.css").read_text(encoding="utf-8")])


def polices_integrees(styles):
    """La feuille des aperçus porte les fichiers de police en données : ils s'ouvrent sans serveur."""
    def donnees_police(m):
        octets = (ICI / "assets/polices" / m.group(1)).read_bytes()
        return f'url("data:font/woff2;base64,{base64.b64encode(octets).decode("ascii")}")'
    return re.sub(r'url\("/assets/polices/([^"]+)"\)', donnees_police, styles)


RUBRIQUES = ("carte", "antilles", "itineraires", "preparer-sa-croisiere", "equipiers", "qui-sommes-nous")


def rubrique_active(html, chemin, cartes):
    """Marque aria-current="page" sur les liens de navigation de l'en-tête qui mènent à la rubrique de la page."""
    actives = set(chemin.split("/")[1:2]) | ({"carte"} if cartes else set())
    motif = "|".join(re.escape(r) for r in RUBRIQUES if r in actives)
    if not motif:
        return html
    entete, fin, reste = html.partition("</header>")
    return re.sub(rf'(<a class="n-btn n-btn--discret") (href="/{donnees.LANGUE}/(?:{motif})/)', r'\1 aria-current="page" \2', entete) + fin + reste


def liens_bassins(gabarit, bassins):
    """Nav et pied du gabarit : un lien par bassin publié (D101, D109). Avec un seul bassin, les libellés restent génériques."""
    seul = len(bassins) == 1
    lg = donnees.LANGUE
    menu, destinations, hubs = [], [], []
    for b in bassins:
        chemin, nom, du = donnees.bassin.chemin(b, lg), b["nom"][lg], b["complement"][lg]["de"]
        menu.append(f'<a class="n-btn n-btn--discret" href="{chemin}">{{{{icone:map}}}}<span>{"Destinations" if seul else nom}</span></a>')
        destinations.append(f'<li><a href="{chemin}">{"Toutes les destinations" if seul else f"Destinations {du}"}</a></li>')
        hubs += [f'<li><a href="{chemin}{donnees.TYPES["mouillage"][0]}/">Mouillages {du}</a></li>',
                 f'<li><a href="{chemin}{donnees.TYPES["port_marina"][0]}/">Ports et marinas {du}</a></li>']
    carte = [f'<li><a href="{page_carte.CHEMIN}">{page_carte.TITRE}</a></li>']
    carte += [f'<li><a href="{page_carte.chemin(b)}">{page_carte.titre(b)}</a></li>' for b in bassins if b["cle"] != donnees.B["cle"]]
    return (gabarit.replace("{{nav_bassins}}", "\n            ".join(menu)).replace("{{carte_titre}}", page_carte.TITRE)
            .replace("{{pied_bassins}}", "\n          ".join(destinations + carte + hubs)))


class _Brouillon(str):
    """Marque d'un texte de page rangé sur disque (sa clé dans les brouillons) ; jamais None, pour les tests `is None`."""


def ranger(page, brouillons):
    """La page, ses textes longs (contenu, aperçu, JSON-LD, symboles) rangés dans `brouillons` (audit P-E1)."""
    for cle in ("contenu", "contenu_apercu", "json_ld", "symboles"):
        if isinstance(page.get(cle), str):
            brouillons[f"{len(brouillons)}"] = page[cle]
            page[cle] = _Brouillon(len(brouillons) - 1)
    return page


def sortir(page, cle, brouillons):
    """Le texte `cle` de la page, relu des brouillons s'il y a été rangé : lu une fois par l'assemblage, il en sort et ne
    revient pas en mémoire."""
    v = page[cle]
    return brouillons.pop(str(v)) if isinstance(v, _Brouillon) else v


def assembler():
    d = donnees.charger()
    publies = donnees.bassins_publies(d) or [donnees.B]  # D109 : la nav, le pied et l'accueil ne citent que les bassins publiés
    gabarit = liens_bassins((ICI / "pages/gabarit.html").read_text(encoding="utf-8"), publies)
    corps = re.search(r"<!-- corps -->\n(.*)<!-- /corps -->", gabarit, re.S).group(1)
    a_construire = [(nom, None, True) for nom in fiches()]  # (nom de fiche, fiche automatique ou None, aperçu)
    redigees = {json.loads((ICI / "contenu/lieux" / f"{nom}.json").read_text(encoding="utf-8"))["lieu"] for nom in fiches()}
    photos, videos = fiche_auto.photos_validees(), fiche_auto.videos_validees()
    for lieu in fiche_auto.escales(d, redigees):
        nom = fiche_auto.nom_fiche(d, lieu)
        proches = [(v, page_lieu.distance(lieu, v)) for v in page_lieu.voisins(d, lieu)]
        fiche = fiche_auto.construire(d, lieu, proches, photos.get(lieu["ext_key"], []), videos.get(lieu["ext_key"], []))
        a_construire.append((nom, fiche, nom in ECHANTILLONS))
    # Classement des mouillages (D045) : tous les scores d'abord, chaque fiche connaît ensuite son rang et la note de ses voisins
    scores = dict(page_lieu.score_du_lieu(d, nom, fiche) for nom, fiche, _ in a_construire)
    # D115 : le genre affiché (en-tête, titre, questions) suit le repère, connu seulement maintenant ; fiches automatiques refaites
    for i, (nom, fiche, apercu) in enumerate(a_construire):
        if fiche and fiche["etiquette"] != fiche_auto.etiquette(lieu := d["lieux_par_cle"][fiche["lieu"]]):
            proches = [(v, page_lieu.distance(lieu, v)) for v in page_lieu.voisins(d, lieu)]
            a_construire[i] = (nom, fiche_auto.construire(d, lieu, proches, photos.get(lieu["ext_key"], []), videos.get(lieu["ext_key"], [])), apercu)
    # D109 : un classement par bassin, sur les seuls lieux du bassin ; les fiches et l'itinéraire lisent leur fusion.
    par_bassin = {}
    for b in donnees.bassin.tous():
        v = donnees.vue(d, b)
        cles = {x["ext_key"] for x in v["lieux"]}
        r = classement.calculer(v, {k: s for k, s in scores.items() if k in cles and s and s["genre"] == "mouillage"})
        r["ports"] = classement.calculer(v, {k: s for k, s in scores.items() if k in cles and s and s["genre"] == "port"}, "port")  # D052 : « Top port » à part
        r["notes"].update(r["ports"]["notes"])  # la note d'un port voisin, sur la carte et dans la liste
        par_bassin[b["cle"]] = (v, r)
    rangs = classement.fusionner([r for _, r in par_bassin.values()])
    ici, rangs_ici = par_bassin[donnees.B["cle"]]  # le bassin courant : accueil, carte et itinéraire (lot 3 de D109 : le monde)
    # Audit P-E1 : chaque fiche est datée (D076) dès sa construction, puis son HTML attend sur disque l'assemblage final ;
    # seuls ses titre, chemin et données de recherche restent en mémoire.
    registre, maj_fiches.NOUVEAU, brouillons = maj_fiches.lire(), {}, disque.Fichiers()
    pages_lieux = []
    for nom, fiche, apercu in a_construire:
        page = page_lieu.construire(d, nom, fiche, apercu=apercu, classement_=rangs)
        maj_fiches.NOUVEAU.update(maj_fiches.dater([page], registre, date.today()))
        pages_lieux.append(ranger(page, brouillons))
    exemple = next((p["relatif"] for p in pages_lieux if p["nom"] == "tyrrel-bay"), d["chemins"]["GD/archipel:Grenadines/ile:Carriacou"])
    pages_zones = [p for v, r in par_bassin.values() for p in page_zone.construire(v, {p["relatif"] for p in pages_lieux}, r, par_bassin)]
    meilleurs = (rangs, [par_bassin[b["cle"]][1]["palmares"] for b in publies])  # l'accueil : les meilleurs mouillages du monde
    pages = [page_accueil.construire(ici, exemple, rangs_ici, [donnees.vue(d, b) for b in publies], meilleurs)] + pages_lieux + pages_zones

    styles = feuille()
    scripts = {nom: (ICI / "assets" / nom).read_text(encoding="utf-8") for nom in SCRIPTS}
    index = json.dumps(donnees.index_recherche(d, {p["relatif"] for p in pages_lieux + pages_zones}, page_zone.zones_carte(d),
                                               {p["relatif"]: p["recherche"] for p in pages_lieux}),
                       ensure_ascii=False, separators=(",", ":"))
    # Calendrier des événements (D039) : le générateur d'itinéraire le lit au premier calcul
    agenda = json.dumps(evenements.publics(evenements.lire(), d["chemins_lieux"]), ensure_ascii=False, separators=(",", ":"))
    itineraire_moteur, itineraire_fiches = page_itineraire.donnees_page(d, a_construire, rangs)  # D116 : les escales de tous les bassins
    fichiers = disque.Fichiers({"assets/site.css": styles, "assets/reperes.svg": reperes.sprite(), "assets/recherche.json": index, "assets/evenements.json": agenda,
                "assets/compte.css": (ICI / "assets/compte.css").read_text(encoding="utf-8"),  # pages du compte seulement (D038)
                "assets/papiers.css": (ICI / "assets/papiers.css").read_text(encoding="utf-8"),  # onglet Bateau et équipage (D099)
                "assets/avis.css": (ICI / "assets/avis.css").read_text(encoding="utf-8"),  # panneau d'avis des fiches (D042)
                "assets/avis.json": json.dumps(panneau_avis.donnees(), ensure_ascii=False, separators=(",", ":")),  # son niveau 2
                # Générateur d'itinéraire (D040) : sa feuille, les données du moteur et le contenu des étapes, lus par sa seule page
                "assets/itineraire.css": (ICI / "assets/itineraire.css").read_text(encoding="utf-8"),
                "assets/partage.css": (ICI / "assets/partage.css").read_text(encoding="utf-8"),  # D048 : itinéraire partagé
                "assets/equipiers.css": (ICI / "assets/equipiers.css").read_text(encoding="utf-8"),  # D120 : bourse aux équipiers
                "assets/canaux-bourse.json": page_equipiers.canaux(),  # D120 lot 5 : groupes du bassin, partage fait par le membre
                "assets/modeles-bateaux.json": modeles_bateaux(),  # D055 : catalogue lu par « Ma flotte »
                "assets/itineraire.json": json.dumps(itineraire_moteur, ensure_ascii=False, separators=(",", ":")),
                "assets/itineraire-fiches.json": json.dumps(itineraire_fiches, ensure_ascii=False, separators=(",", ":")),
                "assets/itineraire-cotes.json": (ICI / "contenu/cotes.json").read_text(encoding="utf-8"),  # côtes des planches (etl/portes_passage.py --cotes)
                "assets/itineraire-large.json": itineraire_large(itineraire_moteur), "assets/cine3d.js": cine3d(),  # D086 : cinéma 3D
                **{f"assets/{page_carte.fichier_zones(b)}": json.dumps(page_carte.zones(par_bassin[b["cle"]][0]), ensure_ascii=False, separators=(",", ":"))
                   for b in publies}})  # D060 lot B : zones de la carte du bassin ; sur disque (audit P-E1)
    fichiers.update({f"assets/{nom}": texte for nom, texte in scripts.items()})
    # Les pages lient la feuille, les scripts et l'index avec une version tirée de leur contenu : un navigateur qui
    # garde l'ancienne feuille en cache ne l'applique plus au nouveau HTML.
    version = hashlib.sha256("".join(fichiers[f] for f in sorted(fichiers)).encode("utf-8")).hexdigest()[:8]
    gabarit = gabarit.replace('href="/assets/site.css"', f'href="/assets/site.css?v={version}"')
    gabarit = gabarit.replace('data-index="/assets/recherche.json"', f'data-index="/assets/recherche.json?v={version}"')
    gabarit = gabarit.replace('data-evenements="/assets/evenements.json"', f'data-evenements="/assets/evenements.json?v={version}"')
    page_compte.VERSION = version  # sa feuille est liée depuis le contenu, avec la même version
    fichiers["sw.js"] = (ICI / "assets/sw.js").read_text(encoding="utf-8").replace("__VERSION__", version)  # D135 : à la racine (portée /)
    fichiers["hors-ligne/index.html"] = (ICI / "pages/hors-ligne.html").read_text(encoding="utf-8")  # D135 : servie sans réseau
    fichiers["taginfo.json"] = taginfo.document(SITE_URL)  # D135 : tags OSM lus par l'ETL (Taginfo Projects)

    tete = [f"<style>\n{polices_integrees(styles)}</style>"]
    apercus = {page["relatif"]: f"{page['nom']}.html" for page in pages if page.get("contenu_apercu", True) is not None}

    def vers_apercus(texte):
        return re.sub(r'href="(/[^"]*)"', lambda m: f'href="{apercus.get(m.group(1), m.group(1))}"', texte)

    recherche = page_recherche()
    fixes = [page_fixe("qui-sommes-nous", "Qui sommes-nous", "Portolea, le guide nautique que les équipages écrivent ensemble : "
                       "pourquoi le site existe, qui l’a créé, ce qu’il promet et comment il se finance.", chiffres_du_site(d, a_construire, photos, videos)),
             page_fixe("contact", "Contact", "Écrire à Portolea : une question, une erreur sur une fiche, un lieu à ajouter "
                       "ou une proposition de partenariat.")]
    fixes += [  # D060 : le guide et les questions quittent l'accueil ; avertissement et crédits, exigés par CLAUDE.md §6 et §8
        page_fixe("preparer-sa-croisiere", "Préparer sa croisière",  # D125 : le choix du bassin et ce qui vaut partout
                  "Saison, vents, formalités et monnaies de chaque bassin de navigation, et ce qu’un équipage vérifie avant de "
                  "partir, où qu’il navigue.", page_preparer.valeurs_commune([par_bassin[b["cle"]][0] for b in publies]),
                  graphe=questions("Préparer sa croisière")),
        page_fixe("questions-frequentes", "Questions fréquentes",
                  "Portolea est-il gratuit, d’où viennent les informations, peut-on naviguer avec ses coordonnées : les réponses "
                  "aux questions des équipages.", graphe=questions("Questions fréquentes")),
        page_fixe("avertissement", "Avertissement de navigation",
                  "Portolea donne des informations indicatives : profondeurs, abris et coordonnées sans garantie, à vérifier sur "
                  "les cartes marines et les bulletins officiels.", graphe=lambda c, u: [ariane("Avertissement de navigation", u)]),
        page_fixe("credits", "Crédits, sources et licences",
                  "D’où viennent les cartes, les données et les photos de Portolea : OpenStreetMap, données ouvertes, photos sous "
                  "licence libre et carnets de bord du fondateur.",
                  {"date_donnees": donnees.DATE_DONNEES, "illustrations": page_accueil.mention_illustrations()},
                  graphe=lambda c, u: [ariane("Crédits, sources et licences", u)])]
    fixes += [page_preparer.construire(par_bassin[b["cle"]][0]) for b in publies]  # D125 : « préparer » de chaque bassin
    fixes += [  # D061 : pages légales liées par l'inscription et le pied ; la version affichée est celle que le membre accepte
        page_fixe("conditions", "Conditions d’utilisation",
                  "Les règles de Portolea : compte, avis et photos des membres, licence accordée sur les contributions, modération, "
                  "signalement, comptes entreprise et sécurité de navigation.", {"version_cgu": page_compte.CGU_VERSION},
                  graphe=lambda c, u: [ariane("Conditions d’utilisation", u)]),
        page_fixe("confidentialite", "Politique de confidentialité",
                  "Ce que Portolea garde de vous, pourquoi, chez quels prestataires, combien de temps, et comment exporter ou "
                  "supprimer vos données.", {"version_cgu": page_compte.CGU_VERSION},
                  graphe=lambda c, u: [ariane("Politique de confidentialité", u)]),
        page_fixe("mentions-legales", "Mentions légales", "Éditeur, directeur de la publication et hébergeur du site Portolea.",
                  graphe=lambda c, u: [ariane("Mentions légales", u)])]
    itineraire = page_itineraire.construire()  # D040 : visible par tous, dans le plan du site
    bourse = page_equipiers.construire()  # D120 : la recherche dans le plan du site, l'annonce et la publication hors moteurs
    bourse += page_regates.construire(d["chemins_lieux"], {k: donnees.nom_court(x["nom"]) for k, x in d["lieux_par_cle"].items()})  # lot 6
    bourse += page_missions.construire()  # lot 7 : la liste dans le plan du site, la mission et la publication hors moteurs
    annonces = page_trajets.instantane()
    trajets = page_trajets.construire(annonces, d["lieux_par_cle"], d["chemins_lieux"])  # lot 8 : trajets et ports de départ
    bourse += trajets + page_bourse_seo.construire(d, annonces, trajets)  # SEO : guides (bateau-stop, convoyage) et pages par zone
    hub = next(p for p in bourse if p["contenu"].count(page_equipiers.MAILLAGE))  # D126 : le hub lie les zones, guides, ports et trajets
    hub["contenu"] = hub["contenu"].replace(page_equipiers.MAILLAGE, page_bourse_seo.maillage(bourse))
    fixes.append(page_calendrier.construire(d, publies, {p["relatif"] for p in pages_zones}, {p["relatif"] for p in pages_lieux}, ariane))  # D127
    carte = [page_carte.construire(par_bassin[b["cle"]][0], [par_bassin[x["cle"]][0] for x in publies]) for b in publies]  # D060 lot B, D109 : la carte du monde, et la même ouverte sur chaque autre bassin
    # D084 : une page sans image de partage prend celle de l'accueil
    image_defaut = next(iter(re.findall(r'<meta property="og:image"[^>]*>', pages[0].get("meta_image", ""))), "")
    cartes = {id(p) for p in pages_lieux + pages_zones + carte}  # rubrique « Cartes » de l'en-tête : carte, pays et fiches
    for page in pages + fixes + carte + itineraire + [page_introuvable(), recherche] + page_compte.construire() + page_proposer.construire() + page_partage.construire() + bourse:  # compte, proposer : hors plan du site
        # D031 : recherche.js partout, et un champ de recherche dans l'en-tête (D060 : sur l'accueil aussi, montré par accueil.js
        # quand le héros est passé ; la page de résultats a le sien) ; D078 : mesure.js partout, juste après site.js
        page["scripts"] = [s for nom in page["scripts"] for s in ((nom, "mesure.js", "recherche.js") if nom == "site.js" else (nom,))]
        valeurs = {
            "titre": e(page["titre"]), "description": e(page["description"]), "url_canonique": page["url"],
            "polices": POLICES, "couleur_jour": tokens.color("fond", "light"), "couleur_nuit": tokens.color("fond", "dark"),
            "json_ld": sortir(page, "json_ld", brouillons), "contenu": sortir(page, "contenu", brouillons),
            "symboles": sortir(page, "symboles", brouillons), "attribut_apercu": "",
            "meta_image": ('<meta name="robots" content="noindex, follow">\n' if page.get("noindex") else "") + (page.get("meta_image") or image_defaut),
            "recherche_entete": "" if page is recherche else RECHERCHE_ENTETE,
            "scripts": "\n".join(f'<script src="/assets/{nom}?v={version}" defer></script>' for nom in page["scripts"]),
        }
        fichiers[page["chemin"]] = re.sub(r'(data-zones="/assets/zones[a-z0-9-]*\.json)"', rf'\1?v={version}"',  # D109 : une carte par bassin
                                          rubrique_active(remplir(gabarit, valeurs), page["chemin"], id(page) in cartes).replace('href="/assets/avis.css"', f'href="/assets/avis.css?v={version}"'))
        if page.get("contenu_apercu", True) is None:
            continue
        # Aperçus : la page avec ses styles, ses données et ses scripts, sans dépendre d'aucun autre fichier.
        corps_apercu = [vers_apercus(remplir(corps, {**valeurs, "contenu": sortir(page, "contenu_apercu", brouillons), "attribut_apercu": " data-apercu"}))
                        .replace('<link rel="stylesheet" href="/assets/avis.css">', f'<style>{fichiers["assets/avis.css"]}</style>')
                        .replace(f'src="/{SYMBOLE}"', f'src="data:image/svg+xml;base64,{base64.b64encode((ICI / SYMBOLE).read_bytes()).decode("ascii")}"')]
        if f'href="{reperes.SPRITE}#' in corps_apercu[0]:  # les repères de carte (D112) renvoient au sprite : il entre dans la page
            corps_apercu[0] = corps_apercu[0].replace(f'href="{reperes.SPRITE}#', 'href="#')
            corps_apercu.append(reperes.sprite().replace("<svg ", '<svg class="s-symboles" aria-hidden="true" focusable="false" ', 1))
        if page["index"]:
            corps_apercu.append(f"<script>window.PORTOLEA_INDEX = {index};\nwindow.PORTOLEA_EVENEMENTS = {agenda};</script>")
        corps_apercu += [f"<script>\n{scripts[nom]}</script>" for nom in page["scripts"]]
        fichiers[f"apercu/{page['nom']}.html"] = "\n".join([
            "<!doctype html>", '<html lang="fr">', "<head>", '<meta charset="utf-8">',
            '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">',
            '<meta name="robots" content="noindex">', f"<title>{e(page['titre'])}</title>", *tete, "</head>", "<body>",
            *corps_apercu, "</body>", "</html>"])
        # La publication en artifact ajoute elle-même doctype, <head> et <body>.
        fichiers[f"apercu/{page['nom']}-artifact.html"] = "\n".join([
            '<meta name="claude:viewport-fit-sides" content="cover">', f"<title>{e(page['titre_apercu'])}</title>",
            *tete, *corps_apercu])

    fichiers.update(hebergeur())
    fichiers["robots.txt"] = robots()
    fichiers[f"{indexnow.CLE}.txt"] = indexnow.CLE  # D084 : clé IndexNow, publiée à la racine comme le veut le protocole
    fichiers["sitemap.xml"] = plan_du_site(pages + fixes + carte + itineraire + [b for b in bourse if not b.get("noindex")])
    fichiers["llms.txt"] = resume_pour_ia(d, donnees.totaux(d), pages_lieux)
    fichiers, i18n.RAPPORT = i18n.multilingue(fichiers, d, SITE_URL, scripts)  # D043 : /en/, /de/… + hreflang, sitemaps
    i18n.enregistrer_adresses()  # D124 : adresses publiées, pour rediriger celles qui changeront
    redirections, entetes = page_partage.regles_hebergeur(fichiers)  # D048 : un jeton → la page de partage de sa langue
    r_bourse, e_bourse = page_equipiers.regles_hebergeur(fichiers)  # D120 : une annonce → la page d'annonce de sa langue
    r_missions, e_missions = page_missions.regles_hebergeur(fichiers)  # lot 7 : une mission → la page de mission de sa langue
    redirections, entetes = redirections + r_bourse + r_missions, entetes + e_bourse + e_missions
    regles = [r for r in (redirections + fichiers["_redirects"]).split("\n") if r]
    fixe = lambda r: not re.search(r"[*:]", r.split()[0])
    # Cloudflare : les règles fixes avant celles à « * », sinon elles comptent dans la limite de 100 des dynamiques (19/12)
    fichiers["_redirects"] = "\n".join([r for r in regles if fixe(r)] + [r for r in regles if not fixe(r)]) + "\n"
    # Le noindex d'hebergeur() rejoint le bloc `/*` de securite() : Pages n'applique que le dernier de deux blocs `/*` (D087).
    fichiers["_headers"] = entetes + securite(fichiers) + fichiers.pop("_headers", "").replace("/*\n", "", 1)
    return fichiers


def binaires():
    """{chemin dans dist/ : fichier source} des photos, fonds de carte et polices."""
    return {f"{dest}/{p.relative_to(src).as_posix()}": p
            for src, dest, motif in COPIES for p in sorted(src.rglob(motif)) if p.is_file()}


def ecrire(fichiers):
    if DIST.exists():
        shutil.rmtree(DIST)
    for chemin in fichiers:
        cible = DIST / chemin
        cible.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(fichiers, disque.Fichiers):
            fichiers.copier_vers(chemin, cible)  # sans repasser par la mémoire
        else:
            cible.write_text(fichiers[chemin], encoding="utf-8")
    for chemin, source in binaires().items():
        (DIST / chemin).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, DIST / chemin)
    minifier([DIST / c for c in fichiers if re.fullmatch(r"assets/[^/]+\.(?:js|css)", c)])


def minifier(chemins):
    """Scripts et feuilles de dist/ minifiés en place par esbuild (D105, audit : 132 à 433 Ko de JS par page). Seul dist/
    l'est : les tests, les aperçus et le catalogue des textes (D102) lisent les sources. Les noms de premier niveau ne sont
    pas renommés (scripts classiques, sans regroupement). Sans esbuild (`npm ci --prefix outils/minification`), dist/ part
    tel quel, avec un avertissement."""
    if not chemins:
        return
    if not ESBUILD.exists():
        print("esbuild absent (npm ci --prefix outils/minification) : scripts et feuilles publiés sans minification", file=sys.stderr)
        return
    subprocess.run([str(ESBUILD), *map(str, chemins), "--minify", "--charset=utf8", "--log-level=error", "--allow-overwrite",
                    f"--outdir={DIST / 'assets'}"], check=True)


if __name__ == "__main__":
    fichiers = assembler()
    ecrire(fichiers)
    maj_fiches.ecrire()
    for chemin, texte in fichiers.items():
        print(f"{len(texte.encode('utf-8')) / 1024:7.1f} ko  dist/{chemin}")
    copies = binaires()
    print(f"{sum(p.stat().st_size for p in copies.values()) / 1024:7.1f} ko  {len(copies)} fichiers copiés (photos, carte)")
    # D043 : des textes neufs attendent leur traduction → etl/traduire.py --auto en arrière-plan (il reconstruit ensuite dist/).
    # PORTOLEA_TRADUCTION_AUTO=0 l'empêche (intégration continue, constructions de démonstration).
    attente = [lg for lg, m in i18n.en_attente(i18n.RAPPORT).items() if m]
    if attente and os.environ.get("PORTOLEA_TRADUCTION_AUTO") != "0":
        journal = (RACINE / "data/review/traduction-auto.log").open("a")
        subprocess.Popen([sys.executable, "-u", str(RACINE / "etl/traduire.py"), "--auto"], cwd=RACINE, stdout=journal,
                         stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True)
        print(f"Textes neufs à traduire ({', '.join(attente)}) : traduction lancée en arrière-plan, journal data/review/traduction-auto.log")
