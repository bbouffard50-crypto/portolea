"""Attributs d'un port ou d'une marina (D052, docs/REFERENTIEL-PORT.md) : faits, critères et services du référentiel port.

Sources, de la moins sûre à la plus sûre, chacune ne complétant que ce que la précédente laisse vide :
  1. le passage des guides : services cités (referentiel.services_du_texte), les cinq services du bandeau (services_port.selon_guide),
     places, tirant d'eau, longueur (services_port.chiffres), VHF (contacts), abri cyclonique ;
  2. OpenStreetMap autour du port (data/raw/osm/plan-<fiche>.json) : station, douches, toilettes, eau (services_port.selon_osm),
     électricité, wifi, pompage, VHF, catégorie du port, cale, levage, chantier, shipchandler ;
  3. le site officiel (data/review/services-officiels.csv) pour les cinq services du bandeau ;
  4. les tables de l'itinéraire (data/raw/passages) : clearance.csv → port d'entrée, avitaillement.csv → commerces et services ;
  5. data/review/attributs-ports.csv, colonnes sans suffixe : le fondateur, qui prime ; « - » efface une valeur automatique.
Les colonnes « _auto » de ce CSV sont réécrites par etl/attributs_ports.py ; ce module ne fait que lire et fusionner.
"""
import csv
import json
import re
from pathlib import Path

import attributs_mouillage
import contacts
import lecture  # audit F-P5
import referentiel
import services_port

ICI = Path(__file__).resolve().parent
CORRECTIONS = ICI.parent / "data/review/attributs-ports.csv"
IA = ICI.parent / "data/review/attributs-ports-ia.csv"  # propositions de l'agent ; en attente (relu vide), affichées « à confirmer »
PLANS = ICI.parent / "data/raw/osm"
CHAMPS = referentiel.champs("port")
PERMIS = {c: v for c, _, v in CHAMPS}
CLES = {c for c, _, _ in CHAMPS}

# Les cinq services du bandeau (services_port.SERVICES) → clés du référentiel ; oui / non / ? → présence.
LEGACY = {"essence": "essence", "gazole": "gazole", "eau": "eau_quai", "douches": "douches", "toilettes": "toilettes"}
PRESENCE_LEGACY = {"oui": "sur_place", "non": "absent", "?": ""}
TARIF_LEGACY = {"gratuit": "gratuit", "payant": "payant", "": ""}
# Nature du port d'après le sous-type (guides : « Marina », « Port / quai » ; OSM : balise=valeur).
NATURE = {"marina": "marina", "leisure=marina": "marina", "seamark:harbour:category=marina": "marina",
          "seamark:harbour:category=marina_no_facilities": "marina", "port / quai": "plaisance_public", "harbour=yes": "plaisance_public",
          "seamark:type=harbour": "plaisance_public", "harbour=fishing": "peche", "seamark:harbour:category=fishing": "peche", "Quai de yacht-club": "quai",
          "seamark:harbour:category=passenger": "commerce", "seamark:harbour:category=container": "commerce", "champ de bouées": "bouee",
          "seamark:harbour:category=mooring_buoys": "bouee"}
# Services d'avitaillement.csv (passages.AVITAILLEMENTS) → service du référentiel ; « rien » : rien à acheter.
AVITAILLEMENT = {"supermarche": "supermarche", "epicerie": "supermarche", "marche": "marche", "boulangerie": "boulangerie", "eau": "eau_quai",
                 "carburant": "gazole", "glace": "glace", "gaz": "gaz", "laverie": "laverie"}
FACILITES_OSM = {"slipway": "cale", "boat_hoist": "travel_lift", "boatyard": "carenage", "chandler": "shipchandler", "fuel_station": "gazole",
                 "pump_out": "eaux_noires", "electricity": "electricite_quai", "laundrette": "laverie", "sailmaker": "voilerie",
                 "engine_inspections": "mecanique", "water_tap": "eau_quai", "showers": "douches", "toilets": "toilettes"}
NOMBRE = re.compile(r"\d[\d ]*(?:\.\d+)?(?:\s?[–-]\s?\d+(?:\.\d+)?)?")
CHIFFRES = {"Places": "places", "Bouées": "places", "Tirant d’eau max": "tirant_poste", "Longueur max": "longueur_max"}  # capacité totale, pas les visiteurs


