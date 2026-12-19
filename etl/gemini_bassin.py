"""Lieux d'un nouveau bassin tirés des fichiers Gemini du fondateur (format docs/structure-iles-ports-mouillages.json), D109.

Usage : python3 etl/gemini_bassin.py [--bassin <slug>] georef-corse-cote-azur.csv osm.json fichier.json[:zone] …
  Écrit data/raw/<dossier du bassin>/<sortie> au format des georef-*.csv, que l'import lit. Chaque lieu est rapproché de
  l'objet OpenStreetMap de même nature (réponse Overpass `osm.json` : marinas, ports, mouillages, baies, plages) à moins de
  PROCHE m qui porte un mot de son nom (un port peut aussi tomber sur une marina sans nom) : la position est alors « vérifiée »
  (statut auto) ; sinon elle reste celle de Gemini, « à vérifier » (approx), avec l'objet le plus proche en commentaire.
  La position gardée est toujours celle du fichier : le centre d'une baie OSM n'est pas un meilleur repère.
  `:zone` : ne garder que la zone de ce nom dans un fichier qui en a plusieurs (« Côte d'Azur & Provence »).
Les faits des fiches (abri, fond, services, VHF…), réponses d'IA sans source, vont avec `--faits` dans la file des
propositions de l'agent (attributs-ia.csv, attributs-ports-ia.csv), source « gemini », relu vide : affichés « à confirmer »
(décision du fondateur, 15/12/2026) et jamais acceptés d'office (accepter_tout, accepter_ports). Chaque valeur passe par
completer_ia.verifier (référentiel) ; relancer remplace les lignes « gemini » de ces lieux, sans toucher aux autres.
Les textes (texte_mouillage, texte_terre) ne sont pas repris.
"""
import csv
import hashlib
import json
import math
import re
import sys
import time
import unicodedata
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bassin  # noqa: E402

PROCHE = 300  # m
LOIN = 1500  # m : un objet OSM de même nom jusque-là donne sa position au lieu (D114)
RAYON_OSM = 2500  # m autour de chaque lieu Gemini : les objets OSM candidats au rapprochement (--osm)
PAQUET_OSM = 8  # lieux par requête Overpass
# Le serveur principal d'Overpass sature souvent (502 « at capacity ») : son miroir z. répond, il passe en premier.
MIROIRS_OSM = ["https://overpass.private.coffee/api/interpreter",  # seul à répondre le 17/12 (mail.ru en 504, z. et principal coupés)
               "https://maps.mail.ru/osm/tools/overpass/api/interpreter",  # miroir planète à jour, seul à répondre le 15/12
               "https://z.overpass-api.de/api/interpreter", "https://overpass-api.de/api/interpreter"]
COLONNES = ["guide", "section", "escale", "pays", "region", "archipel", "ile", "statut", "type", "osm_nom", "osm_nature", "osm_id",
            "lat", "lon", "autres_candidats"]
# Île ou archipel nommés entre parenthèses dans le nom d'un lieu : (archipel, île)
ILES = {"Porquerolles": ("Îles d’Hyères", "Porquerolles"), "Port-Cros": ("Îles d’Hyères", "Port-Cros"), "Lérins": ("Îles de Lérins", "")}
REGIONS = {"Côte d'Azur & Provence": "Provence-Alpes-Côte d’Azur"}
# Nom de zone Gemini -> « guide » des lieux : il entre dans leur clé (ext_key), qui ne doit pas changer avec le nom du fichier.
GUIDES = {"Corse": "corse", "Côte d'Azur & Provence": "provence-cote-d-azur"}  # nom de zone Gemini -> région (nom officiel, Wikidata)
NATURES = {"port_marina": ("leisure=marina", "harbour", "seamark:type=harbour"),
           "mouillage": ("seamark:type=anchorage", "seamark:type=mooring", "natural=bay", "natural=beach")}


def guide(zone_nom):
    """Le « guide » (segment de la clé des lieux) d'une zone Gemini : la table GUIDES, sinon le nom de la zone en minuscules sans accents."""
    if zone_nom in GUIDES:
        return GUIDES[zone_nom]
    t = unicodedata.normalize("NFKD", zone_nom).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


def distance(a, b, c, d):
    p1, p2 = math.radians(a), math.radians(c)
    h = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(d - b) / 2) ** 2
    return 2 * 6371000 * math.asin(math.sqrt(h))


