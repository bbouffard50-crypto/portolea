"""Météo marine des escales : vent, houle, mer, température de l'air et de l'eau, sur 6 à 7 jours.

Usage : python3 etl/meteo.py
  Houle et mer : GFS-Wave (WaveWatch III) de la NOAA, grille mondiale de 0,25°, lu dans ses fichiers GRIB2 publics par
  plages d'octets (D111 : la grille de PacIOOS masque la Méditerranée) ; vent à 10 m, air à 2 m et température de surface
  de la mer : GFS (maille de 0,5°) via l'ERDDAP de PacIOOS (Université d'Hawaï), une requête par bassin (D109 : le cadre
  de ses escales). Données libres d'usage et de redistribution, sans garantie.
  Y ajoute le risque de sargasses de la côte la plus proche (etl/sargasses.py, NOAA/AOML), observé la veille.
  Écrit data/meteo/<chemin de la fiche>.json, servi par le site sous /meteo/ (build.py) et lu par lieu.js.
  À relancer après chaque passage du modèle (toutes les 6 h) ; la page signale une prévision trop ancienne.
"""
import csv
import io
import json
import math
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "site"))
import donnees  # noqa: E402
import fiche_auto  # noqa: E402
import grib2  # noqa: E402

SORTIE = RACINE / "data/meteo"
ERDDAP = "https://pae-paha.pacioos.hawaii.edu/erddap/griddap"
GFS_WAVE = "https://noaa-gfs-bdp-pds.s3.amazonaws.com"  # NOAA Open Data Dissemination, sans compte ni quota
AGENT = "PortoleaBot/0.1 (guide nautique ; meteo des escales, 4 fois par jour)"
MAILLE = 0.5  # GFS
MAILLE_VAGUES = 0.25
CHAMPS_VAGUES = {"HTSGW:surface": "Thgt", "SWELL:1 in sequence": "shgt", "SWPER:1 in sequence": "sper", "SWDIR:1 in sequence": "sdir"}
HORIZON = 168  # heures de prévision de houle (7 jours, comme GFS sur PacIOOS)
MARGE = 1.0  # degrés autour des escales d'un bassin : plus que DISTANCE_MAX
DISTANCE_MAX = 60  # km : au-delà, aucune maille de mer n'est assez proche pour parler de l'escale
NOEUDS = 1.943844  # m/s → nœuds
ESSAIS = 5  # téléchargements : un serveur en panne passagère ne fait plus échouer la relève
ECART_TERRE = 1.5  # K : au-dessus, la température de surface varie avec le jour, c'est de la terre

# Fuseau de chaque pays (heure affichée sur la fiche).
FUSEAUX = {
    "FR": "Europe/Paris",  # D109 : Corse et Côte d'Azur
    "AG": "America/Antigua", "AI": "America/Anguilla", "AW": "America/Aruba", "BB": "America/Barbados",
    "BL": "America/St_Barthelemy", "BQ": "America/Kralendijk", "BS": "America/Nassau", "CU": "America/Havana",
    "CW": "America/Curacao", "DM": "America/Dominica", "DO": "America/Santo_Domingo", "GD": "America/Grenada",
    "GP": "America/Guadeloupe", "HT": "America/Port-au-Prince", "JM": "America/Jamaica", "KN": "America/St_Kitts",
    "KY": "America/Cayman", "LC": "America/St_Lucia", "MF": "America/Marigot", "MQ": "America/Martinique",
    "MS": "America/Montserrat", "PA": "America/Panama", "PR": "America/Puerto_Rico", "SX": "America/Lower_Princes", "TC": "America/Grand_Turk",
    "TT": "America/Port_of_Spain", "UM": "America/Port-au-Prince", "US": "America/New_York", "VC": "America/St_Vincent",
    "VE": "America/Caracas", "VG": "America/Tortola", "VI": "America/St_Thomas",
    # D114 : Atlantique, Méditerranée élargie, océan Indien, Pacifique (un fuseau par pays : celui de la côte principale)
    "ES": "Europe/Madrid", "PT": "Europe/Lisbon", "GB": "Europe/London", "IE": "Europe/Dublin", "MA": "Africa/Casablanca",
    "CV": "Atlantic/Cape_Verde", "IT": "Europe/Rome", "TR": "Europe/Istanbul",
    "SC": "Indian/Mahe", "MV": "Indian/Maldives", "MU": "Indian/Mauritius", "RE": "Indian/Reunion", "YT": "Indian/Mayotte",
    "LK": "Asia/Colombo", "ID": "Asia/Makassar",
    "AU": "Australia/Brisbane", "PG": "Pacific/Port_Moresby", "SB": "Pacific/Guadalcanal", "VU": "Pacific/Efate", "NC": "Pacific/Noumea",
    "FJ": "Pacific/Fiji", "TO": "Pacific/Tongatapu", "WS": "Pacific/Apia", "AS": "Pacific/Pago_Pago", "NU": "Pacific/Niue", "CK": "Pacific/Rarotonga",
    # D122 : pays des 600 escales OpenStreetMap
    "GR": "Europe/Athens", "HR": "Europe/Zagreb", "SI": "Europe/Ljubljana", "ME": "Europe/Podgorica", "AL": "Europe/Tirane",
    "CY": "Asia/Nicosia", "TN": "Africa/Tunis", "MT": "Europe/Malta", "MC": "Europe/Monaco", "GI": "Europe/Gibraltar", "GG": "Europe/Guernsey", "JE": "Europe/Jersey",
    "TZ": "Africa/Dar_es_Salaam", "MG": "Indian/Antananarivo", "TH": "Asia/Bangkok", "MY": "Asia/Kuala_Lumpur",
    "NZ": "Pacific/Auckland", "PF": "Pacific/Tahiti",
}


