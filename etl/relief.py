"""Relief et profondeurs du cinéma 3D (D086, docs/CINEMA-3D.md), un jeu par bassin (le monde, 12/2026).

Source : Terrain Tiles d'AWS (encodage Terrarium, données ouvertes ; attribution sur la page Crédits). Archives hébergées
avec les fonds de carte (site/assets/carte/, hors Git, publiées par etl/binaires.py), par bassin (`bs` des escales) :
  relief-mer-<bassin>.pmtiles   zooms 0-8 sur tout le cadre des escales du bassin, la terre ramenée à 0 m : la couleur de la
                       mer selon sa profondeur (fonds lissés : au nord de 20° N la donnée quadrille les bancs des Bahamas) ;
  relief-terre-<bassin>.pmtiles zooms 5-11 autour des escales (le 11, ≈ 75 m par pixel, là où la caméra du cinéma le demande),
                       la mer ramenée à 0 m (le bateau reste à flot) et les aiguilles de la donnée retirées : terrain et ombrage.
relief-mer.pmtiles et relief-terre.pmtiles (les Antilles seules, 11/2026) restent tels quels tant que la production les lit.
Un jeu plus lourd que PARTIE est découpé (Cloudflare Pages refuse les fichiers de plus de 25 Mio) : relief-terre-<bassin>.pmtiles,
puis relief-terre-<bassin>-2.pmtiles…, chacun d'un seul tenant dans l'ordre des numéros PMTiles ; la première archive en porte la
liste dans ses métadonnées (« parties »), que lit le protocole « relief:// » de la page.
Altitudes arrondies au mètre (invisible à l'écran ; le WebP sans perte se compresse alors 4 à 14 fois mieux).

  python3 etl/relief.py liste [itineraire.json]   # tuiles à prendre, par bassin (défaut : dist/assets/itineraire.json)
  python3 etl/relief.py telecharger    # celles qui manquent dans data/raw/relief/terrarium/ (curl, 4 à la fois)
  python3 etl/relief.py preparer       # jeux mer et terre en WebP dans data/raw/relief/ (Pillow)
  .venv/bin/python etl/relief.py empaqueter   # les archives dans site/assets/carte/ (bibliothèque pmtiles)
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
RAYONS = {5: 0, 6: 0, 7: 1, 8: 1, 9: 1, 10: 2, 11: 4}   # tuiles voisines gardées autour de chaque escale, par zoom (jeu terre)
# 11 : 4, la caméra du cinéma (zoom 10,4, pitch 66) demande des tuiles du zoom 11 jusqu'à 4 tuiles du bateau (voyages mesurés, 02/12)
ZERO = (128, 0, 0)     # 0 m en Terrarium : R × 256 + G + B / 256 − 32768
LIMITE = 24_000_000    # octets par archive : Cloudflare Pages refuse les fichiers de plus de 25 Mio
PARTIE = 23_500_000    # tuiles par archive, en octets (le reste : en-tête et répertoires)


def tuile(lon, lat, z):
    n = 2 ** z
    r = math.radians(lat)
    return int((lon + 180) / 360 * n), int((1 - math.log(math.tan(r) + 1 / math.cos(r)) / math.pi) / 2 * n)


def listes(lieux):
    """(cadre, tuiles mer, tuiles terre) pour des escales [(lon, lat)] ; tuiles en (z, x, y). Un bassin à cheval sur
    l'antiméridien (Pacifique) a ses longitudes rendues continues ; les x des tuiles sont repliés modulo 2**z."""
    lons, lats = [p[0] for p in lieux], [p[1] for p in lieux]
    if max(lons) - min(lons) > 180:
        lons = [l + 360 if l < 0 else l for l in lons]
        lieux = list(zip(lons, lats))
    cadre = (min(lons) - MARGE, min(lats) - MARGE, max(lons) + MARGE, max(lats) + MARGE)
    mer = set()
    for z in range(9):
        n = 2 ** z
        x0, y0 = tuile(cadre[0], cadre[3], z)
        x1, y1 = tuile(min(cadre[2], cadre[0] + 360), cadre[1], z)
        mer.update((z, x % n, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1))
    terre = set()
    for z, r in RAYONS.items():
        n = 2 ** z
        for lon, lat in lieux:
            x, y = tuile(lon, lat, z)
            terre.update((z, (x + dx) % n, y + dy) for dx in range(-r, r + 1) for dy in range(-r, r + 1))
    return cadre, sorted(mer), sorted(terre)


