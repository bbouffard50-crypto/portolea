"""Flotte d'une entreprise tirée de son site web (D055, docs/COMPTE-ENTREPRISE.md § Flotte).

Usage : python3 etl/flotte_entreprise.py                              (traite la file flotte_analyses de Supabase)
        python3 etl/flotte_entreprise.py --site https://www.exemple.com  (essai sans base : affiche ce qui serait proposé)
Clés (.env ou environnement) : PORTOLEA_SUPABASE_URL, PORTOLEA_SUPABASE_SERVICE (lit la file, écrit les propositions).
Avec l'accord du pro, relève aussi son logo (PNG, jamais de SVG), deux couleurs et ses bases parmi les ports de Portolea,
proposés à sa validation, puis le prévient par e-mail (RESEND_CLE) à la fin de l'analyse.
Parcours poli : robots.txt respecté, 40 pages au plus du même site, une requête par seconde, robot identifié ; les pages qui
parlent de flotte ou de bateaux d'abord. Reconnaissance sans IA : les modèles du catalogue site/contenu/modeles-bateaux.json
(nom et alias), l'année écrite à côté, la fiche détaillée quand la page est celle d'un seul modèle. Ne garde ni photo, ni nom
de bateau, ni texte : seulement des faits. Les bateaux trouvés sont « proposés » ; le pro les valide dans son espace.
Requêtes par curl (urllib échoue en TLS sur certains serveurs avec le Python du système).
"""
import argparse
import html.parser
import json
import os
import re
import subprocess
import sys
import time
import unicodedata
from pathlib import Path
from urllib.parse import urldefrag, urljoin, urlparse
from urllib.robotparser import RobotFileParser

RACINE = Path(__file__).resolve().parent.parent
CATALOGUE = RACINE / "site/contenu/modeles-bateaux.json"
ROBOT = "PortoleaBot"
AGENT = f"{ROBOT}/1.0 (+https://portolea.com/fr/contact/ ; analyse de flotte demandée par l'entreprise)"
PAGES_MAX = 40
PAUSE = 1.0                      # secondes entre deux requêtes
MOTS_FLOTTE = ("flotte", "fleet", "bateau", "boat", "yacht", "catamaran", "voilier", "sailboat", "sailing", "monocoque", "monohull",
               "location", "charter", "rental", "alquiler", "barco", "velero", "flota")
EXCLUS = re.compile(r"\.(jpe?g|png|gif|webp|svg|avif|pdf|zip|mp4|mov|css|js|ico|xml|json)(\?|$)", re.I)
ANNEE = re.compile(r"\b(19[89]\d|20[0-4]\d)\b")
# Une année de saison ou de tarif (« avril 2026 », « 7 jours 2027 ») n'est pas une année de construction.
SAISON = re.compile(r"\b(janvier|fevrier|mars|avril|mai|juin|juillet|aout|septembre|octobre|novembre|decembre|january|february|march|april|"
                    r"may|june|july|august|september|october|november|december|enero|febrero|marzo|abril|mayo|junio|julio|agosto|"
                    r"septiembre|octubre|noviembre|diciembre|saison|season|temporada|jours?|days?|nuits?|nights?|semaines?|weeks?|"
                    r"tarifs?|prix|price|rates?|promo\w*|offre|depart|arrivee|du|au|a partir|\w*embre|\w*vrier|\w*anvier|vacances|noel|paques|toussaint|holidays?|christmas|easter|navidad)\b")
