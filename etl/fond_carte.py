"""Fond de carte d'une zone, découpé dans la carte du monde OpenStreetMap que publie Protomaps.

Usage : .venv/bin/python etl/fond_carte.py carriacou [AAAAMMJJ]   une zone de ZONES
        .venv/bin/python etl/fond_carte.py escales [AAAAMMJJ]     toutes les escales qu'aucune archive ne couvre
        .venv/bin/python etl/fond_carte.py refaire AAAAMMJJ [groupe…]   archives de groupe rabotées, redécoupées jusqu'au zoom 15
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
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path

from pmtiles.tile import Compression, deserialize_directory, deserialize_header, find_tile, zxy_to_tileid
from pmtiles.writer import Writer

RACINE = Path(__file__).resolve().parent.parent
SORTIE = RACINE / "site/assets/carte"
REPARTITION = RACINE / "site/contenu/fonds.json"  # {lieu : archive} des escales découpées par groupe
SOURCE = "https://build.protomaps.com/{date}.pmtiles"
USER_AGENT = "portolea-etl/0.1"
# Emprise (ouest, sud, est, nord) et zooms. Carriacou : de Large Island à Union Island, Petite Martinique et PSV inclus.
ZONES = {"carriacou": {"emprise": (-61.58, 12.37, -61.32, 12.63), "zooms": (8, 15)},
         # Carte de l'accueil, de Miami au Venezuela : zoom 7 au plus (2,6 Mo ; le zoom 8 en ajoute 3,2).
         "antilles": {"emprise": (-86.0, 9.0, -58.5, 28.0), "zooms": (0, 7)},
         # Méditerranée (D109, élargie en D114 : Espagne, Baléares, Italie, Turquie, Maroc) : 16 Mo au zoom 7, lue par plages d'octets.
         "mediterranee": {"emprise": (-6.0, 30.0, 37.0, 46.5), "zooms": (0, 7)},
         # D114 : Atlantique (8,6 Mo), océan Indien (7,6 Mo) et Pacifique (10,3 Mo, une emprise de chaque côté de l'antiméridien
         # dans la même archive ; son en-tête annonce alors le monde entier en longitude).
         "atlantique": {"emprise": (-35.0, 14.0, 2.0, 61.0), "zooms": (0, 7)},
         "ocean-indien": {"emprise": (38.0, -30.0, 135.0, 12.0), "zooms": (0, 7)},  # D122 : jusqu'à la Tanzanie
         "pacifique": {"emprises": [(110.0, -48.0, 179.999, 25.0), (-179.999, -48.0, -132.0, 25.0)], "zooms": (0, 7)},  # D122 : Polynésie
         # Carte du monde (globe de /fr/carte/) : la Terre entière jusqu'au zoom 4 (6 Mo ; le zoom 5 en ajoute 9, le 6 encore 30).
         # Au-delà, chaque bassin prend le relais avec son propre fond. La photo de la Terre est faite par etl/terre.py.
         "monde": {"emprise": (-180.0, -85.0, 179.999, 85.0), "zooms": (0, 4)}}
# Escales : les zooms 8 à 12 couvrent tout le groupe et ses abords, les zooms 13 à 15 seulement MARGE autour de chaque escale.
MARGE = 0.06  # degrés, environ 3,5 milles
ABORDS = 0.25  # degrés autour du groupe, pour dézoomer
ZOOM_PROCHE = 13
ZOOM_ESCALES = 15  # la fiche lit l'archive par plages d'octets (carte.js) : seules les tuiles à l'écran sont téléchargées
LIMITE = 24e6  # octets par archive de groupe : Cloudflare Pages refuse les fichiers de plus de 25 Mo
PLAFOND = 11e6  # octets par lancement (marge de 3 Mo comprise) : 8 Mo accordés pour les derniers groupes


RECU = [0]  # octets téléchargés


def lire(url, debut, longueur):
    res = subprocess.run(["curl", "-sS", "--fail", "-m", "60", "-A", USER_AGENT, "-r", f"{debut}-{debut + longueur - 1}", url],
                         capture_output=True, check=True)
    if len(res.stdout) != longueur:
        raise RuntimeError(f"{url} : {len(res.stdout)} octets reçus au lieu de {longueur}")
    RECU[0] += longueur
    return res.stdout


@lru_cache(maxsize=None)
def repertoire(url, debut, longueur):
    """Un répertoire de l'archive, gardé d'une zone à l'autre."""
    return deserialize_directory(lire(url, debut, longueur))


