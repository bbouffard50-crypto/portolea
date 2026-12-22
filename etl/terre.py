"""Photo de la Terre pour le globe de la carte (/fr/carte/) : NASA Blue Marble Next Generation, domaine public.

Usage : .venv/bin/python etl/terre.py
  Télécharge deux images équirectangulaires de Wikimedia Commons (les serveurs de la NASA coupent la connexion aux robots),
  les projette en Web Mercator et les découpe en tuiles WebP de 256 px, écrites en PMTiles dans site/assets/carte/ :
    terre.pmtiles   la Terre vue de l'espace, relief et fonds marins (Blue Marble Next Generation + topographie + bathymétrie,
                    NASA, domaine public, 3 600 px sur Commons), zooms 0 à 4 (1,5 Mo) ; plus de nuages (D135)
    globe-640.webp, globe-960.webp, globe-ordi-960.webp  la première vue du globe, image fixe montrée avant MapLibre (recette B7)
    etoiles.svg     le ciel étoilé derrière le globe (fond CSS de .m-plan)
  --affiche : refait seulement ces images (et le ciel) à partir de terre.pmtiles.
  La carte vectorielle (etl/fond_carte.py monde, puis les fonds des bassins) se pose dessus en fondu à partir du zoom 4.
Il faut Pillow et pmtiles (.venv). Attribution « NASA » sur la carte et la page Crédits.
"""
import io
import math
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image
from pmtiles.reader import MmapSource, Reader
from pmtiles.tile import Compression, TileType, zxy_to_tileid
from pmtiles.writer import Writer

RACINE = Path(__file__).resolve().parent.parent
SORTIE = RACINE / "site/assets/carte"
COMMONS = "https://upload.wikimedia.org/wikipedia/commons/"
IMAGES = {"terre": (COMMONS + "5/56/Blue_Marble_Next_Generation_%2B_topography_%2B_bathymetry.jpg", 4)}
USER_AGENT = "portolea-etl/0.1"
# Image fixe du globe (page_carte.AFFICHE) : {nom : (distance de la caméra en rayons terrestres, côtés en px)}. MapLibre place la
# caméra à 1,5 fois la hauteur de la carte du point visé ; rayon du globe 512 × 2^zoom / (2π cos 27°) px. Téléphone : zoom 0,8,
# carte de 653 px de haut (rayon 159 px, k = 7,15) ; ordinateur : zoom 2,1, 687 px (rayon 392 px, k = 3,63).
AFFICHES = {"globe": (7.15, (640, 960)), "globe-ordi": (3.63, (960,))}
Image.MAX_IMAGE_PIXELS = None


