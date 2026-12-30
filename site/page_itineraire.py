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
            "download", "play", "pause", "pencil", "chevron-right", "chevron-down", "map-pin", "map", "flag", "gauge", "check", "circle-alert",
            "shopping-basket", "droplets", "fuel", "camera", "wind", "waves", "turtle", "tree-palm", "footprints", "fish", "binoculars",
            "landmark", "star", "calendar-days", "music", "party-popper", "church", "coins", "shield", "radio", "compass", "navigation",
            "list-checks", "external-link", "x", "image", "send", "copy", "link", "ship-wheel", "shopping-cart", "octagon-alert", "file-down",
            "phone", "sliders-horizontal")
# Quatre styles de croisière (fondateur, 27/11/2026, D071) : chacun fixe le rythme et le choix des escales ; ils remplacent
# l'expérience, l'équipage et le rythme (le moteur compte un équipage expérimenté).
STYLES = (("farniente", "Découverte & farniente"), ("terroir", "Escales & terroir"), ("cap", "Cap & traversées"), ("equilibre", "Équilibré"))
# Parcours en six étapes (fondateur, 29/12/2026, D147) : le départ, les dates, la destination, puis le bateau, le skipper et le
# style, gardés sur l'appareil pour les croisières suivantes. Une seule étape ouverte, un picto par choix. Le formulaire ne
# demande pas si le bateau est loué (fondateur, 27/11 et 29/12/2026) et le skipper n'a que deux réponses.
COQUES = (("cata", "Catamaran"), ("mono", "Monocoque"), ("moteur", "Bateau à moteur"))
ALLURES = (("lent", "Trawler, 8 nœuds"), ("semi", "Vedette, 14 nœuds"), ("rapide", "Rapide, 22 nœuds"))  # vitesses du moteur (itineraire.js, REGLES.moteur)
# Taille en pieds et longueur retenue en mètres ; le tirant d'eau s'estime d'après la coque et la taille (itineraire-page.js, TIRANTS).
TAILLES = (("28", "moins de 32 pieds · 9 m"), ("34", "32 à 37 pieds · 10,5 m"), ("40", "38 à 41 pieds · 12 m"),
           ("44", "42 à 45 pieds · 13 m"), ("48", "46 à 50 pieds · 14,5 m"), ("54", "plus de 50 pieds · 16 m"))
BARRES = (("pro", "ship-wheel", "Un professionnel", "Longues étapes, nuit en mer possible"),
          ("cotier", "users", "Moi ou un équipier", "Étapes de jour, arrivée avant la nuit"))
ENVIES = {"farniente": ("tree-palm", "Criques abritées et baignade, 8 à 18 milles par jour"),
          "terroir": ("utensils", "Ports, villages et marchés, 15 à 28 milles par jour"),
          "cap": ("navigation", "On enchaîne les îles, 25 à 50 milles par jour"),
          "equilibre": ("compass", "Un peu des trois, 15 à 25 milles par jour")}
