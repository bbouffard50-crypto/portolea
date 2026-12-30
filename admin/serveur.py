"""Back office local de Portolea (D004, version locale D015) : tableaux et carte des lieux et des îles.

Usage : python3 admin/serveur.py   (ou double-clic sur « Administrer Portolea.command »)
  Sert l'admin sur http://localhost:8003 (pris : le premier port libre de 8005 à 8009) et ouvre le navigateur. Les modifications vont dans data/admin/corrections.json
  (lieux, îles et zones : nom, position, description, activités…), data/review/services-ports.csv (services des ports),
  data/review/attributs-mouillages.csv (le mouillage en bref, D016) et site/contenu/photos|videos-escales.json (admin/medias.py) ;
  « Mettre à jour le site » relance site/build.py, que site/serveur.py sert ensuite sur http://localhost:8000.
  N'écoute que sur cette machine et refuse les requêtes venues d'une autre page (en-têtes Host et Origin).
  Le site local la sert aussi sur http://localhost:8000/admin/ (site/serveur.py). Identifiant et mot de passe : choisis à la
  première ouverture, gardés dans data/admin/acces.json (empreinte PBKDF2, hors Git) ; supprimer ce fichier pour les changer.
  En ligne par GitHub Codespaces (D081, .devcontainer/) : l'adresse privée du port est acceptée, l'accès vient du secret
  PORTOLEA_ADMIN_ACCES et chaque enregistrement devient un commit poussé sur main.
"""
import base64
import copy
import hashlib
import hmac
import http.server
import json
import math
import os
import re
import secrets
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

ICI = Path(__file__).resolve().parent
RACINE = ICI.parent
sys.path[:0] = [str(RACINE / "etl"), str(RACINE / "site")]
import attributs_mouillage  # noqa: E402
import attributs_port  # noqa: E402
import attributs_mouillages  # noqa: E402
import attributs_ports  # noqa: E402
import avis_membres  # noqa: E402
import corrections  # noqa: E402
import donnees  # noqa: E402
import evaluation  # noqa: E402
import fiche_auto  # noqa: E402
import medias  # noqa: E402
import membres  # noqa: E402
import moderation  # noqa: E402
import proposition  # noqa: E402
import page_lieu  # noqa: E402
import services_port  # noqa: E402
import services_ports  # noqa: E402
import sources_lieu  # noqa: E402
import sources as collectes  # noqa: E402  (sources() plus bas : zones et lieux des sources)
import fiabilite  # noqa: E402  (etl/ : fiabilité des fiches, D142)
import veracite  # noqa: E402  (site/ : grade des faits affichés, D148)
import publications  # noqa: E402
import campagnes  # noqa: E402
import concurrents  # noqa: E402
import retours  # noqa: E402
import partenaires  # noqa: E402
import zones_mouillages  # noqa: E402

imp = donnees.imp
PORTS = (8003, *range(8005, 8010))  # 8004 : relecture des mouillages (etl/attributs_mouillages.py)
CODESPACE = os.environ.get("CODESPACE_NAME")  # GitHub Codespaces (D081)


def adresse_codespace(port):
    """L'adresse https par laquelle Codespaces transfère ce port, accessible au seul compte GitHub du fondateur."""
    domaine = os.environ.get("GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN", "app.github.dev")
    return f"https://{CODESPACE}-{port}.{domaine}" if CODESPACE else None


SITE = adresse_codespace(8000) or "http://localhost:8000"  # site/serveur.py
STATIQUES = {"/": (ICI / "index.html", "text/html"), "/admin.js": (ICI / "admin.js", "text/javascript"),
             "/tableaux.js": (ICI / "tableaux.js", "text/javascript"), "/traces.js": (ICI / "traces.js", "text/javascript"),
             "/moderation.js": (ICI / "moderation.js", "text/javascript"), "/sources.js": (ICI / "sources.js", "text/javascript"),
             "/membres.js": (ICI / "membres.js", "text/javascript"), "/publications.js": (ICI / "publications.js", "text/javascript"),
             "/campagnes.js": (ICI / "campagnes.js", "text/javascript"), "/veracite.js": (ICI / "veracite.js", "text/javascript"),
             "/sorties.js": (ICI / "sorties.js", "text/javascript"), "/annuaires.js": (ICI / "annuaires.js", "text/javascript"),
             "/accueil.js": (ICI / "accueil.js", "text/javascript"),
             "/concurrents.js": (ICI / "concurrents.js", "text/javascript"), "/retours.js": (ICI / "retours.js", "text/javascript"), "/partenaires.js": (ICI / "partenaires.js", "text/javascript"),
             "/admin.css": (ICI / "admin.css", "text/css"), "/tokens.css": (RACINE / "design-system/tokens.css", "text/css")}
VALEURS_SERVICE = ("", "oui", "non", "?")
TARIFS = ("", "gratuit", "payant")
VERROU = threading.Lock()  # une écriture ou une construction à la fois
ACCES = RACINE / "data/admin/acces.json"  # identifiant et empreinte du mot de passe, hors Git
PUBLICS = {"/tokens.css"}  # la page de connexion en a besoin
SESSIONS = {}  # jeton du cookie -> fin de validité ; relancer le serveur oblige à se reconnecter
DUREE_SESSION = 12 * 3600
POUSSEE = threading.Lock()  # Codespaces : une poussée vers GitHub à la fois
ECHECS = []  # instants des essais manqués : cinq par minute au plus


def empreinte(mot, sel):
    return hashlib.pbkdf2_hmac("sha256", mot.encode("utf-8"), sel, 300_000).hex()


def acces():
    if ACCES.exists():
        return json.loads(ACCES.read_text(encoding="utf-8"))
    secret = os.environ.get("PORTOLEA_ADMIN_ACCES")  # Codespaces : celui du Mac, en secret (D081)
    return json.loads(secret) if secret else None


def connexion(entree):
    """Le jeton d'une nouvelle session ; à la première ouverture (pas encore de fichier d'accès), crée l'accès."""
    identifiant, mot = str(entree.get("identifiant") or "").strip(), str(entree.get("mot") or "")
    a = acces()
    if a is None:
        if CODESPACE:  # le premier venu ne choisit pas le mot de passe d'une admin en ligne
            raise ValueError("Accès non configuré : ajoutez le secret Codespaces PORTOLEA_ADMIN_ACCES (docs/ADMIN.md § En ligne).")
        if not identifiant or len(mot) < 10:
            raise ValueError("Un identifiant et un mot de passe de 10 caractères au moins.")
        sel = secrets.token_bytes(16)
        ACCES.write_text(json.dumps({"identifiant": identifiant, "sel": sel.hex(), "empreinte": empreinte(mot, sel)}), encoding="utf-8")
        ACCES.chmod(0o600)
    else:
        maintenant = time.time()
        ECHECS[:] = [t for t in ECHECS if t > maintenant - 60]
        if len(ECHECS) >= 5:
            raise PermissionError("Trop d'essais : réessayer dans une minute.")
        bon_mot = hmac.compare_digest(empreinte(mot, bytes.fromhex(a["sel"])), a["empreinte"])
        if not (hmac.compare_digest(identifiant, a["identifiant"]) and bon_mot):
            ECHECS.append(maintenant)
            raise ValueError("Identifiant ou mot de passe incorrect.")
    jeton = secrets.token_urlsafe(32)
    SESSIONS[jeton] = time.time() + DUREE_SESSION
    return jeton


def sources():
    """Zones et lieux tels que les sources les donnent, sans les corrections."""
    zones, lieux = imp.load({"lieux": {}, "zones": {}})
    return {z["ext_key"]: z for z in zones}, {x["ext_key"]: x for x in lieux}