def _liste(valeur):
    return referentiel._liste(valeur)


def _texte(passage):
    texte = " ".join(v for _, v in passage["colonnes"]) if passage else ""
    return re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", texte).replace("**", "")


def selon_guide(passage, nom_fiche=""):
    """{champ : valeur} d'après le passage des guides : services cités, chiffres, VHF, abri cyclonique."""
    if not passage:
        return {}
    texte = _texte(passage)
    o = referentiel.services_du_texte(texte)
    for cle, (valeur, tarif) in services_port.selon_guide(passage).items():
        if PRESENCE_LEGACY.get(valeur):
            o[f"svc_{LEGACY[cle]}"] = PRESENCE_LEGACY[valeur]
        if tarif and LEGACY[cle] in referentiel.SERVICES_PONTON:
            o[f"svc_{LEGACY[cle]}_tarif"] = TARIF_LEGACY[tarif]
    for libelle, valeur in services_port.chiffres(passage, nom_fiche or passage.get("titre", ""))[0]:
        m = NOMBRE.search(valeur.replace(",", ".")) if libelle in CHIFFRES else None
        if m and (libelle != "Bouées" or "places" not in o):  # « Environ 400 », « 1 200 », « 3,5 m » → 400, 1200, 3.5 ; bouées : à défaut de places
            o[CHIFFRES[libelle]] = re.sub(r"\s", "", m.group(0))
    vhf = [valeur for genre, _, valeur, _ in contacts.contacts(passage) if genre == "vhf"]
    if vhf:
        o["vhf"] = vhf[0]
    faits = referentiel.faits_du_texte("", texte)
    if faits.get("abri_cyclonique"):
        o["abri_cyclonique"] = faits["abri_cyclonique"]
    return o


def selon_osm(elements):
    """{champ : valeur} d'après les objets OpenStreetMap du port : les cinq services du bandeau, puis les balises de la marina."""
    o = {}
    for cle, (valeur, tarif) in services_port.selon_osm(elements).items():
        o[f"svc_{LEGACY[cle]}"] = PRESENCE_LEGACY[valeur]
        if tarif:
            o[f"svc_{LEGACY[cle]}_tarif"] = tarif
    for x in elements:
        t = x.get("tags", {})
        marina = t.get("leisure") == "marina" or t.get("seamark:type") == "harbour"
        if marina:
            if t.get("power_supply") in ("yes", "true") or t.get("power_supply", "").startswith(("110", "220", "230")):
                o.setdefault("svc_electricite_quai", "sur_place")
            if t.get("internet_access") in ("yes", "wlan", "wired"):
                o.setdefault("svc_wifi", "sur_place")
                if t.get("internet_access:fee") in ("yes", "no", "customers"):
                    o.setdefault("svc_wifi_tarif", {"yes": "payant", "no": "gratuit", "customers": "compris"}[t["internet_access:fee"]])
            if t.get("sanitary_dump_station") == "yes":
                o.setdefault("svc_eaux_noires", "sur_place")
            vhf = t.get("vhf") or t.get("contact:vhf") or t.get("seamark:harbour:vhf_channel")
            if vhf:
                o.setdefault("vhf", vhf)
            nature = NATURE.get(f"seamark:harbour:category={t.get('seamark:harbour:category', '')}")
            if nature:
                o.setdefault("nature", nature)
        for cat in t.get("seamark:small_craft_facility:category", "").split(";"):
            if cat in FACILITES_OSM:
                o.setdefault(f"svc_{FACILITES_OSM[cat]}", "sur_place")
        if t.get("leisure") == "slipway":
            o.setdefault("svc_cale", "sur_place")
        if t.get("waterway") == "boatyard" or t.get("industrial") == "shipyard":
            o.setdefault("svc_carenage", "sur_place")
        if t.get("shop") == "boat" or t.get("shop") == "chandler":
            o.setdefault("svc_shipchandler", "sur_place")
    return o


