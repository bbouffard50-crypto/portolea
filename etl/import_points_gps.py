"""Import idempotent des lieux du bassin (D101, data/bassins) dans PostGIS.

Sources : data/raw/caraibes/points-gps.csv (649 points) et
georef-guadeloupe-grenadines.csv (escales des guides placées via OSM).

Usage :
  python3 etl/import_points_gps.py --dry-run          # valide et compte, sans base
  DATABASE_URL=postgresql://... python3 etl/import_points_gps.py

Chaque point est rattaché à sa zone (pays › région › archipel › île) via
zones-points.csv. Relancer l'import ne crée pas de doublon : clé = ext_key
(fiche + spot), et une ligne dont le hash source n'a pas changé n'est pas réécrite.
"""
import argparse
import csv
import hashlib
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "etl"))
import bassin  # noqa: E402

B = bassin.courant()  # le bassin des données importées (D101)
RAW = ROOT / B["sources"]["dossier"]
CSV_POINTS = RAW / "points-gps.csv"
CSV_PROVENANCE = RAW / "_provenance/provenance.csv"
CSV_ZONES = RAW / "zones-points.csv"
CSV_GEOREF = RAW / "georef-guadeloupe-grenadines.csv"
CSV_GEOREF_MQ = RAW / "georef-martinique.csv"  # etl/georef_osm.py martinique
CSV_OSM = RAW / "osm-escales.csv"  # etl/escales_osm.py : mouillages, ports et marinas OpenStreetMap absents des guides
CSV_RECLASSEMENT = RAW / "reperes-mouillages.csv"  # etl/escales_osm.py : repères des guides devenus mouillages (mouillage OSM à côté)
DATASET_OSM = "osm"
DATASET = B["sources"]["jeu_points"]
DATASET_GUIDES = B["sources"]["jeu_guides"]

TYPES = {
    "Marina": "port_marina",
    "Port / quai": "port_marina",
    "Point de mouillage publié": "mouillage",
    "Champ de bouées": "mouillage",
    "Chantier": "reparation",
    "Repère de baie / plan d’eau": "mouillage",  # une baie listée comme escale par les guides est un mouillage (25/11/2026)
    "Repère d’île / îlot": "poi",
    "Repère géographique": "poi",
    "Point distinct non confirmé": "poi",
}

PAYS = bassin.noms_pays("fr", list(bassin.par_pays()))  # {code ISO: nom français} des pays de tous les bassins (data/ref/pays.csv)
# D128 : noms de navigation des zones à la place des noms administratifs (« Comitat de Zadar » -> « Zadar ») ; la clé ne change pas
NAVIGATION = json.loads((ROOT / "data/ref/noms-zones-navigation.json").read_text(encoding="utf-8"))["zones"]
NIVEAUX = ("region", "archipel", "ile")  # sous le pays, du plus large au plus précis


def parse_coord(value, axis, ext_key, b=B):
    if value.strip() == "":
        return None
    v = float(value)
    bassin.verifier_position(v if axis == "lat" else None, v if axis == "lon" else None, b, ext_key)
    return v


def zone_chain(z, ext_key, b=B):
    """Liste ordonnée des zones (parent d'abord) ; la dernière est celle du point. Le pays doit être du bassin `b`."""
    pays = z["pays"].strip()
    if pays not in b["pays"]:
        raise ValueError(f"{ext_key}: pays inconnu {pays!r}")
    chain = [{"ext_key": pays, "parent": None, "niveau": "pays", "nom": PAYS[pays], "pays": pays}]
    for niveau in NIVEAUX:
        nom = z[niveau].strip()
        if nom:
            parent = chain[-1]["ext_key"]
            cle = f"{parent}/{niveau}:{nom}"
            cle = NAVIGATION.get(cle, {}).get("fusion", cle)  # « Comitat de Šibenik-Knin » rejoint la Dalmatie du Nord
            chain.append({"ext_key": cle, "parent": parent,
                          "niveau": niveau, "nom": NAVIGATION.get(cle, {}).get("fr", nom), "pays": pays})
    return chain


