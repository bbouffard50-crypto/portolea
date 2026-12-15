"""Vent moyen par mois et par case de 2° sur les bassins (Antilles, puis les quatre autres de D114, D116), pour les itinéraires préparés au-delà des prévisions (D040, §3).

Usage : python3 etl/climatologie_vent.py
Source : ICOADS 2° « Enhanced », moyennes mensuelles 1971-2000 (NOAA, libre de réutilisation), par l'ERDDAP de CoastWatch
(Antilles, 25/11/2026) ; les autres cadres par l'OPeNDAP de PSL (D116, 15/12/2026 : CoastWatch refusait les connexions), dont
on fait soi-même la moyenne des 30 ans, mois par mois, comme l'ERDDAP (au moins ANNEES_MIN années mesurées).
La direction vient du vent vectoriel moyen (uwnd, vwnd), la force du vent scalaire moyen (wspd) : une moyenne, pas un maximum.
Une réponse par cadre gardée dans data/raw/icoads/ ; sortie : data/raw/passages/climatologie-vent.csv (lat, lon du centre de la case).
"""
import csv
import io
import math
import subprocess
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
CACHE = RACINE / "data/raw/icoads/vent-1971-2000.csv"
SORTIE = RACINE / "data/raw/passages/climatologie-vent.csv"
AGENT = "portolea-etl/0.1"
URL = "https://coastwatch.pfeg.noaa.gov/erddap/griddap/esrlIcoads2gec71_LonPM180.csv?"
# Cadres (nord, sud, ouest, est) en centres de case impairs, longitudes -180..180 : ceux des emprises de data/bassins/, le
# Pacifique coupé à l'antiméridien (ses cases à l'ouest de -145 servent aussi en longitudes continues, au-delà de 180).
CADRES = {"antilles": (29, 9, -87, -57), "atlantique": (61, 13, -35, 3), "mediterranee": (47, 29, -7, 37),
          "ocean-indien": (13, -31, 39, 135), "pacifique-ouest": (25, -49, 109, 179), "pacifique-est": (25, -49, -179, -145)}


def url(cadre):
    n, s, o, e = cadre
    return URL + ",".join(f"{v}[0:1:11][({n}):1:({s})][({o}):1:({e})]" for v in ("uwnd", "vwnd", "wspd"))
NOEUDS = 1.943844  # m/s → nœuds
PSL = "https://psl.noaa.gov/thredds/dodsC/Datasets/icoads/2degree/enh/"
# Mois de janvier 1971 à décembre 2000 dans la série mensuelle de PSL (qui commence en janvier 1800) ; valeurs entières à
# ramener (échelle, décalage) ; 32766 : case sans mesure.
MOIS_1971, MOIS_2000 = (1971 - 1800) * 12, (2001 - 1800) * 12 - 1
ECHELLES = {"uwnd": (0.01, 225.45), "vwnd": (0.01, 225.45), "wspd": (0.01, 327.65)}
ABSENT, ANNEES_MIN = 32766, 3