def etat():
    """Tout ce que la page affiche : lieux (publiés ou non), zones, types et services."""
    zones, lieux = imp.load()
    d = donnees.charger()  # lieux publiés : leurs adresses
    corr = corrections.lire()
    return {
        "lieux": [{"k": x["ext_key"], "nom": x["nom"], "type": x["type"], "sous_type": x["sous_type"] or "", "zone": x["zone_key"],
                   "lat": x["lat"], "lon": x["lon"], "coord": x["coord_status"], "note": x["note"] or "",
                   "pub": x["statut_publication"], "url": d["chemins_lieux"].get(x["ext_key"]),
                   "description": x.get("description") or "", "activites": x.get("activites") or [],
                   "nature": x.get("nature_repere") or "", "polygone": x.get("zone") or [],  # « zone » : l'île ou la zone
                   "reperes": x.get("reperes") or [],
                   "modifie_le": corr["lieux"].get(x["ext_key"], {}).get("modifie_le"),
                   "verifiee_le": x.get("verifiee_le")} for x in lieux],
        "zones": [{"k": z["ext_key"], "nom": donnees.nom_zone(z), "niveau": z["niveau"], "pays": z["pays"], "parent": z["parent"],
                   "texte": z.get("texte") or "", "activites": z.get("activites") or [], "url": d["chemins"][z["ext_key"]],
                   "modifie_le": corr["zones"].get(z["ext_key"], {}).get("modifie_le")} for z in zones],
        "types": [[libelle, type_] for libelle, type_ in imp.TYPES.items()],
        "libelles": donnees.LIBELLE_TYPE,
        "services": [[cle, libelle, tarif] for cle, libelle, _, tarif in services_port.SERVICES],
        "activites": [[cle, libelle, icone] for cle, (libelle, icone) in corrections.ACTIVITES.items()],
        "site": SITE,
        "a_rattacher": corr["a_rattacher"],
    }


def description_auto(d, lieu):
    """Le texte de tête de la fiche quand le fondateur n'en écrit pas : celui de fiche_auto.construire()."""
    nom = fiche_auto.nom_affiche(d, lieu)
    zone = d["par_cle"][lieu["zone_key"]]
    pays = imp.PAYS[zone["pays"]]
    ou = pays if zone["niveau"] == "pays" else f'{zone["nom"]}, {pays}'
    p = fiche_auto.passages().get(lieu["ext_key"])
    if lieu["type"] == "mouillage" and p:  # D029 : sans description, la fiche affiche à gauche le passage entier
        p = fiche_auto.reecrit(p, fiche_auto.descriptions().get(lieu["ext_key"]))
        texte = attributs_mouillage.nettoyer(attributs_mouillage.colonne_amarrage(p))
        if texte:  # D138 : une escale sans phrase propre dans une ligne partagée n'a pas de colonne mouillage ; le résumé, comme un port
            return texte
    return attributs_mouillage.intro(p, nom) or fiche_auto.resume(nom, fiche_auto.etiquette(lieu), ou, p)


def en_bref(d, lieu, csv_mouillages, csv_ports):
    """Le bref d'un coup d'œil : pictos du mouillage (D016) ou services du port (D013). `csv_mouillages` et `csv_ports` : les
    CSV de relecture lus une fois pour tous les lieux (tableau()), sans quoi chaque lieu les relit en entier."""
    p = fiche_auto.passages().get(lieu["ext_key"])
    if lieu["type"] == "mouillage":
        a = attributs_mouillage.attributs(lieu["ext_key"], p, **csv_mouillages)
        pictos = attributs_mouillage.pictos(a)
        manque = sum(niveau == "inconnu" for *_, niveau in pictos)
        return ([f"{libelle} : {valeur}" for _, _, libelle, valeur, niveau in pictos if niveau != "inconnu"]
                + [texte for _, _, texte in attributs_mouillage.pastilles(a)] + ([f"{manque} à renseigner"] if manque else []))
    nom_fiche = fiche_auto.nom_fiche(d, lieu) if lieu["ext_key"] in d["chemins_lieux"] else ""
    return [f"{libelle} : {'à confirmer' if valeur == '?' else valeur}{f' · {tarif}' if tarif else ''}"
            for _, libelle, _, valeur, tarif in services_port.services(lieu["ext_key"], p, nom_fiche, **csv_ports) if valeur]


def medias_de(cle, photos, videos):
    return {"photos": [{"id": p["id"], "auteur": p["auteur"], "licence": p["licence"]} for p in photos.get(cle, [])],
            "videos": [{"id": v["id"], "titre": v["titre"], "chaine": v["chaine"]} for v in videos.get(cle, [])]}


def lire_csv_mouillages(fondateur):
    """Les arguments de attributs_mouillage.attributs() lus une fois pour tous les lieux : sans eux, chaque lieu relit les CSV
    de relecture en entier (33 s pour les tableaux)."""
    return {"fondateur": fondateur, "faits_web": attributs_mouillage.web(), "rubriques_web": attributs_mouillage.web_rubriques(),
            "faits_ia": attributs_mouillage.ia(), "relus": attributs_mouillage.champs_relus_par_lieu()}


def tableau():
    """Ce que les tableaux montrent en plus de etat() : médias, texte automatique, bref, fiche de mouillage relue."""
    zones, lieux = imp.load()
    d = donnees.charger()
    photos, videos = fiche_auto.photos_validees(), fiche_auto.videos_validees()
    fondateur = attributs_mouillage.corrections()
    relues = {cle for cle, v in fondateur.items() if v.get("relu") == "oui"}
    bref_editable = {cle for cle, *_ in attributs_mouillages.mouillages()}
    csv_mouillages = lire_csv_mouillages(fondateur)
    csv_ports = {"fondateur": services_port.corrections(), "officiel": services_port.officiels()}
    res = {"lieux": {}, "zones": {z["ext_key"]: medias_de(z["ext_key"], photos, videos) for z in zones}}
    for x in lieux:
        if x["type"] in fiche_auto.TYPES:
            res["lieux"][x["ext_key"]] = {**medias_de(x["ext_key"], photos, videos), "description_auto": description_auto(d, x),
                                          "bref": en_bref(d, x, csv_mouillages, csv_ports), "relu": x["ext_key"] in relues,
                                          "bref_editable": x["ext_key"] in bref_editable or x["type"] == "port_marina"}
    return res


def services(cle):
    """Valeurs automatiques (site officiel, guide, OSM) et choix du fondateur pour un port."""
    d = donnees.charger()
    lieu = next((x for x in d["lieux"] if x["ext_key"] == cle), None)
    nom_fiche = fiche_auto.nom_fiche(d, lieu) if lieu else ""
    auto = services_port.automatique(fiche_auto.passages().get(cle), nom_fiche, services_port.officiels().get(cle))
    return {"auto": auto, "fondateur": services_port.corrections().get(cle, {})}


def verifier_services(entree):
    res = {}
    for cle, _, _, avec_tarif in services_port.SERVICES:
        valeur = entree.get(cle, "")
        tarif = entree.get(f"{cle}_tarif", "") if avec_tarif else ""
        if valeur not in VALEURS_SERVICE or tarif not in TARIFS:
            raise ValueError("Valeur de service inconnue.")
        res.update({k: v for k, v in ((cle, valeur), (f"{cle}_tarif", tarif)) if v})
    return res


def preparer_lieu(entree, zones, lieux_src, corr, courants):
    """(clé, valeurs contrôlées, source) ; un champ absent du formulaire (la carte n'a ni description ni activités,
    les tableaux n'ont ni zone ni repères) garde sa valeur actuelle."""
    cle = entree.get("k")
    if not cle:
        cle, source = corrections.nouvelle_cle(), None
    elif cle in lieux_src:
        source = lieux_src[cle]
    elif corr["lieux"].get(cle, {}).get("nouveau"):
        source = None
    else:
        raise ValueError("Lieu inconnu.")
    entree = {**{k: courants.get(cle, {}).get(k) for k in ("description", "activites", "zone", "reperes", "verifiee_le")}, **entree}
    return cle, corrections.verifier_lieu(entree, source, zones), source


def preparer_zone(entree, zones, courantes):
    cle = entree.get("k")
    if cle not in zones:
        raise ValueError("Zone inconnue.")
    entree = {"activites": courantes[cle].get("activites"), **entree}
    return cle, corrections.verifier_zone(entree, zones[cle], zones), zones[cle]


def enregistrer_services(cle, entree):
    choix = verifier_services(entree)
    actuel = {k: v for k, v in services_port.corrections().get(cle, {}).items() if k not in ("lieu", "nom")}
    if choix != actuel:
        services_ports.run({cle: choix})


def enregistrer_lieu(entree):
    zones, lieux_src = sources()
    corr = corrections.lire()
    cle, valeurs, source = preparer_lieu(entree, zones, lieux_src, corr, {x["ext_key"]: x for x in imp.load()[1]})
    corrections.poser(corr, "lieux", cle, valeurs, source)
    corrections.ecrire(corr)
    if valeurs["type"] == "port_marina" and "services" in entree:
        enregistrer_services(cle, entree["services"])
    return cle


def enregistrer_zone(entree):
    zones, _ = sources()  # niveau, pays et clés ne changent pas : les sources suffisent
    corr = corrections.lire()
    cle, valeurs, source = preparer_zone(entree, zones, {z["ext_key"]: z for z in imp.load()[0]})
    corrections.poser(corr, "zones", cle, valeurs, source)
    corrections.ecrire(corr)
    return cle


