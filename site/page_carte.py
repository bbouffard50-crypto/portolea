"""Page « Carte des Antilles » (D060, lot B) : /fr/carte/.

Une barre fine (H1, une phrase), puis la carte MapLibre des zones sur toute la hauteur de l'écran (carte-zones.js, fond
site/assets/carte/antilles.pmtiles servi par carte.js) : les pays de loin, les îles de près, un clic ou un toucher sur un nom
ouvre sa page. Sous la carte, pour les robots et le clavier, l'annuaire des régions de /fr/antilles/ (page_accueil.bloc_regions).
Les zones (nom, page, niveau d'affichage, centre) sont dans /assets/zones.json, tiré de page_zone.zones_carte ; i18n en fait
une version par langue (noms et chemins).
"""
import donnees
import page_zone
from composants import SITE_URL, e, json_ld, noeuds_site
from page_accueil import bloc_regions

CHEMIN = f"/{donnees.LANGUE}/carte/"
TITRE = "Carte des Antilles"
DESCRIPTION = ("Toutes les destinations de Portolea sur une carte, de Miami au Venezuela : choisissez une île ou un pays "
               "pour ouvrir sa page, ses mouillages et ses ports.")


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
    url = f"{SITE_URL}{CHEMIN}"
    contenu = "\n".join([
        '<div class="m-page">',
        '<div class="s-contenu m-barre">',
        f'<h1 class="m-titre">{TITRE}</h1>',
        '<p class="m-phrase">De Miami au Venezuela, les pays de loin et les îles de près&nbsp;: un clic sur un nom ouvre sa page.</p>',
        "</div>",
        '<div class="m-plan" data-fond="/assets/carte/antilles.pmtiles" data-polices="/assets/carte/polices/" data-zones="/assets/zones.json" '
        'role="region" aria-label="Carte des Antilles : les pays de loin, les îles de près ; un clic sur un nom ouvre la page de la destination">',
        '<div class="m-plan__vue"></div>',
        '<p class="m-plan__attente" aria-hidden="true">Chargement de la carte…</p>',
        '<noscript><p class="m-plan__attente">La carte a besoin de JavaScript. Les destinations sont listées ci-dessous.</p></noscript>',
        "</div>", "</div>",
        '<div class="s-contenu">',
        '<section class="s-section m-annuaire" aria-labelledby="t-regions">',
        '<header class="s-section__tete"><h2 class="t-h2" id="t-regions">Toutes les destinations, région par région</h2>',
        f'<p class="s-section__chapo">Les mêmes îles et pays que sur la carte, avec leur nombre de lieux. '
        f'<a href="/{donnees.LANGUE}/{donnees.BASSIN}/">Toutes les destinations</a> les présente une à une.</p></header>',
        f'<div class="h-regions">{bloc_regions(d)}</div>',
        "</section>", "</div>"])
    graphe = noeuds_site() + [
        {"@type": "WebPage", "@id": url, "url": url, "name": TITRE, "description": DESCRIPTION, "inLanguage": donnees.LANGUE,
         "isPartOf": {"@id": f"{SITE_URL}/#site"}, "about": {"@type": "Place", "name": "Antilles", "description": "De Miami au Venezuela"}},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Portolea", "item": f"{SITE_URL}/{donnees.LANGUE}/"},
            {"@type": "ListItem", "position": 2, "name": TITRE, "item": url}]}]
    return {"nom": "carte", "chemin": f"{donnees.LANGUE}/carte/index.html", "url": url, "relatif": CHEMIN,
            "titre": f"{TITRE} | Portolea", "description": DESCRIPTION, "json_ld": json_ld(graphe), "contenu": contenu,
            "contenu_apercu": None, "symboles": "", "scripts": ["site.js", "carte.js", "carte-zones.js"], "index": False}
