"""Bourse aux équipiers, lot 8 (D120, docs/BOURSE-EQUIPIERS.md § 3.2 « Par trajet » et « Par port de départ ») : des pages
statiques par trajet et par port de départ, construites depuis un instantané des annonces lu à l'assemblage.

- /{lg}/equipiers/trajets/{départ}--{arrivée}/ : les annonces du trajet (12 derniers mois), la distance, les fiches.
- /{lg}/equipiers/depart/{port}/ : les annonces au départ d'un port, et ses trajets.
Une page n'existe que si le trajet ou le port a eu une annonce ; elle n'est ouverte aux moteurs (et dans le plan du site)
qu'à partir de trois annonces sur douze mois (règle anti-pages vides du § 3.2). equipiers.js remplace la liste par celle du jour.

L'instantané n'est lu que si PORTOLEA_BOURSE_INSTANTANE=1 (assemblage de construire.yml) : rien n'est écrit dans le dépôt,
et seuls des champs structurés sont lus (ni texte, ni pseudo) ; les tests et le Mac construisent sans réseau.
"""
import json
import math
import os
import sys
import urllib.request
from datetime import date, timedelta

import donnees
import page_compte
import page_equipiers
from composants import SITE_URL, e, icones, json_ld, noeuds_site, typo

LG = page_equipiers.LG
TRAJETS = f"{page_equipiers.CHEMIN}trajets/"
DEPART = f"{page_equipiers.CHEMIN}depart/"
SEUIL = 3  # annonces sur douze mois pour ouvrir une page aux moteurs
CHAMPS = "id,sens,depart_cle,arrivee_cle,date_debut,date_fin,places,statut,cree_le"


def instantane(aujourdhui=None):
    """Les annonces des douze derniers mois (champs structurés seulement), ou [] hors de l'assemblage en ligne."""
    config = page_compte.configuration()
    if os.environ.get("PORTOLEA_BOURSE_INSTANTANE") != "1" or not config["url"]:
        return []
    depuis = ((aujourdhui or date.today()) - timedelta(days=365)).isoformat()
    requete = urllib.request.Request(f"{config['url']}/rest/v1/annonces_publiques?select={CHAMPS}&cree_le=gte.{depuis}&order=date_debut",
                                     headers={"apikey": config["cle"], "Authorization": f"Bearer {config['cle']}"})
    try:
        with urllib.request.urlopen(requete, timeout=30) as r:
            return json.load(r)
    except Exception as x:  # noqa: BLE001 — le site se construit sans les pages de trajet plutôt que d'échouer
        print(f"Bourse : instantané des annonces illisible ({x}), pages de trajet omises", file=sys.stderr)
        return []


def _slug(chemin):
    return chemin.rstrip("/").rsplit("/", 1)[-1]


def _milles(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (a["lat"], a["lon"], b["lat"], b["lon"]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return round(3440.065 * 2 * math.asin(min(1, math.sqrt(h))))


def _mois(iso):
    from evenements import MOIS  # noqa: PLC0415
    return f"{MOIS[int(iso[5:7]) - 1]} {iso[:4]}"


def _ligne(a, noms, aujourdhui):
    sens = "Bateau qui cherche des équipiers" if a["sens"] == "equipiers" else "Équipier qui cherche un bateau"
    trajet = noms[a["depart_cle"]] if a["depart_cle"] == a["arrivee_cle"] else f'{noms[a["depart_cle"]]} → {noms[a["arrivee_cle"]]}'
    etat = "" if a["statut"] == "publiee" and a["date_fin"] >= aujourdhui else " (passée)"
    return (f'<li class="q-annonce-ligne"><p class="t-petit">{e(sens)} · {e(_mois(a["date_debut"]))}{etat}</p>'
            f'<h3 class="t-h3"><a href="{page_equipiers.ANNONCE}{a["id"]}/">{e(trajet)}</a></h3></li>')


def _page(nom, chemin, titre, description, contenu, graphe, index, config, vue, attributs):
    racine = (f'<link rel="stylesheet" href="/assets/equipiers.css?v={page_compte.VERSION}">'
              f'<div class="s-contenu q-bourse" data-vue="{vue}" {attributs} data-supabase-url="{e(config["url"])}" '
              f'data-supabase-cle="{e(config["cle"])}" data-index="/assets/recherche.json">{contenu}</div>')
    return {"nom": nom, "chemin": chemin.strip("/") + "/index.html", "url": f"{SITE_URL}{chemin}", "titre": titre, "description": description,
            "json_ld": json_ld(noeuds_site() + graphe), "contenu": typo(racine), "contenu_apercu": None, "symboles": "",
            "scripts": ["site.js", "equipiers.js"], "index": False, "noindex": not index}


def _liste_ld(url, annonces):
    return [{"@type": "ItemList", "@id": f"{url}#annonces", "numberOfItems": len(annonces),
             "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": f"{SITE_URL}{page_equipiers.ANNONCE}{a['id']}/"}
                                 for i, a in enumerate(annonces[:50])]}]


