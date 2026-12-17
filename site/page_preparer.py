"""« Préparer sa croisière » (D125) : une page par bassin publié, /fr/<bassin>/preparer-sa-croisiere/, et la page commune
/fr/preparer-sa-croisiere/ (le choix du bassin et ce qui vaut partout).

Les Antilles gardent leur guide rédigé (`pages/preparer-antilles.html`, D060). Les autres bassins sont tirés des tables :
formalités (`data/raw/passages/formalites-pays.csv`, autorités de chaque pays, D116), saisons cycloniques
(`itineraire_donnees.CYCLONES`), vent moyen par mois (ICOADS, `climatologie-vent.csv`), monnaies (Wikidata, texte des pays).
Une page de bassin dont les formalités couvrent moins de 80 % des pays reste hors des moteurs (D125)."""
import csv
import math
import re
from collections import defaultdict
from html import escape as e
from urllib.parse import urlparse

import donnees
import itineraire_donnees
import page_zone
from composants import SITE_URL, json_ld, noeuds_site, questions_reponses, remplir

imp = donnees.imp

ICI = page_zone.ICI
SEGMENT = "preparer-sa-croisiere"
PASSAGES = donnees.RACINE / "data/raw/passages"
COUVERTURE = 0.8  # part des pays du bassin dont les formalités sont connues, en dessous : noindex (D125)
ECART_ZONE = 6  # degrés : un pays dont les escales s'étalent davantage a son vent par région, pas un seul
POINTS = ["N", "NE", "E", "SE", "S", "SO", "O", "NO"]


def chemin(b):
    return f"/{donnees.LANGUE}/{b['slug'][donnees.LANGUE]}/{SEGMENT}/"


def formalites():
    with (PASSAGES / "formalites-pays.csv").open(encoding="utf-8") as f:
        return {r["pays"]: r for r in csv.DictReader(f)}


def vents():
    """{(lat, lon) : [(direction, force) × 12]} de la grille de 2° (vent d'où il vient, nœuds)."""
    grille = defaultdict(lambda: [None] * 12)
    with (PASSAGES / "climatologie-vent.csv").open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            grille[(float(r["lat"]), float(r["lon"]))][int(r["mois"]) - 1] = (float(r["direction"]), float(r["force_nd"]))
    return {k: v for k, v in grille.items() if all(v)}


def case_proche(grille, lat, lon):
    """La case de la grille la plus proche du point (longitudes comparées par-dessus l'antiméridien)."""
    def ecart(k):
        dlon = abs(k[1] - lon) % 360
        return (k[0] - lat) ** 2 + (min(dlon, 360 - dlon) * math.cos(math.radians(lat))) ** 2
    return min(grille, key=ecart)


def plus_proche(grille, lat, lon):
    return grille[case_proche(grille, lat, lon)]


def point(direction):
    return POINTS[round(direction / 45) % 8]


def de(mois):
    """« de novembre », « d’avril »."""
    return f"d’{mois}" if mois[0] in "aeiou" else f"de {mois}"


def date_fr(iso):
    a, m, j = iso.split("-")
    return f"{int(j)} {page_zone.MOIS[int(m) - 1]} {a}"


def lien_pays(d, code):
    return f'<a href="{d["chemins"][code]}">{e(imp.PAYS[code])}</a>'


def pays_du_bassin(d):
    """Les pays du bassin qui ont des escales, dans l'ordre des zones."""
    avec = {x["zone_key"].split("/")[0] for x in d["lieux"] if x["type"] in page_zone.ESCALES}
    return [z["pays"] for z in d["zones"] if z["niveau"] == "pays" and z["pays"] in avec]


def region(d, cle):
    """La zone juste sous le pays (région, archipel ou île) d'une zone."""
    while d["par_cle"][cle]["parent"] and d["par_cle"][d["par_cle"][cle]["parent"]]["niveau"] != "pays":
        cle = d["par_cle"][cle]["parent"]
    return cle