def enregistrer_lignes(entree):
    """Les lignes modifiées des tableaux, d'un coup : si une seule est fausse, rien n'est écrit."""
    zones, lieux_src = sources()
    z_courantes, l_courants = imp.load()
    l_courants, z_courantes = {x["ext_key"]: x for x in l_courants}, {z["ext_key"]: z for z in z_courantes}
    corr = corrections.lire()
    a_poser, erreurs = [], []
    for rubrique, lignes in (("lieux", entree.get("lieux", [])), ("zones", entree.get("zones", []))):
        for ligne in lignes:
            try:
                a_poser.append((rubrique, *(preparer_lieu(ligne, zones, lieux_src, corr, l_courants) if rubrique == "lieux"
                                            else preparer_zone(ligne, zones, z_courantes))))
            except ValueError as err:
                erreurs.append(f"{ligne.get('nom') or ligne.get('k')} : {err}")
    if erreurs:
        raise ValueError(" ".join(erreurs))
    for rubrique, cle, valeurs, source in a_poser:
        corrections.poser(corr, rubrique, cle, valeurs, source)
    corrections.ecrire(corr)
    return {"n": len(a_poser), "etat": etat(), "tableau": tableau()}


def bref(cle):
    """Le formulaire du mouillage en bref (etl/attributs_mouillages.py, D016) ou du port (etl/attributs_ports.py, D052), tel quel."""
    for lieu, nom, zone, chemin, passage in attributs_mouillages.mouillages():
        if lieu == cle:
            return {"html": attributs_mouillages.carte(lieu, nom, zone, chemin, passage, attributs_mouillage.corrections())}
    for lieu, nom, zone, nom_fiche, passage, x in attributs_ports.ports():
        if lieu == cle:
            return {"html": attributs_ports.carte(lieu, nom, zone, nom_fiche, passage, x, attributs_port.corrections(services_port.CORRECTIONS),
                                                  donnees.charger()["chemins_lieux"].get(cle, ""))}
    raise ValueError("Ce lieu n'a pas encore de fiche : le bref se remplit une fois le lieu publié et placé.")


def enregistrer_bref(entree):
    """Le formulaire En bref d'un mouillage ou d'un port, selon le type du lieu."""
    cle, valeurs = entree.get("k"), entree.get("valeurs") or {}
    if cle_connue(cle)["type"] == "port_marina":
        return {"relus": attributs_ports.enregistrer({cle: valeurs})}
    return {"relus": attributs_mouillages.enregistrer({cle: valeurs})}


def agir_source(entree):
    """Ajouter, retirer, ne plus suivre une adresse source d'une fiche ou d'une zone (sources_lieu.py)."""
    zones, lieux = imp.load()
    return sources_lieu.agir(entree, {z["ext_key"]: {**z, "nom": donnees.nom_zone(z)} for z in zones},
                             {x["ext_key"]: x for x in lieux})


def cle_connue(cle):
    zones, lieux = imp.load()
    cible = next((x for x in lieux + zones if x["ext_key"] == cle), None)
    if not cible:
        raise ValueError("Lieu ou zone inconnu.")
    return cible


def media(entree):
    cible = cle_connue(entree.get("k"))
    cle, action = cible["ext_key"], entree.get("action")
    if action == "ajouter_photo":
        medias.ajouter_photo(cle, cible["nom"], entree.get("contenu"), entree.get("auteur"), entree.get("alt"))
    elif action in ("retirer_photo", "premiere_photo"):
        medias.ranger_photo(cle, entree.get("id"), action.split("_")[0])
    elif action == "ajouter_video":
        medias.ajouter_video(cle, entree.get("lien"))
    elif action == "retirer_video":
        medias.retirer_video(cle, entree.get("id"))
    else:
        raise ValueError("Action inconnue.")
    return medias_de(cle, fiche_auto.photos_validees(), fiche_auto.videos_validees())


def photo_vers_fiche(entree):
    """Photo d'un avis → galerie de la fiche (ajouter : à la fin ; principale : en tête ; remplacer : seule), crédit au pseudo,
    licence Portolea (cession des CGU) ; publiée au passage si elle attendait la relecture."""
    position = moderation.VERS_FICHE.get(entree.get("mode"))
    if not position:
        raise ValueError("Choix inconnu.")
    p = moderation.photo(entree.get("id"))
    cible = cle_connue(p["ext_key"])
    if any(g.get("avis_photo") == p["id"] for g in medias.lire(fiche_auto.PHOTOS_VALIDEES).get(cible["ext_key"], [])):
        raise ValueError("Cette photo est déjà sur la fiche.")
    contenu = base64.b64encode(moderation.telecharger(p["chemin"])).decode()
    medias.ajouter_photo(cible["ext_key"], cible["nom"], contenu, p["pseudo"], p.get("legende") or cible["nom"], position, {"avis_photo": p["id"]})
    if p["statut"] != "publie":
        moderation.decider({"genre": "photo", "id": p["id"], "action": "publier"})
    return {"ok": True}


# ---- Avis → score : comparaison, export, écarts à arbitrer (D072, docs/AVIS.md §10) ----
ARBITRAGES = RACINE / "data/admin/arbitrages.json"  # {lieu : {écart : n avis vus}} : « Garder » et « Attendre » le taisent jusqu'au prochain avis
ORDRE_ECARTS = {"securite": 0, "fait": 1, "confort": 2, "etoiles": 3}


def fiche_avis(lieu, d, csv_mouillages=None):
    """(attributs, genre) d'un lieu, comme la fiche les voit, pour y confronter ses avis."""
    if lieu["type"] == "port_marina":
        nom = fiche_auto.nom_fiche(d, lieu) if lieu["ext_key"] in d["chemins_lieux"] else ""
        return page_lieu.attributs_du_port(lieu, {}, nom), "port"
    return attributs_mouillage.attributs(lieu["ext_key"], fiche_auto.passages().get(lieu["ext_key"]), **(csv_mouillages or {})), "mouillage"


def comparer_avis(liste):
    """Chaque avis face à la fiche (vues « À valider » et « Avis ») : par critère, valeur de la fiche, état (complete, confirme,
    ecart, conflit) et note avant → après cet avis ; Portolea score avant → après."""
    if not liste:
        return
    par = {x["ext_key"]: x for x in imp.load()[1]}
    d, csv_m, publies, fiches = donnees.charger(), lire_csv_mouillages(attributs_mouillage.corrections()), evaluation.lire_avis(), {}
    for x in liste:
        lieu = par.get(x["ext_key"])
        if not lieu:
            continue
        if x["ext_key"] not in fiches:
            fiches[x["ext_key"]] = fiche_avis(lieu, d, csv_m)
        a, genre = fiches[x["ext_key"]]
        moi = {"id": x["id"], "note": x["note"], "visite": (x.get("visite") or "")[:7], "confiance": x.get("role") not in ("", "membre", None),
               "criteres": x.get("criteres") or {}, "conditions": x.get("conditions") or {}, "faits": x.get("faits") or {}}
        autres = [y for y in publies.get(x["ext_key"], []) if y.get("id") != x["id"]]
        avant, apres = evaluation.evaluer(a, autres, genre), evaluation.evaluer(a, autres + [moi], genre)
        notes_avant, notes_apres = ({c["cle"]: c["note"] for c in s["criteres"]} for s in (avant, apres))
        crits = {}
        for cle, v in evaluation.criteres_avis(moi).items():
            if cle in notes_avant:
                vf = evaluation.critere(a, cle, genre)[0]
                crits[cle] = {"fiche": evaluation.R.LIBELLE_VALEUR.get((cle, vf), vf), "etat": evaluation.etat_avis(cle, vf, v, genre),
                              "avant": notes_avant[cle], "apres": notes_apres[cle]}
        x["comparaison"] = {"criteres": crits, "score": [avant["note"], apres["note"]]}


def exporter_avis():
    """Relance etl/avis_membres.py après une décision sur un avis : la prochaine mise à jour du site en tient compte sans attendre la nuit."""
    try:
        rows = avis_membres.lignes(*avis_membres.telecharger(avis_membres.configuration()))
    except SystemExit as err:
        return f"Export des avis impossible : {err}"
    avis_membres.ecrire(rows)
    attributs_mouillage.evaluation._AVIS = None
    return f"{len(rows)} avis publiés exportés : « Mettre à jour le site » pour recalculer les scores."


