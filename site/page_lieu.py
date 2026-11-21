"""Fiche d'un lieu : ce qu'un équipage doit savoir, une carte, la publicité et l'affiliation.

Le texte rédigé vient de site/contenu/lieux/<nom>.json, tiré des guides du fondateur. La position, la zone,
les lieux voisins et les distances viennent des données. La carte suit le trait de côte OpenStreetMap
mis en cache pour les Grenadines (carte_hero.REQUETE) : une fiche hors de cette emprise demandera d'élargir la requête.

Publicité : trois emplacements au plus, jamais avant les règles et le mouillage, toujours marqués « Publicité »,
avec leur place réservée. Le site public n'en affiche aucun tant qu'aucune régie n'est configurée (NOOTIC_PUB) ;
l'aperçu les montre pour juger de la mise en page.
"""
import json
import math
import os
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
import carte_hero  # noqa: E402
import donnees  # noqa: E402
from composants import (SITE_URL, date_fr, degres_minutes, e, icones, icones_du_modele, json_ld,  # noqa: E402
                        milles, noeuds_site, questions_reponses, remplir, rose, typo)

CONTENU = ICI / "contenu"
PUB_ACTIVE = bool(os.environ.get("NOOTIC_PUB"))
EMPLACEMENTS = {"contenu-1": (300, 250), "contenu-2": (300, 250), "colonne": (300, 600)}
RAYON, NB_VOISINS = 10, 6  # milles, nombre de mouillages et ports voisins listés
ORDRE_OFFRES = ["bateau", "hebergement", "activites", "voiture", "equipement"]
LIBELLE_TYPE = {"mouillage": "Mouillage", "port_marina": "Port", "reparation": "Chantier", "poi": "Repère"}
MARQUEUR = {"mouillage": ("", "anchor"), "port_marina": (" n-marqueur--port", "sailboat"),
            "reparation": (" n-marqueur--port", "hammer"), "poi": (" n-marqueur--repere", None)}
LARGEUR, HAUTEUR, DEMI_HAUTEUR = 400, 300, 2.7  # carte : unités SVG ; demi-hauteur en milles


def ancetres(d, cle):
    """Les zones du pays jusqu'à la zone `cle` incluse."""
    res = []
    while cle:
        res.append(d["par_cle"][cle])
        cle = res[-1]["parent"]
    return res[::-1]


def distance(lieu, autre):
    """« 1,0 M », ou « ≈ 2 M » quand l'une des deux positions est approximative."""
    m = milles((lieu["lat"], lieu["lon"]), (autre["lat"], autre["lon"]))
    if "approx" in (lieu["coord_status"], autre["coord_status"]):
        return f"≈ {max(1, round(m))} M"
    return f"{m:.1f} M".replace(".", ",")


def voisins(d, lieu):
    """Mouillages et ports placés à moins de RAYON milles, du plus proche au plus lointain."""
    res = []
    for autre in d["lieux"]:
        if autre is lieu or autre["lat"] is None or autre["type"] not in ("mouillage", "port_marina"):
            continue
        m = milles((lieu["lat"], lieu["lon"]), (autre["lat"], autre["lon"]))
        if m <= RAYON:
            res.append((m, autre))
    return [autre for _, autre in sorted(res, key=lambda x: x[0])][:NB_VOISINS]


def offres(d, lieu, affiliation):
    """Une offre par catégorie parmi celles de la zone du lieu ou de ses zones parentes."""
    chaine = {z["ext_key"] for z in ancetres(d, lieu["zone_key"])}
    choisies = {}
    for offre in affiliation["offres"]:
        if offre["categorie"] not in choisies and chaine & set(offre["zones"]):
            choisies[offre["categorie"]] = offre
    return [choisies[c] for c in ORDRE_OFFRES if c in choisies]


# ---------- Carte ----------

