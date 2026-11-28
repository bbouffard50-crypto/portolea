"""Relief et profondeurs du cinéma 3D (D086, docs/CINEMA-3D.md), de Miami au Venezuela.

Source : Terrain Tiles d'AWS (encodage Terrarium, données ouvertes ; attribution sur la page Crédits). Deux archives hébergées
avec les fonds de carte (site/assets/carte/, hors Git, publiées par etl/binaires.py) :
  relief-mer.pmtiles   zooms 0-8 sur tout le cadre des escales, la terre ramenée à 0 m : la couleur de la mer selon sa profondeur
                       (fonds lissés : au nord de 20° N la donnée quadrille les bancs des Bahamas) ;
  relief-terre.pmtiles zooms 5-10 autour des escales, la mer ramenée à 0 m (le bateau reste à flot) et les aiguilles de la donnée
                       retirées : le terrain 3D et l'ombrage des pentes.
Altitudes arrondies au mètre (invisible à l'écran ; le WebP sans perte se compresse alors 4 à 14 fois mieux).

  python3 etl/relief.py liste          # tuiles à prendre, d'après les escales du site (dist/assets/itineraire.json)
  python3 etl/relief.py telecharger    # celles qui manquent dans data/raw/relief/terrarium/ (curl, 4 à la fois ; ≈ 225 Mo)
  python3 etl/relief.py preparer       # jeux mer et terre en WebP dans data/raw/relief/ (Pillow ; ≈ 3 min)
  .venv/bin/python etl/relief.py empaqueter   # les deux archives dans site/assets/carte/ (bibliothèque pmtiles)
"""
import json
import math
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
DOSSIER = RACINE / "data/raw/relief"
BRUT = DOSSIER / "terrarium"
SOURCE = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{}.png"
MARGE = 1.5            # degrés autour des escales pour le cadre de la mer
RAYONS = {5: 0, 6: 0, 7: 1, 8: 1, 9: 1, 10: 2}   # tuiles voisines gardées autour de chaque escale, par zoom (jeu terre)
ZERO = (128, 0, 0)     # 0 m en Terrarium : R × 256 + G + B / 256 − 32768


def tuile(lon, lat, z):
    n = 2 ** z
    r = math.radians(lat)
    return int((lon + 180) / 360 * n), int((1 - math.log(math.tan(r) + 1 / math.cos(r)) / math.pi) / 2 * n)


def listes(lieux):
    """(cadre, tuiles mer, tuiles terre) pour des escales [(lon, lat)] ; tuiles en (z, x, y)."""
    lons, lats = [p[0] for p in lieux], [p[1] for p in lieux]
    cadre = (min(lons) - MARGE, min(lats) - MARGE, max(lons) + MARGE, max(lats) + MARGE)
    mer = set()
    for z in range(9):
        x0, y0 = tuile(cadre[0], cadre[3], z)
        x1, y1 = tuile(cadre[2], cadre[1], z)
        mer.update((z, x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1))
    terre = set()
    for z, r in RAYONS.items():
        for lon, lat in lieux:
            x, y = tuile(lon, lat, z)
            terre.update((z, x + dx, y + dy) for dx in range(-r, r + 1) for dy in range(-r, r + 1))
    return cadre, sorted(mer), sorted(terre)


def liste():
    d = json.loads((RACINE / "dist/assets/itineraire.json").read_text(encoding="utf-8"))
    cadre, mer, terre = listes([(l["lo"], l["la"]) for l in d["lieux"] if l.get("lo") is not None])
    DOSSIER.mkdir(parents=True, exist_ok=True)
    for nom, t in (("mer", mer), ("terre", terre)):
        (DOSSIER / f"{nom}.txt").write_text("".join("%d/%d/%d\n" % c for c in t), encoding="utf-8")
    (DOSSIER / "cadre.json").write_text(json.dumps({"cadre": [round(v, 3) for v in cadre]}) + "\n", encoding="utf-8")
    print(f"mer : {len(mer)} tuiles, terre : {len(terre)} tuiles, cadre {cadre}")


def telecharger():
    voulues = sorted(set((DOSSIER / "mer.txt").read_text().split() + (DOSSIER / "terre.txt").read_text().split()))
    manque = [t for t in voulues if not (BRUT / f"{t}.png").exists()]

    def une(t):   # curl : le Python du système échoue en TLS sur certains serveurs (mémoire du projet)
        cible = BRUT / f"{t}.png"
        cible.parent.mkdir(parents=True, exist_ok=True)
        r = subprocess.run(["curl", "-sf", "--retry", "3", "-A", "Portolea-relief/1.0", "-o", f"{cible}.part", SOURCE.format(t)])
        if r.returncode == 0:
            Path(f"{cible}.part").rename(cible)
        return r.returncode == 0

    with ThreadPoolExecutor(4) as pool:
        echecs = sum(1 for ok in pool.map(une, manque) if not ok)
    print(f"{len(manque) - echecs} tuiles téléchargées, {echecs} échecs, {len(voulues) - len(manque)} déjà là")