def bassins():
    """Les bassins déjà listés : {clé : dossier} (data/raw/relief/<bassin>/)."""
    return {p.parent.name: p.parent for p in sorted(DOSSIER.glob("*/cadre.json"))}


def liste():
    chemin = Path(sys.argv[2]) if len(sys.argv) > 2 else RACINE / "dist/assets/itineraire.json"
    d = json.loads(chemin.read_text(encoding="utf-8"))
    groupes = {}
    for l in d["lieux"]:
        if l.get("lo") is not None:
            groupes.setdefault(l.get("bs") or "antilles", []).append((l["lo"], l["la"]))
    for bassin, pts in sorted(groupes.items()):
        cadre, mer, terre = listes(pts)
        dossier = DOSSIER / bassin
        dossier.mkdir(parents=True, exist_ok=True)
        for nom, t in (("mer", mer), ("terre", terre)):
            (dossier / f"{nom}.txt").write_text("".join("%d/%d/%d\n" % c for c in t), encoding="utf-8")
        (dossier / "cadre.json").write_text(json.dumps({"cadre": [round(v, 3) for v in cadre]}) + "\n", encoding="utf-8")
        print(f"{bassin} : {len(pts)} escales, mer {len(mer)} tuiles, terre {len(terre)} tuiles, cadre {cadre}")


def telecharger():
    voulues = sorted({t for d in bassins().values() for jeu in ("mer", "terre") for t in (d / f"{jeu}.txt").read_text().split()})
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


def sans_pics(im, z=10):
    """Les aiguilles de la donnée source (pixels seuls ou en grappes, dressés de centaines à milliers de mètres au-dessus de leurs
    voisins, au bord des côtes : 12 615 m au sud d'Hispaniola au zoom 11) ramenées à la médiane de leur voisinage 3 × 3, en deux
    passes (une seule laissait le reste des grappes : 1 006 m sur la côte de Sucre). Seuil : 120 m jusqu'au zoom 10, doublé à chaque
    zoom plus grossier, où le pixel et les vraies pentes doublent aussi (à 120 m, le zoom 8 rasait la Pelée de 230 m et Gros Piton
    de 180 m). Le relief réel monte par pentes : il n'est pas touché, les petits îlets non plus."""
    from PIL import Image, ImageFilter, ImageMath
    seuil = 120 * 2 ** max(0, 10 - z)
    e = ImageMath.lambda_eval(lambda a: a["r"] * 256 + a["g"], r=im.getchannel("R"), g=im.getchannel("G"))
    for _ in range(2):
        m = e.filter(ImageFilter.MedianFilter(3))
        e = ImageMath.lambda_eval(lambda a: a["convert"](a["e"] - a["m"] > seuil, "I") * a["m"] + a["convert"](a["e"] - a["m"] <= seuil, "I") * a["e"], e=e, m=m)
    return Image.merge("RGB", (ImageMath.lambda_eval(lambda a: a["convert"](a["e"] / 256, "L"), e=e),
                               ImageMath.lambda_eval(lambda a: a["convert"](a["e"] & 255, "L"), e=e), Image.new("L", im.size, 0)))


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
        im = sans_pics(im, z)
    r, g, _ = im.split()
    return Image.merge("RGB", (r, g, Image.new("L", im.size, 0)))


def preparer():
    from PIL import Image
    dossiers = bassins().values()
    for jeu in ("mer", "terre"):
        n = octets = 0
        for t in sorted({t for d in dossiers for t in (d / f"{jeu}.txt").read_text().split()}):
            source = BRUT / f"{t}.png"
            cible = DOSSIER / jeu / f"{t}.webp"
            if not source.exists() or cible.exists():
                continue
            z, _, y = (int(v) for v in t.split("/"))
            cible.parent.mkdir(parents=True, exist_ok=True)
            tuile_preparee(Image.open(source), z, y, jeu == "mer").save(cible, "WEBP", lossless=True, quality=80, method=4)
            n += 1
            octets += cible.stat().st_size
        print(f"{jeu} : {n} tuiles préparées, {octets / 1e6:.1f} Mo")


