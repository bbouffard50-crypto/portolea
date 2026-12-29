"""Page « Préparer un itinéraire » (D040, docs/ITINERAIRE.md §0, §1 et §8) : /fr/itineraires/nouveau/.

Visible par tous (photo de une, formulaire sur sa feuille, idées de croisière), le calcul est réservé aux membres connectés :
itineraire-page.js ouvre la connexion à la demande, garde la saisie et relance le calcul au retour. Le moteur (itineraire.js)
tourne dans le navigateur sur /assets/itineraire.json ; le contenu des étapes (photos, textes, avitaillement) vient de
/assets/itineraire-fiches.json. Sans configuration Supabase : démonstration, le calcul reste ouvert.
"""
import re as _re
from pathlib import Path as _Path

import donnees
import fiche_auto
import page_compte
import page_lieu
import reperes
from composants import SITE_URL, e, icones, json_ld, noeuds_site, typo



def bassins_relief():
    """Les bassins dont le relief du cinéma 3D (etl/relief.py) est là : jeux mer ET terre (les parties -2… ne comptent pas)."""
    carte = _Path(__file__).resolve().parent / "assets/carte"
    return sorted(m.group(1) for p in carte.glob("relief-mer-*.pmtiles")
                  for m in [_re.fullmatch(r"relief-mer-([a-z][a-z-]*[a-z])\.pmtiles", p.name)]
                  if m and (carte / f"relief-terre-{m.group(1)}.pmtiles").exists())

CHEMIN = f"/{donnees.LANGUE}/itineraires/nouveau/"
# Icônes que le script dessine (<use href="#i-…">) : les siennes, celles des activités et des genres d'événements.
SYMBOLES = ("sailboat", "anchor", "ship", "moon", "sun", "clock", "route", "stamp", "utensils", "triangle-alert", "info", "refresh-cw",
            "download", "play", "pause", "chevron-right", "chevron-down", "map-pin", "map", "flag", "gauge", "check", "circle-alert",
            "shopping-basket", "droplets", "fuel", "camera", "wind", "waves", "turtle", "tree-palm", "footprints", "fish", "binoculars",
            "landmark", "star", "calendar-days", "music", "party-popper", "church", "coins", "shield", "radio", "compass", "navigation",
            "list-checks", "external-link", "x", "image", "send", "copy", "link", "ship-wheel", "shopping-cart", "octagon-alert", "file-down",
            "phone", "sliders-horizontal")
BATEAUX = (("cata", "Catamaran"), ("mono", "Voilier monocoque"), ("moteur_lent", "Moteur, trawler"),
           ("moteur_semi", "Moteur, vedette"), ("moteur_rapide", "Moteur rapide"))
# Quatre styles de croisière (fondateur, 27/11/2026, D071) : chacun fixe le rythme et le choix des escales ; ils remplacent
# l'expérience, l'équipage et le rythme (le moteur compte un équipage expérimenté).
STYLES = (("farniente", "Découverte & farniente"), ("terroir", "Escales & terroir"), ("cap", "Cap & traversées"), ("equilibre", "Équilibré"))
MOIS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre")
# Photos de une, par ordre de préférence : la première que etl/photos.py a préparée. Choisies à l'œil, jamais par calcul.
UNES = ("saint-vincent-et-les-grenadines-mustique-mustique-britannia-bay-lovell-2",
        "guadeloupe-terre-de-haut-pain-de-sucre-anse-a-cointe-petite-anse-de-terre-de-haut-2", "sainte-lucie-marigot-bay-2")
_MARIN = "guides-gp-vc-gd/martinique-1-ports-mouillages.md/Le Marin, port de plaisance"
# Idées de croisière par bassin (D116), dans l'ordre de data/bassins/ (Antilles d'abord) : (titre, sous-titre, port de départ,
# destinations souhaitées, nuits, photo ou None). Le script remplit le formulaire et lance.
_ANTILLES = (("Les Grenadines", "14 nuits depuis Le Marin", _MARIN, "VC/archipel:Grenadines", 14,
          "saint-vincent-et-les-grenadines-bequia-port-elizabeth-admiralty-bay-mouillage-principal-2"),
         ("Sainte-Lucie et les Pitons", "7 nuits depuis Le Marin", _MARIN, "LC", 7, "sainte-lucie-malgretoute-2"),
         ("Les Saintes et Marie-Galante", "7 nuits depuis Pointe-à-Pitre",
          "guides-gp-vc-gd/guadeloupe-1-saintes-grande-terre.md/Marina Bas-du-Fort, Le Gosier", "GP/archipel:Les Saintes,GP/ile:Marie-Galante", 7,
          "guadeloupe-terre-de-haut-pain-de-sucre-anse-a-cointe-petite-anse-de-terre-de-haut-2"),
         ("Carriacou et les Grenadines", "7 nuits depuis la Grenade",
          "guides-gp-vc-gd/grenadines-2-carriacou-ilots.md/Port Louis Marina, St George’s, Grenade", "GD/archipel:Grenadines,VC/archipel:Grenadines", 7,
          "grenade-carriacou-hillsborough-bay-1"))
