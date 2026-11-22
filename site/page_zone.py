"""Pages de destination : pays, régions, archipels et îles, leurs hubs « mouillages » et « ports » (D003),
et l'annuaire du bassin (/fr/antilles/). Chaque page liste les escales de la zone, liées à leur fiche quand elle existe."""
from collections import defaultdict

import donnees
import fiche_auto
import page_lieu
from composants import SITE_URL, e, json_ld, noeuds_site
from page_accueil import bloc_regions
from page_lieu import ancetres, bloc_fil

ESCALES = ("mouillage", "port_marina")
LIBELLE = {"mouillage": "Mouillage", "port_marina": "Port"}
imp = donnees.imp
BASSIN = ("Antilles", f"/{donnees.LANGUE}/{donnees.BASSIN}/")


def lien(lieu, url, publiees):
    """Une escale : pilule vers sa fiche, ou pilule pointillée quand la fiche reste à écrire."""
    libelle = donnees.LIBELLE_SOUS_TYPE.get(lieu["sous_type"], LIBELLE[lieu["type"]])
    if url in publiees:
        return f'<li><a class="h-lien" href="{url}">{e(lieu["nom"])}<span class="h-lien__n">{e(libelle)}</span></a></li>'
    return (f'<li><span class="h-lien h-lien--sans">{e(lieu["nom"])}<span class="h-lien__n">{e(libelle)} · '
            'fiche à venir</span></span></li>')


def groupes(d, lieux, cle_de_groupe, nom_de_groupe, url_de_groupe, publiees):
    """Les escales réparties en groupes (île, archipel ou pays), chacun titré et lié à sa page."""
    par_groupe = defaultdict(list)
    for lieu in lieux:
        par_groupe[cle_de_groupe(lieu)].append(lieu)
    o = []
    for cle, membres in par_groupe.items():
        membres.sort(key=lambda x: (x["type"] != "mouillage", donnees.slug(x["nom"])))
        items = "".join(lien(x, d["chemins_lieux"][x["ext_key"]], publiees) for x in membres)
        titre = ""
        if len(par_groupe) > 1 or cle is not None:
            nom = e(nom_de_groupe(cle))
            titre = f'<h3 class="t-h3"><a href="{url_de_groupe(cle)}">{nom}</a></h3>' if url_de_groupe(cle) else f'<h3 class="t-h3">{nom}</h3>'
        o.append(f'<section class="h-region">{titre}<ul class="h-liens">{items}</ul></section>')
    return f'<div class="h-regions">{"".join(o)}</div>'


def presentation(zone, nom, medias):
    """Ce que l'admin a saisi pour la zone (D015) : (texte et activités, galerie, vidéos).
    Le texte : paragraphes séparés par une ligne vide. `medias` : (photos validées, vidéos validées, dimensions)."""
    photos_, videos_, dims = medias
    paragraphes = "".join(f"<p>{e(x.strip())}</p>" for x in (zone.get("texte") or "").split("\n\n") if x.strip())
    photos = [p for p in photos_.get(zone["ext_key"], []) if p["id"] in dims]
    galerie = page_lieu.bloc_galerie(nom, photos, dims, False) if photos else ""
    return paragraphes + page_lieu.bloc_activites(zone.get("activites")), galerie, page_lieu.bloc_videos(videos_.get(zone["ext_key"], []), False)


def page(etapes, etiquette, titre, chapo, corps, relatif, titre_page, description, tete=("", "", "")):
    """`tete` : (texte et activités, galerie, vidéos) de presentation(), pour les pages de zone."""
    texte, galerie, videos = tete
    contenu = (f'<div class="s-contenu"><nav class="l-fil" aria-label="Fil d’Ariane">{bloc_fil(etapes)}</nav>'
               f'<section class="s-section"><header class="s-section__tete"><p class="t-etiquette">{e(etiquette)}</p>'
               f'<h1 class="t-h1">{e(titre)}</h1><p class="t-lead s-section__chapo">{chapo}</p>{texte}</header>'
               f'{galerie}{corps}{videos}</section></div>')
    url = f"{SITE_URL}{relatif}"
    graphe = noeuds_site() + [
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": i, "name": n, "item": f"{SITE_URL}{u or relatif}"} for i, (n, u) in enumerate(etapes, 1)]},
        {"@type": "CollectionPage", "@id": url, "url": url, "name": titre_page, "description": description,
         "inLanguage": donnees.LANGUE, "isPartOf": {"@id": f"{SITE_URL}/#site"}, "dateModified": donnees.DATE_DONNEES_ISO},
    ]
    return {"nom": relatif.strip("/").replace("/", "-"), "chemin": relatif.strip("/") + "/index.html", "url": url,
            "relatif": relatif, "titre": titre_page, "description": description, "json_ld": json_ld(graphe),
            "contenu": contenu, "contenu_apercu": None, "symboles": "",
            "scripts": ["site.js", "lieu.js"] if galerie or videos else ["site.js"], "index": False}  # galerie et lecteur


def compte(lieux, publiees, d):
    n = {t: sum(x["type"] == t for x in lieux) for t in ESCALES}
    parts = [donnees.nombre(n[t], t) for t in ESCALES if n[t]]
    fiches = sum(d["chemins_lieux"][x["ext_key"]] in publiees for x in lieux)
    if not parts:
        return "Aucun mouillage ni port répertorié pour l’instant."
    return f'{" et ".join(parts)} répertoriés, dont {fiches} avec leur fiche. Données vérifiées le {donnees.DATE_DONNEES}.'


