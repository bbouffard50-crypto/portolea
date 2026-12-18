"""Bassins de navigation (D101) : la zone couverte vient des données, jamais du code.

Un bassin est un fichier data/bassins/<slug>.json : slug et nom par langue, pays (ISO 3166-1 alpha-2, data/ref/pays.csv),
régions et destinations de l'accueil, emprise de contrôle des coordonnées, fond de carte, rose des vents, textes génériques en
français (traduits ensuite par i18n). Le bassin courant est `antilles`, ou la variable d'environnement PORTOLEA_BASSIN.
Sans bassin, le contrôle d'une position est mondial. Les langues du site : data/ref/langues.json.
"""
import csv
import json
import os
from functools import lru_cache
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
DOSSIER = RACINE / "data/bassins"
LANGUES_JSON = RACINE / "data/ref/langues.json"
PAYS_CSV = RACINE / "data/ref/pays.csv"
NAVIGATION = RACINE / "data/ref/noms-zones-navigation.json"  # D128
DEFAUT = "antilles"
MONDE = {"lat": (-90.0, 90.0), "lon": (-180.0, 180.0)}
OBLIGATOIRES = ("slug", "nom", "etendue", "complement", "pays", "hors_accueil", "pays_court", "emprise", "fond", "sources",
                "rose_des_vents", "regions", "exemples", "destinations_accueil", "textes")


@lru_cache(maxsize=None)
def langues():
    """{site: [...], pivot, x_default, noms: {lg: nom}, locales: {lg: locale}, zones_en_plus: [...]}."""
    return json.loads(LANGUES_JSON.read_text(encoding="utf-8"))


@lru_cache(maxsize=None)
def pays():
    """{code ISO: {wikidata, fr, en, de, es, pl}} de tous les pays (Wikidata, CC0)."""
    with PAYS_CSV.open(encoding="utf-8", newline="") as f:
        return {r["code"]: r for r in csv.DictReader(f)}


def noms_pays(lg="fr", codes=None):
    """{code: nom dans la langue} des pays demandés (tous par défaut), le français en secours."""
    table = pays()
    return {c: table[c][lg] or table[c]["fr"] for c in (codes if codes is not None else table)}


def slugs():
    return sorted(p.stem for p in DOSSIER.glob("*.json"))


@lru_cache(maxsize=None)
def charger(slug=None):
    """Le bassin `slug` (défaut : PORTOLEA_BASSIN, sinon antilles), vérifié ; emprises en tuples, `cle` = slug du fichier."""
    slug = slug or os.environ.get("PORTOLEA_BASSIN") or DEFAUT
    chemin = DOSSIER / f"{slug}.json"
    if not chemin.exists():
        raise FileNotFoundError(f"bassin inconnu : {chemin}")
    b = json.loads(chemin.read_text(encoding="utf-8"))
    manquantes = [k for k in OBLIGATOIRES if k not in b]
    if manquantes:
        raise ValueError(f"bassin {slug} : clés manquantes {manquantes}")
    pivot = langues()["pivot"]
    for cle in ("slug", "nom"):
        absentes = [lg for lg in langues()["site"] if lg not in langues().get("partielles", {}) and not b[cle].get(lg)]  # D120 lot 9
        if absentes:
            raise ValueError(f"bassin {slug} : {cle} sans valeur en {absentes}")
    inconnus = [c for c in b["pays"] if c not in pays()]
    if inconnus:
        raise ValueError(f"bassin {slug} : pays hors de data/ref/pays.csv {inconnus}")
    fusion = {k: v["fusion"] for k, v in json.loads(NAVIGATION.read_text(encoding="utf-8"))["zones"].items() if "fusion" in v}
    for r in b["regions"]:
        r["zones"] = list(dict.fromkeys(fusion.get(z, z) for z in r["zones"]))  # D128 : zone fusionnée dans une autre
        hors = [z for z in r["zones"] if z.split("/")[0] not in b["pays"]]
        if hors:
            raise ValueError(f"bassin {slug} : région « {r['nom']} » hors des pays du bassin {hors}")
    for cle in ("emprise", "emprise_evenements"):
        if cle in b:
            b[cle] = {axe: tuple(float(v) for v in b[cle][axe]) for axe in ("lat", "lon")}
    b["cle"] = slug
    b.setdefault("etendue", {}).setdefault(pivot, "")
    return b


def courant():
    return charger()


def tous():
    return [charger(s) for s in slugs()]


def par_pays():
    """{code ISO: [clés des bassins]} : un pays peut avoir une côte dans plusieurs bassins (D114 : la France en Méditerranée et
    dans l'Atlantique, les États-Unis aux Antilles et dans le Pacifique)."""
    res = {}
    for b in tous():
        for code in b["pays"]:
            res.setdefault(code, []).append(b["cle"])
    return res


def dans_axe(v, lo, hi):
    """`v` dans [lo, hi] ; une emprise qui franchit l'antiméridien compte ses longitudes ouest au-delà de 180° (hi > 180)."""
    v = float(v)
    return lo <= v <= hi or (hi > 180 and lo <= v + 360 <= hi)


def contient(b, lat, lon):
    return dans_axe(lat, *emprise(b)["lat"]) and dans_axe(lon, *emprise(b)["lon"])


def du_lieu(pays, lat=None, lon=None):
    """La clé du bassin d'un lieu : celui des bassins de son pays dont l'emprise contient sa position (la plus petite si
    plusieurs se recouvrent : la Méditerranée dans le cadre de l'Atlantique) ; sans position, ou hors de toute emprise, le
    premier bassin du pays. None si aucun bassin n'a ce pays."""
    cles = par_pays().get(pays, [])
    if len(cles) > 1 and lat is not None and lon is not None:
        dedans = [charger(c) for c in cles if contient(charger(c), lat, lon)]
        if dedans:
            return min(dedans, key=lambda b: (b["emprise"]["lat"][1] - b["emprise"]["lat"][0]) * (b["emprise"]["lon"][1] - b["emprise"]["lon"][0]))["cle"]
    return cles[0] if cles else None


def de_pays(code):
    """Le bassin d'un pays (code ISO) quand il n'en a qu'un ; ValueError sinon (préférer du_lieu)."""
    cles = par_pays()[code]
    if len(cles) > 1:
        raise ValueError(f"pays {code} dans plusieurs bassins : {cles}")
    return charger(cles[0])


def dans_un_bassin(v, axe):
    """Vrai si la valeur `v` de l'axe (« lat » ou « lon ») tombe dans l'emprise d'au moins un bassin ; sans bassin, le monde."""
    return any(dans_axe(v, lo, hi) for lo, hi in (emprise(b)[axe] for b in tous() or [None]))


def chemin(b, lg):
    """La racine des pages du bassin dans une langue : /fr/antilles/, /en/caribbean/."""
    return f"/{lg}/{b['slug'][lg]}/"


def emprise(b=None, cle="emprise"):
    """L'emprise de contrôle du bassin ; sans bassin, le monde entier."""
    return b[cle] if b else MONDE


def verifier_position(lat, lon, b=None, ext_key=""):
    """Lève ValueError si (lat, lon) sort de l'emprise du bassin (du monde sans bassin)."""
    for axe, v in (("lat", lat), ("lon", lon)):
        if v is None:
            continue
        lo, hi = emprise(b)[axe]
        if not dans_axe(v, lo, hi):
            raise ValueError(f"{ext_key}: {axe}={v} hors emprise {lo}..{hi}".lstrip(": "))