_MED, _ATL, _IND, _PAC = "mediterranee-guides/", "atlantique-guides/", "ocean-indien-guides/", "pacifique-guides/"
IDEES = {
    "antilles": _ANTILLES,
    "mediterranee": (
        ("Le sud de la Corse", "7 nuits depuis Propriano", _MED + "corse/Port de Plaisance de Propriano",
         "mediterranee-guides/corse/Cala Giunco (Îles Lavezzi),mediterranee-guides/corse/Baie de Rondinara", 7, None),
        ("Majorque et Cabrera", "7 nuits depuis Palma", _MED + "baleares/Palma",
         "ES/region:Îles Baléares/ile:Cabrera,mediterranee-guides/baleares/Port de Sóller", 7, None),
        ("Porquerolles et Port-Cros", "5 nuits depuis Hyères", _MED + "provence-cote-d-azur/Port d'Hyères (Port Saint-Pierre)",
         "FR/region:Provence-Alpes-Côte d’Azur/archipel:Îles d’Hyères", 5, None),
        ("Capri, Ischia et les îles Pontines", "7 nuits depuis Procida", _MED + "italie-tyrrhenienne/Marina di Procida",
         "IT/region:Campanie/ile:Capri,IT/region:Latium/archipel:Îles Pontines", 7, None),
        ("L’île d’Elbe et Giglio", "6 nuits depuis Portoferraio", _MED + "italie-tyrrhenienne/Portoferraio",
         "IT/region:Toscane/archipel:Archipel toscan/ile:Giglio", 6, None),
        ("Le golfe de Marmaris", "5 nuits depuis Marmaris", _MED + "turquie/Marmaris Limanı",
         "mediterranee-guides/turquie/Bozukkale Koyu,mediterranee-guides/turquie/Bencik Koyu", 5, None)),
    "atlantique": (
        ("La Bretagne sud", "7 nuits depuis Concarneau", _ATL + "bretagne/Concarneau",
         "FR/region:Bretagne/archipel:Archipel des Glénan,FR/region:Bretagne/ile:Belle-Île-en-Mer", 7, None),
        ("Faial, Pico et São Jorge", "4 nuits depuis Horta", _ATL + "acores/Horta",
         "atlantique-guides/acores/Velas,atlantique-guides/acores/Lajes do Pico", 4, None),
        ("Lanzarote et La Graciosa", "5 nuits depuis Puerto Calero", _ATL + "canaries/Puerto Calero",
         "ES/region:Îles Canaries/ile:La Graciosa", 5, None),
        ("Les îles du Cap-Vert", "7 nuits depuis Mindelo", _ATL + "cap-vert/Mindelo",
         "CV/archipel:Îles de Barlavento/ile:Santo Antão,CV/archipel:Îles de Barlavento/ile:São Nicolau", 7, None),
        ("Les rías de Galice", "5 nuits depuis Baiona", _ATL + "galice/Baiona",
         "ES/region:Galice/ile:Îles Cíes,atlantique-guides/galice/Sanxenxo", 5, None),
        ("Le Devon et la Cornouailles", "7 nuits depuis Dartmouth", _ATL + "angleterre/Dartmouth",
         "GB/region:Cornouailles", 7, None)),
    "ocean-indien": (
        ("Les Seychelles", "7 nuits depuis Mahé", _IND + "seychelles/Eden Island / Port Victoria",
         "SC/ile:Praslin,SC/ile:La Digue", 7, None),
        ("Le tour de Maurice", "5 nuits depuis Port-Louis", _IND + "maurice/Port Louis",
         _IND + "maurice/Mahébourg / Blue Bay", 5, None),
        ("Le lagon de Mayotte", "5 nuits depuis Dzaoudzi", _IND + "mayotte/Dzaoudzi",
         _IND + "mayotte/Bouéni", 5, None)),
    "pacifique": (
        ("L’île des Pins", "7 nuits depuis Nouméa", _PAC + "nouvelle-caledonie/Port Moselle",
         "NC/ile:Île des Pins", 7, None),
        ("Les îles Mamanuca", "4 nuits depuis Port Denarau", _PAC + "fidji/Port Denarau",
         "FJ/archipel:Îles Mamanuca", 4, None),
        ("Les Whitsundays", "4 nuits depuis Airlie Beach", _PAC + "australie/Airlie Beach",
         _PAC + "australie/Hamilton Island", 4, None),
        ("Éfaté", "4 nuits depuis Port-Vila", _PAC + "vanuatu/Port Vila",
         _PAC + "vanuatu/Havannah Harbour", 4, None))
}


