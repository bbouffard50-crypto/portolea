"""Bourse aux équipiers, SEO (D120, docs/BOURSE-EQUIPIERS.md § 3.2 « Par zone » et « Guides », § 3.4) : pages par zone, deux
guides qui répondent aux requêtes réelles (« bateau stop », « convoyage bateau »), et les blocs de maillage.

- /{lg}/equipiers/{pays}/ et /{lg}/equipiers/{pays}/{île}/ : même arbre que le guide. Une page par pays du guide ; une île,
  un archipel ou une région n'a la sienne que s'il a un texte propre ou une annonce au départ. Les annonces de la zone sont
  celles de l'instantané de page_trajets dont le lieu de départ est dans la zone. Ouverte aux moteurs à partir de trois
  annonces sur douze mois ou avec un texte propre ; sinon `noindex, follow` et hors du plan du site (règle anti-pages vides).
- /{lg}/bateau-stop/ et /{lg}/convoyage-bateau/ : guides rédigés, avec leurs questions (FAQPage), toujours ouverts.
- maillage(pages) : le bloc « Trouver un embarquement » pour le hub ; bloc_accueil(d) : les destinations du bloc de l'accueil.
"""
import json
from datetime import date
from pathlib import Path

import donnees
import page_compte
import page_equipiers
import page_missions
import page_regates
import page_trajets
from composants import SITE_URL, e, icones, json_ld, noeuds_site, questions_reponses, typo

LG = page_equipiers.LG
CHEMIN = page_equipiers.CHEMIN
BATEAU_STOP = f"/{LG}/bateau-stop/"
CONVOYAGE = f"/{LG}/convoyage-bateau/"
RESERVES = {"annonce", "membre", "publier", "trajets", "depart"}  # sous-segments de la bourse : jamais un slug de zone
AVERTISSEMENT = ('<p class="t-petit q-avertissement">Informations indicatives, non destinées à la navigation&nbsp;: consultez toujours '
                 'les cartes marines et les bulletins officiels.</p>')

# Textes propres des zones (clé de zone du guide) : faits connus et vérifiables, sans chiffre. Une zone qui en a un est ouverte
# aux moteurs même sans annonce ; ce sont aussi les destinations du bloc de l'accueil, dans cet ordre.
# Les textes qui nomment un bassin vivent dans contenu/ (test_bassin : aucun nom de bassin dans le code).
CONTENU = json.loads((Path(__file__).resolve().parent / "contenu/bourse-textes.json").read_text(encoding="utf-8"))
TEXTES = CONTENU["zones"]


def _ancetres(d, cle):
    while cle:
        yield cle
        cle = d["par_cle"][cle]["parent"]


def _chemin(d, cle):
    """/fr/equipiers/{chemin de la zone dans le guide, sans la langue}/"""
    return CHEMIN + d["chemins"][cle][len(f"/{LG}/"):]


def _page(nom, chemin, titre, description, contenu, graphe, index, **plus):
    return {"nom": nom, "chemin": chemin.strip("/") + "/index.html", "url": f"{SITE_URL}{chemin}", "titre": titre, "description": description,
            "json_ld": json_ld(noeuds_site() + graphe), "contenu": typo(contenu), "contenu_apercu": None, "symboles": "",
            "scripts": ["site.js"], "index": False, "noindex": not index, **plus}


