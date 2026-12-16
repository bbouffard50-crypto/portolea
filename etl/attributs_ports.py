"""Relecture des ports et marinas par le fondateur (D052) : data/review/attributs-ports.csv.

Usage : python3 etl/attributs_ports.py      réécrit le CSV : une ligne par fiche de port, colonnes « _auto » recalculées
                                              (guides, OpenStreetMap, site officiel, tables de l'itinéraire : site/attributs_port.py),
                                              colonnes sans suffixe (celles du fondateur) gardées telles quelles.
Dans le CSV, « - » efface une valeur automatique fausse ; « relu = oui » marque une fiche relue.
Remplace data/review/services-ports.csv (D013) : ses cinq services vivent dans les colonnes svc_eau_quai, svc_gazole, svc_essence,
svc_douches, svc_toilettes et leurs tarifs ; etl/services_ports.py y écrit encore les choix de l'admin (lot 3 : formulaire complet).
"""
import csv
import json
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "site"))
import attributs_port as ap  # noqa: E402
import donnees  # noqa: E402
import fiche_auto  # noqa: E402
import passages  # noqa: E402
import services_port  # noqa: E402

CHAMPS = [c for c, _, _ in ap.CHAMPS] + ["relu"]
SANS_AUTO = ("pont", "amperage", "prix_inclus", "saison_pleine", "surete_note", "calme_note", "relu")  # le fondateur seul les remplit
AUTO = tuple(c for c in CHAMPS if c not in SANS_AUTO)
COLONNES = ["lieu", "nom", "zone"] + [c for champ in CHAMPS for c in ([f"{champ}_auto", champ] if champ in AUTO else [champ])]


def ports():
    """[(lieu, nom affiché, zone, nom de fiche, passage des guides, ligne du lieu)] : toutes les fiches de port."""
    d = donnees.charger()
    redigees = {json.loads(p.read_text(encoding="utf-8"))["lieu"] for p in (RACINE / "site/contenu/lieux").glob("*.json")}
    res = []
    for lieu in fiche_auto.escales(d, redigees):
        if lieu["type"] != "port_marina":
            continue
        z = d["par_cle"][lieu["zone_key"]]
        pays = donnees.imp.PAYS[z["pays"]]
        zone = pays if z["niveau"] == "pays" else f'{pays} · {z["nom"]}'
        res.append((lieu["ext_key"], fiche_auto.nom_affiche(d, lieu), zone, fiche_auto.nom_fiche(d, lieu),
                    fiche_auto.passages().get(lieu["ext_key"]), lieu))
    return res


def ecrire(fondateur, chemin=None):
    """Réécrit le CSV : colonnes « _auto » recalculées, colonnes du fondateur (`fondateur` : {lieu : {champ : valeur}}) gardées."""
    chemin = chemin or ap.CORRECTIONS
    officiels, clearance_, avitaillement_ = services_port.officiels(), passages.clearance(), passages.avitaillement()
    lignes = []
    for cle, nom, zone, nom_fiche, passage, lieu in ports():
        ligne = {"lieu": cle, "nom": nom, "zone": zone, **{k: v for k, v in fondateur.get(cle, {}).items() if k in CHAMPS}}
        auto = ap.automatique(lieu, passage, nom_fiche, officiels.get(cle), clearance_=clearance_, avitaillement_=avitaillement_, nom=nom)
        ligne.update({f"{k}_auto": v for k, v in auto.items() if k in AUTO})
        lignes.append(ligne)
    vus = {ligne["lieu"] for ligne in lignes}
    lignes += [{"lieu": cle, **v} for cle, v in fondateur.items() if cle not in vus and v]  # port en brouillon : gardé
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with chemin.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, COLONNES, extrasaction="ignore")
        w.writeheader()
        w.writerows(lignes)
    return len(lignes)


def run():
    n = ecrire(ap.corrections())
    print(f"{n} ports dans {ap.CORRECTIONS.relative_to(RACINE)}")


if __name__ == "__main__":
    run()


# ---- Formulaire de relecture (localhost:8004/ports) et fenêtre « En bref » de l'admin : mêmes widgets que les mouillages ----
import html  # noqa: E402

import attributs_mouillages as amf  # noqa: E402  widgets, style et script du formulaire des mouillages
import evaluation  # noqa: E402
import referentiel  # noqa: E402