def construire(annonces, lieux_par_cle, chemins_lieux, aujourdhui=None):
    """Les pages de trajet et de port de départ. `annonces` : l'instantané ; une annonce dont un lieu n'a pas de fiche est ignorée."""
    aujourdhui = (aujourdhui or date.today()).isoformat()
    config = page_compte.configuration()
    connues = [a for a in annonces if a["depart_cle"] in chemins_lieux and a["arrivee_cle"] in chemins_lieux]
    noms = {k: donnees.nom_court(lieux_par_cle[k]["nom"]) for a in connues for k in (a["depart_cle"], a["arrivee_cle"])}
    par_trajet, par_depart = {}, {}
    for a in connues:
        par_trajet.setdefault((a["depart_cle"], a["arrivee_cle"]), []).append(a)
        par_depart.setdefault(a["depart_cle"], []).append(a)
    pages, slugs = [], set()
    trier = lambda liste: sorted(liste, key=lambda a: (a["date_fin"] < aujourdhui, a["date_debut"]))  # noqa: E731
    for (d, r), liste in sorted(par_trajet.items()):
        slug = _slug(chemins_lieux[d]) if d == r else f"{_slug(chemins_lieux[d])}--{_slug(chemins_lieux[r])}"
        if slug in slugs:
            continue
        slugs.add(slug)
        chemin, boucle = f"{TRAJETS}{slug}/", d == r
        trajet = f"{noms[d]}, en boucle" if boucle else f"{noms[d]} → {noms[r]}"
        positions = all(lieux_par_cle[k].get("lat") is not None for k in (d, r))
        distance = f" · {_milles(lieux_par_cle[d], lieux_par_cle[r])} milles en ligne droite" if positions and not boucle else ""
        contenu = "".join([
            f'<p class="q-retour"><a href="{page_equipiers.CHEMIN}">{icones.svg("arrow-left")}Bourse aux équipiers</a></p>',
            f'<h1 class="t-h1">{e(trajet)}&nbsp;: équipiers et bateaux</h1>',
            f'<p class="t-lead">{len(liste)} annonce{"s" if len(liste) > 1 else ""} sur douze mois{distance}.</p>',
            f'<p>Départ&nbsp;: <a href="{e(chemins_lieux[d])}">{e(noms[d])}</a>'
            + ("" if boucle else f' · arrivée&nbsp;: <a href="{e(chemins_lieux[r])}">{e(noms[r])}</a>') + "</p>",
            f'<ol class="q-liste" data-annonces-trajet>{"".join(_ligne(a, noms, aujourdhui) for a in trier(liste))}</ol>',
            f'<p class="k-actions"><a class="n-btn n-btn--primaire" href="{page_equipiers.PUBLIER}">Publier une annonce sur ce trajet</a>'
            f'<a class="n-btn n-btn--secondaire" href="{DEPART}{_slug(chemins_lieux[d])}/">Tous les départs de {e(noms[d])}</a></p>',
            '<p class="t-petit q-avertissement">Distances indicatives, non destinées à la navigation&nbsp;; consultez toujours les cartes '
            'et les bulletins officiels.</p>'])
        pages.append(_page(f"trajet-{slug}", chemin, f"{trajet} : équipiers et bateaux | Portolea",
                           f"Annonces d’équipiers et de bateaux sur le trajet {trajet} : dates, places, partage des frais.",
                           contenu, _liste_ld(f"{SITE_URL}{chemin}", liste), len(liste) >= SEUIL, config, "trajet",
                           f'data-depart="{e(d)}" data-arrivee="{e(r)}"'))
    for d, liste in sorted(par_depart.items()):
        slug = _slug(chemins_lieux[d])
        if f"depart/{slug}" in slugs:
            continue
        slugs.add(f"depart/{slug}")
        chemin = f"{DEPART}{slug}/"
        routes = sorted({(a["arrivee_cle"]) for a in liste} - {d}, key=lambda k: noms[k])
        contenu = "".join([
            f'<p class="q-retour"><a href="{page_equipiers.CHEMIN}">{icones.svg("arrow-left")}Bourse aux équipiers</a></p>',
            f'<h1 class="t-h1">Embarquer à {e(noms[d])}</h1>',
            f'<p class="t-lead">{len(liste)} annonce{"s" if len(liste) > 1 else ""} au départ de '
            f'<a href="{e(chemins_lieux[d])}">{e(noms[d])}</a> sur douze mois.</p>',
            f'<ol class="q-liste" data-annonces-trajet>{"".join(_ligne(a, noms, aujourdhui) for a in trier(liste))}</ol>',
            ('<h2 class="t-h3">Trajets au départ</h2><ul class="q-ports">'
             + "".join(f'<li><a href="{TRAJETS}{_slug(chemins_lieux[d])}--{_slug(chemins_lieux[k])}/">{e(noms[d])} → {e(noms[k])}</a></li>' for k in routes)
             + "</ul>") if routes else "",
            f'<p class="k-actions"><a class="n-btn n-btn--primaire" href="{page_equipiers.PUBLIER}">Publier une annonce</a></p>'])
        pages.append(_page(f"depart-{slug}", chemin, f"Embarquer à {noms[d]} : équipiers et bateaux | Portolea",
                           f"Bateaux qui cherchent des équipiers et équipiers disponibles au départ de {noms[d]}.",
                           contenu, _liste_ld(f"{SITE_URL}{chemin}", liste), len(liste) >= SEUIL, config, "trajet", f'data-depart="{e(d)}"'))
    return pages