def build_records(points_rows, provenance_rows, zone_rows, reclassement_rows=(), b=B):
    """`reclassement_rows` : repères (île, point) des guides près desquels OpenStreetMap place un mouillage : type « mouillage »."""
    prov = {(p["fiche"], p["spot"]): p for p in provenance_rows}
    zmap = {(z["fiche"], z["spot"]): z for z in zone_rows}
    recl = {(r["fiche"], r["spot"]): r for r in reclassement_rows}
    zones, records, seen = {}, [], set()
    for row in points_rows:
        key = (row["fiche"], row["spot"])
        ext_key = f"{b['sources']['jeu_points']}/{row['fiche']}/{row['spot']}"
        if ext_key in seen:
            raise ValueError(f"{ext_key}: doublon")
        seen.add(ext_key)
        if row["type"] not in TYPES:
            raise ValueError(f"{ext_key}: type inconnu {row['type']!r}")
        if key not in zmap:
            raise ValueError(f"{ext_key}: zone manquante dans zones-points.csv")
        chain = zone_chain(zmap[key], ext_key, b)
        for z in chain:
            zones.setdefault(z["ext_key"], z)
        lat = parse_coord(row["latitude_wgs84"], "lat", ext_key, b)
        lon = parse_coord(row["longitude_wgs84"], "lon", ext_key, b)
        if (lat is None) != (lon is None):
            raise ValueError(f"{ext_key}: latitude et longitude doivent être toutes deux renseignées ou vides")
        p = prov.get(key, {})
        r = recl.get(key, {})
        raw = "\x1f".join(list(row.values()) + list(p.values()) + list(zmap[key].values()) + list(r.values()))
        note = row["note"] or None
        if r:
            note = f'{note + " · " if note else ""}Mouillage OpenStreetMap {r["osm_id"]} à {r["distance_m"]} m du repère {row["spot"]}'
            lat, lon = parse_coord(r["lat"], "lat", ext_key, b), parse_coord(r["lon"], "lon", ext_key, b)  # le point du mouillage
        records.append({
            "ext_key": ext_key,
            "zone_key": chain[-1]["ext_key"],
            "type": "mouillage" if r else TYPES[row["type"]],
            "sous_type": row["type"],
            "nom": row["spot"],
            "lat": lat,
            "lon": lon,
            "coord_status": "ok" if lat is not None else "nc",
            "note": note,
            "source": (p.get("source") or "").strip() or None,
            "source_hash": hashlib.sha256(raw.encode("utf-8")).hexdigest(),
        })
    return list(zones.values()), records


# Statut du rapprochement OSM -> statut de la coordonnée
COORD_GEOREF = {"auto": "ok", "a_verifier": "approx", "sans_match": "nc"}
# Mots entiers ; « port » suivi d'un tiret est un nom de lieu (Port-Louis), pas un port.
MOTS_PORT = re.compile(r"\b(marina|marine|port(?!-)|quai|quais|chantiers?|boatyard|harbour|dock)\b")  # « Carriacou Marine »
MOTS_MOUILLAGE = re.compile(r"\b(baie|bay|anse|lagon|sound)\b")


def georef_type(escale, osm_nature):
    """Type d'une escale des guides : objet OSM retenu d'abord, puis mots du libellé."""
    label = escale.lower()
    if osm_nature in ("leisure=marina", "harbour=yes"):
        return "port_marina"
    if osm_nature == "natural=bay" or re.search(r"\bmouillage\b", label):
        return "mouillage"
    if MOTS_PORT.search(label):
        return "port_marina"
    if MOTS_MOUILLAGE.search(label):
        return "mouillage"
    return "poi"