def carte(d, lieu, fiche, proches):
    """Le lieu et ses abords, sur le trait de côte OpenStreetMap, centré sur le lieu.

    Renvoie le SVG et les voisins pointés : ceux dont la position est vérifiée et qui tombent dans le cadre.
    """
    demi = DEMI_HAUTEUR / 60
    k = HAUTEUR / (2 * demi)
    kx = k * math.cos(math.radians(lieu["lat"]))
    nord, ouest = lieu["lat"] + demi, lieu["lon"] - LARGEUR / kx / 2
    sud, est = nord - 2 * demi, ouest + LARGEUR / kx

    def xy(lat, lon):
        return (lon - ouest) * kx, (nord - lat) * k

    contours = carte_hero.contours(xy, LARGEUR, HAUTEUR, 0.4)
    o = [f'<svg viewBox="0 0 {LARGEUR} {HAUTEUR}" preserveAspectRatio="xMidYMid slice" aria-hidden="true" focusable="false">',
         f'<rect class="n-carte__eau" width="{LARGEUR}" height="{HAUTEUR}"/>', '<g class="c-grille">']
    pas = 2 / 60  # une ligne toutes les deux minutes d'arc
    lat = math.ceil(sud / pas) * pas
    while lat < nord:
        y = xy(lat, 0)[1]
        o.append(f'<line x1="0" y1="{y:.1f}" x2="{LARGEUR}" y2="{y:.1f}"/>')
        if 14 < y < HAUTEUR - 16:  # pas de graduation coupée par le bord
            o.append(f'<text x="5" y="{y - 4:.1f}">{_dm(lat)} N</text>')
        lat += pas
    lon = math.ceil(ouest / pas) * pas
    while lon < est:
        x = xy(0, lon)[0]
        o.append(f'<line x1="{x:.1f}" y1="0" x2="{x:.1f}" y2="{HAUTEUR}"/>')
        if x + 44 < LARGEUR:
            o.append(f'<text x="{x + 4:.1f}" y="{HAUTEUR - 6}">{_dm(-lon)} O</text>')
        lon += pas
    o.append("</g>")
    o.append(f'<path class="n-carte__terre" d="{carte_hero.trace_terre(contours)}"/>')
    for nom in fiche["carte"]["noms"]:
        x, y = xy(nom["lat"], nom["lon"])
        classe = "c-nom-terre" if nom.get("terre") else "c-nom-eau"
        o.append(f'<text class="{classe}" x="{x:.1f}" y="{y:.1f}" text-anchor="middle">{e(nom["texte"])}</text>')
    pointes = []
    for autre in proches:
        x, y = xy(autre["lat"], autre["lon"])
        if autre["coord_status"] != "ok" or not (4 < x < LARGEUR - 4 and 4 < y < HAUTEUR - 4):
            continue  # à cette échelle, une position approximative tomberait à terre ou au mauvais endroit
        pointes.append(autre)
        if autre["type"] == "mouillage":
            o.append(f'<circle class="c-point c-point--mouillage" cx="{x:.1f}" cy="{y:.1f}" r="4"/>')
        else:
            o.append(f'<rect class="c-point c-point--port" x="{x - 3.5:.1f}" y="{y - 3.5:.1f}" width="7" height="7" rx="1.5"/>')
    mille = k / 60
    ex, ey = LARGEUR - 14, HAUTEUR - 22
    o.append(f'<g class="c-echelle"><path d="M{ex - mille:.1f} {ey - 3}v3h{mille:.1f}v-3"/>'
             f'<text x="{ex - mille / 2:.1f}" y="{ey - 6}" text-anchor="middle">1 M</text></g>')
    x, y = xy(lieu["lat"], lieu["lon"])
    _, picto = MARQUEUR[lieu["type"]]
    famille = "mouillage" if lieu["type"] == "mouillage" else "port"
    o.append(f'<g class="c-marque c-marque--{famille}" transform="translate({x:.1f} {y:.1f})"><circle class="c-anneau" r="20"/>'
             f'<circle class="c-marque__fond" r="15"/>{carte_hero.pictogramme(picto, 17)}</g>')
    return "".join(o) + "</svg>", pointes


def _dm(degres):
    """12.4667 -> « 12°28′ »."""
    minutes = round(abs(degres) * 60)
    return f"{minutes // 60}°{minutes % 60:02d}′"


# ---------- Blocs ----------

def bloc_fil(etapes):
    items = []
    for nom, url in etapes:
        items.append(f'<li><a href="{url}">{e(nom)}</a></li>' if url else f'<li aria-current="page">{e(nom)}</li>')
    return f'<ol>{"".join(items)}</ol>'