def lignes_vent(d, pays, grille):
    """[(libellé, 12 mois)] : un point par pays, ou par région quand ses escales s'étalent ; des régions d'un même pays qui
    tombent sur la même case de la grille partagent une ligne (« Grèce · Îles Ioniennes, Épire »)."""
    lignes = {}
    for code in pays:
        escales = [x for x in d["lieux"] if x["type"] in page_zone.ESCALES and x["zone_key"].split("/")[0] == code and x.get("lat") is not None]
        if not escales:
            continue
        groupes = {code: escales}
        lats, lons = [x["lat"] for x in escales], [x["lon"] for x in escales]
        if max(lats) - min(lats) > ECART_ZONE or max(lons) - min(lons) > ECART_ZONE:
            groupes = defaultdict(list)
            for x in escales:
                groupes[region(d, x["zone_key"]) if "/" in x["zone_key"] else code].append(x)
        for cle, xs in sorted(groupes.items(), key=lambda g: -len(g[1])):
            case = case_proche(grille, sum(x["lat"] for x in xs) / len(xs), sum(x["lon"] for x in xs) / len(xs))
            nom = donnees.nom_zone(d["par_cle"][cle]) if cle != code else None
            lignes.setdefault((code, case), []).append(nom if nom != imp.PAYS[code] else None)  # « Cuba · Cuba » : le pays seul
    return [(imp.PAYS[code] + (" · " + ", ".join(noms) if noms[0] else ""), grille[case]) for (code, case), noms in lignes.items()]


def force(noeuds):
    """Teinte d'une case : 1 sous 10 nœuds, 2 jusqu'à 14, 3 jusqu'à 18, 4 au-delà."""
    return 1 + sum(round(noeuds) > s for s in (9, 14, 18))


def bloc_vent(lignes):
    tete = "".join(f'<th scope="col" title="{m}">{m[0].upper()}</th>' for m in page_zone.MOIS)
    rangs = "".join(f'<tr><th scope="row">{e(nom)}</th>' + "".join(
        f'<td class="p-f{force(f)}" title="{page_zone.MOIS[i]}">{point(dr)}<br><b>{round(f)}</b></td>' for i, (dr, f) in enumerate(mois)) + "</tr>"
        for nom, mois in lignes)
    return (f'<div class="p-vent"><table><thead><tr><td></td>{tete}</tr></thead><tbody>{rangs}</tbody></table></div>'
            '<p class="l-corriger">Vent moyen au large, par mois : la direction d’où il vient et sa force en nœuds (ICOADS, NOAA, '
            'moyennes 1971-2000). Plus la case est colorée, plus le vent est fort. Une moyenne cache les coups de vent et les brises locales : consultez les bulletins officiels '
            'avant chaque traversée.</p>')


def bloc_cyclones(d, pays):
    """Les mois de cyclone des pays et régions du bassin (CYCLONES), ou leur absence."""
    lignes = []
    for cle, saisons in itineraire_donnees.CYCLONES.items():
        code = cle.split("/")[0]
        if code in pays and (cle == code or cle in d["par_cle"]):
            mois = [m for a, b in saisons for m in (range(a, b + 1) if a <= b else [*range(a, 13), *range(1, b + 1)])]
            nom = imp.PAYS[code] if cle == code else f"{imp.PAYS[code]} · {donnees.nom_zone(d['par_cle'][cle])}"
            lignes.append((nom, mois, saisons))
    if not lignes:
        return ("<p>Aucun des pays où Portolea a des escales dans ce bassin n’a de saison cyclonique. La saison se choisit au vent "
                "et à la température : le tableau des vents ci-dessous donne les mois calmes et les mois ventés.</p>")
    tete = "".join(f'<th scope="col" title="{m}">{m[0].upper()}</th>' for m in page_zone.MOIS)
    rangs = "".join(f'<tr class="z-risque"><th scope="row">{e(n)}</th>' + "".join(
        f'<td{" class=z-on" if m in mois else ""}></td>' for m in range(1, 13)) + "</tr>" for n, mois, _ in lignes)
    par_saison = defaultdict(list)  # « De novembre à avril : Fidji, Tonga… » plutôt qu'une ligne par pays
    for n, _, s in lignes:
        par_saison[" et ".join(f"{de(page_zone.MOIS[a - 1])} à {page_zone.MOIS[b - 1]}" for a, b in s)].append(n)
    detail = "".join(f"<li><strong>{page_zone.majuscule(q)}</strong> : {e(', '.join(ns))}.</li>" for q, ns in par_saison.items())
    return (f'<p>Saison des cyclones, là où il y en a :</p><table class="z-an" aria-hidden="true"><thead><tr><td></td>{tete}</tr>'
            f'</thead><tbody>{rangs}</tbody></table><ul class="h-puces">{detail}</ul><p>Aucune baie n’est un abri garanti : suivez les avis des '
            'services météorologiques nationaux et prévoyez où mettre le bateau à l’abri.</p>')


