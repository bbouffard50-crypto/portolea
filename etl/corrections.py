"""Corrections du fondateur saisies dans l'admin locale (admin/serveur.py, D015) : data/admin/corrections.json, versionné.

Elles s'appliquent par-dessus les sources dans import_points_gps.load() : le site et le futur import en base les reprennent.
Pour un lieu ou une zone des sources, seuls les champs qui en diffèrent sont gardés ; un lieu créé dans l'admin y figure
en entier (« nouveau »). Renommer un lieu ou une zone ne change pas l'adresse de sa page : `nom_url` garde le nom d'origine.
Description et activités n'existent que par l'admin : une description vide laisse le texte tiré des guides.
"""
import hashlib
import json
import uuid
from datetime import date
from pathlib import Path

import import_points_gps as imp

FICHIER = Path(__file__).resolve().parent.parent / "data/admin/corrections.json"
CHAMPS_LIEU = ("nom", "type", "sous_type", "zone_key", "lat", "lon", "coord_status", "note", "statut_publication",
               "description", "activites")
CHAMPS_ZONE = ("nom", "parent", "texte", "activites")
# Activités cochées dans l'admin : clé -> (libellé, icône Lucide de design-system/icons), dans l'ordre d'affichage.
ACTIVITES = {
    "plongee": ("Plongée", "waves"), "snorkeling": ("Snorkeling", "turtle"), "plage": ("Plage", "tree-palm"),
    "randonnee": ("Randonnée", "footprints"), "glisse": ("Kitesurf, planche", "wind"), "peche": ("Pêche", "fish"),
    "observation": ("Observation de la faune", "binoculars"), "visite": ("Visite, histoire", "landmark"),
    "restaurant": ("Restaurant", "utensils"), "avitaillement": ("Avitaillement", "shopping-basket"),
}
COORD = ("ok", "approx", "nc")
PUBLICATION = ("publie", "brouillon", "archive")
RANG = {"pays": 0, "region": 1, "archipel": 2, "ile": 3}
MAX_NOM, MAX_NOTE, MAX_TEXTE = 150, 1000, 1500


def lire(chemin=None):
    chemin = chemin or FICHIER
    corr = json.loads(chemin.read_text(encoding="utf-8")) if chemin.exists() else {}
    return {"lieux": corr.get("lieux", {}), "zones": corr.get("zones", {})}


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
            res.append({"ext_key": cle, **{k: c.get(k) for k in CHAMPS_LIEU}, "nom_url": c["nom"], "source": "Nootic",
                        "source_hash": _empreinte(json.dumps(c, sort_keys=True))})
    return zones, res


def nouvelle_cle():
    return f"nootic/{uuid.uuid4().hex[:8]}"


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
    lo, hi = imp.BBOX[axe]
    if not lo <= v <= hi:
        raise ValueError(f"{'Latitude' if axe == 'lat' else 'Longitude'} {v} hors de la zone couverte ({lo} à {hi}).")
    return round(v, 7)  # précision des sources OSM : relire une position ne la modifie pas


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
    if sous_type in imp.TYPES:
        type_ = imp.TYPES[sous_type]
    elif source and sous_type == source["sous_type"]:
        type_ = source["type"]  # nature OSM d'origine, type tiré du guide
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
    return {"nom": nom, "type": type_, "sous_type": sous_type, "zone_key": entree["zone_key"], "lat": lat, "lon": lon,
            "coord_status": coord, "note": _texte(entree.get("note"), MAX_NOTE, "Note"),
            "statut_publication": entree["statut_publication"],
            "description": _texte(entree.get("description"), MAX_TEXTE, "Description"), "activites": _activites(entree.get("activites"))}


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