def _ariane(url, *etapes):
    """BreadcrumbList : Portolea › étapes (nom, chemin) ; la dernière est la page."""
    items = [("Portolea", f"/{LG}/"), *etapes]
    return {"@type": "BreadcrumbList", "@id": f"{url}#ariane", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": n, "item": f"{SITE_URL}{c}"} for i, (n, c) in enumerate(items)]}


def _liens(titre, liens):
    """Une liste de liens (nom, chemin) sous un intertitre ; rien si elle est vide."""
    if not liens:
        return ""
    items = "".join('<li><a href="{}">{}</a></li>'.format(e(u), e(n)) for n, u in liens)
    return f'<h2 class="t-h3">{titre}</h2><ul class="q-ports">{items}</ul>'


def _ailleurs():
    """Les autres portes d'entrée de la bourse, communes à toutes les pages de zone (un seul texte à traduire)."""
    return (f'<p class="t-petit">Voir aussi&nbsp;: <a href="{page_regates.CHEMIN}">les régates</a> · '
            f'<a href="{page_missions.CHEMIN}">les emplois en mer</a> · <a href="{BATEAU_STOP}">le bateau-stop</a> · '
            f'<a href="{CONVOYAGE}">le convoyage</a></p>')


def zones(d, annonces, pages_trajets=(), aujourdhui=None):
    """Les pages de zone. `annonces` : l'instantané (page_trajets.instantane) ; `pages_trajets` : page_trajets.construire, pour ne
    lier que les pages de trajet et de port qui existent. Une annonce dont un lieu n'a pas de fiche est ignorée, comme là-bas."""
    aujourdhui = (aujourdhui or date.today()).isoformat()
    lp, cl = d["lieux_par_cle"], d["chemins_lieux"]
    connues = [a for a in annonces if a["depart_cle"] in cl and a["arrivee_cle"] in cl]
    noms = {k: donnees.nom_court(lp[k]["nom"]) for a in connues for k in (a["depart_cle"], a["arrivee_cle"])}
    existe = {p["chemin"] for p in pages_trajets}
    par_zone = {}
    for a in connues:
        for z in _ancetres(d, lp[a["depart_cle"]]["zone_key"]):
            par_zone.setdefault(z, []).append(a)
    regates_zone = {}
    for ev in page_regates.regates():
        for z in _ancetres(d, ev["zone"] if ev["zone"] in d["par_cle"] else None):
            regates_zone.setdefault(z, []).append(ev)
    ports = {}
    for x in d["lieux"]:
        if x["type"] == "port_marina" and x["ext_key"] in cl:
            for z in _ancetres(d, x["zone_key"]):
                ports.setdefault(z, []).append(x)
    retenues, vus = [], set()
    for z in d["zones"]:  # les parents précèdent leurs enfants
        k = z["ext_key"]
        if not d["total"][k] or d["chemins"][k] in vus:  # une île qui partage la page de son pays : une seule page
            continue
        if z["niveau"] != "pays" and k not in TEXTES and not par_zone.get(k):
            continue
        if _chemin(d, k)[len(CHEMIN):].split("/")[0] in RESERVES:
            raise ValueError(f"zone {k} : son adresse prendrait un sous-segment de la bourse")
        vus.add(d["chemins"][k])
        retenues.append(z)
    garde = {z["ext_key"] for z in retenues}
    parents = {z["ext_key"]: next((a for a in _ancetres(d, z["parent"]) if a in garde), None) for z in retenues}  # la plus proche page retenue
    trier = lambda liste: sorted(liste, key=lambda a: (a["date_fin"] < aujourdhui, a["date_debut"]))  # noqa: E731
    pages = []
    for z in retenues:
        k, nom = z["ext_key"], donnees.nom_zone(z)
        chemin, liste = _chemin(d, k), par_zone.get(k, [])
        slug = lambda c: page_trajets._slug(cl[c])  # noqa: E731
        departs = sorted({(noms[a["depart_cle"]], f'{page_trajets.DEPART}{slug(a["depart_cle"])}/') for a in liste})
        routes = sorted({(f'{noms[a["depart_cle"]]} → {noms[a["arrivee_cle"]]}' if a["depart_cle"] != a["arrivee_cle"] else noms[a["depart_cle"]],
                          f'{page_trajets.TRAJETS}{slug(a["depart_cle"])}' + ("" if a["depart_cle"] == a["arrivee_cle"] else f'--{slug(a["arrivee_cle"])}') + "/")
                         for a in liste})
        departs = [x for x in departs if x[1].strip("/") + "/index.html" in existe]
        routes = [x for x in routes if x[1].strip("/") + "/index.html" in existe]
        enfants = [(donnees.nom_zone(y), _chemin(d, y["ext_key"])) for y in retenues if parents.get(y["ext_key"]) == k]
        evs = [(ev["nom"], f'{page_regates.CHEMIN}{ev["slug"]}/') for ev in regates_zone.get(k, [])[:12]]
        quais = [(donnees.nom_court(x["nom"]), cl[x["ext_key"]]) for x in ports.get(k, [])[:8]]
        n = len(liste)
        compte = (f"{n} annonce{'s' if n > 1 else ''} au départ de cette zone sur douze mois." if n else
                  "Aucune annonce au départ de cette zone pour l’instant&nbsp;: publiez la première, les skippers et les équipiers de passage la verront.")
        contenu = "".join([
            f'<link rel="stylesheet" href="/assets/equipiers.css?v={page_compte.VERSION}"><div class="s-contenu q-bourse">',
            f'<p class="q-retour"><a href="{CHEMIN}">{icones.svg("arrow-left")}Bourse aux équipiers</a></p>',
            f'<h1 class="t-h1">{e(nom)}&nbsp;: équipiers et bateaux</h1>',
            f'<p class="t-lead">{compte}</p>',
            f"<p>{TEXTES[k]}</p>" if k in TEXTES else "",
            f'<ol class="q-liste">{"".join(page_trajets._ligne(a, noms, aujourdhui) for a in trier(liste)[:30])}</ol>' if liste else "",
            f'<p class="k-actions"><a class="n-btn n-btn--primaire" href="{page_equipiers.PUBLIER}">Publier une annonce</a>'
            f'<a class="n-btn n-btn--secondaire" href="{CHEMIN}">Chercher par trajet</a></p>',
            _liens("Ports de départ", departs), _liens("Trajets", routes), _liens("Îles et régions", enfants),
            _liens("Régates", evs), _liens("Ports et marinas où chercher un embarquement", quais),
            f'<p><a href="{e(d["chemins"][k])}">Le guide nautique&nbsp;: mouillages, ports et marinas</a></p>',
            _ailleurs(), AVERTISSEMENT, "</div>"])
        url = f"{SITE_URL}{chemin}"
        graphe = [_ariane(url, ("Bourse aux équipiers", CHEMIN), (nom, chemin))] + (page_trajets._liste_ld(url, liste) if liste else [])
        pages.append(_page(f"equipiers-zone-{chemin.strip('/').replace('/', '-')}", chemin, f"{nom} : équipiers et bateaux | Portolea",
                           f"Bourse aux équipiers, {nom} : bateaux qui cherchent des équipiers, équipiers disponibles, ports de départ et régates.",
                           contenu, graphe, n >= page_trajets.SEUIL or k in TEXTES,
                           bourse={"genre": "zone", "libelle": nom, "annonces": n, "parent": parents[k] is not None}))
    return pages


# ---- Guides ----

def _faq(paires):
    return '<div class="s-faq">' + "".join(
        f'<details><summary data-faq-q>{q}{icones.svg("chevron-down")}</summary><p data-faq-r>{r}</p></details>' for q, r in paires) + "</div>"


def _guide(nom, chemin, etiquette, h1, chapo, corps, paires, titre, description):
    contenu = typo("".join([
        f'<div class="s-contenu"><section class="s-section g-page" aria-labelledby="titre"><header class="s-section__tete">',
        f'<p class="t-etiquette">{etiquette}</p><h1 class="t-h1" id="titre">{h1}</h1><p class="t-lead s-section__chapo">{chapo}</p></header>',
        corps, '<h2 class="t-h2">Questions fréquentes</h2>', _faq(paires), AVERTISSEMENT, "</section></div>"]))
    url = f"{SITE_URL}{chemin}"
    faq = {"@type": "FAQPage", "@id": f"{url}#questions", "url": url, "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": r}} for q, r in questions_reponses(contenu)]}
    return _page(nom, chemin, titre, description, contenu, [faq, _ariane(url, ("Bourse aux équipiers", CHEMIN), (etiquette, chemin))], True,
                 bourse={"genre": "guide", "libelle": etiquette})