PERMIS = {c: v for c, _, v in ap.CHAMPS} | {"relu": ("oui",)}
BLOCS = [
    ("Nature et accès", ("nature", "visiteurs", "tirant_entree", "chenal", "vhf", "maree", "courant", "courant_detail", "assechement", "acces_maree", "acces_fenetre", "acces_detail", "pont")),
    ("Places", ("poste", "places", "places_visiteurs", "longueur_max", "tirant_poste", "catamarans", "reservation")),
    ("Exposition", ("houle_de", "abri_cyclonique", "politique_cyclone")),
    ("Électricité et sûreté", ("tension", "frequence", "amperage", "gardiennage", "acces_controle")),
    ("Accueil et douane", ("aide_amarrage", "langues", "clearance", "clearance_detail")),
    ("Prix et terre", ("prix_montant", "prix_devise", "prix_unite", "prix_inclus", "aeroport_min", "saison_pleine")),
    ("Activités", ("activites",)),
]
FAITS = {c: (libelle, genre, valeurs) for c, libelle, genre, valeurs in referentiel.FAITS_PORT}


def connus():
    """{clé : (nom affiché, nom de fiche, passage, ligne du lieu)} des fiches de port."""
    return {cle: (nom, nom_fiche, passage, lieu) for cle, nom, _, nom_fiche, passage, lieu in ports()}


def colonne_fondateur(champ, valeur, auto):
    """Ce que le fondateur écrit : rien si la valeur est l'automatique, « - » s'il efface une valeur automatique."""
    valeur = " ".join(str(valeur).split())[:160]
    multi = champ in referentiel.MULTIPLES
    if (set(ap._liste(valeur)) == set(ap._liste(auto))) if multi else valeur == auto:
        return ""
    if not valeur:
        return "-" if auto else ""
    permis = PERMIS.get(champ)
    if permis and not all(x in permis for x in (ap._liste(valeur) if multi else [valeur])):
        raise ValueError(f"valeur refusée pour {champ} : {valeur}")
    return valeur


def enregistrer(entree, chemin=None):
    """`entree` : {port : {champ : valeur affichée}} ; une fiche envoyée remplace toutes ses colonnes du fondateur. Renvoie le nombre
    de ports relus. Le CSV est celui du bandeau (services_port.CORRECTIONS), que les tests de l'admin détournent."""
    chemin = chemin or services_port.CORRECTIONS
    c, fondateur, officiels = connus(), ap.corrections(chemin), services_port.officiels()
    for cle, valeurs in entree.items():
        if cle not in c:
            raise ValueError(f"port inconnu : {cle}")
        nom, nom_fiche, passage, lieu = c[cle]
        auto = ap.automatique(lieu, passage, nom_fiche, officiels.get(cle), nom=nom)
        fondateur[cle] = {ch: v for ch in CHAMPS if ch in valeurs and (v := colonne_fondateur(ch, valeurs[ch], auto.get(ch, "")))}
    ecrire(fondateur, chemin)
    return sum(1 for v in fondateur.values() if v.get("relu") == "oui")


def _fait(champ, a):
    libelle, genre, valeurs = FAITS[champ]
    if genre == "multi":
        return amf._cases(champ, libelle, valeurs, ap._liste(a.get(champ, "")))
    if genre == "choix":
        return amf._choix(champ, libelle, valeurs, a.get(champ, ""))
    return amf._texte(champ, libelle, a.get(champ, ""))


def formulaire(a):
    """Les champs du référentiel port (D052) : faits par blocs, onze critères à saisir, cinq calculés (forçables), services au ponton
    avec tarif, services autour, puis le Portolea score du moment."""
    s = evaluation.evaluer(a, genre="port")
    o = []
    for titre, champs in BLOCS:
        multi = "".join(_fait(c, a) for c in champs if FAITS[c][1] == "multi")
        simples = "".join(_fait(c, a) for c in champs if FAITS[c][1] != "multi")
        o.append(f'<fieldset class="bloc"><legend>{titre}</legend><div class="grille">{simples}</div>{multi}</fieldset>')
    saisis = "".join(amf._choix(c, libelle, [(v, f"{t}{amf._etoiles(n)}" if n is not None else t) for v, t, n in valeurs], a.get(c, ""))
                     for c, libelle, _, calcule, valeurs in referentiel.CRITERES_PORT if not calcule)
    notes = {x["cle"]: x for x in s["criteres"]}
    calcules = ""
    for c, libelle, _, calcule, valeurs in referentiel.CRITERES_PORT:
        if not calcule:
            continue
        x = notes[c]
        actuel = (f"{x['valeur_libelle']} ({str(x['note']).replace('.', ',')}/10)" if x["note"] is not None else x["valeur_libelle"]) \
            if x["valeur"] else "pas assez de données"
        calcules += amf._choix(c, libelle, [(v, f"Forcer : {t}{amf._etoiles(n)}") for v, t, n in valeurs], a.get(c, ""), f"Calcul : {actuel}")
    o.append(f'<fieldset class="bloc"><legend>Critères à saisir (étoiles de mer)</legend><div class="grille">{saisis}</div>'
             f'<div class="grille">{amf._texte("surete_note", "Sûreté : précision", a.get("surete_note", ""))}'
             f'{amf._texte("calme_note", "Calme : précision", a.get("calme_note", ""))}</div></fieldset>')
    o.append(f'<fieldset class="bloc"><legend>Critères calculés à partir des faits : ne forcer que si le calcul se trompe</legend>'
             f'<div class="grille">{calcules}</div></fieldset>')
    ponton = "".join(f'<div class="champ">{amf._choix(f"svc_{k}", libelle, referentiel.PRESENCE, a.get(f"svc_{k}", ""), "—")}'
                     f'{amf._choix(f"svc_{k}_tarif", f"{libelle} : tarif", referentiel.TARIF_PONTON, a.get(f"svc_{k}_tarif", ""), "—")}</div>'
                     for k, libelle in referentiel.PONTON)
    o.append(f'<fieldset class="bloc"><legend>Au ponton (sur place, à proximité, absent ; tarif)</legend><div class="grille">{ponton}</div></fieldset>')
    autour = "".join(f'<div class="categorie"><strong>{html.escape(cat)}</strong><div class="grille">'
                     + "".join(amf._choix(f"svc_{k}", libelle, referentiel.PRESENCE, a.get(f"svc_{k}", ""), "—") for k, libelle in liste)
                     + "</div></div>" for cat, liste in referentiel.AUTOUR_PORT if cat != "Au ponton")
    o.append(f'<details class="bloc"><summary>Autour : services à terre (sur place, à proximité, absent)</summary>{autour}</details>')
    note = "Pas encore de note" if s["note"] is None else f'{str(s["note"]).replace(".", ",")}/10 {s["libelle"]}'
    o.append(f'<p class="score">Portolea score : <strong>{note}</strong> · confiance {s["confiance"]}'
             + (f' · plafonné : {s["plafond"]}' if s["plafond"] else "") + "</p>")
    return "".join(o)