def decider_moderation(entree):
    res = {"ligne": moderation.decider(entree)}
    if entree.get("genre") == "avis":
        res["export"] = exporter_avis()
    return res


def ecarts_avis():
    """Ce que les avis exportés contredisent sur les fiches (sécurité, faits, confort, étoiles), moins ce qui attend un nouvel avis."""
    par = {x["ext_key"]: x for x in imp.load()[1]}
    d, csv_m, attente, o = donnees.charger(), lire_csv_mouillages(attributs_mouillage.corrections()), medias.lire(ARBITRAGES), []
    for k, liste in evaluation.lire_avis().items():
        if k not in par:
            continue
        a, genre = fiche_avis(par[k], d, csv_m)
        o += [{**e, "k": k} for e in evaluation.ecarts(a, liste, genre) if attente.get(k, {}).get(e["cle"], 0) < e["n"]]
    return {"ecarts": sorted(o, key=lambda e: ORDRE_ECARTS[e["type"]])}


def arbitrer(entree):
    """garder : la valeur de la fiche devient celle du fondateur ; adopter : celle des avis ; attendre : rien jusqu'au prochain avis.
    « Garder » se tait aussi jusqu'au prochain avis contraire (les avis restent loin de la fiche)."""
    k, cle, decision = entree.get("k"), entree.get("cle"), entree.get("decision")
    if decision not in ("garder", "adopter", "attendre"):
        raise ValueError("Décision inconnue.")
    lieu = cle_connue(k)
    a, genre = fiche_avis(lieu, donnees.charger())
    e = next((x for x in evaluation.ecarts(a, evaluation.lire_avis().get(k, []), genre) if x["cle"] == cle), None)
    if not e:
        raise ValueError("Cet écart n'existe plus.")
    if decision != "attendre" and cle != "etoiles":
        valeur = str(e["valeur_fiche" if decision == "garder" else "valeur"])
        if lieu["type"] == "port_marina":
            f = attributs_port.corrections(services_port.CORRECTIONS)
            f.setdefault(k, {})[cle] = valeur
            attributs_ports.ecrire(f, services_port.CORRECTIONS)
        else:
            f = attributs_mouillage.corrections()
            f.setdefault(k, {})[cle] = valeur
            attributs_mouillages.ecrire(f)
    if decision != "adopter":
        attente = medias.lire(ARBITRAGES)
        attente.setdefault(k, {})[cle] = e["n"]
        medias.ecrire(ARBITRAGES, attente)
    return {"ok": True}


# ---- Export et import des fiches (fichier JSON) ----

FORMAT = "portolea-fiches"
CHAMPS_FICHE = ("nom", "sous_type", "zone_key", "lat", "lon", "coord_status", "nature_repere", "zone", "note", "statut_publication",
                "description", "activites", "reperes")
LIBELLES_CHAMPS = {"nom": "Nom", "sous_type": "Type", "zone_key": "Île ou zone", "lat": "Latitude", "lon": "Longitude",
                   "coord_status": "Position", "note": "Note", "statut_publication": "Publication", "description": "Description",
                   "activites": "Activités", "parent": "Rattachement", "texte": "Texte", "nature_repere": "Nature du repère", "zone": "Zone",
                   "reperes": "Repères"}


def formulaire(x):
    """Les champs modifiables d'un lieu, tels que le fichier d'export les donne."""
    return {"nom": x["nom"], "sous_type": x["sous_type"] or "", "zone_key": x["zone_key"], "lat": x["lat"], "lon": x["lon"],
            "coord_status": x["coord_status"], "note": x["note"] or "", "statut_publication": x["statut_publication"],
            "description": x.get("description") or "", "activites": x.get("activites") or [],
            "nature_repere": x.get("nature_repere") or "", "zone": x.get("zone") or [], "reperes": x.get("reperes") or []}


def formulaire_zone(z):
    return {"nom": z["nom"], "parent": z["parent"] or "", "texte": z.get("texte") or "", "activites": z.get("activites") or []}


def contenu_fiche(d, lieu, redigees, photos, videos, faits_web, documents, csv_mouillages, csv_ports):
    """Ce que la page publiée du lieu montre, sans mise en page (lecture seule), avec les fonctions de site/page_lieu.construire."""
    cle = lieu["ext_key"]
    proches = page_lieu.voisins(d, lieu)
    fiche = redigees.get(cle) or fiche_auto.construire(d, lieu, [(v, page_lieu.distance(lieu, v)) for v in proches],
                                                       photos.get(cle, []), videos.get(cle, []))
    zone = d["par_cle"][lieu["zone_key"]]
    ou = imp.PAYS[zone["pays"]] if zone["niveau"] == "pays" else f'{zone["nom"]}, {imp.PAYS[zone["pays"]]}'
    guide = fiche.get("guide")
    res = {"adresse": SITE + d["chemins_lieux"][cle], "titre": fiche["nom"], "resume": fiche["resume"], "en_bref": fiche["en_bref"]}
    if guide:
        res["guide"] = {"passage": guide["titre"], "colonnes": guide["colonnes"], "contexte": guide["contexte"]}
    res.update({r: fiche[r] for r in ("regles", "arriver", "attributs", "services", "a_terre", "a_voir") if fiche.get(r)})  # fiche rédigée
    res["faq"] = fiche["faq"]
    if lieu["type"] == "mouillage":
        a = attributs_mouillage.attributs(cle, fiche.get("guide_source") or guide or fiche_auto.passages().get(cle), redige=fiche.get("criteres"),
                                         **csv_mouillages)
        abrites, exposes = page_lieu.abri_secteurs(fiche, a)
        rubriques = page_lieu.rubriques_mouillage(a, abrites, exposes)
        res.update({"le_mouillage": rubriques, "abrite_de": abrites, "houle_de": exposes,
                    "faits_du_web": {r: [v for v, _ in liste] for r, liste in faits_web.get(cle, {}).items()},
                    "faq": page_lieu.faq_mouillage(fiche, lieu, abrites, exposes, proches, ou, rubriques)})
    if lieu["type"] == "port_marina":
        res["services_du_port"] = [[libelle, valeur, tarif] for _, libelle, _, valeur, tarif
                                   in services_port.services(cle, guide, fiche_auto.nom_fiche(d, lieu), **csv_ports)]
        res["documents"] = documents.get(cle, [])
    res["reglementation"] = [{"type": f["properties"]["t"], "nom": f["properties"]["n"]} for f in page_lieu.reglementation(lieu)["features"]]
    res["voisins"] = [{"nom": v["nom"], "distance": page_lieu.distance(lieu, v), "adresse": SITE + d["chemins_lieux"][v["ext_key"]]}
                      for v in proches if v["ext_key"] in d["chemins_lieux"]]
    res["photos"] = [{**p, "image": f'{SITE}/assets/photos/{p["id"]}-960.webp'} for p in fiche.get("photos", [])]
    res["videos"] = fiche.get("videos", [])
    return res


