"""taginfo.json (D133) : les tags OpenStreetMap que l'ETL lit, au format Taginfo Projects
(https://wiki.openstreetmap.org/wiki/Taginfo/Projects), publié à la racine du site. Descriptions courtes, en anglais.
Chaque entrée : (clé, valeurs ou None pour « toute valeur », description). Les requêtes Overpass vivent dans
etl/completer_web.py, escales_osm.py, georef_osm.py, points_osm.py, plan_port.py, reglementation.py, sources_reference.py."""
import json
from datetime import datetime, timezone

MARINS = (("anchorage", "Anchorage area: a place is created or confirmed, its category is read"),
          ("mooring", "Mooring buoy or pile: counted around an anchorage"),
          ("anchor_berth", "Anchor berth near an anchorage"),
          ("harbour", "Harbour: a port page is created or confirmed"),
          ("small_craft_facility", "Marina or small craft facility, with its website"),
          ("restricted_area", "Restricted area: anchoring or access bans shown on the place map"),
          ("seabed_area", "Seabed area: holding ground (sand, mud, rock, weed) of an anchorage"),
          ("fairway", "Fairway drawn on the harbour plan"), ("navigation_line", "Leading line drawn on the harbour plan"),
          ("recommended_track", "Recommended track drawn on the harbour plan"), ("light", "Light drawn on the harbour plan"))
BALISES = tuple(f"{genre}_{sorte}" for genre in ("buoy", "beacon") for sorte in ("lateral", "cardinal", "isolated_danger", "safe_water", "special_purpose"))
TAGS = [
    *[("seamark:type", v, d) for v, d in MARINS],
    *[("seamark:type", v, "Buoy or beacon drawn on the harbour plan") for v in BALISES],
    ("seamark:name", None, "Name of a seamark object, when name is missing"),
    ("seamark:harbour:category", None, "Kind of harbour (marina, fishing, commercial…): decides whether a port page is made"),
    ("seamark:anchorage:category", "small_craft", "Anchorage reserved for small craft"),
    ("seamark:mooring:category", ("buoy", "dolphin", "pile"), "Kind of mooring counted at an anchorage"),
    ("seamark:restricted_area:restriction", None, "Which activity is banned (anchoring, entry…)"),
    ("seamark:restricted_area:category", "military", "Military area, shown as access forbidden"),
    ("seamark:seabed_area:surface", None, "Nature of the seabed, shown as holding ground"),
    ("harbour", None, "Harbour tag: a port page is created or confirmed"),
    ("leisure", "marina", "Marina: a port page is created or confirmed; pontoons centre the place"),
    ("leisure", "slipway", "Slipway listed among the services ashore"),
    ("leisure", "nature_reserve", "Nature reserve shown around the place"),
    ("waterway", "boatyard", "Boatyard listed among the services ashore"),
    ("waterway", "dock", "Dock drawn on the harbour plan"),
    ("man_made", ("pier", "breakwater", "groyne", "quay"), "Harbour structure drawn on the harbour plan"),
    ("industrial", "shipyard", "Shipyard listed among the services ashore"),
    ("natural", "beach", "Beach near the anchorage"), ("natural", "bay", "Bay used to place an anchorage by name"),
    ("natural", "cape", "Cape used to place a stop by name"),
    ("place", ("island", "islet", "town", "village", "hamlet", "locality"), "Place used to geocode a stop by name"),
    ("tourism", "viewpoint", "Viewpoint listed among the things to do"), ("tourism", "attraction", "Attraction listed among the things to do"),
    ("tourism", "museum", "Museum listed among the things to do"),
    ("tourism", "information", "Tourist office (information=office), its website is linked"),
    ("information", "office", "Tourist office, its website is linked"),
    ("historic", None, "Historic site listed among the things to do"),
    ("amenity", ("restaurant", "fast_food", "cafe", "bar", "pub"), "Food and drink ashore"),
    ("amenity", ("fuel", "drinking_water", "water_point", "toilets", "shower", "harbourmaster"), "Services ashore and on the harbour plan"),
    ("amenity", ("pharmacy", "bank", "atm", "marketplace", "ferry_terminal"), "Services ashore"),
    ("amenity", "dive_centre", "Dive centre, its website is linked"),
    ("shop", ("supermarket", "convenience", "general", "greengrocer", "bakery", "laundry"), "Shops ashore"),
    ("shop", ("boat", "chandler"), "Chandlery ashore"), ("shop", "scuba_diving", "Dive shop, its website is linked"),
    ("office", None, "Offices around a harbour, for the services list"), ("craft", None, "Craftsmen around a harbour, for the services list"),
    ("boundary", "protected_area", "Protected area shown around the place"),
    ("protect_class", None, "Protection class: classes 5 and 98 are left out"), ("protection_title", None, "Title of the protected area"),
    ("route", "hiking", "Hiking route listed among the things to do"),
    ("name", None, "Name of the object"), ("website", None, "Website of a marina, dive centre or tourist office"),
    ("contact:website", None, "Website, when website is missing"),
    ("source", None, "Source of a restricted area (decree, notice to mariners), shown with it"),
    ("disused", None, "Disused object: left out"), ("abandoned", None, "Abandoned object: left out"),
]


def entrees():
    out = []
    for cle, valeurs, description in TAGS:
        for v in (valeurs if isinstance(valeurs, tuple) else (valeurs,)):
            out.append({"key": cle, **({"value": v} if v else {}), "object_types": ["node", "way", "area", "relation"], "description": description})
    return out


def document(site_url, date=None):
    date = date or datetime.now(timezone.utc)
    return json.dumps({
        "data_format": 1, "data_url": f"{site_url}/taginfo.json", "data_updated": date.strftime("%Y%m%dT%H%M%SZ"),
        "project": {
            "name": "Portolea", "description": "Free worldwide cruising guide: anchorages, harbours and marinas. "
            "OpenStreetMap places, seamarks and services ashore feed the place pages and the harbour plans.",
            "project_url": f"{site_url}/", "doc_url": f"{site_url}/fr/credits/", "icon_url": f"{site_url}/assets/marque/icone-192.png",
            "contact_name": "Portolea", "contact_email": "benoit@portolea.com", "keywords": ["sailing", "anchorage", "marina", "harbour", "seamark"]},
        "tags": entrees()}, ensure_ascii=False, indent=1)
