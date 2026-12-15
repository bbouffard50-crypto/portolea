"""Repères de carte (D112, 15/12/2026, dessins choisis par le fondateur) : sept symboles, un par genre d'escale.

Même forme pour tous : disque, liseré, quatre pointes de rose des vents, dessin, vagues ; une teinte par genre (STYLE). Le dessin
dit le genre : ancre (mouillage à l'ancre), bouée sur sa chaîne, ancre et bouée côte à côte, barre à roue (marina), phare et navire
(port), chalutier (port de pêche), bitte d'amarrage (quai, ponton). Les disques pleins des ports ont un liseré blanc, qui
les détache de l'eau sombre comme de la terre. Sous SEUIL_ROSE pixels, les pointes disparaissent et le liseré s'épaissit :
à 22 px (pastilles des pages de zone, carte dézoomée), les pointes ne seraient plus que du bruit.

Classement d'un lieu (`classer`) : d'abord les faits de la fiche (nature du port, type de mouillage), sinon le sous-type OSM, sinon
le genre seul (ancre pour un mouillage, port pour un port). `enregistrer` garde la classe calculée avec les attributs quand
page_lieu note le lieu (score_du_lieu, avant toute page) ; `cle` la rend à toutes les pages (zone, voisins, accueil, partage)."""
E, EAU, BLANC = "#0F2942", "#4A7796", "#FFFFFF"  # marine et bleu-gris des fichiers du fondateur
# Une teinte par genre (choix du fondateur, 15/12/2026) : (fond, liseré, dessin, vagues, pointes). Les mouillages restent clairs,
# la bouée prend le jaune des marques spéciales du balisage ; les ports ont un disque plein, dessin blanc, liseré blanc qui les
# détache de l'eau sombre comme de la terre.
STYLE = {"ancre": (BLANC, E, E, EAU, E), "bouee": ("#F4D35E", E, E, EAU, E), "ancre_bouee": ("#FBEFC0", E, E, EAU, E),
         "marina": (E, BLANC, BLANC, "#BFD3E2", BLANC), "port": (EAU, BLANC, BLANC, "#BFD3E2", BLANC),
         "peche": ("#2E7D6B", BLANC, BLANC, "#BFD3E2", BLANC), "quai": ("#6B7A86", BLANC, BLANC, "#BFD3E2", BLANC)}
SEUIL_ROSE = 30  # en dessous : sans les pointes, liseré épaissi
CLES = ("ancre", "bouee", "ancre_bouee", "marina", "port", "peche", "quai")
LIBELLE = {"ancre": "Mouillage à l’ancre", "bouee": "Mouillage sur bouées", "ancre_bouee": "Ancre ou bouées", "marina": "Marina",
           "port": "Port", "peche": "Port de pêche", "quai": "Quai, ponton"}
FAMILLE = {"ancre": "mouillage", "bouee": "mouillage", "ancre_bouee": "mouillage", "marina": "port", "port": "port", "peche": "port", "quai": "port"}
PAR_DEFAUT = {"mouillage": "ancre", "port_marina": "port"}
# Type d'installation (referentiel.NATURES, ports et mouillages) -> repère ; port public et port de commerce gardent le phare.
PAR_NATURE = {"marina": "marina", "ancre": "ancre", "bouee": "bouee", "ancre_bouee": "ancre_bouee", "plaisance_public": "port",
              "quai": "quai", "peche": "peche", "commerce": "port"}
# Sous-type OSM ou du guide -> repère, quand la fiche ne dit rien.
PAR_SOUS_TYPE = {"leisure=marina": "marina", "Marina": "marina", "seamark:harbour:category=marina": "marina",
                 "seamark:harbour:category=marina_no_facilities": "marina", "harbour=fishing": "peche",
                 "seamark:harbour:category=fishing": "peche", "Quai de yacht-club": "quai", "Champ de bouées": "bouee"}