def nature(tags):
    """La nature OSM d'un objet, telle que les georef-*.csv l'écrivent (« leisure=marina »)."""
    for cle in ("leisure", "seamark:type", "natural"):
        if cle in tags:
            return f"{cle}={tags[cle]}"
    return f"harbour={tags['harbour']}" if "harbour" in tags else ""


def objets_osm(reponse):
    res = []
    for el in reponse["elements"]:
        c = el.get("center") or el
        if "lat" in c:
            tags = el.get("tags", {})
            res.append({"id": f"{el['type'][0]}{el['id']}", "nom": tags.get("name", ""), "nature": nature(tags), "lat": c["lat"], "lon": c["lon"]})
    return res


GENERIQUES = {"port", "ports", "plaisance", "plage", "anse", "baie", "cala", "golfe", "rade", "de", "du", "des", "la", "le", "les", "l",
              "d", "di", "vieux", "marina", "ile", "iles", "et", "en", "sur", "mer", "base", "nautique", "peche"}


def mots(nom):
    t = unicodedata.normalize("NFKD", nom).encode("ascii", "ignore").decode().lower()
    return {m for m in re.split(r"[^a-z0-9]+", t) if len(m) > 2 and m not in GENERIQUES}


def rapprocher(lieu, objets):
    """(objet OSM, distance en m, vérifié) : l'objet de même nature à moins de PROCHE m qui partage un mot du nom (pour un
    port, une marina ou un port sans nom propre convient aussi) ; à défaut, le plus proche, non vérifié. (None, None, False) sans objet."""
    voulues = NATURES[lieu["type"]]
    proches = sorted(((distance(lieu["lat"], lieu["lon"], o["lat"], o["lon"]), o) for o in objets if o["nature"].startswith(voulues)),
                     key=lambda x: x[0])
    if not proches:
        return None, None, False
    noms = mots(lieu["nom"])
    for d, o in proches:
        if d > PROCHE:
            break
        if noms & mots(o["nom"]) or (lieu["type"] == "port_marina" and not mots(o["nom"])):  # « Vieux Port », « Port de plaisance »
            return o, d, True
    for d, o in proches:  # D114 : un objet de même nom jusqu'à LOIN m : la position Gemini (deux décimales) est moins bonne que la sienne
        if d > LOIN:
            break
        if noms & mots(o["nom"]):
            return o, d, "deplace"
    d, o = proches[0]
    return o, d, False


def zone_du_lieu(x, zone):
    """(région, archipel, île, nom nettoyé) : la Corse est une île ; ailleurs la région, et l'île citée entre parenthèses.
    Un lieu converti d'un GeoJSON (gemini_geojson.py, D114) porte déjà sa région, son archipel et son île."""
    if isinstance(x, str):
        x = {"nom": x}
    nom = x["nom"]
    if "region" in x:
        return x.get("region", ""), x.get("archipel", ""), x.get("ile", ""), nom
    if zone["nom"] == "Corse":
        return "", "", "Corse", nom
    region, archipel, ile = REGIONS.get(zone["nom"], zone["nom"]), "", ""
    m = re.search(r"\s*\((?:Île de |Îles de |Îles )?([^)]+)\)$", nom)
    if m and any(k in m.group(1) for k in ILES):
        archipel, ile = next(v for k, v in ILES.items() if k in m.group(1))
        nom = nom[:m.start()]
    return region, archipel, ile, nom


