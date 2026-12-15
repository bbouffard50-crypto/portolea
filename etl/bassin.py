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
        absentes = [lg for lg in langues()["site"] if not b[cle].get(lg)]
        if absentes:
            raise ValueError(f"bassin {slug} : {cle} sans valeur en {absentes}")
    inconnus = [c for c in b["pays"] if c not in pays()]
    if inconnus:
        raise ValueError(f"bassin {slug} : pays hors de data/ref/pays.csv {inconnus}")
    for r in b["regions"]:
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
    """{code ISO: clé du bassin} de tous les bassins ; un pays n'appartient qu'à un bassin."""
    res = {}
    for b in tous():
        for code in b["pays"]:
            if code in res:
                raise ValueError(f"pays {code} dans deux bassins : {res[code]} et {b['cle']}")
            res[code] = b["cle"]
    return res


def de_pays(code):
    """Le bassin d'un pays (code ISO)."""
    return charger(par_pays()[code])


def dans_un_bassin(v, axe):
    """Vrai si la valeur `v` de l'axe (« lat » ou « lon ») tombe dans l'emprise d'au moins un bassin ; sans bassin, le monde."""
    return any(lo <= v <= hi for lo, hi in (emprise(b)[axe] for b in tous() or [None]))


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
        if not lo <= float(v) <= hi:
            raise ValueError(f"{ext_key}: {axe}={v} hors emprise {lo}..{hi}".lstrip(": "))