def exporter(cles=None):
    """Les fiches, lieux et zones (celles de `cles` : la liste affichée, sinon toutes) : ce que l'import sait modifier,
    plus « info » et « fiche » (lecture seule : le contenu de la page publiée)."""
    zones, lieux = imp.load()
    d = donnees.charger()
    photos, videos = fiche_auto.photos_validees(), fiche_auto.videos_validees()
    services, csv_mouillages = services_port.corrections(), lire_csv_mouillages(attributs_mouillage.corrections())
    csv_ports = {"fondateur": services, "officiel": services_port.officiels()}
    passages = {cle: p for cle, *_, p in attributs_mouillages.mouillages()}
    par_cle = {z["ext_key"]: z for z in zones}
    redigees = {f["lieu"]: f for f in (json.loads(p.read_text(encoding="utf-8")) for p in sorted((page_lieu.CONTENU / "lieux").glob("*.json")))}
    faits_web, documents = attributs_mouillage.web_rubriques(), page_lieu.documents_ports()
    escales = {}  # zone -> escales qui ont leur page, sous-zones comprises
    for x in lieux:
        if x["type"] in fiche_auto.TYPES and x["ext_key"] in d["chemins_lieux"]:
            for z in page_lieu.ancetres(d, x["zone_key"]):
                escales.setdefault(z["ext_key"], []).append({"nom": x["nom"], "type": donnees.LIBELLE_TYPE[x["type"]],
                                                             "adresse": SITE + d["chemins_lieux"][x["ext_key"]]})

    def medias_(cle):
        return ({"videos": [f'https://www.youtube.com/watch?v={v["id"]}' for v in videos.get(cle, [])]},
                [f'{p["auteur"]} ({p["licence"]})' for p in photos.get(cle, [])])

    res_lieux = []
    for x in (x for x in lieux if cles is None or x["ext_key"] in cles):
        cle, zone = x["ext_key"], par_cle[x["zone_key"]]
        liens, credits = medias_(cle)
        f = {"cle": cle, **formulaire(x), **liens}
        if x["type"] == "port_marina":
            f["services"] = {c: services.get(cle, {}).get(c, "") for c in services_ports.CHAMPS}
        if cle in passages:
            a = attributs_mouillage.attributs(cle, passages[cle], **csv_mouillages)
            f["bref"] = {c: str(a.get(c, "")) for c in attributs_mouillages.CHAMPS}
        f["info"] = {"type": donnees.LIBELLE_TYPE[x["type"]], "pays": imp.PAYS[zone["pays"]], "fiche": d["chemins_lieux"].get(cle),
                     "photos": credits, **({"texte_des_guides": description_auto(d, x)} if x["type"] in fiche_auto.TYPES else {})}
        if x["type"] in fiche_auto.TYPES and x["lat"] is not None and cle in d["chemins_lieux"]:
            f["fiche"] = contenu_fiche(d, x, redigees, photos, videos, faits_web, documents, csv_mouillages, csv_ports)
        res_lieux.append(f)
    res_zones = []
    for z in (z for z in zones if cles is None or z["ext_key"] in cles):
        cle = z["ext_key"]
        liens, credits = medias_(cle)
        res_zones.append({"cle": cle, **formulaire_zone(z), **liens,
                          "info": {"niveau": z["niveau"], "pays": imp.PAYS[z["pays"]], "page": d["chemins"][cle], "photos": credits},
                          "fiche": {"adresse": SITE + d["chemins"][cle], "escales": escales.get(cle, []),
                                    "photos": [{**p, "image": f'{SITE}/assets/photos/{p["id"]}-960.webp'} for p in photos.get(cle, [])],
                                    "videos": videos.get(cle, [])}})
    aide = {
        "cle": "Identifiant de la fiche. Sans clé, un lieu devient un nouveau point (en brouillon si « statut_publication » manque).",
        "champs": "Un champ absent garde sa valeur actuelle ; « info » et « fiche » sont en lecture seule et ignorées à l'import.",
        "fiche": "Le contenu de la page publiée : résumé, en bref, passage du guide, rubriques du mouillage, faits du web, services "
                 "et documents du port, réglementation, voisins, questions, photos (avec lien de l'image) et vidéos. Les lieux "
                 "sans page (repères, brouillons, sans position) n'en ont pas ; pour une zone : sa page, ses escales et ses médias.",
        "sous_type": list(imp.TYPES), "coord_status": {"ok": "vérifiée", "approx": "à vérifier", "nc": "sans position (lat et lon à null)"},
        "nature_repere": {"mouillage": "le point est dans le mouillage", "repere": "bourg, quai, pointe ou îlet à proximité ; "
                          "le secteur de mouillage reste à tracer", "": "non précisée"},
        "zone": "Polygone de la zone de mouillage : liste de sommets [longitude, latitude], trois au moins, vide sinon (D026). "
                "Avec une zone, le point d'un mouillage (nature « mouillage » ou vide) devient son centre.",
        "statut_publication": list(corrections.PUBLICATION), "activites": {k: v[0] for k, v in corrections.ACTIVITES.items()},
        "description": "Vide : le texte tiré des guides (info.texte_des_guides) reste sur la fiche.",
        "services": "Ports : oui, non, ? (à confirmer) ; tarifs : gratuit, payant ; vide = automatique.",
        "bref": {c: list(v) if v else "texte libre" for c, _, v in attributs_mouillage.CHAMPS},
        "videos": "Liens YouTube, trois au plus, publics et intégrables : la liste remplace celle de la fiche. Les photos s'envoient depuis l'admin.",
        "reperes": {"forme": "Liste de {nom, genre, lon, lat}, autant que voulu ; la liste remplace celle de la fiche.",
                    "genre": {g: v[0] for g, v in corrections.GENRES_REPERE.items()}, "sans genre": "lu dans le nom (« Ponton… », « Épave… »)"},
        "a_rattacher": "Tracés importés de Google Earth sans lieu (sans nom, nom inconnu ou ambigu), en lecture seule : "
                       "à rattacher, à transformer en mouillage ou à écarter dans l'admin (carte, onglet « À rattacher »).",
    }
    res = {"format": FORMAT, "version": 1, "exporte_le": time.strftime("%Y-%m-%d %H:%M"), "aide": aide, "zones": res_zones, "lieux": res_lieux}
    if cles is None:
        res["a_rattacher"] = corrections.lire()["a_rattacher"]
    return res


def _montrer(v):
    if isinstance(v, list):
        v = ", ".join(map(str, v))
    v = "—" if v in (None, "") else str(v)
    return v if len(v) <= 60 else v[:57] + "…"


def _ecarts(avant, apres):
    egal = lambda a, b: a == b or (isinstance(a, float) and isinstance(b, float) and abs(a - b) < 1e-7)  # noqa: E731
    montrer = lambda c, v: (f"{len(v)} polygone(s), {sum(len(a) for a in v)} sommets" if c == "zone"  # noqa: E731
                            else _montrer([r["nom"] for r in v]) if c == "reperes" else _montrer(v))
    return [f"{LIBELLES_CHAMPS[c]} : {montrer(c, avant[c])} → {montrer(c, apres[c])}" for c in apres if not egal(avant[c], apres[c])]