def construire(d, publiees):
    """Toutes les pages de destination. `publiees` : chemins des fiches construites."""
    escales = [x for x in d["lieux"] if x["type"] in ESCALES]
    dans = defaultdict(list)  # zone -> ses escales, sous-zones comprises
    for lieu in escales:
        for z in ancetres(d, lieu["zone_key"]):
            dans[z["ext_key"]].append(lieu)
    pages, faites = [], set()
    medias = (fiche_auto.photos_validees(), fiche_auto.videos_validees(), page_lieu.index_photos())

    for z in d["zones"]:  # les parents précèdent leurs enfants
        cle, relatif = z["ext_key"], d["chemins"][z["ext_key"]]
        if relatif in faites or z["pays"] in donnees.HORS_ACCUEIL:
            continue
        faites.add(relatif)
        nom = donnees.nom_zone(z)
        etapes, vus = [("Nootic", f"/{donnees.LANGUE}/"), BASSIN], set()
        for a in ancetres(d, cle):
            if d["chemins"][a["ext_key"]] not in vus:
                vus.add(d["chemins"][a["ext_key"]])
                etapes.append((donnees.nom_zone(a), d["chemins"][a["ext_key"]]))
        fil = etapes[:-1] + [(nom, None)]
        # Les escales groupées par sous-zone directe (celle qui mène à l'escale), les escales de la zone même à part.
        enfants = {x["ext_key"]: x for x in d["zones"] if x["parent"] == cle and d["chemins"][x["ext_key"]] != relatif}

        def enfant(lieu, enfants=enfants):
            return next((a["ext_key"] for a in ancetres(d, lieu["zone_key"]) if a["ext_key"] in enfants), None)

        def nom_groupe(k, nom=nom, enfants=enfants):
            return enfants[k]["nom"] if k else f"{nom} : autres escales"

        def url_groupe(k, enfants=enfants):
            return d["chemins"][k] if k else None

        lieux = dans[cle]
        hubs = [h for h in (donnees.hub(d, cle, t) for t in ESCALES) if h]
        boutons = "".join(f'<a class="h-lien" href="{h["url"]}">Les {h["texte"]}</a>' for h in hubs)
        corps = (f'<ul class="h-liens">{"".join(f"<li>{b}</li>" for b in [boutons] if b)}</ul>' if boutons else "")
        corps += groupes(d, lieux, enfant, nom_groupe, url_groupe, publiees) if lieux else ""
        if not lieux and enfants:
            corps += '<ul class="h-liens">' + "".join(
                f'<li><a class="h-lien" href="{d["chemins"][k]}">{e(x["nom"])}</a></li>' for k, x in enfants.items()) + "</ul>"
        ou = imp.PAYS[z["pays"]] if z["niveau"] != "pays" else "Antilles"
        pages.append(page(fil, donnees.NIVEAU[z["niveau"]], nom, e(compte(lieux, publiees, d)), corps, relatif,
                          f"{nom} ({ou}) : mouillages et ports | Nootic",
                          f"Les mouillages, ports et marinas de {nom} : abri, services et formalités, fiche par fiche."[:155],
                          presentation(z, nom, medias)))

        for type_ in ESCALES:
            h = donnees.hub(d, cle, type_)
            if not h:
                continue
            pluriel = donnees.TYPES[type_][2]
            choisis = [x for x in lieux if x["type"] == type_]
            titre = f"{pluriel.capitalize()} : {nom}"
            pages.append(page(etapes + [(pluriel.capitalize(), None)], donnees.NIVEAU[z["niveau"]], titre,
                              e(compte(choisis, publiees, d)), groupes(d, choisis, enfant, nom_groupe, url_groupe, publiees),
                              h["url"], f"{titre} | Nootic",
                              f"Les {pluriel} de {nom} répertoriés par Nootic, avec abri, fonds et services."[:155]))

    # L'annuaire du bassin et ses deux hubs, groupés par pays.
    racine = f"/{donnees.LANGUE}/"
    fil = [("Nootic", racine)]
    corps = (f'<ul class="h-liens"><li><a class="h-lien" href="{BASSIN[1]}mouillages/">Tous les mouillages</a></li>'
             f'<li><a class="h-lien" href="{BASSIN[1]}ports/">Tous les ports et marinas</a></li></ul>'
             f'<div class="h-regions">{bloc_regions(d)}</div>')
    pages.append(page(fil + [("Antilles", None)], "Bassin", "Toutes les destinations des Antilles",
                      e(compte(escales, publiees, d)), corps, BASSIN[1],
                      "Destinations des Antilles : mouillages et ports par pays | Nootic",
                      "De Miami au Venezuela : les pays, îles et archipels des Antilles, et leurs mouillages et ports."))

    for type_ in ESCALES:
        pluriel = donnees.TYPES[type_][2]
        choisis = sorted((x for x in escales if x["type"] == type_ and d["par_cle"][x["zone_key"]]["pays"] not in donnees.HORS_ACCUEIL),
                         key=lambda x: imp.PAYS[d["par_cle"][x["zone_key"]]["pays"]])
        pages.append(page(fil + [BASSIN, (pluriel.capitalize(), None)], "Bassin", f"{pluriel.capitalize()} des Antilles",
                          e(compte(choisis, publiees, d)),
                          groupes(d, choisis, lambda x: d["par_cle"][x["zone_key"]]["pays"], lambda k: imp.PAYS[k],
                                  lambda k: d["chemins"][k], publiees),
                          f"{BASSIN[1]}{donnees.TYPES[type_][0]}/", f"{pluriel.capitalize()} des Antilles | Nootic",
                          f"Tous les {pluriel} des Antilles répertoriés par Nootic, pays par pays."))
    return pages