def plan(nom_fiche):
    chemin = PLANS / f"plan-{nom_fiche}.json"
    return json.loads(chemin.read_text(encoding="utf-8"))["elements"] if nom_fiche and chemin.exists() else []


def selon_tables(cle, clearance_, avitaillement_):
    """{champ : valeur} d'après les tables de l'itinéraire : port d'entrée, commerces et services vérifiés."""
    o = {}
    if any(c["lieu"] == cle for c in clearance_):
        o["clearance"] = "oui"
    for r in avitaillement_:
        if r["lieu"] != cle or r["fiabilite"] == "non_verifie":
            continue
        if r["type"] == "rien":
            for s in ("supermarche", "boulangerie", "marche"):
                o.setdefault(f"svc_{s}", "absent")
        elif r["type"] in AVITAILLEMENT:
            o[f"svc_{AVITAILLEMENT[r['type']]}"] = "sur_place"
    return o


def automatique(lieu, passage, nom_fiche, officiel=None, elements=None, clearance_=None, avitaillement_=None, nom=""):
    """{champ : valeur} proposé par les sources automatiques, sans le fondateur. `lieu` : la ligne du lieu (sous_type) ou None ;
    `nom` : le nom affiché, pour ne lire les chiffres du guide que si sa ligne porte le nom du port."""
    import passages  # tables de l'itinéraire, lues ici seulement
    o = selon_guide(passage, nom or nom_fiche)
    for k, v in selon_osm(plan(nom_fiche) if elements is None else elements).items():
        o.setdefault(k, v)
    for cle, valeur in (officiel or {}).items():  # le site officiel prime sur les guides et OSM pour ses cinq services
        if cle in LEGACY and PRESENCE_LEGACY.get(valeur):
            o[f"svc_{LEGACY[cle]}"] = PRESENCE_LEGACY[valeur]
        elif cle.endswith("_tarif") and cle[:-6] in LEGACY and valeur:
            o[f"svc_{LEGACY[cle[:-6]]}_tarif"] = valeur
    ext_key = (lieu or {}).get("ext_key", "")
    tables = selon_tables(ext_key, passages.clearance() if clearance_ is None else clearance_,
                          passages.avitaillement() if avitaillement_ is None else avitaillement_)
    o.update(tables)  # services vérifiés, port d'entrée officiel
    sous_type = str((lieu or {}).get("sous_type") or "").lower()
    if sous_type in NATURE and "nature" not in o:
        o["nature"] = NATURE[sous_type]
    return {k: v for k, v in o.items() if k in CLES and v}


def corrections(chemin=CORRECTIONS):
    """{lieu : {champ : valeur}} des colonnes du fondateur remplies."""
    if not chemin.exists():
        return {}
    with chemin.open(encoding="utf-8") as f:
        return {r["lieu"]: {k: v.strip() for k, v in r.items() if v and v.strip() and not k.endswith("_auto") and k not in ("lieu", "nom", "zone")}
                for r in csv.DictReader(f)}


def en_attente(chemin=IA):
    """{lieu : {champ : valeur}} des propositions de l'agent pour les ports encore en attente (relu vide, confiance non faible) :
    une proposition acceptée est déjà dans attributs-ports.csv (completer_ia.accepter_ports), une écartée ne compte plus."""
    if not chemin.exists():
        return {}
    res = {}
    with chemin.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if not r.get("relu", "").strip() and r.get("confiance", "").strip() != "faible" and r["valeur"].strip() and r["champ"] in CLES:
                res.setdefault(r["lieu"], {})[r["champ"]] = r["valeur"].strip()
    return res