def importer(entree):
    """Aperçu des changements d'un fichier exporté puis modifié ; avec « appliquer », leur écriture. Une fiche fausse bloque tout."""
    if entree.get("kml"):
        return importer_kml(entree)
    try:
        fichier = json.loads(entree.get("contenu") or "")
    except ValueError:
        raise ValueError("Ce fichier n'est pas un JSON lisible.") from None
    if not isinstance(fichier, dict) or fichier.get("format") != FORMAT:
        raise ValueError("Ce fichier n'est pas un export de fiches Portolea (bouton « Exporter »).")
    zones_src, lieux_src = sources()
    zones_c, lieux_c = imp.load()
    zones_c, lieux_c = {z["ext_key"]: z for z in zones_c}, {x["ext_key"]: x for x in lieux_c}
    corr, services, csv_mouillages = corrections.lire(), services_port.corrections(), lire_csv_mouillages(attributs_mouillage.corrections())
    passages = {cle: p for cle, *_, p in attributs_mouillages.mouillages()}
    videos = fiche_auto.videos_validees()
    deja = {(x["zone_key"], donnees.slug(x["nom"])): x["ext_key"] for x in lieux_c.values()}
    plan = {"services": {}, "bref": {}, "videos": {}}
    changements, erreurs = [], []

    def plan_videos(cle, liens):
        if not isinstance(liens, list):
            raise ValueError("« videos » : une liste de liens YouTube")
        ids = list(dict.fromkeys(medias.id_video(lien) for lien in liens))
        if len(ids) > medias.MAX_VIDEOS:
            raise ValueError("trois vidéos au plus (D009)")
        actuelles = {v["id"]: v for v in videos.get(cle, [])}
        if ids == list(actuelles):
            return []
        plan["videos"][cle] = [actuelles.get(i) or medias.infos_video(i) for i in ids]  # une nouvelle vidéo est vérifiée ici
        return [f"Vidéos : {len(actuelles)} → {len(ids)}"]

    def lieu(f):
        cle = f.get("cle") or None
        if cle and cle not in lieux_c:
            raise ValueError("clé inconnue")
        x = lieux_c.get(cle)
        base = formulaire(x) if x else {"sous_type": "Point de mouillage publié", "note": "", "statut_publication": "brouillon",
                                        "description": "", "activites": [], "coord_status": "nc" if f.get("lat") in (None, "") else "ok"}
        entree_ = {"k": cle, **base, **{c: f[c] for c in CHAMPS_FICHE if c in f}}
        if not cle and deja.get((entree_.get("zone_key"), donnees.slug(entree_.get("nom") or ""))):
            raise ValueError(f"ce lieu existe déjà ({deja[(entree_['zone_key'], donnees.slug(entree_['nom']))]}) : donner sa clé pour le modifier")
        cle, valeurs, source = preparer_lieu(entree_, zones_src, lieux_src, corr, lieux_c)
        details = _ecarts(formulaire(x), formulaire(valeurs)) if x else [f"Nouveau point : {imp.PAYS[zones_src[valeurs['zone_key']]['pays']]}, "
                                                                          f"{valeurs['statut_publication']}"]
        corrections.poser(corr, "lieux", cle, valeurs, source)
        deja[(valeurs["zone_key"], donnees.slug(valeurs["nom"]))] = cle
        if "services" in f:
            if valeurs["type"] != "port_marina":
                raise ValueError("« services » ne vaut que pour un port ou une marina")
            choix = verifier_services(f["services"])
            actuel = {k: v for k, v in services.get(cle, {}).items() if k not in ("lieu", "nom")}
            if choix != actuel:
                plan["services"][cle] = choix
                details.append(f"Services : {_montrer([f'{k} {v}' for k, v in choix.items()])}")
        if "bref" in f:
            if cle not in passages:
                raise ValueError("« bref » ne vaut que pour un mouillage qui a sa fiche")
            inconnus = set(f["bref"]) - set(attributs_mouillages.CHAMPS)
            if inconnus:
                raise ValueError(f"champ de bref inconnu : {', '.join(sorted(inconnus))}")
            a = attributs_mouillage.attributs(cle, passages[cle], **csv_mouillages)
            actuel = {c: str(a.get(c, "")) for c in attributs_mouillages.CHAMPS}
            voulu = {**actuel, **{c: str(v) for c, v in f["bref"].items()}}
            change = [c for c in actuel if (set(attributs_mouillage._liste(voulu[c])) != set(attributs_mouillage._liste(actuel[c]))
                                            if c in attributs_mouillages.MULTIPLES else voulu[c] != actuel[c])]
            if change:
                auto = attributs_mouillage.automatique(passages[cle])
                for c in change:
                    attributs_mouillages.colonne_fondateur(c, voulu[c], auto.get(c, ""))  # lève sur une valeur refusée
                plan["bref"][cle] = voulu  # comme le formulaire de D016 : toutes les valeurs affichées
                details.append("Bref : " + ", ".join(f"{c} {_montrer(actuel[c])} → {_montrer(voulu[c])}" for c in change))
        if "videos" in f:
            details += plan_videos(cle, f["videos"])
        return {"genre": "lieu", "action": "modifier" if x else "creer", "cle": cle, "nom": valeurs["nom"], "details": details}

    def zone(f):
        z = zones_c.get(f.get("cle"))
        if not z:
            raise ValueError("zone inconnue (l'import ne crée pas de zone)")
        entree_ = {"k": z["ext_key"], **formulaire_zone(z), **{c: f[c] for c in ("nom", "parent", "texte", "activites") if c in f}}
        cle, valeurs, source = preparer_zone(entree_, zones_src, zones_c)
        details = _ecarts(formulaire_zone(z), formulaire_zone(valeurs))
        corrections.poser(corr, "zones", cle, valeurs, source)
        if "videos" in f:
            details += plan_videos(cle, f["videos"])
        return {"genre": "zone", "action": "modifier", "cle": cle, "nom": valeurs["nom"], "details": details}

    for rubrique, traiter in (("zones", zone), ("lieux", lieu)):
        for f in fichier.get(rubrique) or []:
            try:
                c = traiter(f)
                if c["details"]:
                    changements.append(c)
            except (ValueError, KeyError, TypeError, AttributeError) as err:  # fichier modifié à la main : tout écart devient un message
                erreurs.append(f"{f.get('nom') or f.get('cle') or '?'} : {err}" if isinstance(f, dict) else f"entrée illisible : {f!r}"[:120])
    res = {"changements": changements, "erreurs": erreurs}
    if not entree.get("appliquer"):
        return res
    if erreurs:
        raise ValueError(f"{len(erreurs)} fiche(s) refusée(s) : rien n'est importé.")
    corrections.ecrire(corr)
    if plan["services"]:
        services_ports.run(plan["services"])
    if plan["bref"]:
        attributs_mouillages.enregistrer(plan["bref"])
    if plan["videos"]:
        toutes = medias.lire(fiche_auto.VIDEOS_VALIDEES)
        toutes.update(plan["videos"])
        medias.ecrire(fiche_auto.VIDEOS_VALIDEES, toutes)
    return {**res, "etat": etat(), "tableau": tableau()}


# ---- Tracés de Google Earth (D026) : import d'un KML ou KMZ, tracés à rattacher ----

def importer_kml(entree):
    """Un .kml ou .kmz exporté de Google Earth : aperçu (zones et repères par lieu, tracés à rattacher), puis, avec
    « appliquer », écriture par etl/zones_mouillages.py (mêmes règles que la ligne de commande)."""
    nom = Path(entree.get("fichier") or "trace.kml").name
    suffixe = Path(nom).suffix.lower()
    if suffixe not in (".kml", ".kmz"):
        raise ValueError("Un fichier .kml ou .kmz exporté de Google Earth (Fichier › Exporter en fichier KML).")
    with tempfile.TemporaryDirectory() as dossier:
        chemin = Path(dossier) / f"trace{suffixe}"
        chemin.write_bytes(base64.b64decode(entree["kml"].split(",", 1)[-1]))
        try:
            geojson = zones_mouillages.lire(chemin)
        except Exception as err:  # noqa: BLE001 : XML abîmé, KMZ sans KML… : le message suffit
            raise ValueError(f"Fichier Google Earth illisible : {err!r}") from None
    zones_src, lieux_src = sources()
    courants = {x["ext_key"]: x for x in imp.load()[1]}
    corr = corrections.lire()
    par_lieu, a_rattacher = zones_mouillages.planifier(geojson, corr, courants, zones_mouillages.lire_noms(), fichier=nom)
    changements = []
    for cle, trace in par_lieu.items():
        x, details = courants[cle], []
        if trace["zone"] and corrections._zone(trace["zone"]) != (x.get("zone") or []):
            details.append(f"Zone : {len(x.get('zone') or [])} → {len(trace['zone'])} polygone(s)")
        if trace["reperes"] and corrections._reperes(trace["reperes"]) != (x.get("reperes") or []):
            details.append(f"Repères : {_montrer([r['nom'] for r in x.get('reperes') or []])} → {_montrer([r['nom'] for r in trace['reperes']])}")
        if details:
            changements.append({"genre": "lieu", "action": "modifier", "cle": cle, "nom": x["nom"], "details": details})
    erreurs = []
    try:  # mêmes contrôles qu'à l'écriture, sur une copie
        zones_mouillages.appliquer(par_lieu, a_rattacher, copy.deepcopy(corr), courants, lieux_src, zones_src)
    except ValueError as err:
        erreurs.append(str(err))
    res = {"changements": changements, "erreurs": erreurs,
           "a_rattacher": [{"nom": t["nom"] or "sans nom", "raison": t["raison"], "genre": t["geometrie"]["type"]} for t in a_rattacher]}
    if not entree.get("appliquer"):
        return res
    if erreurs:
        raise ValueError(erreurs[0])
    zones_mouillages.appliquer(par_lieu, a_rattacher, corr, courants, lieux_src, zones_src)
    corrections.ecrire(corr)
    return {**res, "etat": etat(), "tableau": tableau()}


def trace(entree):
    """Un tracé à rattacher : « rattacher » à un lieu (polygone de sa zone, ou repère), « creer » un mouillage en brouillon
    autour de lui, ou « ignorer » ; un tracé rattaché le reste quand le même fichier est réimporté."""
    corr = corrections.lire()
    t = next((t for t in corr["a_rattacher"] if t["id"] == entree.get("id")), None)
    if not t:
        raise ValueError("Tracé inconnu : déjà traité ?")
    geom, action, cle = t["geometrie"], entree.get("action"), None
    if action == "ignorer":
        corr["traces_ignorees"].append(t["id"])
    elif action in ("rattacher", "creer"):
        zones_src, lieux_src = sources()
        courants = {x["ext_key"]: x for x in imp.load()[1]}
        if action == "rattacher":
            x = courants.get(entree.get("cle"))
            if not x:
                raise ValueError("Lieu inconnu.")
            nouvelle = {"k": x["ext_key"], **{k: x.get(k) for k in corrections.CHAMPS_LIEU}}
        else:
            nom = " ".join((entree.get("nom") or "").split())
            if not nom:
                raise ValueError("Donnez un nom au nouveau mouillage.")
            lat, lon = corrections.centroide([geom["coordinates"]]) if geom["type"] == "Polygon" else geom["coordinates"][::-1]
            c = math.cos(math.radians(lat))
            proche = min((x for x in courants.values() if x["lat"] is not None),
                         key=lambda x: (x["lat"] - lat) ** 2 + ((x["lon"] - lon) * c) ** 2)
            nouvelle = {"k": None, "nom": nom, "sous_type": "Point de mouillage publié", "zone_key": proche["zone_key"], "lat": lat,
                        "lon": lon, "coord_status": "ok", "statut_publication": "brouillon", "nature_repere": "mouillage",
                        "note": f"Tracé Google Earth ({t['fichier']})"}
        if geom["type"] == "Polygon":
            nouvelle["zone"] = (nouvelle.get("zone") or []) + [geom["coordinates"]]
        else:
            sans_nom = zones_mouillages.SANS_NOM.search(zones_mouillages._norm(t["nom"]))
            nouvelle["reperes"] = (nouvelle.get("reperes") or []) + [{"nom": "" if sans_nom else t["nom"], "genre": corrections.genre_repere(t["nom"]),
                                                                     "lon": geom["coordinates"][0], "lat": geom["coordinates"][1]}]
        cle, valeurs, source = preparer_lieu(nouvelle, zones_src, lieux_src, corr, courants)
        corrections.poser(corr, "lieux", cle, valeurs, source)
        corr["rattachements"][t["id"]] = cle
    else:
        raise ValueError("Action inconnue.")
    corr["a_rattacher"] = [u for u in corr["a_rattacher"] if u["id"] != t["id"]]
    corrections.ecrire(corr)
    return {"k": cle, "etat": etat(), "tableau": tableau()}