# Fiche détaillée : (clé, motif, minimum, maximum). Nombre décimal à virgule ou point, unité facultative selon le cas.
NOMBRE = r"(\d{1,4}(?:[.,]\d{1,2})?)"
MULTIPLE = r"(?:([1-4]) ?[x×] ?)?"            # « 2 × 300 l » : deux réservoirs
FICHE = (
    ("longueur_m", rf"\b(?:longueur(?: hors[- ]tout)?|length(?: overall)?|loa|eslora)\W{{0,25}}?{NOMBRE}\s*m\b", 5, 40),
    ("largeur_m", rf"\b(?:largeur|beam|width|manga|bau)\W{{0,25}}?{NOMBRE}\s*m\b", 1.5, 15),
    ("tirant_m", rf"\b(?:tirant d.eau|draft|draught|calado)\W{{0,25}}?{NOMBRE}\s*m\b", 0.3, 4),
    ("cabines", r"\b(?:(\d{1,2}) ?(?:cabines?|cabins?|camarotes?)\b|(?:cabines?|cabins?|camarotes?)\W{0,15}?(\d{1,2})\b)", 1, 12),
    ("couchettes", r"\b(?:(\d{1,2}) ?(?:couchettes?|berths?|literas?|places? (?:pour )?dormir)\b|(?:couchettes?|berths?|sleeps?|literas?)\W{0,15}?(\d{1,2})\b)", 2, 24),
    ("salles_eau", r"\b(?:(\d{1,2}) ?(?:salles? d.eau|salles? de bains?|heads|bathrooms?|banos?|toilettes|wc)\b|(?:salles? d.eau|heads|bathrooms?)\W{0,15}?(\d{1,2})\b)", 1, 10),
    ("eau_l", rf"\b(?:reservoirs? d.eau|eau douce|eau|fresh ?water|water|agua)\W{{0,20}}?{MULTIPLE}{NOMBRE}\s*(?:l|litres?|liters?)\b", 50, 3000),
    ("gasoil_l", rf"\b(?:gasoil|gazole|carburant|diesel|fuel|combustible)\W{{0,20}}?{MULTIPLE}{NOMBRE}\s*(?:l|litres?|liters?)\b", 50, 5000),
)
# Modèles hors catalogue (demande du fondateur, 26/11/2026) : un chantier connu suivi d'un numéro de modèle plausible.
# (chantier tel qu'écrit, nom affiché devant le numéro, constructeur, type, numéro). Ajoutés au catalogue « à vérifier ».
FP = "saba|astrea|elba|tanna|isla|lucia|saona|alegria|aura|samana|helia|lipari|orana|bahia|belize|lavezzi|mahe|athena|venezia|ipanema|salina|galathea|victoria|eleuthera|tobago"
CHANTIERS = (
    (r"lagoon", "Lagoon", "Lagoon", "cata", r"3[7-9]|[4-7]\d|80|[4-7]\d0"),
    (r"bali", "Bali", "Bali", "cata", r"[45][.,]\d"),
    (r"leopard", "Leopard", "Leopard", "cata", r"3[89]|[45]\d"),
    (r"excess", "Excess", "Excess", "cata", r"1\d"),
    (r"nautitech", "Nautitech", "Nautitech", "cata", r"[45]\d"),
    (r"catana", "Catana", "Catana", "cata", r"[4-6]\d"),
    (r"outremer", "Outremer", "Outremer", "cata", r"[45]\d"),
    (r"seawind", "Seawind", "Seawind", "cata", r"1[0-6]\d0"),
    (rf"(?:fountaine pajot |fp )?(?:{FP})", None, "Fountaine Pajot", "cata", r"3[6-9]|[4-8]\d"),
    (r"(?:beneteau )?oceanis(?: yacht)?", "Beneteau Oceanis", "Beneteau", "mono", r"[3-6]\d(?:[.,]\d)?"),
    (r"(?:jeanneau )?sun odyssey", "Jeanneau Sun Odyssey", "Jeanneau", "mono", r"3\d{1,2}|4\d{1,2}|5\d{1,2}"),
    (r"dufour(?: grand large)?", "Dufour", "Dufour", "mono", r"[3-5]\d{2}|[3-6]\d"),
    (r"bavaria(?: cruiser| c)?", None, "Bavaria", "mono", r"[3-5]\d"),
    (r"hanse", "Hanse", "Hanse", "mono", r"[3-6]\d{2}"),
    (r"elan(?: impression)?", "Elan", "Elan", "mono", r"[3-5]\d{1,2}"),
    (r"dehler", "Dehler", "Dehler", "mono", r"[34]\d"),
)
SUFFIXES = {"s2": "S2", "f": "F", "s": "S", "open": "Open", "fly": "Fly", "pc": "PC", "powercat": "PC"}
INCONNU = [(re.compile(rf"(?<![a-z0-9])({motif})[ -]?({numero})(?:[ -]?(s2|open|fly|powercat|pc|f|s))?"
                       r"(?![a-z0-9]|[.,]\d| ?(?:jours?|nuits?|days?|nights?|personnes?|pers|pax|guests?|cabines?|cabins?|m\b|ft|pieds|eur|h\b|%))"),
            affiche, constructeur, type_) for motif, affiche, constructeur, type_, numero in CHANTIERS]
# Bases du loueur : un mot d'ancrage (« notre base du », « port de plaisance de », « based in ») puis le nom d'un port de Portolea.
ANCRE_BASE = re.compile(r"\b(?:(?:notre|nos|la|une|our|charter) bases?(?: nautiques?)?(?: (?:est|is|are|situee?s?|located))*"
                        r"|bases? nautiques?|based|port de plaisance|marina)"
                        r" (?:(?:de|du|des|d'|a|au|aux|en|sur|in|at|of) )?(?:(?:le|la|les|l'|the) )?(?:(?:port de plaisance|marina) (?:de |du |d')?)?"
                        r"([a-z0-9' -]{3,60})")
MOTS_VIDES = {"marina", "port", "plaisance", "le", "la", "les", "l", "the", "de", "du", "des", "d", "yacht", "club", "harbour", "harbor"}
LOGO_EXCLU = re.compile(r"partner|partenaire|footer|payment|paiement|client|sponsor|label|award|avis|review|facebook|instagram|flag|drapeau")
MOTEURS = re.compile(r"\b([1-4])\s*[x×]\s*(\d{2,4})\s*(?:cv|hp|ch)\b")


