"""Page « Carte » (D060, lot B ; D101 ; D109) : /fr/carte/, la carte du monde.

Une barre fine (H1, une phrase), puis la carte MapLibre sur toute la hauteur de l'écran (carte-zones.js) : le globe et la Terre
photographiée par la NASA (assets/carte/terre.pmtiles, etl/terre.py ; D135 : relief et fonds marins, plus de nuages), les bassins nommés ; en zoomant, le fond
mondial (monde.pmtiles, etl/fond_carte.py monde), puis le fond de chaque bassin et ses zones, pays de loin et îles de près ; un
clic ou un toucher sur un nom ouvre sa page. Un bassin autre que le courant garde son adresse (/fr/<bassin>/carte/) : la même
carte, ouverte sur lui. Sous la carte, pour les robots et le clavier, l'annuaire des régions de tous les bassins
(page_accueil.bloc_regions). Les zones (nom, page, niveau d'affichage, centre) sont dans /assets/zones.json et
zones-<bassin>.json, tirés de page_zone.zones_carte ; i18n en fait une version par langue (noms et chemins).
"""
import json

import donnees
import page_zone
import reperes
from composants import SITE_URL, e, json_ld, noeuds_site
from page_accueil import bloc_regions

CHEMIN = f"/{donnees.LANGUE}/carte/"
TITRE = "Carte des mouillages et des ports"


def chemin(b):
    """L'adresse de la carte d'un bassin : /fr/carte/ pour le bassin courant, /fr/<bassin>/carte/ pour les autres (D109)."""
    return CHEMIN if b["cle"] == donnees.B["cle"] else f"{donnees.libelles(b)['url']}carte/"


def fichier_zones(b):
    """Les zones de la carte d'un bassin, dans assets/ (i18n en fait une version par langue)."""
    return "zones.json" if b["cle"] == donnees.B["cle"] else f"zones-{b['cle']}.json"


def titre(b):
    return TITRE if b["cle"] == donnees.B["cle"] else f"Carte {donnees.libelles(b)['du']}"


def cadrage(b):
    """(emprise, vue d'ouverture) d'un bassin en [[ouest, sud], [est, nord]] : la vue est la clé `carte` du bassin, sinon son emprise."""
    (s, n), (o, e_) = b["emprise"]["lat"], b["emprise"]["lon"]
    emprise = [[o, s], [e_, n]]
    return emprise, (b.get("carte") or {}).get("vue") or emprise


def lien_bassin(b):
    """Le lien d'un bassin que lit carte-zones.js : nom, page, fond, zones, emprise et vue d'ouverture."""
    emprise, ouverture = cadrage(b)
    mots = donnees.libelles(b)
    return (f'<li><a href="{mots["url"]}" data-bassin="{b["cle"]}" data-fond="/assets/carte/{b["fond"]}.pmtiles" '
            f'data-zones="/assets/{fichier_zones(b)}" data-emprise=\'{json.dumps(emprise)}\' data-vue=\'{json.dumps(ouverture)}\'>'
            f'{e(mots["nom"])}</a></li>')


