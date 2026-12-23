"""Fiche d'un lieu : ce qu'un équipage doit savoir, une carte, la publicité et l'affiliation.

Le texte rédigé vient de site/contenu/lieux/<nom>.json, tiré des guides du fondateur. La position, la zone,
les lieux voisins et les distances viennent des données. La carte suit le trait de côte OpenStreetMap
mis en cache pour les Grenadines (carte_hero.REQUETE) : une fiche hors de cette emprise demandera d'élargir la requête.

Publicité : trois emplacements au plus, jamais avant les règles et le mouillage, toujours marqués « Publicité »,
avec leur place réservée. Le site public n'en affiche aucun tant qu'aucune régie n'est configurée (PORTOLEA_PUB) ;
l'aperçu les montre pour juger de la mise en page.

Photos et vidéos (D009) : photos libres réduites par etl/photos.py, créditées sous l'image ; sans photo, la carte
prend leur place. Vidéos YouTube : vignette et lien, le lecteur ne se charge qu'au clic (lieu.js).
Carte interactive (D010) : fond OpenStreetMap découpé par etl/fond_carte.py, repères de la fiche et d'OpenStreetMap
(etl/points_osm.py) ; la carte fixe reste affichée tant que la carte interactive n'est pas prête, ou sans JavaScript.
L'aperçu intègre photos, fond de carte et polices pour s'ouvrir sans serveur.
Mise en page (D022, maquette du fondateur) : une colonne latérale collante (« En bref » avec le titre, les pictos et les
actions, puis photos, vidéos, météo, publicité) et la colonne principale ouverte par les onglets du sommaire ; l'ordre des
sections suit ORDRE selon le type du lieu. Sur téléphone, site.css remet le tout en une colonne (display: contents, order).
Mouillage (D037) : photos et vidéos sous le titre, dans la colonne principale (bloc_media).
Gabarit unique des mouillages (D024) : rose d'abri et six rubriques fixes pour toutes les fiches, Services / À terre / À voir
toujours présentes (« Non renseigné » sinon), cinq questions communes (faq_mouillage) ; les critères viennent de
attributs_mouillage (guides < web < fiche rédigée < fondateur).
"""
import base64
import csv
import functools
import html
import json
import math
import os
import re
import struct
import sys
from pathlib import Path
from urllib.parse import quote

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
import attributs_mouillage  # noqa: E402
import attributs_port  # noqa: E402
import avis_officiels  # noqa: E402
import classement  # noqa: E402
import evaluation  # noqa: E402
import referentiel  # noqa: E402
import textes_uniques  # noqa: E402
import carte_hero  # noqa: E402
import geometrie  # noqa: E402
import reperes  # noqa: E402
import maj_fiches  # noqa: E402  (D076)
import contacts as contacts_guide  # noqa: E402
import donnees  # noqa: E402
import corrections  # noqa: E402  (genres des repères du fondateur)
import fiche_auto  # noqa: E402
import services_port  # noqa: E402
import evenements  # noqa: E402
import panneau_avis  # noqa: E402
import lieux_ids  # noqa: E402  (D103)
from composants import (SITE_URL, date_fr, degres_minutes, e, icones, icones_du_modele, json_ld,  # noqa: E402
                        milles, noeuds_site, questions_reponses, remplir, rose, typo)

CONTENU = ICI / "contenu"
PHOTOS = CONTENU / "photos"
FONDS = ICI / "assets/carte"
POINTS_OSM = ICI.parent / "data/raw/osm"
REGLEMENTATION = CONTENU / "reglementation"  # etl/reglementation.py : une FeatureCollection par région
VIGNETTES = ICI.parent / "data/raw/videos"  # vignettes YouTube en cache local, non versionné : l'artifact refuse les images extérieures
POLICES_APERCU = ["Noto Sans Regular", "Noto Sans Medium", "Noto Sans Italic"]  # 0-255 seulement : l'aperçu reste léger
PUB_ACTIVE = bool(os.environ.get("PORTOLEA_PUB"))
METEO = ICI.parent / "data/meteo"  # prévisions écrites par etl/meteo.py
METEO_URL = (os.environ.get("PORTOLEA_METEO") or "/meteo").rstrip("/")  # où le site publié les lit
MAREES = ICI.parent / "data/marees/constantes.json"  # constantes EOT20 par escale (etl/marees.py, D118)
MARNAGE_MIN = 1.0  # m : en deçà, la marée ne change rien pour un plaisancier ; le bloc ne s'affiche que si la fiche dit « marée : oui »
FREQUENTATION = ICI.parent / "data/frequentation"  # relevés AIS quotidiens de etl/frequentation_ais.py (D032)
FREQUENTATION_URL = (os.environ.get("PORTOLEA_FREQUENTATION") or "/frequentation").rstrip("/")
EMPLACEMENTS = {"contenu-1": (300, 250), "contenu-2": (300, 250), "colonne": (300, 600)}
RAYON, NB_VOISINS = 10, 6  # milles, nombre de mouillages et ports voisins listés
MAX_PAR_CATEGORIE = 25  # repères OpenStreetMap par catégorie sur la carte
ORDRE_OFFRES = ["bateau", "hebergement", "activites", "voiture", "equipement"]
# Sections de la colonne principale, dans l'ordre de lecture ; après « | », celles qui suivent les vidéos sur téléphone.
# Mouillage : la maquette du fondateur (D022) ; port : la même grille, dans l'ordre des questions d'un équipage (D018, 25/11). La publicité reste
# après les règles et le mouillage. Le bloc « affiliation » n'est plus affiché (D041 : site gratuit sans publicité ni
# affiliation pour l'instant) ; son code reste en place en attendant de décider où le replacer.
ORDRE = {"mouillage": ("mouillage", "carte", "services", "terre", "voir", "agenda", "acces", "pub1", "corrections", "|",
                       "avis", "questions", "proximite", "pub2"),
         "port": ("mouillage", "carte", "services", "acces", "terre", "voir", "agenda", "pub1", "corrections", "|",
                  "avis", "questions", "proximite", "pub2")}
LIBELLE_TYPE = {"mouillage": "Mouillage", "port_marina": "Port", "reparation": "Chantier", "poi": "Repère"}
# Marqueurs du design system des lieux qui ne sont pas des escales ; les escales ont leur repère (reperes.py, D112).
MARQUEUR = {"reparation": (" n-marqueur--port", "hammer"), "poi": (" n-marqueur--repere", None)}


def marqueur(lieu, taille=30, classe=""):
    """(classes, dessin) du marqueur HTML d'un lieu : repère D112 d'une escale (`taille` px), marqueur du design system sinon."""
    c = reperes.cle(lieu)
    if c:
        return f"n-repere{classe}", reperes.svg(c, taille)
    cl, picto = MARQUEUR[lieu["type"]]
    return f"n-marqueur n-marqueur--petit{cl}{classe}", icones.svg(picto) if picto else ""
LARGEUR, HAUTEUR, DEMI_HAUTEUR = 400, 300, 2.7  # carte : unités SVG ; demi-hauteur en milles
# Repères de la carte interactive : filtre, icône du filtre, classe du marqueur, zoom d'apparition, affichés d'emblée.
CATEGORIES = {
    "formalites": ("Formalités", "stamp", " n-marqueur--regle", 11, True),
    "services": ("Services à flot", "wrench", " n-marqueur--service", 11, True),
    "commerces": ("Commerces", "shopping-cart", " n-marqueur--service", 13, True),
    "restaurants": ("Restaurants", "utensils", " n-marqueur--service", 14, False),
    "plongee": ("Plongée", "fish", " n-marqueur--plongee", 12, True),
    "a_voir": ("À voir", "binoculars", " n-marqueur--decouverte", 10, True),
    "mouillages": ("Mouillages", "anchor", "", 9, True),
}
# Objets OpenStreetMap repris sur la carte : (clé, valeurs, catégorie, icône, nom quand l'objet n'en a pas).
OSM = [
    ("amenity", {"restaurant", "fast_food", "bar", "pub"}, "restaurants", "utensils", "Restaurant"),
    ("amenity", {"cafe"}, "restaurants", "coffee", "Café"),
    ("shop", {"supermarket", "convenience", "general", "greengrocer"}, "commerces", "shopping-cart", "Épicerie"),
    ("shop", {"bakery"}, "commerces", "croissant", "Boulangerie"),
    ("amenity", {"atm", "bank"}, "commerces", "banknote", "Distributeur"),
    ("amenity", {"fuel"}, "services", "fuel", "Carburant"),
    ("amenity", {"ferry_terminal"}, "services", "ship", "Gare maritime"),
    ("amenity", {"dive_centre"}, "plongee", "fish", "Club de plongée"),
    ("tourism", {"viewpoint"}, "a_voir", "binoculars", "Point de vue"),
]
# Plan du port : repères tirés de data/raw/osm/plan-<fiche>.json (le carburant y est déjà, par OSM ci-dessus).
OSM_PLAN = [
    ("amenity", {"harbourmaster"}, "formalites", "ship-wheel", "Capitainerie"),
    ("amenity", {"shower"}, "services", "shower-head", "Douches"),
    ("amenity", {"toilets"}, "services", "toilet", "Toilettes"),
    ("amenity", {"drinking_water", "water_point"}, "services", "droplets", "Eau potable"),
]
DOCUMENTS = ICI.parent / "data/review/documents-ports.csv"
RESERVATIONS = ICI.parent / "data/review/reservations-ports.csv"  # D061 : page où réserver sa place en ligne
GENRES_DOCUMENTS = {"plan": ("Plan du port", "map"), "balisage": ("Chenal et balisage", "navigation"),
                    "mouillage": ("Zones de mouillage", "anchor"), "carte": ("Carte marine", "compass"),
                    "avis": ("Avis aux navigateurs", "bell")}
OUVRAGES = {"pier": "ponton", "quay": "quai", "breakwater": "digue", "groyne": "digue"}
LEGENDE = {"ponton": "Pontons", "quai": "Quais et bassins", "digue": "Digues", "chenal": "Chenal, alignement"}
MARQUES = {"buoy_lateral": "Marque latérale", "beacon_lateral": "Marque latérale", "buoy_cardinal": "Marque cardinale",
           "beacon_cardinal": "Marque cardinale", "buoy_isolated_danger": "Danger isolé", "beacon_isolated_danger": "Danger isolé",
           "buoy_safe_water": "Eaux saines", "beacon_safe_water": "Eaux saines", "buoy_special_purpose": "Marque spéciale",
           "beacon_special_purpose": "Marque spéciale", "light_minor": "Feu", "light_major": "Feu", "light": "Feu",
           "mooring": "Bouée d’amarrage"}
LATERALES = {"red": "Marque rouge : tribord en entrant (IALA B)", "green": "Marque verte : bâbord en entrant (IALA B)"}
COULEURS = {"red": "#d52b1e", "green": "#1a9850", "yellow": "#f2c200", "black": "#1b1b1b", "white": "#ffffff",
            "orange": "#f08c00", "blue": "#1f5fbf"}


def ancetres(d, cle):
    """Les zones du pays jusqu'à la zone `cle` incluse."""
    res = []
    while cle:
        res.append(d["par_cle"][cle])
        cle = res[-1]["parent"]
    return res[::-1]


def distance(lieu, autre):
    """« 1,0 M », ou « ≈ 2 M » quand l'une des deux positions est approximative."""
    m = milles((lieu["lat"], lieu["lon"]), (autre["lat"], autre["lon"]))
    if "approx" in (lieu["coord_status"], autre["coord_status"]):
        return f"≈ {max(1, round(m))} M"
    return f"{m:.1f} M".replace(".", ",")


def grille(d):
    """Mouillages et ports placés, par cellule d'un degré (audit du 13/12/2026) : voisins() ne parcourt que les cellules
    autour du lieu au lieu de tous les lieux (O(n²) à 50 000 lieux). Construite une fois par jeu de données, gardée dans `d`."""
    g = d.get("_grille")
    if g is None:
        g = d["_grille"] = {}
        for autre in d["lieux"]:
            if autre["lat"] is not None and autre["type"] in ("mouillage", "port_marina"):
                g.setdefault((math.floor(autre["lat"]), math.floor(autre["lon"])), []).append(autre)
    return g


def voisins(d, lieu):
    """Mouillages et ports placés à moins de RAYON milles, du plus proche au plus lointain. Mémorisé par lieu : la fiche
    automatique et la page le demandent tous deux."""
    memo = d.setdefault("_voisins", {})
    if lieu["ext_key"] in memo:
        return memo[lieu["ext_key"]]
    g, res = grille(d), []
    la, lo = math.floor(lieu["lat"]), math.floor(lieu["lon"])
    portee_lat = math.ceil(RAYON / 60)  # un degré de latitude = 60 milles
    portee_lon = math.ceil(RAYON / max(60 * math.cos(math.radians(lieu["lat"])), 1))
    for i in range(-portee_lat, portee_lat + 1):
        for j in range(-portee_lon, portee_lon + 1):
            for autre in g.get((la + i, (lo + j + 180) % 360 - 180), ()):
                if autre is lieu:
                    continue
                m = milles((lieu["lat"], lieu["lon"]), (autre["lat"], autre["lon"]))
                if m <= RAYON:
                    res.append((m, autre))
    memo[lieu["ext_key"]] = [autre for _, autre in sorted(res, key=lambda x: (x[0], x[1]["ext_key"]))][:NB_VOISINS]  # égalité : ordre des clés, comme le parcours complet (23/12)
    return memo[lieu["ext_key"]]


def offres(d, lieu, affiliation):
    """Une offre par catégorie parmi celles de la zone du lieu ou de ses zones parentes."""
    chaine = {z["ext_key"] for z in ancetres(d, lieu["zone_key"])}
    choisies = {}
    for offre in affiliation["offres"]:
        if offre["categorie"] not in choisies and chaine & set(offre["zones"]):
            choisies[offre["categorie"]] = offre
    return [choisies[c] for c in ORDRE_OFFRES if c in choisies]


# ---------- Carte ----------

def carte(d, lieu, fiche, proches):
    """Le lieu et ses abords, sur le trait de côte OpenStreetMap, centré sur le lieu.

    Renvoie le SVG et les voisins pointés : ceux dont la position est vérifiée et qui tombent dans le cadre.
    """
    demi = DEMI_HAUTEUR / 60
    k = HAUTEUR / (2 * demi)
    kx = k * math.cos(math.radians(lieu["lat"]))
    nord, ouest = lieu["lat"] + demi, lieu["lon"] - LARGEUR / kx / 2
    sud, est = nord - 2 * demi, ouest + LARGEUR / kx

    def xy(lat, lon):
        return (lon - ouest) * kx, (nord - lat) * k

    contours = carte_hero.contours(xy, LARGEUR, HAUTEUR, 0.4)
    o = [f'<svg viewBox="0 0 {LARGEUR} {HAUTEUR}" preserveAspectRatio="xMidYMid slice" aria-hidden="true" focusable="false">',
         f'<rect class="n-carte__eau" width="{LARGEUR}" height="{HAUTEUR}"/>', '<g class="c-grille">']
    pas = 2 / 60  # une ligne toutes les deux minutes d'arc
    lat = math.ceil(sud / pas) * pas
    while lat < nord:
        y = xy(lat, 0)[1]
        o.append(f'<line x1="0" y1="{y:.1f}" x2="{LARGEUR}" y2="{y:.1f}"/>')
        if 14 < y < HAUTEUR - 16:  # pas de graduation coupée par le bord
            o.append(f'<text x="5" y="{y - 4:.1f}">{_dm(lat)} {"N" if lat >= 0 else "S"}</text>')
        lat += pas
    lon = math.ceil(ouest / pas) * pas
    while lon < est:
        x = xy(0, lon)[0]
        o.append(f'<line x1="{x:.1f}" y1="0" x2="{x:.1f}" y2="{HAUTEUR}"/>')
        if x + 44 < LARGEUR:
            o.append(f'<text x="{x + 4:.1f}" y="{HAUTEUR - 6}">{_dm(lon)} {"E" if lon >= 0 else "O"}</text>')
        lon += pas
    o.append("</g>")
    o.append(f'<path class="n-carte__terre" d="{carte_hero.trace_terre(contours)}"/>')
    for nom in fiche["carte"].get("noms", []):
        x, y = xy(nom["lat"], nom["lon"])
        classe = "c-nom-terre" if nom.get("terre") else "c-nom-eau"
        o.append(f'<text class="{classe}" x="{x:.1f}" y="{y:.1f}" text-anchor="middle">{e(nom["texte"])}</text>')
    pointes = []
    for autre in proches:
        x, y = xy(autre["lat"], autre["lon"])
        if autre["coord_status"] != "ok" or not (4 < x < LARGEUR - 4 and 4 < y < HAUTEUR - 4):
            continue  # à cette échelle, une position approximative tomberait à terre ou au mauvais endroit
        pointes.append(autre)
        if autre["type"] == "mouillage":
            o.append(f'<circle class="c-point c-point--mouillage" cx="{x:.1f}" cy="{y:.1f}" r="4"/>')
        else:
            o.append(f'<rect class="c-point c-point--port" x="{x - 3.5:.1f}" y="{y - 3.5:.1f}" width="7" height="7" rx="1.5"/>')
    forme = geometrie.feature(lieu)
    if forme:  # D026 : la zone tracée, ou le secteur approximatif autour d'un simple repère
        trace = " ".join(" ".join(f"{'M' if i == 0 else 'L'}{xy(la, lo)[0]:.1f} {xy(la, lo)[1]:.1f}" for i, (lo, la) in enumerate(a[:-1])) + " Z"
                         for a in geometrie.anneaux(forme))
        o.append(f'<path class="c-zone c-zone--{forme["properties"]["genre"]}" d="{trace}"/>')
    for r in lieu.get("reperes") or []:  # repères du fondateur (ponton, bouée, épave…) : losanges
        x, y = xy(r["lat"], r["lon"])
        o.append(f'<rect class="c-ponton" x="{x - 3:.1f}" y="{y - 3:.1f}" width="6" height="6" transform="rotate(45 {x:.1f} {y:.1f})"/>')
    mille = k / 60
    ex, ey = LARGEUR - 14, HAUTEUR - 22
    o.append(f'<g class="c-echelle"><path d="M{ex - mille:.1f} {ey - 3}v3h{mille:.1f}v-3"/>'
             f'<text x="{ex - mille / 2:.1f}" y="{ey - 6}" text-anchor="middle">1 M</text></g>')
    x, y = xy(lieu["lat"], lieu["lon"])
    o.append(f'<g transform="translate({x:.1f} {y:.1f})"><circle class="c-anneau" r="22"/>{reperes.svg(reperes.cle(lieu), 36, x=-18, y=-18)}</g>')
    return "".join(o) + "</svg>", pointes