def debut(maintenant):
    """Le pas de 3 h qui précède `maintenant` (les deux modèles ont un pas à 0 h, 3 h, 6 h… UTC)."""
    t = maintenant.astimezone(timezone.utc).replace(minute=0, second=0, microsecond=0)
    return t - timedelta(hours=t.hour % 3)


def cadres(points):
    """Les cadres (sud, nord, ouest, est) des `points` (bassin, lat, lon) de chaque bassin, élargis de MARGE et calés sur la
    maille GFS, en longitudes 0-360 comme les grilles ; un cadre qui coupe le méridien 0 en donne deux."""
    par_bassin = {}
    for b, lat, lon in points:
        par_bassin.setdefault(b, []).append((lat, lon))
    for b, pts in list(par_bassin.items()):  # D114 : un bassin qui franchit l'antiméridien (Pacifique) a un cadre de chaque côté
        if max(p[1] for p in pts) - min(p[1] for p in pts) > 180:
            par_bassin[b] = [p for p in pts if p[1] >= 0]
            par_bassin[(b, "ouest")] = [p for p in pts if p[1] < 0]
    res = []
    for pts in par_bassin.values():
        s = math.floor((min(p[0] for p in pts) - MARGE) / MAILLE) * MAILLE
        n = math.ceil((max(p[0] for p in pts) + MARGE) / MAILLE) * MAILLE
        o = math.floor((min(p[1] for p in pts) - MARGE) / MAILLE) * MAILLE
        e = math.ceil((max(p[1] for p in pts) + MARGE) / MAILLE) * MAILLE
        bandes = [(o % 360, e % 360)] if (o < 0) == (e < 0) else [(o % 360, 360 - MAILLE), (0, e)]
        res += [(s, n, a, z) for a, z in bandes]
    return res


def emprise(cadre):
    """L'emprise ERDDAP « [(sud):(nord)][(ouest):(est)] » d'un cadre."""
    s, n, o, e = cadre
    return f"[({s:g}):({n:g})][({o:g}):({e:g})]"


def emprises(points):
    return [emprise(c) for c in cadres(points)]


def requete_gfs(t0, emprise):
    t = t0.strftime("%Y-%m-%dT%H:%M:%SZ")
    return f"{ERDDAP}/ncep_global.csv?" + ",".join(f"{v}[({t}):1:(last)]{emprise}" for v in ("ugrd10m", "vgrd10m", "tmp2m", "tmpsfc"))


def telecharger(url, octets=None):
    """Le contenu de `url`, ou sa seule plage d'octets `octets` (premier, dernier ou None) ; None si elle n'existe pas (404)."""
    entetes = {"User-Agent": AGENT}
    if octets:
        entetes["Range"] = f"bytes={octets[0]}-{'' if octets[1] is None else octets[1]}"
    # PacIOOS et la NOAA tombent parfois plusieurs minutes (délai dépassé, 503) : 5 essais espacés de 1, 2, 4 puis 8 min.
    for essai in range(ESSAIS):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=entetes), timeout=300) as r:
                return r.read()
        except urllib.error.HTTPError as ex:
            if ex.code == 404:
                return None
            if essai == ESSAIS - 1:
                raise
        except OSError:
            if essai == ESSAIS - 1:
                raise
        time.sleep(60 * 2 ** essai)


def fichier_vagues(cycle, f):
    """Le fichier GRIB2 de l'échéance `f` (heures) du passage `cycle` de GFS-Wave ; l'index est le même nom + « .idx »."""
    return f"{GFS_WAVE}/gfs.{cycle:%Y%m%d}/{cycle:%H}/wave/gridded/gfswave.t{cycle:%H}z.global.0p25.f{f:03d}.grib2"