def zones(d):
    """[{n : nom, u : page, nv : niveau d'affichage (pays, seul, ile, archipel, region), ce : centre [lat, lon]}] des zones placées.
    De loin (pays, seul : en capitales), les destinations des régions du bassin (data/bassins/<bassin>.json) : dans chaque région et
    pour chaque pays, la zone elle-même quand le pays n'y apporte qu'une zone (Bretagne, Açores, Baléares, Floride), sinon le pays
    au milieu de ces zones (Portugal), sous le nom de la région quand elle est à lui seul (Maroc atlantique). D114 : un pays peut s'étendre sur plusieurs bassins et plusieurs régions, son
    nom au milieu de l'océan ne dirait rien et sa page ne serait pas la destination cliquée. De près, les autres zones ; l'île
    principale d'un pays réduit à une page (« seul ») n'est pas nommée une seconde fois au même point ; celle d'un pays à
    plusieurs pages (Grenade, Cuba) l'est, quand le nom du pays n'est plus affiché."""
    carte = page_zone.zones_carte(d)
    o, de_loin, pays_vus = [], set(), set()
    for region in d["bassin"]["regions"]:
        par_pays = {}
        for cle in region["zones"]:
            if cle in carte:
                par_pays.setdefault(cle.split("/")[0], []).append(cle)
        for pays, cles in par_pays.items():
            if cles == [pays]:  # le pays lui-même (Bahamas, Dominique) : nommé comme tel
                o.append({"n": donnees.nom_zone(d["par_cle"][pays]), "u": d["chemins"][pays], "nv": carte[pays]["nv"], "ce": carte[pays]["ce"]})
            elif len(cles) == 1:  # une zone du pays : elle porte le nom de loin, et de près (seul)
                z = d["par_cle"][cles[0]]
                o.append({"n": donnees.nom_zone(z), "u": d["chemins"][cles[0]], "nv": "seul", "ce": carte[cles[0]]["ce"]})
                de_loin.add(cles[0])
            else:  # plusieurs zones du pays : le pays, au milieu de ses escales dans la région ; sous le nom de la région quand
                poids = [max(carte[c]["m"] + carte[c]["po"], 1) for c in cles]  # elle est à lui seul (Maroc atlantique, Espagne méditerranéenne)
                ce = [round(sum(carte[c]["ce"][k] * w for c, w in zip(cles, poids)) / sum(poids), 4) for k in (0, 1)]
                nom = region["nom"] if len(par_pays) == 1 else donnees.nom_zone(d["par_cle"][pays])
                o.append({"n": nom, "u": d["chemins"][pays], "nv": "pays", "ce": ce})
            pays_vus.add(pays)
    for z in d["zones"]:
        cle = z["ext_key"]
        if cle not in carte or cle in de_loin:
            continue
        if z["niveau"] == "pays":
            if cle not in pays_vus:  # pays hors des régions du bassin : nommé comme avant
                o.append({"n": donnees.nom_zone(z), "u": d["chemins"][cle], "nv": carte[cle]["nv"], "ce": carte[cle]["ce"]})
            continue
        if d["chemins"][cle] == d["chemins"][z["pays"]] and carte[z["pays"]]["nv"] == "seul":
            continue
        o.append({"n": donnees.nom_zone(z), "u": d["chemins"][cle], "nv": carte[cle]["nv"], "ce": carte[cle]["ce"]})
    return o


def filtres():
    """Mouillages et ports, à montrer ou cacher (carte-zones.js) ; un repère de chaque genre en guise de légende."""
    return ('<div class="m-filtres" role="group" aria-label="Montrer sur la carte">'
            + "".join(f'<button class="n-filtre m-filtre" type="button" data-filtre="{t}" aria-pressed="true">{reperes.svg(c, 22)}{nom}</button>'
                      for t, c, nom in (("mouillage", "ancre", "Mouillages"), ("port", "port", "Ports")))
            + "</div>")


