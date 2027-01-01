"""Noms des pays, archipels, îles et régions dans les langues du site (recherche multilingue).

Usage : python3 etl/noms_zones.py          tout : recherche des éléments puis libellés et alias
        python3 etl/noms_zones.py langues  libellés et alias seuls, pour les éléments déjà choisis (langue ajoutée : 6 requêtes)
  Lit Wikidata (CC0) : élément connu des pays (data/raw/wikidata/pays.json), sinon recherche par le nom (fr puis en),
  gardée seulement si la position Wikidata tombe près des escales de la zone (homonymes écartés).
  Écrit data/raw/wikidata/noms-zones.json : {clé de zone: {wikidata, libelles: {langue: nom}, alias: [...]}},
  lu par site/donnees.py (index de recherche : « Grenada » trouve Grenade, « BVI » les Îles Vierges britanniques).
  ~600 requêtes légères, une par seconde : une dizaine de minutes. À relancer quand une île s'ajoute.
"""
import difflib
import json
import math
import re
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "etl"))
sys.path.insert(0, str(RACINE / "site"))
import bassin  # noqa: E402
import donnees  # noqa: E402
from wikidata_zones import appel  # noqa: E402

SORTIE = RACINE / "data/raw/wikidata/noms-zones.json"
PAYS = RACINE / "data/raw/wikidata/pays.json"
LANGUES = tuple(bassin.langues()["site"] + bassin.langues()["zones_en_plus"])  # data/ref/langues.json (D101) : les langues du site, plus celles des îles
RAYON_KM = {"ile": 25, "archipel": 80, "region": 50}  # écart toléré entre la position Wikidata et le centre des escales
ALIAS_MAX = 6
# Alias écartés : codes (« GRN », « ISO 3166-1:CW », « Mart. »), articles liés (« Culture saintoise », « History of… »).
ALIAS_BRUIT = re.compile(r"\d|:|\.$|culture|g[ée]ograph|histo|a[ée]roport|airport|phare|lighthouse", re.I)
AUTRE_OBJET = re.compile(r"a[ée]roport|airport|aeropuerto|\bphare\b|lighthouse|\bfaro\b", re.I)  # l'aéroport ou le phare d'une île


def km(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (*a, *b))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(h))


def centres(d):
    """Centre des lieux placés de chaque zone, sous-zones comprises : {clé: (lat, lon)}."""
    points = {}
    for lieu in d["lieux"]:
        if lieu["lat"] is None:
            continue
        cle = lieu["zone_key"]
        while cle:
            points.setdefault(cle, []).append((lieu["lat"], lieu["lon"]))
            cle = d["par_cle"][cle]["parent"]
    return {c: (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)) for c, pts in points.items()}


def position(element):
    for a in element.get("claims", {}).get("P625", []):
        v = a["mainsnak"].get("datavalue", {}).get("value")
        if v:
            return v["latitude"], v["longitude"]
    return None


def ressemble(element, nom):
    """Un libellé ou un alias proche du nom de la zone : écarte l'aéroport ou le phare d'une île, le pays d'un archipel."""
    noms = [v["value"] for v in element.get("labels", {}).values()]
    if any(AUTRE_OBJET.search(v) for v in noms):
        return False
    noms += [a["value"] for liste in element.get("aliases", {}).values() for a in liste]
    return any(difflib.SequenceMatcher(None, donnees.slug(nom), donnees.slug(v)).ratio() >= 0.6 for v in noms)


def choisir(candidats, elements, centre, rayon, nom):
    """Le premier candidat (ordre de pertinence de Wikidata) placé à moins de `rayon` km du centre et nommé comme la zone."""
    for qid in candidats:
        pos = position(elements.get(qid, {}))
        if pos and km(pos, centre) <= rayon and ressemble(elements[qid], nom):
            return qid
    return None


def noms(element, nom_affiche):
    """Libellés par langue et alias distincts du nom affiché, sans codes ni bruit (les sigles d'usage : donnees.ALIAS_ZONES).
    Une langue sans libellé prend le libellé « mul » : Wikidata y range le nom commun à toutes les langues et retire les
    libellés identiques (Q52636 : « Menorca », plus de libellé es ; la page espagnole écrivait « Minorque »)."""
    labels = element.get("labels", {})
    libelles = {lg: (labels.get(lg) or labels["mul"])["value"] for lg in LANGUES if lg in labels or "mul" in labels}
    vus = {donnees.slug(nom_affiche)} | {donnees.slug(v) for v in libelles.values()}
    alias = []
    for lg in ("fr", "en"):
        for a in element.get("aliases", {}).get(lg, [])[:ALIAS_MAX]:
            v = a["value"]
            lettres = re.sub(r"[^A-Za-zÀ-ÿ]", "", v)
            if len(lettres) >= 4 and not lettres.isupper() and not ALIAS_BRUIT.search(v) and donnees.slug(v) not in vus:
                vus.add(donnees.slug(v))
                alias.append(v)
    return {"libelles": libelles, "alias": alias}


def entites(ids, props):
    res = {}
    ids = sorted(set(ids))
    for i in range(0, len(ids), 50):
        res.update(appel(action="wbgetentities", ids="|".join(ids[i:i + 50]), props=props)["entities"])
    return res


def main():
    d = donnees.charger()
    pays = json.loads(PAYS.read_text(encoding="utf-8"))
    centre = centres(d)
    choix, cherchees = {}, {}
    for z in d["zones"]:
        if z["niveau"] == "pays":
            if pays.get(z["pays"], {}).get("wikidata"):
                choix[z["ext_key"]] = pays[z["pays"]]["wikidata"]
        elif z["ext_key"] in centre:
            cherchees[z["ext_key"]] = [r["id"] for lg in ("fr", "en") for r in appel(
                action="wbsearchentities", search=z["nom"], language=lg, type="item", limit=7)["search"]]
    positions = entites([q for c in cherchees.values() for q in c], "claims|labels|aliases")
    for cle, candidats in cherchees.items():
        z = d["par_cle"][cle]
        qid = choisir(list(dict.fromkeys(candidats)), positions, centre[cle], RAYON_KM[z["niveau"]], z["nom"])
        if qid:
            choix[cle] = qid
    details = entites(list(choix.values()), "labels|aliases")
    res = {cle: {"wikidata": qid, **noms(details[qid], donnees.nom_zone(d["par_cle"][cle]))} for cle, qid in sorted(choix.items())}
    SORTIE.write_text(json.dumps(res, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"{len(res)} zones nommées sur {len(d['zones'])} ({len(cherchees)} cherchées par le nom) → {SORTIE.relative_to(RACINE)}")


def rafraichir():
    """Mode `langues` : relit libellés et alias des éléments déjà choisis dans noms-zones.json, sans nouvelle recherche."""
    d = donnees.charger()
    res = json.loads(SORTIE.read_text(encoding="utf-8"))
    details = entites([z["wikidata"] for z in res.values()], "labels|aliases")
    for cle, z in res.items():
        if cle in d["par_cle"] and z["wikidata"] in details:
            res[cle] = {"wikidata": z["wikidata"], **noms(details[z["wikidata"]], donnees.nom_zone(d["par_cle"][cle]))}
    SORTIE.write_text(json.dumps(res, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"{len(res)} zones relues ; libellés par langue : "
          + ", ".join(f"{lg} {sum(1 for z in res.values() if lg in z['libelles'])}" for lg in LANGUES))


if __name__ == "__main__":
    rafraichir() if "langues" in sys.argv[1:] else main()