def _dm(degres):
    """12.4667 -> « 12°28′ »."""
    minutes = round(abs(degres) * 60)
    return f"{minutes // 60}°{minutes % 60:02d}′"


def mini_carte(lat, lon, picto):
    """Extrait de carte centré sur un lieu à voir qui n'a pas de photo."""
    largeur, hauteur, demi = 160, 120, 1.2 / 60
    k = hauteur / (2 * demi)
    kx = k * math.cos(math.radians(lat))
    nord, ouest = lat + demi, lon - largeur / kx / 2

    def xy(la, lo):
        return (lo - ouest) * kx, (nord - la) * k

    terre = carte_hero.trace_terre(carte_hero.contours(xy, largeur, hauteur, 0.6))
    return (f'<svg viewBox="0 0 {largeur} {hauteur}" preserveAspectRatio="xMidYMid slice" aria-hidden="true" focusable="false">'
            f'<rect class="n-carte__eau" width="{largeur}" height="{hauteur}"/><path class="n-carte__terre" d="{terre}"/>'
            f'<g class="c-marque" transform="translate({largeur // 2} {hauteur // 2})"><circle class="c-marque__fond" r="11"/>'
            f'{carte_hero.pictogramme(picto, 13)}</g></svg>')


# ---------- Carte interactive ----------

def emprise_fond(nom):
    """(ouest, sud, est, nord) d'un fond de carte, lus dans l'en-tête de son archive PMTiles."""
    with open(FONDS / f"{nom}.pmtiles", "rb") as f:
        return tuple(v / 1e7 for v in struct.unpack_from("<iiii", f.read(127), 102))


def points_carte(d, lieu, fiche, nom_fiche, proches, notes=None):
    """Repères de la carte : ceux de la fiche, d'OpenStreetMap, les lieux à voir et les mouillages voisins.

    Un point de la fiche qui cite un objet OpenStreetMap (« osm ») en prend la position ; sans catégorie, il ne fait
    que renommer l'objet.
    """
    chemin = POINTS_OSM / f"points-{nom_fiche}.json"
    osm = json.loads(chemin.read_text(encoding="utf-8"))["elements"] if chemin.exists() else []
    plan = [(x, OSM_PLAN) for x in objets_plan(nom_fiche)]
    retouches = {p["osm"]: p for p in fiche["carte"].get("points", []) if p.get("osm")}
    points = []
    for x, regles in [(x, OSM) for x in osm] + plan:
        tags, r = x.get("tags", {}), retouches.get(f'{x["type"][0]}{x["id"]}', {})
        regle = next((g for g in regles if tags.get(g[0]) in g[1]), None)
        if not (regle or r.get("categorie")):
            continue
        _, _, categorie, icone, defaut = regle or (None,) * 5
        c = x.get("center", x)
        if "lat" not in c:  # plan : géométrie complète, sans centre
            b = x["bounds"]
            c = {"lat": (b["minlat"] + b["maxlat"]) / 2, "lon": (b["minlon"] + b["maxlon"]) / 2}
        points.append({"c": r.get("categorie", categorie), "nom": r.get("nom") or tags.get("name") or defaut,
                       "icone": r.get("icone", icone), "texte": r.get("texte", ""), "lat": c["lat"], "lon": c["lon"]})
    # En ville, OpenStreetMap compte des centaines de commerces : les plus proches suffisent.
    points.sort(key=lambda p: milles((lieu["lat"], lieu["lon"]), (p["lat"], p["lon"])))
    points = [p for i, p in enumerate(points) if sum(q["c"] == p["c"] for q in points[:i]) < MAX_PAR_CATEGORIE]
    points += [dict(p, c=p["categorie"]) for p in fiche["carte"].get("points", []) if not p.get("osm")]
    par_cle = {x["ext_key"]: x for x in d["lieux"]}
    for item in fiche["a_voir"]:
        cible = par_cle.get(item.get("lieu"))
        if cible and cible["lat"] is not None:
            points.append({"c": "a_voir", "nom": item["nom"], "icone": item["icone"], "texte": item["texte"],
                           "lat": cible["lat"], "lon": cible["lon"], "approx": cible["coord_status"] == "approx",
                           "lien": d["chemins_lieux"][cible["ext_key"]] if cible["type"] in fiche_auto.TYPES else None})  # un repère n'a pas de fiche
    for autre in proches:
        note = (notes or {}).get(autre["ext_key"])
        points.append({"c": "mouillages", "nom": donnees.nom_court(autre["nom"]), "icone": None, "lieu": autre,
                       "texte": f'{LIBELLE_TYPE[autre["type"]]} à {distance(lieu, autre)}' + (f" · {_dec(note)}/10" if note is not None else ""),
                       "lat": autre["lat"],
                       "lon": autre["lon"], "approx": autre["coord_status"] == "approx",
                       "lien": d["chemins_lieux"][autre["ext_key"]]})
    return points


def objets_plan(nom_fiche):
    chemin = POINTS_OSM / f"plan-{nom_fiche}.json"
    return json.loads(chemin.read_text(encoding="utf-8"))["elements"] if chemin.exists() else []


LEGENDE_REGL = [("mouillage_interdit", "Mouillage interdit"), ("acces_interdit", "Accès interdit"), ("reglemente", "Zone réglementée"),
                ("protege", "Espace protégé"), ("mouillage_zone", "Zone de mouillage balisée"), ("bouee", "Bouées d’amarrage")]
_REGL = {}  # région -> [(emprise, feature)]


def _coordonnees(g):
    """Tous les [lon, lat] d'une géométrie GeoJSON."""
    c = g["coordinates"]
    if g["type"] == "Point":
        return [c]
    if g["type"] == "LineString":
        return c
    return [p for a in c for p in a] if g["type"] == "Polygon" else [p for poly in c for a in poly for p in a]


def reglementation(lieu, marge=4):
    """Zones réglementées, espaces protégés et mouillages balisés (etl/reglementation.py) dont l'emprise touche les `marge` milles
    autour du lieu ; sans leur provenance, qui reste dans site/contenu (page Crédits seulement)."""
    if not _REGL:
        for chemin in sorted(REGLEMENTATION.glob("*.geojson")):
            for f in json.loads(chemin.read_text(encoding="utf-8"))["features"]:
                pts = _coordonnees(f["geometry"])
                emprise = (min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts))
                _REGL.setdefault(chemin.stem, []).append((emprise, f))
    dlat = marge / 60
    dlon = dlat / math.cos(math.radians(lieu["lat"]))
    ouest, sud, est, nord = lieu["lon"] - dlon, lieu["lat"] - dlat, lieu["lon"] + dlon, lieu["lat"] + dlat
    proches = [f for region in _REGL.values() for (o, s, e_, n), f in region if o <= est and e_ >= ouest and s <= nord and n >= sud]
    return {"type": "FeatureCollection",
            "features": [{**f, "properties": {k: v for k, v in f["properties"].items() if k != "s"}} for f in proches]}


def bloc_reglementation(fc):
    """Légende des zones présentes autour du lieu, et rappel que les textes officiels font foi."""
    presents = {f["properties"]["k"]: f["properties"]["c"] for f in fc["features"]}
    legende = "".join(f'<li><span class="l-plan__cle l-plan__cle--{"point" if k == "bouee" else "aplat"}" style="--c: {presents[k]}"></span>{e(t)}</li>'
                      for k, t in LEGENDE_REGL if k in presents)
    return (f'<div class="l-plan l-plan--regl"><ul class="l-plan__legende">{legende}</ul><p class="l-plan__note">Zones indicatives, '
            'peut-être incomplètes ou périmées : les arrêtés préfectoraux et les cartes officielles font foi.</p></div>')


def _couleur(tags, genre):
    """Couleur d'une marque : sa première couleur OpenSeaMap, sinon celle de son côté en région IALA B (Amériques)."""
    couleur = tags.get(f"seamark:{genre}:colour", tags.get("seamark:light:colour", "")).split(";")[0]
    if couleur not in COULEURS:
        couleur = {"port": "green", "starboard": "red"}.get(tags.get(f"seamark:{genre}:category", ""), "")
    return couleur


def plan_port(objets):
    """GeoJSON du plan : ouvrages (pontons, quais, digues), chenal, et marques du balisage."""
    entites = []
    for x in objets:
        t = x.get("tags", {})
        genre = t.get("seamark:type", "")
        if x["type"] == "way" and (t.get("man_made") in OUVRAGES or t.get("waterway") == "dock"
                                   or genre in ("navigation_line", "recommended_track", "fairway")):
            k = "chenal" if genre in ("navigation_line", "recommended_track", "fairway") else OUVRAGES.get(t.get("man_made"), "quai")
            coords = [[round(p["lon"], 5), round(p["lat"], 5)] for p in x["geometry"]]
            ferme = len(coords) > 3 and coords[0] == coords[-1] and (t.get("area") == "yes" or k == "quai" and "waterway" not in t)
            geometrie = {"type": "Polygon", "coordinates": [coords]} if ferme else {"type": "LineString", "coordinates": coords}
            entites.append({"type": "Feature", "properties": {"k": k}, "geometry": geometrie})
        elif x["type"] == "node" and genre in MARQUES:
            couleur = _couleur(t, genre) if genre != "mooring" else "white"
            libelle = MARQUES[genre]
            if genre.endswith("lateral") and couleur in ("red", "green"):
                libelle = LATERALES[couleur]
            entites.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [round(x["lon"], 5), round(x["lat"], 5)]},
                            "properties": {"k": "marque", "c": COULEURS.get(couleur, COULEURS["white"]), "t": libelle,
                                           "n": t.get("seamark:name") or t.get("name", "")}})
    return {"type": "FeatureCollection", "features": entites}


def bloc_plan(plan, lieu):
    """Bouton « Plan du port » (cadré sur les ouvrages à moins de 500 m), légende des éléments présents et, sans balisage connu, le renvoi aux cartes officielles."""
    k = {f["properties"]["k"] for f in plan["features"]}
    marques = sorted({(f["properties"]["t"], f["properties"]["c"]) for f in plan["features"] if f["properties"]["k"] == "marque"})
    cles = [(LEGENDE[c], f"trait l-plan__cle--{c}", None) for c in ("ponton", "quai", "digue", "chenal") if c in k]
    cles += [(t, "point", c) for t, c in marques]
    legende = "".join(f'<li><span class="l-plan__cle l-plan__cle--{forme}"' + (f' style="--c: {c}"' if c else "")
                      + f'></span>{e(t)}</li>' for t, forme, c in cles)
    if not k:
        note = "Le plan de ce port n’est pas encore dessiné."
    elif "marque" not in k:
        note = "Aucun balisage répertorié autour du port."
    else:
        note = "Balisage indicatif, peut-être incomplet ou déplacé."
    proches = [c for f in plan["features"] if f["properties"]["k"] != "marque"
               for c in (f["geometry"]["coordinates"][0] if f["geometry"]["type"] == "Polygon" else f["geometry"]["coordinates"])
               if milles((lieu["lat"], lieu["lon"]), (c[1], c[0])) <= 0.27]
    cadre = ",".join(f"{v:.5f}" for v in (min(c[0] for c in proches), min(c[1] for c in proches),
                                          max(c[0] for c in proches), max(c[1] for c in proches))) if proches else ""
    bouton = (f'<button class="n-btn n-btn--secondaire" type="button" data-plan="{cadre}">{icones.svg("map")}Plan du port</button>'
              if cadre and lieu.get("type") != "mouillage" else "")
    return (f'<div class="l-plan">{bouton}<ul class="l-plan__legende">{legende}</ul><p class="l-plan__note">{note} '
            f'Suivez la carte marine officielle pour entrer.</p></div>')


def documents_ports():
    """{lieu : [document]} : liens vers les plans, balisages et cartes publiés par les exploitants et les autorités.

    Lien seulement (D014) : rien n'est copié, intégré ni hébergé ; le marin consulte la source à jour.
    """
    with DOCUMENTS.open(encoding="utf-8") as f:
        res = {}
        for r in csv.DictReader(f):
            res.setdefault(r["lieu"], []).append(r)
    return res


def reservations_ports():
    """{lieu : url} : la page de l'exploitant (ou de sa plateforme) où réserver sa place en ligne (D061). Lien seulement."""
    with RESERVATIONS.open(encoding="utf-8") as f:
        return {r["lieu"]: r["url"] for r in csv.DictReader(f) if r["url"]}


def bloc_documents(docs):
    if not docs:
        return ""
    docs = sorted(docs, key=lambda d: list(GENRES_DOCUMENTS).index(d["genre"]))
    o = "".join(f'<li>{icones.svg(GENRES_DOCUMENTS[d["genre"]][1])}<span><a href="{e(d["url"])}" rel="noopener nofollow" '
                f'target="_blank">{e(d["titre"])}</a> · {e(d["editeur"])}</span></li>' for d in docs)
    return (f'<div class="l-documents"><h3 class="t-h3">Documents officiels</h3><ul class="l-liste">{o}</ul>'
            '<p class="l-plan__note">Publiés par l’exploitant ou l’autorité, sur leur site. Vérifiez leur date.</p></div>')


# Statut affiché (recette 17/12, G4) : un formulaire « hors_schengen » n'est dû qu'en venant d'un pays hors Schengen ou en y allant
STATUTS_FORMULAIRE = {"obligatoire": "Obligatoire", "conseille": "Conseillé", "hors_schengen": "Obligatoire seulement hors Schengen"}
TYPES_FORMULAIRE = {"bateau_equipage": "Bateau et équipage", "personne": "Chaque personne à bord", "port": "Déclaration au port"}
BUREAU_PROCHE = 2  # milles : une escale de la même baie que le bureau reçoit aussi ses formulaires propres (Marigot, Gustavia)


def formulaires_fiche(d, lieu, pays):
    """(bureau de clearance de la baie ou None, formulaires en ligne) (D099) : ceux du pays, plus ceux du bureau quand il a les siens."""
    import passages  # tables de l'itinéraire, lues ici seulement
    bureau, ecart = None, BUREAU_PROCHE
    for c in passages.clearance():
        siege = d["lieux_par_cle"].get(c["lieu"]) if c["pays"] == pays and c["lieu"] and c["sens"] != "sortie" else None
        if siege is None or siege["lat"] is None or lieu["lat"] is None:
            continue
        if c["sens"] == "marina" and siege is not lieu:
            continue  # Fort Louis : seulement pour les bateaux de la marina ; au mouillage, le bureau du port
        m = 0.0 if siege is lieu else milles((lieu["lat"], lieu["lon"]), (siege["lat"], siege["lon"]))
        if m <= ecart:
            bureau, ecart = c, m
    if bureau is None:  # recette 17/12 (G4) : pas de module « Faire sa clearance ici » sans bureau dans la baie
        return None, []
    # horaires lisibles : le texte de la table, pas les minutes de passages.horaires()
    bureau = dict(bureau, horaires_texte=next(r["horaires"] for r in passages._lire("clearance.csv") if r["cle"] == bureau["cle"]))
    return bureau, passages.formulaires_du_lieu(pays, bureau["cle"])


def texte_horaires(brut):
    """« lun-ven 08:00-12:00,14:00-17:00; sam-dim 08:00-12:00 » → « Lun–ven 8 h–12 h, 14 h–17 h · sam–dim 8 h–12 h »."""
    def heure(h):
        hh, mm = h.split(":")
        return f"{int(hh)} h" + (f" {mm}" if mm != "00" else "")
    groupes = []
    for g in filter(None, (x.strip() for x in brut.split(";"))):
        quand, _, plages = g.partition(" ")
        quand = "tous les jours" if quand == "tlj" else quand.replace("-", "–").replace(",", ", ")
        groupes.append(f'{quand} {", ".join("–".join(heure(h) for h in p.split("-")) for p in plages.split(","))}')
    texte = " · ".join(groupes)
    return texte[:1].upper() + texte[1:]


# Un formulaire payant le dit sur sa ligne (SailClear, abonnement annuel) : Portolea n'est pas rémunéré pour cette mise en relation.
MENTION_PAYANT = " · solution payante : Portolea n’est pas rémunéré, simple mise en relation"