def normaliser(texte):
    """Minuscules sans accents, espaces simples, une ligne par bloc de la page : la forme sur laquelle on cherche."""
    t = unicodedata.normalize("NFKD", (texte or "").replace("’", "'").replace("×", "x")).encode("ascii", "ignore").decode("ascii").lower()
    t = re.sub(r"[^\S\n]+", " ", t)
    return re.sub(r" ?\n[\s]*", "\n", t).strip()


def motif_modele(nom):
    """« Bali 4.6 » → bali[ -]?4[.,]6, sans chiffre derrière (« Lagoon 42 » ne prend pas « Lagoon 420 »)."""
    parties = [re.escape(p).replace(r"\.", "[.,]") for p in normaliser(nom).split(" ")]
    return re.compile(r"(?<![a-z0-9])" + r"[ -]?".join(parties) + r"(?![a-z0-9]|[.,]\d)")


def charger_catalogue(chemin=CATALOGUE):
    modeles = json.loads(Path(chemin).read_text(encoding="utf-8"))
    for m in modeles:
        m["motifs"] = [motif_modele(n) for n in [m["nom"], *m.get("alias", [])]]
    return modeles


class Page(html.parser.HTMLParser):
    """Texte visible, titre, premier h1 et liens d'une page ; scripts et styles ignorés."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.morceaux, self.liens, self.titre, self.h1 = [], [], "", ""
        self.metas, self.images, self.icones = {}, [], []   # marque : couleur de thème, logos candidats
        self._ignore, self._balise, self._lien = 0, None, None

    def handle_starttag(self, balise, attrs):
        if balise in ("script", "style", "noscript", "svg", "template"):
            self._ignore += 1
        self._balise = balise
        if balise in ("meta", "img", "link"):
            a = dict(attrs)
            if balise == "meta" and a.get("content"):
                self.metas.setdefault((a.get("name") or a.get("property") or "").lower(), a["content"])
            elif balise == "img" and a.get("src"):
                self.images.append((a["src"], " ".join(str(a.get(k) or "") for k in ("class", "id", "alt", "src")).lower()))
            elif balise == "link" and "icon" in (a.get("rel") or "").lower() and a.get("href"):
                self.icones.append(((a.get("rel") or "").lower(), a["href"]))
        if balise == "a":
            self._lien = [dict(attrs).get("href") or "", ""]
        if balise in ("br", "p", "li", "td", "th", "tr", "div", "h1", "h2", "h3", "h4", "dt", "dd", "section"):
            self.morceaux.append("\n")

    def handle_endtag(self, balise):
        if balise in ("script", "style", "noscript", "svg", "template") and self._ignore:
            self._ignore -= 1
        if balise == "a" and self._lien:
            self.liens.append(tuple(self._lien))
            self._lien = None

    def handle_data(self, donnees):
        if self._ignore:
            return
        if self._balise == "title" and not self.titre:
            self.titre = donnees.strip()
        elif self._balise == "h1" and not self.h1 and donnees.strip():
            self.h1 = donnees.strip()
        self.morceaux.append(donnees)
        if self._lien is not None:
            self._lien[1] += donnees

    def texte(self):
        return re.sub(r"[ \t\r\f\v]+", " ", "".join(self.morceaux))


def lire_page(contenu):
    p = Page()
    p.feed(contenu)
    return p


def telecharger(url):
    """(code, type, adresse finale, contenu) par curl ; code 0 si le serveur ne répond pas."""
    r = subprocess.run(["curl", "-s", "-L", "--max-redirs", "4", "-m", "20", "--max-filesize", "3000000", "-A", AGENT,
                        "-w", "\n%{http_code} %{url_effective} %{content_type}", url], capture_output=True)
    corps, _, fin = r.stdout.rpartition(b"\n")
    morceaux = fin.decode("utf-8", "replace").split(" ", 2) + ["", "", ""]
    code = int(morceaux[0]) if morceaux[0].isdigit() else 0
    return code, morceaux[2], morceaux[1] or url, corps.decode("utf-8", "replace")


def hote(url):
    return (urlparse(url).hostname or "").lower().removeprefix("www.")


def robots(site, lire=telecharger):
    """Règles robots.txt du site ; sans fichier lisible, tout est permis (usage courant)."""
    rp = RobotFileParser()
    code, _, _, corps = lire(urljoin(site, "/robots.txt"))
    rp.parse(corps.splitlines() if code == 200 else [])
    return rp


def priorite(href, ancre):
    """Plus c'est petit, plus tôt on lit : pages de flotte et de bateaux d'abord."""
    t = normaliser(href + " " + ancre)
    return -sum(m in t for m in MOTS_FLOTTE)


def trouver(texte, catalogue):
    """[(modèle, début, fin)] des modèles cités ; le nom le plus long l'emporte quand deux se chevauchent (« Lagoon 450 F »)."""
    vus = []
    for m in catalogue:
        for motif in m["motifs"]:
            for x in motif.finditer(texte):
                vus.append((x.start(), x.end(), m))
    vus.sort(key=lambda v: (v[0], -(v[1] - v[0])))
    gardes, fin = [], -1
    for debut, f, m in vus:
        if debut >= fin:
            gardes.append((m, debut, f))
            fin = f
    return gardes