def toutes_idees():
    """Les idées de tous les bassins, à plat."""
    return [i for idees_ in IDEES.values() for i in idees_]


def _pastilles(nom, choix, defaut):
    return '<div class="v-pastilles" role="group">' + "".join(
        f'<label class="v-pastille"><input type="radio" name="{nom}" value="{v}"{" checked" if v == defaut else ""}><span>{e(l)}</span></label>'
        for v, l in choix) + "</div>"


def _champ(ident, libelle, attributs, aide="", combo=False):
    """`combo` : le script pose sous le champ sa liste de suggestions (picto, nom, île), classée par pertinence."""
    saisie = f'<input class="n-champ__saisie" id="{ident}" {attributs}>'
    return (f'<div class="n-champ"><label class="n-champ__label" for="{ident}">{libelle}</label>'
            + (f'<div class="h-combo">{saisie}</div>' if combo else saisie) + (f'<p class="n-champ__aide t-petit">{aide}</p>' if aide else "") + "</div>")


def formulaire():
    mois = "".join(f'<option value="{n}">{m.capitalize()}</option>' for n, m in enumerate(MOIS, 1))
    return (
        '<form class="v-form i-demande" data-form novalidate>'
        '<div class="i-grille">'
        + _champ("i-depart", "Port de départ", 'name="depart" autocomplete="off" spellcheck="false" placeholder="Ex. Le Marin, Ajaccio, Las Palmas" required', combo=True)
        + _champ("i-retour", 'Port de retour <span class="v-facultatif">le même si vide</span>',
                 'name="retour" autocomplete="off" spellcheck="false" placeholder="Le même que le départ"', combo=True)
        + "</div>"
        '<div class="n-champ"><label class="n-champ__label" for="i-visiter">Ce que vous souhaitez visiter <span class="v-facultatif">facultatif</span></label>'
        '<div class="i-ajout"><div class="h-combo"><input class="n-champ__saisie" id="i-visiter" autocomplete="off" spellcheck="false" '
        'placeholder="Une île, un archipel, un mouillage : les Grenadines, la Corse, les Açores…"></div>'
        '<button class="n-btn n-btn--secondaire" type="button" data-ajouter-visite>Ajouter</button></div>'
        '<ul class="i-visites" data-visites></ul><p class="i-portee" data-portee hidden></p></div>'
        '<fieldset class="v-champ i-champ"><legend>Quand&nbsp;?</legend>'
        + _pastilles("quand", (("dates", "J’ai mes dates"), ("duree", "Pas encore de dates")), "dates")
        + '<div class="i-grille" data-si="dates">'
        + _champ("i-debut", "Embarquement", 'name="debut" type="date"') + _champ("i-fin", "Retour du bateau", 'name="fin" type="date"') + "</div>"
        '<div class="i-grille" data-si="duree" hidden>'
        + _champ("i-nuits", "Nombre de nuits", 'name="nuits" type="number" min="1" max="30" value="7" inputmode="numeric"')
        + f'<div class="n-champ"><label class="n-champ__label" for="i-mois">Période</label><select class="n-champ__saisie" id="i-mois" name="mois">{mois}</select></div>'
        "</div></fieldset>"
        f'<details class="v-plus i-plus"><summary>{icones.svg("sliders-horizontal")}Préciser le bateau et le style '
        '<span class="v-facultatif">sinon : catamaran de 12,80 m loué, style équilibré</span></summary>'
        '<fieldset class="v-champ i-champ"><legend>Le bateau</legend>' + _pastilles("type", BATEAUX, "cata")
        + '<div class="i-grille">'
        + _champ("i-longueur", "Longueur (m)", 'name="longueur" type="number" min="5" max="40" step="0.1" value="12.8" inputmode="decimal"')
        + _champ("i-tirant", "Tirant d’eau (m)", 'name="tirant" type="number" min="0.3" max="5" step="0.05" value="1.3" inputmode="decimal"')
        + "</div>"
        '<label class="k-case"><input type="checkbox" name="echouage"><span>Mon bateau peut s’échouer</span></label>'
        '<p class="t-petit v-aide">Quille longue, biquille, dériveur ou catamaran posé sur le fond : les mouillages qui assèchent à basse '
        'mer restent possibles. Sinon, ils sont écartés des escales de nuit.</p>'
        '<p class="t-petit v-aide">Un bateau à moteur va bien plus vite qu’un voilier : ses étapes s’allongent d’autant (trawler 8&nbsp;nœuds, '
        'vedette 14, moteur rapide 22), dans les heures de navigation de votre niveau.</p>'
        "</fieldset>"
        '<fieldset class="v-champ i-champ"><legend>Embarquement et retour</legend><div class="i-grille">'
        + _champ("i-heure-depart", "À bord le premier jour à", 'name="heureDepart" type="time" value="17:00"')
        + _champ("i-heure-retour", "Bateau rendu le dernier jour à", 'name="heureRetour" type="time" value="10:00"')
        + '</div><p class="t-petit v-aide">En location, l’équipage embarque vers 17&nbsp;h : première nuit à bord au port, départ le lendemain '
        'en fin de matinée, après la mise en main. Avant 15&nbsp;h, on appareille le jour même.</p></fieldset>'
        '<fieldset class="v-champ i-champ"><legend>Le style de croisière</legend>' + _pastilles("style", STYLES, "equilibre")
        + '<p class="t-petit v-aide">Découverte & farniente : criques abritées, baignade, 8 à 18 milles par jour. Escales & terroir : ports, '
        'villages et marchés, 15 à 28 milles. Cap & traversées : on enchaîne les îles, 25 à 50 milles. Équilibré : un peu des trois, '
        '15 à 25 milles.</p>'
        '<label class="k-case"><input type="checkbox" name="exclureDifficiles"><span>J’exclus les mouillages difficiles d’accès</span></label>'
        '<p class="t-petit v-aide">Approche délicate (récifs, passe étroite), mouillage souvent rouleur ou débarquement difficile.</p>'
        '<label class="k-case"><input type="checkbox" name="nuit" value="utile"><span>Navigation de nuit autorisée</span></label>'
        '<p class="t-petit v-aide">Une étape de nuit quand elle fait gagner une journée, avec une arrivée de jour, et les traversées de '
        'plusieurs jours vers les destinations lointaines. En location, le contrat du loueur doit l’autoriser.</p></fieldset>'
        "</details>"
        '<p class="k-erreur n-alerte n-alerte--danger" data-erreur hidden role="alert"></p>'
        f'<div class="v-actions"><button class="n-btn n-btn--primaire n-btn--large" type="submit">{icones.svg("route")}Créer mon itinéraire</button></div>'
        "</form>")