def carte(cle, nom, zone, nom_fiche, passage, lieu, fondateur, chemin_fiche=""):
    """La fiche d'un port dans le formulaire : lien, « Relu », texte du guide, puis le formulaire du référentiel."""
    a = ap.attributs(cle, passage, lieu, nom_fiche, fondateur, nom=nom)
    guide = "".join(f"<p><strong>{html.escape(t)}</strong> : {html.escape(amf.am.nettoyer(v))}</p>" for t, v in passage["colonnes"] if v) \
        if passage else "<p>Pas de passage dans les guides.</p>"
    relu = fondateur.get(cle, {}).get("relu") == "oui"
    lien = f'<a href="{amf.SITE}{chemin_fiche}" target="_blank">{html.escape(nom)}</a>' if chemin_fiche else html.escape(nom)
    return (f'<article data-lieu="{html.escape(cle)}" data-recherche="{html.escape((nom + " " + zone).lower())}"{" class=relu" if relu else ""}>'
            f'<header><h3>{lien}</h3><label class="case relu"><input type="checkbox" data-c="relu"{" checked" if relu else ""}>Relu</label></header>'
            f"<details><summary>Texte du guide</summary>{guide}</details>{formulaire(a)}</article>")


def page():
    fondateur = ap.corrections(services_port.CORRECTIONS)
    d = donnees.charger()
    liste = ports()
    relus = sum(1 for cle, *_ in liste if fondateur.get(cle, {}).get("relu") == "oui")
    o, zone_courante = [], None
    for cle, nom, zone, nom_fiche, passage, lieu in sorted(liste, key=lambda x: (x[2], x[1])):
        if zone != zone_courante:
            o.append(f"<h2>{html.escape(zone)}</h2>")
            zone_courante = zone
        o.append(carte(cle, nom, zone, nom_fiche, passage, lieu, fondateur, d["chemins_lieux"].get(cle, "")))
    script = amf.SCRIPT.replace("/api/enregistrer'", "/api/enregistrer-ports'").replace("mouillages relus", "ports relus")
    return (f'<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, '
            f'initial-scale=1"><title>Relire les ports</title><style>{amf.STYLE}</style></head><body>'
            f'<h1>Relire les ports et marinas</h1><p class=consigne>{len(liste)} ports, {relus} relus · <a href="/">Relire les mouillages</a>. '
            "Chaque fiche est pré-remplie d’après les guides, OpenStreetMap, le site officiel du port et les tables de l’itinéraire "
            "(D052). Corrigez, complétez ce que vous savez (onze critères à saisir, faits, services au ponton et autour), cochez « Relu », "
            "puis « Enregistrer ». Laisser « Non renseigné » plutôt que deviner.</p>"
            '<div class="filtres"><input id="q" placeholder="Chercher un port ou une île"><select id="f">'
            '<option value="">Tous</option><option value="a">À relire</option><option value="r">Relus</option></select></div>'
            f'{"".join(o)}<div class="barre"><button id="enregistrer" type="button">Enregistrer</button>'
            '<button id="construire" type="button">Mettre à jour le site</button><span id="etat" role="status"></span></div>'
            f"<script>{script}</script></body></html>")