def _section(titre, *paragraphes, puces=()):
    return (f'<h2 class="t-h2">{titre}</h2>' + "".join(f"<p>{p}</p>" for p in paragraphes)
            + (f'<ul>{"".join(f"<li>{x}</li>" for x in puces)}</ul>' if puces else ""))


def bateau_stop():
    corps = "".join([
        _section("Le principe",
                 "Faire du bateau-stop, c’est embarquer comme équipier sur le bateau d’un autre pour un trajet&nbsp;: quelques heures "
                 "entre deux îles, ou plusieurs semaines pour traverser un océan. Le skipper y gagne des bras pour les quarts, la cuisine "
                 "et l’entretien&nbsp;; l’équipier, un voyage et une expérience de la mer qu’il n’aurait pas eus autrement.",
                 "Entre particuliers, les frais du voyage se partagent, sans bénéfice pour le skipper. Ce n’est ni un emploi ni une "
                 "croisière vendue&nbsp;: si l’on vous propose un salaire, ou si l’on vous demande un prix sans rapport avec les frais, "
                 f'c’est un autre cadre, celui des <a href="{page_missions.CHEMIN}">emplois en mer</a>.'),
        _section("Où trouver un bateau",
                 "Sur place, dans les marinas d’où partent les traversées&nbsp;: capitaineries, panneaux d’affichage des pontons et des "
                 "clubs, bars où se retrouvent les équipages. Une annonce en ligne, qui dit le trajet, les dates et votre expérience, "
                 "permet aux skippers de vous trouver avant que vous soyez sur le quai.",
                 f'Sur Portolea, cherchez par port de départ, port d’arrivée et dates dans la <a href="{CHEMIN}">bourse aux équipiers</a>, '
                 f'ou publiez vos disponibilités. Les <a href="{page_regates.CHEMIN}">régates</a> ont leur propre tableau d’équipiers.'),
        _section("Quand partir",
                 "La saison des cyclones de l’Atlantique nord court officiellement du 1er juin au 30 novembre. Les trajets suivent ce "
                 "calendrier&nbsp;:",
                 puces=[CONTENU["phrases"]["bateau_stop_1"],
                        CONTENU["phrases"]["bateau_stop_2"],
                        "<strong>Retour vers l’Europe</strong>&nbsp;: d’avril à juin, avant les cyclones, le plus souvent par les Açores. "
                        "Les vents sont moins réguliers qu’à l’aller et les bateaux moins nombreux.",
                        "<strong>Pendant la saison des cyclones</strong>&nbsp;: beaucoup de bateaux restent au sud de l’arc antillais ou "
                        "sont mis à terre&nbsp;; les places sont rares.",
                        "<strong>En Méditerranée</strong>&nbsp;: la saison court du printemps à l’automne."]),
        _section("Ce que le skipper attend",
                 puces=["Être disponible sur toute la durée du trajet, et prendre ses quarts, de nuit comme de jour.",
                        "Pour une traversée, avoir déjà passé des nuits en mer&nbsp;; testez le mal de mer sur une courte navigation avant de "
                        "vous engager.",
                        "Vivre à plusieurs dans un petit espace, économiser l’eau et l’énergie, participer à la cuisine et au rangement.",
                        "Un passeport valide pour tous les pays du trajet, et de quoi rentrer par vos propres moyens."]),
        _section("Partager les frais",
                 "Mettez-vous d’accord avant de partir, par écrit&nbsp;: ce que couvre la caisse de bord (nourriture, gasoil, taxes de "
                 "port et de mouillage), ce qu’elle ne couvre pas (l’entretien, l’assurance et les réparations du bateau restent au "
                 "propriétaire), et comment elle est alimentée. Gardez les tickets&nbsp;: la caisse se fait sur les dépenses réelles.",
                 "Portolea n’encaisse rien&nbsp;: ni commission, ni caution, ni acompte. Méfiez-vous de toute demande de versement avant "
                 "d’avoir rencontré le skipper et vu le bateau."),
        _section("Sécurité",
                 puces=["Rencontrez le skipper et visitez le bateau avant de vous engager&nbsp;; une sortie à la journée en dit long.",
                        "Vérifiez le matériel de sécurité&nbsp;: radeau de survie révisé, balise de détresse, gilet et harnais pour chacun, "
                        "lignes de vie, VHF, trousse de secours.",
                        "Demandez qui sera à bord et ce que le skipper a déjà fait comme navigations au large.",
                        "Laissez à un proche le nom du bateau, le trajet et les dates prévues.",
                        "Si quelque chose vous gêne avant le départ, ne partez pas&nbsp;: il y aura un autre bateau."]),
        _section("Formalités",
                 "À l’arrivée dans un pays, le skipper déclare l’équipage aux douanes et à l’immigration. Certains pays demandent à un "
                 "équipier arrivé par la mer de prouver qu’il pourra repartir, par un billet de retour par exemple. Renseignez-vous avant "
                 f'le départ auprès des autorités du pays d’arrivée, et voyez les <a href="/{LG}/preparer-sa-croisiere/#formalites">formalités '
                 "pays par pays</a>.")])
    paires = [
        ("Le bateau-stop coûte-t-il quelque chose&nbsp;?",
         "Vous participez aux frais du voyage, nourriture, gasoil et taxes de port, selon ce que vous avez convenu avec le skipper, "
         "sans bénéfice pour lui. Le voyage pour rejoindre le bateau et celui du retour restent à votre charge."),
        ("Faut-il de l’expérience pour traverser l’Atlantique&nbsp;?",
         "Pas toujours. Beaucoup de skippers acceptent un équipier motivé qui a déjà passé quelques jours en mer et qui reste capable de "
         "prendre son quart. Une expérience de la navigation de nuit est un vrai plus."),
        ("Quand chercher un bateau pour la transatlantique&nbsp;?",
         "La plupart des voiliers quittent les Canaries ou le Cap-Vert entre fin novembre et janvier. Les équipiers qui cherchent sur "
         "place arrivent souvent dès octobre ou novembre&nbsp;; une annonce en ligne permet de commencer plus tôt."),
        ("Combien de temps dure la traversée&nbsp;?",
         CONTENU["phrases"]["bateau_stop_3"]),
        ("Peut-on rentrer en Europe en bateau-stop&nbsp;?",
         CONTENU["phrases"]["bateau_stop_4"])]
    return _guide("bateau-stop", BATEAU_STOP, "Bateau-stop", CONTENU["phrases"]["bateau_stop_5"],
                  "Où trouver un bateau, quand partir, comment partager les frais et ce qu’il faut vérifier avant de monter à bord.",
                  corps, paires, "Bateau-stop : traverser l’Atlantique comme équipier | Portolea",
                  CONTENU["phrases"]["bateau_stop_6"])