def attributs(cle, passage, lieu=None, nom_fiche="", fondateur=None, auto=None, nom="", ia=None):
    """{champ du référentiel port : valeur} : sources automatiques, propositions de l'agent en attente (champs vides seulement),
    puis fondateur (« - » efface). « _fondateur » nomme ses champs, « _auto » ceux qui ne tiennent qu'aux sources automatiques,
    « _web » ceux qui ne tiennent qu'à l'agent (affichés « à confirmer »), « _lieu » sert aux avis des membres (evaluation.avis_du_lieu)."""
    res = dict(automatique(lieu, passage, nom_fiche, nom=nom) if auto is None else auto)
    res["_auto"], res["_fondateur"], res["_lieu"], res["_web"] = set(res), set(), cle, set()
    for k, v in (lecture.une_fois(en_attente) if ia is None else ia).get(cle, {}).items():
        if k not in res:
            res[k] = v
            res["_web"].add(k)
    for k, v in (lecture.une_fois(corrections) if fondateur is None else fondateur).get(cle, {}).items():
        if k == "relu" or k not in CLES:
            continue
        res["_auto"].discard(k)
        res["_web"].discard(k)
        if v == "-":
            res.pop(k, None)
        else:
            res[k] = v
            res["_fondateur"].add(k)
    for k in referentiel.TEXTES:  # aucune source citée sur les pages (D036)
        if res.get(k):
            res[k] = referentiel.sans_source(res[k])
            if not res[k]:
                del res[k]
    return res


def services_legacy(a):
    """Les cinq services du bandeau (services_port.SERVICES) d'après des attributs du référentiel : {clé : (oui | non | '', tarif)}."""
    o = {}
    for cle, svc in LEGACY.items():
        valeur = {"sur_place": "oui", "absent": "non"}.get(a.get(f"svc_{svc}", ""), "")
        tarif = {"compris": "gratuit"}.get(a.get(f"svc_{svc}_tarif", ""), a.get(f"svc_{svc}_tarif", ""))
        o[cle] = (valeur, tarif if valeur == "oui" else "")
    return o


# ---- Fiche : pictos « En bref », pastilles avant la note, faits du port (D052) ----
def _nb(v):
    return str(v or "").replace(".", ",")


def _service(a, cle):
    """(présent ?, tarif lisible) d'un service au ponton."""
    present = a.get(f"svc_{cle}") == "sur_place"
    tarif = dict(referentiel.TARIF_PONTON).get(a.get(f"svc_{cle}_tarif", ""), "")
    return present, tarif.lower() if tarif else ""