def bloc_regles(fiche):
    o = [f'<div class="n-alerte n-alerte--reglement">{icones.svg("shield")}<div><div class="n-alerte__titre">{e(r["titre"])}</div>'
         f'{e(r["texte"])}</div></div>' for r in fiche["regles"]]
    puces = "".join(f"<li>{e(x)}</li>" for x in fiche["arriver"])
    o.append(f'<div class="n-alerte">{icones.svg("navigation")}<div><div class="n-alerte__titre">Arriver</div>'
             f'<ul class="l-puces">{puces}</ul></div></div>')
    return "".join(o)


def bloc_abri(fiche):
    a = fiche["abri"]
    return (f'<div class="n-rose">{rose(set(a["secteurs"]), a["description"])}<div class="n-rose__legende">'
            f'<div><strong>{e(a["titre"])}</strong>{e(a["detail"])}</div>'
            f'<div><span class="n-rose__cle n-rose__cle--abrite"></span>Abrité&nbsp;&nbsp; <span class="n-rose__cle"></span>Non confirmé</div>'
            f'</div></div>')


def bloc_attributs(fiche):
    o = []
    for a in fiche["attributs"]:
        nuance = f'<span class="n-attributs__nuance">{e(a["nuance"])}</span>' if a.get("nuance") else ""
        o.append(f'<div><dt>{e(a["label"])}</dt><dd>{e(a["valeur"])}{nuance}</dd></div>')
    return f'<dl class="n-attributs">{"".join(o)}</dl>'


def bloc_services(fiche):
    o = []
    for s in fiche["services"]:
        faits = "".join(f"<li>{icones.svg(ic)}<span>{e(t)}</span></li>" for ic, t in s["faits"])
        contacts = "".join(
            f'<li>{icones.svg(ic)}' + (f'<a href="{lien}">{e(t)}</a>' if lien else f"<span>{e(t)}</span>") + "</li>"
            for ic, t, lien in s["contacts"])
        note = (f'<div class="n-alerte n-alerte--attention">{icones.svg("triangle-alert")}<div>{e(s["note"])}</div></div>'
                if s.get("note") else "")
        o.append(f'<article class="l-operateur"><h3 class="t-h3">{e(s["nom"])}</h3><p class="l-operateur__ou">{e(s["ou"])}</p>'
                 f'<ul class="l-liste">{faits}</ul><ul class="l-contacts">{contacts}</ul>{note}</article>')
    return "".join(o)


def bloc_a_terre(fiche):
    return "".join(f"<li>{icones.svg(ic)}<span>{e(t)}</span></li>" for ic, t in fiche["a_terre"])


def bloc_a_voir(d, lieu, fiche):
    par_cle = {x["ext_key"]: x for x in d["lieux"]}
    o = []
    for item in fiche["a_voir"]:
        cible = par_cle.get(item.get("lieu"))
        nom = f'<a href="{d["chemins_lieux"][cible["ext_key"]]}">{e(item["nom"])}</a>' if cible else e(item["nom"])
        loin = f'<span class="l-voir__distance">{distance(lieu, cible)}</span>' if cible and cible["lat"] is not None else ""
        o.append(f'<li>{icones.svg(item["icone"])}<div><h3 class="l-voir__nom">{nom}{loin}</h3><p>{e(item["texte"])}</p></div></li>')
    return "".join(o)


def bloc_affiliation(choisies, ile, mention):
    if not choisies:
        return ""
    cartes = "".join(
        f'<li class="s-offre">{icones.svg(o["icone"])}<div class="s-offre__texte"><h3>{e(o["titre"])}</h3><p>{e(o["texte"])}</p></div>'
        f'<div class="s-offre__action"><a class="n-btn n-btn--secondaire" href="/go/{o["id"]}/" rel="sponsored noopener" '
        f'target="_blank">{e(o["bouton"])}</a><span class="s-offre__mention">Lien affilié</span></div></li>' for o in choisies)
    return (f'<section class="s-affil" aria-labelledby="t-affil"><div class="s-affil__tete">'
            f'<h2 class="t-h3" id="t-affil">Préparer votre escale à {e(ile)}</h2><p class="s-affil__mention">{e(mention)}</p></div>'
            f'<ul class="s-affil__offres">{cartes}</ul></section>')


