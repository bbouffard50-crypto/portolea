"""Fréquentation des mouillages : les navires AIS présents dans chaque zone, un instantané par jour (D032).

Usage : python3 etl/frequentation_ais.py positions.ndjson [--emprise OUEST,SUD,EST,NORD] [--source "récepteur Le Marin"]
        python3 etl/frequentation_ais.py --aisstream           écoute aisstream.io 30 min sur chaque bassin (clé : AISSTREAM_CLE)

Entrée : un fichier de positions AIS, une par ligne (JSON), tel que le produit le collecteur du jour : messages bruts
d'aisstream.io (PositionReport), lignes JSON d'AIS-catcher (récepteur local RTL-SDR), ou lignes déjà normalisées
{"mmsi", "lat", "lon", "sog", "t"}. Le collecteur est interchangeable ; le traitement, lui, ne change pas.
Règle « au mouillage » : dernière position du navire dans le polygone de la zone (D026 ; cercle de 250 m autour d'un
simple repère, signalé « approx ») et vitesse ≤ VITESSE_MAX nœud ; sans vitesse reçue, toutes ses positions à moins de
DERIVE_MAX m les unes des autres. Un navire compte une fois (MMSI), même reçu cent fois.
Les messages statiques (type 5 et 24, émis toutes les 6 min environ) donnent le type et les dimensions : joints par MMSI,
ils deviennent une catégorie (voilier, moteur, passagers, pêche, commerce) et une classe de taille (moins de 12 m, 12 à 18 m,
plus de 18 m) ; le nom qu'ils portent n'est jamais lu.
Sortie : data/frequentation/<chemin de la fiche>.json pour chaque zone que l'emprise de collecte couvre (0 navire compris) ;
rien pour les zones hors emprise ou sans polygone, que la fiche présente « sans relevé ». Ni MMSI, ni nom, ni cap, ni route :
des positions arrondies à 10 m, une catégorie et une taille, rien d'autre n'est gardé (données personnelles pour la plaisance).
Si aucune position n'a été reçue, rien n'est écrit : un flux muet n'est pas un mouillage vide.
"""
import argparse
import json
import math
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "site"))
sys.path.insert(0, str(RACINE / "etl"))
import donnees  # noqa: E402
import fiche_auto  # noqa: E402
import geometrie  # noqa: E402
from meteo import FUSEAUX  # noqa: E402

SORTIE = RACINE / "data/frequentation"
VITESSE_MAX = 1.0  # nœuds : au-delà, le navire fait route (à l'ancre, l'évitage et le bruit GPS donnent jusqu'à ~1 nd)
DERIVE_MAX = 50  # m : sans vitesse reçue, des positions plus dispersées trahissent un navire en route
MARGE = 0.5  # degrés autour des escales d'un bassin : le cadre d'écoute (D109)
PORTEE = 30_000  # m : une zone n'est tenue pour couverte que si un navire a été reçu à moins de 30 km (portée d'un récepteur)
PRECISION = 4  # décimales gardées (≈ 10 m) : assez pour placer un point, pas pour suivre quelqu'un
TAILLES = ((12, "petit"), (18, "moyen"), (None, "grand"))  # longueur hors tout, en mètres
POSITIONS = (1, 2, 3, 18, 19)  # types de message AIS de position ; 5 et 24 : données statiques


