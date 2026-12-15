"""Photo de la Terre pour le globe de la carte (/fr/carte/) : NASA Blue Marble Next Generation, domaine public.

Usage : .venv/bin/python etl/terre.py
  Télécharge deux images équirectangulaires de Wikimedia Commons (les serveurs de la NASA coupent la connexion aux robots),
  les projette en Web Mercator et les découpe en tuiles WebP de 256 px, écrites en PMTiles dans site/assets/carte/ :
    terre.pmtiles   la Terre sans nuages, zooms 0 à 4 (1,6 Mo)
    nuages.pmtiles  la Terre avec ses nuages, vue de loin, zooms 0 à 3 (1 Mo)
  La carte vectorielle (etl/fond_carte.py monde, puis les fonds des bassins) se pose dessus en fondu à partir du zoom 4.
Il faut Pillow et pmtiles (.venv). Attribution « NASA » sur la carte et la page Crédits.
"""
import io
import math
import subprocess
import tempfile
from pathlib import Path

from PIL import Image
from pmtiles.tile import Compression, TileType, zxy_to_tileid
from pmtiles.writer import Writer

RACINE = Path(__file__).resolve().parent.parent
SORTIE = RACINE / "site/assets/carte"
COMMONS = "https://upload.wikimedia.org/wikipedia/commons/"
IMAGES = {"terre": (COMMONS + "8/8f/Whole_world_-_land_and_oceans_12000.jpg", 4),
          "nuages": (COMMONS + "6/6b/Land_ocean_ice_cloud_hires.jpg", 3)}
USER_AGENT = "portolea-etl/0.1"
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


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as dossier:
        for nom, (url, zmax) in IMAGES.items():
            source = Path(dossier) / f"{nom}.jpg"
            subprocess.run(["curl", "-sS", "--fail", "-m", "600", "-A", USER_AGENT, "-o", str(source), url], check=True)
            ecrire(nom, tuiles(mercator(source, zmax), zmax), zmax)