# Les trois coques vues de face, au trait des pictos du site : deux flotteurs, une quille, pas de mât.
_COQUES = {
    "cata": '<path d="M12 2.5V11"/><path d="M12 3.5l4.5 6.5H12"/><path d="M8.5 13.5V11h7v2.5"/><path d="M3 13.5h18"/>'
            '<path d="M3 13.5v4a2 2 0 0 0 4 0v-4"/><path d="M17 13.5v4a2 2 0 0 0 4 0v-4"/>',
    "mono": '<path d="M12 2.5V11"/><path d="M12 3.5l4.5 6.5H12"/><path d="M9.5 13.5V11h5v2.5"/><path d="M6 13.5h12"/>'
            '<path d="M6 13.5c0 3 2.3 4.5 6 4.5s6-1.5 6-4.5"/><path d="M12 18v3.5"/><path d="M10.5 21.5h3"/>',
    "moteur": '<path d="M10 7.5v-2h4v2"/><path d="M8 13.5v-6h8v6"/><path d="M8 10.5h8"/><path d="M4 13.5h16"/>'
              '<path d="M4 13.5c.6 3.4 3.2 5 8 5s7.4-1.6 8-5"/>',
}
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
         "mediterranee-guides/corse/Cala Giunco (Îles Lavezzi),mediterranee-guides/corse/Baie de Rondinara", 7,
         "france-corse-cala-giunco-iles-lavezzi-2"),
        ("Majorque et Cabrera", "7 nuits depuis Palma", _MED + "baleares/Palma",
         "ES/region:Îles Baléares/ile:Cabrera,mediterranee-guides/baleares/Port de Sóller", 7, "espagne-cabrera-mouillage-2"),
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
         "FR/region:Bretagne/archipel:Archipel des Glénan,FR/region:Bretagne/ile:Belle-Île-en-Mer", 7, "france-belle-ile-en-mer-sauzon-1"),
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
         "SC/ile:Praslin,SC/ile:La Digue", 7, "seychelles-praslin-anse-lazio-1"),
        ("Le tour de Maurice", "5 nuits depuis Port-Louis", _IND + "maurice/Port Louis",
         _IND + "maurice/Mahébourg / Blue Bay", 5, None),
        ("Le lagon de Mayotte", "5 nuits depuis Dzaoudzi", _IND + "mayotte/Dzaoudzi",
         _IND + "mayotte/Bouéni", 5, None)),
    "pacifique": (
        ("L’île des Pins", "7 nuits depuis Nouméa", _PAC + "nouvelle-caledonie/Port Moselle",
         "NC/ile:Île des Pins", 7, "nouvelle-caledonie-ile-des-pins-baie-de-kuto-3"),
        ("Les îles Mamanuca", "4 nuits depuis Port Denarau", _PAC + "fidji/Port Denarau",
         "FJ/archipel:Îles Mamanuca", 4, None),
        ("Les Whitsundays", "4 nuits depuis Airlie Beach", _PAC + "australie/Airlie Beach",
         _PAC + "australie/Hamilton Island", 4, None),
        ("Éfaté", "4 nuits depuis Port-Vila", _PAC + "vanuatu/Port Vila",
         _PAC + "vanuatu/Havannah Harbour", 4, None))
}


# Les idées montrées d'abord, choisies à la main : le monde entier d'un coup d'œil, une par bassin au moins (fondateur,
# 29/12/2026 : « les suggestions n'affichent que des itinéraires aux Antilles »). Les autres se déplient par bassin.
EN_VUE = ("Les Grenadines", "Le sud de la Corse", "La Bretagne sud", "Les Seychelles", "L’île des Pins", "Majorque et Cabrera")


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


def _choix(nom, choix, defaut, colonnes):
    """Des choix à toucher : un picto, un nom court et, dessous, ce que le choix change. `choix` : (valeur, dessin, nom, précision).
    Le nom suit le dessin sans balise et la précision tient dans <small> : deux blocs de traduction simples (docs/I18N.md)."""
    return f'<div class="i-choix i-choix--{colonnes}" role="group">' + "".join(
        f'<label class="i-choix__carte"><input type="radio" name="{nom}" value="{v}"{" checked" if v == defaut else ""}>{dessin}{e(l)}'
        + (f'<small class="i-choix__plus">{e(p)}</small>' if p else "") + "</label>" for v, dessin, l, p in choix) + "</div>"


def _coque(v):
    return ('<svg class="lucide" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" '
            f'stroke-linejoin="round" aria-hidden="true">{_COQUES[v]}</svg>')