def lignes(fichier, filtre, objets):
    j = json.loads(Path(fichier).read_text(encoding="utf-8"))
    paquets = [(j["zone"], j["places"])] if "places" in j else [(z["zone"], z["places"]) for z in j["zones"]]
    for zone, lieux in paquets:
        if filtre and zone["nom"] != filtre:
            continue
        for x in lieux:
            region, archipel, ile, nom = zone_du_lieu(x, zone)
            lieu = {"type": x["type"], "lat": float(x["lat"]), "lon": float(x["lon"]), "nom": f'{x["nom"]} {x.get("autres_noms") or ""}'}
            o, d, verifie = rapprocher(lieu, objets)
            if verifie == "deplace":  # la position devient celle de l'objet OSM de même nom
                note, lieu["lat"], lieu["lon"] = f"position prise sur l'objet OSM de même nom, à {d:.0f} m de celle du fichier", o["lat"], o["lon"]
            else:
                note = "" if verifie or not o else f"plus proche objet OSM à {d:.0f} m : {o['nom'] or 'sans nom'} ({o['nature']})"
            yield {"guide": guide(zone["nom"]), "section": zone["nom"], "escale": nom.strip(), "pays": zone["pays"], "region": region,
                   "archipel": archipel, "ile": ile, "statut": "auto" if verifie else "a_verifier", "type": x["type"],
                   "osm_nom": o["nom"] if o else "", "osm_nature": o["nature"] if o and verifie else "", "osm_id": o["id"] if o and verifie else "",
                   "lat": f"{lieu['lat']:.4f}", "lon": f"{lieu['lon']:.4f}", "autres_candidats": note}


SOURCE = "gemini"
CYCLONES = {"abri_cyclonique", "politique_cyclone"}  # pas de cyclones en Méditerranée : « non » partout ferait dire « déconseillé en saison cyclonique »
JUSTIFICATION = "Fichier Gemini du fondateur (décembre 2026), sans source citée."


def propositions(x):
    """[{champ, valeur}] d'un lieu Gemini : listes jointes par « ; », champs vides écartés."""
    o = []
    for champ, v in x.items():
        if isinstance(v, list):
            v = ";".join(str(i) for i in v)
        if v not in (None, "") and champ not in ("nom", "type", "ile", "region", "archipel", "gemini_id", "lat", "lon", "coord_status", "autres_noms") and champ not in CYCLONES:
            o.append({"champ": champ, "valeur": str(v), "confiance": "moyenne", "source": SOURCE, "justification": JUSTIFICATION})
    return o


def faits(fichiers, jeu, date):
    """{genre : [lignes du CSV de l'agent]} des lieux des fichiers, valeurs vérifiées contre le référentiel ; (lignes, écartées)."""
    import completer_ia as ci
    res, ecartees = {"mouillage": [], "port": []}, 0
    for f in fichiers:
        chemin, _, filtre = f.partition(":")
        j = json.loads(Path(chemin).read_text(encoding="utf-8"))
        paquets = [(j["zone"], j["places"])] if "places" in j else [(z["zone"], z["places"]) for z in j["zones"]]
        for zone, lieux in paquets:
            if filtre and zone["nom"] != filtre:
                continue
            for x in lieux:
                genre = "port" if x["type"] == "port_marina" else "mouillage"
                cibles = ci.CIBLES_PORT if genre == "port" else ci.CIBLES
                props = propositions(x)
                bonnes = ci.verifier(props, cibles, cibles=cibles, sources=(SOURCE,))
                ecartees += len(props) - len(bonnes)
                cle = f'{jeu}/{guide(zone["nom"])}/{zone_du_lieu(x, zone)[3].strip()}'
                res[genre] += [dict(b, lieu=cle, date=date, relu="") for b in bonnes]
    return res, ecartees


def ecrire_faits(res):
    """Remplace dans les CSV de l'agent les lignes « gemini » des lieux de `res` ; les autres lignes restent telles quelles."""
    import completer_ia as ci
    for genre, chemin in (("mouillage", ci.SORTIE), ("port", ci.SORTIE_PORT)):
        lieux = {l["lieu"] for l in res[genre]}
        gardees = [l for l in ci.lire(chemin) if not (l.get("source") == SOURCE and l["lieu"] in lieux)]
        ci.ecrire(gardees + res[genre], chemin)


ZOOM_EAU = 15      # terre dessinée du fond de l'escale (archive de groupe, D074) : ≈ 3,5 m le pixel à 42° N
DEGAGE = {"mouillage": 40, "port_marina": 10}  # m d'eau voulus autour du repère
PONTONS = 400      # m : les pontons de ce rayon dessinent le bassin du port