def langues_actives():
    """Les langues déjà traduites une première fois (data/traductions/<lg>.csv) : « Mettre en ligne » les tient à jour (D043).
    Une langue s'ouvre en lançant une fois `python3 etl/traduire.py <lg>` à la main."""
    return sorted(p.stem for p in (RACINE / "data/traductions").glob("??.csv"))


def construire():
    """Traduit les blocs nouveaux ou modifiés dans les langues actives, puis assemble le site (D043). En ligne (D082) : ni
    traduction (pas de `claude` dans le codespace) ni construction (plus longue que la patience du relais : 504), GitHub
    construit dev.portolea.com après la poussée."""
    if CODESPACE:
        threading.Thread(target=deployer_dev, daemon=True).start()
        return {"ok": True, "en_ligne": True}
    debut, sortie, ok = time.time(), "", True
    langues = langues_actives()
    if langues:
        r = subprocess.run([sys.executable, str(RACINE / "etl/traduire.py"), *langues], cwd=RACINE, capture_output=True, text=True, timeout=600)
        sortie, ok = r.stdout + r.stderr, r.returncode == 0
    r = subprocess.run([sys.executable, str(RACINE / "site/build.py")], cwd=RACINE, capture_output=True, text=True, timeout=900)
    return {"ok": ok and r.returncode == 0, "duree": round(time.time() - debut), "sortie": (sortie + r.stdout + r.stderr)[-3000:]}


# Ce que l'admin écrit, et donc tout ce que l'enregistrement en Codespace commite (audit du 13/12/2026 : `git add -A` emportait
# tout fichier traînant dans le checkout, un export, une sauvegarde `.ancien`…).
DOSSIERS_ADMIN = ["data", "site/contenu", "docs"]
CORPS_MAX = 64 * 1024 * 1024  # une photo en base64 tient dans 60 Mo (medias.MAX_OCTETS) ; au-delà, refus avant lecture


def sauvegarder(chemin):
    """Codespaces (D081) : ce poste n'a pas d'autre copie, l'enregistrement devient donc un commit sur main, poussé en
    arrière-plan. Rien ne change (lecture, export) : rien n'est commité."""
    git = ["git", "-C", str(RACINE)]
    dossiers = [p for p in DOSSIERS_ADMIN if (RACINE / p).exists()]
    subprocess.run(git + ["add", "-A", "--", *dossiers], check=True, capture_output=True)  # jamais tout le checkout
    if subprocess.run(git + ["diff", "--cached", "--quiet"]).returncode == 0:
        return False
    subprocess.run(git + ["commit", "-q", "-m", f"Admin en ligne : {chemin.rsplit('/', 1)[-1]}"], check=True, capture_output=True)
    threading.Thread(target=pousser, daemon=True).start()
    return True


def pousser():
    """Photos et fonds de carte changés d'abord (comme etl/crochet_push.sh), puis main, après les commits faits ailleurs
    (le Mac, les tâches de nuit). Un conflit laisse le commit ici, sans rien casser. Journal : data/admin/push.log."""
    with POUSSEE, open(RACINE / "data/admin/push.log", "a", encoding="utf-8") as journal:
        journal.write(time.strftime("%Y-%m-%d %H:%M:%S poussée\n", time.gmtime()))
        journal.flush()
        etape = lambda *cmd: subprocess.run(cmd, cwd=RACINE, stdout=journal, stderr=subprocess.STDOUT).returncode == 0
        if not etape(sys.executable, "etl/binaires.py", "publier"):
            return
        with VERROU:  # le rebase réécrit les fichiers : pas pendant un enregistrement
            if not etape("git", "pull", "--rebase", "--autostash", "-q", "origin", "main"):
                etape("git", "rebase", "--abort")
                return
        return etape("git", "push", "-q", "origin", "main")


def deployer_dev():
    """Main poussé, la même révision part sur la branche deployer-dev, qui lance « Déployer dev » (.github/workflows/dev.yml)."""
    if pousser():
        with POUSSEE, open(RACINE / "data/admin/push.log", "a", encoding="utf-8") as journal:
            subprocess.run(["git", "push", "-f", "-q", "origin", "HEAD:refs/heads/deployer-dev"], cwd=RACINE, stdout=journal,
                           stderr=subprocess.STDOUT)