def _photos():
    """(photos libres validées par identifiant, dimensions) : de quoi poser une image et son crédit."""
    return {p["id"]: p for liste in fiche_auto.photos_validees().values() for p in liste}, page_lieu.index_photos()


def idees():
    """Idées de croisière, un volet par bassin (D116 ; les Antilles ouvertes) : une carte remplit le formulaire et lance le
    calcul ; le crédit de sa photo est écrit dessous."""
    photos, dims = _photos()
    volets = []
    for b in donnees.bassin.tous():
        if IDEES.get(b["cle"]):
            volets.append(f'<details class="i-bassin" name="idees"{" open" if b["cle"] == donnees.bassin.DEFAUT else ""}>'
                          f'<summary>{e(b["nom"][donnees.LANGUE])}</summary>{_cartes(IDEES[b["cle"]], photos, dims)}</details>')
    return "".join(volets)


def _cartes(liste, photos, dims):
    cartes = []
    for titre, sous_titre, depart, visiter, nuits, ident in liste:
        photo = photos.get(ident) if ident in dims else None
        image = (f'<img src="/assets/photos/{ident}-480.webp" width="{dims[ident]["largeur"]}" height="{dims[ident]["hauteur"]}" alt="" loading="lazy" decoding="async">'
                 if photo else "")
        cartes.append(
            f'<li class="i-idee"><button class="i-idee__carte{"" if image else " i-idee__carte--sans"}" type="button" data-idee data-depart="{e(depart)}" data-visiter="{e(visiter)}" data-nuits="{nuits}">'
            f'{image}<span class="i-idee__texte"><strong>{e(titre)}</strong><span>{e(sous_titre)}</span></span></button>'
            + (f'<p class="i-idee__credit">{page_lieu.credit(photo)}</p>' if photo else "") + "</li>")
    return '<ul class="i-idees">' + "".join(cartes) + "</ul>"