def fiche_detaillee(texte):
    """Les chiffres d'une page de bateau, dans leurs bornes plausibles ; rien d'autre."""
    fiche = {}
    for cle, motif, mini, maxi in FICHE:
        x = re.search(motif, texte)
        if not x:
            continue
        groupes = [g for g in x.groups() if g]
        valeur = float(groupes[-1].replace(",", ".")) * (int(groupes[0]) if len(groupes) == 2 else 1)
        if mini <= valeur <= maxi:
            fiche[cle] = int(valeur) if cle in ("cabines", "couchettes", "salles_eau", "eau_l", "gasoil_l") else round(valeur, 2)
    x = MOTEURS.search(texte)
    if x:
        fiche["moteurs"] = f"{x.group(1)} × {x.group(2)} ch"
    return fiche


def annees_construction(texte, debut, fin):
    """Les années de texte[debut:fin] qui peuvent être celles du bateau : passées ou en cours, sans mot de saison juste avant."""
    return [x.group(1) for x in ANNEE.finditer(texte, debut, fin)
            if int(x.group(1)) <= time.gmtime().tm_year and not SAISON.search(texte[max(0, x.start() - 25):x.start()])]


def couleur(valeur):
    """« #abc » ou « #AABBCC » → « #aabbcc » ; rien pour le reste."""
    v = (valeur or "").strip().lower()
    if re.fullmatch(r"#[0-9a-f]{3}", v):
        v = "#" + "".join(c * 2 for c in v[1:])
    return v if re.fullmatch(r"#[0-9a-f]{6}", v) else None


def vive(hexa):
    """Une couleur de marque : ni blanc, ni noir, ni gris."""
    r, g, b = (int(hexa[i:i + 2], 16) for i in (1, 3, 5))
    return max(r, g, b) - min(r, g, b) >= 40 and 30 <= (r + g + b) / 3 <= 235


def distance(a, b):
    return sum(abs(int(a[i:i + 2], 16) - int(b[i:i + 2], 16)) for i in (1, 3, 5))


def logos_candidats(page, url):
    """Adresses des logos possibles, le plus probable d'abord : image « logo » de la page, puis icône tactile. Jamais de SVG."""
    vus, o = set(), []
    images = [src for src, attrs in page.images if "logo" in attrs and not LOGO_EXCLU.search(attrs)]
    icones = [h for rel, h in page.icones if "apple-touch-icon" in rel] + [h for rel, h in page.icones if "apple-touch-icon" not in rel]
    for src in images + icones:
        cible = urljoin(url, src.strip())
        if cible.startswith(("http://", "https://")) and not re.search(r"\.svg(\?|$)", cible, re.I) and cible not in vus:
            vus.add(cible)
            o.append(cible)
    return o[:4]


