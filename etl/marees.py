"""Constantes de marée de chaque escale (D118), tirées du modèle mondial EOT20 (DGFI-TUM, CC BY 4.0, doi 10.17882/79489).

EOT20 donne, sur une grille de 1/8°, l'amplitude et la phase de 17 ondes. Pour chaque escale placée, on prend la maille de mer
la plus proche où les 17 ondes existent (à moins de DISTANCE_MAX km), puis site/assets/maree.js (lancé par node) calcule :
  z0       niveau moyen au-dessus du plus bas niveau prédit sur 19 ans (≈ zéro des cartes) ;
  marnage  la plus grande différence entre une pleine et une basse mer qui se suivent, sur l'année ANNEE.
Sortie : data/marees/constantes.json {ext_key: {c: [[onde, A m, G °]…], z0, marnage, km, fuseau}}.
Les constantes ne changent pas : relancer seulement quand des escales s'ajoutent.

Usage : .cache/venv-marees/bin/python etl/marees.py   (netCDF4 et numpy : python3 -m venv .cache/venv-marees, pip install netCDF4 numpy)
EOT20 : 1,2 Go (la partie « marée océanique » de l'archive SEANOE, par plage d'octets), gardés dans .cache/eot20/.
"""
import io
import json
import math
import subprocess
import sys
import zipfile
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "site"))
sys.path.insert(0, str(RACINE / "etl"))
import donnees  # noqa: E402
import fiche_auto  # noqa: E402
from itineraire_donnees import FUSEAUX, FUSEAUX_ZONES  # noqa: E402

ARCHIVE = "https://www.seanoe.org/data/00683/79489/data/85762.zip"
DEBUT_OCEAN, FIN_ARCHIVE = 1124321562, 2330678792  # octets de « ocean_tides.zip » dans l'archive (liste centrale du zip)
CACHE = RACINE / ".cache/eot20"
SORTIE = RACINE / "data/marees/constantes.json"
DISTANCE_MAX = 30  # km : au-delà, la maille ne représente plus l'escale (fond de baie, lagune, rivière)
ANNEE = 2027
ONDES = {"2n2": "2N2", "j1": "J1", "k1": "K1", "k2": "K2", "m2": "M2", "m4": "M4", "mf": "Mf", "mm": "Mm", "n2": "N2",
         "o1": "O1", "p1": "P1", "q1": "Q1", "s1": "S1", "s2": "S2", "sa": "Sa", "ssa": "Ssa", "t2": "T2"}


class Decale(io.RawIOBase):
    """Le fichier partiel lu comme l'archive entière : les octets avant `base` n'ont pas été téléchargés."""

    def __init__(self, f, base):
        self.f, self.base = f, base
        self.taille = base + f.seek(0, 2)
        f.seek(0)

    def seekable(self):
        return True

    def readable(self):
        return True

    def seek(self, o, w=0):
        p = o if w == 0 else (self.tell() + o if w == 1 else self.taille + o)
        self.f.seek(p - self.base)
        return p

    def tell(self):
        return self.f.tell() + self.base

    def readinto(self, b):
        return self.f.readinto(b)


def fichiers_nc():
    dossier = CACHE / "ocean"
    if not dossier.exists():
        partie = CACHE / "ocean-part.bin"
        if not partie.exists():
            CACHE.mkdir(parents=True, exist_ok=True)
            subprocess.run(["curl", "-sfL", "-r", f"{DEBUT_OCEAN}-{FIN_ARCHIVE}", "-o", str(partie), ARCHIVE], check=True)
        with open(partie, "rb") as f:
            externe = zipfile.ZipFile(io.BufferedReader(Decale(f, DEBUT_OCEAN), 1 << 20))
            with externe.open("ocean_tides.zip") as z, open(CACHE / "ocean_tides.zip", "wb") as sortie:
                while bloc := z.read(1 << 24):
                    sortie.write(bloc)
        zipfile.ZipFile(CACHE / "ocean_tides.zip").extractall(dossier)
    return sorted(f for f in dossier.rglob("*.nc") if not f.name.startswith("._"))  # sans les fichiers « ._ » de macOS


def km(lat1, lon1, lat2, lon2):
    a = math.sin(math.radians(lat2 - lat1) / 2) ** 2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return 12742 * math.asin(math.sqrt(a))


def grilles():
    """{onde: (lat, lon, amplitude m, phase °)} ; les mailles de terre sont masquées (NaN)."""
    import netCDF4
    import numpy as np
    res = {}
    for f in fichiers_nc():
        onde = ONDES.get(f.stem.split("_")[0].lower())
        if not onde:
            continue
        with netCDF4.Dataset(f) as d:
            amp = np.ma.filled(d["amplitude"][:].astype(float), np.nan) / 100   # cm → m
            pha = np.ma.filled(d["phase"][:].astype(float), np.nan)
            res[onde] = (np.array(d["lat"][:]), np.array(d["lon"][:]), amp, pha)
    assert len(res) == 17, sorted(res)
    res["_valide"] = np.all([~np.isnan(x[2]) for x in res.values()], axis=0)  # mailles où les 17 ondes existent
    return res