class Admin(http.server.BaseHTTPRequestHandler):
    def repondre(self, code, corps, type_="application/json", entetes=()):
        if not isinstance(corps, bytes):
            corps = json.dumps(corps, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", f"{type_}; charset=utf-8")
        for nom, valeur in entetes:
            self.send_header(nom, valeur)
        self.send_header("Content-Length", str(len(corps)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Robots-Tag", "noindex")
        self.end_headers()
        self.wfile.write(corps)

    def hote_connu(self):
        """Un autre nom d'hôte qui pointerait vers cette machine (rebinding DNS) n'obtient rien."""
        port = self.server.server_port
        en_ligne = adresse_codespace(port)
        return self.headers.get("Host") in (f"localhost:{port}", f"127.0.0.1:{port}", en_ligne and en_ligne[8:])

    def origine_ok(self):
        """L'en-tête Origin d'une page de cette admin : http://localhost:<port> sur le Mac. Derrière Codespaces, le relais
        réécrit Host et Origin en « localhost:<port> » et « https://localhost:<port> » (relevé le 27/11)."""
        origine, port = self.headers.get("Origin"), self.server.server_port
        admis = [f"http://localhost:{port}", f"http://127.0.0.1:{port}"]
        if CODESPACE:
            admis += [f"https://localhost:{port}", adresse_codespace(port)]
        return origine in admis

    def jeton(self):
        cookie = re.search(r"(?:^|;\s*)portolea_admin=([\w-]+)", self.headers.get("Cookie") or "")
        return cookie.group(1) if cookie else None

    def connecte(self):
        return SESSIONS.get(self.jeton(), 0) > time.time()

    def do_GET(self):
        if not self.hote_connu():
            return self.repondre(403, {"erreur": "Refusé"})
        url = urlsplit(self.path)
        if not (self.connecte() or url.path in PUBLICS):
            if url.path == "/":
                page = (ICI / "connexion.html").read_bytes()
                return self.repondre(200, page if acces() else page.replace(b'<html lang="fr">', b'<html lang="fr" data-creer="1">', 1), "text/html")
            return self.repondre(401, {"erreur": "Connexion requise"})
        if url.path in STATIQUES:
            chemin, type_ = STATIQUES[url.path]
            return self.repondre(200, chemin.read_bytes(), type_)
        if url.path == "/api/etat":
            return self.repondre(200, etat())
        if url.path == "/api/services":
            return self.repondre(200, services(parse_qs(url.query).get("lieu", [""])[0]))
        if url.path == "/api/export":
            nom = f"portolea-fiches-{time.strftime('%Y-%m-%d')}.json"
            return self.repondre(200, json.dumps(exporter(), ensure_ascii=False, indent=1).encode("utf-8"), "application/json",
                                 [("Content-Disposition", f'attachment; filename="{nom}"')])
        if url.path == "/api/tableau":
            return self.repondre(200, tableau())
        if url.path == "/api/avis":  # vue « Avis » : suivi de tous les avis, filtre par statut (D042)
            try:
                r = moderation.lister_avis(parse_qs(url.query).get("statut", [""])[0] or None)
                comparer_avis(r["avis"])
                return self.repondre(200, r)
            except ValueError as err:
                return self.repondre(503, {"erreur": str(err)})
        if url.path == "/api/moderation":  # file d'attente des avis, photos, suggestions, signalements (D042)
            try:
                f = moderation.file()
                comparer_avis(f["avis"])
                return self.repondre(200, f)
            except ValueError as err:
                return self.repondre(503, {"erreur": str(err)})
        if url.path == "/api/ecarts":  # écarts entre avis et fiches, à arbitrer (D072)
            return self.repondre(200, ecarts_avis())
        if url.path == "/api/membres":  # vue « Membres » : comptes, connexions, contributions (D075)
            try:
                return self.repondre(200, membres.lister())
            except ValueError as err:
                return self.repondre(503, {"erreur": str(err)})
        if url.path == "/api/sources":  # vue « Sources » : collectes, derniers passages, pages touchées, planification
            return self.repondre(200, collectes.mesurer(donnees.charger()))
        if url.path == "/api/sources-lieu":  # sources d'une fiche : la sienne, puis celles de ses zones et de son pays
            return self.repondre(200, {"sources": sources_lieu.lire(parse_qs(url.query).get("cle", []))})
        if url.path == "/api/fiabilite":  # bloc « Fiabilité » de la vue Sources et notes des lieux (D142)
            return self.repondre(200, fiabilite.mesurer(donnees.charger()))
        if url.path == "/api/veracite":  # vue « Véracité » : grade de chaque fait affiché, X à arbitrer, sources interdites (D148)
            return self.repondre(200, veracite.mesurer(donnees.charger()))
        if url.path == "/api/publications":  # vue « Publications » : ce poste, dev, prod, constructions en cours (D095)
            return self.repondre(200, publications.mesurer(SITE, "force" in parse_qs(url.query)))
        if url.path == "/api/sorties":  # vue « Clics » (D119) : l'espace KV SORTIES n'est lu que par l'admin en ligne
            return self.repondre(503, {"erreur": "Les clics se lisent dans l'admin en ligne (admin.portolea.com) "
                                                 "ou avec python3 etl/sorties_rapport.py."})
        if url.path == "/api/annuaires":  # vue « Annuaires » : data/campagne/annuaires.csv, lu sur GitHub par l'admin en ligne
            return self.repondre(503, {"erreur": "Les annuaires se lisent dans l'admin en ligne (admin.portolea.com) "
                                                 "ou dans data/campagne/annuaires-a-valider.md."})
        if url.path == "/api/concurrents":  # vue « Concurrents » : ce que les plaisanciers citent (data/campagne/concurrents.json)
            return self.repondre(200, concurrents.lire())
        if url.path == "/api/retours":  # vue « Retours » : ce qu'on nous dit hors du site, réponse, suite donnée (D143)
            try:
                return self.repondre(200, retours.lister())
            except ValueError as err:
                return self.repondre(503, {"erreur": str(err)})
        if url.path == "/api/partenaires":  # vue « Partenaires et concurrents » : dernière et prochaine action (D145)
            try:
                return self.repondre(200, partenaires.lister())
            except ValueError as err:
                return self.repondre(503, {"erreur": str(err)})
        if url.path == "/api/campagnes":  # vue « Campagnes » : envois et relances du programme de Gmail (D098)
            try:
                return self.repondre(200, campagnes.lire())
            except ValueError as err:
                return self.repondre(503, {"erreur": str(err)})
        if url.path == "/api/bref":
            try:
                return self.repondre(200, bref(parse_qs(url.query).get("lieu", [""])[0]))
            except ValueError as err:
                return self.repondre(400, {"erreur": str(err)})
        vignette = re.fullmatch(r"/vignette/([a-z0-9-]+)\.webp", url.path)  # photo préparée, en 480 px
        if vignette and (page_lieu.PHOTOS / f"{vignette.group(1)}-480.webp").exists():
            return self.repondre(200, (page_lieu.PHOTOS / f"{vignette.group(1)}-480.webp").read_bytes(), "image/webp")
        self.repondre(404, {"erreur": "Introuvable"})

    def do_POST(self):
        # Une page d'un autre site peut viser localhost : elle n'envoie pas notre Origin, et son JSON exige une
        # requête préalable (CORS) à laquelle ce serveur ne répond pas.
        if not (self.hote_connu() and self.origine_ok() and self.headers.get("Content-Type", "").startswith("application/json")):
            return self.repondre(403, {"erreur": "Refusé"})
        chemin = urlsplit(self.path).path
        try:
            taille = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return self.repondre(400, {"erreur": "Content-Length invalide"})
        if taille > CORPS_MAX:
            return self.repondre(413, {"erreur": "Envoi trop volumineux"})
        if chemin == "/api/connexion":
            try:
                with VERROU:
                    jeton = connexion(json.loads(self.corps() or b"{}"))
            except PermissionError as err:
                return self.repondre(429, {"erreur": str(err)})
            except ValueError as err:
                return self.repondre(401, {"erreur": str(err)})
            return self.repondre(200, {}, entetes=[("Set-Cookie", f"portolea_admin={jeton}; Path=/; HttpOnly; SameSite=Strict; Max-Age={DUREE_SESSION}{'; Secure' if CODESPACE else ''}")])
        if chemin == "/api/deconnexion":
            SESSIONS.pop(self.jeton(), None)
            return self.repondre(200, {}, entetes=[("Set-Cookie", "portolea_admin=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0")])
        if not self.connecte():
            return self.repondre(401, {"erreur": "Connexion requise"})
        actions = {"/api/lieu": enregistrer_lieu, "/api/zone": enregistrer_zone, "/api/construire": lambda _: construire(),
                   "/api/lignes": enregistrer_lignes, "/api/media": media, "/api/import": importer, "/api/trace": trace,
                   "/api/export": lambda e: exporter(set(e["cles"])),  # la liste affichée ; GET /api/export : tout
                   "/api/services": lambda e: enregistrer_services(cle_connue(e.get("k"))["ext_key"], e.get("services") or {}) or {},
                   "/api/bref": enregistrer_bref,
                   "/api/moderation": decider_moderation, "/api/ecart": arbitrer, "/api/membre": membres.agir,
                   "/api/photo-fiche": photo_vers_fiche, "/api/source-lieu": agir_source,
                   "/api/reporter": proposition.reporter, "/api/completer": proposition.completer, "/api/concurrent": concurrents.agir, "/api/retour": retours.enregistrer,
                   "/api/promouvoir": publications.promouvoir}
        action = actions.get(urlsplit(self.path).path)
        if not action:
            return self.repondre(404, {"erreur": "Introuvable"})
        try:
            entree = json.loads(self.corps() or b"{}")
            with VERROU:
                res = action(entree)
                if CODESPACE:
                    sauvegarder(urlsplit(self.path).path)
        except ValueError as err:  # json.JSONDecodeError compris
            return self.repondre(400, {"erreur": str(err)})
        except Exception as err:  # noqa: BLE001 : la page affiche le message plutôt qu'une connexion coupée
            return self.repondre(500, {"erreur": f"Erreur inattendue : {err!r}"})
        self.repondre(200, res if isinstance(res, dict) else {"k": res, "etat": etat()})

    def corps(self):
        return self.rfile.read(int(self.headers.get("Content-Length") or 0))

    def log_message(self, *args):
        pass  # le terminal reste lisible


def deja_ouverte(port):
    """Vrai si c'est l'admin qui répond sur ce port, et non le site ou un autre outil."""
    try:
        with urllib.request.urlopen(f"http://localhost:{port}/tableaux.js", timeout=5) as r:
            return r.status == 200
    except OSError:
        return False


def lancer():
    for port in PORTS:
        if deja_ouverte(port):
            print(f"L'admin est déjà ouverte sur http://localhost:{port}/")
            webbrowser.open(f"http://localhost:{port}/")
            return
        try:
            serveur = http.server.ThreadingHTTPServer(("127.0.0.1", port), Admin)
            break
        except OSError:
            continue
    else:
        raise SystemExit("Ports 8003 et 8005 à 8009 occupés : fermez les fenêtres de Portolea déjà ouvertes")
    adresse = (adresse_codespace(port) or f"http://localhost:{port}") + "/"
    print(f"Admin Portolea ouverte sur {adresse}\nFermez cette fenêtre (ou Ctrl+C) pour l'arrêter.")
    webbrowser.open(adresse)
    try:
        serveur.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    lancer()
