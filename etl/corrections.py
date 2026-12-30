"""Corrections du fondateur saisies dans l'admin locale (admin/serveur.py, D015) : data/admin/corrections.json, versionné.

Elles s'appliquent par-dessus les sources dans import_points_gps.load() : le site et le futur import en base les reprennent.
Pour un lieu ou une zone des sources, seuls les champs qui en diffèrent sont gardés ; un lieu créé dans l'admin y figure
en entier (« nouveau »). Renommer un lieu ou une zone ne change pas l'adresse de sa page : `nom_url` garde le nom d'origine.
Description et activités n'existent que par l'admin : une description vide laisse le texte tiré des guides.
"""
import hashlib
import json
import re
import unicodedata
import uuid
from datetime import date
from pathlib import Path

import import_points_gps as imp

FICHIER = Path(__file__).resolve().parent.parent / "data/admin/corrections.json"
CHAMPS_LIEU = ("nom", "type", "sous_type", "zone_key", "lat", "lon", "coord_status", "note", "statut_publication",
               "description", "activites", "nature_repere", "zone", "reperes", "autres_noms", "verifiee_le")
# D026 : le point d'un lieu est soit dans le mouillage, soit un repère à proximité (bourg, quai, pointe, îlet) ; la zone de
# mouillage, facultative, est un polygone [[lon, lat], …] tracé par le fondateur.
NATURES = ("mouillage", "repere")
MIN_SOMMETS = 3
# Repères posés par le fondateur (Google Earth, admin) : autant que voulu par lieu, chacun nommé ; genre -> (libellé, icône),
# lu dans le nom quand il n'est pas donné (« Ponton des Anses d'Arlet » -> ponton).
GENRES_REPERE = {
    "ponton": ("Ponton d’annexe", "footprints"), "bouee": ("Bouée", "circle-dot"), "epave": ("Épave", "ship"),
    "plongee": ("Plongée", "waves"), "snorkeling": ("Snorkeling", "turtle"), "plage": ("Plage", "tree-palm"),
    "carburant": ("Carburant", "fuel"), "repere": ("Repère", "map-pin"),
}
MOTS_GENRE = [("ponton", r"ponton|dinghy|debarcad|wharf"), ("bouee", r"bouee|corps.mort|mooring|coffre"), ("epave", r"epave|wreck"),
              ("plongee", r"plongee|\bdive|diving"), ("snorkeling", r"snorkel|palme"), ("plage", r"plage|beach"),
              ("carburant", r"carburant|fuel|gazole|gasoil|essence|station")]
CHAMPS_ZONE = ("nom", "parent", "texte", "activites")
# Activités cochées dans l'admin : clé -> (libellé, icône Lucide de design-system/icons), dans l'ordre d'affichage.
ACTIVITES = {
    "plongee": ("Plongée", "waves"), "snorkeling": ("Snorkeling", "turtle"), "plage": ("Plage", "tree-palm"),
    "randonnee": ("Randonnée", "footprints"), "glisse": ("Kitesurf, planche", "wind"), "peche": ("Pêche", "fish"),
    "observation": ("Nature : oiseaux, tortues, mangrove", "binoculars"), "visite": ("Culture et patrimoine", "landmark"),
    "gastronomie": ("Marchés et gastronomie", "utensils"),
    "restaurant": ("Restaurant", "utensils"), "avitaillement": ("Avitaillement", "shopping-basket"),
    "excursion": ("Excursions, sorties en mer", "ship"),
}
COORD = ("ok", "approx", "nc")
PUBLICATION = ("publie", "brouillon", "archive")
RANG = {"pays": 0, "region": 1, "archipel": 2, "ile": 3}
MAX_NOM, MAX_NOTE, MAX_TEXTE = 150, 1000, 1500


def lire(chemin=None):
    """Lieux et zones corrigés, plus les tracés importés (Google Earth) qui attendent leur lieu : « a_rattacher » (liste),
    « rattachements » (empreinte -> clé, pour qu'un tracé rattaché le reste quand le fichier est réimporté) et
    « traces_ignorees » (empreintes écartées par le fondateur)."""
    chemin = chemin or FICHIER
    corr = json.loads(chemin.read_text(encoding="utf-8")) if chemin.exists() else {}
    return {"lieux": corr.get("lieux", {}), "zones": corr.get("zones", {}), "a_rattacher": corr.get("a_rattacher", []),
            "rattachements": corr.get("rattachements", {}), "traces_ignorees": corr.get("traces_ignorees", [])}