def pictos(a):
    """Le port en bref : [(clé, icône, libellé, valeur affichée, niveau)] ; niveau info, bon, moyen ou inconnu.
    Les critères notés (abri, accueil, sanitaires…) sont dans le Portolea score, en étoiles."""
    o = []
    nature = referentiel.LIBELLE_FAIT.get(("nature", a.get("nature", "")), "")
    valeur = nature  # l'accueil des visiteurs est un badge (badges()), pas répété ici (23/12)
    o.append(("nature", "sailboat", "Installation", valeur[0].upper() + valeur[1:] if valeur else "Non renseigné",
              "mauvais" if a.get("visiteurs") == "non" else "info" if valeur else "inconnu"))
    places = []
    if a.get("places"):
        places.append(f'{_nb(a["places"])} places')
    if a.get("places_visiteurs"):
        places.append(f'{_nb(a["places_visiteurs"])} visiteurs')
    postes = [referentiel.LIBELLE_FAIT.get(("poste", p), p) for p in _liste(a.get("poste", ""))]
    if postes:
        places.append(", ".join(postes).lower())
    o.append(("places", "ship", "Places", " · ".join(places) or "Non renseigné", "info" if places else "inconnu"))
    bateaux = []
    if a.get("tirant_poste") or a.get("tirant_entree"):
        bateaux.append(f'Tirant d’eau ≤ {_nb(a.get("tirant_poste") or a.get("tirant_entree"))} m')
    if a.get("longueur_max"):
        bateaux.append(f'≤ {_nb(a["longueur_max"])} m de long')
    cata = {"oui": "catamarans acceptés", "limite": "places larges limitées", "non": "catamarans refusés"}.get(a.get("catamarans", ""))
    if cata:
        bateaux.append(cata)
    o.append(("bateaux", "ruler", "Bateaux", " · ".join(bateaux) or "Non renseigné", "info" if bateaux else "inconnu"))
    for cle, icone, libelle, services in (("eau", "droplets", "Eau au quai", ("eau_quai",)), ("sanitaires", "shower-head", "Sanitaires", ("douches", "toilettes")),
                                          ("wifi", "wifi", "Wifi", ("wifi",))):
        presents = [(s, _service(a, s)[1]) for s in services if _service(a, s)[0]]
        absents = [s for s in services if a.get(f"svc_{s}") == "absent"]
        if presents:
            noms = " · ".join(referentiel.LIBELLE_SERVICE[s] for s, _ in presents) if len(services) > 1 else "Oui"
            tarif = next((t for _, t in presents if t), "")
            if len({t for _, t in presents if t}) > 1:  # douches gratuites, toilettes payantes : un tarif par service
                noms = " · ".join(f"{referentiel.LIBELLE_SERVICE[s]}{' (' + t + ')' if t else ''}" for s, t in presents)
                tarif = ""
            o.append((cle, icone, libelle, f"{noms}{', ' + tarif if tarif else ''}", "bon"))
        elif len(absents) == len(services):
            o.append((cle, icone, libelle, "Non", "moyen"))
        else:
            o.append((cle, icone, libelle, "Non renseigné", "inconnu"))
    electricite = []
    if a.get("tension"):
        electricite.append(" / ".join(f"{t} V" for t in _liste(a["tension"])))
    if a.get("frequence"):
        electricite.append(f'{a["frequence"]} Hz')
    if a.get("amperage"):
        electricite.append(a["amperage"])
    if electricite or a.get("svc_electricite_quai") == "sur_place":
        tarif = _service(a, "electricite_quai")[1]
        o.append(("electricite", "plug", "Électricité", " · ".join(electricite) + (f", {tarif}" if tarif else "") if electricite else f"Oui{', ' + tarif if tarif else ''}", "bon"))
    elif a.get("svc_electricite_quai") == "absent":
        o.append(("electricite", "plug", "Électricité", "Non", "moyen"))
    else:
        o.append(("electricite", "plug", "Électricité", "Non renseigné", "inconnu"))
    carburants = [referentiel.LIBELLE_SERVICE[s] for s in ("gazole", "essence") if a.get(f"svc_{s}") == "sur_place"]
    if carburants:
        o.append(("carburant", "fuel", "Carburant", " · ".join(carburants), "bon"))
    elif a.get("svc_gazole") == "absent":
        o.append(("carburant", "fuel", "Carburant", "Non", "moyen"))
    else:
        o.append(("carburant", "fuel", "Carburant", "Non renseigné", "inconnu"))
    o.append(("vhf", "radio", "VHF", f'Canal {a["vhf"]}' if a.get("vhf") else "Non renseigné", "info" if a.get("vhf") else "inconnu"))
    montant, devise = str(a.get("prix_montant", "")), referentiel.LIBELLE_FAIT.get(("prix_devise", a.get("prix_devise", "")), "")
    unite = {"pied": "par pied et par nuit", "metre": "par mètre et par nuit"}.get(a.get("prix_unite", ""), "par nuit")
    if montant in ("0", "0.0", "0,0"):
        prix = "Gratuit"
    elif montant:
        prix = f"{_nb(montant)} {devise or '€'} {unite}" + (f" ({a['prix_inclus']})" if a.get("prix_inclus") else "")
    else:
        prix = ""
    o.append(("prix", "coins", "Prix", prix or "Non renseigné", "info" if prix else "inconnu"))
    import veracite  # D148 : un fait de décision aux sources divergentes
    return [veracite.divergent(a_confirmer(p, a), a, CHAMPS_PICTO) for p in o]


# Champs dont chaque picto est fait (« à confirmer » quand l'un d'eux ne tient qu'à l'agent).
CHAMPS_PICTO = {"nature": ("nature", "visiteurs"), "places": ("places", "places_visiteurs", "poste"),
                "bateaux": ("tirant_poste", "tirant_entree", "longueur_max", "catamarans"), "eau": ("svc_eau_quai",),
                "sanitaires": ("svc_douches", "svc_toilettes"), "wifi": ("svc_wifi",),
                "electricite": ("tension", "frequence", "amperage", "svc_electricite_quai"), "carburant": ("svc_gazole", "svc_essence"),
                "vhf": ("vhf",), "prix": ("prix_montant", "prix_devise", "prix_unite", "prix_inclus")}