def build_georef_records(rows, b=B):
    zones, records, seen = {}, [], set()
    for row in rows:
        ext_key = f"{b['sources']['jeu_guides']}/{row['guide']}/{row['escale']}"
        if ext_key in seen:
            raise ValueError(f"{ext_key}: doublon")
        seen.add(ext_key)
        if row["statut"] not in COORD_GEOREF:
            raise ValueError(f"{ext_key}: statut inconnu {row['statut']!r}")
        chain = zone_chain({**row, "region": row.get("region", "")}, ext_key, b)
        for z in chain:
            zones.setdefault(z["ext_key"], z)
        status = COORD_GEOREF[row["statut"]]
        lat = parse_coord(row["lat"], "lat", ext_key, b) if status != "nc" else None
        lon = parse_coord(row["lon"], "lon", ext_key, b) if status != "nc" else None
        if status != "nc" and (lat is None or lon is None):
            raise ValueError(f"{ext_key}: coordonnées manquantes pour le statut {row['statut']}")
        records.append({
            "ext_key": ext_key,
            "zone_key": chain[-1]["ext_key"],
            "type": row.get("type") or georef_type(row["escale"], row["osm_nature"]),  # Martinique : type tiré du guide
            "sous_type": row["osm_nature"] or None,
            "nom": row["escale"],
            "lat": lat,
            "lon": lon,
            "coord_status": status,
            "note": f"Position OSM à vérifier : {row['osm_nom']}".rstrip(" :") if status == "approx" else None,
            "source": f"OpenStreetMap {row['osm_id']}" if row["osm_id"] and status != "nc" else None,
            "source_hash": hashlib.sha256("\x1f".join(row.values()).encode("utf-8")).hexdigest(),
        })
    return list(zones.values()), records


TYPES_OSM = ("mouillage", "port_marina")


def build_osm_records(rows, zones, b=B):
    """Escales OpenStreetMap (etl/escales_osm.py) : chaque ligne rattachée à une zone déjà connue (`zones` : clés)."""
    records, seen = [], set()
    for row in rows:
        ext_key = f"{DATASET_OSM}/{row['osm_id']}"
        if ext_key in seen:
            raise ValueError(f"{ext_key}: doublon")
        seen.add(ext_key)
        if row["type"] not in TYPES_OSM:
            raise ValueError(f"{ext_key}: type inconnu {row['type']!r}")
        if row["zone_key"] not in zones:
            raise ValueError(f"{ext_key}: zone inconnue {row['zone_key']!r}")
        lat = parse_coord(row["lat"], "lat", ext_key, b)
        lon = parse_coord(row["lon"], "lon", ext_key, b)
        if lat is None or lon is None or not row["nom"].strip():
            raise ValueError(f"{ext_key}: nom et coordonnées obligatoires")
        records.append({
            "ext_key": ext_key,
            "zone_key": row["zone_key"],
            "type": row["type"],
            "sous_type": row["sous_type"] or None,
            "nom": row["nom"].strip(),
            "lat": lat,
            "lon": lon,
            "coord_status": "ok",
            "note": row.get("note") or None,
            "source": f"OpenStreetMap {row['osm_id']}",
            "source_hash": hashlib.sha256("\x1f".join(row.values()).encode("utf-8")).hexdigest(),
        })
    return records


