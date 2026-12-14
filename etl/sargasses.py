"""Sargasses : risque d'échouage sur la côte la plus proche de chaque escale, observé par satellite (D104).

Usage : python3 etl/sargasses.py   (bilan par pays, sans rien écrire ; etl/meteo.py l'intègre aux prévisions)
  Source : Sargassum Inundation Risk (SIR) de la NOAA/AOML, mis à jour chaque jour pour toute la côte de l'Atlantique
  tropical, du golfe du Mexique au Brésil (cwcgom.aoml.noaa.gov/SIR). Produit d'un service fédéral américain, libre de
  réutilisation ; attribution demandée (« NOAA/AOML, NOAA CoastWatch, USF ») sur la page Crédits. Expérimental : un
  constat satellite de la veille, pas une prévision. Niveaux : 0 faible, 1 à surveiller, 2 moyen, 3 fort.
"""
import io
import re
import sys
import time
import urllib.request
import zipfile
from datetime import date, timedelta
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "etl"))
from meteo import km  # noqa: E402

SIR = "https://cwcgom.aoml.noaa.gov/SIR/KMZ/sargassum_risk_{:%Y%m%d}.kmz"
AGENT = "PortoleaBot/0.1 (guide nautique ; risque sargasses des escales, 1 fichier par jour)"
JOURS_EN_ARRIERE = 4  # le rapport du jour paraît dans la journée : on prend le plus récent publié
DISTANCE_MAX = 15  # km : au-delà, la côte observée n'est plus celle de l'escale
MAILLE = 0.2  # degrés : cases de l'index spatial
SEGMENT = re.compile(r'name="risk">(-?\d+)</SimpleData>.*?<coordinates>([^<]*)</coordinates>', re.S)


def telecharger(aujourdhui=None):
    """(date d'observation « AAAA-MM-JJ », texte KML) du rapport le plus récent, ou None s'il n'y en a aucun."""
    aujourdhui = aujourdhui or date.today()
    for recul in range(JOURS_EN_ARRIERE):
        jour = aujourdhui - timedelta(days=recul)
        try:
            with urllib.request.urlopen(urllib.request.Request(SIR.format(jour), headers={"User-Agent": AGENT}), timeout=120) as r:
                kmz = r.read()
        except OSError:
            time.sleep(2)
            continue
        with zipfile.ZipFile(io.BytesIO(kmz)) as z:
            nom = next(n for n in z.namelist() if n.endswith(".kml"))
            return jour.isoformat(), z.read(nom).decode("utf-8")
    return None


def lire(kml):
    """Texte KML → index {(case lat, case lon) : [(lat, lon, niveau)]} des sommets du trait de côte."""
    index = {}
    for m in SEGMENT.finditer(kml):
        niveau = int(m.group(1))
        if not 0 <= niveau <= 3:
            continue
        for p in m.group(2).split():
            lon, lat = (float(x) for x in p.split(",")[:2])
            index.setdefault((int(lat // MAILLE), int(lon // MAILLE)), []).append((lat, lon, niveau))
    return index


def niveau(index, lat, lon):
    """Niveau de la côte observée la plus proche de (lat, lon), ou None si aucune n'est à moins de DISTANCE_MAX."""
    ci, cj = int(lat // MAILLE), int(lon // MAILLE)
    meilleur = None
    for i in range(ci - 1, ci + 2):
        for j in range(cj - 1, cj + 2):
            for la, lo, n in index.get((i, j), ()):
                d = km(lat, lon, la, lo)
                if d <= DISTANCE_MAX and (meilleur is None or d < meilleur[0]):
                    meilleur = (d, n)
    return None if meilleur is None else meilleur[1]


def releves():
    """Fonction pour etl/meteo.py : (date d'observation, index), ou None si la NOAA n'a rien publié ces derniers jours."""
    r = telecharger()
    return None if r is None else (r[0], lire(r[1]))


def main():
    sys.path.insert(0, str(RACINE / "site"))
    import donnees
    import fiche_auto
    r = releves()
    if r is None:
        sys.exit(f"Aucun rapport SIR publié ces {JOURS_EN_ARRIERE} derniers jours.")
    observe, index = r
    d = donnees.charger()
    bilan = {}
    for lieu in fiche_auto.escales(d, set()):
        pays = d["par_cle"][lieu["zone_key"]]["pays"]
        bilan.setdefault(pays, [0, 0, 0, 0, 0])[4 if (n := niveau(index, lieu["lat"], lieu["lon"])) is None else n] += 1
    print(f"Rapport du {observe} — par pays : faible, à surveiller, moyen, fort, sans côte observée")
    for pays, c in sorted(bilan.items()):
        print(f"  {pays} {c}")


if __name__ == "__main__":
    main()
