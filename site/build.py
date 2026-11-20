"""Assemble le site statique.

Usage : python3 site/build.py
  dist/fr/index.html, dist/assets/…   le site, tel qu'il sera hébergé (il lui faut un serveur web)
  dist/robots.txt, sitemap.xml, llms.txt   pour les moteurs de recherche et les assistants d'IA
  dist/apercu/accueil.html            la même page en un seul fichier, à ouvrir directement (double-clic)
  dist/apercu/accueil-artifact.html   la même, sans doctype ni <head> ni <body>, pour la publier en artifact

Les fichiers de site/pages/ sont des modèles avec des champs {{…}} : ils ne s'affichent pas seuls.

Les pages sont du HTML, du CSS et du JavaScript sans dépendance ; ce script ne fait que les assembler
avec les données (comptages, liens, carte). Il sera remplacé par le générateur du site (Astro, CLAUDE.md §4).
"""
import html
import json
import math
import os
import re
import shutil
import sys
from html.parser import HTMLParser
from pathlib import Path

ICI = Path(__file__).resolve().parent
RACINE = ICI.parent
sys.path.insert(0, str(ICI))
sys.path.insert(0, str(RACINE / "design-system"))
import build_icones as icones  # noqa: E402
import build_tokens as tokens  # noqa: E402
import carte_hero  # noqa: E402
import donnees  # noqa: E402

DIST = RACINE / "dist"
SITE_URL = os.environ.get("NOOTIC_URL", "https://nootic.example")  # nom de domaine à choisir
POLICES = ("https://fonts.googleapis.com/css2?family=Commissioner:wght@500..700"
           "&family=Source+Sans+3:ital,wght@0,400..700;1,400..600&display=swap")
TITRE = "Guide nautique des Antilles : mouillages et ports | Nootic"
DESCRIPTION = ("Où mouiller aux Antilles ? {n} mouillages, ports et repères de Miami au Venezuela : "
               "fond, abri et règles de chaque lieu. Gratuit, consultable hors ligne.")
PICTO = {"mouillage": "anchor", "port_marina": "sailboat"}
SYMBOLES = ["anchor", "sailboat", "hammer", "map-pin"]  # icônes que le script de la page dessine lui-même
ICONE = re.compile(r"\{\{icone:([a-z0-9-]+)\}\}")
CHAMP = re.compile(r"\{\{([a-z_0-9]+)\}\}")
e = html.escape


def remplir(gabarit, valeurs):
    """Remplace {{icone:nom}} par l'icône et {{champ}} par sa valeur. Un champ inconnu est une erreur."""
    texte = ICONE.sub(lambda m: icones.svg(m.group(1)), gabarit)
    inconnus = set(CHAMP.findall(texte)) - set(valeurs)
    if inconnus:
        raise KeyError(f"champs sans valeur : {sorted(inconnus)}")
    return CHAMP.sub(lambda m: str(valeurs[m.group(1)]), texte)


VIDES = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
BLOCS = {"p", "li", "dd", "div", "ul", "dl"}


class QuestionsReponses(HTMLParser):
    """Relève, dans l'ordre, le texte des éléments marqués data-faq-q (question) et data-faq-r (réponse)."""

    def __init__(self):
        super().__init__()
        self.paires, self._role, self._profondeur, self._morceaux = [], None, 0, []

    def handle_starttag(self, tag, attrs):
        if tag in VIDES:
            return
        if self._role:
            self._profondeur += 1
            return
        noms = {nom for nom, _ in attrs}
        if noms & {"data-faq-q", "data-faq-r"}:
            self._role = "q" if "data-faq-q" in noms else "r"
            self._profondeur, self._morceaux = 1, []

    def handle_endtag(self, tag):
        if not self._role or tag in VIDES:
            return
        self._morceaux.append(" : " if tag == "dt" else " " if tag in BLOCS else "")
        self._profondeur -= 1
        if self._profondeur:
            return
        texte = re.sub(r"\s+", " ", "".join(self._morceaux)).strip()
        if self._role == "q":
            self.paires.append([texte, ""])
        elif self.paires:
            self.paires[-1][1] = texte
        self._role = None

    def handle_data(self, data):
        if self._role:
            self._morceaux.append(data)


def questions_reponses(page):
    lecteur = QuestionsReponses()
    lecteur.feed(page)
    return [tuple(p) for p in lecteur.paires]


def donnees_structurees(url, description, faq):
    """JSON-LD : l'organisation, le site, et la page avec ses questions-réponses visibles."""
    site = f"{SITE_URL}/"
    graphe = [
        {"@type": "Organization", "@id": f"{site}#organisation", "name": "Nootic", "url": site,
         "description": "Guide nautique collaboratif des Antilles : mouillages, ports et marinas."},
        {"@type": "WebSite", "@id": f"{site}#site", "name": "Nootic", "url": site, "inLanguage": donnees.LANGUE,
         "publisher": {"@id": f"{site}#organisation"}},
        {"@type": "FAQPage", "@id": url, "url": url, "name": TITRE, "description": description, "inLanguage": donnees.LANGUE,
         "isPartOf": {"@id": f"{site}#site"}, "dateModified": donnees.DATE_DONNEES_ISO,
         "about": {"@type": "Place", "name": "Antilles", "description": "De Miami au Venezuela"},
         "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": r}} for q, r in faq]},
    ]
    return json.dumps({"@context": "https://schema.org", "@graph": graphe}, ensure_ascii=False).replace("</", "<\\/")