def _etape(nom, picto, titre, corps, ouverte=False):
    """Une étape du parcours : son en-tête (picto, question, puis la réponse et le crayon une fois l'étape passée) et son corps,
    que le script ouvre à son tour. Sans script, la première seule est ouverte."""
    return (f'<div class="i-jalon{" i-jalon--ouvert" if ouverte else ""}" data-etape="{nom}" role="group" aria-labelledby="i-etape-{nom}-t">'
            f'<div class="i-jalon__tete" data-etape-tete><span class="i-jalon__picto">{icones.svg(picto)}</span>'
            f'<div class="i-jalon__texte"><p class="i-jalon__titre" id="i-etape-{nom}-t">{titre}</p><p class="i-jalon__resume" data-etape-resume></p></div>'
            f'<button class="i-jalon__geste" type="button" data-etape-ouvrir aria-label="Modifier" aria-controls="i-etape-{nom}" '
            f'aria-expanded="false" hidden>{icones.svg("pencil")}</button></div>'
            f'<div class="i-jalon__corps" id="i-etape-{nom}" data-etape-corps{"" if ouverte else " hidden"}>{corps}</div></div>')


def formulaire():
    mois = "".join(f'<option value="{n}">{m.capitalize()}</option>' for n, m in enumerate(MOIS, 1))
    # Le message d'erreur et le bouton suivent l'étape ouverte (le script les y déplace) : « Continuer » tant qu'une étape
    # attend, « Créer mon itinéraire » ensuite.
    pied = ('<div class="i-jalons__pied" data-pied><p class="k-erreur n-alerte n-alerte--danger" data-erreur hidden role="alert"></p>'
            '<div class="v-actions"><button class="n-btn n-btn--primaire" type="button" data-etape-suite>Continuer</button>'
            f'<button class="n-btn n-btn--primaire n-btn--large" type="submit" data-creer hidden>{icones.svg("route")}Créer mon itinéraire</button></div></div>')
    depart = (
        _champ("i-depart", "Port de départ", 'name="depart" autocomplete="off" spellcheck="false" placeholder="Ex. Le Marin, Ajaccio, Las Palmas" required', combo=True)
        + '<details class="v-plus i-plus" data-retour><summary>Retour dans un autre port</summary>'
        + _champ("i-retour", 'Port de retour <span class="v-facultatif">le même si vide</span>',
                 'name="retour" autocomplete="off" spellcheck="false" placeholder="Le même que le départ"', combo=True)
        + "</details>")
    quand = (
        _pastilles("quand", (("dates", "J’ai mes dates"), ("duree", "Pas encore de dates")), "dates")
        + '<div class="i-grille" data-si="dates">'
        + _champ("i-debut", "Embarquement", 'name="debut" type="date"') + _champ("i-fin", "Retour du bateau", 'name="fin" type="date"') + "</div>"
        '<div class="i-grille" data-si="duree" hidden>'
        + _champ("i-nuits", "Nombre de nuits", 'name="nuits" type="number" min="1" max="30" value="7" inputmode="numeric"')
        + f'<div class="n-champ"><label class="n-champ__label" for="i-mois">Période</label><select class="n-champ__saisie" id="i-mois" name="mois">{mois}</select></div>'
        "</div>"
        '<details class="v-plus i-plus"><summary>Préciser les heures</summary><div class="i-grille">'
        + _champ("i-heure-depart", "À bord le premier jour à", 'name="heureDepart" type="time" value="17:00"')
        + _champ("i-heure-retour", "Bateau rendu le dernier jour à", 'name="heureRetour" type="time" value="10:00"')
        + '</div><p class="t-petit v-aide">En location, l’équipage embarque vers 17&nbsp;h : première nuit à bord au port, départ le lendemain '
        'en fin de matinée, après la mise en main. Avant 15&nbsp;h, on appareille le jour même.</p></details>')
    ou = (
        '<p class="t-petit v-aide">Touchez une île à portée ou cherchez un nom. Sans choix, Portolea compose le tour depuis votre port.</p>'
        '<p class="i-portee" data-portee hidden></p>'
        '<div class="n-champ"><label class="n-champ__label" for="i-visiter">Ce que vous souhaitez visiter <span class="v-facultatif">facultatif</span></label>'
        '<div class="i-ajout"><div class="h-combo"><input class="n-champ__saisie" id="i-visiter" autocomplete="off" spellcheck="false" '
        'placeholder="Une île, un archipel, un mouillage : les Grenadines, la Corse, les Açores…"></div>'
        '<button class="n-btn n-btn--secondaire" type="button" data-ajouter-visite>Ajouter</button></div>'
        '<ul class="i-visites" data-visites></ul></div>')
    # Le bateau : la coque en trois pictos (l'allure en plus au moteur), la longueur, et le tirant d'eau que le script estime
    # d'après les deux et que l'équipage corrige. `type` est ce que lit le moteur (cata, mono, moteur_lent…).
    bateau = (
        '<input type="hidden" name="type" value="cata">' + _choix("coque", [(v, _coque(v), l, "") for v, l in COQUES], "cata", 3)
        + '<div class="n-champ" data-si-moteur hidden><p class="n-champ__label">Vitesse de croisière</p>' + _pastilles("allure", ALLURES, "semi") + "</div>"
        '<div class="i-grille"><div class="n-champ"><label class="n-champ__label" for="i-taille">Longueur</label>'
        '<select class="n-champ__saisie" id="i-taille" name="taille">'
        + "".join(f'<option value="{v}"{" selected" if v == "44" else ""}>{e(l)}</option>' for v, l in TAILLES) + "</select></div>"
        + _champ("i-tirant", "Tirant d’eau (m)", 'name="tirant" type="number" min="0.3" max="5" step="0.05" value="1.3" inputmode="decimal"',
                 aide="Estimé d’après le type et la longueur. Corrigez-le si vous connaissez le vôtre.")
        + "</div>"
        '<label class="k-case"><input type="checkbox" name="echouage"><span>Mon bateau peut s’échouer</span></label>'
        '<p class="t-petit v-aide">Biquille, dériveur ou catamaran posé sur le fond : les mouillages qui assèchent à basse mer restent possibles.</p>')
    barre = _choix("barre", [(v, icones.svg(p), l, plus) for v, p, l, plus in BARRES], "cotier", 2)
    style = (
        _choix("style", [(v, icones.svg(ENVIES[v][0]), l, ENVIES[v][1]) for v, l in STYLES], "equilibre", 4)
        + '<label class="k-case"><input type="checkbox" name="exclureDifficiles"><span>J’exclus les mouillages difficiles d’accès</span></label>'
        '<p class="t-petit v-aide">Approche délicate (récifs, passe étroite), mouillage souvent rouleur ou débarquement difficile.</p>')
    return (
        '<form class="v-form i-demande" data-form novalidate><div class="i-jalons" data-etapes>'
        + _etape("depart", "map-pin", "D’où partez-vous&nbsp;?", depart + pied, ouverte=True)
        + _etape("quand", "calendar-days", "Quand&nbsp;?", quand)
        + _etape("ou", "map", "Où voulez-vous aller&nbsp;?", ou)
        + _etape("bateau", "sailboat", "Quel bateau&nbsp;?", bateau)
        + _etape("barre", "ship-wheel", "Qui est le skipper&nbsp;?", barre)
        + _etape("style", "sun", "Quel style de croisière&nbsp;?", style)
        + "</div></form>")