def bloc_clearance(bureau, formulaires):
    """Module « Clearance » (D099, revu le 14/12) : où et quand, puis les démarches dans l'ordre, chacune avec son bouton,
    puis Bateau et équipage. Les conseils de chaque formulaire et les rappels se replient sous « Détails »."""
    if not formulaires:
        return ""
    formulaires = sorted(formulaires, key=lambda f: f["statut"] == "conseille")
    tete = ""
    if bureau:
        heures = (f'<p class="l-clearance__heures">{icones.svg("clock")}Clearance : {e(texte_horaires(bureau["horaires_texte"]))}</p>'
                  if bureau.get("horaires_texte") else "")
        tete = f'<p class="l-clearance__bureau">{icones.svg("stamp")}<strong>{e(bureau["nom"])}</strong></p>{heures}'
    etapes = "".join(
        f'<li><span class="l-clearance__quoi"><strong>{e(f["nom"])}</strong>'
        f'<span class="l-clearance__statut">{STATUTS_FORMULAIRE[f["statut"]]} · '
        f'{e(TYPES_FORMULAIRE[f["type"]].lower())}{" · service privé" if f["fiabilite"] != "officiel" else ""}'
        f'{MENTION_PAYANT if "payant" in (f["note"] or "").lower() else ""}</span></span>'
        f'<a class="n-btn n-btn--secondaire" href="{e(f["url"])}" rel="noopener nofollow" target="_blank" data-sortie="clearance">Remplir'
        f'{icones.svg("external-link")}</a></li>' for f in formulaires)
    etapes += ('<li><span class="l-clearance__quoi"><strong>Au bureau</strong><span class="l-clearance__statut">Pavillon Q hissé, '
               'le capitaine présente les papiers du bateau et les passeports</span></span></li>')
    verifie = max(f["verifie_le"] for f in formulaires)
    date = f"{verifie[8:10]}/{verifie[5:7]}/{verifie[:4]}" if len(verifie) == 10 else verifie
    notes = "".join(f'<li><strong>{e(f["nom"])}</strong> : {e(f["note"])}</li>' for f in formulaires if f["note"])
    return (f'<div class="l-clearance" id="clearance"><h3 class="t-h3">Faire sa clearance ici</h3>{tete}'
            f'<ol class="l-clearance__etapes">{etapes}</ol>'
            '<div class="l-clearance__papiers">' + icones.svg("ship-wheel")
            + '<div><p><strong>Saisissez vos papiers une fois, servez-vous-en à chaque port.</strong> Bateau et équipage enregistrés '
              'dans Portolea : fichier d’import SailClear et liste d’équipage prêts en un geste. Gardés sur votre téléphone, jamais sur nos serveurs.</p>'
              '<a class="n-btn n-btn--primaire" href="/fr/compte/#papiers">Préparer mes papiers</a></div></div>'
            f'<details class="l-clearance__details"><summary>Détails des démarches{icones.svg("chevron-down")}</summary>'
            f'<ul>{notes}</ul><p>Liens vers les sites officiels, vérifiés le {date}. Un formulaire en ligne ne dispense pas '
            'du passage au bureau.</p></details></div>')


COURSES = {"livraison": ("Courses livrées", "ship"), "drive": ("Drive", "shopping-cart")}  # libellés du programme d'itinéraire


def courses_ports():
    """{lieu : [service]} : les services qui préparent les courses avant l'arrivée de l'équipage (D062), livrées au bateau ou
    retirées au drive ; `lieu` est l'escale où l'on débarque, port ou mouillage. Un service non vérifié n'est pas montré."""
    import passages  # tables de l'itinéraire, lues ici seulement
    res = {}
    for r in passages.avitaillement():
        if r["type"] in COURSES and r["fiabilite"] != "non_verifie":
            res.setdefault(r["lieu"], []).append(r)
    return res


def bloc_courses(liste):
    """Une ligne par service, écrite comme au programme d'itinéraire (itineraire-page.js, `commande`) et présentée comme les
    documents officiels ; le lien mène au site du service lui-même, sans affiliation (D041)."""
    if not liste:
        return ""
    icones.ensure_files({COURSES[r["type"]][1] for r in liste})
    o = []
    for r in liste:
        libelle, icone = COURSES[r["type"]]
        texte = (r["nom"] + (f' ({r["horaires"]})' if r["horaires"] else "") + (f', à commander {r["delai"]}' if r["delai"] else "")
                 + (f'. {r["note"]}.' if r["note"] else ""))
        lien = f' <a href="{e(r["site"])}" rel="noopener nofollow" target="_blank">Voir le site</a>' if r["site"] else ""
        o.append(f"<li>{icones.svg(icone)}<span><strong>{libelle}</strong> {e(typo(texte))}{lien}</span></li>")
    return f'<div class="l-documents"><h3 class="t-h3">Courses sur commande</h3><ul class="l-liste">{"".join(o)}</ul></div>'


def bloc_services_port(liste):
    """Le bandeau de services : une icône, oui / non / à confirmer, et le tarif quand il est connu."""
    o = []
    for _, libelle, icone, valeur, tarif in liste:
        etat = {"oui": "Oui", "non": "Non"}.get(valeur, "À confirmer")
        if tarif:
            etat += f" · {tarif}"
        classe = {"oui": "oui", "non": "non"}.get(valeur, "inconnu")
        o.append(f'<li class="l-essentiel__item l-essentiel__item--{classe}">{icones.svg(icone)}'
                 f'<span class="l-essentiel__nom">{libelle}</span><span class="l-essentiel__etat">{etat}</span></li>')
    return f'<ul class="l-essentiel" aria-label="Services du port">{"".join(o)}</ul>'


def _dec(note):
    return f"{note:.1f}".replace(".", ",")


def etoiles(note):
    """Étoiles de mer (D029) : note ÷ 2, à la demi-étoile ; le dessin vient de site.css (masque), la page n'en porte que la part."""
    n = round(note) / 2
    texte = f"{_dec(n).replace(',0', '')} étoile{'s' if n > 1 else ''} de mer sur 5"
    return f'<span class="n-etoiles" role="img" aria-label="{texte}"><span style="--n:{round(n * 20)}%"></span></span>'


def bloc_score(attributs, rang=None, genre="mouillage"):
    """Portolea score (D029, D031) : la note globale sur 10 et son libellé, la confiance, puis chaque critère connu avec sa valeur
    en clair et ses étoiles de mer, par groupe (pas de chiffre par critère) ; les critères inconnus tiennent en une ligne.
    Usages adaptés et déconseillés, puis « Donnez votre avis » (D037). « Interdit » remplace la note.
    D056 : avec une note, le détail des critères se replie (details) ; les critères de sécurité sous 4/10 restent visibles
    (vigilance). Sans note : « Trop peu d'informations », les critères connus dépliés, le nombre à renseigner, l'avis en premier.
    `rang` (classement.calculer, D045) : la place du mouillage dans sa zone de référence, lien vers le classement."""
    s = evaluation.evaluer(attributs, genre=genre)
    confiance = {"elevee": "Confiance élevée", "moyenne": "Confiance moyenne", "estimee": "Note estimée"}[s["confiance"]]
    connus = sum(1 for c in s["criteres"] if c["note"] is not None)
    applicables = sum(1 for c in s["criteres"] if not c["sans_objet"])
    note = s["note"] is not None or s["interdit"]  # D056 : sans note, ni « Note estimée » ni accordéon
    tete = (f'<div class="l-score__tete{" l-score__tete--interdit" if s["interdit"] else ""}">'
            + (f'<span class="l-score__note">{_dec(s["note"])}<small>/10</small></span>' if s["note"] is not None else "")
            + f'<span class="l-score__libelle">{e(s["libelle"])}</span>'
            + (f'<span class="l-score__confiance">{confiance} · {connus} critères sur {applicables}' if note else
               f'<span class="l-score__confiance">Trop peu d’informations pour noter ce {"mouillage" if genre == "mouillage" else "port"} ({connus} critère'
               f'{"s" if connus > 1 else ""} sur {applicables})')
            + (f' · {s["nb_avis"]} avis de marins' if s.get("nb_avis") else "")
            + (f" · plafonné : {e(s['plafond'])}" if s["plafond"] else "") + "</span>"
            + maj_fiches.hors(f'<a class="l-score__rang" href="{rang["url"]}">{e(classement.libelle(rang))}</a>' if rang else "") + "</div>")
    groupes, inconnus = [], []
    for g in s["groupes"]:
        lignes = []
        for c in (c for c in s["criteres"] if c["groupe"] == g["cle"]):
            if c["valeur"] is None:
                inconnus.append(c["libelle"][0].lower() + c["libelle"][1:])
                continue
            lignes.append(f'<li class="l-crit"><span class="l-crit__nom">{e(c["libelle"])}</span>'
                          f'<span class="l-crit__valeur">{e(c["valeur_libelle"])}</span>'
                          + (etoiles(c["note"]) if c["note"] is not None else "") + "</li>")
        if lignes:
            groupes.append(f'<li><p class="l-crit__groupe">{e(g["libelle"])}</p><ul>{"".join(lignes)}</ul></li>')
    if not inconnus:
        manque = ""
    elif note:
        manque = (f'<p class="l-score__manque">Non renseigné&nbsp;: {e(", ".join(inconnus))}. '
                  f'<a href="/fr/compte/connexion/">Compléter</a></p>')
    else:
        manque = (f'<p class="l-score__manque">{len(inconnus)} critère{"s" if len(inconnus) > 1 else ""} à renseigner. '
                  f'<a href="/fr/compte/connexion/">Compléter</a></p>')
    detail, vigilance = (f'<ul class="l-crits">{"".join(groupes)}</ul>' if groupes else "") + manque, ""
    if note and groupes:  # D056 : le détail se replie ; la sécurité médiocre reste visible
        securite = s["groupes"][0]["cle"]
        alertes = [c for c in s["criteres"] if c["groupe"] == securite and c["note"] is not None and c["note"] < evaluation.SEUIL_DECONSEILLE]
        vigilance = (f'<ul class="l-score__vigilance" aria-label="Points de vigilance">' + "".join(
            f'<li>{icones.svg("triangle-alert")}<span><strong>{e(c["libelle"])}</strong>&nbsp;: '
            f'{e(c["valeur_libelle"][0].lower() + c["valeur_libelle"][1:])}</span></li>' for c in alertes) + "</ul>" if alertes else "")
        detail = (f'<details class="l-score__detail"><summary>{icones.svg("chevron-down")}Détail des {connus} critère'
                  f'{"s" if connus > 1 else ""}</summary>{detail}</details>')
    usages = []
    if s["adapte"]:
        usages.append(f'<strong>Adapté à</strong>&nbsp;: {e(", ".join(s["adapte"]))}.')
    if s["deconseille"]:
        usages.append("<strong>Déconseillé pour</strong>&nbsp;: " + e(", ".join(f"{nom} ({raison})" for nom, raison in s["deconseille"])) + ".")
    if note:  # vigilance et usages avant le détail replié
        corps = vigilance + (f'<p class="l-score__usages">{" ".join(usages)}</p>' if usages else "") + detail
    else:
        corps = detail + (f'<p class="l-score__usages">{" ".join(usages)}</p>' if usages else "")
    return (f'<div class="l-score" role="group" aria-label="Portolea score"><p class="l-score__titre">Portolea score</p>{tete}{corps}'
            f'<a class="n-btn n-btn--{"secondaire" if note else "primaire"} l-score__avis" href="/fr/compte/connexion/">'
            f'{icones.svg("pen-line")}Donnez votre avis</a></div>')


def bloc_pictos(attributs, genre="mouillage"):
    """Le mouillage en bref : une icône par critère, sa valeur, et un liseré vert, orange ou rouge selon qu'il est
    favorable ou non (gris : non renseigné). La valeur écrite porte le sens : la couleur ne fait que le souligner."""
    tous = attributs_mouillage.pictos(attributs) if genre == "mouillage" else attributs_port.pictos(attributs)
    o = [f'<li class="l-picto l-picto--{niveau}">{icones.svg(icone)}<span class="l-picto__nom">{libelle}</span>'
         f'<span class="l-picto__valeur">{e(valeur)}</span></li>'
         for _, icone, libelle, valeur, niveau in tous if niveau != "inconnu"]
    manque = [libelle[0].lower() + libelle[1:] for _, _, libelle, _, niveau in tous if niveau == "inconnu"]
    liste = ""
    if o:
        liste = (f'<ul class="l-pictos{" l-pictos--long" if len(o) > 4 else ""}" aria-label="{"Le mouillage" if genre == "mouillage" else "Le port"} en bref">{"".join(o)}</ul>'
                 + (f'<button class="n-btn n-btn--discret l-pictos__tout" type="button" data-pictos>Les {len(o)} critères</button>'
                    if len(o) > 4 else ""))
    if manque:
        liste += (f'<p class="l-pictos__manque">Non renseigné&nbsp;: {e(", ".join(manque))}. '
                  f'<a href="/fr/compte/connexion/">Compléter</a></p>')
    return liste


def bloc_repere(p):
    libelle, _, classe, zoom, _ = CATEGORIES[p["c"]]
    approx = " n-marqueur--approx" if p.get("approx") else ""
    if p.get("lieu"):  # une escale voisine : son repère (D112)
        classes, dessin = marqueur(p["lieu"], classe=approx)
    else:
        classes, dessin = f"n-marqueur n-marqueur--petit{classe}{approx}", icones.svg(p["icone"])
    texte = f'<p>{e(p["texte"])}</p>' if p.get("texte") else ""
    note = ""
    lien = f'<a href="{p["lien"]}">Voir la fiche</a>' if p.get("lien") else ""
    return (f'<div class="l-repere" data-c="{p["c"]}" data-zoom="{zoom}" data-lat="{p["lat"]:.5f}" data-lon="{p["lon"]:.5f}">'
            f'<button class="{classes}" type="button" aria-label="{e(p["nom"])}">'
            f'{dessin}</button><div class="l-repere__bulle"><p class="l-repere__type">{libelle}</p>'
            f'<p class="l-repere__nom">{e(p["nom"])}</p>{texte}{note}{lien}</div></div>')


def bloc_filtres(points):
    o = []
    for c, (libelle, icone, _, _, actif) in CATEGORIES.items():
        n = sum(p["c"] == c for p in points)
        if n:
            o.append(f'<button class="n-filtre" type="button" aria-pressed="{str(actif).lower()}" data-filtre="{c}">'
                     f'{icones.svg(icone)}{libelle}<span class="l-filtre__n">{n}</span></button>')
    return f'<div class="n-filtres l-carte__filtres" role="group" aria-label="Repères affichés sur la carte">{"".join(o)}</div>'


def b64(chemin):
    return base64.b64encode(chemin.read_bytes()).decode()


# Pictos des navires AIS, un par catégorie (frequentation.js) : icônes Lucide du design system, sauf le bateau à moteur,
# dessiné dans le même trait ; l'inconnu garde le point d'interrogation seul, son disque est tracé par la carte.
PICTOS_AIS = {"voilier": icones.chemins("sailboat"), "commerce": icones.chemins("ship"), "passagers": icones.chemins("users"),
              "peche": icones.chemins("fish"), "inconnu": re.sub(r"<circle[^>]*/>", "", icones.chemins("circle-help")),
              "moteur": '<path d="M22 16H2a4 4 0 0 0 4 4h12a4 4 0 0 0 4-4Z"/><path d="M6 16v-5h8l4 5"/><path d="M9 13.5h3"/>'}