def bloc_voisins(d, lieu, proches):
    o = []
    for autre in proches:
        classe, picto = MARQUEUR[autre["type"]]
        if autre["coord_status"] == "approx":
            classe += " n-marqueur--approx"
        zone = d["par_cle"][autre["zone_key"]]
        ou = donnees.nom_zone(zone) if zone["niveau"] == "pays" else f'{zone["nom"]}, {donnees.imp.PAYS[zone["pays"]]}'
        position = " · position approximative" if autre["coord_status"] == "approx" else ""
        o.append(f'<li><a class="n-lieu n-lieu--plat" href="{d["chemins_lieux"][autre["ext_key"]]}">'
                 f'<span class="n-marqueur n-marqueur--petit{classe}">{icones.svg(picto) if picto else ""}</span>'
                 f'<span><span class="n-lieu__nom">{e(donnees.nom_court(autre["nom"]))}</span>'
                 f'<span class="n-lieu__zone">{LIBELLE_TYPE[autre["type"]]} · {e(ou)}{position}</span></span>'
                 f'<span class="l-voisins__distance">{distance(lieu, autre)}</span></a></li>')
    return "".join(o)


def bloc_renvois(d, lieu):
    zone = d["par_cle"][lieu["zone_key"]]
    liens = [f'<a href="{d["chemins"][zone["ext_key"]]}">Toute l’île de {e(zone["nom"])}</a>']
    for type_ in donnees.TYPES:
        h = donnees.hub(d, zone["ext_key"], type_)
        if h:
            liens.insert(0, f'<a href="{h["url"]}">Les {h["texte"]} de {e(zone["nom"])}</a>')
    return f'<p class="l-renvois">{"&nbsp;· ".join(liens)}</p>'


def bloc_faq(fiche):
    o = []
    for x in fiche["faq"]:
        question = x["q"].rstrip(" \u00a0?")  # le point d'interrogation revient derrière une espace insécable
        o.append(f'<details><summary data-faq-q>{e(question)}&nbsp;?{icones.svg("chevron-down")}</summary>'
                 f'<p data-faq-r>{e(x["r"])}</p></details>')
    return "".join(o)


def bloc_en_bref(fiche):
    lignes = "".join(f"<div><dt>{e(c)}</dt><dd>{e(v)}</dd></div>" for c, v in fiche["en_bref"])
    return (f'<section class="l-bref" aria-labelledby="t-bref"><h2 class="t-etiquette" id="t-bref">En bref</h2>'
            f'<dl>{lignes}</dl><a class="n-btn n-btn--primaire n-btn--large" href="#avis">Donner un avis</a></section>')


def bloc_pub(nom, apercu):
    """Emplacement publicitaire : place réservée, mention visible, rien sur le site public sans régie."""
    if not (apercu or PUB_ACTIVE):
        return ""
    largeur, hauteur = EMPLACEMENTS[nom]
    texte = f"Emplacement publicitaire · {largeur} × {hauteur}" if apercu else ""
    return (f'<aside class="s-pub s-pub--{nom}{" s-pub--apercu" if apercu else ""}" aria-label="Publicité" data-pub="{nom}">'
            f'<p class="s-pub__mention">Publicité</p>'
            f'<div class="s-pub__cadre" style="--pub-l: {largeur}px; --pub-h: {hauteur}px">{texte}</div></aside>')


# ---------- Page ----------