def icones():
    """Les repères de carte (D112), images des escales posées par carte-zones.js : tous les genres, l'index en a de chaque."""
    return json.dumps(reperes.images(), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


# La première vue du globe en image fixe (etl/terre.py), à la place du globe de MapLibre et à sa taille (carte-zones.js l'ajuste
# à la hauteur de la carte) : rien à attendre pour la voir. Sur un petit écran, MapLibre ne se charge qu'au premier geste (recette B7 :
# Lighthouse mobile 70, le calcul de la bibliothèque) ; sur ordinateur, tout de suite, et l'image s'efface quand le globe est dessiné.
AFFICHE = ('<picture class="m-plan__affiche"><source media="(min-width: 900px)" srcset="/assets/carte/globe-ordi-960.webp">'
           '<img class="m-plan__globe" src="/assets/carte/globe-640.webp" srcset="/assets/carte/globe-640.webp 640w, '
           '/assets/carte/globe-960.webp 960w" sizes="277px" width="640" height="640" alt="" fetchpriority="high"></picture>'
           '<p class="m-plan__geste" aria-hidden="true">Touchez le globe pour l’explorer</p>')


def construire(d, vues=None):
    """La carte du monde, ouverte sur le globe (bassin courant) ou sur le bassin de `d` (donnees.vue, D109). `vues` : les données
    de chaque bassin publié, dans l'ordre de data/bassins/ (par défaut, le seul bassin de `d`)."""
    b, vues = d["bassin"], vues or [d]
    chemin_, titre_ = chemin(b), titre(b)
    globe = b["cle"] == donnees.B["cle"]
    bassins = [v["bassin"] for v in vues]
    description = ("Toutes les destinations de Portolea sur une carte du monde : choisissez un bassin, puis une île ou un pays "
                   "pour ouvrir sa page, ses mouillages et ses ports.")
    url = f"{SITE_URL}{chemin_}"
    cadre = "" if globe else f' data-cadre="{b["cle"]}"'
    destinations = ", ".join(f'<a href="{donnees.libelles(x)["url"]}">Destinations {donnees.libelles(x)["du"]}</a>' for x in bassins)
    contenu = "\n".join([
        '<div class="m-page">',
        '<div class="s-contenu m-barre">',
        f'<h1 class="m-titre">{titre_}</h1>',
        '<p class="m-phrase">Le globe, puis le détail&nbsp;: zoomez sur un bassin, un pays, une île&nbsp;; un clic sur un nom ouvre sa page.</p>',
        "</div>",
        f'<div class="m-plan" data-fond="/assets/carte/monde.pmtiles" data-terre="/assets/carte/terre.pmtiles" '
        f'data-polices="/assets/carte/polices/"{cadre} '
        f'role="region" aria-label="{titre_} : le globe, puis les pays et les îles ; un clic sur un nom ouvre la page de la destination">',
        '<div class="m-plan__vue"></div>', *([AFFICHE] if globe else []),
        filtres(),
        f'<ul class="m-plan__bassins">{"".join(lien_bassin(x) for x in bassins)}</ul>',
        f'<script type="application/json" data-icones>{icones()}</script>',
        '<p class="m-plan__attente" aria-hidden="true">Chargement de la carte…</p>',
        '<noscript><p class="m-plan__attente">La carte a besoin de JavaScript. Les destinations sont listées ci-dessous.</p></noscript>',
        "</div>", "</div>",
        '<div class="s-contenu">',
        '<section class="s-section m-annuaire" aria-labelledby="t-regions">',
        '<header class="s-section__tete"><h2 class="t-h2" id="t-regions">Toutes les destinations, région par région</h2>',
        f'<p class="s-section__chapo">Les mêmes îles et pays que sur la carte, avec leur nombre de lieux. {destinations}.</p></header>',
        f'<div class="h-regions">{"".join(bloc_regions(v) for v in vues)}</div>',
        "</section>", "</div>"])
    lieux = [{"@type": "Place", "name": donnees.libelles(x)["nom"], "description": donnees.libelles(x)["etendue_maj"]} for x in bassins]
    graphe = noeuds_site() + [
        {"@type": "WebPage", "@id": url, "url": url, "name": titre_, "description": description, "inLanguage": donnees.LANGUE,
         "isPartOf": {"@id": f"{SITE_URL}/#site"}, "about": lieux if globe else [x for x in lieux if x["name"] == donnees.libelles(b)["nom"]]},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Portolea", "item": f"{SITE_URL}/{donnees.LANGUE}/"},
            {"@type": "ListItem", "position": 2, "name": titre_, "item": url}]}]
    nom = "carte" if globe else f"carte-{b['cle']}"
    return {"nom": nom, "chemin": f"{chemin_.strip('/')}/index.html", "url": url, "relatif": chemin_,
            "titre": f"{titre_} | Portolea", "description": description, "json_ld": json_ld(graphe), "contenu": contenu,
            "contenu_apercu": None, "symboles": "", "scripts": ["site.js", "carte.js", "carte-zones.js"], "index": False}