def presentation():
    points = (("route", "Un programme jour par jour", "Chaque journée heure par heure, l’escale du soir en photos et ce qu’on y fait."),
              ("stamp", "Les formalités au bon endroit", "La clearance à chaque changement de pays, au bureau et aux heures où elle se fait."),
              ("shopping-basket", "L’avitaillement prévu", "Le plein du départ, les commerces, l’eau et le carburant en route, les nuits où il n’y a rien."),
              ("sliders-horizontal", "À votre main", "Changez une escale, réglez vos vitesses, comparez trois programmes, emportez les étapes en GPX."))
    return ('<div class="i-presentation" data-presentation><ul class="i-points">'
            + "".join(f'<li>{icones.svg(i)}<div><h3 class="i-points__titre">{e(t)}</h3><p>{e(p)}</p></div></li>' for i, t, p in points) + "</ul></div>")


def une():
    """La photo de une : une photo libre du site, créditée ; chaîne vide tant qu'aucune n'est préparée."""
    photos, dims = _photos()
    photo = next((photos[i] for i in UNES if i in photos and i in dims), None)
    if not photo:
        return ""
    image = page_lieu.image(dict(photo, alt=""), dims[photo["id"]], False, "(min-width: 1184px) 1120px, 100vw", prioritaire=True)
    return f'<figure class="i-une__vue">{image}<figcaption class="l-photo__credit">{page_lieu.credit(photo)}</figcaption></figure>'


def bienvenue():
    """Fenêtre « Bienvenue à bord » (D097) : l'inscription se termine sur la page itinéraire. Elle est dans la page, donc traduite
    avec elle ; itineraire-page.js l'ouvre au retour du fournisseur quand le membre n'a pas encore de profil."""
    return ('<dialog class="k-dialogue" data-bienvenue aria-labelledby="bienvenue-titre"><form class="k-form" novalidate>'
            '<h2 class="t-h2" id="bienvenue-titre">Bienvenue à bord</h2><p>Dernière étape&nbsp;: choisissez le nom qui signera vos avis.</p>'
            f'{page_compte.champs_inscription("bienvenue-pseudo")}'
            '<div class="k-actions"><button class="n-btn n-btn--primaire n-btn--large" type="submit">Composer mon itinéraire</button>'
            '<button class="n-btn n-btn--discret" type="button" data-annuler>Annuler</button></div>'
            '<p class="t-petit k-legal">Annuler efface la connexion qui vient d’être créée : rien n’est gardé.</p></form></dialog>')