# Dessins en coordonnées 64 × 64 (disque de rayon 23 centré en 32,32), sans le disque ni les pointes.
DESSINS = {
    "ancre": (
             '<circle cx="32" cy="19" r="3" fill="none" stroke="{E}" stroke-width="2.5"/>'
             '<line x1="32" y1="22" x2="32" y2="44" stroke="{E}" stroke-width="3" stroke-linecap="round"/>'
             '<line x1="25" y1="26.5" x2="39" y2="26.5" stroke="{E}" stroke-width="2.8" stroke-linecap="round"/>'
             '<path d="M20 35 C20 42, 26 45, 32 45 C38 45, 44 42, 44 35" fill="none" stroke="{E}" stroke-width="3" stroke-linecap="round"/>'),
    "bouee": (
             '<circle cx="34.5" cy="18.5" r="2.5" fill="none" stroke="{E}" stroke-width="2.2"/>'
             '<path d="M26 27 C27 22.5, 30 21, 34 21 C38 21, 40.5 23, 40.5 27.5 L39.5 31.5 L25 29.5 Z" fill="{E}"/>'
             '<path d="M24.5 32.5 L39 34.5 L38 38 C35 39.5, 27 39.5, 24.5 37 Z" fill="{E}"/>'
             '<path d="M18 42.5 Q22.5 40.5 27 42.5 T36 42.5 T45 42.5" fill="none" stroke="{EAU}" stroke-width="2" stroke-linecap="round"/>'
             '<path d="M21 46.5 Q25 44.8 29 46.5 T37 46.5 T43 46.5" fill="none" stroke="{EAU}" stroke-width="1.8" stroke-linecap="round"/>'),
    "ancre_bouee": (
             '<circle cx="23" cy="20" r="2.2" fill="none" stroke="{E}" stroke-width="2"/>'
             '<line x1="23" y1="22.5" x2="23" y2="37.5" stroke="{E}" stroke-width="2.4" stroke-linecap="round"/>'
             '<line x1="18.5" y1="25.5" x2="27.5" y2="25.5" stroke="{E}" stroke-width="2.2" stroke-linecap="round"/>'
             '<path d="M16 31.5 C16 36, 19.5 38, 23 38 C26.5 38, 30 36, 30 31.5" fill="none" stroke="{E}" stroke-width="2.4" stroke-linecap="round"/>'
             '<circle cx="42.5" cy="21" r="2" fill="none" stroke="{E}" stroke-width="2"/>'
             '<path d="M36 28 C37 24.5, 39 23.5, 42 23.5 C45 23.5, 47 25, 47 28.5 L46.2 31.5 L35.5 30 Z" fill="{E}"/>'
             '<path d="M35.2 32.5 L46 34 L45.2 37 C42.5 38, 37.5 38, 35.5 36 Z" fill="{E}"/>'
             '<path d="M17 42 Q22 40 27 42 T37 42 T47 42" fill="none" stroke="{EAU}" stroke-width="2" stroke-linecap="round"/>'
             '<path d="M20 46 Q24.5 44.3 29 46 T38 46 T44 46" fill="none" stroke="{EAU}" stroke-width="1.8" stroke-linecap="round"/>'),
    "marina": (
             '<circle cx="32" cy="32" r="9.5" fill="none" stroke="{E}" stroke-width="3.6"/>'
             '<path d="M32.0 32.0 L32.00 15.50" stroke="{E}" stroke-width="2.6" stroke-linecap="round"/>'
             '<circle cx="32.00" cy="15.50" r="2.2" fill="{E}"/>'
             '<path d="M32.0 32.0 L43.67 20.33" stroke="{E}" stroke-width="2.6" stroke-linecap="round"/>'
             '<circle cx="43.67" cy="20.33" r="2.2" fill="{E}"/>'
             '<path d="M32.0 32.0 L48.50 32.00" stroke="{E}" stroke-width="2.6" stroke-linecap="round"/>'
             '<circle cx="48.50" cy="32.00" r="2.2" fill="{E}"/>'
             '<path d="M32.0 32.0 L43.67 43.67" stroke="{E}" stroke-width="2.6" stroke-linecap="round"/>'
             '<circle cx="43.67" cy="43.67" r="2.2" fill="{E}"/>'
             '<path d="M32.0 32.0 L32.00 48.50" stroke="{E}" stroke-width="2.6" stroke-linecap="round"/>'
             '<circle cx="32.00" cy="48.50" r="2.2" fill="{E}"/>'
             '<path d="M32.0 32.0 L20.33 43.67" stroke="{E}" stroke-width="2.6" stroke-linecap="round"/>'
             '<circle cx="20.33" cy="43.67" r="2.2" fill="{E}"/>'
             '<path d="M32.0 32.0 L15.50 32.00" stroke="{E}" stroke-width="2.6" stroke-linecap="round"/>'
             '<circle cx="15.50" cy="32.00" r="2.2" fill="{E}"/>'
             '<path d="M32.0 32.0 L20.33 20.33" stroke="{E}" stroke-width="2.6" stroke-linecap="round"/>'
             '<circle cx="20.33" cy="20.33" r="2.2" fill="{E}"/><circle cx="32" cy="32" r="3.2" fill="{E}"/>'),
    "port": (
             '<path d="M19.5 38 L26.5 38 L25.5 25 L20.5 25 Z" fill="{E}"/>'
             '<rect x="20.0" y="19" width="6" height="4.5" fill="{E}"/>'
             '<rect x="21.6" y="20" width="2.8" height="2.5" fill="#FFFFFF"/>'
             '<path d="M19.5 19 L23 15.5 L26.5 19 Z" fill="{E}"/>'
             '<path d="M17.0 21.2 H14.5" stroke="{E}" stroke-width="2.2" stroke-linecap="round"/>'
             '<path d="M29.0 21.2 H31.5" stroke="{E}" stroke-width="2.2" stroke-linecap="round"/>'
             '<path d="M31 29 L45.5 29 L43.5 38 L33 38 Z" fill="{E}"/>'
             '<rect x="33.5" y="24.5" width="8" height="4.5" fill="{E}"/>'
             '<rect x="36" y="21" width="3.5" height="3.5" fill="{E}"/>'
             '<path d="M17 43 Q21.5 41 26 43 T35 43 T47 43" fill="none" stroke="{EAU}" stroke-width="2" stroke-linecap="round"/>'
             '<path d="M20 48 Q24.5 46 29 48 T38 48 T44 48" fill="none" stroke="{EAU}" stroke-width="2" stroke-linecap="round"/>'),
    "peche": (
             '<path d="M17 31.5 L47 30 L43.5 37.5 L20.5 37.5 Z" fill="{E}"/>'
             '<path d="M33 30.5 L33 24.5 L41.5 24.5 L40.5 30.2 Z" fill="none" stroke="{E}" stroke-width="2" stroke-linejoin="round"/>'
             '<rect x="35.5" y="22" width="3.5" height="2" fill="{E}"/>'
             '<line x1="27" y1="20" x2="27" y2="31" stroke="{E}" stroke-width="2" stroke-linecap="round"/>'
             '<line x1="27" y1="21.5" x2="19.5" y2="31.5" stroke="{E}" stroke-width="1.8" stroke-linecap="round"/>'
             '<line x1="27" y1="22" x2="33" y2="25" stroke="{E}" stroke-width="1.6" stroke-linecap="round"/>'
             '<path d="M18 41.5 Q22.5 39.5 27 41.5 T36 41.5 T45 41.5" fill="none" stroke="{EAU}" stroke-width="2" stroke-linecap="round"/>'
             '<path d="M21 45.5 Q25 43.8 29 45.5 T37 45.5 T43 45.5" fill="none" stroke="{EAU}" stroke-width="1.8" stroke-linecap="round"/>'),
    "quai": (
             '<path d="M20 26.5 C20 24.5, 22 23.5, 25 23.5 L39 23.5 C42 23.5, 44 24.5, 44 26.5 C44 28, 42.5 29, 40 29 L24 29 C21.5 29, 20 28, 20 26.5 Z" fill="{E}"/>'
             '<rect x="25.5" y="28.5" width="4.5" height="6" fill="{E}"/>'
             '<rect x="34" y="28.5" width="4.5" height="6" fill="{E}"/>'
             '<rect x="18" y="34.5" width="28" height="4.5" rx="1.5" fill="{E}"/>'),
}