def mercator(source, zmax):
    """L'image équirectangulaire `source` reprojetée en Web Mercator, carrée, de 256 × 2^zmax pixels de côté."""
    n = 256 * 2 ** zmax
    src = Image.open(source)
    src.draft("RGB", (n, n // 2))  # JPEG : décodé directement à la taille utile
    src = src.convert("RGB").resize((n, n // 2), Image.LANCZOS)
    h = src.height
    res = Image.new("RGB", (n, n))
    for y in range(n):
        lat = math.atan(math.sinh((0.5 - (y + 0.5) / n) * 2 * math.pi))
        sy = min(h - 1, max(0, int((math.pi / 2 - lat) / math.pi * h)))
        res.paste(src.crop((0, sy, n, sy + 1)), (0, y))
    return res


def tuiles(image, zmax):
    """{identifiant PMTiles : WebP} de tous les zooms, du plus fin au plus grossier."""
    res = {}
    for z in range(zmax, -1, -1):
        for x in range(2 ** z):
            for y in range(2 ** z):
                b = io.BytesIO()
                image.crop((x * 256, y * 256, (x + 1) * 256, (y + 1) * 256)).save(b, "WEBP", quality=82, method=4)
                res[zxy_to_tileid(z, x, y)] = b.getvalue()
        if z:
            image = image.resize((image.width // 2, image.height // 2), Image.LANCZOS)
    return res


def ecrire(nom, contenu, zmax):
    cible = SORTIE / f"{nom}.pmtiles"
    lim = int(math.degrees(math.atan(math.sinh(math.pi))) * 1e7)
    with open(cible, "wb") as f:
        w = Writer(f)
        for tid in sorted(contenu):
            w.write_tile(tid, contenu[tid])
        w.finalize({"tile_type": TileType.WEBP, "tile_compression": Compression.NONE,
                    "min_lon_e7": -1800000000, "min_lat_e7": -lim, "max_lon_e7": 1800000000, "max_lat_e7": lim,
                    "center_zoom": 1, "center_lon_e7": 0, "center_lat_e7": 0, "min_zoom": 0, "max_zoom": zmax},
                   {"name": nom, "attribution": "NASA",
                    "description": "NASA Blue Marble Next Generation (domaine public), tuiles Web Mercator WebP"})
    print(f"{cible.relative_to(RACINE)} : zooms 0 à {zmax}, {len(contenu)} tuiles, {cible.stat().st_size / 1e6:.2f} Mo", flush=True)


def planisphere(archive, z):
    """L'image Web Mercator entière du zoom `z` de l'archive PMTiles `archive` (tuiles de 256 px)."""
    n = 2 ** z
    res = Image.new("RGB", (256 * n, 256 * n))
    with open(archive, "rb") as f:
        lire = Reader(MmapSource(f))
        for x in range(n):
            for y in range(n):
                res.paste(Image.open(io.BytesIO(lire.get(z, x, y))).convert("RGB"), (x * 256, y * 256))
    return res


def globe(carte, lon0, lat0, cote, k):
    """La Terre vue de loin comme le globe de MapLibre, centrée sur lon0, lat0 : disque de `cote` px, transparent autour
    (le ciel étoilé de la page se voit), un peu assombri vers le bord comme le globe de MapLibre.
    Vue en perspective, caméra à `k` rayons du centre de la Terre : on voit un peu moins d'un hémisphère."""
    w = carte.width
    px, res = carte.load(), Image.new("RGBA", (cote, cote))
    out = res.load()
    l0, p0 = math.radians(lon0), math.radians(lat0)
    sp, cp = math.sin(p0), math.cos(p0)
    bord = math.sqrt(1 - 1 / k ** 2) / (k - 1 / k)  # tangente de l'angle de vue du bord du disque
    for j in range(cote):
        v = 1 - 2 * (j + 0.5) / cote
        for i in range(cote):
            u = 2 * (i + 0.5) / cote - 1
            r = math.hypot(u, v)
            if r > 1:
                continue
            t = r * bord
            c = math.asin(min(1.0, t * k / math.sqrt(1 + t * t))) - math.atan(t)  # angle au centre de la Terre
            sc, cc = math.sin(c), math.cos(c)
            lat = math.asin(max(-1.0, min(1.0, cc * sp + (v * sc * cp / r if r else 0))))
            lon = l0 + math.atan2(u * sc, r * cp * cc - v * sp * sc)
            x = int(((lon / (2 * math.pi) + 0.5) % 1) * w)
            y = int((0.5 - math.log(math.tan(math.pi / 4 + max(-1.484, min(1.484, lat)) / 2)) / (2 * math.pi)) * w)
            ombre = 1 - 0.55 * r ** 8
            rr, gg, bb = px[x, min(w - 1, max(0, y))]
            out[i, j] = (int(rr * ombre), int(gg * ombre), int(bb * ombre), 255)
    return res


def etoiles(largeur=1600, hauteur=1000, n=220, graine=7):
    """Le ciel : des étoiles clairsemées, déterministes, en SVG léger (fond de .m-plan en CSS)."""
    import random
    al = random.Random(graine)
    points = []
    for _ in range(n):
        x, y = al.uniform(0, largeur), al.uniform(0, hauteur)
        r = al.choice((0.6, 0.8, 1.0, 1.3))
        o = round(al.uniform(0.25, 0.9), 2)
        points.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{r}" opacity="{o}"/>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {largeur} {hauteur}"><g fill="#dfeaf2">'
            + "".join(points) + "</g></svg>")


def affiche():
    """globe-<côté>.webp (téléphone) et globe-ordi-960.webp : la première vue du globe de /fr/carte/ (centre et zooms de
    carte-zones.js), image fixe montrée avant MapLibre. Calculée au double puis réduite : le bord du disque est lissé.
    Et etoiles.svg, le ciel derrière le globe."""
    (SORTIE / "etoiles.svg").write_text(etoiles(), encoding="utf-8")
    carte = planisphere(SORTIE / "terre.pmtiles", 4)
    for nom, (k, cotes) in AFFICHES.items():
        grande = globe(carte, -30, 27, 2 * max(cotes), k)
        for cote in cotes:
            cible = SORTIE / f"{nom}-{cote}.webp"
            grande.resize((cote, cote), Image.LANCZOS).save(cible, "WEBP", quality=70, method=6)
            print(f"{cible.relative_to(RACINE)} : {cible.stat().st_size / 1e3:.0f} ko", flush=True)


if __name__ == "__main__":
    if sys.argv[1:] == ["--affiche"]:  # l'image fixe seule, depuis terre.pmtiles déjà construit
        affiche()
        sys.exit()
    with tempfile.TemporaryDirectory() as dossier:
        for nom, (url, zmax) in IMAGES.items():
            source = Path(dossier) / f"{nom}.jpg"
            subprocess.run(["curl", "-sS", "--fail", "-m", "600", "-A", USER_AGENT, "-o", str(source), url], check=True)
            ecrire(nom, tuiles(mercator(source, zmax), zmax), zmax)
    affiche()