def bloc_carte(fiche, lieu, points, vue, pointes, apercu, plan=None, regl=None, ais=None):
    """La carte : fixe (SVG), puis interactive quand lieu.js a chargé MapLibre et le fond de la fiche ; pour un port, son plan ;
    `regl` : zones réglementées et protégées des environs (reglementation) ; `ais` : fichier du relevé AIS quotidien
    (frequentation.js, D032), pour tout lieu géolocalisé : zone tracée, secteur, ou 250 m autour d'un simple point."""
    voisins = typo(f" Voisins pointés : {', '.join(donnees.nom_court(x['nom']) for x in pointes)}.") if pointes else ""
    fixe = f'<div class="l-carte__fixe" role="img" aria-label="Carte de {e(fiche["nom"])} et de ses environs.{e(voisins)}">{vue}</div>'
    cles = {reperes.cle(lieu)} | {reperes.cle(p["lieu"]) for p in points if p.get("lieu")}
    legende = (f'<figcaption class="l-carte__legende">{reperes.legende(cles - {None})}'
               'Repères indicatifs, pas des points d’approche. Fond de carte © <a href="/fr/credits/">OpenStreetMap</a>.</figcaption>')
    releve, ais_json = "", ""
    if ais and lieu.get("lat") is not None:  # navires AIS du relevé du jour (zone, secteur, ou 250 m autour d'un simple point) ; l'aperçu l'intègre tel quel
        releve = f' data-ais="{e(FREQUENTATION_URL)}/{e(ais)}"'
        if apercu and (FREQUENTATION / ais).exists():
            ais_json = f'<script type="application/json" class="l-carte__ais-donnees">{(FREQUENTATION / ais).read_text(encoding="utf-8")}</script>'
        legende += '<p class="l-carte__ais" hidden></p>'
        ais_json += f'<script type="application/json" class="l-carte__ais-icones">{json.dumps(PICTOS_AIS)}</script>'
    nom_fond = fiche["carte"].get("fond")
    if not nom_fond:  # sans fond de carte : la carte reste fixe, la ligne AIS s'affiche quand même sous elle
        return f'<figure class="l-carte"{releve}><div class="l-carte__vue">{fixe}</div>{legende}{ais_json}</figure>'
    classes, dessin = marqueur(lieu, 48, " n-repere--actif")
    centre = (f'<div class="l-repere" data-c="lieu" data-lat="{lieu["lat"]:.5f}" data-lon="{lieu["lon"]:.5f}">'
              f'<button class="{classes.replace("n-marqueur--petit", "n-marqueur--actif")}" type="button" aria-label="{e(fiche["nom"])}">'
              f'{dessin}</button><div class="l-repere__bulle"><p class="l-repere__type">{reperes.libelle(lieu) or LIBELLE_TYPE[lieu["type"]]}</p>'
              f'<p class="l-repere__nom">{e(fiche["nom"])}</p><p>{degres_minutes(lieu["lat"], lieu["lon"])}</p></div></div>')
    for r in lieu.get("reperes") or []:  # repères placés par le fondateur (Google Earth, admin), toujours visibles
        genre, icone = corrections.GENRES_REPERE[r["genre"]]
        icones.ensure_files({icone})
        type_ = "Débarquement" if r["genre"] == "ponton" else genre
        centre += (f'<div class="l-repere" data-c="{"ponton" if r["genre"] == "ponton" else "fondateur"}" data-lat="{r["lat"]:.5f}" '
                   f'data-lon="{r["lon"]:.5f}"><button class="n-marqueur n-marqueur--petit n-marqueur--service" type="button" '
                   f'aria-label="{e(r["nom"])}">{icones.svg(icone)}</button><div class="l-repere__bulle"><p class="l-repere__type">{type_}</p>'
                   f'<p class="l-repere__nom">{e(r["nom"])}</p><p>{degres_minutes(r["lat"], r["lon"])}</p></div></div>')
    # Vue de départ : le lieu, ses repères et les services proches (moins de 0,8 mille), qu'un repère isolé n'éloigne pas.
    coeur = [p for p in points if p["c"] in ("formalites", "services", "commerces")
             and milles((lieu["lat"], lieu["lon"]), (p["lat"], p["lon"])) <= 0.8] + [lieu]
    coeur += [{"lat": r["lat"], "lon": r["lon"]} for r in lieu.get("reperes") or []]
    forme = geometrie.feature(lieu)
    if forme:  # D026 : la zone de mouillage tient dans la vue de départ
        o, su, es, no = geometrie.emprise(forme)
        coeur += [{"lat": su, "lon": o}, {"lat": no, "lon": es}]
    cadre = (min(p["lon"] for p in coeur), min(p["lat"] for p in coeur), max(p["lon"] for p in coeur), max(p["lat"] for p in coeur))
    if apercu:  # tout dans la page : elle s'ouvre sans serveur
        polices = {f"{p}/0-255": b64(FONDS / "polices" / p / "0-255.pbf") for p in POLICES_APERCU}
        donnees_fond = (f'<script type="text/plain" id="fond-{nom_fond}">{b64(FONDS / f"{nom_fond}.pmtiles")}</script>'
                        f'<script type="application/json" id="polices-carte">{json.dumps(polices)}</script>')
        sources = f' data-fond="#fond-{nom_fond}" data-polices="#polices-carte"'
    else:
        donnees_fond = ""
        sources = f' data-fond="/assets/carte/{nom_fond}.pmtiles" data-polices="/assets/carte/polices/"'
    nombres = lambda t: ",".join(f"{v:.5f}" for v in t)  # noqa: E731
    geojson = plan and plan["features"] and json.dumps(plan, separators=(",", ":")).replace("</", "<\\/")
    regl_json = regl and json.dumps(regl, separators=(",", ":")).replace("</", "<\\/")
    return (f'<figure class="l-carte"{sources}{releve} data-cadre="{nombres(cadre)}" data-limites="{nombres(emprise_fond(nom_fond))}">'
            f'{bloc_filtres(points)}<div class="l-carte__vue">{fixe}</div>{legende}{bloc_plan(plan, lieu) if plan else ""}{bloc_reglementation(regl) if regl else ""}'
            f'<template class="l-carte__reperes">{centre}{"".join(bloc_repere(p) for p in points)}</template>{donnees_fond}'
            + (f'<script type="application/json" class="l-carte__plan">{geojson}</script>' if geojson else "")
            + (f'<script type="application/json" class="l-carte__regl">{regl_json}</script>' if regl_json else "")
            + (f'<script type="application/json" class="l-carte__zone">{json.dumps(forme, separators=(",", ":"))}</script>' if forme else "")
            + ais_json + '</figure>')


# ---------- Blocs ----------

def bloc_fil(etapes):
    items = []
    for nom, url in etapes:
        items.append(f'<li><a href="{url}">{e(nom)}</a></li>' if url else f'<li aria-current="page">{e(nom)}</li>')
    return f'<ol>{"".join(items)}</ol>'


def description_faits(fiche, zone, attributs, a_port, abrites, exposes):
    """Meta description d'une fiche automatique (D084) : ses faits vérifiés (fond, amarrage, abri, places, carburant…)
    plutôt qu'une phrase type commune à toutes ; None sous deux faits."""
    if attributs is not None:
        tous, ordre = attributs_mouillage.pictos(attributs), ("fond", "amarrage", "abri", "bateaux", "capacite", "prix")
    elif a_port is not None:
        tous, ordre = attributs_port.pictos(a_port), ("places", "bateaux", "carburant", "eau", "sanitaires", "vhf", "prix")
    else:
        return None
    def propre(v):  # « Ancre · Bouée » -> « ancre, bouée » ; « VHF », « US$ » gardent leurs capitales
        return ", ".join(m[0].lower() + m[1:] if len(m) > 1 and m[1].islower() else m for m in re.split(r" · | ; ", v))
    valeurs = {cle: propre(valeur) for cle, _, _, valeur, niveau in tous if niveau != "inconnu"}
    places, bateaux = valeurs.get("places", ""), valeurs.get("bateaux", "")
    formes = {"fond": "fond de {}", "amarrage": "amarrage : {}", "carburant": "carburant : {}", "vhf": "VHF {}", "eau": "eau au quai",
              "places": "{}" if re.search(r"\d", places) else "amarrage : {}", "bateaux": "bateaux {}" if bateaux.startswith("≤") else "{}"}
    if abrites:
        valeurs["abri"] = f"abrité des secteurs {', '.join(abrites)}"
    elif exposes:
        valeurs["abri"] = f"rouleur par houle de {', '.join(exposes)}"
    ou = fiche_auto.ou_chercher(zone) if zone["nom"] != fiche["nom"] else donnees.imp.PAYS[zone["pays"]]
    tete, faits = f"{fiche['nom']} ({ou}), {fiche['etiquette'].lower()}. ", []
    for cle in ordre:
        if cle in valeurs:
            fait = formes.get(cle, "{}").format(valeurs[cle])
            if len(tete + " ; ".join(faits + [fait]) + ".") <= 155:
                faits.append(fait)
    texte = " ; ".join(faits)
    return f"{tete}{texte[:1].upper()}{texte[1:]}." if len(faits) >= 2 else None


def section(cle, titre, corps, chapo=""):
    """Une section de la fiche, absente quand elle n'a rien à dire."""
    if not corps:
        return ""
    chapo = f'<p class="l-section__chapo">{chapo}</p>' if chapo else ""
    return (f'<section class="l-section" id="{cle}" aria-labelledby="t-{cle}"><h2 class="t-h2" id="t-{cle}">{titre}</h2>'
            f'{chapo}{corps}</section>')


def telephones(html):
    """Les numéros internationaux d'un texte deviennent des liens d'appel."""
    return contacts_guide.TEL.sub(lambda m: f'<a href="tel:+{re.sub(r"[^0-9]", "", m.group(0))}">{m.group(0)}</a>', html)