def terre_autour(archive, lat, lon):
    """(masque 0/1 des 3 × 3 tuiles du zoom ZOOM_EAU autour du point, fonction (lat, lon) -> (i, j), inverse, m par pixel)."""
    import points_au_large as pal
    from PIL import Image, ImageDraw
    n = 1 << ZOOM_EAU

    def px(la, lo):
        s = math.sin(math.radians(la))
        return (lo + 180) / 360 * n * 256, (0.5 - math.log((1 + s) / (1 - s)) / (4 * math.pi)) * n * 256

    X, Y = px(lat, lon)
    tx, ty = int(X // 256), int(Y // 256)
    x0, y0 = (tx - 1) * 256, (ty - 1) * 256
    im = Image.new("1", (768, 768), 0)
    d = ImageDraw.Draw(im)
    for x, y, b in pal.tuiles(str(archive), ZOOM_EAU):
        if abs(x - tx) > 1 or abs(y - ty) > 1:
            continue
        for no, _, couche in pal.champs(b):
            if no != 3:
                continue
            nom, ext, feats = None, 4096, []
            for k, _, v in pal.champs(couche):
                nom = v.decode() if k == 1 else nom
                ext = v if k == 5 else ext
                if k == 2:
                    feats.append(dict((kk, vv) for kk, _, vv in pal.champs(v) if kk in (3, 4)))
            if nom != "earth":
                continue
            for f in feats:
                if f.get(3) != 3:
                    continue
                for a in pal.anneaux(f.get(4, b"")):
                    if len(a) > 2:
                        d.polygon([(x * 256 + u * 256 / ext - x0, y * 256 + w * 256 / ext - y0) for u, w in a],
                                  fill=1 if pal.aire(a) > 0 else 0)
    pix = im.load()
    masque = [[pix[i, j] for i in range(768)] for j in range(768)]

    def case(la, lo):
        u, w = px(la, lo)
        return min(767, max(0, int(u - x0))), min(767, max(0, int(w - y0)))

    def lieu(i, j):
        u, w = (x0 + i + 0.5) / (n * 256), (y0 + j + 0.5) / (n * 256)
        return math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * w)))), u * 360 - 180

    return masque, case, lieu, 40075016.686 * math.cos(math.radians(lat)) / (n * 256)


def sur_l_eau(masque, depart, degage_px):
    """La case d'eau la plus proche de `depart`, par l'eau, qui a `degage_px` pixels d'eau autour d'elle (à défaut la plus
    dégagée rencontrée) ; `depart` lui-même s'il les a. None si toute la fenêtre est à terre."""
    import heapq
    import points_au_large as pal
    dg = pal.degagements(masque)
    i0, j0 = depart
    if dg[j0][i0] >= degage_px:
        return depart
    eau = [(abs(i - i0) + abs(j - j0), i, j) for j in range(0, 768, 2) for i in range(0, 768, 2) if not masque[j][i]]
    if not eau:
        return None
    _, i, j = min(eau)
    vu, tas, meil = {(i, j): 0.0}, [(0.0, (i, j))], (i, j)
    while tas:
        c, (i, j) = heapq.heappop(tas)
        if c > vu.get((i, j), 1e9):
            continue
        if dg[j][i] >= degage_px:
            return i, j
        meil = (i, j) if dg[j][i] > dg[meil[1]][meil[0]] else meil
        for di, dj, w in ((0, 1, 1), (1, 0, 1), (0, -1, 1), (-1, 0, 1), (1, 1, 1.414), (1, -1, 1.414), (-1, 1, 1.414), (-1, -1, 1.414)):
            q = (i + di, j + dj)
            if 0 <= q[0] < 768 and 0 <= q[1] < 768 and not masque[q[1]][q[0]] and c + w < vu.get(q, 1e9):
                vu[q] = c + w
                heapq.heappush(tas, (c + w, q))
    return meil


def centre_pontons(lat, lon, pontons):
    """(lat, lon) moyen des pontons (man_made=pier) à moins de PONTONS m, None s'il y en a moins de trois."""
    pres = [(p["lat"], p["lon"]) for p in pontons if distance(lat, lon, p["lat"], p["lon"]) <= PONTONS]
    if len(pres) < 3:
        return None
    return sum(a for a, _ in pres) / len(pres), sum(b for _, b in pres) / len(pres)


HOMONYME = 3500    # m : un mouillage posé à terre part de la plage ou de la baie OSM de même nom à cette distance au plus


