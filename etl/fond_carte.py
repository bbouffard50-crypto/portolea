"""Fond de carte d'une zone, découpé dans la carte du monde OpenStreetMap que publie Protomaps.

Usage : .venv/bin/python etl/fond_carte.py carriacou [AAAAMMJJ]
  Lit l'archive quotidienne de build.protomaps.com par requêtes partielles (HTTP Range) : seules les tuiles
  de l'emprise sont téléchargées, puis écrites dans site/assets/carte/<zone>.pmtiles, que le site héberge
  lui-même (CLAUDE.md §4). Les archives quotidiennes sont effacées au bout de quelques jours : prendre une date récente.
Il faut la bibliothèque pmtiles (pip install pmtiles, dans .venv).
Données © contributeurs OpenStreetMap (ODbL), schéma Protomaps : attribution sur la carte et la page Crédits.
"""
import gzip
import json
import math
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path

from pmtiles.tile import Compression, deserialize_directory, deserialize_header, find_tile, zxy_to_tileid
from pmtiles.writer import Writer

RACINE = Path(__file__).resolve().parent.parent
SORTIE = RACINE / "site/assets/carte"
SOURCE = "https://build.protomaps.com/{date}.pmtiles"
USER_AGENT = "nootic-etl/0.1"
# Emprise (ouest, sud, est, nord) et zooms. Carriacou : de Large Island à Union Island, Petite Martinique et PSV inclus.
ZONES = {"carriacou": {"emprise": (-61.58, 12.37, -61.32, 12.63), "zooms": (8, 15)}}


def lire(url, debut, longueur):
    res = subprocess.run(["curl", "-sS", "--fail", "-m", "60", "-A", USER_AGENT, "-r", f"{debut}-{debut + longueur - 1}", url],
                         capture_output=True, check=True)
    if len(res.stdout) != longueur:
        raise RuntimeError(f"{url} : {len(res.stdout)} octets reçus au lieu de {longueur}")
    return res.stdout


def tuiles(emprise, z):
    """Les tuiles (x, y) du zoom `z` qui recouvrent l'emprise."""
    ouest, sud, est, nord = emprise
    n = 2 ** z

    def tx(lon):
        return int((lon + 180) / 360 * n)

    def ty(lat):
        return int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n)

    return [(x, y) for x in range(tx(ouest), tx(est) + 1) for y in range(ty(nord), ty(sud) + 1)]


def decouper(zone, date):
    url = SOURCE.format(date=date)
    emprise, (zmin, zmax) = ZONES[zone]["emprise"], ZONES[zone]["zooms"]
    entete = deserialize_header(lire(url, 0, 127))

    @lru_cache(maxsize=None)
    def repertoire(debut, longueur):
        return deserialize_directory(lire(url, debut, longueur))

    def trouver(tid):
        """(début, longueur) des données de la tuile dans l'archive, ou None si elle est vide."""
        debut, longueur = entete["root_offset"], entete["root_length"]
        for _ in range(4):
            entree = find_tile(repertoire(debut, longueur), tid)
            if entree is None:
                return None
            if entree.run_length > 0:
                return entete["tile_data_offset"] + entree.offset, entree.length
            debut, longueur = entete["leaf_directory_offset"] + entree.offset, entree.length
        return None

    places = {}
    for z in range(zmin, zmax + 1):
        for x, y in tuiles(emprise, z):
            tid = zxy_to_tileid(z, x, y)
            p = trouver(tid)
            if p:
                places[tid] = p
    uniques = sorted(set(places.values()))
    print(f"{zone} : {len(places)} tuiles, {len(uniques)} distinctes, {sum(l for _, l in uniques) / 1e6:.2f} Mo")
    with ThreadPoolExecutor(8) as pool:
        donnees = dict(zip(uniques, pool.map(lambda p: lire(url, *p), uniques)))

    meta = lire(url, entete["metadata_offset"], entete["metadata_length"])
    if entete["internal_compression"] == Compression.GZIP:
        meta = gzip.decompress(meta)
    metadata = json.loads(meta)
    metadata["description"] = f"Extrait {zone} de la carte Protomaps du {date}, zooms {zmin} à {zmax}"
    ouest, sud, est, nord = emprise
    SORTIE.mkdir(parents=True, exist_ok=True)
    cible = SORTIE / f"{zone}.pmtiles"
    with open(cible, "wb") as f:
        w = Writer(f)
        for tid in sorted(places):
            w.write_tile(tid, donnees[places[tid]])
        w.finalize({
            "tile_type": entete["tile_type"], "tile_compression": entete["tile_compression"],
            "min_lon_e7": int(ouest * 1e7), "min_lat_e7": int(sud * 1e7), "max_lon_e7": int(est * 1e7), "max_lat_e7": int(nord * 1e7),
            "center_zoom": 12, "center_lon_e7": int((ouest + est) / 2 * 1e7), "center_lat_e7": int((sud + nord) / 2 * 1e7),
        }, metadata)
    print(f"{cible.relative_to(RACINE)} : {cible.stat().st_size / 1e6:.2f} Mo")


if __name__ == "__main__":
    decouper(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "20261120")