def md(texte):
    """Texte des guides : gras et italique gardés, liens réduits à leur texte."""
    texte = e(re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", texte))
    texte = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", texte)
    texte = telephones(texte)
    return re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", texte)


def paragraphes(lignes):
    """Lignes d'une section de guide : paragraphes, et listes pour les lignes à tiret."""
    o, puces = [], []
    for ligne in lignes + [""]:
        if ligne.startswith(("- ", "* ")):
            puces.append(f"<li>{md(ligne[2:])}</li>")
            continue
        if puces:
            o.append(f'<ul class="l-puces">{"".join(puces)}</ul>')
            puces = []
        if ligne:
            o.append(f"<p>{md(ligne)}</p>")
    return "".join(o)


# Colonnes des guides qui parlent d'eau, de carburant ou de technique : elles vont dans « Services », le reste « À terre ».
TECHNIQUE = fiche_auto.TECHNIQUE


def sans_references(texte):
    """Une cellule de guide sans ses références entre parenthèses « ([Préfecture](url), …) » : la provenance reste interne (§5)."""
    return re.sub(r"\s?\((?:[^()]*\[[^\]]+\]\([^)]*\)[^()]*)+\)", "", texte).strip()


def sans_intro(texte, resume):
    """La cellule sans les phrases de tête déjà affichées en intro de la fiche, pour ne rien lire deux fois."""
    def plat(t):  # l'intro a reçu la typographie (espaces insécables avant « : » ou « ; »), pas la cellule du guide
        return re.sub(r"[\u00a0\u202f]", " ", t)
    resume = plat(resume)  # une intro peut partir du milieu de la cellule (« Crocus : … Little Bay : … »)
    morceaux = [m for m in re.split(r"(?<=[.;!?])\s", texte) if plat(attributs_mouillage.nettoyer(m)).rstrip(" .;") not in resume]
    return " ".join(morceaux).strip()


def texte_unique(texte):
    """La description d'un mouillage écrite dans l'admin (D029), en paragraphes (lignes vides)."""
    corps = "".join(f"<p>{telephones(e(x.strip()))}</p>" for x in re.split(r"\n\s*\n", texte) if x.strip())
    return f'<div class="l-guide">{corps}</div>'


# ---------- Textes étoffés (D131) : description trop courte récrite, histoire du lieu, renvois à l'île ----------

TEXTES_FICHES = donnees.RACINE / "data/review/descriptions-fiches.csv"
_ETOFFEES = {}


def texte_publie(fiche, lieu, zone_nom):
    """Le texte brut de la rubrique « Le mouillage / Le port » sans texte étoffé : ce que etl/rediger_fiches.py a récrit."""
    corps = bloc_guide(fiche, zone_nom, lieu.get("description") or ("" if fiche.get("guide") else fiche["resume"]), entier=True)["mouillage"]
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", corps))).strip()


def etoffee(fiche, lieu, zone_nom):
    """La ligne de data/review/descriptions-fiches.csv du lieu, ou None : jamais sur une description du fondateur (admin),
    ni refusée (relu = non), ni quand le texte qu'elle récrit a changé depuis (empreinte de `source`)."""
    if "index" not in _ETOFFEES:
        _ETOFFEES["index"] = {}
        if TEXTES_FICHES.exists():
            with TEXTES_FICHES.open(encoding="utf-8", newline="") as f:
                _ETOFFEES["index"] = {r["lieu"]: r for r in csv.DictReader(f)}
    r = _ETOFFEES["index"].get(lieu["ext_key"])
    if lieu.get("description") or not r or r.get("relu", "").strip() == "non" or not r.get("texte", "").strip():
        return None
    return r if a_jour(r, fiche, lieu, zone_nom) else None


def a_jour(r, fiche, lieu, zone_nom):
    """Une ligne étoffée vaut tant que le texte qu'elle remplace n'a pas changé (empreinte `source`). Sans passage de guide,
    ce texte n'est que le résumé automatique (« Un quai de Madère. ») : un autre nom de zone ou de repère ne le contredit pas,
    la ligne reste valable (22/12 : 322 lignes perdues pour « port » devenu « quai »)."""
    return not fiche.get("guide") or r["source"] == textes_uniques.empreinte(texte_publie(fiche, lieu, zone_nom))


def zone_qui_a(d, lieu, cle):
    """(nom, chemin) de la zone la plus proche du lieu (île, puis archipel…) dont la page a `cle` (histoire, evenements)."""
    for z in reversed(ancetres(d, lieu["zone_key"])):
        chemin = d["chemins"].get(z["ext_key"], "")
        f = Path(__file__).resolve().parent / "contenu/zones" / (chemin.strip("/").split("/", 1)[-1].replace("/", "-") + ".json")
        if chemin.count("/") > 2 and f.exists() and json.loads(f.read_text(encoding="utf-8")).get(cle):
            return z["nom"], chemin
    return None


def bloc_histoire(r, ile):
    """Les faits d'histoire du lieu lui-même ; sans eux, un renvoi à la frise de son île (demande du fondateur, 17/12)."""
    faits = json.loads(r["histoire"]) if r and r.get("histoire") else []
    if faits:
        return ('<div class="l-guide"><h3 class="t-h3">Histoire</h3><ul class="l-puces">'
                + "".join(f"<li><strong>{e(quand)}</strong> : {e(fait)}</li>" for quand, fait in faits) + "</ul></div>")
    if ile:
        return f'<p class="l-renvoi">L’histoire {e(fiche_auto.de(ile[0]))} se lit sur <a href="{ile[1]}#histoire">sa page</a>.</p>'
    return ""


def bloc_sans_agenda(ile):
    """Aucun événement rattaché au lieu : ceux de son île, ou la mention qu'aucun n'est connu (demande du fondateur, 17/12)."""
    if ile:
        return f'<p class="l-renvoi">Les fêtes et régates {e(fiche_auto.de(ile[0]))} sont sur <a href="{ile[1]}#saison">sa page</a>.</p>'
    return '<p class="l-renvoi">Aucune fête, régate ou festival annuel connu à proximité.</p>'


def bloc_guide(fiche, zone, unique=None, entier=False):
    """Fiche automatique : le passage des guides réparti par thème (D018) et, replié, le texte de son secteur.

    La première colonne (amarrage, fond, prix) va au mouillage, les autres aux services ou à terre selon leur titre.
    """
    p = fiche.get("guide")
    if not p:
        return {"secteur": "", "mouillage": texte_unique(unique) if unique else "", "services": "", "terre": ""}
    secteur = ""
    if p["contexte"]:
        secteur = (f'<details class="l-secteur"><summary>{icones.svg("info")}<span><span class="l-secteur__titre">Secteur {e(zone)}</span>'
                   f'<span class="l-secteur__sous">Ce qui vaut pour tout le secteur · {e(" · ".join(t for t, _ in p["contexte"]))}</span></span>'
                   f'{icones.svg("chevron-down")}</summary><div class="l-secteur__texte l-guide__texte">'
                   + "".join(paragraphes(lignes) for _, lignes in p["contexte"]) + "</div></details>")
    ligne = ""  # plus de « Passage « … » » : la page ne dit pas d'où vient son texte (25/11)
    themes = {"mouillage": [], "services": [], "terre": []}
    for i, (titre, texte) in enumerate(p["colonnes"]):
        texte = sans_references(texte)
        if i == 0 and unique:
            continue  # D029 : la description de l'admin remplace la cellule d'amarrage du guide
        if i == 0 and not entier:  # un mouillage (D029) n'a plus d'intro à droite : son passage se lit en entier
            texte = sans_intro(texte, fiche.get("resume", ""))
        if texte:
            themes["mouillage" if i == 0 else "services" if TECHNIQUE.search(titre) else "terre"].append((titre, texte))
    res = {"secteur": secteur}
    for cle, colonnes in themes.items():
        corps = "".join((f'<h3 class="t-h3">{e(t)}</h3>' if len(colonnes) > 1 else "") + f"<p>{md(x)}</p>" for t, x in colonnes)
        res[cle] = corps and f'<div class="l-guide">{ligne if cle == "mouillage" else ""}{corps}</div>'
    if unique:
        res["mouillage"] = texte_unique(unique)
    return res


def bloc_regles(fiche):
    o = [f'<div class="n-alerte n-alerte--reglement">{icones.svg("shield")}<div><div class="n-alerte__titre">{e(r["titre"])}</div>'
         f'{e(r["texte"])}</div></div>' for r in fiche["regles"]]
    puces = "".join(f"<li>{e(x)}</li>" for x in fiche["arriver"])
    if puces:
        o.append(f'<div class="n-alerte">{icones.svg("navigation")}<div><div class="n-alerte__titre">Arriver</div>'
                 f'<ul class="l-puces">{puces}</ul></div></div>')
    return "".join(o)


def vide(texte):
    """Une rubrique sans donnée le dit (D024) : l'écart saute aux yeux et invite à compléter."""
    return f'<p class="l-vide">Non renseigné. {texte} <a href="/fr/compte/connexion/">Compléter la fiche</a></p>'


def abri_secteurs(fiche, attributs):
    """(secteurs abrités, secteurs d'où la houle fait rouler), de la fiche rédigée et des critères (abri_de, houle_de)."""
    abrites, exposes = attributs_mouillage.rose_secteurs(attributs or {})
    abrites |= set((fiche.get("abri") or {}).get("secteurs", ()))
    return attributs_mouillage.tri(abrites), attributs_mouillage.tri(exposes - abrites)


def bloc_abri(fiche, abrites, exposes):
    """La rose d'abri de toute fiche de mouillage (D024) : secteurs abrités, secteurs rouleurs, le reste non confirmé."""
    a = fiche.get("abri") or {}
    if a.get("titre"):
        titre, detail = a["titre"], a.get("detail", "")
    elif abrites:
        titre, detail = f"Abrité des secteurs {', '.join(abrites)}", "Autres secteurs non confirmés"
    elif exposes:
        titre, detail = f"Rouleur par houle de {', '.join(exposes)}", "Secteurs abrités non confirmés"
    else:
        titre, detail = "Abri non renseigné", "Vous connaissez la baie ? Complétez la fiche."
    description = a.get("description") or f"{titre}. {detail}"
    rouleur = '<span class="n-rose__cle n-rose__cle--expose"></span>Rouleur&nbsp;&nbsp; ' if exposes else ""
    return (f'<div class="n-rose">{rose(set(abrites), description, set(exposes))}<div class="n-rose__legende">'
            f'<div><strong>{e(titre)}</strong>{e(detail)}</div>'
            f'<div><span class="n-rose__cle n-rose__cle--abrite"></span>Abrité&nbsp;&nbsp; {rouleur}'
            f'<span class="n-rose__cle"></span>Non confirmé</div></div></div>')


RUBRIQUES = ("Type de fond", "Profondeur", "Type de mouillage", "Abri", "Prix", "Réglementation", "Accès", "Plage et annexe",
             "Douane", "Cyclones")
# Libellé d'attribut d'une fiche rédigée qui précise une rubrique.
ATTRIBUT_RUBRIQUE = {"Type de fond": "Fond", "Type de mouillage": "Amarrage", "Profondeur": "Profondeur", "Abri": "Abri",
                     "Prix": "Prix", "Réglementation": "Réglementation", "Accès": "Accès", "Plage et annexe": "Plage",
                     "Douane": "Clearance", "Cyclones": "Cyclones"}


def _valeur(a, cle):
    return referentiel.LIBELLE_VALEUR.get((cle, a.get(cle)), "")


def rubriques_mouillage(a, abrites, exposes):
    """Les rubriques de « Le mouillage » (D024, D029) : [(libellé, valeur ou "", nuance)], d'après les faits et les critères."""
    connus = {cle: valeur for cle, _, _, valeur, niveau in attributs_mouillage.pictos(a) if niveau != "inconnu"}
    web = a.get("_web", ())
    s = evaluation.evaluer(a)
    crit = {c["cle"]: c for c in s["criteres"]}
    fond = connus.get("fond", "").split(" · ")[0] if a.get("fond") else ""
    prof = f'{a["profondeur"]} m' if a.get("profondeur") else ""
    abri = ", ".join(x for x in (f"abrité des secteurs {', '.join(abrites)}" if abrites else "",
                                 crit["abri_vent"]["valeur_libelle"].lower() if crit["abri_vent"]["valeur"] and not abrites else "",
                                 crit["roulis"]["valeur_libelle"].lower() if crit["roulis"]["valeur"] else "",
                                 "vent irrégulier" if a.get("vent_irregulier") == "oui" else "") if x)
    statut = {"autorise": "Aucune restriction connue", "bouees": "Bouées obligatoires", "restreint": "Zone réglementée",
              "interdit": "Mouillage interdit"}.get(a.get("statut"), "")
    detail = textes_uniques.unique(a.get("statut_detail", ""))  # D036 : la phrase du guide, réécrite
    regle = f'{statut} : {detail}' if statut and detail else statut or detail
    plage = " · ".join(x for x in (crit["plage"]["valeur_libelle"] if crit["plage"]["valeur"] else "",
                                   crit["debarquement"]["valeur_libelle"].lower() if crit["debarquement"]["valeur"] else "",
                                   referentiel.LIBELLE_FAIT.get(("trajet_annexe", a.get("trajet_annexe", "")), "").lower()) if x)
    douane = {"oui": "Clearance sur place", "non": "Pas de clearance sur place"}.get(a.get("clearance"), "")
    if a.get("clearance_detail"):
        douane = f'{douane} : {a["clearance_detail"]}' if douane else a["clearance_detail"]
    nuit = dict(referentiel.NUIT).get(s["nuit"], "")
    return [("Type de fond", fond, "À confirmer" if "fond" in web else ""),
            ("Profondeur", prof, "À confirmer" if "profondeur" in web else "indicative" if prof else ""),
            ("Type de mouillage", connus.get("amarrage", ""), nuit),
            ("Abri", abri[:1].upper() + abri[1:], ""), ("Prix", connus.get("prix", ""), ""),
            ("Réglementation", regle, "À confirmer" if "statut" in web else ""),
            ("Accès", _valeur(a, "approche"), "À confirmer" if "approche" in web else ""),
            ("Plage et annexe", plage[:1].upper() + plage[1:], "À confirmer" if "plage" in web else ""),
            ("Douane", douane, ""), ("Cyclones", referentiel.LIBELLE_FAIT.get(("abri_cyclonique", a.get("abri_cyclonique", "")), ""), "")]


def ligne_attribut(libelle, valeur, nuance="", action=""):
    """`action` : HTML d'un bouton posé sous la valeur (D061 : « Réserver une place » sous le fait Réservation)."""
    if not valeur:
        return f'<div><dt>{e(libelle)}</dt><dd class="n-attributs__vide">Non renseigné</dd></div>'
    nuance = f'<span class="n-attributs__nuance">{e(nuance)}</span>' if nuance else ""
    classe = ' class="n-attributs__avec-action"' if action else ""  # sur toute la largeur au téléphone
    return f'<div{classe}><dt>{e(libelle)}</dt><dd>{e(valeur)}{nuance}{action}</dd></div>'


# Rubriques de la colonne de droite, sous les pictos et la rose : ce que les pictos ne disent pas déjà.
RUBRIQUES_BREF = ("Réglementation", "Accès", "Plage et annexe", "Douane", "Cyclones")
FACULTATIVES = ("Douane", "Cyclones")  # affichées seulement quand elles sont connues


LIEN_CLEARANCE = '<small class="l-bref__lien"><a href="#clearance">Démarches et formulaires</a></small>'


def ligne_douane(bureau):
    """D099 : ligne Douane d'une fiche qui n'en a pas (ports, mouillages sans fait rédigé) quand elle porte le module :
    le bureau, ou les formalités en ligne du pays, et le renvoi au module."""
    return ligne_attribut("Douane", bureau["nom"] if bureau else "Formalités en ligne", "", LIEN_CLEARANCE)


def bloc_rubriques_bref(fiche, rubriques, clearance=False):
    """« En bref » (D022, relu le 23/11) : réglementation, accès, plage et annexe, que la fiche rédigée peut préciser.
    Fond, profondeur, amarrage, abri et prix sont déjà dans les pictos et la rose. Sans donnée, « Non renseigné »."""
    propres = {x["label"]: x for x in fiche["attributs"]}
    o = []
    for libelle, valeur, nuance in rubriques:
        if libelle not in RUBRIQUES_BREF:
            continue
        redige = propres.get(ATTRIBUT_RUBRIQUE[libelle])
        if redige and not redige["valeur"].lower().startswith("non "):  # « Non confirmée » : rien de plus que les critères
            valeur, nuance = redige["valeur"], redige.get("nuance", "")
        if valeur or libelle not in FACULTATIVES:
            # D099 : la douane renvoie au module « Faire sa clearance ici » au lieu de le répéter
            # dans son propre bloc (<small>) : une seule traduction par langue, la même sur toutes les fiches
            lien = LIEN_CLEARANCE if clearance and libelle == "Douane" else ""
            o.append(ligne_attribut(libelle, valeur, nuance, lien))
    if clearance and not any("#clearance" in x for x in o):  # pas de ligne Douane : on la pose, avec le renvoi
        o.append(ligne_douane(clearance if isinstance(clearance, dict) else None))
    return f'<dl class="n-attributs l-bref__rubriques">{"".join(o)}</dl>' if o else ""


def bloc_attributs_propres(fiche):
    """« Le mouillage » : les attributs propres d'une fiche rédigée (tenue, bouées, quai, VHF) ; ceux que les pictos ou
    la colonne de droite reprennent déjà (fond, amarrage, profondeur, abri, prix, réglementation, accès, plage) n'y sont pas."""
    deja = set(ATTRIBUT_RUBRIQUE.values())
    o = [ligne_attribut(x["label"], x["valeur"], x.get("nuance", "")) for x in fiche["attributs"] if x["label"] not in deja]
    return f'<dl class="n-attributs">{"".join(o)}</dl>' if o else ""


# Icône d'un fait relevé sur le web, d'après son texte.
ICONES_WEB = (("restaurant", "utensils"), ("snack", "utensils"), ("bar", "beer"), ("café", "coffee"), ("boulangerie", "croissant"),
              ("supérette", "shopping-cart"), ("supermarché", "shopping-cart"), ("épicerie", "shopping-cart"), ("carburant", "fuel"),
              ("station-service", "fuel"), ("laverie", "washing-machine"), ("boulangerie", "croissant"), ("musée", "landmark"),
              ("eau potable", "droplets"), ("pharmacie", "pill"), ("distributeur", "landmark"), ("banque", "landmark"),
              ("plongée", "fish"), ("point de vue", "binoculars"), ("église", "church"), ("plage", "tree-palm"),
              ("bouée", "anchor"), ("mouillage", "anchor"), ("zone", "shield"))


def icone_web(texte):
    t = texte.lower()
    return next((ic for mot, ic in ICONES_WEB if mot in t), "map-pin")


def bloc_web(faits):
    """Faits relevés sur des sources ouvertes (etl/completer_web.py, D024), avec leur source ; à confirmer sur place."""
    if not faits:
        return ""
    items = "".join(f"<li>{icones.svg(icone_web(v))}<span>{e(referentiel.sans_source(v))}</span></li>" for v, _ in faits
                    if referentiel.sans_source(v))  # aucune source citée (25/11)
    return f'<ul class="l-liste">{items}</ul><p class="l-source">À confirmer sur place.</p>' if items else ""


def a_(nom):
    """« à Tyrrel Bay », « au Carbet », « aux Saintes » : la préposition devant le nom d'une escale."""
    for article, contracte in (("Le ", "au "), ("Les ", "aux ")):
        if nom.startswith(article):
            return contracte + nom[len(article):]
    return f"à {nom}"


def faq_mouillage(fiche, lieu, abrites, exposes, proches, ou, rubriques):
    """Les cinq questions communes à toute fiche de mouillage (D024) : où, abri, fond, prix, voisins. Une fiche rédigée
    remplace l'une d'elles par son « theme » et ajoute ses propres questions après."""
    nom = fiche["nom"]
    v = {libelle: valeur for libelle, valeur, _ in rubriques}
    manque = f"Portolea n’a pas encore d’information vérifiée sur ce point {a_(nom)}. Vous connaissez la baie ? Complétez la fiche."
    if abrites or exposes:
        abri = f"{nom} est abrité des secteurs {', '.join(abrites)}" if abrites else nom
        if exposes:
            abri += f"{' ;' if abrites else ' :'} la houle de {', '.join(exposes)} y fait rouler"
        abri += ". Les autres secteurs ne sont pas confirmés : regardez la météo marine de la fiche et arrivez de jour."
    elif v["Abri"]:
        abri = f"{v['Abri']}. Les secteurs abrités ne sont pas confirmés : regardez la météo marine de la fiche et arrivez de jour."
    else:
        abri = manque
    if v["Type de fond"] or v["Profondeur"]:
        fond = " ".join(x for x in (v["Type de fond"], f"par {v['Profondeur']}" if v["Profondeur"] else "") if x)
        fond = f"{fond[0].upper()}{fond[1:]}. Fonds indicatifs : sondez à l’arrivée et n’ancrez ni sur herbier ni sur corail."
    else:
        fond = manque
    prix = (f"{v['Prix']}. Faites confirmer les montants sur place." if v["Prix"] else
            f"Portolea n’a pas relevé de tarif pour {nom} : demandez au gestionnaire ou à la capitainerie la plus proche, "
            "et dites-nous ce que vous avez payé.")
    voisins_ = (f"À moins de {RAYON} milles : " + ", ".join(f"{donnees.nom_court(x['nom'])} ({distance(lieu, x)})" for x in proches) + "."
                if proches else f"Aucun autre mouillage ou port répertorié à moins de {RAYON} milles.")
    communes = {
        "ou": {"q": f"Où se trouve {nom} ?", "r": f"{nom} est {fiche_auto.article(fiche['etiquette'])} de {ou}, "
                                                  f"par {degres_minutes(lieu['lat'], lieu['lon'])}. "
                                                  + ("Ce point est le centre de la zone de mouillage tracée sur la carte de la fiche ; "
                                                     if lieu.get("zone") else
                                                     "Ce point est un repère à proximité, pas le mouillage lui-même ; " if lieu.get("nature_repere") == "repere"
                                                     else "Ce repère situe l’escale ; ") + "ce n’est pas un point d’approche."},
        "abri": {"q": f"{nom} : est-ce un bon abri ?", "r": abri},
        "fond": {"q": f"Quel est le fond {a_(nom)} ?", "r": fond},
        "prix": {"q": f"Combien coûte une nuit {a_(nom)} ?", "r": prix},
        "voisins": {"q": f"Quelles escales sont proches de {nom} ?", "r": voisins_, "hors": True},  # les voisins ne datent pas la fiche
    }
    for x in fiche["faq"]:
        if x.get("theme") in communes:
            communes[x["theme"]] = x
    return list(communes.values()) + [x for x in fiche["faq"] if x.get("theme") not in communes]


def bloc_services(fiche):
    o = []
    for s in fiche["services"]:
        faits = "".join(f"<li>{icones.svg(ic)}<span>{e(t)}</span></li>" for ic, t in s["faits"])
        contacts = "".join(
            f'<li>{icones.svg(ic)}' + (f'<a href="{lien}">{e(t)}</a>' if lien else f"<span>{e(t)}</span>") + "</li>"
            for ic, t, lien in s["contacts"])
        note = (f'<div class="n-alerte n-alerte--attention">{icones.svg("triangle-alert")}<div>{e(s["note"])}</div></div>'
                if s.get("note") else "")
        o.append(f'<article class="l-operateur"><h3 class="t-h3">{e(s["nom"])}</h3><p class="l-operateur__ou">{e(s["ou"])}</p>'
                 f'<ul class="l-liste">{faits}</ul><ul class="l-contacts">{contacts}</ul>{note}</article>')
    return "".join(o)


def bloc_a_terre(fiche):
    return "".join(f"<li>{icones.svg(ic)}<span>{e(t)}</span></li>" for ic, t in fiche["a_terre"])


AUTOUR_NAUTIQUE = ("Eau", "Carburant", "Déchets", "Réparation", "Accastillage", "Sortie de l’eau", "Confort")


AUTOUR_NAUTIQUE_PORT = ("Au ponton", "Réparation", "Accastillage", "Sortie de l’eau")


def bloc_autour(a, nautique):
    """Services « Autour » saisis par le fondateur (D029), par catégorie : sur place, à proximité ; ceux de l'agent encore en
    attente (« _web », Gemini du 15/12) avec « à confirmer ». Ceux des guides et du web sont déjà dans le texte et les listes."""
    lignes = []
    for categorie, liste in referentiel.AUTOUR:
        if (categorie in AUTOUR_NAUTIQUE) != nautique:
            continue
        presents = [f'{libelle}{" (à proximité)" if a.get(f"svc_{k}") == "proximite" else ""}'
                    f'{" (à confirmer)" if f"svc_{k}" in a.get("_web", ()) else ""}' for k, libelle in liste
                    if (f"svc_{k}" in a.get("_fondateur", ()) or f"svc_{k}" in a.get("_web", ())) and a.get(f"svc_{k}") in ("sur_place", "proximite")]
        if presents:
            lignes.append(f"<li><strong>{e(categorie)}</strong>&nbsp;: {e(', '.join(presents))}</li>")
    return f'<ul class="l-autour">{"".join(lignes)}</ul>' if lignes else ""


def bloc_autour_port(a, nautique):
    """Services d'un port (D052), par catégorie : au ponton (avec tarif), réparation, levage… ou commerces et transports à terre.
    Toutes les sources comptent (OSM, tables de l'itinéraire, agent « à confirmer », fondateur) : rien ne les dit ailleurs sur la fiche."""
    lignes = []
    for categorie, liste in referentiel.AUTOUR_PORT:
        if (categorie in AUTOUR_NAUTIQUE_PORT) != nautique:
            continue
        presents = []
        for k, libelle in liste:
            if a.get(f"svc_{k}") not in ("sur_place", "proximite"):
                continue
            tarif = dict(referentiel.TARIF_PONTON).get(a.get(f"svc_{k}_tarif", ""), "")
            presents.append(libelle + (" (à proximité)" if a.get(f"svc_{k}") == "proximite" else "") + (f" ({tarif.lower()})" if tarif else "")
                            + (" (à confirmer)" if f"svc_{k}" in a.get("_web", ()) else ""))
        if presents:
            lignes.append(f"<li><strong>{e(categorie)}</strong>&nbsp;: {e(', '.join(presents))}</li>")
    return f'<ul class="l-autour">{"".join(lignes)}</ul>' if lignes else ""


def bloc_faits_port(a, reservation=""):
    """« Le port » : les faits que ni les pictos ni les pastilles ne montrent (réservation, chenal, gardiennage, langues…).
    D061 : avec une adresse de réservation en ligne, le fait Réservation dit « En ligne » (l'adresse le prouve, quoi qu'en dise
    le référentiel) et porte le bouton « Réserver une place », placé près du fait à la demande du fondateur (26/11)."""
    faits = attributs_port.faits_fiche(a or {})
    bouton = ""
    if reservation:
        bouton = (f'<a class="n-btn n-btn--primaire n-attributs__action" href="{e(reservation)}" rel="noopener nofollow" target="_blank" '
                  f'data-sortie="reservation">'
                  f'{icones.svg("calendar-check")}Réserver une place</a>')
        faits = [("Réservation", "En ligne")] + [(l, v) for l, v in faits if l != "Réservation"]
    lignes = "".join(ligne_attribut(l, v, action=bouton if l == "Réservation" else "") for l, v in faits)
    return f'<dl class="n-attributs">{lignes}</dl>' if faits else ""


def bloc_activites(cles, nuance=""):
    """Les activités cochées dans l'admin (D015), en pictos ; servi aussi par les pages d'île."""
    choisies = [donnees.ACTIVITES[k] for k in cles or [] if k in donnees.ACTIVITES]
    if not choisies:
        return ""
    icones.ensure_files({ic for _, ic in choisies})
    return ('<ul class="l-liste">' + "".join(f"<li>{icones.svg(ic)}<span>{e(t)}</span></li>" for t, ic in choisies) + "</ul>"
            + (f'<p class="l-source">{e(nuance)}</p>' if nuance else ""))


def bloc_activites_mouillage(fiche, a):
    """« Activités » d'un mouillage (D025) : celles de l'admin, puis des guides ou du web ; sinon « Non renseigné »."""
    cles = list(fiche.get("activites") or []) + [k for k in attributs_mouillage._liste((a or {}).get("activites", "")) if k not in (fiche.get("activites") or [])]
    if not cles:
        return '<dl class="n-attributs"><div><dt>Activités</dt><dd class="n-attributs__vide">Non renseigné</dd></div></dl>'
    return '<h3 class="t-h3">Activités</h3>' + bloc_activites(cles, "À confirmer sur place." if "activites" in (a or {}).get("_web", ()) else "")


def bloc_a_voir(d, lieu, fiche, dims, apercu):
    """Chaque lieu à voir avec sa photo ; sans photo, un extrait de carte, et à défaut de position, son icône."""
    par_cle = {x["ext_key"]: x for x in d["lieux"]}
    o = []
    for item in fiche["a_voir"]:
        cible = par_cle.get(item.get("lieu"))
        place = cible and cible["lat"] is not None
        nom = (f'<a href="{d["chemins_lieux"][cible["ext_key"]]}">{e(item["nom"])}</a>' if cible and cible["type"] in fiche_auto.TYPES
               else e(item["nom"]))  # un repère n'a pas de fiche
        loin = f'<span class="l-voir__distance">{distance(lieu, cible)}</span>' if place else ""
        photo, note = item.get("photo"), ""
        if photo and photo["id"] in dims:
            media = image(photo, dims[photo["id"]], apercu, "112px", taille_apercu=480)
            note = f'<p class="l-voir__note">{credit(photo)}</p>'
        elif place:
            media = mini_carte(cible["lat"], cible["lon"], item["icone"])
        else:
            media = icones.svg(item["icone"])
        o.append(f'<li><div class="l-voir__media">{media}</div><div><h3 class="l-voir__nom">{nom}{loin}</h3>'
                 f'<p>{e(item["texte"])}</p>{note}</div></li>')
    return "".join(o)


# ---------- Agenda : régates, fêtes et festivals autour du lieu (D039) ----------

_AGENDA = {}


def agenda_du_lieu(cle):
    """Les événements relus rattachés au lieu (data/review/evenements.csv), chargés une fois par construction."""
    if "index" not in _AGENDA:
        _AGENDA["index"] = evenements.par_lieu(evenements.lire())
    return _AGENDA["index"].get(cle, [])


def ou_agenda(lieu, ev):
    d = milles((lieu["lat"], lieu["lon"]), (ev["lat"], ev["lon"]))
    ville = e(ev["ville"]) if ev["ville"] else ""
    if d < 1:
        return ville or "sur place"
    return f"{ville}, à {round(d)} M" if ville else f"à {round(d)} M"


def bloc_agenda(lieu, liste):
    """L'année d'un coup d'œil (une bande par événement, comme sur les pages d'île), puis chaque événement :
    quand, nom avec le picto de son genre, où, ce qu'on y vit, l'effet sur le mouillage. Jamais de source (D036)."""
    if not liste:
        return ""
    icones.ensure_files({evenements.GENRES[ev["genre"]][1] for ev in liste})
    tete = "".join(f'<th scope="col" title="{m}">{m[0].upper()}</th>' for m in evenements.MOIS)
    rangs = "".join(f'<tr><th scope="row">{e(ev["nom"])}</th>'
                    + "".join(f'<td{" class=z-on" if m in ev["mois"] else ""}></td>' for m in range(1, 13)) + "</tr>" for ev in liste)
    items = []
    for ev in liste:
        libelle, icone = evenements.GENRES[ev["genre"]]
        prochaine = ""
        if evenements.a_venir(ev["prochaine"]):
            debut, _, fin = ev["prochaine"].partition("/")
            prochaine = f' <span class="l-agenda__dates">Prochaine édition : {"du " + date_fr(debut) + " au " + date_fr(fin) if fin and fin != debut else "le " + date_fr(debut)}.</span>'
        conseil = f'<p class="l-agenda__conseil">{icones.svg("anchor")}{e(ev["conseil"])}</p>' if ev["conseil"] else ""
        items.append(f'<li><span class="z-quand">{e(evenements.quand_court(ev["mois"]))}</span><div>'
                     f'<strong><span class="l-agenda__genre" title="{libelle}">{icones.svg(icone)}</span>{e(ev["nom"])}</strong> '
                     f'<span class="l-agenda__ou">{ou_agenda(lieu, ev)}</span>'
                     f'<p>{e(ev["quand"][:1].upper() + ev["quand"][1:])}. {e(ev["texte"])}{prochaine}</p>{conseil}</div></li>')
    return (f'<table class="z-an l-agenda__an" aria-hidden="true"><thead><tr><td></td>{tete}</tr></thead><tbody>{rangs}</tbody></table>'
            f'<ul class="z-detail l-agenda">{"".join(items)}</ul>'
            '<p class="l-corriger">Dates fixées chaque année par les organisateurs : vérifiez-les avant de prévoir votre escale.</p>')


def evenements_json_ld(liste, url, lieu):
    """Les éditions datées, en Event schema.org : les moteurs les lient à la fiche."""
    graphe = []
    for ev in liste:
        if not evenements.a_venir(ev["prochaine"]):
            continue
        debut, _, fin = ev["prochaine"].partition("/")
        graphe.append({"@type": "Event", "name": ev["nom"], "startDate": debut, "endDate": fin or debut, "description": ev["texte"],
                       "eventAttendanceMode": "https://schema.org/OfflineEventAttendanceMode",
                       "location": {"@type": "Place", "name": ev["ville"] or lieu["nom"],
                                    "geo": {"@type": "GeoCoordinates", "latitude": ev["lat"], "longitude": ev["lon"]}},
                       "url": f"{url}#agenda"})
    return graphe


# ---------- Photos et vidéos ----------

def index_photos():
    """Dimensions des photos préparées par etl/photos.py, par identifiant. Lu une fois par construction (une copie par appel :
    les pages ne le modifient pas, mais un test peut)."""
    return dict(_index_photos())


@functools.lru_cache(maxsize=None)
def _index_photos():
    chemin = PHOTOS / "index.json"
    return json.loads(chemin.read_text(encoding="utf-8")) if chemin.exists() else {}


@functools.lru_cache(maxsize=None)
def _affiliation():
    """Offres d'affiliation (site/contenu/affiliation.json), lues une fois par construction et non à chaque fiche."""
    return typo(json.loads((CONTENU / "affiliation.json").read_text(encoding="utf-8")))


@functools.lru_cache(maxsize=None)
def _modele():
    return (ICI / "pages/lieu.html").read_text(encoding="utf-8")


def image(photo, dims, apercu, tailles, prioritaire=False, taille_apercu=960):
    """La balise <img> : deux largeurs sur le site ; dans l'aperçu, une seule, intégrée à la page."""
    if apercu:
        fichier = PHOTOS / f'{photo["id"]}-{taille_apercu}.webp'
        src = f'src="data:image/webp;base64,{b64(fichier)}"'
    else:
        base = f'/assets/photos/{photo["id"]}'
        src = f'src="{base}-960.webp" srcset="{base}-480.webp 480w, {base}-960.webp 960w" sizes="{tailles}"'
    charge = 'fetchpriority="high"' if prioritaire else 'loading="lazy"'
    return (f'<img {src} width="{dims["largeur"]}" height="{dims["hauteur"]}" alt="{e(photo["alt"])}" '
            f'{charge} decoding="async">')


def credit(photo):
    """Crédit exigé par la licence : auteur et licence, chacun avec son lien."""
    if photo["licence"] == "Portolea":  # photo du fondateur envoyée depuis l'admin : pas de licence libre à citer
        return f'Photo {e(photo["auteur"])}'
    return (f'Photo <a href="{e(photo["page"])}">{e(photo["auteur"])}</a>, '
            f'<a href="{e(photo["licence_url"])}" rel="license">{e(photo["licence"])}</a>')


def bloc_galerie(nom, photos, dims, apercu, tailles="(min-width: 900px) 400px, 100vw"):
    items = "".join(f'<li class="l-photo">{image(p, dims[p["id"]], apercu, tailles, i == 0)}'
                    f'<p class="l-photo__credit">{credit(p)}</p></li>' for i, p in enumerate(photos))
    nav = ""
    if len(photos) > 1:
        nav = (f'<div class="l-galerie__nav"><button class="l-galerie__prec" type="button" aria-label="Photo précédente" disabled>'
               f'{icones.svg("chevron-right")}</button><span class="l-galerie__compte">1 / {len(photos)}</span>'
               f'<button class="l-galerie__suiv" type="button" aria-label="Photo suivante">{icones.svg("chevron-right")}</button></div>')
    return (f'<figure class="l-galerie"><ul class="l-galerie__defile" tabindex="0" aria-label="Photos de {e(nom)}">{items}</ul>'
            f'{nav}</figure>')


def bloc_media(nom, photos, dims, apercu, videos):
    """Mouillage (D037) : photos et vidéos sous le titre, avec un seul bouton pour en ajouter ; sans média, une ligne le dit."""
    galerie = bloc_galerie(nom, photos, dims, apercu, "(min-width: 900px) 760px, 100vw") if photos else ""
    vide = "" if photos or videos else '<p class="l-media__vide">Pas encore de photo ni de vidéo de cette escale.</p>'
    return (f'<section class="l-media" aria-labelledby="t-media"><h2 class="u-masque" id="t-media">Photos et vidéos</h2>'
            f'{galerie}{videos}<div class="l-media__envoi">{vide}<a class="n-btn n-btn--secondaire" href="/fr/compte/connexion/">'
            f'{icones.svg("camera")}Ajouter une photo ou une vidéo</a></div></section>')


def bloc_videos(videos, apercu):
    vues = set()
    videos = [v for v in videos if not (v["id"] in vues or vues.add(v["id"]))]  # une page n'affiche jamais deux fois la même vidéo
    if not videos:
        return ""
    o = []
    for v in videos:
        court = v["format"] == "short"
        vignette = f'https://i.ytimg.com/vi/{v["id"]}/hqdefault.jpg'
        cache = VIGNETTES / f'{v["id"]}.jpg'
        if apercu and cache.exists():
            vignette = f"data:image/jpeg;base64,{b64(cache)}"
        url = f'https://www.youtube.com/shorts/{v["id"]}' if court else f'https://www.youtube.com/watch?v={v["id"]}'
        langue = f' lang="{v["langue"]}"' if v["langue"] != donnees.LANGUE else ""
        sujet = f'<p class="l-video__sujet">{e(v["sujet"])}</p>' if v.get("sujet") else ""
        o.append(f'<li class="l-video{" l-video--court" if court else ""}"><a class="l-video__lien" href="{url}" '
                 f'data-video="{v["id"]}" data-titre="{e(v["titre"])}" target="_blank" rel="noopener" '
                 f'aria-labelledby="lv-lire lv-{v["id"]}">'
                 f'<img src="{vignette}" width="480" height="360" alt="" loading="lazy" '
                 f'decoding="async"><span class="l-video__lecture">{icones.svg("play")}</span>'
                 f'<span class="l-video__duree">{v["duree"] // 60}:{v["duree"] % 60:02d}</span></a>'
                 f'<h3 class="l-video__titre" id="lv-{v["id"]}"{langue}><bdi>{e(v["titre"])}</bdi></h3>'
                 f'<p class="l-video__source"><bdi>{e(v["chaine"])}</bdi> · {date_fr(v["date"])}</p>{sujet}</li>')
    # Titre et chaîne en <bdi>, libellé du lien écrit une fois : une vidéo ajoutée n'apporte aucun texte à traduire (D092)
    return (f'<section class="l-section" id="videos" aria-labelledby="t-videos"><h2 class="t-h2" id="t-videos">En vidéo</h2>'
            f'<span id="lv-lire" hidden>Lire la vidéo</span>'
            f'<p class="l-section__chapo">Des vidéos récentes publiées sur YouTube, choisies pour préparer l’escale.</p>'
            f'<ul class="l-videos">{"".join(o)}</ul><p class="l-videos__note">La vidéo se lit avec le lecteur de YouTube, '
            f'qui peut enregistrer votre visite.</p></section>'
            f'<dialog class="l-lecteur" aria-labelledby="t-lecteur"><div class="l-lecteur__tete">'
            f'<p class="l-lecteur__titre" id="t-lecteur"></p><button class="l-lecteur__fermer" type="button" '
            f'data-lecteur-fermer aria-label="Fermer la vidéo">{icones.svg("x")}</button></div>'
            f'<div class="l-lecteur__cadre"></div></dialog>')


def bloc_invite() -> str:
    """Invitation à créer un compte, ouverte par lieu.js dès la 2e fiche consultée sans être connecté ; fermable (D088)."""
    avantages = [("message-circle", "Donnez votre avis et publiez vos photos."),
                 ("bookmark", "Gardez vos mouillages et vos ports préférés."),
                 ("route", "Préparez vos itinéraires, à la mesure de votre bateau.")]
    return (f'<dialog class="l-invite" aria-labelledby="t-invite"><button class="l-invite__fermer" type="button" data-invite-fermer '
            f'aria-label="Fermer">{icones.svg("x")}</button><h2 class="t-h2" id="t-invite">Créez votre compte gratuit</h2>'
            f'<p>Un compte Portolea est gratuit, sans mot de passe : vous vous connectez avec un compte que vous avez déjà.</p>'
            f'<ul class="l-invite__avantages">' + "".join(f'<li>{icones.svg(i)}<span>{t}</span></li>' for i, t in avantages) + '</ul>'
            f'<a class="n-btn n-btn--primaire n-btn--large" href="/fr/compte/inscription/" data-invite-inscription>Créer mon compte gratuit</a>'
            f'<p class="t-petit">Déjà membre ? <a href="/fr/compte/connexion/">Se connecter</a> · '
            f'<button class="l-invite__plus-tard" type="button" data-invite-fermer>Plus tard</button></p></dialog>')


def bloc_affiliation(choisies, ile, mention):
    if not choisies:
        return ""
    cartes = "".join(
        f'<li class="s-offre">{icones.svg(o["icone"])}<div class="s-offre__texte"><h3>{e(o["titre"])}</h3><p>{e(o["texte"])}</p></div>'
        f'<div class="s-offre__action"><a class="n-btn n-btn--secondaire" href="/go/{o["id"]}/" rel="sponsored noopener" '
        f'target="_blank">{e(o["bouton"])}</a><span class="s-offre__mention">Lien affilié</span></div></li>' for o in choisies)
    return (f'<section class="s-affil" aria-labelledby="t-affil"><div class="s-affil__tete">'
            f'<h2 class="t-h3" id="t-affil">Préparer votre escale à {e(ile)}</h2><p class="s-affil__mention">{e(mention)}</p></div>'
            f'<ul class="s-affil__offres">{cartes}</ul></section>')


def bloc_voisins(d, lieu, proches, notes=None):
    """Les voisins à moins de RAYON milles, avec leur Portolea score quand ils en ont un (D045)."""
    o = []
    for autre in proches:
        note = (notes or {}).get(autre["ext_key"])
        classes, dessin = marqueur(autre, 30, " n-marqueur--approx" if autre["coord_status"] == "approx" else "")
        zone = d["par_cle"][autre["zone_key"]]
        ou = donnees.nom_zone(zone) if zone["niveau"] == "pays" else f'{zone["nom"]}, {donnees.imp.PAYS[zone["pays"]]}'
        position = f' · <span class="l-voisins__note">{_dec(note)}/10</span>' if note is not None else ""
        o.append(f'<li><a class="n-lieu n-lieu--plat" href="{d["chemins_lieux"][autre["ext_key"]]}">'
                 f'<span class="{classes}">{dessin}</span>'
                 f'<span><span class="n-lieu__nom">{e(donnees.nom_court(autre["nom"]))}</span>'
                 f'<span class="n-lieu__zone">{LIBELLE_TYPE[autre["type"]]} · {e(ou)}{position}</span></span>'
                 f'<span class="l-voisins__distance">{distance(lieu, autre)}</span></a></li>')
    return "".join(o)


def bloc_renvois(d, lieu):
    zone = d["par_cle"][lieu["zone_key"]]
    texte = f"Toute l’île de {zone['nom']}" if zone["niveau"] == "ile" else f"Tout le secteur {donnees.nom_zone(zone)}"  # 18/12 : Cannes n'est pas sur une île
    return f'<p class="l-renvois"><a href="{d["chemins"][zone["ext_key"]]}">{e(texte)}</a></p>'


def bloc_faq(faq):
    o = []
    for x in faq:
        question = x["q"].rstrip(" \u00a0?")  # le point d'interrogation revient derrière une espace insécable
        o.append(f'<details><summary data-faq-q>{e(question)}&nbsp;?{icones.svg("chevron-down")}</summary>'
                 f'<p data-faq-r>{maj_fiches.hors(e(x["r"])) if x.get("hors") else e(x["r"])}</p></details>')
    return "".join(o)


def bloc_contacts(liste):
    """Lignes « En bref » : VHF, téléphones (appel en un geste) et horaires des guides."""
    o = []
    for genre, nom, valeur, lien in liste:
        nom = f'<span class="l-bref__nom">{e(nom)}</span>' if nom else ""
        if genre == "vhf":
            o.append(f"<div><dt>VHF</dt><dd>Canal {e(valeur)}{nom}</dd></div>")
        elif genre == "horaire":
            o.append(f"<div><dt>Horaires</dt><dd>{e(valeur[0].upper() + valeur[1:])}{nom}</dd></div>")
        else:
            o.append(f'<div><dt>Téléphone</dt><dd><a href="{lien}">{e(valeur)}</a>{nom}</dd></div>')
    return "".join(o)


def bloc_sommaire(parties, rappel=""):
    """Raccourcis vers les sections présentes, dans l'ordre de la fiche ; `rappel` (nom, pastilles) s'affiche quand
    la carte « En bref » sort de l'écran (lieu.js)."""
    liens = "".join(f'<a class="n-filtre" href="#{cle}">{titre}</a>' for cle, titre, corps in parties if corps)
    rappel = f'<p class="l-sommaire__rappel" hidden>{rappel}</p>' if rappel else ""
    return f'<nav class="l-sommaire" aria-label="Sur cette fiche">{rappel}<div class="n-filtres">{liens}</div></nav>'


def bloc_coord(lieu):
    """La position du lieu, à copier ou à ouvrir dans l'appli de cartographie, avec sa note (repère, pas un point d'approche)."""
    coordonnees = degres_minutes(lieu["lat"], lieu["lon"])
    return (f'<p class="l-coord"><span class="t-donnee">{coordonnees}</span><button class="n-btn n-btn--discret" type="button" '
            f'data-copier="{coordonnees}">{icones.svg("copy")}Copier</button>'
            f'<a class="n-btn n-btn--discret l-coord__appli" href="geo:{lieu["lat"]:.5f},{lieu["lon"]:.5f}">{icones.svg("map-pinned")}Ouvrir dans l’appli</a>'
            f'<span class="l-coord__note">{e(geometrie.note_position(lieu))}</span></p>')


def bloc_titre(fiche, zone, rang=None, avis=""):
    """Mouillage (D031, maquette du fondateur) : genre, nom et zone en tête de la colonne de gauche, avant le texte.
    Un top de sa zone de référence (D045) porte le badge « Top mouillage », qui mène au classement.
    `avis` : l'avertissement des avis officiels aux voyageurs (D064), sous le nom, avant les photos."""
    top = maj_fiches.hors(f'<p class="l-titre__rang"><a class="n-badge n-badge--top" href="{rang["url"]}">{icones.svg("star")}'
                          f'Top {"port" if rang.get("genre") == "port" else "mouillage"} · n° {rang["rang"]} · {e(rang["zone_nom"])}</a></p>' if rang and rang["top"] else "")
    # Le genre est dans le h1 (« Mouillage Crocus Bay », ce que l'on cherche) ; le nom en <bdi> : une traduction par genre
    return (f'<header class="l-titre"><h1 class="l-titre__h1" id="t-titre"><small class="t-etiquette l-bref__sur">{e(fiche["etiquette"])}</small> '
            f'<span class="t-h1"><bdi>{e(fiche["nom"])}</bdi></span></h1><p class="l-bref__zone">{e(zone)}</p>{top}{avis}</header>')


def bloc_en_bref(fiche, lieu, badges, bandeau, relatif, contacts=(), services=""):
    """La carte « En bref » (D022) : titre, zone, pastilles, intro, le mouillage en pictos ou les services du port,
    qui appeler, le reste, la position, puis enregistrer, partager, itinéraire.
    Mouillage (D031, D037), port depuis le 25/11 : le titre passe à gauche (bloc_titre), la position avec la carte ; la carte
    s'ouvre sur enregistrer et partager (et itinéraire pour un port)."""
    appels = f"<dl>{bloc_contacts(contacts)}</dl>" if contacts else ""
    lignes = "".join(f"<div><dt>{e(c)}</dt><dd>{maj_fiches.hors(e(v)) if c == 'Escale la plus proche' else e(v)}</dd></div>" for c, v in fiche["en_bref"])
    itineraire = f"/fr/itineraires/nouveau/?arrivee={quote(relatif, safe='')}"
    actions = (f'<div class="n-rang l-bref__actions"><a class="n-btn n-btn--secondaire" href="/fr/compte/connexion/" '
               f'data-enregistrer="{e(lieu["ext_key"])}" data-lieu-id="{lieux_ids.identifiant(lieu["ext_key"])}">{icones.svg("bookmark")}Enregistrer</a>'
               f'<button class="n-btn n-btn--secondaire" type="button" data-partager>{icones.svg("share-2")}Partager</button>'
               + ("" if lieu["type"] == "mouillage" else
                  f'<a class="n-btn n-btn--secondaire" href="{itineraire}">{icones.svg("route")}Itinéraire</a>') + "</div>")
    reste = f'{bandeau}{services}{appels}' + (f"<dl>{lignes}</dl>" if lignes else "")
    port = " l-bref--port" if lieu["type"] != "mouillage" else ""
    return (f'<section class="l-bref l-bref--mouillage{port}" id="bref" aria-labelledby="t-bref"><h2 class="u-masque" id="t-bref">En bref</h2>'
            f'{actions}' + (f'<div class="n-rang">{badges}</div>' if badges else "") + f"{reste}</section>")


def bloc_avis(boutons=True, avis=()):
    """Avis et photos des marins : une invitation tant qu'il n'y en a pas (D005). Mouillage (D037) : sans boutons,
    l'avis se donne depuis le Portolea score (bloc_score) et la photo sous le titre (bloc_media).
    `avis` (D042) : les avis publiés du dernier export ; le compte et la moyenne sont dans la page, la liste se charge en direct
    (avis.js), même quand l'export n'en connaît pas encore."""
    boutons = (f'<div class="n-rang"><a class="n-btn n-btn--secondaire" href="/fr/compte/connexion/">{icones.svg("pen-line")}'
               f'{"Donner le premier avis" if not avis else "Donner mon avis"}</a><a class="n-btn n-btn--secondaire" href="/fr/compte/connexion/">{icones.svg("camera")}'
               f'Ajouter une photo</a></div>' if boutons else "")
    n, moyenne, _ = evaluation.resume_avis(avis)
    if n:
        chapeau = (f'<p class="l-avis l-avis--resume" data-avis-resume>{icones.svg("message-circle")}<span><strong>{n} avis</strong> de marins, '
                   f'note moyenne {_dec(moyenne)} sur 5 {etoiles(moyenne * 2)}</span></p>')
    else:
        chapeau = (f'<p class="l-avis" data-avis-resume>{icones.svg("message-circle")}<span>Aucun avis ni photo pour l’instant. Vous avez mouillé ici&nbsp;? '
                   f'Donnez la date de votre passage, le vent et la tenue de l’ancre&nbsp;; votre photo aidera les prochains équipages '
                   f'à reconnaître la baie.</span></p>')
    return (f'<section class="l-section" id="avis" aria-labelledby="t-avis"><h2 class="t-h2" id="t-avis">Avis et photos des marins</h2>'
            f'{chapeau}<div data-avis-liste></div>{boutons}</section>')


def bloc_corrections():
    """Signaler une information erronée (formulaire d'avis.js, table signalements ; sans script : la page Contact), et
    l'avertissement de navigation (CLAUDE.md §8)."""
    return (f'<section class="l-section" aria-label="Corrections et avertissement"><p class="l-corriger">Une information a changé&nbsp;? '
            f'<a href="/fr/contact/" data-signaler="lieu">Signaler une information erronée</a></p>'
            f'<div class="n-alerte">{icones.svg("info")}<div><div class="n-alerte__titre">Informations indicatives</div>Les profondeurs, '
            f'les tarifs et les services changent&nbsp;: faites-les confirmer sur place. Consultez les cartes marines et les bulletins '
            f'officiels avant de naviguer. <a href="/fr/avertissement/">Lire l’avertissement de navigation</a></div></div>'
            f'{maj_fiches.MARQUE}</section>')  # date de mise à jour de la fiche (D076), remplie par build.py


def colonne_principale(sections, ordre):
    """Les sections présentes dans l'ordre du type ; celles d'après « | » groupées (.l-fin) pour passer après les vidéos sur téléphone."""
    avant, apres = ordre[:ordre.index("|")], ordre[ordre.index("|") + 1:]
    fin = "".join(sections[k] for k in apres if sections[k])
    return "".join(sections[k] for k in avant if sections[k]) + (f'<div class="l-fin">{fin}</div>' if fin else "")


def bloc_embarquer(lieu):
    """D120 lot 8 (maquette G1) : « Embarquer ici », le panneau de la capitainerie en ligne. Texte identique sur toutes les
    fiches (une seule traduction) ; la clé et le nom vont en attributs, lieu.js ajoute les annonces ouvertes au départ."""
    if lieu.get("type") not in ("mouillage", "port_marina"):
        return ""
    return (f'<section class="l-section l-embarquer" aria-labelledby="t-embarquer" data-embarquer="{e(lieu["ext_key"])}" '
            f'data-embarquer-nom="{e(donnees.nom_court(lieu["nom"]))}">'
            f'<h2 class="t-etiquette" id="t-embarquer">{icones.svg("users")} Embarquer ici</h2>'
            '<ol class="l-embarquer__liste" data-embarquer-liste hidden></ol>'
            '<p>Un bateau qui part d’ici cherche peut-être des équipiers&nbsp;; ou publiez vos dates et vos places libres.</p>'
            '<p class="k-actions"><a class="n-btn n-btn--secondaire" href="/fr/equipiers/" data-embarquer-chercher>Chercher un bateau ou des équipiers</a>'
            '<a class="n-btn n-btn--discret" href="/fr/equipiers/publier/">Publier une annonce</a></p></section>')


def bloc_meteo(relatif, apercu, abri=(), houle_de=()):
    """Météo marine (etl/meteo.py) : meteo.js lit la prévision et remplit la section, cachée sans elle, et croise
    le vent prévu avec les secteurs abrités (`abri`) et la houle prévue avec les secteurs rouleurs (`houle_de`).
    L'aperçu, qui s'ouvre sans serveur, l'intègre telle qu'elle était à la construction."""
    secteurs = (f' data-abri="{";".join(abri)}"' if abri else "") + (f' data-houle-de="{";".join(houle_de)}"' if houle_de else "")
    fichier = relatif.strip("/").split("/", 1)[1] + ".json"
    if apercu:
        if not (METEO / fichier).exists():
            return ""
        source = f'<script type="application/json" data-meteo-donnees>{(METEO / fichier).read_text(encoding="utf-8")}</script>'
    else:
        source = ""
    # Un cartouche sous « En bref » : les conditions du moment, les sept jours repliés (D018).
    return (f'<section class="l-meteo" id="meteo" aria-labelledby="t-meteo"{secteurs} data-meteo="{e(METEO_URL)}/{e(fichier)}" hidden>'
            '<h2 class="t-etiquette" id="t-meteo">Météo marine <span data-meteo-heure></span></h2>'
            '<div data-meteo-retard></div><div class="n-rang" data-meteo-abri hidden></div><dl class="l-meteo__maintenant" data-meteo-maintenant></dl>'
            '<p class="l-meteo__note">Au large, indicative&nbsp;: pas un bulletin officiel.</p>'
            '<details class="l-meteo__plus"><summary>Prévision sur 7 jours</summary>'
            '<p class="l-section__chapo" data-meteo-chapo></p><div class="l-meteo__jours" data-meteo-jours></div>'
            f'<div class="n-alerte n-alerte--attention">{icones.svg("triangle-alert")}<div>'
            '<div class="n-alerte__titre">Prévision indicative, au large</div>Modèles mondiaux de la NOAA, calculés par mailles '
            'd’environ 50&nbsp;km&nbsp;: le vent et la mer au mouillage peuvent être très différents, surtout sous le vent '
            'des îles. Ce n’est pas un bulletin officiel&nbsp;: consultez les bulletins météo marine avant de partir.</div></div>'
            '</details>'
            f'{source}</section>')


@functools.lru_cache(maxsize=None)
def constantes_marees():
    return json.loads(MAREES.read_text(encoding="utf-8")) if MAREES.exists() else {}


def bloc_marees(ext_key, *attributs):
    """Marées (D118) : maree.js calcule pleines et basses mers dans le navigateur avec les constantes du lieu. Seulement là
    où la marée compte : grand marnage calculé, ou « marée : oui » dans les faits de la fiche."""
    m = constantes_marees().get(ext_key)
    if not m or not (m["marnage"] >= MARNAGE_MIN or any((a or {}).get("maree") == "oui" for a in attributs)):
        return ""
    donnees_ = {k: m[k] for k in ("c", "z0", "fuseau")}
    for a in attributs:  # D118 : seuil ou écluse, fenêtre d'accès autour de chaque pleine mer
        if (a or {}).get("acces_maree") in ("seuil", "ecluse") and attributs_mouillage.fenetre_acces(a):
            donnees_["acces"] = attributs_mouillage.fenetre_acces(a)
    donnees_ = json.dumps(donnees_, separators=(",", ":"))
    au_large = f" Calcul au large, à {m['km']}&nbsp;km." if m["km"] >= 3 else ""
    return ('<section class="l-meteo l-maree" id="marees" aria-labelledby="t-marees" data-maree hidden>'
            '<h2 class="t-etiquette" id="t-marees">Marées</h2>'
            '<p class="l-maree__maintenant" data-maree-maintenant></p><div class="l-maree__jours" data-maree-jours></div>'
            f'<p class="l-meteo__note">Heures locales. Hauteurs au-dessus du plus bas niveau prévu (≈ zéro des cartes).{au_large}</p>'
            f'<div class="n-alerte n-alerte--attention">{icones.svg("triangle-alert")}<div>'
            '<div class="n-alerte__titre">Marées calculées, indicatives</div>Modèle mondial EOT20, mailles d’environ 14&nbsp;km&nbsp;: '
            'l’heure peut varier de quelques dizaines de minutes et la hauteur de plusieurs décimètres au fond d’une baie, '
            'et le vent ou la pression changent le niveau réel. Consultez l’annuaire des marées officiel avant de passer un seuil '
            'ou de mouiller sur un fond qui découvre.</div></div>'
            f'<script type="application/json" data-maree-donnees>{donnees_}</script></section>')


def bloc_pub(nom, apercu):
    """Emplacement publicitaire : place réservée, mention visible, rien sur le site public sans régie."""
    if not (apercu or PUB_ACTIVE):
        return ""
    largeur, hauteur = EMPLACEMENTS[nom]
    texte = f"Emplacement publicitaire · {largeur} × {hauteur}" if apercu else ""
    return (f'<aside class="s-pub s-pub--{nom}{" s-pub--apercu" if apercu else ""}" aria-label="Publicité" data-pub="{nom}">'
            f'<p class="s-pub__mention">Publicité</p>'
            f'<div class="s-pub__cadre" style="--pub-l: {largeur}px; --pub-h: {hauteur}px">{texte}</div></aside>')


# ---------- Page ----------

def charger_fiche(nom, fiche=None):
    """La fiche rédigée (site/contenu/lieux/<nom>.json) ou automatique (`fiche`, de fiche_auto), typographie appliquée."""
    return typo(fiche or json.loads((CONTENU / "lieux" / f"{nom}.json").read_text(encoding="utf-8")))


def attributs_du_lieu(lieu, fiche):
    """Les attributs d'un mouillage (None pour un port) : guide de la fiche ou passage des guides, critères rédigés."""
    if lieu["type"] != "mouillage":
        return None
    attributs = attributs_mouillage.attributs(lieu["ext_key"], fiche.get("guide_source") or fiche.get("guide") or fiche_auto.passages().get(lieu["ext_key"]),
                                              redige=fiche.get("criteres"))
    # un repère « ponton d'annexe » (D026) donne le débarquement (D029)
    attributs["_ponton"] = any(r.get("genre") == "ponton" for r in lieu.get("reperes") or [])
    return attributs


def attributs_du_port(lieu, fiche, nom):
    """Les attributs d'un port au référentiel port (D052 ; None pour un mouillage) : guides, OSM, tables, fondateur."""
    if lieu["type"] != "port_marina":
        return None
    return attributs_port.attributs(lieu["ext_key"], fiche.get("guide_source") or fiche_auto.passages().get(lieu["ext_key"]), lieu, nom,
                                    nom=donnees.nom_court(lieu["nom"]))


def score_du_lieu(d, nom, fiche=None):
    """(clé du lieu, Portolea score ou None) d'une fiche avant sa construction : le classement (D045) les veut tous d'abord ;
    un port est noté sur sa grille (D052), le score dit son genre."""
    fiche = charger_fiche(nom, fiche)
    lieu = d["lieux_par_cle"][fiche["lieu"]]
    attributs = attributs_du_lieu(lieu, fiche)
    if attributs is not None:
        reperes.enregistrer(lieu, attributs)  # le repère de carte (D112) se décide ici, avant toute page
        return lieu["ext_key"], evaluation.evaluer(attributs)
    a_port = attributs_du_port(lieu, fiche, nom)
    reperes.enregistrer(lieu, attributs_port=a_port)
    return lieu["ext_key"], (evaluation.evaluer(a_port, genre="port") if a_port is not None else None)


def construire(d, nom, fiche=None, apercu=True, classement_=None):
    """La page d'une fiche : rédigée (site/contenu/lieux/<nom>.json) ou automatique (`fiche`, de fiche_auto).

    `apercu` : produire aussi la version autonome de la page, qui intègre fond de carte et photos.
    `classement_` : classement.calculer(...) de tous les mouillages publiés (D045) ; sans lui, ni rang ni note des voisins.
    """
    fiche = charger_fiche(nom, fiche)
    classement_ = classement_ or classement.VIDE
    affiliation, modele = _affiliation(), _modele()
    lieu = d["lieux_par_cle"][fiche["lieu"]]
    zone = d["par_cle"][lieu["zone_key"]]
    pays = donnees.imp.PAYS[zone["pays"]]
    relatif = d["chemins_lieux"][lieu["ext_key"]]
    url = f"{SITE_URL}{relatif}"
    zone_nom = f'{zone["nom"]}, {pays}' if zone["niveau"] != "pays" and zone["nom"] != pays else pays
    proches = voisins(d, lieu)
    bureau, formulaires = formulaires_fiche(d, lieu, zone["pays"])
    vue, pointes = carte(d, lieu, fiche, proches)
    choisies = offres(d, lieu, affiliation)
    dims = index_photos()
    photos = [p for p in fiche.get("photos", []) if p["id"] in dims]  # une photo pas encore préparée attend etl/photos.py
    points = points_carte(d, lieu, fiche, nom, proches, classement_["notes"])
    port = lieu["type"] == "port_marina"
    plan = plan_port(objets_plan(nom))
    if not port:  # mouillage : balisage et chenal seulement, dessinés s'il y a au moins une marque
        plan["features"] = [f for f in plan["features"] if f["properties"]["k"] in ("marque", "chenal")]
        plan = plan if any(f["properties"]["k"] == "marque" for f in plan["features"]) else None
    regl = reglementation(lieu)
    regl = regl if regl["features"] else None
    services = services_port.services(lieu["ext_key"], fiche.get("guide"), nom) if port else []
    courses = courses_ports().get(lieu["ext_key"], [])  # D062 : courses livrées à bord et drives, mouillages compris (fondateur, 26/11)
    documents = documents_ports().get(lieu["ext_key"], []) if port else []
    reservation = reservations_ports().get(lieu["ext_key"], "") if port else ""  # D061
    meme_ligne = set((fiche.get("guide_source") or {}).get("partage", {}).get("cles", ()))  # D138 : les escales de la même ligne du guide
    partage = port and sum(x["type"] == "port_marina" and x["ext_key"] in meme_ligne
                           for x in d["lieux"]) > 1  # une ligne du guide pour plusieurs ports : ses chiffres sont à l'un d'eux
    chiffres, entree_guide = services_port.chiffres(fiche.get("guide_source"), donnees.nom_court(lieu["nom"]), partage) if port else ([], False)
    attributs = attributs_du_lieu(lieu, fiche)
    a_port = attributs_du_port(lieu, fiche, nom)  # D052 : référentiel port (None pour un mouillage)
    rang = (classement_.get("ports") or classement.VIDE["ports"])["rangs"].get(lieu["ext_key"]) if port else classement_["rangs"].get(lieu["ext_key"])
    abrites, exposes = abri_secteurs(fiche, attributs)
    description = (fiche.get("description_auto") and description_faits(fiche, zone, attributs, a_port, abrites, exposes)) or fiche["description"]
    rubriques = rubriques_mouillage(attributs, abrites, exposes) if attributs is not None else []
    # Critères encore vides sur la fiche : le panneau d'avis les demande en premier (D042)
    manquants = ([c["cle"] for c in evaluation.evaluer(attributs)["criteres"] if c["valeur"] is None] if attributs is not None
                 else [c["cle"] for c in evaluation.evaluer(a_port, genre="port")["criteres"] if c["valeur"] is None] if a_port is not None else [])
    faits_web = attributs_mouillage.web_rubriques().get(lieu["ext_key"], {}) if attributs is not None else {}
    questions = faq_mouillage(fiche, lieu, abrites, exposes, proches, zone_nom, rubriques) if attributs is not None else fiche["faq"]
    agenda = agenda_du_lieu(lieu["ext_key"])
    etof = etoffee(fiche, lieu, zone["nom"])  # D131
    histoire = bloc_histoire(etof, zone_qui_a(d, lieu, "histoire"))

    icones.ensure_files(icones_du_modele(modele) | {"shield", "navigation", "triangle-alert", "chevron-down", "radio",
                        "phone", "message-circle", "play", "chevron-right", "info", "copy", "bookmark", "share-2", "route",
                        "pen-line", "camera", "map-pinned"}
                        | {ic for s in fiche["services"] for ic, *_ in s["faits"] + s["contacts"]}
                        | {ic for ic, _ in fiche["a_terre"]} | {x["icone"] for x in fiche["a_voir"]} | {ic for _, ic in ICONES_WEB}
                        | {o["icone"] for o in choisies} | {p for _, p in MARQUEUR.values() if p}
                        | {p["icone"] for p in points if p["icone"]} | {c[1] for c in CATEGORIES.values()}
                        | {s[2] for s in services} | ({"map"} if port else set()) | {GENRES_DOCUMENTS[d["genre"]][1] for d in documents}
                        | ({"calendar-check"} if reservation else set()))

    etapes, vus = [("Portolea", f"/{donnees.LANGUE}/")], set()
    for z in ancetres(d, lieu["zone_key"]):
        chemin = d["chemins"][z["ext_key"]]
        if chemin not in vus:
            vus.add(chemin)
            etapes.append((donnees.nom_zone(z), chemin))
    etapes.append((fiche["nom"], None))

    entree = entree_guide or any("Port d’entrée" in r["titre"] for r in fiche["regles"]) or (a_port or {}).get("clearance") == "oui"
    badges = '<span class="n-badge n-badge--reglement">' + icones.svg("stamp") + "Port d’entrée</span>" if entree else ""
    # Pour l'index de recherche (donnees.index_recherche) : note, usages adaptés et services, « snorkeling martinique », « gazole ».
    score = evaluation.evaluer(attributs) if attributs is not None else evaluation.evaluer(a_port, genre="port") if a_port is not None else None
    recherche = {"g": [u["cle"] for u in (score or {}).get("usages", []) if u["note"] is not None and u["note"] >= evaluation.SEUIL_ADAPTE]
                 + [cle for cle, _, _, valeur, _ in services if valeur == "oui"]}
    if entree or (attributs or {}).get("clearance") == "oui" or any(
            p["c"] == "formalites" and re.search(r"douane|customs|immigration|clearance", p["nom"], re.I) for p in points):
        recherche["g"].append("entree")  # clearance possible sur place
    if score and score["note"] is not None:
        recherche["q"] = score["note"]
    recherche["k"] = lieu["ext_key"]  # lieux sauvegardés : l'espace membre retrouve la fiche par sa clé (compte.js)
    if photos:
        recherche["p"] = photos[0]["id"]  # et sa première photo (vignette 480)
    if rang and rang["top"]:
        recherche["tp"] = rang["rang"]  # badge « Top mouillage » dans la ligne de résultat (D045)
    if agenda:
        recherche["ev"] = sorted({m for ev in agenda for m in ev["mois"]})
    icones.ensure_files({"stamp", "circle-check", "clock", "external-link", "ship-wheel", "chevron-down"} | {icone_web(v) for faits in faits_web.values() for v, _ in faits})
    if attributs is not None:
        icones.ensure_files({p[1] for p in attributs_mouillage.pictos(attributs)} | {p[1] for p in attributs_mouillage.pastilles(attributs)})
        badges += "".join(f'<span class="n-badge n-badge--{classe}">{icones.svg(icone)}{texte}</span>'
                          for classe, icone, texte in attributs_mouillage.pastilles(attributs))
    if a_port is not None:
        icones.ensure_files({p[1] for p in attributs_port.pictos(a_port)} | {p[1] for p in attributs_port.pastilles(a_port)})
        badges += "".join(f'<span class="n-badge n-badge--{classe}">{icones.svg(icone)}{texte}</span>'
                          for classe, icone, texte in attributs_port.pastilles(a_port))

    # Colonne de droite d'un mouillage : pictos, rose d'abri, puis réglementation, accès, plage et annexe (relecture du 23/11).
    bandeau_bref = ""
    if attributs is not None:
        bandeau_bref = bloc_score(attributs, rang) + bloc_pictos(attributs) + bloc_abri(fiche, abrites, exposes) + bloc_rubriques_bref(fiche, rubriques, (bureau or True) if formulaires else False)
    elif a_port is not None:  # port (D052) : score et pictos du référentiel port ; les chiffres du guide sont dans les pictos
        bandeau_bref = bloc_score(a_port, rang, "port") + bloc_pictos(a_port, "port") + (bloc_abri(fiche, abrites, exposes) if fiche.get("abri") else "")
        if formulaires:  # D099 : la ligne Douane du port renvoie au module « Faire sa clearance ici »
            bandeau_bref += f'<dl class="n-attributs l-bref__rubriques">{ligne_douane(bureau)}</dl>'
    elif fiche.get("abri"):
        bandeau_bref = bloc_abri(fiche, abrites, exposes)

    def rendre(apercu):
        figure = bloc_carte(fiche, lieu, points, vue, pointes, apercu, plan, regl, ais=relatif.strip("/").split("/", 1)[1] + ".json")
        # D029 : un seul texte, à gauche ; sans guide ni description, le résumé y passe (port compris depuis le 25/11)
        guide = bloc_guide(fiche, zone["nom"], lieu.get("description") or (etof or {}).get("texte") or ("" if fiche.get("guide") else fiche["resume"]), entier=True)
        if guide["mouillage"] and not (lieu.get("description") or etof) and (fiche.get("guide") or {}).get("partage", {}).get("propre") is False:
            guide["mouillage"] = f'<h3 class="t-h3">Le secteur</h3>{guide["mouillage"]}'  # D138 : un texte de secteur, pas la description de l'escale
        a_voir = bloc_a_voir(d, lieu, fiche, dims, apercu)
        voisins_ = bloc_voisins(d, lieu, proches, classement_["notes"])
        aucun = "" if voisins_ else f"<p>Aucun autre mouillage ou port répertorié à moins de {RAYON} milles.</p>"
        genre = "mouillage" if lieu["type"] == "mouillage" else "port"
        nom_mouillage = "Le mouillage" if genre == "mouillage" else "La marina" if fiche["etiquette"] == "Marina" else "Le port"
        du_lieu = f' · <bdi>{e(fiche["nom"])}</bdi>'  # D084 : un passage repris seul (moteur, IA) garde le nom du lieu
        s = {
            "acces": section("acces", f"Accès, clearance et formalités{du_lieu}", bloc_clearance(bureau, formulaires) + bloc_regles(fiche) + guide["secteur"] + bloc_documents(documents)),
            # D037 : ni titre visible ni chapeau au-dessus de la carte
            "carte": section("carte", "Carte", bloc_coord(lieu) + figure).replace(
                '<h2 class="t-h2" id="t-carte">', '<h2 class="t-h2 u-masque" id="t-carte">'),
            "mouillage": section("mouillage", f"{nom_mouillage}{du_lieu}", (bloc_faits_port(a_port, reservation) if a_port is not None or reservation else "")
                                 + bloc_attributs_propres(fiche) + guide["mouillage"]
                                 or (vide("Le texte du mouillage reste à écrire.") if attributs is not None else "")),
            "services": section("services", f"Services{du_lieu}", (bloc_autour(attributs, True) if attributs is not None else bloc_autour_port(a_port, True) if a_port is not None else "")
                                + (f'<div class="l-operateurs">{bloc_services(fiche)}</div>' if fiche["services"] else "")
                                + bloc_web(faits_web.get("services")) + guide["services"]
                                or (vide("Aucun service nautique relevé : eau, carburant ou technique restent à trouver ailleurs.") if attributs is not None or a_port is not None else "")),
            "terre": section("terre", f"À terre{du_lieu}", (bloc_autour(attributs, False) if attributs is not None else bloc_autour_port(a_port, False) if a_port is not None else "")
                             + (f'<ul class="l-liste">{bloc_a_terre(fiche)}</ul>' if fiche["a_terre"] else "")
                             + bloc_web(faits_web.get("terre")) + guide["terre"]
                             + bloc_courses(courses)
                             or (vide("Commerces, restaurants et transports à terre restent à décrire.") if attributs is not None or a_port is not None else "")),
            "voir": section("voir", f"Histoire, à voir, à faire{du_lieu}",
                            (bloc_activites_mouillage(fiche, attributs) if attributs is not None else bloc_activites(fiche.get("activites")))
                            + ((a_voir and f'<ul class="l-voir">{a_voir}</ul>') + bloc_web(faits_web.get("voir")) + histoire
                               or (vide("Histoire, culture et lieux à voir autour de la baie restent à décrire.") if attributs is not None else "")),
                            "Histoire, culture et activités autour de la baie. Distances à vol d’oiseau." if a_voir else ""),
            "agenda": section("agenda", "Quand venir : régates, fêtes et festivals", bloc_agenda(lieu, agenda) or bloc_sans_agenda(zone_qui_a(d, lieu, "evenements")),
                              "Ce qui se passe à terre ou sur l’eau autour de ce lieu, pour choisir la saison de l’escale." if agenda else ""),
            "affiliation": bloc_affiliation(choisies, zone["nom"], affiliation["mention"]),
            "proximite": section("proximite", "Mouillages et ports à proximité",
                                 maj_fiches.hors(f'<ul class="l-voisins">{voisins_}</ul>' if voisins_ else aucun) + bloc_renvois(d, lieu)),
            "avis": bloc_avis(genre != "mouillage", evaluation.avis_du_lieu(lieu["ext_key"])),
            "questions": section("questions", f"Questions fréquentes{du_lieu}", f'<div class="s-faq">{bloc_faq(questions)}</div>'),
            "corrections": bloc_corrections() + panneau_avis.html(fiche["nom"], lieu["ext_key"], genre, manquants),
            "pub1": bloc_pub("contenu-1", apercu), "pub2": bloc_pub("contenu-2", apercu),
        }
        # Vidéos de la fiche, puis celles validées dans l'admin (les fiches rédigées ne les reçoivent pas autrement)
        videos = fiche.get("videos", [])
        videos = videos + [v for v in fiche_auto.videos_validees().get(lieu["ext_key"], []) if v["id"] not in {x["id"] for x in videos}]
        videos = bloc_videos(videos, apercu)
        meteo = bloc_meteo(relatif, apercu, abrites, exposes)
        meteo += bloc_marees(lieu["ext_key"], attributs, a_port)
        media = bloc_media(fiche["nom"], photos, dims, apercu, videos)
        return remplir(modele, {
            "fil": bloc_fil(etapes),
            "en_bref": bloc_en_bref(fiche, lieu, badges, bandeau_bref, relatif,
                                    contacts_guide.contacts(fiche.get("guide_source") or fiche.get("guide"))),  # D052 : les services sont dans les pictos
            "visuel": bloc_galerie(fiche["nom"], photos, dims, apercu) if photos and not media else "",
            "s_videos": "" if media else videos, "s_meteo": meteo + bloc_embarquer(lieu), "pub_colonne": bloc_pub("colonne", apercu),
            "media_lieu": media,
            # D031, étendu aux ports le 25/11 : ni onglets ni rappel ; le titre ouvre la colonne de gauche, le texte suit sans intertitre visible
            "titre_lieu": bloc_titre(fiche, zone_nom, rang, maj_fiches.hors(avis_officiels.encadre(lieu["zone_key"]))),  # daté par ses sources, pas par la fiche
            "sections": colonne_principale(s, ORDRE[genre]).replace('<h2 class="t-h2" id="t-mouillage">', '<h2 class="t-h2 u-masque" id="t-mouillage">'),
        })

    contenu = rendre(False)
    faq = questions_reponses(contenu)
    graphe = noeuds_site() + [
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": i, "name": n, "item": f"{SITE_URL}{u or relatif}"}
            for i, (n, u) in enumerate(etapes, 1)]},
        {"@type": "Place", "@id": f"{url}#lieu", "name": fiche["nom"], "url": url, "description": fiche["resume"],
         "geo": {"@type": "GeoCoordinates", "latitude": round(lieu["lat"], 5), "longitude": round(lieu["lon"], 5)},
         "containedInPlace": {"@type": "Place", "name": zone["nom"], "containedInPlace": {"@type": "Country", "name": pays}},
         **({"image": [f'{SITE_URL}/assets/photos/{p["id"]}-960.webp' for p in photos]} if photos else {})},
        {"@type": "FAQPage", "@id": url, "url": url, "name": fiche["titre_page"], "description": description,
         "inLanguage": donnees.LANGUE, "isPartOf": {"@id": f"{SITE_URL}/#site"}, "dateModified": fiche["verifie_le"],
         "about": {"@id": f"{url}#lieu"},
         "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": r}} for q, r in faq]},
    ] + evenements_json_ld(agenda, url, lieu)
    return {
        "nom": nom, "chemin": relatif.strip("/") + "/index.html", "url": url, "relatif": relatif,
        "titre": fiche["titre_page"], "titre_apercu": f"Fiche {fiche['nom']}", "description": description,
        "json_ld": json_ld(graphe), "contenu": contenu + bloc_invite(), "contenu_apercu": rendre(True) + bloc_invite() if apercu else None,
        "symboles": "", "scripts": ["site.js", "carte.js", "lieu.js", "meteo.js", "maree.js", "frequentation.js", "avis.js"], "index": False,
        "meta_image": f'<meta property="og:image" content="{SITE_URL}/assets/photos/{photos[0]["id"]}-960.webp">' if photos else "",
        "recherche": {k: v for k, v in recherche.items() if v},
    }
