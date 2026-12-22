"""Juridiction maritime de chaque lieu d'après Marine Regions (VLIZ, licence CC BY 4.0).

Pour chaque lieu géoréférencé, une requête WFS (point dans polygone, côté serveur) sur les
couches « Maritime Boundaries » : eaux intérieures, eaux archipélagiques (Bahamas, Grenadines…),
mer territoriale (12 NM), ZEE, et l'union terre + ZEE pour les points posés à terre (marina, quai).
Le trait de côte de Marine Regions est grossier : « terre » vaut aussi pour un mouillage collé à la côte ;
le pays reste juste, le niveau n'est fiable qu'au large. Le pays trouvé est comparé au pays
de la zone saisie dans zones-points.csv : les écarts sont à relire par le fondateur.

Usage :
  python3 etl/juridictions.py                 # tous les lieux (cache data/raw/marineregions/)
  python3 etl/juridictions.py --limite 20     # les 20 premiers
  python3 etl/juridictions.py --hors-ligne    # cache seulement, pas de réseau

Sortie : data/raw/caraibes/juridictions.csv. Attribution à porter sur la page Crédits :
« Flanders Marine Institute (VLIZ), Maritime Boundaries Geodatabase, marineregions.org, CC BY 4.0 ».
"""
import argparse
import csv
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "data/raw/marineregions/reponses.json"
SORTIE = ROOT / "data/raw/caraibes/juridictions.csv"
WFS = "https://geo.vliz.be/geoserver/MarineRegions/wfs"
USER_AGENT = "portolea-etl/0.1 (guide nautique Portolea)"
PAUSE_S = 0.3

# Couches interrogées, de la plus précise à la plus large ; la première qui contient le point l'emporte.
COUCHES = ("eez_internal_waters", "eez_archipelagic_waters", "eez_12nm", "eez", "eez_land")
NIVEAUX = {"eez_internal_waters": "eaux_interieures", "eez_archipelagic_waters": "eaux_archipelagiques",
           "eez_12nm": "mer_territoriale", "eez": "zee", "eez_land": "terre"}
_COMMUNS = "pol_type,iso_ter1,territory1,iso_sov1,sovereign1"
CHAMPS = {
    "eez_internal_waters": "mrgid,geoname," + _COMMUNS,
    "eez_archipelagic_waters": "mrgid,geoname," + _COMMUNS,
    "eez_12nm": "mrgid,geoname," + _COMMUNS,
    "eez": "mrgid,geoname," + _COMMUNS + ",iso_ter2,territory2",
    "eez_land": _COMMUNS + ",iso_ter2,territory2",
}
# Un polygone « normal » par couche ; les autres types sont des revendications (Overlapping claim, Joint regime).
POL_TYPES_PRINCIPAUX = {"Internal waters", "Archipelagic waters", "12NM", "200NM", "Union EEZ and country"}

# ISO 3166-1 alpha-3 (Marine Regions) → alpha-2 (zone.pays du projet), territoires de la zone pilote et voisins.
ISO2 = {
    "AIA": "AI", "ATG": "AG", "ABW": "AW", "BHS": "BS", "BRB": "BB", "BLZ": "BZ", "BES": "BQ", "BMU": "BM",
    "BRA": "BR", "VGB": "VG", "CYM": "KY", "MAF": "MF", "COL": "CO", "CRI": "CR", "CUB": "CU", "CUW": "CW",
    "DMA": "DM", "DOM": "DO", "SLV": "SV", "GRD": "GD", "GLP": "GP", "GTM": "GT", "GUY": "GY", "HTI": "HT",
    "HND": "HN", "JAM": "JM", "MTQ": "MQ", "MEX": "MX", "MSR": "MS", "NIC": "NI", "PAN": "PA", "PRI": "PR",
    "KNA": "KN", "LCA": "LC", "VCT": "VC", "BLM": "BL", "SXM": "SX", "SUR": "SR", "TTO": "TT", "TCA": "TC",
    "USA": "US", "VIR": "VI", "VEN": "VE", "GBR": "GB", "FRA": "FR", "NLD": "NL",
    # D114 : Atlantique, Méditerranée, océan Indien, Pacifique
    "ESP": "ES", "PRT": "PT", "IRL": "IE", "MAR": "MA", "CPV": "CV", "ITA": "IT", "TUR": "TR", "ESH": "EH",
    "SYC": "SC", "MDV": "MV", "MUS": "MU", "REU": "RE", "MYT": "YT", "LKA": "LK", "IDN": "ID",
    "AUS": "AU", "PNG": "PG", "SLB": "SB", "VUT": "VU", "NCL": "NC", "FJI": "FJ", "TON": "TO", "WSM": "WS", "ASM": "AS", "NIU": "NU", "COK": "CK",
    # D122 : pays des 600 escales OpenStreetMap
    "GRC": "GR", "HRV": "HR", "SVN": "SI", "MNE": "ME", "ALB": "AL", "MLT": "MT", "CYP": "CY", "TUN": "TN", "MCO": "MC", "GIB": "GI", "GGY": "GG", "JEY": "JE",
    "TZA": "TZ", "MDG": "MG", "THA": "TH", "MYS": "MY", "NZL": "NZ", "PYF": "PF",
}
# Territoires sans code ISO chez Marine Regions, nommés par `territory1`.
TERRITOIRES_SANS_ISO = {"Navassa Island": "UM"}  # revendiquée par Haïti ; le projet la range avec les îles mineures des États-Unis


def cle(lat, lon):
    return f"{lat:.5f},{lon:.5f}"