_CLES = {}  # ext_key -> repère calculé avec les attributs de la fiche (page_lieu.score_du_lieu)
_NATURES = {}  # ext_key -> type d'installation retenu (D115), pour le libellé


def classer(lieu, nature=None, amarrage=None):
    """Le repère d'un lieu : `nature` (type d'installation, port ou mouillage), sinon `amarrage` (modes du mouillage, « ancre;bouee »),
    sinon son sous-type, sinon le genre. Un mouillage à l'ancre et sur bouées montre les deux ; sur bouées seulement, la bouée."""
    if lieu["type"] in ("port_marina", "mouillage") and nature in PAR_NATURE:
        return PAR_NATURE[nature]
    if lieu["type"] == "port_marina":
        return PAR_NATURE.get(nature or "") or PAR_SOUS_TYPE.get(lieu.get("sous_type") or "", "port")
    if lieu["type"] != "mouillage":
        return None
    modes = {m.strip("? ") for m in (amarrage or "").split(";") if m.strip("? ")}
    if PAR_SOUS_TYPE.get(lieu.get("sous_type") or "") == "bouee":
        modes.add("bouee")
    if "bouee" in modes:
        return "ancre_bouee" if "ancre" in modes else "bouee"
    return "ancre"


def enregistrer(lieu, attributs=None, attributs_port=None):
    """Garde le repère d'un lieu calculé avec ses attributs (mouillage : `nature`, sinon `amarrage` ; port : `nature`)."""
    nature = (attributs_port or {}).get("nature") or (attributs or {}).get("nature")
    c = classer(lieu, nature=nature, amarrage=(attributs or {}).get("amarrage"))
    if c:
        _CLES[lieu["ext_key"]] = c
        _NATURES[lieu["ext_key"]] = nature or ""
    return c


