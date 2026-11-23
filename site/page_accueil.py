"""Page d'accueil : carte des îles en plein écran (surbrillance et mini-fiche des zones au survol, accueil.js), barre de recherche et
itinéraire à la Google Maps sous le H1, chiffres, annuaire des destinations, îles, préparer une croisière."""
import json
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
import donnees  # noqa: E402
from page_lieu import FONDS, POLICES_APERCU, b64  # noqa: E402
from composants import (SITE_URL, e, icones, icones_du_modele, json_ld, noeuds_site,  # noqa: E402
                        questions_reponses, remplir, rose)

TITRE = "Guide nautique des Antilles : mouillages et ports | Nootic"
DESCRIPTION = ("Où mouiller aux Antilles ? {n} mouillages, ports et repères de Miami au Venezuela : "
               "fond, abri et règles de chaque lieu. Gratuit, consultable hors ligne.")
PICTO = {"mouillage": "anchor", "port_marina": "sailboat"}
SYMBOLES = ["anchor", "sailboat", "hammer", "map-pin", "bookmark", "x", "coins"]  # icônes que le script de la page dessine lui-même
FOND = "antilles"  # fond de carte de l'accueil, de Miami au Venezuela (etl/fond_carte.py antilles)


def bloc_regions(d):
    o = []
    for region, texte, destinations in donnees.destinations(d):
        liens = "".join(
            f'<li><a class="h-lien" href="{x["url"]}">{e(x["nom"])}<span class="h-lien__n">{x["n"]}'
            f'<span class="s-masque"> {"lieu" if x["n"] == 1 else "lieux"}</span></span></a></li>' for x in destinations)
        o.append(f'<section class="h-region"><h3 class="t-h3">{e(region)}</h3><p class="h-region__texte">{e(texte)}</p>'
                 f'<ul class="h-liens">{liens}</ul></section>')
    return "".join(o)


def bloc_iles(iles):
    o = []
    for ile in iles:
        types = ""
        for t in ile["types"]:
            texte = (f'<a href="{t["hub"]["url"]}" aria-label="{e(ile["nom"])} : {t["texte"]}">{t["texte"]}</a>'
                     if t["hub"] else f'<span>{t["texte"]}</span>')
            types += f'<li>{icones.svg(PICTO[t["type"]])}{texte}</li>'
        o.append(f'<li class="h-ile"><h3 class="h-ile__nom"><a href="{ile["url"]}">{e(ile["nom"])}</a></h3>'
                 f'<p class="h-ile__zone">{e(ile["situation"])}</p><ul class="h-ile__types">{types}</ul></li>')
    return "".join(o)


def bloc_hubs(hubs):
    return "".join(f'<li><a href="{h["url"]}">{e(h["libelle"])} : {h["texte"]}</a></li>' for h in hubs)


def bloc_exemples(exemples):
    return ", ".join(f'<a href="{x["url"]}">{e(x["nom"])}</a>' for x in exemples)


def symboles():
    return ('<svg class="s-symboles" aria-hidden="true" focusable="false">'
            + "".join(f'<symbol id="i-{n}" viewBox="0 0 24 24">{icones.chemins(n)}</symbol>' for n in SYMBOLES) + "</svg>")


def plan(apercu):
    """Attributs et données de la carte plein écran : fichiers du site, ou tout dans la page pour l'aperçu."""
    if not apercu:
        return f'data-fond="/assets/carte/{FOND}.pmtiles" data-polices="/assets/carte/polices/"', ""
    polices = {f"{p}/0-255": b64(FONDS / "polices" / p / "0-255.pbf") for p in POLICES_APERCU}
    return ('data-fond="#fond-accueil" data-polices="#polices-accueil"',
            f'<script type="text/plain" id="fond-accueil">{b64(FONDS / f"{FOND}.pmtiles")}</script>'
            f'<script type="application/json" id="polices-accueil">{json.dumps(polices)}</script>')


def construire(d, url_exemple):
    """La page d'accueil. `url_exemple` : la fiche que montre l'encart « Exemple de fiche »."""
    modele = (ICI / "pages/accueil.html").read_text(encoding="utf-8")
    icones.ensure_files(icones_du_modele(modele) | set(SYMBOLES) | set(PICTO.values()))
    t = donnees.totaux(d)
    iles = donnees.iles_phares(d)
    valeurs = {
        "n_lieux": t["lieux"], "n_pays": t["pays"], "n_iles": t["iles"], "date_donnees": donnees.DATE_DONNEES,
        "n_mouillages": t["mouillages"], "n_ports": t["ports"],
        "exemples": bloc_exemples(donnees.exemples(d)),
        "regions": bloc_regions(d), "iles": bloc_iles(iles), "hubs": bloc_hubs(donnees.autres_hubs(d, {i["cle"] for i in iles})),
        "rose": rose({"NE", "E", "SE"}, "Abritée des vents de nord-est à sud-est. Autres secteurs non confirmés."),
        "url_exemple": url_exemple,
    }
    sources, donnees_plan = plan(False)
    contenu = remplir(modele, {**valeurs, "plan_sources": sources, "plan_donnees": donnees_plan})
    sources, donnees_plan = plan(True)
    contenu_apercu = remplir(modele, {**valeurs, "plan_sources": sources, "plan_donnees": donnees_plan})
    relatif = f"/{donnees.LANGUE}/"
    url = f"{SITE_URL}{relatif}"
    description = DESCRIPTION.format(n=t["lieux"])
    graphe = noeuds_site() + [
        {"@type": "FAQPage", "@id": url, "url": url, "name": TITRE, "description": description, "inLanguage": donnees.LANGUE,
         "isPartOf": {"@id": f"{SITE_URL}/#site"}, "dateModified": donnees.DATE_DONNEES_ISO,
         "about": {"@type": "Place", "name": "Antilles", "description": "De Miami au Venezuela"},
         "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": r}}
                        for q, r in questions_reponses(contenu)]},
    ]
    return {
        "nom": "accueil", "chemin": f"{donnees.LANGUE}/index.html", "url": url, "relatif": relatif,
        "titre": TITRE, "titre_apercu": "Accueil Nootic", "description": description, "json_ld": json_ld(graphe),
        "contenu": contenu, "contenu_apercu": contenu_apercu, "symboles": symboles(), "scripts": ["site.js", "carte.js", "accueil.js"],
        "index": True,
    }