def robots():
    return "\n".join(["User-agent: *", "Allow: /", "Disallow: /apercu/", f"Disallow: /{donnees.LANGUE}/compte/", "",
                      f"Sitemap: {SITE_URL}/sitemap.xml", ""])


def plan_du_site(urls):
    lignes = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    lignes += [f"  <url><loc>{e(u)}</loc><lastmod>{donnees.DATE_DONNEES_ISO}</lastmod></url>" for u in urls]
    return "\n".join(lignes + ["</urlset>", ""])


def resume_pour_ia(d, t):
    """llms.txt : présentation du site et de ses destinations, en Markdown, pour les assistants d'IA."""
    o = ["# Nootic", "",
         f"> Guide nautique collaboratif des Antilles, de Miami au Venezuela : mouillages, ports et marinas. Pour chaque "
         f"lieu, le fond, l’abri, les règles et les services à terre. {t['lieux']} lieux dans {t['pays']} pays et "
         f"territoires, données vérifiées le {donnees.DATE_DONNEES}.", "",
         "Informations indicatives, non destinées à la navigation : les coordonnées sont des repères, pas des points "
         "d’approche. Consultez les cartes marines et les bulletins officiels.", ""]
    for region, texte, destinations in donnees.destinations(d):
        o += [f"## {region}", "", texte, ""]
        o += [f"- [{x['nom']}]({SITE_URL}{x['url']}) : {x['n']} {'lieu' if x['n'] == 1 else 'lieux'}" for x in destinations]
        o.append("")
    o += ["## Informations", "", f"- [Avertissement de navigation]({SITE_URL}/fr/avertissement/)",
          f"- [Crédits et sources]({SITE_URL}/fr/credits/)", ""]
    return "\n".join(o)


def bloc_regions(d):
    o = []
    for region, texte, destinations in donnees.destinations(d):
        liens = "".join(
            f'<li><a class="h-lien" href="{x["url"]}">{e(x["nom"])}<span class="h-lien__n">{x["n"]}'
            f'<span class="s-masque"> {"lieu" if x["n"] == 1 else "lieux"}</span></span></a></li>' for x in destinations)
        o.append(f'<section class="h-region"><h3 class="t-h3">{e(region)}</h3><p class="h-region__texte">{e(texte)}</p>'
                 f'<ul class="h-liens">{liens}</ul></section>')
    return "".join(o)


def bloc_iles(iles):
    o = []
    for ile in iles:
        types = ""
        for t in ile["types"]:
            texte = (f'<a href="{t["hub"]["url"]}" aria-label="{e(ile["nom"])} : {t["texte"]}">{t["texte"]}</a>'
                     if t["hub"] else f'<span>{t["texte"]}</span>')
            types += f'<li>{icones.svg(PICTO[t["type"]])}{texte}</li>'
        o.append(f'<li class="h-ile"><h3 class="h-ile__nom"><a href="{ile["url"]}">{e(ile["nom"])}</a></h3>'
                 f'<p class="h-ile__zone">{e(ile["situation"])}</p><ul class="h-ile__types">{types}</ul></li>')
    return "".join(o)


def bloc_hubs(hubs):
    return "".join(f'<li><a href="{h["url"]}">{e(h["libelle"])} : {h["texte"]}</a></li>' for h in hubs)


def bloc_exemples(exemples):
    return ", ".join(f'<a href="{x["url"]}">{e(x["nom"])}</a>' for x in exemples)


def rose(abrites, description):
    """Rose d'abri à huit secteurs (composant RoseAbri du design system), dessinée à l'assemblage."""
    centre, grand, petit = 66, 50, 18

    def point(rayon, degres):
        a = math.radians(degres - 90)
        return f"{centre + rayon * math.cos(a):.2f} {centre + rayon * math.sin(a):.2f}"

    o = [f'<svg viewBox="0 0 132 132" role="img" aria-label="{e(description)}">']
    for i, nom in enumerate(["N", "NE", "E", "SE", "S", "SO", "O", "NO"]):
        a0, a1 = i * 45 - 22.5, i * 45 + 22.5
        classe = "n-rose__secteur n-rose__secteur--abrite" if nom in abrites else "n-rose__secteur"
        o.append(f'<path class="{classe}" d="M{point(petit, a0)} L{point(grand, a0)} A{grand} {grand} 0 0 1 {point(grand, a1)} '
                 f'L{point(petit, a1)} A{petit} {petit} 0 0 0 {point(petit, a0)}Z"/>')
    for nom, degres in (("N", 0), ("E", 90), ("S", 180), ("O", 270)):
        x, y = point(60, degres).split()
        o.append(f'<text class="n-rose__cardinal" x="{x}" y="{y}">{nom}</text>')
    return "".join(o) + "</svg>"