def _heure(texte):
    """Horodatage ISO (aisstream : « 2026-11-24 14:03:12.1 +0000 UTC » ; AIS-catcher : « 20261124140312 ») → datetime UTC."""
    t = str(texte or "").strip()
    if not t:
        return None
    if t.isdigit() and len(t) == 14:
        return datetime.strptime(t, "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc)
    t = t.replace("T", " ")[:19]
    for forme in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(t, forme).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return None


def categorie(code):
    """Le type de navire AIS (code 0–99) → voilier, moteur, passagers, peche, commerce ; None si inconnu."""
    if code is None:
        return None
    code = int(code)
    if code == 36:
        return "voilier"
    if code == 37:
        return "moteur"
    if code == 30:
        return "peche"
    if 40 <= code <= 49 or 60 <= code <= 69:
        return "passagers"
    if 31 <= code <= 35 or 50 <= code <= 59 or 70 <= code <= 89:
        return "commerce"
    return None


def taille(longueur):
    if not longueur:
        return None
    return next(nom for borne, nom in TAILLES if borne is None or longueur < borne)


def _statique(mmsi, code, avant, arriere):
    longueur = (avant or 0) + (arriere or 0)
    return {"mmsi": mmsi, "statique": True, "type": code if code else None, "longueur": longueur or None}


def normaliser(ligne):
    """Une ligne JSON de l'un des trois formats → position {"mmsi", "lat", "lon", "sog", "t"}, ou données statiques
    {"mmsi", "statique": True, "type", "longueur"} ; None sinon. Le nom du navire n'est pas lu."""
    try:
        o = json.loads(ligne)
    except ValueError:
        return None
    if not isinstance(o, dict):
        return None
    if "MetaData" in o:  # aisstream.io
        m, genre, msg = o["MetaData"], o.get("MessageType"), o.get("Message", {})
        if genre == "ShipStaticData":
            r = msg.get("ShipStaticData", {})
            return _statique(m.get("MMSI"), r.get("Type"), r.get("Dimension", {}).get("A"), r.get("Dimension", {}).get("B"))
        if genre == "StaticDataReport":
            r = msg.get("StaticDataReport", {}).get("ReportB") or {}
            return _statique(m.get("MMSI"), r.get("ShipType"), r.get("Dimension", {}).get("A"), r.get("Dimension", {}).get("B"))
        if genre != "PositionReport":
            return None
        r = msg.get("PositionReport", {})
        p = {"mmsi": m.get("MMSI"), "lat": m.get("latitude"), "lon": m.get("longitude"), "sog": r.get("Sog"), "t": _heure(m.get("time_utc"))}
    elif "class" in o:  # AIS-catcher (sortie JSON)
        if o.get("type") in (5, 24):
            return _statique(o.get("mmsi"), o.get("shiptype"), o.get("to_bow"), o.get("to_stern"))
        if o.get("type") not in POSITIONS:
            return None
        p = {"mmsi": o.get("mmsi"), "lat": o.get("lat"), "lon": o.get("lon"), "sog": o.get("speed"), "t": _heure(o.get("rxtime"))}
    elif o.get("statique"):  # déjà normalisé
        return _statique(o.get("mmsi"), o.get("type"), o.get("longueur"), 0)
    else:
        p = {"mmsi": o.get("mmsi"), "lat": o.get("lat"), "lon": o.get("lon"), "sog": o.get("sog"), "t": _heure(o.get("t"))}
    if p["mmsi"] is None or p["lat"] is None or p["lon"] is None or not (-90 <= p["lat"] <= 90) or not (-180 <= p["lon"] <= 180):
        return None
    if p["sog"] is not None and (p["sog"] < 0 or p["sog"] >= 102.3):  # 102,3 : « vitesse inconnue » du protocole AIS
        p["sog"] = None
    return p


def lire(chemin):
    """(positions dans l'ordre reçu, {mmsi: {"type", "longueur"}}) d'un fichier NDJSON."""
    positions, statiques = [], {}
    with open(chemin, encoding="utf-8") as f:
        for p in (normaliser(l) for l in f if l.strip()):
            if not p:
                continue
            if p.get("statique"):
                s = statiques.setdefault(p["mmsi"], {})
                s.update({k: p[k] for k in ("type", "longueur") if p[k] is not None})
            else:
                positions.append(p)
    return positions, statiques


def dans_anneau(lon, lat, anneau):
    """Le point est dans le polygone fermé (lancer de rayon)."""
    dedans = False
    for i in range(len(anneau) - 1):
        (x1, y1), (x2, y2) = anneau[i], anneau[i + 1]
        if (y1 > lat) != (y2 > lat) and lon < x1 + (lat - y1) * (x2 - x1) / (y2 - y1):
            dedans = not dedans
    return dedans


def dans_zone(lon, lat, forme):
    return any(dans_anneau(lon, lat, a) for a in geometrie.anneaux(forme))


def metres(a, b):
    """Distance approchée entre deux positions (lon, lat), en mètres."""
    dy = (b[1] - a[1]) * 111320
    dx = (b[0] - a[0]) * 111320 * math.cos(math.radians((a[1] + b[1]) / 2))
    return math.hypot(dx, dy)


def par_navire(positions):
    """{mmsi: [positions dans l'ordre du temps]}."""
    navires = {}
    for p in positions:
        navires.setdefault(p["mmsi"], []).append(p)
    for trajet in navires.values():
        trajet.sort(key=lambda p: p["t"] or datetime.min.replace(tzinfo=timezone.utc))
    return navires


def au_mouillage(trajet):
    """Le navire ne fait pas route : dernière vitesse ≤ VITESSE_MAX ; sans vitesse, positions resserrées (DERIVE_MAX)."""
    dernier = trajet[-1]
    if dernier["sog"] is not None:
        return dernier["sog"] <= VITESSE_MAX
    ref = (dernier["lon"], dernier["lat"])
    return all(metres(ref, (p["lon"], p["lat"])) <= DERIVE_MAX for p in trajet)


def se_recouvrent(forme, emprise):
    o, s, e, n = geometrie.emprise(forme)
    return o <= emprise[2] and e >= emprise[0] and s <= emprise[3] and n >= emprise[1]


def releve_zone(forme, navires, statiques):
    """[lon, lat, catégorie, taille] des navires au mouillage dans la zone, un par navire, positions arrondies."""
    points = []
    for mmsi, trajet in navires.items():
        d = trajet[-1]
        if dans_zone(d["lon"], d["lat"], forme) and au_mouillage(trajet):
            s = statiques.get(mmsi, {})
            points.append([round(d["lon"], PRECISION), round(d["lat"], PRECISION), categorie(s.get("type")), taille(s.get("longueur"))])
    return sorted(points, key=lambda p: p[:2])


def secteur(lieu):
    """La zone tracée ou le secteur approximatif du site (geometrie.feature), sinon, pour un simple point, le même cercle de
    250 m autour de ses coordonnées (décision du fondateur, 24/11/2026) : la fiche ne le dessine pas, mais la ligne le dit."""
    forme = geometrie.feature(lieu)
    if forme or lieu.get("lat") is None or lieu.get("lon") is None:
        return forme
    anneau = geometrie.cercle(lieu["lat"], lieu["lon"], geometrie.RAYON_APPROX)
    return {"type": "Feature", "properties": {"genre": "approx"}, "geometry": {"type": "Polygon", "coordinates": [anneau + anneau[:1]]}}


def emprises(lieux):
    """[(ouest, sud, est, nord)] : le cadre des escales de chaque bassin (lieux avec « pays »), élargi de MARGE (D109)."""
    import bassin
    cadres = {}
    for l in lieux:
        cle = bassin.du_lieu(l["pays"], l["lat"], l["lon"])
        # D114 : un bassin qui franchit l'antiméridien (Pacifique) a un cadre de chaque côté, aisstream veut des longitudes -180..180
        cadres.setdefault((cle, l["lon"] < 0 and bassin.charger(cle)["emprise"]["lon"][1] > 180), []).append((l["lon"], l["lat"]))
    return [(min(x for x, _ in c) - MARGE, min(y for _, y in c) - MARGE, max(x for x, _ in c) + MARGE, max(y for _, y in c) + MARGE)
            for c in cadres.values()]


def relever(lieux, positions, emprise, source, statiques=None, fuseaux=FUSEAUX):
    """{ext_key: relevé} pour chaque lieu (dict + "pays") dont la zone est dans l'emprise de collecte (ou l'une d'elles) et à portée d'un récepteur
    (un navire reçu à moins de PORTEE) ; {} si rien n'a été reçu. Sans cette portée constatée, un flux muet sur une île sans
    récepteur donnerait un faux « mouillage vide »."""
    if not positions:
        return {}
    statiques = statiques or {}
    navires = par_navire(positions)
    recus = [(p["lon"], p["lat"]) for p in positions]
    heures = [p["t"] for p in positions if p["t"]]
    fin = max(heures) if heures else datetime.now(timezone.utc)
    fenetre = round((fin - min(heures)).total_seconds() / 60) if heures else None
    releves, cadres = {}, [emprise] if isinstance(emprise[0], (int, float)) else emprise
    for lieu in lieux:
        forme = secteur(lieu)
        if not forme or not any(se_recouvrent(forme, c) for c in cadres):
            continue
        centre = (lieu["lon"], lieu["lat"])
        if not any(metres(centre, r) <= PORTEE for r in recus):
            continue  # dans l'emprise demandée, mais aucun récepteur ne porte jusque-là : pas de relevé plutôt qu'un faux zéro
        points = releve_zone(forme, navires, statiques)
        releves[lieu["ext_key"]] = {"releve": fin.strftime("%Y-%m-%dT%H:%MZ"), "fenetre_min": fenetre, "source": source,
                                    "fuseau": fuseaux.get(lieu.get("pays"), "UTC"), "zone": forme["properties"]["genre"],
                                    "navires": len(points), "positions": points}
    return releves


def fichier(d, lieu):
    """data/frequentation/<chemin de la fiche sans la langue>.json, comme la météo."""
    return d["chemins_lieux"][lieu["ext_key"]].strip("/").split("/", 1)[1] + ".json"


def collecter_aisstream(cle, minutes, cadres, sortie):
    """Écoute aisstream.io (WebSocket, clé gratuite) `minutes` minutes sur les cadres (ouest, sud, est, nord) et écrit les messages bruts dans `sortie`.
    Dépendance facultative : pip install websockets."""
    import asyncio

    import websockets  # noqa: F401  (import tardif : seul le collecteur en a besoin)

    abonnement = {"APIKey": cle, "BoundingBoxes": [[[c[1], c[0]], [c[3], c[2]]] for c in cadres],
                  "FilterMessageTypes": ["PositionReport", "ShipStaticData", "StaticDataReport"]}

    async def ecouter():
        n = 0
        with open(sortie, "w", encoding="utf-8") as f:
            # le serveur met parfois près de 30 s à accepter la connexion : bien plus que les 10 s par défaut
            async with websockets.connect("wss://stream.aisstream.io/v0/stream", open_timeout=90) as ws:
                await ws.send(json.dumps(abonnement))
                fin = asyncio.get_event_loop().time() + minutes * 60
                while asyncio.get_event_loop().time() < fin:
                    try:
                        message = await asyncio.wait_for(ws.recv(), timeout=30)
                    except asyncio.TimeoutError:
                        continue
                    f.write(message.decode() if isinstance(message, bytes) else message)
                    f.write("\n")
                    n += 1
        return n

    return asyncio.run(ecouter())


def cle_aisstream():
    """La clé aisstream.io : variable AISSTREAM_CLE, sinon la ligne AISSTREAM_CLE=… de .env (hors Git), comme videos.py."""
    if os.environ.get("AISSTREAM_CLE"):
        return os.environ["AISSTREAM_CLE"]
    env = RACINE / ".env"
    for ligne in env.read_text(encoding="utf-8").splitlines() if env.exists() else []:
        if ligne.startswith("AISSTREAM_CLE=") and ligne.split("=", 1)[1].strip():
            return ligne.split("=", 1)[1].strip().strip('"')
    sys.exit("Clé absente : ajoutez la ligne AISSTREAM_CLE=… au fichier .env (clé gratuite sur aisstream.io)")


def main():
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("positions", nargs="?", help="fichier NDJSON de positions AIS (aisstream.io, AIS-catcher ou normalisé)")
    a.add_argument("--aisstream", type=int, nargs="?", const=30, metavar="MINUTES", help="collecter d'abord sur aisstream.io, 30 min par défaut (clé dans AISSTREAM_CLE)")
    a.add_argument("--emprise", help="OUEST,SUD,EST,NORD couverts par le collecteur ; défaut : le cadre de chaque bassin (aisstream) ou étendue des positions")
    a.add_argument("--source", help="libellé du collecteur, gardé dans chaque relevé (défaut : aisstream.io ou nom du fichier)")
    args = a.parse_args()
    emprise = tuple(float(x) for x in args.emprise.split(",")) if args.emprise else None
    d = donnees.charger()
    lieux = [dict(l, pays=d["par_cle"][l["zone_key"]]["pays"]) for l in fiche_auto.escales(d, set())]
    if args.aisstream:
        cle = cle_aisstream()
        SORTIE.mkdir(parents=True, exist_ok=True)
        brut = SORTIE / "_positions.ndjson"
        emprise = [emprise] if emprise else emprises(lieux)
        n = collecter_aisstream(cle, args.aisstream, emprise, brut)
        print(f"{n} messages reçus en {args.aisstream} min → {brut.relative_to(RACINE)}")
        args.positions, args.source = str(brut), args.source or "aisstream.io"
    if not args.positions:
        a.error("un fichier de positions ou --aisstream")
    positions, statiques = lire(args.positions)
    if not positions:
        sys.exit("Aucune position AIS reçue : rien n'est écrit (un flux muet n'est pas un mouillage vide).")
    if not emprise:
        emprise = (min(p["lon"] for p in positions), min(p["lat"] for p in positions), max(p["lon"] for p in positions), max(p["lat"] for p in positions))
    releves = relever(lieux, positions, emprise, args.source or Path(args.positions).name, statiques)
    par_cle = {l["ext_key"]: l for l in lieux}
    for cle, r in releves.items():
        cible = SORTIE / fichier(d, par_cle[cle])
        cible.parent.mkdir(parents=True, exist_ok=True)
        cible.write_text(json.dumps(r, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    navires = sum(r["navires"] for r in releves.values())
    print(f"{len(positions)} positions, {len(par_navire(positions))} navires reçus ; {len(releves)} zones couvertes, "
          f"{navires} navires au mouillage → {SORTIE.relative_to(RACINE)}/")


if __name__ == "__main__":
    main()