def adoucir(im, rayon):
    """Les fonds en mètres, lissés de deux passes de moyenne glissante (ligne puis colonne, sans numpy) : rayon 2 au nord de
    20° N, où la donnée source quadrille les bancs ; 1 ailleurs, qui garde le liseré turquoise des îles volcaniques."""
    from PIL import Image
    w, h = im.size
    r, g = im.getchannel("R").tobytes(), im.getchannel("G").tobytes()
    e = [r[i] * 256 + g[i] for i in range(w * h)]
    ks = range(-rayon, rayon + 1)
    for _ in range(2):
        for ligne in range(h):
            o = ligne * w
            row = e[o:o + w]
            e[o:o + w] = [sum(row[min(max(x + k, 0), w - 1)] for k in ks) / len(ks) for x in range(w)]
        for x in range(w):
            col = e[x::w]
            e[x::w] = [sum(col[min(max(y + k, 0), h - 1)] for k in ks) / len(ks) for y in range(h)]
    v = [min(32768, int(round(x))) for x in e]   # jamais au-dessus de 0 m
    return Image.merge("RGB", (Image.frombytes("L", (w, h), bytes(x >> 8 for x in v)), Image.frombytes("L", (w, h), bytes(x & 255 for x in v)),
                               Image.new("L", (w, h), 0)))


def sans_pics(im):
    """Les aiguilles de la donnée source (un ou deux pixels dressés de centaines de mètres au-dessus de leurs voisins, au bord
    des côtes) ramenées à la médiane de leur voisinage 3 × 3. Le relief réel monte par pentes : il n'est pas touché."""
    from PIL import Image, ImageFilter, ImageMath
    e = ImageMath.lambda_eval(lambda a: a["r"] * 256 + a["g"], r=im.getchannel("R"), g=im.getchannel("G"))
    m = e.filter(ImageFilter.MedianFilter(3))
    f = ImageMath.lambda_eval(lambda a: a["convert"](a["e"] - a["m"] > 120, "I") * a["m"] + a["convert"](a["e"] - a["m"] <= 120, "I") * a["e"], e=e, m=m)
    return Image.merge("RGB", (ImageMath.lambda_eval(lambda a: a["convert"](a["f"] / 256, "L"), f=f),
                               ImageMath.lambda_eval(lambda a: a["convert"](a["f"] & 255, "L"), f=f), Image.new("L", im.size, 0)))


def tuile_preparee(im, z, y, mer):
    """La tuile du jeu mer (terre à 0 m, fonds lissés) ou terre (mer à 0 m, sans aiguilles), au mètre près."""
    from PIL import Image
    im = im.convert("RGB")
    sous_l_eau = im.getchannel("R").point(lambda v: 255 if v < 128 else 0)   # R < 128 : sous le niveau de la mer
    masque = sous_l_eau.point(lambda v: 255 - v) if mer else sous_l_eau
    im = Image.composite(Image.new("RGB", im.size, ZERO), im, masque)
    if mer:
        sud = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (y + 1) / 2 ** z))))   # latitude du bord sud de la tuile
        im = adoucir(im, 2 if sud > 20 else 1)
    else:
        im = sans_pics(im)
    r, g, _ = im.split()
    return Image.merge("RGB", (r, g, Image.new("L", im.size, 0)))


def preparer():
    from PIL import Image
    for jeu in ("mer", "terre"):
        n = octets = 0
        for t in (DOSSIER / f"{jeu}.txt").read_text().split():
            source = BRUT / f"{t}.png"
            if not source.exists():
                continue
            z, _, y = (int(v) for v in t.split("/"))
            cible = DOSSIER / jeu / f"{t}.webp"
            cible.parent.mkdir(parents=True, exist_ok=True)
            tuile_preparee(Image.open(source), z, y, jeu == "mer").save(cible, "WEBP", lossless=True, quality=80, method=4)
            n += 1
            octets += cible.stat().st_size
        print(f"{jeu} : {n} tuiles, {octets / 1e6:.1f} Mo")


def empaqueter():
    from pmtiles.tile import Compression, TileType, zxy_to_tileid
    from pmtiles.writer import Writer
    ouest, sud, est, nord = json.loads((DOSSIER / "cadre.json").read_text())["cadre"]
    for jeu in ("mer", "terre"):
        tuiles = {zxy_to_tileid(int(f.parent.parent.name), int(f.parent.name), int(f.stem)): f.read_bytes() for f in (DOSSIER / jeu).rglob("*.webp")}
        zooms = sorted({int(p.name) for p in (DOSSIER / jeu).iterdir() if p.is_dir()})
        cible = RACINE / f"site/assets/carte/relief-{jeu}.pmtiles"
        with open(cible, "wb") as f:
            w = Writer(f)
            for tid in sorted(tuiles):
                w.write_tile(tid, tuiles[tid])
            w.finalize({"tile_type": TileType.WEBP, "tile_compression": Compression.NONE,
                        "min_lon_e7": int(ouest * 1e7), "min_lat_e7": int(sud * 1e7), "max_lon_e7": int(est * 1e7), "max_lat_e7": int(nord * 1e7),
                        "center_zoom": 8, "center_lon_e7": int((ouest + est) / 2 * 1e7), "center_lat_e7": int((sud + nord) / 2 * 1e7)},
                       {"name": f"Portolea relief {jeu}", "attribution": "Terrain Tiles (Mapzen, AWS) : SRTM, GMTED2010, 3DEP, ETOPO1, NOAA",
                        "description": f"Terrarium, zooms {zooms[0]} à {zooms[-1]}", "encoding": "terrarium"})
        print(f"{cible.relative_to(RACINE)} : {len(tuiles)} tuiles, {cible.stat().st_size / 1e6:.1f} Mo")


if __name__ == "__main__":
    {"liste": liste, "telecharger": telecharger, "preparer": preparer, "empaqueter": empaqueter}[sys.argv[1]]()