def contenu(config):
    # Le compte à l'entrée (fondateur, 12/12/2026) : sans session, ce bloc tient la place du formulaire ; le reste de la page se lit.
    acces = ('<div class="i-acces" data-etat="connexion" hidden><h2 class="t-h2">Créez votre compte gratuit pour composer votre croisière</h2>'
             '<p>Sans mot de passe&nbsp;: choisissez votre compte habituel, vous revenez ici aussitôt. Déjà membre&nbsp;? Les mêmes boutons vous connectent.</p>'
             '<ul class="k-fournisseurs" role="list" data-fournisseurs-liste></ul></div>')  # remplie par le script : aucune page ne nomme un tiers (D036)
    demo = ('<p class="n-alerte" data-demo hidden>Site de test&nbsp;: la connexion n’est pas encore activée, le calcul est ouvert à tous.</p>')
    attente = f'<p class="i-attente" data-etat="attente" hidden>{icones.svg("loader")} Calcul du programme…</p>'
    symboles = ('<svg class="s-symboles" aria-hidden="true" focusable="false">'
                + "".join(f'<symbol id="i-{n}" viewBox="0 0 24 24">{icones.chemins(n)}</symbol>' for n in SYMBOLES) + "</svg>")
    avertissement = (f'<p class="t-petit i-avertissement">{icones.svg("triangle-alert")}<span>Un programme n’est pas une route de navigation. Durées, heures, '
                     'formalités et services sont indicatifs ; les étapes sont des repères, pas des points d’approche. Consultez toujours les cartes et '
                     'les bulletins officiels, et vérifiez les formalités auprès des autorités.</span></p>')
    vue = une()
    return (f'<link rel="stylesheet" href="/assets/compte.css?v={page_compte.VERSION}"><link rel="stylesheet" href="/assets/avis.css">'
            f'<link rel="stylesheet" href="/assets/itineraire.css?v={page_compte.VERSION}">'
            f'<div class="s-contenu i-page" data-supabase-url="{e(config["url"])}" data-supabase-cle="{e(config["cle"])}" '
            f'data-cgu-version="{page_compte.CGU_VERSION}" data-modeles="/assets/modeles-bateaux.json?v={page_compte.VERSION}" '
            f'data-donnees="/assets/itineraire.json?v={page_compte.VERSION}" data-fiches="/assets/itineraire-fiches.json?v={page_compte.VERSION}" data-cotes="/assets/itineraire-cotes.json?v={page_compte.VERSION}" '
            'data-fond="/assets/carte/antilles.pmtiles" data-polices="/assets/carte/polices/" '
            # Cinéma 3D (D086) : relief de toute la zone, moteur 3D et points au large, chargés au clic sur « Dérouler le voyage »
            f'data-relief="/assets/carte/" data-relief-bassins="{" ".join(bassins_relief())}" '
            f'data-cine3d="/assets/cine3d.js?v={page_compte.VERSION}" '
            f'data-large="/assets/itineraire-large.json?v={page_compte.VERSION}">'
            # La une : la photo, puis la feuille qui mord dessus (titre et formulaire), et les idées de croisière à côté.
            f'<section class="i-une{"" if vue else " i-une--sans"}" data-une>{vue}<div class="i-une__corps">'
            '<div class="i-feuille"><p class="i-surtitre">Itinéraire de croisière</p>'
            '<h1 class="t-h1">Composez votre croisière</h1>'
            '<p class="t-lead">Dites d’où vous partez et ce que vous rêvez de voir&nbsp;: Portolea compose le programme jour par jour, '
            'à la mesure de votre bateau et de votre équipage.</p>'
            f'{demo}<div class="i-saisie" data-saisie>{acces}{formulaire()}</div></div>'
            f'<div class="i-une__cote"><h2 class="t-h3">Idées de croisière</h2>{idees()}{presentation()}</div></div></section>'
            '<div class="i-rappel" data-rappel hidden><p data-rappel-texte></p><div class="i-rappel__reglages" data-rappel-reglages></div>'
            '<button class="n-btn n-btn--secondaire" type="button" data-modifier>Modifier ma demande</button></div>'
            f'{attente}{bienvenue()}<noscript><p class="n-alerte">Le calcul de l’itinéraire a besoin de JavaScript.</p></noscript>'
            '<p class="s-masque" role="status" data-annonce></p>'
            # Légende des repères de carte (D112) : les sept, traduits avec la page ; le script la copie sous la carte du tracé
            # et n'y laisse que les repères des escales du programme.
            f'<div class="i-legende" data-legende hidden>{reperes.legende(reperes.CLES)}</div>'
            '<section class="i-resultat" data-resultat hidden></section>'
            f'{avertissement}{symboles}</div>')


def donnees_page(d, a_construire=None, rangs=None):
    """(assets/itineraire.json, assets/itineraire-fiches.json) : les données du moteur, avec les fournisseurs de connexion que
    le script propose à la demande, et le contenu des étapes. `a_construire`, `rangs` : les fiches et le classement du build."""
    import itineraire_donnees
    config = page_compte.configuration()
    moteur, fiches = itineraire_donnees.construire(d, a_construire, rangs)
    return dict(moteur, fournisseurs=[[nom, libelle, logo, nom in config["fournisseurs"]]
                                      for nom, (libelle, logo) in page_compte.FOURNISSEURS.items()]), fiches


def construire():
    config = page_compte.configuration()
    return [{"nom": "itineraire", "chemin": CHEMIN.strip("/") + "/index.html", "url": f"{SITE_URL}{CHEMIN}",
             # D116 : la page couvre tous les bassins ; le port de départ choisit le sien
             "titre": "Itinéraire de croisière, jour par jour | Portolea",
             "description": "Votre croisière jour par jour, partout dans le monde : escales selon votre bateau, le vent de la saison, "
                            "les heures de jour, les formalités et l’avitaillement.",
             "json_ld": json_ld(noeuds_site()), "contenu": typo(contenu(config)), "contenu_apercu": None, "symboles": "",
             "scripts": ["site.js", "carte.js", "maree.js", "itineraire.js", "itineraire-page.js", "itineraire-envoi.js"], "index": False}]
