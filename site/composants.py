"""Briques partagées par les pages : modèles à remplir, rose d'abri, questions-réponses, JSON-LD, dates, distances."""
import html
import json
import math
import os
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent / "design-system"))
sys.path.insert(0, str(ICI.parent / "etl"))
import bassin  # noqa: E402
import build_icones as icones  # noqa: E402

SITE_URL = os.environ.get("PORTOLEA_URL") or "https://portolea.example"  # nom de domaine à choisir (vide sur GitHub = non réglé)
LANGUE = "fr"
ICONE = re.compile(r"\{\{icone:([a-z0-9-]+)\}\}")
CHAMP = re.compile(r"\{\{([a-z_0-9]+)\}\}")
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre",
        "décembre"]
RAYON_TERRE = 3440.065  # milles marins
e = html.escape


def remplir(gabarit, valeurs):
    """Remplace {{icone:nom}} par l'icône et {{champ}} par sa valeur. Un champ inconnu est une erreur."""
    texte = ICONE.sub(lambda m: icones.svg(m.group(1)), gabarit)
    inconnus = set(CHAMP.findall(texte)) - set(valeurs)
    if inconnus:
        raise KeyError(f"champs sans valeur : {sorted(inconnus)}")
    return CHAMP.sub(lambda m: str(valeurs[m.group(1)]), texte)


def icones_du_modele(texte):
    return set(ICONE.findall(texte))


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


def noeuds_site():
    """L'organisation et le site, communs au JSON-LD de toutes les pages."""
    site = f"{SITE_URL}/"
    return [
        {"@type": "Organization", "@id": f"{site}#organisation", "name": "Portolea", "url": site,
         "description": f"Guide nautique collaboratif {bassin.courant()['complement'][LANGUE]['de']} : mouillages, ports et marinas.",
         "logo": {"@type": "ImageObject", "url": f"{site}assets/marque/apple-touch-icon.png", "width": 180, "height": 180},
         "sameAs": ["https://www.linkedin.com/company/portolea/", "https://www.facebook.com/portolea", "https://www.youtube.com/@portolea"],
         "founder": {"@type": "Person", "name": "Benoit Bouffard", "sameAs": "https://www.linkedin.com/in/benoit-bouffard-19587b1b/"}},
        {"@type": "WebSite", "@id": f"{site}#site", "name": "Portolea", "url": site, "inLanguage": LANGUE,
         "publisher": {"@id": f"{site}#organisation"}},
    ]


def json_ld(graphe):
    """Le bloc JSON-LD, sans séquence « </ » qui fermerait la balise script."""
    return json.dumps({"@context": "https://schema.org", "@graph": graphe}, ensure_ascii=False).replace("</", "<\\/")


def rose(abrites, description, exposes=()):
    """Rose d'abri en rose des vents marine (D037) : une branche par secteur, longues aux points cardinaux, la moitié droite
    ombrée ; dessinée à l'assemblage ; `exposes` : les secteurs d'où la houle fait rouler (D024)."""
    centre, base = 66, 9

    def point(rayon, degres):
        a = math.radians(degres - 90)
        return f"{centre + rayon * math.cos(a):.2f} {centre + rayon * math.sin(a):.2f}"

    o = [f'<svg viewBox="0 0 132 132" role="img" aria-label="{e(description)}">']
    branches = list(enumerate(["N", "NE", "E", "SE", "S", "SO", "O", "NO"]))
    for i, nom in branches[1::2] + branches[::2]:  # les cardinales par-dessus
        degres, pointe = i * 45, 34 if i % 2 else 50
        classe = ("n-rose__secteur n-rose__secteur--abrite" if nom in abrites
                  else "n-rose__secteur n-rose__secteur--expose" if nom in exposes else "n-rose__secteur")
        o.append(f'<path class="{classe}" d="M{point(pointe, degres)} L{point(base, degres + 45)} L{centre} {centre} '
                 f'L{point(base, degres - 45)}Z"/><path class="n-rose__ombre" d="M{point(pointe, degres)} '
                 f'L{point(base, degres + 45)} L{centre} {centre}Z"/>')
    o.append(f'<circle class="n-rose__moyeu" cx="{centre}" cy="{centre}" r="3"/>')
    for nom, degres in (("N", 0), ("E", 90), ("S", 180), ("O", 270)):
        x, y = point(60, degres).split()
        o.append(f'<text class="n-rose__cardinal" x="{x}" y="{y}">{nom}</text>')
    return "".join(o) + "</svg>"


def typo(x):
    """Espaces insécables du français avant « : ; ? ! » et à l'intérieur des guillemets, dans tout le texte de `x`.

    Les clés « lieu » sont des identifiants de lieu : elles restent telles quelles.
    """
    if isinstance(x, str):
        return re.sub(r" ([:;?!»])", "\u00a0\\1", x).replace("« ", "«\u00a0")
    if isinstance(x, list):
        return [typo(v) for v in x]
    if isinstance(x, dict):
        return {k: v if k == "lieu" else typo(v) for k, v in x.items()}
    return x


def date_fr(iso):
    """« 2026-11-20 » -> « 20 novembre 2026 »."""
    annee, mois, jour = (int(x) for x in iso.split("-"))
    return f"{'1er' if jour == 1 else jour} {MOIS[mois - 1]} {annee}"


def milles(a, b):
    """Distance orthodromique en milles marins entre deux points (lat, lon)."""
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * RAYON_TERRE * math.asin(math.sqrt(h))


def degres_minutes(lat, lon):
    """(12.4581674, -61.4872764) -> « 12°27,49′ N  61°29,24′ O », séparés par deux espaces insécables."""
    def dm(valeur, positif, negatif):
        a = abs(valeur)
        degres = int(a)
        return f"{degres}°{(a - degres) * 60:05.2f}′ {positif if valeur >= 0 else negatif}".replace(".", ",")
    return f"{dm(lat, 'N', 'S')}  {dm(lon, 'E', 'O')}"