def _photos():
    """(photos libres validées par identifiant, dimensions) : de quoi poser une image et son crédit."""
    return {p["id"]: p for liste in fiche_auto.photos_validees().values() for p in liste}, page_lieu.index_photos()


def idees():
    """Idées de croisière : d'abord celles de EN_VUE, puis les autres, un volet replié par bassin (D116). Une carte remplit le
    formulaire et lance le calcul ; le crédit de sa photo est écrit dessous."""
    photos, dims = _photos()
    par_titre = {i[0]: i for i in toutes_idees()}
    volets = []
    for b in donnees.bassin.tous():
        autres = [i for i in IDEES.get(b["cle"], ()) if i[0] not in EN_VUE]
        if autres:
            volets.append(f'<details class="i-bassin" name="idees"><summary>{e(b["nom"][donnees.LANGUE])}</summary>{_cartes(autres, photos, dims)}</details>')
    return _cartes([par_titre[t] for t in EN_VUE], photos, dims) + "".join(volets)


def _cartes(liste, photos, dims):
    cartes = []
    for titre, sous_titre, depart, visiter, nuits, ident in liste:
        photo = photos.get(ident) if ident in dims else None
        # Une vue très allongée (plus de deux fois plus large que haute) serait floue une fois recadrée : sa grande version.
        taille = 960 if photo and dims[ident]["largeur"] > 2 * dims[ident]["hauteur"] else 480
        image = (f'<img src="/assets/photos/{ident}-{taille}.webp" width="{dims[ident]["largeur"]}" height="{dims[ident]["hauteur"]}" alt="" loading="lazy" decoding="async">'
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
              ("sliders-horizontal", "À votre main", "Changez une escale, réglez vos vitesses, comparez les variantes, emportez les étapes en GPX."))
    return ('<div class="i-presentation" data-presentation><ul class="i-points">'
            + "".join(f'<li>{icones.svg(i)}<div><h3 class="i-points__titre">{e(t)}</h3><p>{e(p)}</p></div></li>' for i, t, p in points) + "</ul></div>")