# Le repère « port » (phare) sert au port public et au port de commerce : le libellé les distingue (D115).
LIBELLE_PORT = {"plaisance_public": "Port de plaisance public", "commerce": "Port de commerce"}


def libelle(lieu):
    """Ce que dit l'escale partout où l'on nomme son genre (bulle, étiquettes, en-tête de fiche) : le libellé de son repère, pour
    que le mot et l'icône disent la même chose ; None hors escales."""
    c = cle(lieu)
    if c == "port":
        return LIBELLE_PORT.get(_NATURES.get(lieu["ext_key"], ""), LIBELLE[c])
    return LIBELLE.get(c) if c else None


def connu(lieu):
    """Vrai quand le repère du lieu a été calculé avec ses attributs (page_lieu.score_du_lieu)."""
    return lieu["ext_key"] in _CLES


def cle(lieu):
    """Le repère d'un lieu : celui enregistré avec ses attributs, sinon classé sur son sous-type ; None hors escales."""
    return _CLES.get(lieu["ext_key"]) or classer(lieu)


SPRITE = "/assets/reperes.svg"  # les quatorze symboles (sept repères, avec et sans rose), écrit par build.py


def dessin(cle_, rose):
    """Le contenu d'un repère dans la grille 64 : disque, pointes si `rose`, dessin, aux teintes de son genre (STYLE)."""
    fond, lisere, trait, vagues, pointe = STYLE[cle_]
    disque = f'<circle cx="32" cy="32" r="23" fill="{fond}" stroke="{lisere}" stroke-width="{2.5 if rose else 3.4}"/>'
    pointes = (f'<polygon points="32,3 28.5,9.5 35.5,9.5" fill="{pointe}"/><polygon points="32,61 28.5,54.5 35.5,54.5" fill="{pointe}"/>'
               f'<polygon points="3,32 9.5,28.5 9.5,35.5" fill="{pointe}"/><polygon points="61,32 54.5,28.5 54.5,35.5" fill="{pointe}"/>') if rose else ""
    return f'{disque}{pointes}{DESSINS[cle_].format(E=trait, EAU=vagues)}'


def svg(cle_, taille, x=None, y=None, rose=None, classe="n-repere__svg", inline=False):
    """Le repère en SVG, `taille` pixels de côté ; `x`, `y` : placé dans un SVG parent (carte dessinée). `rose` : forcer les
    pointes (par défaut selon SEUIL_ROSE). Par défaut un renvoi au sprite (130 octets, une fiche en compte des dizaines) ;
    `inline` : le dessin complet (images des cartes MapLibre, tests)."""
    rose = taille >= SEUIL_ROSE if rose is None else rose
    position = f' x="{x:g}" y="{y:g}"' if x is not None else ""
    corps = dessin(cle_, rose) if inline else f'<use href="{SPRITE}#{cle_}-{"r" if rose else "s"}"/>'
    return (f'<svg class="{classe}"{position} width="{taille:g}" height="{taille:g}" viewBox="0 0 64 64" aria-hidden="true" focusable="false">'
            f'{corps}</svg>')


def sprite():
    """Le fichier /assets/reperes.svg : un symbole par repère et par variante (-r avec la rose, -s sans)."""
    return ('<svg xmlns="http://www.w3.org/2000/svg">'
            + "".join(f'<symbol id="{c}-{v}" viewBox="0 0 64 64">{dessin(c, v == "r")}</symbol>' for c in CLES for v in ("r", "s"))
            + "</svg>")


def images():
    """{repère : SVG autonome à 80 px} pour les cartes MapLibre (zone.js, pixelRatio 2 → 40 px à la taille 1) : `cle` avec la
    rose des vents, `cle-s` sans (carte dézoomée, où le repère est affiché sous 30 px)."""
    def autonome(c, rose):
        return svg(c, 80, rose=rose, classe="", inline=True).replace(' class=""', "").replace("<svg", '<svg xmlns="http://www.w3.org/2000/svg"', 1)
    o = {c: autonome(c, True) for c in CLES}
    o.update({f"{c}-s": autonome(c, False) for c in CLES})
    return o


def legende(cles_presentes, taille=22):
    """La légende d'une carte : les repères présents, dans l'ordre du jeu, chacun avec son libellé (un <li> par repère : un bloc
    de traduction fixe chacun, quelle que soit la combinaison présente sur la page)."""
    if not cles_presentes:
        return ""
    return ('<ul class="n-reperes-legende">'
            + "".join(f'<li><span class="n-repere n-repere--legende">{svg(c, taille)}</span>{LIBELLE[c]}</li>' for c in CLES if c in cles_presentes)
            + "</ul>")
