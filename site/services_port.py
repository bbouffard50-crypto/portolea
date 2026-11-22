"""Services d'un port en un coup d'œil : essence, gazole, eau, douches, toilettes, gratuits ou payants.

Quatre sources, de la plus sûre à la moins sûre :
  1. data/review/services-ports.csv, colonnes sans suffixe : la connaissance du fondateur (écrite par etl/services_ports.py,
     qui pré-remplit les colonnes « _auto ») ;
  2. data/review/services-officiels.csv : les faits publiés par l'exploitant ou l'autorité du port (source dans la ligne) ;
  3. le passage des guides qui décrit l'escale : une phrase qui cite le service le confirme, sauf si elle le nie (« pas d'eau »)
     ou demande de le vérifier (« à confirmer », « selon ») ;
  4. OpenStreetMap / OpenSeaMap autour du port (etl/plan_port.py) : station, douches, toilettes, robinet, et leur `fee`.
Valeurs : « oui », « non », « ? » (à confirmer) ; tarif : « gratuit », « payant » ou rien.
"""
import csv
import json
import re
from pathlib import Path

ICI = Path(__file__).resolve().parent
CORRECTIONS = ICI.parent / "data/review/services-ports.csv"
OFFICIELS = ICI.parent / "data/review/services-officiels.csv"
PLANS = ICI.parent / "data/raw/osm"

# (clé, libellé, icône, avec tarif)
SERVICES = [("essence", "Essence", "fuel", False), ("gazole", "Gazole", "fuel", False), ("eau", "Eau", "droplets", True),
            ("douches", "Douches", "shower-head", True), ("toilettes", "Toilettes", "toilet", True)]
MOTS = {
    "essence": r"essence|sans[- ]plomb|\bSP\b|gasoline|petrol",
    "gazole": r"gasoil|gazole|diesel",
    "carburant": r"carburant|\bfuel\b|station[- ]service|ponton (de )?carburant",
    "eau": r"\beau\b",
    "douches": r"douche|sanitaires",
    "toilettes": r"toilette|sanitaires|\bWC\b",
}
# Expressions où « eau » ne désigne pas l'eau du robinet.
PAS_EAU = re.compile(r"(plan|bord|mise|mettre|sortie|tirant|ligne|sous|hors) (d|de l|à l)['’]eau|eaux?\s+(claires?|turquoises?|"
                     r"profondes?|calmes?|peu profondes?|de mer|libres?|agitées?)|à l['’]eau|l['’]eau (est|reste) ", re.I)
DOUTE = re.compile(r"vérifi|confirm|selon|peut|peuvent|parfois|rapporté|incertain|demander|organiser|à prévoir|non garanti|"
                   r"ne jamais compter|si besoin|\?", re.I)
NEGATION = r"(pas d['’e]|pas de |aucune? |ni |sans )(\w+ ){0,2}"
GRATUIT = re.compile(r"gratuit|offert|inclus", re.I)
PAYANT = re.compile(r"payant|jeton|token|€|\$|par (litre|gallon|douche)|/\s?(gal|l\b|douche)", re.I)
ORDRE = {"oui": 2, "non": 2, "?": 1, "": 0}


def phrases(passage):
    texte = " ".join(v for _, v in passage["colonnes"])
    texte = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", texte).replace("**", "")
    texte = re.sub(r"\([^)]*\)", "", PAS_EAU.sub(" ", texte))
    return [p.strip() for p in re.split(r"[.;]\s|\s—\s", texte) if p.strip()]


