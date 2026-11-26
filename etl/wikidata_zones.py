"""Faits des pays et territoires (population, superficie, capitale, langues, monnaie, fuseau, indicatif, point culminant).

Usage : python3 etl/wikidata_zones.py
  Lit Wikidata (CC0, réutilisation libre) par son API : élément de chaque code ISO des données, puis libellés
  français des éléments cités (capitale, langues…). Une quarantaine de requêtes légères.
  Écrit data/raw/wikidata/pays.json, lu par site/page_zone.py pour le cartouche « L'essentiel » des pages de pays.
  À relancer quand un pays s'ajoute ; la population est datée par Wikidata (année du recensement ou de l'estimation).
"""
import json
import subprocess
import sys
import time
import urllib.parse
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "etl"))
import import_points_gps as imp  # noqa: E402

SORTIE = RACINE / "data/raw/wikidata/pays.json"
API = "https://www.wikidata.org/w/api.php"
AGENT = "PortoleaBot/0.1 (guide nautique ; faits des pays, a chaque ajout de pays)"


def appel(api=API, **params):
    url = f"{api}?{urllib.parse.urlencode({**params, 'format': 'json'})}"
    for essai in range(5):  # trop de requêtes (429) ou connexion coupée : on réessaie après une pause
        time.sleep(1)
        res = subprocess.run(["curl", "-sS", "--fail", "-m", "60", "-A", AGENT, url], capture_output=True)
        if res.returncode == 0:
            return json.loads(res.stdout)
        time.sleep(15 * (essai + 1))
    raise RuntimeError(f"Wikimedia injoignable : {url}")


def entites(ids):
    res = {}
    for i in range(0, len(ids), 50):
        res.update(appel(action="wbgetentities", ids="|".join(ids[i:i + 50]), props="labels|claims", languages="fr|en")["entities"])
    return res


def qid_iso(code):
    trouves = appel(action="query", list="search", srsearch=f"haswbstatement:P297={code}", srlimit=1, srprop="")["query"]["search"]
    return trouves[0]["title"] if trouves else None


def valeurs(element, prop, rang_prefere=True):
    """Valeurs d'une propriété ; le rang « préféré » l'emporte s'il existe, les valeurs « dépréciées » sont écartées."""
    affirmations = [a for a in element.get("claims", {}).get(prop, [])
                    if a["rank"] != "deprecated" and "datavalue" in a["mainsnak"]]
    preferees = [a for a in affirmations if a["rank"] == "preferred"]
    return preferees if rang_prefere and preferees else affirmations


def valeur(affirmation):
    return affirmation["mainsnak"]["datavalue"]["value"]


def libelle(element):
    l = element.get("labels", {})
    return (l.get("fr") or l.get("en") or {}).get("value")


def faits(element):
    """Ce qu'on garde d'un élément, les éléments cités encore en identifiants (« Q… »)."""
    def ids(prop):
        return [valeur(a)["id"] for a in valeurs(element, prop)]

    pops = []  # (année, préférée, valeur) : la plus récente l'emporte
    for a in valeurs(element, "P1082", rang_prefere=False):
        date = a.get("qualifiers", {}).get("P585", [{}])[0].get("datavalue", {}).get("value", {}).get("time", "")
        pops.append((int(date[1:5]) if date else 0, a["rank"] == "preferred", int(float(valeur(a)["amount"]))))
    pop = max(pops) if pops else None
    surface, indicatif = valeurs(element, "P2046"), valeurs(element, "P474")
    return {
        "population": pop[2] if pop else None, "population_annee": (pop[0] or None) if pop else None,
        "superficie_km2": round(float(valeur(surface[0])["amount"])) if surface else None,
        "indicatif": valeur(indicatif[0]) if indicatif else None,
        "capitale": ids("P36")[:1], "langues": ids("P37"), "monnaies": ids("P38"), "fuseaux": ids("P421"), "sommet": ids("P610")[:1],
    }


def main():
    codes = sorted(imp.PAYS)
    qids = {c: q for c in codes if (q := qid_iso(c))}
    elements = entites(sorted(set(qids.values())))
    bruts = {c: faits(elements[q]) for c, q in qids.items()}
    cites = sorted({x for f in bruts.values() for k in ("capitale", "langues", "monnaies", "fuseaux", "sommet") for x in f[k]})
    lies = entites(cites)
    res = {}
    for c, f in bruts.items():
        monnaies = []
        for q in f["monnaies"]:
            code = valeurs(lies[q], "P498")
            monnaies.append(f"{libelle(lies[q])} ({valeur(code[0])})" if code else libelle(lies[q]))
        sommet = None
        if f["sommet"]:
            alt = valeurs(lies[f["sommet"][0]], "P2044")
            if alt:
                sommet = {"nom": libelle(lies[f["sommet"][0]]), "altitude_m": round(float(valeur(alt[0])["amount"]))}
        res[c] = {**f, "wikidata": qids[c], "capitale": libelle(lies[f["capitale"][0]]) if f["capitale"] else None,
                  "langues": [libelle(lies[q]) for q in f["langues"]], "monnaies": monnaies,
                  "fuseaux": [libelle(lies[q]) for q in f["fuseaux"]], "sommet": sommet}
    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    SORTIE.write_text(json.dumps(res, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    manquants = [c for c in codes if c not in res]
    print(f"{len(res)} pays écrits dans {SORTIE.relative_to(RACINE)}" + (f" ; sans élément Wikidata : {manquants}" if manquants else ""))


if __name__ == "__main__":
    main()