def symboles():
    return ('<svg class="s-symboles" aria-hidden="true" focusable="false">'
            + "".join(f'<symbol id="i-{n}" viewBox="0 0 24 24">{icones.chemins(n)}</symbol>' for n in SYMBOLES) + "</svg>")


def feuille():
    """Une seule feuille de styles : tokens, composants, site, puis l'animation générée de la carte."""
    composants = (RACINE / "design-system/project/components/bundle.css").read_text(encoding="utf-8")
    composants = re.sub(r'^@import url\("[^"]+"\);\n', "", composants)  # les polices passent par une balise <link>
    return "\n".join([tokens.build_css(), composants, (ICI / "assets/site.css").read_text(encoding="utf-8"),
                      carte_hero.css_animation()])


def assembler():
    gabarit = (ICI / "pages/gabarit.html").read_text(encoding="utf-8")
    accueil = (ICI / "pages/accueil.html").read_text(encoding="utf-8")
    icones.ensure_files(set(ICONE.findall(gabarit + accueil)) | set(SYMBOLES) | set(PICTO.values()) | carte_hero.icones_utilisees())

    d = donnees.charger()
    t = donnees.totaux(d)
    iles = donnees.iles_phares(d)
    contenu = remplir(accueil, {
        "n_lieux": t["lieux"], "n_pays": t["pays"], "n_iles": t["iles"], "date_donnees": donnees.DATE_DONNEES,
        "n_mouillages": t["mouillages"], "n_ports": t["ports"],
        "exemples": bloc_exemples(donnees.exemples(d)),
        "carte_svg": carte_hero.svg(d["lieux"]), "carte_pastilles": carte_hero.pastilles(), "carte_fiches": carte_hero.fiches(),
        "regions": bloc_regions(d), "iles": bloc_iles(iles), "hubs": bloc_hubs(donnees.autres_hubs(d, {i["cle"] for i in iles})),
        "rose": rose({"NE", "E", "SE"}, "Abritée des vents de nord-est à sud-est. Autres secteurs non confirmés."),
        "url_carriacou": d["chemins"]["GD/archipel:Grenadines/ile:Carriacou"],
    })
    description = DESCRIPTION.format(n=t["lieux"])
    url = f"{SITE_URL}/{donnees.LANGUE}/"
    valeurs = {
        "titre": e(TITRE), "description": e(description), "url_canonique": url, "polices": e(POLICES),
        "couleur_jour": tokens.color("fond", "light"), "couleur_nuit": tokens.color("fond", "dark"),
        "json_ld": donnees_structurees(url, description, questions_reponses(contenu)),
        "contenu": contenu, "symboles": symboles(), "attribut_apercu": "",
    }
    styles = feuille()
    script = (ICI / "assets/accueil.js").read_text(encoding="utf-8")
    index = json.dumps(donnees.index_recherche(d), ensure_ascii=False, separators=(",", ":"))

    # Aperçus : la page avec ses styles, ses données et son script, sans dépendre d'aucun autre fichier.
    corps = re.search(r"<!-- corps -->\n(.*)<!-- /corps -->", gabarit, re.S).group(1)
    tete = [f'<link rel="stylesheet" href="{e(POLICES)}">', f"<style>\n{styles}</style>"]
    page_apercu = [
        remplir(corps, {**valeurs, "attribut_apercu": " data-apercu"}),
        f"<script>window.NOOTIC_INDEX = {index};</script>",
        f"<script>\n{script}</script>",
    ]
    local = "\n".join(["<!doctype html>", '<html lang="fr">', "<head>", '<meta charset="utf-8">',
                       '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">',
                       '<meta name="robots" content="noindex">', f"<title>{e(TITRE)}</title>", *tete, "</head>", "<body>", *page_apercu, "</body>", "</html>"])
    # La publication en artifact ajoute elle-même doctype, <head> et <body>.
    artifact = "\n".join(['<meta name="claude:viewport-fit-sides" content="cover">', "<title>Accueil Nootic</title>",
                          *tete, *page_apercu])
    return {
        f"{donnees.LANGUE}/index.html": remplir(gabarit, valeurs),
        "assets/site.css": styles,
        "assets/accueil.js": script,
        "assets/recherche.json": index,
        "apercu/accueil.html": local,
        "apercu/accueil-artifact.html": artifact,
        "robots.txt": robots(),
        "sitemap.xml": plan_du_site([url]),
        "llms.txt": resume_pour_ia(d, t),
    }


def ecrire(fichiers):
    if DIST.exists():
        shutil.rmtree(DIST)
    for chemin, texte in fichiers.items():
        cible = DIST / chemin
        cible.parent.mkdir(parents=True, exist_ok=True)
        cible.write_text(texte, encoding="utf-8")


if __name__ == "__main__":
    fichiers = assembler()
    ecrire(fichiers)
    for chemin, texte in fichiers.items():
        print(f"{len(texte.encode('utf-8')) / 1024:7.1f} ko  dist/{chemin}")