def echeances(cycle, t0):
    """Les échéances de 3 h en 3 h du passage `cycle` qui couvrent t0 → t0 + HORIZON."""
    f0 = int((t0 - cycle).total_seconds() // 3600)
    return list(range(f0, f0 + HORIZON + 1, 3))


def cycle_vagues(t0):
    """Le passage le plus récent de GFS-Wave (toutes les 6 h, publié 4 à 5 h après) dont la dernière échéance utile est en ligne."""
    cycle = t0.replace(hour=t0.hour - t0.hour % 6)
    for _ in range(4):
        if telecharger(fichier_vagues(cycle, echeances(cycle, t0)[-1]) + ".idx") is not None:
            return cycle
        cycle -= timedelta(hours=6)
    raise RuntimeError("aucun passage GFS-Wave complet en ligne")


def vagues_gfs_wave(t0, cadres_):
    """La houle sur les points de 0,25° des cadres, dans la forme de lire() : {(lat, lon) : {heure : {Thgt, shgt, sper, sdir}}}."""
    cycle = cycle_vagues(t0)
    grille = {}
    for f in echeances(cycle, t0):
        url = fichier_vagues(cycle, f)
        idx = grib2.index(telecharger(url + ".idx").decode("ascii"))
        champs = {nom: grib2.Champ(telecharger(url, idx[cle])) for cle, nom in CHAMPS_VAGUES.items()}
        heure = (cycle + timedelta(hours=f)).strftime("%Y-%m-%dT%H")
        for s, n, o, e in cadres_:
            for i in range(round((n - s) / MAILLE_VAGUES) + 1):
                la = s + i * MAILLE_VAGUES
                for j in range(round((e - o) / MAILLE_VAGUES) + 1):
                    lo = o + j * MAILLE_VAGUES
                    grille.setdefault((la, lo), {})[heure] = {nom: c.valeur(la, lo) for nom, c in champs.items()}
    return grille


def lire(texte):
    """CSV ERDDAP → {(lat, lon) : {heure UTC « AAAA-MM-JJTHH » : {variable : valeur ou None}}}."""
    lignes = csv.reader(io.StringIO(texte))
    entete = next(lignes)
    next(lignes)  # unités
    variables = [v for v in entete if v not in ("time", "depth", "latitude", "longitude")]
    i_t, i_la, i_lo = entete.index("time"), entete.index("latitude"), entete.index("longitude")
    grille = {}
    for l in lignes:
        valeurs = {v: (None if l[entete.index(v)] == "NaN" else float(l[entete.index(v)])) for v in variables}
        grille.setdefault((float(l[i_la]), float(l[i_lo])), {})[l[i_t][:13]] = valeurs
    return grille


def km(lat1, lon1, lat2, lon2):
    x = math.radians(lon2 - lon1) * math.cos(math.radians((lat1 + lat2) / 2))
    return 6371 * math.hypot(x, math.radians(lat2 - lat1))


def mailles_de_mer(lieu, vagues):
    """Les mailles de mer (WaveWatch III y calcule une hauteur) à moins de DISTANCE_MAX, de la plus proche à la plus loin."""
    lon = lieu["lon"] % 360
    proches = []
    for (la, lo), serie in vagues.items():
        if abs(la - lieu["lat"]) > 1 or abs(lo - lon) > 1 or not any(p["Thgt"] is not None for p in serie.values()):
            continue
        dist = km(lieu["lat"], lon, la, lo)
        if dist <= DISTANCE_MAX:
            proches.append((dist, la, lo))
    return sorted(proches)


def temperature_eau(serie):
    """Température de surface GFS en °C, ou None quand la maille est de la terre pour GFS (elle suit alors le jour)."""
    valeurs = [p["tmpsfc"] for p in serie.values() if p.get("tmpsfc") is not None]
    if not valeurs or max(valeurs) - min(valeurs) > ECART_TERRE:
        return None
    return round(valeurs[0] - 273.15, 1)


def vent(u, v):
    """Composantes vers l'est et vers le nord (m/s) → (force en nœuds, direction d'où il vient en degrés)."""
    return round(math.hypot(u, v) * NOEUDS), round(math.degrees(math.atan2(-u, -v))) % 360


def arrondi(x, n=1):
    return None if x is None else round(x, n)


def atmo_de(gfs, la, lo):
    """La série GFS de la maille de houle (la, lo) : la même, ou la plus proche des mailles GFS de 0,5° qui l'entourent."""
    if (la, lo) in gfs:
        return gfs[(la, lo)]
    coins = [(a, o % 360) for a in (math.floor(la / MAILLE) * MAILLE, math.ceil(la / MAILLE) * MAILLE)
             for o in (math.floor(lo / MAILLE) * MAILLE, math.ceil(lo / MAILLE) * MAILLE)]
    proches = sorted((km(la, lo, a, o), a, o) for a, o in coins if (a, o) in gfs)
    return gfs[proches[0][1:]] if proches else {}


def prevision(lieu, pays, vagues, gfs, produite):
    """La prévision d'une escale, ou None si aucune maille de mer n'est assez proche."""
    mer = mailles_de_mer(lieu, vagues)
    if not mer:
        return None
    dist, la, lo = mer[0]
    eau = next((t for _, a, o in mer if (t := temperature_eau(atmo_de(gfs, a, o))) is not None), None)
    atmo, houle = atmo_de(gfs, la, lo), vagues[(la, lo)]
    pas = []
    for t in sorted(atmo):
        a, h = atmo[t], houle.get(t, {})
        if a["ugrd10m"] is None or a["vgrd10m"] is None:
            continue
        force, direction = vent(a["ugrd10m"], a["vgrd10m"])
        pas.append([t, force, direction, arrondi(h.get("shgt")), arrondi(h.get("sper"), 0), arrondi(h.get("sdir"), 0),
                    arrondi(h.get("Thgt")), arrondi(a["tmp2m"] and a["tmp2m"] - 273.15, 0)])
    return {"produite": produite, "fuseau": FUSEAUX[pays], "maille": [la, round((lo + 180) % 360 - 180, 2)], "distance_km": round(dist),
            "eau": eau, "colonnes": ["t", "vent_kt", "vent_dir", "houle_m", "houle_s", "houle_dir", "mer_m", "air_c"],
            "pas": pas}


def fichier(d, lieu):
    """data/meteo/<chemin de la fiche sans la langue>.json : /fr/grenade/carriacou/tyrrel-bay/ → grenade/carriacou/tyrrel-bay.json."""
    return d["chemins_lieux"][lieu["ext_key"]].strip("/").split("/", 1)[1] + ".json"


def main():
    d = donnees.charger()
    t0 = debut(datetime.now(timezone.utc))
    escales = fiche_auto.escales(d, set())
    cadres_ = cadres([(donnees.bassin_du_lieu(d, l), l["lat"], l["lon"]) for l in escales])
    gfs = {}
    for cadre in cadres_:
        gfs.update(lire(telecharger(requete_gfs(t0, emprise(cadre))).decode("latin-1")))
    vagues = vagues_gfs_wave(t0, cadres_)
    produite = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    import sargasses  # importé ici : sargasses.py reprend km() de ce module
    try:
        sarg = sargasses.releves()  # (date d'observation, index) ; une panne de la NOAA ne prive pas de la météo
    except Exception as ex:  # noqa: BLE001
        print(f"Sargasses indisponibles : {ex}")
        sarg = None
    ecrites, sans = set(), []
    for lieu in escales:
        p = prevision(lieu, d["par_cle"][lieu["zone_key"]]["pays"], vagues, gfs, produite)
        if p is None:
            sans.append(lieu["nom"])
            continue
        if sarg and (n := sargasses.niveau(sarg[1], lieu["lat"], lieu["lon"])) is not None:
            p["sargasses"] = {"niveau": n, "observe": sarg[0]}
        cible = SORTIE / fichier(d, lieu)
        cible.parent.mkdir(parents=True, exist_ok=True)
        cible.write_text(json.dumps(p, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        ecrites.add(cible)
    # Servi à part (projet Pages portolea-meteo, PORTOLEA_METEO) : le site, sur un autre domaine, doit pouvoir le lire.
    (SORTIE / "_headers").write_text("/*\n  Access-Control-Allow-Origin: *\n  Cache-Control: public, max-age=600\n", encoding="utf-8")
    # Fiche renommée ou retirée : son ancienne prévision ne doit pas partir en ligne.
    for ancien in set(SORTIE.rglob("*.json")) - ecrites:
        ancien.unlink()
    for dossier in sorted(SORTIE.rglob("*"), reverse=True):
        if dossier.is_dir() and not any(dossier.iterdir()):
            dossier.rmdir()
    print(f"{len(ecrites)} prévisions écrites dans {SORTIE.relative_to(RACINE)}/ (modèle à partir de {t0:%d/%m %H} h UTC)")
    if sans:
        print(f"Sans maille de mer à moins de {DISTANCE_MAX} km : {', '.join(sans)}")


if __name__ == "__main__":
    main()