def _tranches(cadre):
    """Indices (lat, lon) de la grille PSL (lat 89 → -89, lon 1 → 359 par 2°) d'un cadre ; deux tranches de longitude quand
    le cadre coupe le méridien 0."""
    n, s_, o, e = cadre
    lats = ((89 - n) // 2, (89 - s_) // 2)
    o360, e360 = o % 360, e % 360
    lons = [((o360 - 1) // 2, (e360 - 1) // 2)] if o360 <= e360 else [((o360 - 1) // 2, 179), (0, (e360 - 1) // 2)]
    return lats, lons


def lire_psl(textes):
    """[(lat, lon, mois, direction, force)] depuis les réponses ASCII OPeNDAP {variable : texte} d'une tranche : moyenne des
    années mesurées, mois par mois. Une ligne de donnée : « [t][i], v0, v1, … » ; les cartes lat/lon suivent la grille."""
    valeurs, lats, lons = {}, None, None
    for var, texte in textes.items():
        grille = {}
        bloc = texte.split(f"{var}.{var}", 1)[1]
        corps, _, cartes = bloc.partition(f"{var}.time")
        for ligne in corps.splitlines():
            if ligne.startswith("[") and "," in ligne:
                tete, _, reste = ligne.partition(",")
                t, i = (int(x) for x in tete.strip("[]").split("]["))
                grille[(t, i)] = [int(x) for x in reste.split(",")]
        lats = [float(x) for x in cartes.split(f"{var}.lat")[1].splitlines()[1].split(",")]
        lons = [float(x) for x in cartes.split(f"{var}.lon")[1].splitlines()[1].split(",")]
        valeurs[var] = grille
    sortie = []
    echelle = {v: ECHELLES[v] for v in valeurs}
    temps = sorted({t for t, _ in valeurs["uwnd"]})
    for i, lat in enumerate(lats):
        for j, lon in enumerate(lons):
            for mois in range(12):
                somme, n = [0.0, 0.0, 0.0], 0
                for t in temps[mois::12]:
                    brut = [valeurs[v][(t, i)][j] for v in ("uwnd", "vwnd", "wspd")]
                    if ABSENT in brut:
                        continue
                    for k, (v, b) in enumerate(zip(("uwnd", "vwnd", "wspd"), brut)):
                        somme[k] += b * echelle[v][0] + echelle[v][1]
                    n += 1
                if n >= ANNEES_MIN:
                    u, v_, w = (x / n for x in somme)
                    sortie.append((lat, lon - 360 if lon > 180 else lon, mois + 1, provenance(u, v_), round(w * NOEUDS, 1)))
    return sorted(sortie)


def telecharger_psl(cadre):
    """{variable : [textes ASCII des tranches]} du cadre, 1971-2000."""
    (i0, i1), tranches = _tranches(cadre)
    sortie = {}
    for var in ("uwnd", "vwnd", "wspd"):
        sortie[var] = [subprocess.run(["curl", "-sS", "--fail", "-g", "-m", "600", "-A", AGENT,
                                       f"{PSL}{var}.mean.nc.ascii?{var}[{MOIS_1971}:1:{MOIS_2000}][{i0}:1:{i1}][{j0}:1:{j1}]"],
                                      check=True, capture_output=True, text=True).stdout for j0, j1 in tranches]
    return sortie


def provenance(u, v):
    """Direction d'où vient le vent, en degrés, depuis ses composantes vers l'est (u) et vers le nord (v)."""
    return round(math.degrees(math.atan2(-u, -v))) % 360


def lire(texte):
    """[(lat, lon, mois, direction, force en nœuds)] des cases de mer ; l'ERDDAP met les unités en deuxième ligne.
    Les douze dates du jeu (une année fictive, janvier noté 0000-12-30) valent janvier à décembre dans l'ordre."""
    lignes = texte.splitlines()
    rangs = list(csv.DictReader(io.StringIO("\n".join(lignes[:1] + lignes[2:]))))
    mois = {date: n + 1 for n, date in enumerate(sorted({r["time"] for r in rangs}))}
    sortie = []
    for r in rangs:
        if "NaN" in (r["uwnd"], r["vwnd"], r["wspd"]):
            continue
        sortie.append((float(r["latitude"]), float(r["longitude"]), mois[r["time"]],
                       provenance(float(r["uwnd"]), float(r["vwnd"])), round(float(r["wspd"]) * NOEUDS, 1)))
    return sorted(sortie)


def main():
    cases = {}
    for nom, cadre in CADRES.items():
        if nom == "antilles":  # réponse de l'ERDDAP gardée depuis le 25/11/2026
            if not CACHE.exists():
                CACHE.parent.mkdir(parents=True, exist_ok=True)
                # curl plutôt qu'urllib : le Python système de macOS échoue sur certains TLS (voir etl/georef_osm.py)
                CACHE.write_bytes(subprocess.run(["curl", "-sS", "--fail", "-g", "-m", "300", "-A", AGENT, url(cadre)], check=True, capture_output=True).stdout)
            lignes_cadre = lire(CACHE.read_text(encoding="utf-8"))
        else:
            caches = {var: CACHE.with_name(f"psl-{nom}-{var}-{k}.txt") for var in ("uwnd", "vwnd", "wspd") for k in range(len(_tranches(cadre)[1]))}
            if not all(c.exists() for c in caches.values()):
                CACHE.parent.mkdir(parents=True, exist_ok=True)
                for var, textes in telecharger_psl(cadre).items():
                    for k, texte in enumerate(textes):
                        CACHE.with_name(f"psl-{nom}-{var}-{k}.txt").write_text(texte, encoding="utf-8")
            lignes_cadre = [l for k in range(len(_tranches(cadre)[1]))
                            for l in lire_psl({var: CACHE.with_name(f"psl-{nom}-{var}-{k}.txt").read_text(encoding="utf-8") for var in ("uwnd", "vwnd", "wspd")})]
        for ligne in lignes_cadre:
            cases[ligne[:3]] = ligne  # deux cadres qui se touchent (Atlantique, Méditerranée) : une case une fois
    lignes = sorted(cases.values())
    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    with SORTIE.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["lat", "lon", "mois", "direction", "force_nd"])
        w.writerows(lignes)
    print(f"{len(lignes)} lignes ({len({l[:2] for l in lignes})} cases) → {SORTIE.relative_to(RACINE)}")


if __name__ == "__main__":
    main()