def a_confirmer(picto, a):
    """Comme attributs_mouillage.a_confirmer : un picto qui tient à une proposition de l'agent le dit, en orange."""
    cle, icone, libelle, valeur, niveau = picto
    if niveau == "inconnu" or not any(c in a.get("_web", ()) for c in CHAMPS_PICTO.get(cle, ())):
        return picto
    return (cle, icone, libelle, f"{valeur}, à confirmer", "moyen" if niveau in ("bon", "info") else niveau)


def pastilles(a):
    """[(classe n-badge, icône, texte)] avant la note : visiteurs, cyclones, chantier, stockage à sec. Le port d'entrée est posé par la page."""
    o = []
    if a.get("visiteurs") == "non":
        o.append(("danger", "ban", "Pas de place visiteurs"))
    elif a.get("visiteurs") == "reservation":
        o.append(("reglement", "shield", "Sur réservation"))
    if a.get("abri_cyclonique") == "oui":
        o.append(("succes", "wind", "Abri cyclonique"))
    elif a.get("abri_cyclonique") == "reglemente":
        o.append(("reglement", "wind", "Abri cyclonique réglementé"))
    if a.get("politique_cyclone") == "evacuation":
        o.append(("alerte", "wind", "Évacuation en saison cyclonique"))
    elif a.get("politique_cyclone") == "ferme":
        o.append(("alerte", "wind", "Fermé en saison cyclonique"))
    if any(a.get(f"svc_{s}") == "sur_place" for s in ("travel_lift", "grue")):
        o.append(("succes", "hammer", "Chantier et levage"))
    if a.get("svc_stockage_sec") == "sur_place":
        o.append(("succes", "hammer", "Stockage à sec"))
    web = a.get("_web", ())
    sources = {"Pas de place visiteurs": ("visiteurs",), "Sur réservation": ("visiteurs",), "Abri cyclonique": ("abri_cyclonique",),
               "Abri cyclonique réglementé": ("abri_cyclonique",), "Évacuation en saison cyclonique": ("politique_cyclone",),
               "Fermé en saison cyclonique": ("politique_cyclone",), "Chantier et levage": ("svc_travel_lift", "svc_grue"),
               "Stockage à sec": ("svc_stockage_sec",)}
    return [(c, i, f"{t} (à confirmer)" if any(k in web for k in sources[t]) else t) for c, i, t in o]


FAITS_FICHE = (("Réservation", "reservation"), ("Chenal", "chenal"), ("Marée", "maree"), ("Courant", "courant"), ("Marée et accès", "acces_maree"), ("Pont, écluse, horaires", "pont"),
               ("Gardiennage", "gardiennage"), ("Accès aux pontons", "acces_controle"), ("Aide à l’amarrage", "aide_amarrage"),
               ("Langues parlées", "langues"), ("Consigne cyclonique", "politique_cyclone"), ("Aéroport", "aeroport_min"),
               ("Période chargée", "saison_pleine"))


def faits_fiche(a):
    """[(libellé, valeur lisible)] des faits du port que ni les pictos ni les pastilles ne montrent, pour la section « Le port »."""
    o = []
    for libelle, cle in FAITS_FICHE:
        v = a.get(cle)
        if cle == "acces_maree":  # D118 : assèchement, seuil ou écluse, fenêtre d'accès, en une ligne
            v = " · ".join(attributs_mouillage.textes_acces(a))
            if v:
                o.append((libelle, f"{v}, à confirmer" if any(c in a.get("_web", ()) for c in attributs_mouillage.ACCES) else v))
            continue
        if not v:
            continue
        if cle == "langues":
            v = ", ".join(referentiel.LIBELLE_FAIT.get(("langues", x), x) for x in _liste(v))
        elif cle == "aeroport_min":
            v = f"{_nb(v)} min en taxi"
        elif cle == "acces_controle":
            v = "Contrôlé" if v == "oui" else "Libre"
        elif cle in ("maree", "courant"):
            if v != "oui":
                continue
            v = a.get("courant_detail") or "À prendre en compte" if cle == "courant" else "À prendre en compte"
        else:
            v = referentiel.LIBELLE_FAIT.get((cle, v), v)
        o.append((libelle, f"{v}, à confirmer" if cle in a.get("_web", ()) else v))
    return o