def selon_guide(passage):
    """{service : (valeur, tarif)} d'après la ligne du guide."""
    res = {}
    for phrase in phrases(passage) if passage else []:
        for cle, motif in MOTS.items():
            m = re.search(motif, phrase, re.I)
            if not m:
                continue
            if re.search(NEGATION + f"({motif})", phrase, re.I):
                valeur = "non"
            elif DOUTE.search(phrase):
                valeur = "?"
            else:
                valeur = "oui"
            tarif = "gratuit" if GRATUIT.search(phrase) else "payant" if PAYANT.search(phrase) else ""
            cles = ["gazole", "essence"] if cle == "carburant" else [cle]
            for c in cles:
                v = valeur if not (cle == "carburant" and c == "essence") else ("?" if valeur == "oui" else valeur)
                if ORDRE[v] > ORDRE[res.get(c, ("", ""))[0]]:
                    res[c] = (v, tarif if c in ("eau", "douches", "toilettes") else "")
    return res


def _tarif(tags):
    return {"yes": "payant", "no": "gratuit"}.get(tags.get("fee", ""), "")


def selon_osm(elements):
    """{service : (valeur, tarif)} d'après les objets OpenStreetMap du port."""
    res = {}

    def poser(cle, tarif=""):
        res[cle] = ("oui", tarif or res.get(cle, ("", ""))[1])

    for x in elements:
        t = x.get("tags", {})
        a = t.get("amenity")
        if a == "fuel" or t.get("fuel") == "yes":
            if t.get("fuel:diesel") == "yes":
                poser("gazole")
            if any(t.get(k) == "yes" for k in t if k.startswith("fuel:octane")):
                poser("essence")
        if a == "shower" or t.get("shower") == "yes":
            poser("douches", _tarif(t))
        if a == "toilets" or t.get("toilets") == "yes":
            poser("toilettes", _tarif(t) if a == "toilets" else {"yes": "payant", "no": "gratuit"}.get(t.get("toilets:fee"), ""))
        if a in ("drinking_water", "water_point") or t.get("drinking_water") == "yes":
            poser("eau", _tarif(t))
        categories = t.get("seamark:small_craft_facility:category", "").split(";")
        for cat, cle in (("toilets", "toilettes"), ("showers", "douches"), ("water_tap", "eau")):
            if cat in categories:
                poser(cle)
    return res


def corrections(chemin=CORRECTIONS):
    """{lieu : {colonne : valeur}} des colonnes remplies (par le fondateur, ou d'après le site officiel du port)."""
    if not chemin.exists():
        return {}
    with chemin.open(encoding="utf-8") as f:
        return {r["lieu"]: {k: v.strip() for k, v in r.items() if v and v.strip() and not k.endswith("_auto")}
                for r in csv.DictReader(f)}


def officiels():
    return corrections(OFFICIELS)


def automatique(passage, nom_fiche, officiel=None):
    chemin = PLANS / f"plan-{nom_fiche}.json"
    osm = selon_osm(json.loads(chemin.read_text(encoding="utf-8"))["elements"]) if chemin.exists() else {}
    guide = selon_guide(passage)
    officiel = officiel or {}
    res = {}
    for cle, *_ in SERVICES:
        g, o = guide.get(cle, ("", "")), osm.get(cle, ("", ""))
        valeur = g[0] if ORDRE[g[0]] >= ORDRE[o[0]] else o[0]
        res[cle] = (officiel.get(cle, valeur), officiel.get(f"{cle}_tarif", g[1] or o[1]))
    return res


def services(lieu, passage, nom_fiche, fondateur=None, officiel=None):
    """[(clé, libellé, icône, valeur, tarif)], la connaissance du fondateur primant sur le reste."""
    auto = automatique(passage, nom_fiche, (officiels() if officiel is None else officiel).get(lieu))
    fondateur = (corrections() if fondateur is None else fondateur).get(lieu, {})
    o = []
    for cle, libelle, icone, avec_tarif in SERVICES:
        valeur, tarif = auto[cle]
        valeur = fondateur.get(cle, valeur)
        tarif = fondateur.get(f"{cle}_tarif", tarif) if avec_tarif and valeur == "oui" else ""
        o.append((cle, libelle, icone, valeur, tarif))
    return o