def construire(d, nom):
    fiche = typo(json.loads((CONTENU / "lieux" / f"{nom}.json").read_text(encoding="utf-8")))
    affiliation = typo(json.loads((CONTENU / "affiliation.json").read_text(encoding="utf-8")))
    modele = (ICI / "pages/lieu.html").read_text(encoding="utf-8")
    lieu = next(x for x in d["lieux"] if x["ext_key"] == fiche["lieu"])
    zone = d["par_cle"][lieu["zone_key"]]
    pays = donnees.imp.PAYS[zone["pays"]]
    relatif = d["chemins_lieux"][lieu["ext_key"]]
    url = f"{SITE_URL}{relatif}"
    proches = voisins(d, lieu)
    vue, pointes = carte(d, lieu, fiche, proches)
    choisies = offres(d, lieu, affiliation)

    icones.ensure_files(icones_du_modele(modele) | {"shield", "navigation", "triangle-alert", "chevron-down", "radio",
                        "phone", "message-circle"} | {ic for s in fiche["services"] for ic, *_ in s["faits"] + s["contacts"]}
                        | {ic for ic, _ in fiche["a_terre"]} | {x["icone"] for x in fiche["a_voir"]}
                        | {o["icone"] for o in choisies} | {p for _, p in MARQUEUR.values() if p})

    etapes, vus = [("Nootic", f"/{donnees.LANGUE}/")], set()
    for z in ancetres(d, lieu["zone_key"]):
        chemin = d["chemins"][z["ext_key"]]
        if chemin not in vus:
            vus.add(chemin)
            etapes.append((donnees.nom_zone(z), chemin))
    etapes.append((fiche["nom"], None))

    badges = '<span class="n-badge n-badge--reglement">' + icones.svg("stamp") + "Port d’entrée</span>" \
        if any("Port d’entrée" in r["titre"] for r in fiche["regles"]) else ""
    if lieu["coord_status"] == "ok":
        badges += f'<span class="n-badge n-badge--succes">{icones.svg("circle-check")}Position vérifiée</span>'
    else:
        badges += f'<span class="n-badge n-badge--alerte">{icones.svg("triangle-alert")}Position approximative</span>'
    icones.ensure_files({"stamp", "circle-check"})

    def rendre(apercu):
        return remplir(modele, {
            "fil": bloc_fil(etapes), "etiquette": e(fiche["etiquette"]), "nom": e(fiche["nom"]),
            "zone": e(f'{zone["nom"]}, {pays}' if zone["niveau"] != "pays" else pays),
            "verifie_le": date_fr(fiche["verifie_le"]), "badges": badges, "resume": e(fiche["resume"]),
            "carte": vue, "coordonnees": degres_minutes(lieu["lat"], lieu["lon"]),
            "voisins_carte": e(typo(f" Voisins pointés : {', '.join(donnees.nom_court(x['nom']) for x in pointes)}.") if pointes else ""),
            "regles": bloc_regles(fiche), "abri": bloc_abri(fiche), "attributs": bloc_attributs(fiche),
            "services": bloc_services(fiche), "a_terre": bloc_a_terre(fiche), "a_voir": bloc_a_voir(d, lieu, fiche),
            "affiliation": bloc_affiliation(choisies, zone["nom"], affiliation["mention"]),
            "voisins": bloc_voisins(d, lieu, proches), "renvois": bloc_renvois(d, lieu), "faq": bloc_faq(fiche),
            "en_bref": bloc_en_bref(fiche),
            "pub_contenu_1": bloc_pub("contenu-1", apercu), "pub_contenu_2": bloc_pub("contenu-2", apercu),
            "pub_colonne": bloc_pub("colonne", apercu),
        })

    contenu = rendre(False)
    faq = questions_reponses(contenu)
    graphe = noeuds_site() + [
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": i, "name": n, "item": f"{SITE_URL}{u or relatif}"}
            for i, (n, u) in enumerate(etapes, 1)]},
        {"@type": "Place", "@id": f"{url}#lieu", "name": fiche["nom"], "url": url, "description": fiche["resume"],
         "geo": {"@type": "GeoCoordinates", "latitude": round(lieu["lat"], 5), "longitude": round(lieu["lon"], 5)},
         "containedInPlace": {"@type": "Place", "name": zone["nom"], "containedInPlace": {"@type": "Country", "name": pays}}},
        {"@type": "FAQPage", "@id": url, "url": url, "name": fiche["titre_page"], "description": fiche["description"],
         "inLanguage": donnees.LANGUE, "isPartOf": {"@id": f"{SITE_URL}/#site"}, "dateModified": fiche["verifie_le"],
         "about": {"@id": f"{url}#lieu"},
         "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": r}} for q, r in faq]},
    ]
    return {
        "nom": nom, "chemin": relatif.strip("/") + "/index.html", "url": url, "relatif": relatif,
        "titre": fiche["titre_page"], "titre_apercu": f"Fiche {fiche['nom']}", "description": fiche["description"],
        "json_ld": json_ld(graphe), "contenu": contenu, "contenu_apercu": rendre(True),
        "symboles": "", "scripts": ["site.js"], "index": False,
    }