def texte_formalite(r):
    morceaux = [r[k].strip().rstrip(".") for k in ("declaration", "frais", "note") if r[k].strip()]
    texte = ". ".join(m[:1].upper() + m[1:] for m in morceaux) + "."
    if r["fiabilite"] == "officiel" and r["source"]:
        hote = urlparse(r["source"]).netloc.removeprefix("www.")
        quand = f"Relevé le {date_fr(r['verifie_le'])} sur {e(hote)}"
    else:
        quand = f"Relevé le {date_fr(r['verifie_le'])} d’après des récits de navigateurs, à confirmer"
    return f'{e(texte)} <small>{quand}.</small>'


def bloc_formalites(d, pays, regles):
    lignes = []
    for code in pays:
        r = regles.get(code)
        dd = texte_formalite(r) if r and r["fiabilite"] != "non_verifie" else \
            "Formalités à confirmer auprès des autorités du pays avant le départ : ports d’entrée, démarches et droits."
        lignes.append(f'<div><dt>{lien_pays(d, code)}</dt><dd>{dd}</dd></div>')
    return ("<p>Chaque pays a ses formalités d’entrée et de sortie. Entre deux pays de l’espace Schengen, il n’y en a souvent "
            "aucune ; au départ ou à l’arrivée d’un pays tiers, le pavillon Q reste hissé jusqu’à la fin de la clearance.</p>"
            f'<dl class="h-pays">{"".join(lignes)}</dl>')


def bloc_securite(d, pays, regles):
    avis = [(c, regles[c]["securite"]) for c in pays if c in regles and regles[c]["securite"].strip()]
    return "".join(f"<p>{lien_pays(d, c)} : {e(t.strip())}</p>" for c, t in avis)


def bloc_monnaies(d, pays, faits):
    par = defaultdict(list)
    for code in pays:
        c = page_zone.contenu_zone(d["chemins"][code])
        m = re.split(r"[;(]", page_zone.monnaie(faits.get(code, {}), c))[0].strip()
        if m:
            par[page_zone.majuscule(m)].append(lien_pays(d, code))
    return '<ul class="h-puces">' + "".join(f"<li><strong>{e(m)}</strong> : {', '.join(ps)}.</li>" for m, ps in par.items()) + "</ul>" if par else ""


def question(cle, icone, titre, corps, large=False, faq="tout"):
    """Une question du guide. faq : « tout » (la réponse entière dans la FAQPage), « intro » (son premier paragraphe
    seulement : un tableau ou une liste de pays aplatis en un bloc ne se lisent pas, ni ne se traduisent) ou None (hors FAQ)."""
    if not corps:
        return ""
    if faq == "intro":
        corps = corps.replace("<p>", "<p data-faq-r>", 1)
    return (f'<article class="h-q{" h-q--large" if large else ""}" id="{cle}"><h2 class="h-q__titre"{" data-faq-q" if faq else ""}>'
            f'{{{{icone:{icone}}}}}<span>{titre}</span></h2><div class="h-q__reponse"{" data-faq-r" if faq == "tout" else ""}>{corps}</div></article>')