def preparer_logo(octets):
    """(PNG ≤ 1 Mo, 600 × 240 au plus ; couleurs vives du logo, la plus présente d'abord) ou None : format inconnu, image illisible, Pillow absent."""
    try:
        from PIL import Image
        import io
        img = Image.open(io.BytesIO(octets))
        if img.format not in ("PNG", "JPEG", "WEBP", "GIF") or img.width < 32 or img.height < 16:
            return None
        img = img.convert("RGBA")
        img.thumbnail((600, 240))
        sortie = io.BytesIO()
        img.save(sortie, "PNG", optimize=True)
        if sortie.tell() > 1048576:
            return None
        compte = {}
        for r, g, b, a in img.resize((64, max(1, round(64 * img.height / img.width))), Image.NEAREST).getdata():
            if a >= 128:
                c = "#%02x%02x%02x" % (r // 24 * 24, g // 24 * 24, b // 24 * 24)   # teintes voisines regroupées
                compte[c] = compte.get(c, 0) + 1
        couleurs, seuil = [], sum(compte.values()) * 0.05
        for c, n in sorted(compte.items(), key=lambda x: -x[1]):   # une teinte par couleur : les voisines (dégradés, JPEG) sont ignorées
            if n >= seuil and vive(c) and all(distance(c, d) >= 90 for d in couleurs):
                couleurs.append(c)
        return sortie.getvalue(), couleurs[:4]
    except Exception:
        return None


def couleurs_marque(theme, du_logo):
    """(principale, accent) : la couleur de thème du site d'abord, puis les couleurs du logo ; l'accent se distingue de la principale."""
    choix = [c for c in [couleur(theme)] if c and vive(c)] + list(du_logo or [])
    principale = choix[0] if choix else None
    accent = next((c for c in choix[1:] if distance(c, principale) >= 120), None) if principale else None
    return principale, accent


def noyau(nom):
    """Les mots qui distinguent un port : « Le Marin, port de plaisance » → ("marin",)."""
    mots = re.split(r"[^a-z0-9]+", normaliser(re.split(r"[,:(]", nom)[0]))
    return tuple(m for m in mots if m and m not in MOTS_VIDES)


def trouver_bases(texte, ports):
    """Ports de Portolea cités après un mot d'ancrage (« notre base du Marin ») : [port]. `ports` : [{ext_key, nom, chemin}]."""
    par_noyau = {}
    for port in ports:
        n = noyau(port["nom"])
        if n and len("".join(n)) >= 4:
            par_noyau.setdefault(n, []).append(port)
    o, vus = [], set()
    for x in ANCRE_BASE.finditer(texte):
        mots = tuple(m for m in re.split(r"[^a-z0-9]+", x.group(1)) if m and m not in MOTS_VIDES)
        for n in sorted(par_noyau, key=len, reverse=True):
            if mots[:len(n)] == n:
                for port in par_noyau[n][:3]:
                    if port["ext_key"] not in vus:
                        vus.add(port["ext_key"])
                        o.append(port)
                break
    return o


def charger_ports():
    """Les ports et marinas de Portolea qui ont une page : [{ext_key, nom, chemin}] (site/donnees.py)."""
    sys.path.insert(0, str(RACINE / "site"))
    import donnees
    d = donnees.charger()
    return [{"ext_key": x["ext_key"], "nom": x["nom"], "chemin": d["chemins_lieux"].get(x["ext_key"])}
            for x in d["lieux"] if x["type"] == "port_marina" and d["chemins_lieux"].get(x["ext_key"])]


def slug(texte):
    return re.sub(r"[^a-z0-9]+", "-", normaliser(texte)).strip("-")[:60]


def modeles_inconnus(texte, catalogue):
    """Modèles cités hors catalogue : [(entrée de catalogue à vérifier, début)]. Le texte d'un modèle connu n'est pas relu."""
    connus = [(d, f) for _, d, f in trouver(texte, catalogue)]
    noms = {normaliser(n) for m in catalogue for n in [m["nom"], *m.get("alias", [])]}
    o, vus = [], set()
    for motif, affiche, constructeur, type_ in INCONNU:
        for x in motif.finditer(texte):
            if any(d < x.end() and x.start() < f for d, f in connus):
                continue
            chantier = (affiche or x.group(1).title()).replace("Fp ", "Fountaine Pajot ")
            if constructeur == "Fountaine Pajot" and not chantier.startswith("Fountaine Pajot"):
                chantier = "Fountaine Pajot " + chantier
            suffixe = SUFFIXES.get(x.group(3) or "", "")
            nom = f"{chantier} {x.group(2).replace(',', '.')}" + (f" {suffixe}" if suffixe else "")
            type_m = "moteur_semi" if suffixe == "PC" else type_
            if normaliser(nom) in noms or nom in vus:
                continue
            vus.add(nom)
            ecrit = " ".join(w.capitalize() for w in x.group(0).split())  # la forme du site (« Oceanis 40 ») devient un alias
            alias = [] if normaliser(ecrit) == normaliser(nom) else [ecrit]
            o.append(({"cle": slug(nom), "nom": nom, "constructeur": constructeur, "type": type_m, "alias": alias, "longueur_m": None,
                       "largeur_m": None, "tirant_m": None, "tirant_court_m": None, "annees": None, "a_verifier": True,
                       "motifs": [motif_modele(n) for n in [nom, *alias]]}, x.start()))
    return o


def ajouter_au_catalogue(catalogue, url, texte, entete):
    """Ajoute à la liste les modèles inconnus de la page (D055, « à vérifier ») ; chiffres de la page s'il s'agit de sa fiche."""
    nouveaux = []
    for m in catalogue:  # page propre d'un modèle ajouté plus tôt dans l'analyse : ses chiffres
        if m.get("_nouveau") and m.get("longueur_m") is None and any(x.search(entete) for x in m["motifs"]):
            fiche = fiche_detaillee(texte)
            m.update({k: fiche[k] for k in ("longueur_m", "largeur_m", "tirant_m") if k in fiche})
    for m, _ in modeles_inconnus(texte, catalogue):
        if any(c["cle"] == m["cle"] for c in catalogue):
            continue
        if any(x.search(entete) for x in m["motifs"]):
            fiche = fiche_detaillee(texte)
            m.update({k: fiche[k] for k in ("longueur_m", "largeur_m", "tirant_m") if k in fiche})
        m["source"] = url[:300]
        m["doute"] = (f"Ajouté automatiquement le {time.strftime('%d/%m/%Y')} depuis {hote(url)} : modèle reconnu par son chantier ; "
                      "chiffres du site du loueur ou absents, à vérifier chez le chantier.")
        catalogue.append(m)
        nouveaux.append(m)
    return nouveaux


def enregistrer_catalogue(catalogue, chemin=CATALOGUE):
    """Ajoute à la fin du fichier les modèles trouvés pendant l'analyse ; les autres entrées ne sont jamais réécrites."""
    nouveaux = [{k: v for k, v in m.items() if k not in ("motifs", "_nouveau")} for m in catalogue if m.get("_nouveau")]
    if not nouveaux:
        return 0
    actuel = json.loads(Path(chemin).read_text(encoding="utf-8"))
    connus = {m["cle"] for m in actuel}
    ajout = [m for m in nouveaux if m["cle"] not in connus]
    if ajout:
        Path(chemin).write_text(json.dumps(actuel + ajout, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return len(ajout)


def analyser_page(url, contenu, catalogue, releve=None, ports=()):
    """Propositions d'une page : modèle, année proche, et la fiche si la page ne parle que d'un modèle (titre ou h1)."""
    p = lire_page(contenu)
    texte = normaliser(p.texte())
    entete = normaliser(p.titre + " " + p.h1)
    for m in ajouter_au_catalogue(catalogue, url, texte, entete):
        m["_nouveau"] = True
    if releve is not None:  # marque : la première page lue (l'accueil) ; bases : toutes les pages
        if "logos" not in releve:
            releve["logos"], releve["theme"] = logos_candidats(p, url), p.metas.get("theme-color")
        for port in trouver_bases(texte, ports):
            releve.setdefault("bases", {}).setdefault(port["ext_key"], dict(port, source_url=url[:300]))
    cites = trouver(texte, catalogue)
    seul = {m["cle"] for m, _, _ in trouver(entete, catalogue)}
    fiche = fiche_detaillee(texte) if len(seul) == 1 else {}
    o = []
    for x, (m, debut, fin) in enumerate(cites):
        # l'année écrite juste après le modèle, sur sa ligne, avant le modèle suivant
        borne = min([fin + 60, cites[x + 1][1] if x + 1 < len(cites) else len(texte)] + [k for k in [texte.find("\n", fin)] if k >= 0])
        annees = annees_construction(texte, fin, borne) or (annees_construction(entete, 0, len(entete)) if m["cle"] in seul else [])
        annee = int(annees[0]) if annees else None
        o.append({"modele_cle": m["cle"], "modele": m["nom"], "annee": annee, "type": m["type"],
                  "fiche": fiche if m["cle"] in seul else {}, "source_url": url[:300]})
    return o, p.liens


def fusionner(propositions, catalogue):
    """Un bateau par (modèle, année) ; la fiche la plus complète gagne ; sans année, seulement si aucune année n'est connue."""
    par = {}
    for b in propositions:
        cle = (b["modele_cle"], b["annee"])
        if cle not in par or len(b["fiche"]) > len(par[cle]["fiche"]):
            par[cle] = b
    avec_annee = {k[0] for k in par if k[1]}
    gardes = [b for k, b in par.items() if k[1] or k[0] not in avec_annee]
    ref = {m["cle"]: m for m in catalogue}
    for b in gardes:  # longueur et tirant : ceux de la page s'il y en a, sinon ceux du chantier
        m = ref[b["modele_cle"]]
        b["longueur_m"] = b["fiche"].pop("longueur_m", None) or m.get("longueur_m")
        b["tirant_m"] = b["fiche"].pop("tirant_m", None) or m.get("tirant_m")
        if m.get("largeur_m") and "largeur_m" not in b["fiche"]:
            b["fiche"]["largeur_m"] = m["largeur_m"]
    return sorted(gardes, key=lambda b: (b["modele"], b["annee"] or 0))


def parcourir(site, catalogue, lire=telecharger, pause=PAUSE, pages_max=PAGES_MAX, releve=None, ports=()):
    """(propositions, pages lues) : site du même hôte, robots.txt respecté, pages de flotte d'abord.
    `releve` (dictionnaire) reçoit en plus les logos candidats, la couleur de thème et les bases trouvées parmi `ports`."""
    if not re.match(r"^https?://", site or ""):
        raise ValueError("adresse du site invalide")
    regles, origine = robots(site, lire), hote(site)
    a_lire, vues, propositions, lues = [(0, 0, site)], {urldefrag(site)[0]}, [], 0
    while a_lire and lues < pages_max:
        a_lire.sort()
        _, profondeur, url = a_lire.pop(0)
        if not regles.can_fetch(ROBOT, url):
            continue
        time.sleep(pause)
        code, type_, finale, contenu = lire(url)
        lues += 1
        if code != 200 or "html" not in (type_ or "html") or hote(finale) != origine:
            continue
        trouves, liens = analyser_page(finale, contenu, catalogue, releve, ports)
        propositions += trouves
        if profondeur >= 3:
            continue
        for href, ancre in liens:
            cible = urldefrag(urljoin(finale, href.strip()))[0]
            if (cible in vues or not cible.startswith(("http://", "https://")) or hote(cible) != origine or EXCLUS.search(cible)):
                continue
            vues.add(cible)
            a_lire.append((priorite(cible, ancre), profondeur + 1, cible))
    return fusionner(propositions, catalogue), lues


# ---- Supabase (clé de service) ----
def reglage(nom):
    """Variable d'environnement, sinon sa ligne NOM=… dans .env (hors Git)."""
    if os.environ.get(nom):
        return os.environ[nom]
    env = RACINE / ".env"
    for ligne in env.read_text(encoding="utf-8").splitlines() if env.exists() else []:
        if ligne.startswith(f"{nom}="):
            return ligne.split("=", 1)[1].strip().strip('"')
    return ""


def configuration():
    return {"url": reglage("PORTOLEA_SUPABASE_URL").rstrip("/"), "service": reglage("PORTOLEA_SUPABASE_SERVICE")}


def appeler(config, chemin, methode="GET", corps=None):
    cmd = ["curl", "-s", "-m", "30", "-X", methode, "-H", f"apikey: {config['service']}", "-H", "Content-Type: application/json",
           "-H", "Prefer: return=representation"]
    if config["service"].startswith("eyJ"):  # ancienne clé service_role (JWT)
        cmd += ["-H", f"Authorization: Bearer {config['service']}"]
    if corps is not None:
        cmd += ["--data-binary", json.dumps(corps)]
    r = subprocess.run(cmd + [config["url"] + chemin], capture_output=True, text=True)
    donnees = json.loads(r.stdout) if r.stdout.strip() else None
    if isinstance(donnees, dict) and donnees.get("code"):
        raise RuntimeError(donnees.get("message") or donnees["code"])
    return donnees


def nouveaux(propositions, existants):
    """Les propositions absentes de la flotte (même modèle et même année, sans tenir compte de la casse)."""
    connus = {(e["modele"].lower(), e.get("annee") or 0) for e in existants}
    return [b for b in propositions if (b["modele"].lower(), b["annee"] or 0) not in connus]


def telecharger_octets(url):
    """Le fichier (3 Mo au plus) par curl ; vide si le serveur refuse."""
    r = subprocess.run(["curl", "-s", "-L", "--max-redirs", "4", "-m", "20", "--max-filesize", "3000000", "-A", AGENT, "-f", url], capture_output=True)
    return r.stdout if r.returncode == 0 else b""


def envoyer_logo(config, chemin, png):
    """Dépose le logo proposé dans le bucket « logos », dossier de l'entreprise (clé de service)."""
    r = subprocess.run(["curl", "-s", "-m", "30", "-X", "POST", "-H", f"apikey: {config['service']}", "-H", f"Authorization: Bearer {config['service']}",
                        "-H", "Content-Type: image/png", "--data-binary", "@-", "-w", "%{http_code}", "-o", os.devnull,
                        f"{config['url']}/storage/v1/object/logos/{chemin}"], input=png, capture_output=True)
    return r.stdout.decode().strip() == "200"


def proposer_marque(config, entreprise_id, releve, octets=telecharger_octets):
    """Logo et couleurs trouvés sur le site → entreprises.marque_proposee, que le propriétaire reprend ou ignore. Renvoie ce qui est proposé."""
    marque, du_logo = {}, []
    for adresse in releve.get("logos") or []:
        pret = preparer_logo(octets(adresse))
        if not pret:
            continue
        png, du_logo = pret
        chemin = f"{entreprise_id}/logo-{int(time.time())}.png"
        if envoyer_logo(config, chemin, png):
            marque["logo_chemin"] = chemin
        break
    principale, accent = couleurs_marque(releve.get("theme"), du_logo)
    if principale:
        marque["couleur_principale"] = principale
    if accent:
        marque["couleur_accent"] = accent
    if marque:
        marque["trouve_le"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        appeler(config, f"/rest/v1/entreprises?id=eq.{entreprise_id}", "PATCH", {"marque_proposee": marque})
    return marque


def proposer_bases(config, entreprise_id, releve):
    """Bases trouvées et pas encore connues de l'entreprise → entreprise_bases, « proposées ». Renvoie leur nombre."""
    bases = list((releve.get("bases") or {}).values())
    if not bases:
        return 0
    connues = {b["ext_key"] for b in appeler(config, f"/rest/v1/entreprise_bases?entreprise_id=eq.{entreprise_id}&select=ext_key") or []}
    ajout = [{"entreprise_id": entreprise_id, "ext_key": b["ext_key"], "nom": b["nom"][:120], "chemin": b["chemin"], "source": "site",
              "source_url": b["source_url"], "statut": "propose"} for b in bases if b["ext_key"] not in connues]
    if ajout:
        appeler(config, "/rest/v1/entreprise_bases", "POST", ajout)
    return len(ajout)


def prevenir(config, analyse, resume):
    """E-mail de fin d'analyse au membre qui l'a demandée (Resend) ; rien sans RESEND_CLE ni demandeur. Vrai si l'e-mail est parti."""
    cle, membre = reglage("RESEND_CLE"), analyse.get("demande_par")
    if not cle or not membre:
        return False
    adresse = (appeler(config, f"/auth/v1/admin/users/{membre}") or {}).get("email")
    if not adresse:
        return False
    site = reglage("PORTOLEA_URL").rstrip("/")
    ou = f"{site}/fr/compte/#entreprise" if site else "votre espace Portolea, onglet « Mon entreprise »"
    corps = {"from": reglage("VERIFICATION_EXPEDITEUR") or "Portolea <onboarding@resend.dev>", "to": [adresse],
             "subject": "Portolea : l’analyse de votre site est terminée",
             "text": f"Bonjour,\n\nL’analyse de votre site web est terminée : {resume}\n\nRien n’est publié sans vous : validez ou corrigez "
                     f"ce que nous avons trouvé dans {ou}.\n\nVous pouvez couper cette lecture de votre site à tout moment, au même endroit.\n\n— Portolea"}
    r = subprocess.run(["curl", "-s", "-m", "30", "-X", "POST", "-H", f"Authorization: Bearer {cle}", "-H", "Content-Type: application/json",
                        "--data-binary", json.dumps(corps), "-w", "%{http_code}", "-o", os.devnull, "https://api.resend.com/emails"],
                       capture_output=True, text=True)
    return r.stdout.strip() == "200"


def traiter_file(config, catalogue, lire=telecharger, pause=PAUSE, chemin=CATALOGUE, ports=None, octets=telecharger_octets, courriel=prevenir):
    file = appeler(config, "/rest/v1/flotte_analyses?statut=eq.a_faire&select=id,entreprise_id,demande_par,entreprises(site_web,analyse_site)&order=demande_le")
    if file and ports is None:
        ports = charger_ports()
    for a in file or []:
        filtre = f"/rest/v1/flotte_analyses?id=eq.{a['id']}"
        appeler(config, filtre, "PATCH", {"statut": "en_cours"})
        e = a.get("entreprises") or {}
        fin = {"statut": "fini", "fini_le": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        try:
            if not e.get("analyse_site") or not e.get("site_web"):
                fin.update(pages=0, trouves=0, message="Analyse du site désactivée ou site web absent.")
            else:
                releve = {}
                propositions, lues = parcourir(e["site_web"], catalogue, lire, pause, releve=releve, ports=ports)
                existants = appeler(config, f"/rest/v1/flotte?entreprise_id=eq.{a['entreprise_id']}&select=modele,annee")
                ajout = [dict(b, entreprise_id=a["entreprise_id"], source="site", statut="propose") for b in nouveaux(propositions, existants)]
                if ajout:
                    appeler(config, "/rest/v1/flotte", "POST", ajout)
                resume = [f"{len(ajout)} nouveau(x) bateau(x) proposé(s)" if propositions else "aucun modèle de bateau reconnu"]
                try:  # marque et bases (migration 008) : un échec ici ne retire rien à la flotte
                    marque = proposer_marque(config, a["entreprise_id"], releve, octets)
                    if marque:
                        resume.append(" et ".join(n for n, k in (("logo", "logo_chemin"), ("couleurs", "couleur_principale")) if k in marque) + " trouvé(s)")
                    bases = proposer_bases(config, a["entreprise_id"], releve)
                    if bases:
                        resume.append(f"{bases} base(s) proposée(s)")
                except Exception as x:
                    print(f"analyse {a['id']} : marque et bases non enregistrées ({str(x)[:120]})")
                fin.update(pages=lues, trouves=len(propositions), message=(", ".join(resume) + ".").capitalize()[:300])
        except Exception as x:  # un site injoignable ne bloque pas la file
            fin.update(statut="erreur", message=str(x)[:300])
        appeler(config, filtre, "PATCH", fin)
        print(f"analyse {a['id']} : {fin['statut']}, {fin.get('message', '')}")
        try:
            if fin["statut"] == "fini" and courriel(config, a, fin.get("message", "")):
                appeler(config, filtre, "PATCH", {"notifie_le": fin["fini_le"]})
        except Exception as x:
            print(f"analyse {a['id']} : e-mail non envoyé ({str(x)[:120]})")
    n = enregistrer_catalogue(catalogue, chemin)
    if n:
        print(f"{n} modèle(s) ajouté(s) au catalogue, à vérifier : {CATALOGUE.relative_to(RACINE)}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--site", help="essai sur un site, sans base")
    args = ap.parse_args()
    catalogue = charger_catalogue()
    if args.site:
        releve = {}
        propositions, lues = parcourir(args.site, catalogue, releve=releve, ports=charger_ports())  # essai : rien n'est écrit
        nouveaux = [m["nom"] for m in catalogue if m.get("_nouveau")]
        du_logo = next((p[1] for p in (preparer_logo(telecharger_octets(u)) for u in releve.get("logos") or []) if p), [])
        print(json.dumps({"pages": lues, "bateaux": propositions, "modeles_hors_catalogue": nouveaux, "logos": releve.get("logos"),
                          "couleurs": couleurs_marque(releve.get("theme"), du_logo), "bases": [b["nom"] for b in (releve.get("bases") or {}).values()]},
                         ensure_ascii=False, indent=2))
        return
    config = configuration()
    if not config["url"] or not config["service"]:
        sys.exit("Ajoutez PORTOLEA_SUPABASE_URL et PORTOLEA_SUPABASE_SERVICE (clé de service) à .env ou à l'environnement.")
    traiter_file(config, catalogue)


if __name__ == "__main__":
    main()