def read_csv(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def load(corr=None):
    """Zones et lieux des sources, corrigés par l'admin (etl/corrections.py) ; `corr` remplace le fichier de corrections."""
    import corrections  # import tardif : corrections.py s'appuie sur ce module

    zones, records = {}, []  # dict : ordre d'insertion conservé, parents d'abord
    for b in bassin.tous():  # chaque bassin lit les fichiers de son dossier (D101) ; un fichier absent ne compte pas
        z, r = load_bassin(b, zones)
        records += r
    return corrections.appliquer(list(zones.values()), records, corrections.lire() if corr is None else corr)


def load_bassin(b, zones):
    """Les lieux d'un bassin, ses zones ajoutées à `zones` : points des guides, repères géoréférencés (georef-*.csv), escales OSM."""
    raw = ROOT / b["sources"]["dossier"]
    lire = lambda nom: read_csv(raw / nom) if (raw / nom).exists() else []  # noqa: E731
    z1, r1 = build_records(lire(CSV_POINTS.name), lire(f"{CSV_PROVENANCE.parent.name}/{CSV_PROVENANCE.name}"),
                           lire(CSV_ZONES.name), lire(CSV_RECLASSEMENT.name), b)
    z2, r2 = build_georef_records([r for p in sorted(raw.glob("georef-*.csv")) for r in read_csv(p)], b)
    for z in z1 + z2:
        zones.setdefault(z["ext_key"], z)
    records = r1 + r2 + build_osm_records(lire(CSV_OSM.name), zones, b)
    for r in records:
        r["bassin"] = b["cle"]  # D114 : le bassin d'un lieu est celui de son dossier source, pas celui de son pays
    return zones, records


INSERT_ZONE = """
INSERT INTO zone (ext_key, parent_id, niveau, nom, pays)
VALUES (%(ext_key)s, (SELECT id FROM zone WHERE ext_key = %(parent)s), %(niveau)s, %(nom)s, %(pays)s)
ON CONFLICT (ext_key) DO NOTHING
"""

UPSERT_PLACE = """
INSERT INTO place (ext_key, zone_id, type, sous_type, nom, geom, coord_status, note, source, source_hash)
VALUES (%(ext_key)s, (SELECT id FROM zone WHERE ext_key = %(zone_key)s), %(type)s, %(sous_type)s, %(nom)s,
        ST_SetSRID(ST_MakePoint(%(lon)s::float8, %(lat)s::float8), 4326),
        %(coord_status)s, %(note)s, %(source)s, %(source_hash)s)
ON CONFLICT (ext_key) DO UPDATE SET
  zone_id = EXCLUDED.zone_id, type = EXCLUDED.type, sous_type = EXCLUDED.sous_type,
  nom = EXCLUDED.nom, geom = EXCLUDED.geom, coord_status = EXCLUDED.coord_status,
  note = EXCLUDED.note, source = EXCLUDED.source, source_hash = EXCLUDED.source_hash,
  updated_at = now()
WHERE place.source_hash IS DISTINCT FROM EXCLUDED.source_hash
RETURNING (xmax = 0) AS inserted
"""


def import_records(conn, zones, records):
    stats = {"inserted": 0, "updated": 0, "unchanged": 0}
    with conn.transaction(), conn.cursor() as cur:
        for z in zones:  # parents avant enfants (ordre de zone_chain)
            cur.execute(INSERT_ZONE, z)
        for r in records:
            cur.execute(UPSERT_PLACE, r)
            res = cur.fetchone()
            stats["unchanged" if res is None else "inserted" if res[0] else "updated"] += 1
    return stats


def summary(zones, records):
    nc = sum(r["coord_status"] == "nc" for r in records)
    approx = sum(r["coord_status"] == "approx" for r in records)
    iles = sum(z["niveau"] == "ile" for z in zones)
    pays = sum(z["niveau"] == "pays" for z in zones)
    return f"{len(records)} lieux, {nc} sans coordonnées, {approx} approximatifs, {pays} pays, {iles} îles"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dry-run", action="store_true", help="valider sans écrire en base")
    args = ap.parse_args(argv)

    zones, records = load()
    print(summary(zones, records))
    if args.dry_run:
        return 0

    import psycopg  # import tardif : le dry-run et les tests n'en ont pas besoin

    url = os.environ.get("DATABASE_URL")
    if not url:
        print("DATABASE_URL manquant", file=sys.stderr)
        return 2
    with psycopg.connect(url) as conn:
        print(import_records(conn, zones, records))
    return 0


if __name__ == "__main__":
    sys.exit(main())