def homonyme(lieu, objets, plus_loin=HOMONYME):
    """(lat, lon) de la plage ou de la baie OSM la plus proche qui porte un mot du nom du mouillage, à moins de HOMONYME m ;
    les golfes, trop vastes pour situer un mouillage, sont écartés. None sinon."""
    noms = mots(lieu["escale"])
    c = sorted((distance(float(lieu["lat"]), float(lieu["lon"]), o["lat"], o["lon"]), o["lat"], o["lon"]) for o in objets
               if o["nature"].startswith(NATURES["mouillage"]) and noms & mots(o["nom"]) and "golfe" not in o["nom"].lower())
    return (c[0][1], c[0][2]) if c and c[0][0] <= plus_loin else None


def sur_l_eau_lieux(lignes_, jeu, fonds, pontons, objets, archive):
    """Ramène sur l'eau les repères mal posés (D109) : un port au milieu de ses pontons OSM, puis sur l'eau la plus proche
    s'il le faut ; un mouillage posé à terre près de la plage ou de la baie OSM de même nom (homonyme), sinon de lui-même, sur
    l'eau la plus proche, par l'eau, dégagée de DEGAGE m. La ligne garde la trace du déplacement."""
    for r in lignes_:
        cle = f"{jeu}/{r['guide']}/{r['escale']}"
        if cle not in fonds:
            continue
        lat, lon = float(r["lat"]), float(r["lon"])
        masque, case, lieu, m_px = terre_autour(archive(fonds[cle]), lat, lon)
        cible, pourquoi = (lat, lon), "eau la plus proche"
        if r["type"] == "port_marina" and (c := centre_pontons(lat, lon, pontons)):
            cible, pourquoi = c, "milieu des pontons OSM"
        elif r["type"] == "mouillage" and masque[case(lat, lon)[1]][case(lat, lon)[0]] and (c := homonyme(r, objets)):
            cible, pourquoi = c, "plage ou baie OSM de même nom"
        if distance(lat, lon, *cible) > 1000:  # hors de la fenêtre : la terre autour de la cible
            masque, case, lieu, m_px = terre_autour(archive(fonds[cle]), *cible)
        res = sur_l_eau(masque, case(*cible), DEGAGE[r["type"]] / m_px)
        if res is None and r["type"] == "mouillage" and (c := homonyme(r, objets, 4 * HOMONYME)):
            cible, pourquoi = c, "plage ou baie OSM de même nom"  # à plus d'un kilomètre dans les terres : le nom seul situe le lieu
            masque, case, lieu, m_px = terre_autour(archive(fonds[cle]), *cible)
            res = sur_l_eau(masque, case(*cible), DEGAGE[r["type"]] / m_px)
        if res is None:
            continue
        la, lo = cible if res == case(*cible) else lieu(*res)
        d = distance(lat, lon, la, lo)
        if d < 5:
            continue
        r["lat"], r["lon"] = f"{la:.4f}", f"{lo:.4f}"
        note = f"déplacé de {d:.0f} m ({pourquoi}) depuis {lat:.4f},{lon:.4f}"
        r["autres_candidats"] = "; ".join(x for x in (r["autres_candidats"], note) if x)
        yield r["escale"], d, pourquoi