VIDE = "data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7"  # un point transparent


def une():
    """La photo de une : une photo libre du site, créditée ; chaîne vide tant qu'aucune n'est préparée. À l'ordinateur, les
    idées de croisière tiennent sa place à côté du formulaire : elle n'y est ni montrée ni téléchargée (le point transparent)."""
    photos, dims = _photos()
    photo = next((photos[i] for i in UNES if i in photos and i in dims), None)
    if not photo:
        return ""
    image = page_lieu.image(dict(photo, alt=""), dims[photo["id"]], False, "100vw", prioritaire=True)
    return (f'<figure class="i-une__vue"><picture><source media="(min-width: 1000px)" srcset="{VIDE}">{image}</picture>'
            f'<figcaption class="l-photo__credit">{page_lieu.credit(photo)}</figcaption></figure>')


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
    # Le compte après les six questions (fondateur, 29/12/2026 ; à l'entrée depuis le 12/12, il arrêtait les visiteurs avant la
    # première question) : à l'envoi, ce bloc prend la place du formulaire, la demande dite au-dessus de ses boutons.
    acces = ('<div class="i-acces" data-etat="connexion" hidden><h2 class="t-h2" tabindex="-1">Créez votre compte gratuit pour voir votre itinéraire</h2>'
             '<p class="i-acces__demande" data-acces-demande></p>'
             '<p class="k-erreur n-alerte n-alerte--danger" data-acces-erreur hidden role="alert"></p>'
             '<p>Sans mot de passe&nbsp;: choisissez votre compte habituel, vous revenez ici aussitôt. Déjà membre&nbsp;? Les mêmes boutons vous connectent.</p>'
             '<ul class="k-fournisseurs" role="list" data-fournisseurs-liste></ul>'  # remplie par le script : aucune page ne nomme un tiers (D036)
             '<button class="n-btn n-btn--discret" type="button" data-acces-retour>Modifier ma demande</button></div>')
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
            # La une (fondateur, 29/12/2026 : la photo repoussait le formulaire sous le premier écran) : le titre et la première
            # question en haut. À l'ordinateur, les idées de croisière à côté du formulaire (un clic sur l'une donne un programme ;
            # sous la page, personne ne les voyait ; six du monde entier en vue, les autres par bassin), ce qu'on obtient dessous
            # sur toute la largeur. Téléphone : la photo en bandeau, la feuille qui mord dessus, les idées, puis la présentation.
            f'<section class="i-une{"" if vue else " i-une--sans"}" data-une>{vue}'
            '<div class="i-feuille"><p class="i-surtitre">Itinéraire de croisière</p>'
            '<h1 class="t-h1">Composez votre croisière</h1>'
            '<p class="t-lead">Dites d’où vous partez et ce que vous rêvez de voir&nbsp;: Portolea compose le programme jour par jour, '
            'à la mesure de votre bateau et de votre équipage.</p>'
            f'{demo}<div class="i-saisie" data-saisie>{acces}{attente}{formulaire()}</div></div>'
            f'<div class="i-une__idees"><h2 class="t-h3">Idées de croisière</h2>{idees()}</div>{presentation()}</section>'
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