def ariane(b, titre, url):
    mots = donnees.libelles(b)
    return {"@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "Portolea", "item": f"{SITE_URL}/{donnees.LANGUE}/"},
        {"@type": "ListItem", "position": 2, "name": mots["nom"], "item": f"{SITE_URL}{mots['url']}"},
        {"@type": "ListItem", "position": 3, "name": titre, "item": url}]}


def page(b, contenu, titre, description, noindex=False, maj=None):
    url = f"{SITE_URL}{chemin(b)}"
    graphe = [{"@type": "Article", "@id": f"{url}#guide", "headline": titre, "url": url, "inLanguage": donnees.LANGUE,
               "publisher": {"@id": f"{SITE_URL}/#organisation"}, **({"dateModified": maj} if maj else {})},
              {"@type": "FAQPage", "@id": url, "url": url, "mainEntity": [
                  {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": r}} for q, r in questions_reponses(contenu)]},
              ariane(b, titre, url)]
    return {"nom": f"preparer-{b['cle']}", "chemin": f"{chemin(b).lstrip('/')}index.html", "url": url,
            "titre": f"{titre} | Portolea", "description": description, "json_ld": json_ld(noeuds_site() + graphe),
            "contenu": contenu, "contenu_apercu": None, "symboles": "", "scripts": ["site.js"], "index": False,
            "noindex": noindex, **({"maj": maj} if maj else {})}


def tete(b, titre, chapo, sommaire):
    mots = donnees.libelles(b)
    liens = "".join(f'<a href="#{c}">{t}</a>' for c, t in sommaire)
    return (f'<div class="s-contenu"><section class="s-section g-page" aria-labelledby="titre"><header class="s-section__tete g-tete">'
            f'<p class="t-etiquette"><a href="{mots["url"]}">{e(mots["nom"])}</a> · Guide pratique</p>'
            f'<h1 class="t-h1" id="titre">{e(titre)}</h1><p class="t-lead s-section__chapo">{chapo}</p>'
            f'<nav class="g-sommaire" aria-label="Sommaire">{liens}</nav></header><div class="h-guide">')


def pied(b):
    mots = donnees.libelles(b)
    return (f'</div><p class="h-section__suite"><a class="n-btn n-btn--primaire" href="/{donnees.LANGUE}/itineraires/nouveau/">'
            f'Préparer un itinéraire</a> <a class="n-btn n-btn--secondaire" href="{mots["url"]}">Les destinations {e(mots["du"])}</a> '
            f'<a class="n-btn n-btn--discret" href="/{donnees.LANGUE}/{SEGMENT}/">Les autres bassins</a></p></section>'
            '<p class="l-corriger">{{icone:info}} Informations indicatives : Portolea ne remplace ni les cartes marines officielles '
            'ni les bulletins météo, et les formalités changent. Faites-les confirmer auprès des autorités avant de partir.</p></div>')


def antilles(b):
    """Le guide rédigé des Antilles (D060), déplacé sous son bassin."""
    contenu = remplir((ICI / "pages/preparer-antilles.html").read_text(encoding="utf-8"), {})
    titre = f"Préparer sa croisière {donnees.libelles(b)['au']}"
    return page(b, contenu, titre, f"{b['textes']['preparer']} : ce qu’un équipage vérifie avant une croisière "
                f"{donnees.libelles(b)['au']}.")


def construire(d, faits=None):
    """La page « préparer » du bassin de `d` (donnees.vue)."""
    b = d["bassin"]
    if b["cle"] == "antilles":
        return antilles(b)
    mots = donnees.libelles(b)
    pays, regles = pays_du_bassin(d), formalites()
    faits = faits if faits is not None else page_zone.lire(page_zone.FAITS)
    connus = [c for c in pays if c in regles and regles[c]["fiabilite"] != "non_verifie"]
    titre = f"Préparer sa croisière {mots['au']}"
    corps = [
        question("saison", "calendar", f"Quand naviguer {e(mots['au'])}&nbsp;?", bloc_cyclones(d, pays)),
        question("vents", "wind", "Quel vent attendre, mois par mois&nbsp;?", bloc_vent(lignes_vent(d, pays, vents())), large=True, faq=None),
        question("securite", "triangle-alert", "Quelles zones éviter&nbsp;?", bloc_securite(d, pays, regles)),
        question("formalites", "stamp", "Quelles formalités dans chaque pays&nbsp;?", bloc_formalites(d, pays, regles), large=True, faq="intro"),
        question("monnaies", "banknote", "Quelle monnaie emporter&nbsp;?", bloc_monnaies(d, pays, faits))]
    sommaire = [(c, t) for c, t in (("saison", "Saison"), ("vents", "Vents"), ("securite", "Zones à éviter"),
                                    ("formalites", "Formalités"), ("monnaies", "Monnaies")) if f'id="{c}"' in "".join(corps)]
    chapo = (f"{e(b['textes']['preparer'])}. Saison, vents et formalités des {len(pays)} pays où Portolea a des escales "
             f"{e(mots['au'])}, relevés auprès de leurs autorités : faites-les confirmer avant de partir.")
    contenu = remplir(tete(b, titre, chapo, sommaire) + "".join(corps) + pied(b), {})
    dates = [regles[c]["verifie_le"] for c in connus]
    return page(b, contenu, titre, f"{b['textes']['preparer']} : saison, vents et formalités des {len(pays)} pays "
                f"{mots['du']}.", noindex=len(connus) < COUVERTURE * len(pays), maj=max(dates) if dates else None)


def valeurs_commune(vues):
    """Les champs de `pages/preparer-sa-croisiere.html` : un lien par bassin publié, sous chaque question."""
    def ligne(b, ancre, texte):
        return f'<li><a href="{chemin(b)}#{ancre}"><strong>{e(donnees.libelles(b)["nom"])}</strong></a> : {texte}</li>'
    regles = formalites()
    bassins, saison, formalites_, redevances, securite = [], [], [], [], []
    for d in vues:
        b, mots = d["bassin"], donnees.libelles(d["bassin"])
        pays = pays_du_bassin(d)
        bassins.append(f'<li><a class="p-bassin" href="{chemin(b)}"><strong>{e(mots["nom"])}</strong>'
                       f'<span>{e(mots["etendue_maj"])} · {len(pays)} pays</span><span>{e(b["textes"]["preparer"])}</span></a></li>')
        cyclones = sorted({imp.PAYS[k.split("/")[0]] for k in itineraire_donnees.CYCLONES if k.split("/")[0] in pays})
        saison.append(ligne(b, "saison", "saison cyclonique de juin à novembre ; la plupart des croisières se font de décembre à mai"
                            if b["cle"] == "antilles" else (f"saison cyclonique dans certains pays ({', '.join(cyclones)})" if cyclones
                                                            else "pas de saison cyclonique ; vent moyen mois par mois")))
        formalites_.append(ligne(b, "formalites", f"les formalités de {len(pays)} pays"))
        redevances.append(ligne(b, "redevances", "parcs marins, bouées et droits d’ancrage relevés")
                          if b["cle"] == "antilles" else ligne(b, "formalites", "taxes de croisière et droits d’entrée, pays par pays"))
        avis = [imp.PAYS[c] for c in pays if c in regles and regles[c]["securite"].strip()]
        if b["cle"] == "antilles" or avis:
            avis = ["Haïti", "Cuba"] + avis if b["cle"] == "antilles" else avis  # cités par le guide rédigé (D060)
            securite.append(ligne(b, "securite", ", ".join(avis)))
    return {"bassins": "".join(bassins), "saison": "".join(saison), "formalites": "".join(formalites_), "redevances": "".join(redevances),
            "securite": "".join(securite)}