def parametres(lat, lon):
    """Paramètres KVP d'une requête GetFeature sur les quatre couches (WFS 1.1.0 : latitude avant longitude)."""
    point = f"INTERSECTS(the_geom, POINT({lat:.5f} {lon:.5f}))"
    return {
        "service": "WFS", "version": "1.1.0", "request": "GetFeature",
        "typeName": ",".join(f"MarineRegions:{c}" for c in COUCHES),
        "outputFormat": "application/json",
        "propertyName": "".join(f"({CHAMPS[c]})" for c in COUCHES),
        "CQL_FILTER": ";".join([point] * len(COUCHES)),
    }


def interroger(lat, lon, cache, hors_ligne=False, essais=3):
    """Entités (couche, propriétés) contenant le point ; réponse brute en cache. `None` hors ligne sans cache."""
    k = cle(lat, lon)
    if k in cache:
        return cache[k]
    if hors_ligne:
        return None
    cmd = ["curl", "-sS", "--fail", "-m", "60", "-A", USER_AGENT, "-G", WFS]
    for nom, valeur in parametres(lat, lon).items():
        cmd += ["--data-urlencode", f"{nom}={valeur}"]
    delai, derniere = 5, None
    for essai in range(essais):
        try:
            res = subprocess.run(cmd, capture_output=True, check=True)
            data = json.loads(res.stdout.decode("utf-8"))
            cache[k] = [{"couche": f["id"].rsplit(".", 1)[0], **f["properties"]} for f in data["features"]]
            time.sleep(PAUSE_S)
            return cache[k]
        except Exception as e:  # serveur saturé ou délai dépassé : on réessaie
            derniere = e
            print(f"{k}: essai {essai + 1} échoué ({e}), nouvel essai dans {delai} s", file=sys.stderr)
            time.sleep(delai)
            delai *= 2
    raise RuntimeError(f"Marine Regions indisponible pour {k}: {derniere}")


def pays_projet(props):
    """Code pays du projet (alpha-2) d'une entité Marine Regions, ou None si inconnu."""
    if props.get("iso_ter1"):
        return ISO2.get(props["iso_ter1"])
    return TERRITOIRES_SANS_ISO.get(props.get("territory1"))


def juridiction(entites):
    """Résumé des entités d'un point : couche la plus précise qui le contient, pays, revendications concurrentes."""
    res = {"niveau": "aucun", "pays_mr": None, "territoire": None, "souverain": None, "mrgid": None,
           "pol_type": None, "autre_revendication": None}
    for couche in COUCHES:
        candidats = [e for e in entites if e["couche"] == couche]
        if not candidats:
            continue
        principal = next((e for e in candidats if e.get("pol_type") in POL_TYPES_PRINCIPAUX), candidats[0])
        res.update(niveau=NIVEAUX[couche], pays_mr=pays_projet(principal), territoire=principal.get("territory1"),
                   souverain=principal.get("sovereign1"), mrgid=principal.get("mrgid"), pol_type=principal.get("pol_type"))
        autres = {e.get("territory2") or e.get("territory1") for e in candidats if e is not principal}
        autres.discard(principal.get("territory1"))
        autres.discard(None)
        res["autre_revendication"] = " / ".join(sorted(autres)) or None
        return res
    return res


COLONNES = ["ext_key", "nom", "type", "lat", "lon", "pays_zone", "pays_mr", "ecart", "niveau", "territoire", "souverain",
            "mrgid", "pol_type", "autre_revendication", "statut_publication"]


def lignes(lieux, zones, cache, hors_ligne=False, limite=None):
    pays_zone = {z["ext_key"]: z["pays"] for z in zones}
    out = []
    for lieu in sorted((l for l in lieux if l["lat"] is not None), key=lambda l: l["ext_key"])[:limite]:
        entites = interroger(lieu["lat"], lieu["lon"], cache, hors_ligne)
        if entites is None:
            continue
        j = juridiction(entites)
        pz = pays_zone[lieu["zone_key"]]
        out.append({"ext_key": lieu["ext_key"], "nom": lieu["nom"], "type": lieu["type"], "lat": lieu["lat"], "lon": lieu["lon"],
                    "pays_zone": pz, "ecart": "oui" if j["pays_mr"] != pz else "non",
                    "statut_publication": lieu["statut_publication"], **j})
    return out


def ecrire(rows, path=SORTIE):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLONNES)
        w.writeheader()
        w.writerows({k: ("" if v is None else v) for k, v in r.items()} for r in rows)


def resume(rows):
    from collections import Counter
    niveaux = ", ".join(f"{n} {c}" for n, c in sorted(Counter(r["niveau"] for r in rows).items()))
    ecarts = [r for r in rows if r["ecart"] == "oui"]
    lignes_ = [f"{len(rows)} lieux : {niveaux} ; {len(ecarts)} écarts avec zones-points.csv"]
    lignes_ += [f"  {r['ext_key']} ({r['nom']}) : zone {r['pays_zone']}, Marine Regions {r['pays_mr']} ({r['territoire']}, {r['niveau']})"
                for r in ecarts]
    return "\n".join(lignes_)


def main(argv=None):
    sys.path.insert(0, str(ROOT / "etl"))
    import import_points_gps as ipg
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--limite", type=int)
    ap.add_argument("--hors-ligne", action="store_true")
    args = ap.parse_args(argv)
    zones, lieux = ipg.load()
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    avant = len(cache)
    try:
        rows = lignes(lieux, zones, cache, args.hors_ligne, args.limite)
    finally:
        if len(cache) != avant:
            CACHE.parent.mkdir(parents=True, exist_ok=True)
            CACHE.write_text(json.dumps(cache, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    ecrire(rows)
    print(resume(rows))
    print(f"{len(cache) - avant} requêtes, cache {CACHE.relative_to(ROOT)}, sortie {SORTIE.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