def ecrire(corr, chemin=None):
    chemin = chemin or FICHIER
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(json.dumps(corr, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def _empreinte(*parties):
    return hashlib.sha256("\x1f".join(parties).encode("utf-8")).hexdigest()


def appliquer(zones, lieux, corr):
    """(zones, lieux) corrigés, en copies. Chaque lieu porte `statut_publication` (« publie » par défaut)."""
    zones = [{**z, "nom_url": z["nom"], **{k: v for k, v in corr["zones"].get(z["ext_key"], {}).items() if k in CHAMPS_ZONE}}
             for z in zones]
    res = []
    for lieu in lieux:
        c = corr["lieux"].get(lieu["ext_key"])
        x = {**lieu, "nom_url": lieu["nom"], "statut_publication": "publie"}
        if c:
            x.update({k: v for k, v in c.items() if k in CHAMPS_LIEU})
            x["source_hash"] = _empreinte(lieu["source_hash"], json.dumps(c, sort_keys=True))  # l'import réécrira la ligne
        res.append(x)
    for cle, c in corr["lieux"].items():
        if c.get("nouveau"):
            res.append({"ext_key": cle, **{k: c.get(k) for k in CHAMPS_LIEU}, "nom_url": c["nom"], "source": "Portolea",
                        "source_hash": _empreinte(json.dumps(c, sort_keys=True))})
    return zones, res


def nouvelle_cle():
    return f"portolea/{uuid.uuid4().hex[:8]}"


def _texte(valeur, maximum, libelle):
    t = (valeur or "").strip()
    if len(t) > maximum:
        raise ValueError(f"{libelle} : {maximum} caractères au plus.")
    return t or None


def _coord(valeur, axe):
    try:
        v = float(valeur)
    except (TypeError, ValueError):
        raise ValueError("Latitude et longitude en degrés décimaux, ou statut « sans position ».") from None
    if not imp.bassin.dans_un_bassin(v, axe):  # l'emprise d'un des bassins ; sans bassin, le monde (D101)
        lo, hi = imp.bassin.emprise(imp.B)[axe]
        raise ValueError(f"{'Latitude' if axe == 'lat' else 'Longitude'} {v} hors de la zone couverte ({lo} à {hi}).")
    return round(v, 7)  # précision des sources OSM : relire une position ne la modifie pas


def _point(lon, lat):
    """[lon, lat] dans l'emprise d'un bassin, les deux axes ensemble (_coord les contrôle un par un : 10° E, 50° N a la
    longitude de la Méditerranée et la latitude de l'Atlantique, sans être dans aucun bassin)."""
    lon, lat = _coord(lon, "lon"), _coord(lat, "lat")
    bassins = imp.bassin.tous()
    if bassins and not any(imp.bassin.contient(b, lat, lon) for b in bassins):
        raise ValueError(f"Position {lat}, {lon} hors des bassins couverts.")
    return [lon, lat]


def _anneau(valeur):
    """[[lon, lat], …] d'un polygone : au moins trois sommets, dans la zone couverte."""
    if not isinstance(valeur, list) or any(not isinstance(p, (list, tuple)) or len(p) != 2 for p in valeur):
        raise ValueError("Zone : une liste de sommets [longitude, latitude].")
    sommets = [_point(lon, lat) for lon, lat in valeur]
    if sommets[0] == sommets[-1] and len(sommets) > 1:
        sommets.pop()  # anneau fermé (GeoJSON) : le dernier sommet répète le premier
    if len(sommets) < MIN_SOMMETS:
        raise ValueError(f"Zone : au moins {MIN_SOMMETS} sommets.")
    return sommets


def _zone(valeur):
    """[[[lon, lat], …], …] : les polygones de la zone de mouillage tracée par le fondateur (un mouillage peut en avoir
    plusieurs, de part et d'autre d'un îlet), ou None. Un seul anneau [[lon, lat], …] est accepté et rangé dans une liste."""
    if not valeur:
        return None
    if not isinstance(valeur, list):
        raise ValueError("Zone : une liste de sommets [longitude, latitude].")
    anneaux = valeur if valeur and isinstance(valeur[0], (list, tuple)) and valeur[0] and isinstance(valeur[0][0], (list, tuple)) else [valeur]
    return [_anneau(a) for a in anneaux]


def _ponton(valeur):
    """[lon, lat] du ponton d'annexe (débarquement), ou None."""
    if not valeur:
        return None
    if not isinstance(valeur, (list, tuple)) or len(valeur) != 2:
        raise ValueError("Ponton : un point [longitude, latitude].")
    return _point(valeur[0], valeur[1])


def genre_repere(nom):
    t = "".join(c for c in unicodedata.normalize("NFD", nom or "") if unicodedata.category(c) != "Mn").lower()
    return next((g for g, motif in MOTS_GENRE if re.search(motif, t)), "repere")


def _reperes(valeur):
    """[{nom, genre, lon, lat}] : les repères du fondateur, ou None."""
    if not valeur:
        return None
    if not isinstance(valeur, list) or any(not isinstance(r, dict) for r in valeur):
        raise ValueError("Repères : une liste de {nom, genre, lon, lat}.")
    res = []
    for r in valeur:
        genre = r.get("genre") or genre_repere(r.get("nom"))
        if genre not in GENRES_REPERE:
            raise ValueError(f"Genre de repère inconnu : {genre}.")
        lon, lat = _ponton([r.get("lon"), r.get("lat")])
        res.append({"nom": _texte(r.get("nom"), MAX_NOM, "Nom du repère") or GENRES_REPERE[genre][0], "genre": genre, "lon": lon, "lat": lat})
    return res


def empreinte_trace(genre, coordonnees):
    """Identifiant stable d'un tracé (polygone ou point) : le même dessin réimporté garde son identifiant."""
    forme = _anneau(coordonnees) if genre == "Polygon" else _ponton(coordonnees)
    return _empreinte(genre, json.dumps(forme))[:12]


def _centroide_anneau(anneau):
    """(aire signée, lat, lon) du centre d'un polygone [[lon, lat], …] (formule du lacet) ; aire nulle s'il est dégénéré."""
    aire = cx = cy = 0.0
    for (x1, y1), (x2, y2) in zip(anneau, anneau[1:] + anneau[:1]):
        d = x1 * y2 - x2 * y1
        aire += d
        cx += (x1 + x2) * d
        cy += (y1 + y2) * d
    if abs(aire) < 1e-12:
        return 0.0, sum(p[1] for p in anneau) / len(anneau), sum(p[0] for p in anneau) / len(anneau)
    return aire / 2, cy / (3 * aire), cx / (3 * aire)


def centroide(zone):
    """(lat, lon) du centre de la zone : ses polygones pondérés par leur aire, ou la moyenne des sommets si tout est dégénéré."""
    parts = [_centroide_anneau(a) for a in zone]
    total = sum(abs(a) for a, _, _ in parts)
    if total < 1e-12:
        pts = [p for a in zone for p in a]
        return round(sum(p[1] for p in pts) / len(pts), 7), round(sum(p[0] for p in pts) / len(pts), 7)
    return round(sum(abs(a) * la for a, la, _ in parts) / total, 7), round(sum(abs(a) * lo for a, _, lo in parts) / total, 7)


def _activites(valeur):
    choisies = valeur or []
    if not isinstance(choisies, list) or any(a not in ACTIVITES for a in choisies):
        raise ValueError("Activité inconnue.")
    return [a for a in ACTIVITES if a in choisies] or None  # ordre du catalogue ; aucune = comme les sources


def verifier_lieu(entree, source, zones):
    """Les champs du lieu, contrôlés. `source` : le lieu d'origine, None pour un lieu créé dans l'admin."""
    nom = _texte(entree.get("nom"), MAX_NOM, "Nom")
    if not nom:
        raise ValueError("Le nom est obligatoire.")
    sous_type = entree.get("sous_type") or None
    if source and sous_type == source["sous_type"]:
        type_ = source["type"]  # sous-type inchangé : type d'origine (tiré du guide, nature OSM), même si le libellé en suggère un autre
    elif sous_type in imp.TYPES:
        type_ = imp.TYPES[sous_type]
    else:
        raise ValueError("Type inconnu.")
    if entree.get("zone_key") not in zones:
        raise ValueError("Île ou zone inconnue.")
    coord = entree.get("coord_status")
    if coord not in COORD:
        raise ValueError("Statut de position inconnu.")
    lat, lon = (None, None) if coord == "nc" else (_coord(entree.get("lat"), "lat"), _coord(entree.get("lon"), "lon"))
    if entree.get("statut_publication") not in PUBLICATION:
        raise ValueError("Statut de publication inconnu.")
    nature = entree.get("nature_repere") or None
    if nature not in (None, *NATURES):
        raise ValueError("Nature du repère inconnue : « mouillage » ou « repere ».")
    zone = _zone(entree.get("zone"))
    reperes = _reperes(entree.get("reperes"))
    if reperes is None and entree.get("ponton"):  # ancien champ (un seul point) : un fichier exporté avant le 24/11
        lon, lat = _ponton(entree["ponton"])
        reperes = [{"nom": GENRES_REPERE["ponton"][0], "genre": "ponton", "lon": lon, "lat": lat}]
    if zone and nature != "repere" and type_ == "mouillage":
        lat, lon = centroide(zone)  # le point d'un mouillage délimité est le centre de sa zone (D026) ; un port garde son quai
        coord = "ok"
    verifiee_le = entree.get("verifiee_le") or None  # D142 : le jour où le fondateur a vérifié la fiche contre ses sources
    if verifiee_le is not None:
        try:
            date.fromisoformat(verifiee_le)
        except (TypeError, ValueError):
            raise ValueError("Date de vérification invalide (AAAA-MM-JJ).") from None
    cles = imp.bassin.par_pays().get(entree["zone_key"].split("/")[0], [])
    if cles and lat is not None and not any(imp.bassin.contient(imp.bassin.charger(c), lat, lon) for c in cles):
        # D109, D114 : dans l'emprise d'un des bassins de son pays, pas ailleurs
        raise ValueError(f"Position {lat}, {lon} hors des bassins de ce pays ({', '.join(cles)}).")
    if lat is not None:
        _point(lon, lat)  # un pays sans bassin déclaré : au moins dans un des bassins
    return {"nom": nom, "type": type_, "sous_type": sous_type, "zone_key": entree["zone_key"], "lat": lat, "lon": lon,
            "coord_status": coord, "note": _texte(entree.get("note"), MAX_NOTE, "Note"),
            "statut_publication": entree["statut_publication"],
            "description": _texte(entree.get("description"), MAX_TEXTE, "Description"), "activites": _activites(entree.get("activites")),
            "nature_repere": nature, "zone": zone, "reperes": reperes, "verifiee_le": verifiee_le}


def verifier_zone(entree, zone, zones):
    """Nom, rattachement et texte d'une zone. Un pays ne change ni de nom ni de place, seulement de texte."""
    texte = _texte(entree.get("texte"), MAX_TEXTE, "Texte de présentation")
    activites = _activites(entree.get("activites"))
    if zone["niveau"] == "pays":
        return {"nom": zone["nom"], "parent": None, "texte": texte, "activites": activites}
    nom = _texte(entree.get("nom"), MAX_NOM, "Nom")
    if not nom:
        raise ValueError("Le nom est obligatoire.")
    parent = zones.get(entree.get("parent"))
    if not parent or parent["pays"] != zone["pays"] or RANG[parent["niveau"]] >= RANG[zone["niveau"]]:
        raise ValueError("Rattachement impossible : choisir un pays, une région ou un archipel plus large, du même pays.")
    return {"nom": nom, "parent": parent["ext_key"], "texte": texte, "activites": activites}


def _egal(a, b):
    if isinstance(a, float) and isinstance(b, float):
        return abs(a - b) < 1e-7
    return a == b


def poser(corr, rubrique, cle, valeurs, source):
    """Range dans corr[rubrique] ce qui diffère de `source` (tout, s'il n'y a pas de source)."""
    if source is None:
        corr[rubrique][cle] = {**valeurs, "nouveau": True, "modifie_le": date.today().isoformat()}
        return
    ecart = {k: v for k, v in valeurs.items() if not _egal(v, source.get(k))}
    if ecart:
        corr[rubrique][cle] = {**ecart, "modifie_le": date.today().isoformat()}
    else:
        corr[rubrique].pop(cle, None)