def maille(g, lat, lon):
    """La maille de mer la plus proche où les 17 ondes existent : (i, j, km) ou None."""
    import numpy as np
    la, lo, _, _ = g["M2"]
    valide = g["_valide"]
    i0, j0 = int(np.abs(la - lat).argmin()), int(np.abs(lo - lon % 360).argmin())
    mieux = None
    for i in range(max(0, i0 - 4), min(len(la), i0 + 5)):
        for j in range(j0 - 4, j0 + 5):
            j %= len(lo)
            if valide[i, j] and (mieux is None or (k := km(lat, lon, la[i], lo[j])) < mieux[2]):
                mieux = (i, j, km(lat, lon, la[i], lo[j]))
    return mieux if mieux and mieux[2] <= DISTANCE_MAX else None


def calculer(constantes):
    """z0 et marnage par node (site/assets/maree.js : le calcul de la fiche, pas une copie)."""
    code = """
require(process.argv[1]);
const M = globalThis.portolea.maree, entree = JSON.parse(require('fs').readFileSync(0)), sortie = {};
const ONDES = Object.keys(M.ONDES), debut = Date.UTC(%d, 0, 1), an = 365 * 864e5, t0 = Date.UTC(2020, 0, 1);
// Termes astronomiques de 19 ans, d'heure en heure, une fois pour tous les lieux : C[k][i] = f·cos(V+u), S[k][i] = f·sin(V+u).
const n = (Date.UTC(2039, 0, 1) - t0) / 36e5, C = ONDES.map(() => new Float64Array(n)), S = ONDES.map(() => new Float64Array(n));
for (let i = 0; i < n; i++) { const t = M.termes(t0 + i * 36e5); ONDES.forEach((k, j) => { C[j][i] = t[k][0]; S[j][i] = t[k][1]; }); }
const a0 = (debut - t0) / 36e5, a1 = a0 + an / 36e5;
for (const [cle, m] of Object.entries(entree)) {
  // Même somme que M.hauteur : A·(cos(V+u)·cos G + sin(V+u)·sin G).
  const ac = [], as = [], idx = [];
  for (const [o, A, G] of m.c) { idx.push(ONDES.indexOf(o)); ac.push(A * Math.cos(G * Math.PI / 180)); as.push(A * Math.sin(G * Math.PI / 180)); }
  const h = new Float64Array(n);
  let bas = Infinity;
  for (let i = 0; i < n; i++) { let x = 0; for (let j = 0; j < idx.length; j++) x += ac[j] * C[idx[j]][i] + as[j] * S[idx[j]][i]; h[i] = x; if (x < bas) bas = x; }
  // Extrêmes de l'année d'heure en heure (au centimètre près) : le plus grand écart entre deux extrêmes qui se suivent.
  let marnage = 0, prec = null;
  for (let i = a0 + 1; i < a1 - 1; i++) if ((h[i] - h[i - 1]) * (h[i + 1] - h[i]) <= 0) { if (prec !== null) marnage = Math.max(marnage, Math.abs(h[i] - prec)); prec = h[i]; }
  sortie[cle] = [Math.round(-bas * 100) / 100, Math.round(marnage * 100) / 100];
}
process.stdout.write(JSON.stringify(sortie));
""" % ANNEE
    r = subprocess.run(["node", "-e", code, str(RACINE / "site/assets/maree.js")], input=json.dumps(constantes),
                       capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


def fuseau(d, lieu):
    z = lieu["zone_key"]
    return next((f for cle, f in FUSEAUX_ZONES.items() if z == cle or z.startswith(cle + "/")), None) or FUSEAUX[d["par_cle"][z]["pays"]]


def main():
    d = donnees.charger()
    g = grilles()
    res, sans = {}, []
    for lieu in fiche_auto.escales(d, set()):
        m = maille(g, lieu["lat"], lieu["lon"])
        if m is None:
            sans.append(lieu["nom"])
            continue
        i, j, dist = m
        res[lieu["ext_key"]] = {"c": [[o, round(float(x[2][i, j]), 4), round(float(x[3][i, j]) % 360, 1)] for o, x in sorted(g.items()) if o != "_valide"],
                                "km": round(dist), "fuseau": fuseau(d, lieu)}
    for k, (z0, marnage) in calculer({k: {"c": v["c"]} for k, v in res.items()}).items():
        res[k]["z0"], res[k]["marnage"] = z0, marnage
    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    SORTIE.write_text(json.dumps(dict(sorted(res.items())), ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"{len(res)} escales avec marée dans {SORTIE.relative_to(RACINE)} ; sans maille de mer à moins de {DISTANCE_MAX} km : {len(sans)}")
    if sans:
        print(", ".join(sans[:40]))


if __name__ == "__main__":
    main()