def convoyage():
    corps = "".join([
        _section("Qu’est-ce qu’un convoyage&nbsp;?",
                 CONTENU["phrases"]["convoyage_1"]),
        _section("Qui convoie",
                 puces=["<strong>Un convoyeur professionnel</strong>, payé à la journée, au mille ou au forfait, avec un ou plusieurs "
                        "équipiers. Pour un convoyage rémunéré, il lui faut un titre adapté au bateau, à la zone et au pavillon&nbsp;: "
                        "demandez-le, avec ses références.",
                        "<strong>Le propriétaire</strong>, avec des amis ou des équipiers trouvés pour l’occasion, en partageant les frais.",
                        "<strong>Des équipiers</strong>, souvent défrayés de la nourriture, parfois du billet retour, payés quand ils ont "
                        "l’expérience demandée. C’est une bonne façon de faire ses premiers milles au large."]),
        _section("Ce qui fait le prix",
                 "La rémunération du convoyeur et de l’équipage, leurs billets d’aller et de retour, la nourriture, le gasoil, les taxes "
                 "de port et de clearance, et la remise en état de ce qui casse en route. Le prix dépend de la distance, du bateau, de "
                 "la saison et de l’équipage nécessaire. Demandez un devis écrit qui dit ce qui est compris, et qui paie les jours "
                 "d’attente d’une fenêtre météo ou une escale imprévue.",
                 "Pour les longues distances, un bateau peut aussi voyager sur un navire de charge&nbsp;: comparez les deux."),
        _section("Avant le départ",
                 puces=["Prévenez votre assureur&nbsp;: le contrat doit couvrir le convoyage, sur ce trajet et avec ce skipper.",
                        "Réunissez les papiers du bateau et, si vous n’êtes pas à bord, une procuration pour le convoyeur.",
                        "Faites un état des lieux écrit, avec photos, au départ et à l’arrivée.",
                        "Signez un contrat&nbsp;: dates, trajet, rémunération, frais, annulation, attente météo.",
                        "Vérifiez que le matériel de sécurité correspond à la zone de navigation."]),
        _section("Trouver un convoyeur ou un convoyage",
                 f'Propriétaires et loueurs publient leurs convoyages dans les <a href="{page_missions.CHEMIN}">emplois en mer</a>&nbsp;: '
                 "les convoyeurs y postulent avec leur profil. Pour embarquer comme équipier sur un convoyage en partageant les frais, "
                 f'cherchez dans la <a href="{CHEMIN}">bourse aux équipiers</a>, et lisez le <a href="{BATEAU_STOP}">guide du bateau-stop</a>.')])
    paires = [
        ("Combien coûte un convoyage&nbsp;?",
         "Cela dépend de la distance, du bateau, de la saison et de l’équipage nécessaire. Demandez plusieurs devis écrits, détaillés "
         "poste par poste, et comparez ce qu’ils comprennent."),
        (CONTENU["phrases"]["convoyage_2"],
         "Le plus souvent d’avril à juin, avant la saison des cyclones, en passant par les Açores."),
        ("Le convoyeur doit-il avoir un diplôme&nbsp;?",
         "Pour un convoyage rémunéré, oui&nbsp;: un titre professionnel adapté à la taille du bateau et à la zone, selon les règles de "
         "son pavillon. Vérifiez-le avant de signer."),
        ("Peut-on embarquer comme équipier sur un convoyage&nbsp;?",
         "Oui. Les convoyeurs cherchent souvent des équipiers pour les longues étapes&nbsp;; c’est une façon d’apprendre la navigation "
         "au large sur un trajet direct.")]
    return _guide("convoyage-bateau", CONVOYAGE, "Convoyage de bateau", "Convoyage de bateau&nbsp;: déplacer un voilier d’un port à un autre",
                  "Ce qu’est un convoyage, qui le fait, ce qui fait le prix et ce qu’il faut préparer avant de confier son bateau.",
                  corps, paires, "Convoyage de bateau : comment ça marche | Portolea",
                  "Convoyage de voilier ou de bateau à moteur : qui convoie, ce qui fait le prix, assurance, contrat et état des lieux, "
                  "trouver un convoyeur.")