def tuiles(emprise, z):
    """Les tuiles (x, y) du zoom `z` qui recouvrent l'emprise."""
    ouest, sud, est, nord = emprise
    n = 2 ** z

    def tx(lon):
        return int((lon + 180) / 360 * n)

    def ty(lat):
        return int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n)

    return [(x, y) for x in range(tx(ouest), tx(est) + 1) for y in range(ty(nord), ty(sud) + 1)]


def emprise_archive(chemin):
    e = deserialize_header(chemin.read_bytes()[:127])
    return e["min_lon_e7"] / 1e7, e["min_lat_e7"] / 1e7, e["max_lon_e7"] / 1e7, e["max_lat_e7"] / 1e7


def groupes():
    """Escales qu'aucune archive ne couvre encore, réunies par voisinage : {nom: (emprise, [(lon, lat)], [lieu])}."""
    sys.path.insert(0, str(RACINE / "site"))
    import donnees
    d = donnees.charger()
    repartition = json.loads(REPARTITION.read_text(encoding="utf-8")) if REPARTITION.exists() else {}
    # Une archive de groupe ne couvre que ses escales ; une archive de zone (ZONES) couvre tout son intérieur.
    # Le fond de l'accueil (antilles, zoom 7 au plus) couvre tout sans détail : il ne compte pas.
    # Les autres archives (relief, terre, nuages : couches du globe) ne sont pas des fonds : elles ne couvrent rien.
    couvertes = [emprise_archive(p) for p in SORTIE.glob("*.pmtiles") if p.stem in ZONES and ZONES[p.stem]["zooms"][1] >= ZOOM_PROCHE]

    def couverte(l):
        return l["ext_key"] in repartition or any(
            o + MARGE <= l["lon"] <= e - MARGE and s + MARGE <= l["lat"] <= n - MARGE for o, s, e, n in couvertes)

    escales = [l for l in d["lieux"] if l["type"] in ("mouillage", "port_marina") and l["lat"] is not None and not couverte(l)]
    parent = list(range(len(escales)))

    def racine(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i, a in enumerate(escales):
        for j in range(i):
            b = escales[j]
            if abs(a["lat"] - b["lat"]) <= 2 * MARGE and abs(a["lon"] - b["lon"]) <= 2 * MARGE:
                parent[racine(i)] = racine(j)
    membres = {}
    for i, l in enumerate(escales):
        membres.setdefault(racine(i), []).append(l)
    res = {}
    for groupe in sorted(membres.values(), key=lambda g: min(l["ext_key"] for l in g)):
        zones = Counter(d["par_cle"][l["zone_key"]]["nom"] for l in groupe)
        base = nom = donnees.slug(zones.most_common(1)[0][0])
        k = 2
        while nom in res or (SORTIE / f"{nom}.pmtiles").exists():
            nom, k = f"{base}-{k}", k + 1
        lons, lats = [l["lon"] for l in groupe], [l["lat"] for l in groupe]
        res[nom] = ((min(lons) - ABORDS, min(lats) - ABORDS, max(lons) + ABORDS, max(lats) + ABORDS),
                    [(l["lon"], l["lat"]) for l in groupe], [l["ext_key"] for l in groupe])
    return res


def decouper(zone, date, emprise=None, zooms=(8, ZOOM_ESCALES), centres=None):
    url = SOURCE.format(date=date)
    if emprise is None:
        emprise, zooms = ZONES[zone].get("emprises") or ZONES[zone]["emprise"], ZONES[zone]["zooms"]
    emprises = emprise if isinstance(emprise, list) else [emprise]  # plusieurs emprises : de part et d'autre de l'antiméridien (D114)
    emprise = (min(e[0] for e in emprises), min(e[1] for e in emprises), max(e[2] for e in emprises), max(e[3] for e in emprises))
    zmin, zmax = zooms
    entete = deserialize_header(lire(url, 0, 127))

    def trouver(tid):
        """(début, longueur) des données de la tuile dans l'archive, ou None si elle est vide."""
        debut, longueur = entete["root_offset"], entete["root_length"]
        for _ in range(4):
            entree = find_tile(repertoire(url, debut, longueur), tid)
            if entree is None:
                return None
            if entree.run_length > 0:
                return entete["tile_data_offset"] + entree.offset, entree.length
            debut, longueur = entete["leaf_directory_offset"] + entree.offset, entree.length
        return None

    places = {}
    for z in range(zmin, zmax + 1):
        if centres and z >= ZOOM_PROCHE:
            voulues = {t for lon, lat in centres for t in tuiles((lon - MARGE, lat - MARGE, lon + MARGE, lat + MARGE), z)}
        else:
            voulues = {t for e in emprises for t in tuiles(e, z)}
        for x, y in sorted(voulues):
            tid = zxy_to_tileid(z, x, y)
            p = trouver(tid)
            if p:
                places[tid] = p
    if centres:  # zoom le plus fin qui tient sous la limite, 12 au moins : MapLibre agrandit les tuiles au-delà
        while zmax > 12 and sum(l for _, l in set(places.values())) > LIMITE:
            places = {tid: p for tid, p in places.items() if tid < zxy_to_tileid(zmax, 0, 0)}
            zmax -= 1
    uniques = sorted(set(places.values()))
    print(f"{zone} : zooms {zmin} à {zmax}, {len(places)} tuiles, {len(uniques)} distinctes, {sum(l for _, l in uniques) / 1e6:.2f} Mo")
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
    print(f"{cible.relative_to(RACINE)} : {cible.stat().st_size / 1e6:.2f} Mo", flush=True)


if __name__ == "__main__":
    date = sys.argv[2] if len(sys.argv) > 2 else "20261120"
    if sys.argv[1] == "escales":
        repartition = json.loads(REPARTITION.read_text(encoding="utf-8")) if REPARTITION.exists() else {}
        for nom, (emprise, centres, lieux) in groupes().items():
            decouper(nom, date, emprise, centres=centres)
            repartition.update({cle: nom for cle in lieux})
            REPARTITION.write_text(json.dumps(repartition, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
            if RECU[0] > PLAFOND - 3e6:  # marge pour le groupe suivant
                sys.exit(f"Arrêt : {RECU[0] / 1e6:.0f} Mo téléchargés, plafond atteint. Relancer termine les groupes restants.")
        print(f"Téléchargé : {RECU[0] / 1e6:.1f} Mo")
    elif sys.argv[1] == "refaire":  # archives de groupe rabotées sous ZOOM_ESCALES (ou celles nommées), redécoupées
        sys.path.insert(0, str(RACINE / "site"))
        import donnees
        lieux = {l["ext_key"]: l for l in donnees.charger()["lieux"]}
        repartition = json.loads(REPARTITION.read_text(encoding="utf-8"))
        noms = sys.argv[3:] or sorted(n for n in set(repartition.values())
                                      if deserialize_header((SORTIE / f"{n}.pmtiles").read_bytes()[:127])["max_zoom"] < ZOOM_ESCALES)
        for nom in noms:
            centres = [(lieux[k]["lon"], lieux[k]["lat"]) for k, n in repartition.items() if n == nom and lieux.get(k, {}).get("lat") is not None]
            decouper(nom, date, emprise_archive(SORTIE / f"{nom}.pmtiles"), centres=centres)
        print(f"Téléchargé : {RECU[0] / 1e6:.1f} Mo")
    else:
        decouper(sys.argv[1], date)
