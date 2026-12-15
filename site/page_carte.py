"""Page « Carte du bassin » (D060, lot B ; D101) : /fr/carte/.

Une barre fine (H1, une phrase), puis la carte MapLibre des zones sur toute la hauteur de l'écran (carte-zones.js, fond
site/assets/carte/<fond du bassin>.pmtiles servi par carte.js) : les pays de loin, les îles de près, un clic ou un toucher sur un nom
ouvre sa page. Sous la carte, pour les robots et le clavier, l'annuaire des régions de /fr/antilles/ (page_accueil.bloc_regions).
Les zones (nom, page, niveau d'affichage, centre) sont dans /assets/zones.json, tiré de page_zone.zones_carte ; i18n en fait
une version par langue (noms et chemins).
"""
import json

import donnees
import page_zone
from composants import SITE_URL, e, json_ld, noeuds_site
from page_accueil import bloc_regions

CHEMIN = f"/{donnees.LANGUE}/carte/"
TITRE = f"Carte {donnees.DU_BASSIN}"


def chemin(b):
    """L'adresse de la carte d'un bassin : /fr/carte/ pour le bassin courant, /fr/<bassin>/carte/ pour les autres (D109)."""
    return CHEMIN if b["cle"] == donnees.B["cle"] else f"{donnees.libelles(b)['url']}carte/"


def fichier_zones(b):
    """Les zones de la carte d'un bassin, dans assets/ (i18n en fait une version par langue)."""
    return "zones.json" if b["cle"] == donnees.B["cle"] else f"zones-{b['cle']}.json"


def titre(b):
    return f"Carte {donnees.libelles(b)['du']}"


def vue(b):
    """Attributs de cadrage de la carte d'un bassin autre que le courant (carte-zones.js garde ceux du bassin courant) :
    la vue d'ouverture et les limites, tirées de `carte` dans le bassin, sinon de son emprise (deux degrés de marge)."""
    if b["cle"] == donnees.B["cle"]:
        return ""
    c = b.get("carte") or {}
    (s, n), (o, e_) = b["emprise"]["lat"], b["emprise"]["lon"]
    ouverture = c.get("vue") or [[o, s], [e_, n]]
    limites = c.get("limites") or [[o - 2, s - 2], [e_ + 2, n + 2]]
    return f" data-vue='{json.dumps(ouverture)}' data-limites='{json.dumps(limites)}'"


def zones(d):
    """[{n : nom, u : page, nv : niveau d'affichage (pays, seul, ile, archipel, region), ce : centre [lat, lon]}] des zones placées.
    L'île principale d'un pays réduit à une page (« seul ») n'est pas nommée une seconde fois au même point ; celle d'un pays à
    plusieurs pages (Grenade, Cuba) l'est de près, quand le nom du pays n'est plus affiché."""
    carte = page_zone.zones_carte(d)
    o = []
    for z in d["zones"]:
        cle = z["ext_key"]
        if cle not in carte:
            continue
        if z["niveau"] != "pays" and d["chemins"][cle] == d["chemins"][z["pays"]] and carte[z["pays"]]["nv"] == "seul":
            continue
        o.append({"n": donnees.nom_zone(z), "u": d["chemins"][cle], "nv": carte[cle]["nv"], "ce": carte[cle]["ce"]})
    return o


def construire(d):
    """La carte du bassin de `d` (donnees.vue, D109)."""
    b, mots = d["bassin"], donnees.libelles(d["bassin"])
    chemin_, titre_ = chemin(b), titre(b)
    description = (f"Toutes les destinations de Portolea sur une carte, {mots['etendue']} : choisissez une île ou un pays "
                   "pour ouvrir sa page, ses mouillages et ses ports.")
    url = f"{SITE_URL}{chemin_}"
    contenu = "\n".join([
        '<div class="m-page">',
        '<div class="s-contenu m-barre">',
        f'<h1 class="m-titre">{titre_}</h1>',
        f'<p class="m-phrase">{mots["etendue_maj"]}, les pays de loin et les îles de près&nbsp;: un clic sur un nom ouvre sa page.</p>',
        "</div>",
        f'<div class="m-plan" data-fond="/assets/carte/{b["fond"]}.pmtiles" data-polices="/assets/carte/polices/" data-zones="/assets/{fichier_zones(b)}"{vue(b)} '
        f'role="region" aria-label="{titre_} : les pays de loin, les îles de près ; un clic sur un nom ouvre la page de la destination">',
        '<div class="m-plan__vue"></div>',
        '<p class="m-plan__attente" aria-hidden="true">Chargement de la carte…</p>',
        '<noscript><p class="m-plan__attente">La carte a besoin de JavaScript. Les destinations sont listées ci-dessous.</p></noscript>',
        "</div>", "</div>",
        '<div class="s-contenu">',
        '<section class="s-section m-annuaire" aria-labelledby="t-regions">',
        '<header class="s-section__tete"><h2 class="t-h2" id="t-regions">Toutes les destinations, région par région</h2>',
        f'<p class="s-section__chapo">Les mêmes îles et pays que sur la carte, avec leur nombre de lieux. '
        f'<a href="{mots["url"]}">Toutes les destinations</a> les présente une à une.</p></header>',
        f'<div class="h-regions">{bloc_regions(d)}</div>',
        "</section>", "</div>"])
    graphe = noeuds_site() + [
        {"@type": "WebPage", "@id": url, "url": url, "name": titre_, "description": description, "inLanguage": donnees.LANGUE,
         "isPartOf": {"@id": f"{SITE_URL}/#site"}, "about": {"@type": "Place", "name": mots["nom"], "description": mots["etendue_maj"]}},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Portolea", "item": f"{SITE_URL}/{donnees.LANGUE}/"},
            {"@type": "ListItem", "position": 2, "name": titre_, "item": url}]}]
    nom = "carte" if b["cle"] == donnees.B["cle"] else f"carte-{b['cle']}"
    return {"nom": nom, "chemin": f"{chemin_.strip('/')}/index.html", "url": url, "relatif": chemin_,
            "titre": f"{titre_} | Portolea", "description": description, "json_ld": json_ld(graphe), "contenu": contenu,
            "contenu_apercu": None, "symboles": "", "scripts": ["site.js", "carte.js", "carte-zones.js"], "index": False}
