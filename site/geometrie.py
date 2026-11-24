"""Géométrie d'un lieu (D026) : zone de mouillage tracée par le fondateur (un ou plusieurs polygones), ou secteur
approximatif autour d'un repère."""
import math

RAYON_APPROX = 250  # m : secteur de mouillage non délimité autour d'un repère (bourg, quai, pointe, îlet)


def cercle(lat, lon, rayon_m, n=36):
    """[[lon, lat], …] d'un cercle de `rayon_m` mètres autour du point."""
    dlat = rayon_m / 111320
    dlon = dlat / math.cos(math.radians(lat))
    return [[round(lon + dlon * math.cos(2 * math.pi * i / n), 6), round(lat + dlat * math.sin(2 * math.pi * i / n), 6)] for i in range(n)]


def feature(lieu):
    """Feature GeoJSON du mouillage : sa zone (« zone »), ou un cercle autour d'un simple repère (« approx ») ; sinon None."""
    if lieu.get("zone"):
        anneaux = [a + a[:1] for a in lieu["zone"]]
        geom = {"type": "Polygon", "coordinates": anneaux} if len(anneaux) == 1 else {"type": "MultiPolygon", "coordinates": [[a] for a in anneaux]}
        return {"type": "Feature", "properties": {"genre": "zone"}, "geometry": geom}
    if lieu.get("nature_repere") == "repere" and lieu.get("lat") is not None:
        anneau = cercle(lieu["lat"], lieu["lon"], RAYON_APPROX)
        return {"type": "Feature", "properties": {"genre": "approx"}, "geometry": {"type": "Polygon", "coordinates": [anneau + anneau[:1]]}}
    return None


def anneaux(feature_):
    """Les anneaux fermés d'une Feature Polygon ou MultiPolygon."""
    g = feature_["geometry"]
    return [g["coordinates"][0]] if g["type"] == "Polygon" else [p[0] for p in g["coordinates"]]


def emprise(feature_):
    """(ouest, sud, est, nord) d'une Feature polygone."""
    pts = [p for a in anneaux(feature_) for p in a]
    return min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)


def note_position(lieu):
    """La phrase sous les coordonnées de la fiche, selon ce que le point représente."""
    if lieu.get("zone"):
        return "Centre de la zone de mouillage tracée · repère WGS 84, pas un point d’approche"
    if lieu.get("nature_repere") == "repere":
        return "Repère à proximité (bourg, quai, pointe ou îlet) : secteur de mouillage non délimité, pas un point d’approche"
    return "Repère WGS 84, pas un point d’approche"