def decouper(tuiles, limite=PARTIE):
    """Les tuiles {numéro PMTiles : octets} en parties consécutives dans l'ordre des numéros (courbe de Hilbert, zoom par zoom :
    chaque partie couvre une région d'un seul tenant) dont les contenus distincts tiennent sous `limite` octets (les tuiles
    identiques, la mer à 0 m surtout, ne sont écrites qu'une fois par archive). Rend le numéro de la première tuile de chaque partie."""
    debuts, vus, taille = [], set(), 0
    for tid in sorted(tuiles):
        d = tuiles[tid]
        n = 0 if d in vus else len(d)
        if not debuts or taille + n > limite:
            debuts.append(tid)
            vus, taille, n = set(), 0, len(d)
        vus.add(d)
        taille += n
    return debuts


def sans_plates(tuiles, plate):
    """Sans les tuiles toutes à 0 m (six sur dix du jeu terre) : la page fabrique la tuile plate elle-même, sans requête (et, au
    zoom 11, MapLibre reprend la tuile mère) ; elles coûtaient une requête chacune (jury du 03/12)."""
    return {t: d for t, d in tuiles.items() if d != plate}


def empaqueter():
    from pmtiles.tile import Compression, TileType, tileid_to_zxy, zxy_to_tileid
    from pmtiles.writer import Writer
    carte = RACINE / "site/assets/carte"
    for bassin, dossier in bassins().items():
        ouest, sud, est, nord = json.loads((dossier / "cadre.json").read_text())["cadre"]
        if est > 180:   # bassin à cheval sur l'antiméridien (Pacifique) : des bornes qui restent valides
            ouest, est = -180, 180
        for jeu in ("mer", "terre"):
            liste = [[int(v) for v in t.split("/")] for t in (dossier / f"{jeu}.txt").read_text().split()]   # pas les restes d'un rayon plus grand
            tuiles = {zxy_to_tileid(z, x, y): f.read_bytes() for z, x, y in liste for f in [DOSSIER / jeu / f"{z}/{x}/{y}.webp"] if f.exists()}
            tuiles = sans_plates(tuiles, (carte / "relief-zero.webp").read_bytes())
            debuts = decouper(tuiles)
            noms = [f"relief-{jeu}-{bassin}.pmtiles"] + [f"relief-{jeu}-{bassin}-{i}.pmtiles" for i in range(2, len(debuts) + 1)]
            for vieux in carte.glob(f"relief-{jeu}-{bassin}-*.pmtiles"):   # parties d'un découpage précédent (sinon publiées pour rien)
                vieux.unlink()
            for i, nom in enumerate(noms):
                fin = debuts[i + 1] if i + 1 < len(debuts) else math.inf
                lot = sorted(t for t in tuiles if debuts[i] <= t < fin)
                zooms = (tileid_to_zxy(lot[0])[0], tileid_to_zxy(lot[-1])[0])
                meta = {"name": f"Portolea relief {jeu} {bassin}", "attribution": "Terrain Tiles (Mapzen, AWS) : SRTM, GMTED2010, 3DEP, ETOPO1, NOAA",
                        "description": f"Terrarium, zooms {zooms[0]} à {zooms[1]}" + (f", partie {i + 1} sur {len(noms)}" if len(noms) > 1 else ""),
                        "encoding": "terrarium"}
                if i == 0 and len(noms) > 1:   # la page lit ici où va chaque tuile (protocole « relief:// »)
                    meta["parties"] = [[debuts[k], noms[k]] for k in range(1, len(noms))]
                cible = carte / nom
                with open(cible, "wb") as f:
                    w = Writer(f)
                    for tid in lot:
                        w.write_tile(tid, tuiles[tid])
                    w.finalize({"tile_type": TileType.WEBP, "tile_compression": Compression.NONE,
                                "min_lon_e7": int(ouest * 1e7), "min_lat_e7": int(sud * 1e7), "max_lon_e7": int(est * 1e7), "max_lat_e7": int(nord * 1e7),
                                "center_zoom": 8, "center_lon_e7": int((ouest + est) / 2 * 1e7), "center_lat_e7": int((sud + nord) / 2 * 1e7)}, meta)
                taille = cible.stat().st_size
                print(f"{cible.relative_to(RACINE)} : {len(lot)} tuiles, {taille / 1e6:.1f} Mo")
                if taille >= LIMITE:
                    sys.exit(f"{nom} dépasse {LIMITE / 1e6:.0f} Mo : baisser PARTIE")


if __name__ == "__main__":
    {"liste": liste, "telecharger": telecharger, "preparer": preparer, "empaqueter": empaqueter}[sys.argv[1]]()
