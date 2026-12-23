"""Textes uniques (D036) : aucun texte des guides n'est publié tel quel.

Chaque bloc affiché (colonne d'un passage, texte de secteur, phrase réglementaire) est réécrit une fois, rangé dans
data/review/textes-uniques.csv sous l'empreinte de son texte d'origine ; la fiche affiche la réécriture quand elle existe.
Un guide modifié change l'empreinte : le bloc redevient « à réécrire » (etl/textes_uniques.py), rien n'est régénéré sinon.
Contrôle anti-plagiat (CLAUDE.md §6) : ressemblance globale (difflib) et plus longue suite de mots identiques.
"""
import csv
import difflib
import hashlib
import re
import sys
from functools import lru_cache
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
import referentiel  # noqa: E402

FICHIER = ICI.parent / "data/review/textes-uniques.csv"
COLONNES = ["cle", "genre", "lieu", "titre", "source", "texte", "similarite", "suite", "date"]
# Contrôle de l'expression, pas des faits : noms propres, chiffres et mots vides sont hors calcul (ils doivent rester).
SIMILARITE_MAX = 0.5   # ressemblance des mots courants (ordre compris) ; 0,6 pour un texte de moins de 12 mots courants
SUITE_MAX = 4          # plus longue suite de mots courants identiques
CINQ_MAX = 0.15        # part des suites de 5 mots du texte réécrit déjà présentes dans l'original
VIDES = set("le la les l un une des du de d et à a au aux en sur par pour dans ou ne pas est sont on y qu que qui se s il elle "
            "ce c avec".split())


def empreinte(texte):
    return hashlib.sha1(" ".join(str(texte).split()).encode("utf-8")).hexdigest()[:12]


def lire(chemin=FICHIER):
    if not chemin.exists():
        return {}
    with chemin.open(encoding="utf-8", newline="") as f:
        return {r["cle"]: r for r in csv.DictReader(f)}


@lru_cache(maxsize=None)
def reecritures():
    return {cle: r["texte"] for cle, r in lire().items() if r.get("texte")}


def unique(texte):
    """La réécriture d'un texte des guides, ou le texte lui-même s'il n'en a pas encore."""
    if not texte:
        return texte
    return reecritures().get(empreinte(texte), texte)


def passage(p):
    """Le passage tel que la fiche l'affiche : colonnes et textes de secteur remplacés par leur réécriture."""
    if not p:
        return p
    contexte = []
    for titre, lignes in p["contexte"]:
        neuf = reecritures().get(empreinte("\n".join(lignes)))
        contexte.append((titre, neuf.split("\n") if neuf else lignes))
    return {**p, "colonnes": [(t, unique(x)) for t, x in p["colonnes"]], "contexte": contexte}


def _mots(texte):
    return re.findall(r"\w+", texte.lower())


def _courants(texte):
    """Les mots qui portent l'expression : ni nom propre, ni chiffre, ni mot vide."""
    return [m.lower() for m in re.findall(r"[^\W\d_]+", texte) if not m[0].isupper() and m.lower() not in VIDES]


def plus_longue_suite(a, b):
    """Nombre de mots courants de la plus longue suite identique entre deux textes."""
    m = difflib.SequenceMatcher(None, _courants(a), _courants(b), autojunk=False)
    return m.find_longest_match(0, len(m.a), 0, len(m.b)).size


def similarite(a, b):
    """Ressemblance (0 à 1) des mots courants, dans leur ordre."""
    return round(difflib.SequenceMatcher(None, _courants(a), _courants(b), autojunk=False).ratio(), 2)


def cinq_communs(a, b):
    """Part des suites de 5 mots (tous mots) du texte b déjà présentes dans a."""
    g = lambda x: {tuple(x[i:i + 5]) for i in range(len(x) - 4)}  # noqa: E731
    ga, gb = g(_mots(a)), g(_mots(b))
    return round(len(ga & gb) / len(gb), 2) if gb else 0.0


NOMBRE = re.compile(r"\d+(?:[.,]\d+)?")


def defauts(source, texte):
    """Ce qui empêche de publier une réécriture : trop proche, source citée, chiffre perdu, vide."""
    o = []
    if not texte.strip():
        return ["vide"]
    plafond = SIMILARITE_MAX if len(_courants(source)) >= 12 else 0.6
    if similarite(source, texte) > plafond:
        o.append(f"ressemblance {similarite(source, texte)} (max {plafond})")
    if plus_longue_suite(source, texte) > SUITE_MAX:
        o.append(f"suite de {plus_longue_suite(source, texte)} mots courants identiques (max {SUITE_MAX})")
    if cinq_communs(source, texte) > CINQ_MAX:
        o.append(f"{int(cinq_communs(source, texte) * 100)} % de suites de 5 mots reprises (max {int(CINQ_MAX * 100)} %)")
    if referentiel._NOM.search(texte) or re.search(r"d[’']après les guides|selon (?:les|un|des) (?:guides?|avis)", texte, re.I):
        o.append("source citée")
    if re.match(r"(?:Deux|Trois|Quatre|Cinq|Six) (?:sites|lieux|baies|mouillages|escales|anses)\b", texte.strip(), re.I):
        o.append("compte de lieux en tête : une cellule partagée s'affiche sur chaque fiche (Grand Anse, 23/12)")
    perdus = sorted(set(NOMBRE.findall(source)) - set(NOMBRE.findall(texte)), key=len)
    if perdus:
        o.append("chiffres perdus : " + ", ".join(perdus[:6]))
    return o