def main(argv):
    slug = "mediterranee"
    if argv[0] == "--bassin":  # D114 : le bassin des lieux, mediterranee par défaut
        slug, argv = argv[1], argv[2:]
    if argv[0] == "--osm":
        # --osm osm.json fichier.json… : les objets OpenStreetMap (marinas, ports, mouillages, baies, plages) à RAYON_OSM m des lieux
        # des fichiers Gemini, pour le rapprochement ; réponse Overpass mise en cache dans data/raw/<dossier du bassin>/osm.json (D114)
        import georef_osm
        b = bassin.charger(slug)
        lieux = []
        for f in argv[2:]:
            j = json.loads(Path(f).read_text(encoding="utf-8"))
            for zone, places in ([(j["zone"], j["places"])] if "places" in j else [(z["zone"], z["places"]) for z in j["zones"]]):
                lieux += [(float(x["lat"]), float(x["lon"])) for x in places]
        # Une requête par paquet de PAQUET_OSM lieux (une seule pour tout un bassin dépasse le délai d'Overpass), réponses réunies
        chemin = RACINE / b["sources"]["dossier"] / argv[1]
        if chemin.exists():
            rep = json.loads(chemin.read_text(encoding="utf-8"))
        else:
            import tempfile
            cache = Path(tempfile.gettempdir()) / f"overpass-{slug}-{hashlib.sha1(repr(lieux).encode()).hexdigest()[:10]}"  # par liste de lieux : une autre ne relit pas ce cache
            elements, vus = [], set()
            for i in range(0, len(lieux), PAQUET_OSM):
                autour = "".join(f'nwr["leisure"="marina"](around:{RAYON_OSM},{la},{lo});nwr["harbour"](around:{RAYON_OSM},{la},{lo});'
                                 f'nwr["seamark:type"~"^(harbour|anchorage|mooring)$"](around:{RAYON_OSM},{la},{lo});'
                                 f'nwr["natural"~"^(bay|beach)$"](around:{RAYON_OSM},{la},{lo});' for la, lo in lieux[i:i + PAQUET_OSM])
                r = georef_osm.overpass(f"[out:json][timeout:180];({autour});out center;", cache / f"{i}.json", f"{slug} {i}", endpoints=MIROIRS_OSM)
                time.sleep(2)  # un souffle entre deux requêtes
                for el in r["elements"]:
                    if (el["type"], el["id"]) not in vus:
                        vus.add((el["type"], el["id"]))
                        elements.append(el)
                print(f"  {slug} : lieux {i + 1} à {min(i + PAQUET_OSM, len(lieux))}, {len(elements)} objets", flush=True)
            rep = {"elements": elements}
            chemin.write_text(json.dumps(rep, ensure_ascii=False), encoding="utf-8")
        print(f"{len(lieux)} lieux, {len(objets_osm(rep))} objets OSM -> {b['sources']['dossier']}/{argv[1]}")
        return
    if argv[0] == "--eau":
        # --eau georef.csv pontons.json osm.json : après fond_carte.py escales (les archives de groupe donnent la terre dessinée)
        b = bassin.charger(slug)
        chemin = RACINE / b["sources"]["dossier"] / argv[1]
        req = "[out:json][timeout:180];(" + "".join(
            f'way["man_made"="pier"](around:{PONTONS},{r["lat"]},{r["lon"]});' for r in csv.DictReader(chemin.open(encoding="utf-8"))
            if r["type"] == "port_marina") + ");out center;"
        import georef_osm
        pontons = objets_osm(georef_osm.overpass(req, RACINE / b["sources"]["dossier"] / argv[2], "pontons", endpoints=MIROIRS_OSM))
        rangs = list(csv.DictReader(chemin.open(encoding="utf-8")))
        fonds = json.loads((RACINE / "site/contenu/fonds.json").read_text(encoding="utf-8"))
        objets = objets_osm(json.loads((RACINE / b["sources"]["dossier"] / argv[3]).read_text(encoding="utf-8")))
        for nom, d, pourquoi in sur_l_eau_lieux(rangs, b["sources"]["jeu_guides"], fonds, pontons, objets,
                                                lambda a: RACINE / f"site/assets/carte/{a}.pmtiles"):
            print(f"{nom} : {d:.0f} m ({pourquoi})")
        with chemin.open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, COLONNES)
            w.writeheader()
            w.writerows(rangs)
        return
    if argv[0] == "--faits":
        import datetime
        b = bassin.charger(slug)
        res, ecartees = faits(argv[1:], b["sources"]["jeu_guides"], datetime.date.today().isoformat())
        ecrire_faits(res)
        print(f"{len(res['mouillage'])} faits de mouillage, {len(res['port'])} faits de port ; {ecartees} valeurs hors référentiel écartées")
        return
    sortie, osm, *fichiers = argv
    b = bassin.charger(slug)
    objets = objets_osm(json.loads(Path(osm).read_text(encoding="utf-8")))
    res = []
    for f in fichiers:
        chemin, _, filtre = f.partition(":")
        res += lignes(chemin, filtre, objets)
    chemin = RACINE / b["sources"]["dossier"] / sortie
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with chemin.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, COLONNES)
        w.writeheader()
        w.writerows(res)
    n, deplaces = sum(r["statut"] == "auto" for r in res), sum(r["autres_candidats"].startswith("position prise") for r in res)
    print(f"{len(res)} lieux, {n} vérifiés (dont {deplaces} mis sur l'objet OSM de même nom à moins de {LOIN} m), {len(res) - n} à vérifier"
          f" -> {chemin.relative_to(RACINE)}")


if __name__ == "__main__":
    main(sys.argv[1:])