def construire(d, annonces, pages_trajets=(), aujourdhui=None):
    """Les guides puis les pages de zone."""
    return [bateau_stop(), convoyage()] + zones(d, annonces, pages_trajets, aujourdhui)


# ---- Maillage ----

def _libelle(p):
    return (p.get("bourse") or {}).get("libelle") or p["titre"].split(" : ")[0]


def maillage(pages, limite=12):
    """Bloc HTML (français) « Trouver un embarquement » pour le hub de la bourse. `pages` : les pages de la bourse assemblées
    (page_trajets.construire + construire ci-dessus). Liens : hub, zones (ouvertes aux moteurs d'abord, puis les plus fournies ;
    pays avant îles), régates, emplois, guides, et les pages de trajet et de port ouvertes aux moteurs."""
    zones_ = sorted((p for p in pages if (p.get("bourse") or {}).get("genre") == "zone"),
                    key=lambda p: (p["noindex"], -p["bourse"]["annonces"], p["bourse"]["parent"], p["bourse"]["libelle"]))[:limite]
    ouvertes = lambda prefixe: sorted((p for p in pages if p["chemin"].startswith(prefixe) and not p["noindex"]), key=_libelle)[:limite]  # noqa: E731
    lien = lambda p: f'<li><a href="/{p["chemin"][:-len("index.html")]}">{e(_libelle(p))}</a></li>'  # noqa: E731
    bloc = lambda titre, liste: f'<h3 class="t-h3">{titre}</h3><ul class="q-ports">{"".join(lien(p) for p in liste)}</ul>' if liste else ""  # noqa: E731
    return "".join([
        '<section class="q-bloc" aria-labelledby="q-t-embarquement"><h2 class="t-h2" id="q-t-embarquement">Trouver un embarquement</h2>',
        '<ul class="q-ports">',
        f'<li><a href="{page_regates.CHEMIN}">Régates&nbsp;: équipiers et bateaux</a></li>',
        f'<li><a href="{page_missions.CHEMIN}">Emplois en mer&nbsp;: convoyages, skippers, équipages</a></li>',
        f'<li><a href="{BATEAU_STOP}">Le bateau-stop, mode d’emploi</a></li>',
        f'<li><a href="{CONVOYAGE}">Le convoyage de bateau</a></li></ul>',
        bloc("Par destination", zones_),
        bloc("Ports de départ", ouvertes(page_trajets.DEPART[1:])),
        bloc("Trajets", ouvertes(page_trajets.TRAJETS[1:])), "</section>"])


def bloc_accueil(d):
    """Les destinations du bloc « Embarquer comme équipier » de l'accueil : les zones qui ont un texte propre (toujours ouvertes)."""
    liens = [f'<a href="{_chemin(d, k)}">{e(donnees.nom_zone(d["par_cle"][k]))}</a>' for k in TEXTES if k in d["par_cle"] and d["total"][k]]
    return f'<p class="h-section__suite">Par destination&nbsp;: {" · ".join(liens)}</p>' if liens else ""
