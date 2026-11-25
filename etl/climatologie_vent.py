"""Vent moyen par mois et par case de 2° sur la zone, pour les itinéraires préparés au-delà des prévisions (D040, §3).

Usage : python3 etl/climatologie_vent.py
Source : ICOADS 2° « Enhanced », moyennes mensuelles 1971-2000 (NOAA, libre de réutilisation), par l'ERDDAP de CoastWatch.
La direction vient du vent vectoriel moyen (uwnd, vwnd), la force du vent scalaire moyen (wspd) : une moyenne, pas un maximum.
Réponse gardée dans data/raw/icoads/ ; sortie : data/raw/passages/climatologie-vent.csv (lat, lon du centre de la case).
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
URL = ("https://coastwatch.pfeg.noaa.gov/erddap/griddap/esrlIcoads2gec71_LonPM180.csv?"
       "uwnd[0:1:11][(29):1:(9)][(-87):1:(-57)],vwnd[0:1:11][(29):1:(9)][(-87):1:(-57)],wspd[0:1:11][(29):1:(9)][(-87):1:(-57)]")
NOEUDS = 1.943844  # m/s → nœuds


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
    if not CACHE.exists():
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        # curl plutôt qu'urllib : le Python système de macOS échoue sur certains TLS (voir etl/georef_osm.py)
        CACHE.write_bytes(subprocess.run(["curl", "-sS", "--fail", "-g", "-m", "120", "-A", AGENT, URL], check=True, capture_output=True).stdout)
    lignes = lire(CACHE.read_text(encoding="utf-8"))
    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    with SORTIE.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["lat", "lon", "mois", "direction", "force_nd"])
        w.writerows(lignes)
    print(f"{len(lignes)} lignes ({len({l[:2] for l in lignes})} cases) → {SORTIE.relative_to(RACINE)}")


if __name__ == "__main__":
    main()
