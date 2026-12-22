"""Textes des fiches annuaires (D-liens entrants, 22/12/2026). Construit data/campagne/annuaires.csv : annuaires retenus (textes rédigés à la main, un par annuaire, dans sa langue)
+ annuaires écartés (depuis les inventaires des agents). Usage : python3 etl/annuaires_textes.py puis python3 etl/annuaires.py --page"""
import csv
import json
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "etl"))
from annuaires import COLONNES, CSV  # noqa: E402

SCRATCH = RACINE / "data/campagne/annuaires-inventaire"  # inventaires des agents du 22/12
DATE = "2026-12-22"
V = "data/campagne/visuels-annuaires/"
INVENT = []
for n in (1, 2, 3, 4):
    INVENT += json.loads((SCRATCH / f"inventaire-{n}.json").read_text(encoding="utf-8"))


def inv(prefixe):
    xs = [x for x in INVENT if x["annuaire"].startswith(prefixe)]
    assert len(xs) == 1, (prefixe, len(xs))
    return xs[0]


def j(v):
    return " ; ".join(v) if isinstance(v, list) else str(v or "")


def ligne(prefixe, annuaire, **k):
    x = inv(prefixe)
    r = {"annuaire": annuaire, "url_soumission": x["url_soumission"], "langue": x["langue"], "regle": x["regle"],
         "page_regle": x["page_regle"], "compte_requis": x["compte_requis"], "champs": j(x.get("champs")),
         "texte_titre": "", "texte_court": "", "texte_long": "", "tags": "", "visuel_requis": "", "statut": "à valider",
         "prochaine_action": "", "lien_obtenu": "", "date": DATE}
    r.update(k)
    return r


L = []

# ───────────────────────── EN : annuaires de logiciels / apps ─────────────────────────
L.append(ligne("AlternativeTo", "AlternativeTo", langue="en",
    url_soumission="https://alternativeto.net/ (connecté : menu du compte → « Suggest new application »)",
    compte_requis="oui : compte AlternativeTo « portolea » (existe, 17/12), e-mail vérifié",
    champs="nom ; site officiel (champ dédié, pas de lien dans la description) ; description EN ; plateformes : Online/Web, PWA ; licence : Free ; tags ; icône ≥ 280×280 PNG/SVG ; captures ; puis « Suggest Alternatives »",
    texte_titre="Portolea",
    texte_court="Free worldwide guide to anchorages, harbours and marinas, written with the crews who sail there.",
    texte_long="Free worldwide guide to harbours, marinas and anchorages, built by a sailor with twenty years at sea and completed by the crews who use it. "
               "Each stopover page gives the shelter by wind direction, the seabed and holding, services ashore, customs clearance and marine park rules, "
               "with a marine forecast refreshed every six hours. An itinerary planner lays out a cruise day by day for your boat and crew. "
               "Reading needs no account; members rate anchorages and correct the pages. English, French, German, Spanish and Polish. Funded by ads.",
    tags="sailing, boating, cruising, anchorages, marina-guide, nautical-guide, marine-weather",
    visuel_requis=f"icône : {V}logo-512.png (fond blanc) ou {V}logo.svg ; captures : {V}capture-accueil-en-1270x760.png, {V}capture-fiche-en-1270x760.png",
    prochaine_action="déclarer « alternative to » Navionics Boating (fiche existante) ; proposer Navily, Noforeignland et savvy navvy comme nouvelles apps ; file gratuite : plusieurs semaines à mois"))

L.append(ligne("SaaSHub", "SaaSHub", langue="en",
    compte_requis="oui : compte SaaSHub à créer par le fondateur (la règle du site demande que l'humain soumette lui-même, pas un agent IA)",
    champs="Website URL ; catégories (plusieurs) ; concurrents (obligatoires en pratique) ; description ; vérification par e-mail @portolea.com (priorité)",
    texte_titre="Portolea",
    texte_court="Free nautical guide to anchorages, harbours and marinas across the world's cruising grounds.",
    texte_long="Portolea is a free nautical guide to anchorages, harbours and marinas across the world's cruising grounds. Every stopover shows the shelter by wind sector, "
               "the seabed and holding, services ashore, clearance formalities and marine park rules, plus a six-hourly marine forecast. A route builder turns a list of stopovers "
               "into a day-by-day cruise. Pages are written with the crews who sail there, and anyone can suggest a correction. Five languages, no account needed to read.",
    tags="catégories : Boating, Navigation, Travel Planning, Maps ; concurrents : Navily, Noforeignland, savvy navvy, Navionics Boating",
    visuel_requis=f"logo : {V}logo-512.png",
    prochaine_action="le fondateur soumet lui-même (règle anti-agent), je prépare l'écran ; vérifier ensuite le domaine par e-mail"))

L.append(ligne("Product Hunt", "Product Hunt", langue="en",
    compte_requis="oui : compte Product Hunt PERSONNEL au vrai nom du fondateur, e-mail vérifié (pas de compte de marque)",
    champs="Name 40 car. ; Tagline 60 car. ; Description 500 car. ; logo 240×240 ; galerie ≥ 1 image 1270×760 ; 3 launch tags ; pricing Free ; premier commentaire du maker ; date de lancement (demain à +30 j)",
    texte_titre="Portolea",
    texte_court="Free cruising guide: anchorages, harbours, marinas worldwide",
    texte_long="Portolea tells you, before you drop anchor, what the place is like: shelter by wind direction, seabed and holding, mooring buoys, where to clear customs, "
               "marine park rules and what you find ashore. Marine weather is refreshed every six hours. The itinerary builder plans a cruise day by day for your boat and crew. "
               "Pages are written with the crews who sail there, and every reader can correct them. Free, no account needed to read, in English, French, German, Spanish and Polish."
               "\n\nPremier commentaire du maker (à poster par le fondateur sous son nom) : "
               "Hi Product Hunt, I'm Benoit. I've been sailing for twenty years, mostly on chartered boats with family and friends, and I kept arriving at anchorages knowing too little: "
               "would the swell come in tonight, is the bottom sand or weed, where do I clear in, is this bay a marine park? Portolea is the guide I wanted: one page per stopover, "
               "the facts first, written with the crews who sail there. It is free to read, in five languages, and it lives on corrections from sailors. "
               "Tell me what is wrong or missing on a page you know, that is the most useful feedback I can get.",
    tags="launch tags : Travel, Maps, Outdoors",
    visuel_requis=f"logo 240×240 : {V}logo-240.png ; galerie 1270×760 : {V}capture-accueil-en-1270x760.png + {V}capture-fiche-en-1270x760.png",
    prochaine_action="choisir la date (mise en ligne 00h01 heure du Pacifique) ; jamais demander d'upvotes ; le fondateur se connecte, je remplis"))

L.append(ligne("Uneed", "Uneed", langue="en",
    compte_requis="oui : compte Uneed, créé après la prévisualisation (le fondateur se connecte)",
    champs="nom ; URL ; description d'une ligne ; open source : non ; tier : free (date imposée ≥ 50 jours) ; images non précisées",
    texte_titre="Portolea",
    texte_court="A free guide to the world's anchorages, harbours and marinas: shelter by wind, seabed, services, clearance, marine parks and weather, in five languages.",
    texte_long="",
    tags="categories : Travel, Maps",
    visuel_requis=f"logo : {V}logo-512.png",
    prochaine_action="file gratuite ≥ 50 jours ; le jour J il faut 10 votes pour rester publié (20 pour le dofollow), sinon le produit sort et ne peut plus repasser en gratuit : à décider"))

L.append(ligne("Peerlist Launchpad", "Peerlist Launchpad", langue="en",
    compte_requis="oui : profil Peerlist individuel vérifié (vrai nom, photo) du fondateur ; projet ajouté à l'onglet Work avant le lancement du lundi",
    champs="nom ; tagline ; cover image ; demo link ; description ; catégorie ; lancement le lundi",
    texte_titre="Portolea",
    texte_court="Know your next anchorage before you get there.",
    texte_long="Portolea is a free, multilingual guide to the places where a boat can stop: anchorages, harbours and marinas, on every sea where people cruise. "
               "A page tells you how sheltered the spot is for tonight's wind, what the bottom is made of, whether there are mooring buoys, where the customs office is, "
               "what the marine park allows, and what you will find ashore, from water and fuel to repairs. The forecast on the page is refreshed every six hours. "
               "Give the planner your boat, your crew and your dates and it drafts the cruise day by day. The crews who sail there rate the anchorages and fix the pages: "
               "every correction is welcome.",
    tags="catégorie : Travel",
    visuel_requis=f"cover : {V}capture-accueil-en-1270x760.png ; logo : {V}logo-512.png",
    prochaine_action="priorité basse (audience tech) ; expose le nom et la photo du fondateur"))

L.append(ligne("MicroLaunch", "MicroLaunch", langue="en",
    compte_requis="oui : compte MicroLaunch (le fondateur s'inscrit)",
    champs="nom ; URL ; tagline ; description ; logo ; captures ; catégorie (pas de catégorie voyage : choisir la plus proche)",
    texte_titre="Portolea",
    texte_court="The free cruising guide written with the crews who sail there.",
    texte_long="Where can a boat stop tonight, and what will it find? Portolea answers that for anchorages, harbours and marinas around the world: "
               "shelter by wind direction, seabed and holding, buoys, clearance, marine park rules, services ashore and the current marine forecast. "
               "It also plans a cruise day by day. Free to read, in five languages, corrected by the sailors who use it.",
    tags="",
    visuel_requis=f"logo : {V}logo-512.png ; captures : {V}capture-accueil-en-1270x760.png",
    prochaine_action="priorité basse ; vérifier à l'inscription le délai de la file gratuite"))

L.append(ligne("Launching Next", "Launching Next", langue="en",
    compte_requis="non : formulaire avec nom et e-mail du fondateur (non publiés) et question anti-spam",
    champs="Startup Name ; URL ; Headline 5–8 mots ; description ≤ 2 500 car. ; tags 5–10 ; type : side project / bootstrapped ; budget marketing : 0 $ ; nom + e-mail",
    texte_titre="Portolea",
    texte_court="Free worldwide guide to anchorages, harbours and marinas",
    texte_long="Portolea is a free online guide for people who cruise under sail or power: it describes anchorages, harbours and marinas so that a crew knows what to expect "
               "before arriving.\n\nEach stopover has one page with the facts that matter at sea: how well the place is sheltered for each wind direction, what the seabed is made of "
               "and how well the anchor holds, whether there are mooring buoys, where to clear customs and immigration, which rules apply inside marine parks, and what is available "
               "ashore, from water and fuel to repairs and provisioning. A marine forecast on the page is refreshed every six hours.\n\nAn itinerary builder takes your boat, your crew "
               "and your dates and drafts the cruise day by day, with a stopover each night, exportable as a PDF booklet.\n\nThe pages are written with the sailors "
               "who were there: crews rate the anchorages, report what has changed and correct mistakes. The founder has sailed for twenty years, mostly on chartered boats, and built "
               "the guide he wished he had. Facts come from open and official sources (OpenStreetMap, national weather services, customs, marine parks, harbour offices) and are "
               "refreshed daily.\n\nPortolea is free, needs no account to read, works as a web app on phone and desktop, and exists in English, French, German, Spanish and Polish. "
               "It is a side project funded by light advertising, with no marketing budget. All information is indicative: official charts and bulletins remain the reference.",
    tags="sailing, boating, cruising, anchorages, marinas, nautical guide, travel, maps, weather, free",
    visuel_requis="aucun",
    prochaine_action="formulaire à remplir dans Chrome ; publication non garantie, relecture quotidienne"))

L.append(ligne("Indie Hackers", "Indie Hackers (Products)", langue="en",
    compte_requis="oui : compte Indie Hackers (Google ou e-mail) du fondateur",
    champs="nom ; URL ; tagline ; description ; catégorie Travel and Local ; type Software ; revenu mensuel ; date de lancement 03/12/2026",
    texte_titre="Portolea",
    texte_court="A free, five-language guide to anchorages and harbours, built by one sailor and corrected by many.",
    texte_long="I sail, I don't code for a living, and I built Portolea because the cruising guides I used were often out of date, behind a paywall or silent on the one thing "
               "I needed at 6 pm: is this anchorage safe for tonight's wind? Portolea gives, for each anchorage, harbour and marina, the shelter by wind direction, the seabed, "
               "the buoys, the clearance office, the marine park rules and what is ashore, plus a six-hourly forecast and a day-by-day cruise planner. It is free to read, "
               "in five languages, funded by advertising, and the sailors who use it correct the pages. Launched 3 December 2026.",
    tags="Travel and Local ; Software",
    visuel_requis=f"logo : {V}logo-512.png",
    prochaine_action="déclarer le revenu réel (publicité, 0 $ aujourd'hui) ; priorité moyenne"))

L.append(ligne("StartupStash", "StartupStash", langue="en",
    compte_requis="non indiqué : formulaire URL + e-mail professionnel",
    champs="URL du site ; e-mail ; aucune description : la fiche est rédigée par l'éditeur (toute correction ensuite est facturée 99 $)",
    texte_titre="Portolea",
    texte_court="(aucun texte à fournir : l'éditeur rédige la fiche à partir du site)",
    texte_long="",
    visuel_requis="aucun",
    prochaine_action="priorité basse (audience fondateurs, pas marins) ; relire la fiche avant mise en ligne, la correction est payante"))

L.append(ligne("Crunchbase", "Crunchbase", langue="en",
    compte_requis="oui : compte Crunchbase + authentification sociale (LinkedIn ou Google) du fondateur ; e-mail @portolea.com pour gérer la fiche",
    champs="logo ; date de création 03/12/2026 ; site et réseaux ; description courte ; description longue ; siège ; 3–5 industries ; fondateur ; employés",
    texte_titre="Portolea",
    texte_court="Portolea is a free, multilingual cruising guide to anchorages, harbours and marinas worldwide, funded by advertising.",
    texte_long="Portolea publishes a free online guide to anchorages, harbours and marinas for sailors and boaters, in English, French, German, Spanish and Polish. "
               "Each stopover page covers shelter by wind direction, seabed and holding, mooring, customs clearance, marine park rules, services ashore and a six-hourly marine forecast; "
               "an itinerary builder drafts a cruise day by day. The content combines open and official data sources with the contributions of the crews who sail there. "
               "Founded in 2026 by a sailor with twenty years of cruising experience, the project is self-funded and earns revenue from advertising.",
    tags="industries : Travel, Navigation, Maps, Outdoors, Consumer Web",
    visuel_requis=f"logo : {V}logo-512.png",
    prochaine_action="priorité basse ; la fiche expose publiquement le nom du fondateur : à décider"))

# EN : PWA (prérequis techniques)
L.append(ligne("PWA Directory", "PWA Directory (pwa.directory)", langue="en",
    compte_requis="non : e-mail pour le résultat",
    champs="App address ; App name ; Category ; Email ; Short description ≤ 600 car. ; Screenshot URLs (sur portolea.com) ; Notes ; Standard (gratuit, ~30 j)",
    texte_titre="Portolea",
    texte_court="Free guide to anchorages, harbours and marinas worldwide, as a web app.",
    texte_long="Portolea is a free web guide to anchorages, harbours and marinas around the world. Each stopover page gives the shelter by wind direction, the seabed and holding, "
               "services ashore, customs clearance, marine park rules and a marine forecast updated every six hours. An itinerary builder plans a cruise day by day. "
               "Pages are written with the crews who sail there and anyone can suggest a correction. Available in English, French, German, Spanish and Polish, readable without an account.",
    tags="category : Travel",
    visuel_requis="captures hébergées sur portolea.com (URL)",
    statut="en attente : prérequis technique",
    prochaine_action="le site n'a pas de service worker (vérifié le 22/12) : l'annuaire l'exige ; à soumettre après ajout d'un service worker (modification du site, oui du fondateur)"))

L.append(ligne("PWAStore", "PWAStore (pwastore.io)", langue="en",
    compte_requis="non : URL seule ; revendication gratuite par balise meta",
    champs="PWA URL ; le reste vient du manifest : name, description, icône ≥ 512 px, screenshots",
    texte_titre="Portolea",
    texte_court="(fiche tirée du manifest : la description du manifest est en français, à passer en anglais ou à traduire par langue)",
    texte_long="",
    visuel_requis="screenshots déclarés dans le manifest",
    statut="en attente : prérequis technique",
    prochaine_action="le manifest n'a ni « screenshots » ni description en anglais : à compléter (modification du site, oui du fondateur), puis soumettre l'URL"))

# ───────────────────────── EN : OSM, OpenSeaMap, GitHub, Curlie, pages de liens ─────────────────────────
L.append(ligne("Wiki OSM — List of OSM-based services", "Wiki OSM : List of OSM-based services, section Maritime", langue="en",
    compte_requis="oui : compte wiki OSM « Portolea » (existe, 17/12 ; compte distinct d'openstreetmap.org)",
    champs="une ligne {{Service item}} avant « |} » du tableau Maritime : name, region, lang, descr (1–2 phrases, « Not for navigation »), material No, image, genre",
    texte_titre="Portolea",
    texte_court="Free guide to anchorages, harbours and marinas worldwide; harbours and shore services placed from OpenStreetMap data, seamarks from OpenSeaMap.",
    texte_long="{{Service item\n|name=[https://portolea.com Portolea]\n|region=Worldwide\n|lang={{#language:en}}, {{#language:fr|en}}, {{#language:de|en}}, {{#language:es|en}}, {{#language:pl|en}}\n"
               "|descr=Free guide to anchorages, harbours and marinas: shelter by wind direction, seabed, services ashore, clearance and marine park rules, with ratings from visiting crews. "
               "Harbours and shore services are placed from OpenStreetMap data; the map shows OpenSeaMap seamarks. Not for navigation.\n|material={{no|No}}\n|image=\n|genre=Maritime, Seamap\n}}",
    visuel_requis="aucun",
    prochaine_action="page surveillée (spam annulé le 21/12) : une seule ligne, factuelle ; remplace le texte B du doc"))

L.append(ligne("Wiki OSM — page logiciel dédiée", "Wiki OSM : page « Portolea » (modèle Software, reprise par osm-apps.org)", langue="en",
    compte_requis="oui : même compte wiki OSM",
    champs="{{Software}} : name, author, license proprietary, price gratis, platform web, status active, languages, web, description originale, genre, coverage Worldwide, map yes, datasource online ; puis texte libre",
    texte_titre="Portolea",
    texte_court="Web guide to the places where a boat can stop: anchorages, harbours and marinas, built on OpenStreetMap and OpenSeaMap data.",
    texte_long="{{Software\n| name = Portolea\n| author = Benoit Bouffard\n| license = proprietary\n| price = gratis\n| platform = web\n| status = active\n| languages = en, fr, de, es, pl\n"
               "| web = https://portolea.com\n| coverage = Worldwide\n| map = yes\n| datasource = online\n| genre = display\n"
               "| description = Web guide to the places where a boat can stop: anchorages, harbours and marinas. Each place page describes the shelter by wind sector, the seabed and holding, "
               "the services ashore, the clearance office and the marine park rules, and shows the current marine forecast. Harbours, fuel docks, chandleries and other services are located "
               "from OpenStreetMap data and the map displays OpenSeaMap seamarks. Visiting crews rate the anchorages and correct the pages.\n}}\n\n"
               "'''Portolea''' is a free, advertising-funded guide to anchorages, harbours and marinas, available in English, French, German, Spanish and Polish. It is a progressive web app "
               "that needs no account to read.\n\n== Use of OpenStreetMap data ==\nHarbours, marinas, fuel docks, chandleries and other shore services are placed from OpenStreetMap data "
               "(ODbL), with attribution on every map and on the credits page. Seamarks are rendered from the OpenSeaMap layer. Weather comes from marine forecast services; rules and local details come from official sources and "
               "from the crews who visit; the site states on every page that it is not intended for navigation.\n\n== Contributing ==\nAnyone can rate an anchorage, add a photo or "
               "suggest a correction from the place page; corrections are reviewed before publication.",
    visuel_requis="aucun (image facultative)",
    prochaine_action="créer la page après la ligne Maritime ; rester factuel sous peine de déplacement vers « Commercial software and services »"))

L.append(ligne("Wiki OSM — They are using OpenStreetMap", "Wiki OSM : They are using OpenStreetMap (section Outdoor)", langue="en",
    compte_requis="oui : même compte wiki OSM",
    champs="une puce : * [https://portolea.com Portolea] - description courte",
    texte_titre="Portolea",
    texte_court="* [https://portolea.com Portolea] - multilingual guide to anchorages, harbours and marinas; harbours and shore services are located from OSM data",
    texte_long="",
    visuel_requis="aucun",
    prochaine_action="même session d'édition que la ligne Maritime"))

L.append(ligne("Wiki OSM — page OpenSeaMap", "Wiki OSM : page OpenSeaMap, section « See also »", langue="en",
    compte_requis="oui : même compte wiki OSM",
    champs="une puce dans « See also »",
    texte_titre="Portolea",
    texte_court="* [https://portolea.com Portolea] – cruising guide to anchorages and harbours whose maps display the OpenSeaMap seamark layer",
    texte_long="",
    visuel_requis="aucun",
    prochaine_action="secondaire, une ligne, après l'entrée Maritime"))

L.append(ligne("Registre Taginfo Projects", "Taginfo Projects (registre des projets utilisant des tags OSM)", langue="en",
    compte_requis="oui : compte GitHub du fondateur (gh connecté)",
    champs="project_list.txt : « portolea https://portolea.com/taginfo.json » ; JSON au schéma taginfo (project, tags : seamark:*, harbour, leisure=marina, amenity=fuel…)",
    texte_titre="Portolea",
    texte_court="Portolea is a free cruising guide to anchorages, harbours and marinas; it uses OpenStreetMap harbour, marina, shore-service and seamark tags to place and describe places.",
    texte_long="",
    visuel_requis="icon_url : https://portolea.com/assets/marque/icone-192.png",
    statut="en attente : prérequis technique",
    prochaine_action="publier taginfo.json sur portolea.com (liste des tags lus par l'ETL), puis PR d'une ligne ; hors brief, découvert en route"))

L.append(ligne("Forum OpenSeaMap", "Forum OpenSeaMap, board « Apps & Mobile »", langue="en",
    compte_requis="oui : compte forum à créer par le fondateur, puis e-mail à forum@openseamap.eu avec le pseudo pour le droit d'écriture",
    champs="sujet de forum : titre + message libre",
    texte_titre="Portolea, a free harbour and anchorage guide that shows OpenSeaMap seamarks",
    texte_court="Demande de mention dans la liste des logiciels utilisant OpenSeaMap (wiki OpenSeaMap).",
    texte_long="Hello,\n\nI'm Benoit, a sailor for twenty years and the author of Portolea (portolea.com), a free guide to anchorages, harbours and marinas, in five languages. "
               "The maps show the OpenSeaMap seamark layer with its colours, and harbours and shore services come from OpenStreetMap, with attribution on every map and on the credits page.\n\n"
               "Each place page gives the shelter by wind direction, the seabed, the services ashore, where to clear customs and the marine park rules; the crews who visit rate the "
               "anchorages and correct the pages. The site says on every page that it is not for navigation.\n\nCould Portolea be mentioned on your wiki page that lists software and services using OpenSeaMap? "
               "I'm happy to answer questions and to credit OpenSeaMap exactly as you prefer.\n\nFair winds,\nBenoit\n\n"
               "(Deutsch: Portolea ist ein kostenloser Hafen- und Ankerplatzführer in fünf Sprachen; die Karten zeigen die OpenSeaMap-Seezeichen. Ich würde mich freuen, wenn Portolea in "
               "die Liste der Dienste, die OpenSeaMap nutzen, aufgenommen werden könnte.)",
    visuel_requis="aucun",
    prochaine_action="après la ligne Maritime du wiki OSM ; le fondateur crée le compte et demande le droit d'écriture, je poste ensuite"))

L.append(ligne("GitHub — osmlab/awesome-openstreetmap", "GitHub : awesome-openstreetmap (Maps › Web Maps)", langue="en",
    compte_requis="oui : compte GitHub du fondateur (PR)",
    champs="une ligne « - [Portolea](https://portolea.com) - … » en bas de la catégorie ; une PR par ajout, titre utile",
    texte_titre="Portolea",
    texte_court="- [Portolea](https://portolea.com) - Free guide to anchorages, harbours and marinas worldwide; shore services placed from OSM data, OpenSeaMap seamarks on the map, pages corrected by visiting crews.",
    texte_long="Titre de la PR : Add Portolea to Web Maps\n\nCorps : Portolea is a free (ad-funded, no paywall) cruising guide to anchorages, harbours and marinas. Harbours and shore services "
               "are placed from OpenStreetMap data with attribution, the map renders OpenSeaMap seamarks, and the crews who visit correct the pages. Not open source; listed here for the community "
               "value of a free guide built on OSM data. Happy to withdraw if it does not fit the list's spirit.",
    visuel_requis="aucun",
    prochaine_action="sous réserve : la liste refuse le « primarily commercial » et l'« excessive AI usage » ; PRs d'août non fusionnées (revue lente)"))

L.append(ligne("GitHub — sshuair/awesome-gis", "GitHub : awesome-gis (Amazing Map Sites)", langue="en",
    compte_requis="oui : compte GitHub (PR)",
    champs="une ligne par PR, ordre alphabétique, description courte terminée par un point",
    texte_titre="Portolea",
    texte_court="- [Portolea](https://portolea.com) - Worldwide nautical guide to anchorages, ports and marinas, with maps built on OpenStreetMap and OpenSeaMap data.",
    texte_long="Titre de la PR : Add Portolea to Amazing Map Sites",
    visuel_requis="aucun",
    prochaine_action="mainteneur peu réactif (PRs de l'automne ouvertes) ; coût : 5 minutes"))

L.append(ligne("GitHub — willingham/awesome-boating", "GitHub : awesome-boating (Charts & Charting Software)", langue="en",
    compte_requis="oui : compte GitHub (PR)",
    champs="format de la liste : « - [Nom - mini-description](url) » sous « ## Charts & Charting Software »",
    texte_titre="Portolea",
    texte_court="- [Portolea - free guide to anchorages, harbours and marinas worldwide: shelter by wind, seabed, services ashore, clearance; not for navigation](https://portolea.com)",
    texte_long="Titre de la PR : Add Portolea (anchorage and harbour guide)",
    visuel_requis="aucun",
    prochaine_action="petite liste, fusion rapide ; faible audience"))

L.append(ligne("GitHub — hemanth/awesome-pwa", "GitHub : awesome-pwa (Apps › Shopping and Travel)", langue="en",
    compte_requis="oui : compte GitHub (PR)",
    champs="« * [Portolea](https://portolea.com): description. » dans « ### Shopping and Travel » ; test CI sur le README",
    texte_titre="Portolea",
    texte_court="* [Portolea](https://portolea.com): Free guide to anchorages, harbours and marinas worldwide, with shelter by wind, services and clearance.",
    texte_long="",
    visuel_requis="aucun",
    statut="en attente : prérequis technique",
    prochaine_action="la checklist de la liste exige un service worker et le hors-ligne : après ajout du service worker"))

L.append(ligne("Curlie (ex-DMOZ) — Recreation/Boating/Sailing", "Curlie : Recreation › Boating › Sailing", langue="en",
    compte_requis="non : adresse e-mail du fondateur + contrôle anti-robot (à passer par le fondateur)",
    champs="Site URL https://portolea.com/en/ ; Title ; Description 25–30 mots, sans langage promotionnel, sans répéter le titre ; e-mail ; accord de licence",
    texte_titre="Portolea",
    texte_court="Multilingual guide to anchorages, harbours and marinas worldwide, with shelter by wind direction, seabed, shore services, clearance formalities, marine park rules and weather. Crews rate and correct the entries.",
    texte_long="",
    visuel_requis="aucun",
    prochaine_action="soumettre EN d'abord (une seule fois par site), puis les branches World avec les URL /fr /de /es /pl ; délai : semaines à mois"))

L.append(ligne("Latitude 38", "Latitude 38 : « Non-Commercial Sailing Links » (e-mail)", langue="en",
    compte_requis="non : e-mail envoyé par le fondateur (adresse de Chris sur la page)",
    champs="nom + URL + une ligne, par e-mail ; catégorie « Resources and Other Items of Interest »",
    texte_titre="A free cruising guide for your non-commercial links page",
    texte_court="E-mail honnête : gratuit, sans paywall, financé par une publicité légère ; l'éditrice décide.",
    texte_long="Hi Chris,\n\nI read your Non-Commercial Sailing Links page and wondered whether Portolea could fit under Resources. It is a free guide to anchorages, harbours and marinas, "
               "with the shelter by wind direction, the seabed, the clearance office, marine park rules and what you find ashore, written with the crews who sail there and corrected by them. "
               "No paywall, no account needed to read, five languages: https://portolea.com/en/\n\nOne thing in the open: the site carries light advertising to pay for hosting. "
               "If that puts it outside what you mean by non-commercial, I understand entirely and thank you for the list anyway.\n\nFair winds,\nBenoit Bouffard",
    visuel_requis="aucun",
    prochaine_action="le fondateur envoie l'e-mail lui-même (texte ci-dessus) ; acceptation incertaine (publicité)"))

L.append(ligne("RYA", "RYA : « Cruising the world » (e-mail)", langue="en",
    compte_requis="non : e-mail envoyé par le fondateur",
    champs="nom + URL + justification, par e-mail",
    texte_titre="A resource for your Cruising the world page: clearance and marine park rules by harbour",
    texte_court="E-mail à la RYA, angle formalités et parcs marins.",
    texte_long="Hello,\n\nYour Cruising the world page invites readers to suggest useful resources, so here is one. Portolea (https://portolea.com/en/) is a free guide to anchorages, "
               "harbours and marinas that gives, for each place, where and how to clear customs and immigration, the rules of the local marine park, the shelter by wind direction, "
               "the seabed and the services ashore. It is written with the crews who sail there and corrected by them, in English, French, German, Spanish and Polish, with no account needed.\n\n"
               "It is funded by light advertising and states on every page that it is not intended for navigation. If you think it would help RYA members cruising abroad, I would be glad "
               "to see it listed; if not, thank you for reading.\n\nKind regards,\nBenoit Bouffard, twenty years cruising, founder of Portolea",
    visuel_requis="aucun",
    prochaine_action="le fondateur envoie l'e-mail ; sélection institutionnelle, faible probabilité"))

# ───────────────────────── FR ─────────────────────────
L.append(ligne("Gralon", "Gralon : Sports et Loisirs › Bateau et voile", langue="fr",
    compte_requis="oui : espace membre Gralon à créer par le fondateur (nom, pseudo, e-mail, ville française)",
    champs="titre ; description ; catégorie Bateau et voile ; mots-clés ; visuel ; lien du site + un réseau social ; ville de rattachement",
    texte_titre="Portolea, guide nautique gratuit des mouillages et des ports",
    texte_court="Avant d'arriver dans un mouillage ou un port, savoir ce qui vous attend : vent, fond, services, formalités, parcs marins, météo. Gratuit, cinq langues.",
    texte_long="Portolea décrit les mouillages, ports et marinas du monde entier : abri selon la direction du vent, nature du fond et tenue, services à terre, formalités d'entrée (douane, immigration), "
               "règles des parcs marins et météo marine actualisée toutes les six heures. Un générateur d'itinéraire prépare la croisière jour par jour, à la mesure du bateau et de l'équipage. "
               "Les fiches sont écrites avec les équipages qui y naviguent, et chacun peut les corriger ou les compléter. Gratuit, sans compte pour consulter, en français, anglais, "
               "allemand, espagnol et polonais.",
    tags="voile, plaisance, mouillage, port de plaisance, marina, croisière, guide nautique, météo marine",
    visuel_requis=f"logo : {V}logo-512.png",
    prochaine_action="le fondateur crée le compte ; vérifier le rel du lien après publication"))

L.append(ligne("Bateaux.com", "Bateaux.com : Annuaire du nautisme (compte Yacht-Club)", langue="fr",
    compte_requis="oui : compte Yacht-Club bateaux.com du fondateur, statut professionnel (éditeur du site)",
    champs="nom ; activité « Informatique / Application / Web » ; département ou pays ; description ; photos ; actualités",
    texte_titre="Portolea",
    texte_court="Guide nautique collaboratif et gratuit : fiches de mouillages, ports et marinas de toutes les mers, en cinq langues.",
    texte_long="Portolea est un guide nautique collaboratif et gratuit. Chaque fiche de mouillage, de port ou de marina dit ce qu'un équipage veut savoir avant d'arriver : la protection "
               "par secteur de vent, la nature du fond, les bouées, les services du port, le bureau de clearance, les règles du parc marin et la météo marine du moment. "
               "Un planificateur compose l'itinéraire de la croisière jour par jour. Les informations viennent de sources ouvertes et officielles et de vingt ans de navigation du fondateur ; "
               "les équipages notent les escales et corrigent les fiches. Gratuit, financé par la publicité, en français, anglais, allemand, espagnol et polonais.",
    visuel_requis=f"logo : {V}logo-512.png ; photos : captures du site",
    prochaine_action="la page d'inscription répondait 404 le 22/12 : à retenter connecté dans Chrome ; faible visibilité probable"))

L.append(ligne("Horaire-marée.fr", "Horaire-marée.fr : « Le guide des amis de la mer » (formulaire)", langue="fr",
    compte_requis="non : formulaire de contact, objet « Proposer un partenariat avec Horaire-marée »",
    champs="e-mail ; objet ; message libre avec titre, description courte et catégorie (Sports nautiques)",
    texte_titre="Portolea, guide gratuit des mouillages et des ports",
    texte_court="Message de proposition pour la rubrique Sports nautiques.",
    texte_long="Bonjour,\n\nVotre « guide des amis de la mer » réunit des sites utiles aux gens de mer ; je vous propose d'y ajouter Portolea, dans la rubrique Sports nautiques.\n\n"
               "Portolea (https://portolea.com/fr/) est un guide gratuit des mouillages, ports et marinas : pour chaque escale, l'abri selon le vent, le fond et sa tenue, les services, "
               "les formalités d'entrée (douane, immigration), les règles des parcs marins et la météo marine, mise à jour toutes les six heures. Les équipages qui y naviguent notent les mouillages et "
               "corrigent les fiches. Le site existe en cinq langues et se consulte sans compte.\n\nTitre proposé : Portolea, guide gratuit des mouillages et des ports\n"
               "Description proposée : Fiches de mouillages, ports et marinas écrites avec les équipages : abri selon le vent, fond, services, clearance, parcs marins et météo marine.\n\n"
               "Je reste à votre disposition.\n\nBenoit Bouffard",
    visuel_requis="aucun",
    prochaine_action="pas de lien retour promis ; rubrique maigre, serveur parfois en 503"))

L.append(ligne("Curlie (ex-DMOZ) — branche francophone", "Curlie : World › Français › Sports › Aquatiques › Voile", langue="fr",
    compte_requis="non : e-mail + contrôle anti-robot (fondateur)",
    champs="URL https://portolea.com/fr/ ; titre ; description 25–30 mots, factuelle ; e-mail",
    texte_titre="Portolea",
    texte_court="Guide des mouillages, ports et marinas du monde en cinq langues : abri selon le vent, fond, services, clearance, parcs marins et météo. Les équipages notent et corrigent les fiches.",
    texte_long="",
    visuel_requis="aucun",
    prochaine_action="après la décision sur la fiche EN (règle du doublon)"))

# ───────────────────────── ES ─────────────────────────
L.append(ligne("Curlie — rama en español", "Curlie : World › Español › Deportes › Acuáticos › Vela", langue="es",
    compte_requis="non : e-mail + contrôle anti-robot (fondateur)",
    champs="URL https://portolea.com/es/ ; título ; descripción 25–30 palabras ; e-mail",
    texte_titre="Portolea",
    texte_court="Guía de fondeaderos, puertos y marinas del mundo: abrigo según el viento, fondo, servicios, despacho de aduanas, parques marinos y meteorología. Las tripulaciones valoran y corrigen cada ficha.",
    texte_long="",
    visuel_requis="aucun",
    prochaine_action="après la fiche EN ; catégorie peu entretenue (11 sites, 2022)"))

# ───────────────────────── IT ─────────────────────────
L.append(ligne("Velanet.it", "Velanet.it : directory VelaInItalia (Documentazione / Nel mondo) + Area Operatori", langue="it",
    compte_requis="oui : compte « operatore » Velanet à créer par le fondateur ; sinon e-mail à web@velanet.it",
    champs="nome ; descrizione ; categoria (Documentazione, Porti-Marina, Nel mondo) ; logo ; e-mail de demande d'insertion dans « Link »",
    texte_titre="Portolea, guida gratuita ad ancoraggi, porti e marina",
    texte_court="Guida nautica gratuita in cinque lingue: ridosso in base alla direzione del vento, fondale, servizi, pratiche doganali, parchi marini e meteo per ancoraggi, porti e marina di tutti i mari.",
    texte_long="Gentile redazione di Velanet,\n\nvi scrivo per proporre l'inserimento di Portolea nella directory VelaInItalia, categoria Documentazione o Nel mondo.\n\n"
               "Portolea (https://portolea.com/en/) è una guida nautica gratuita ad ancoraggi, porti e marina di tutti i mari. Ogni scheda indica il ridosso secondo la direzione del vento, "
               "la natura del fondale e la tenuta, i gavitelli, i servizi a terra, dove sbrigare le pratiche doganali, le regole del parco marino e il meteo marino aggiornato ogni sei ore; "
               "un pianificatore organizza la crociera giorno per giorno. Le schede sono scritte con gli equipaggi che vi navigano, che le valutano e le correggono. "
               "Il sito è consultabile senza registrazione, in inglese, francese, tedesco, spagnolo e polacco (non ancora in italiano), ed è finanziato dalla pubblicità.\n\n"
               "Titolo proposto: Portolea, guida gratuita ad ancoraggi, porti e marina\nDescrizione proposta: Guida nautica gratuita in cinque lingue: ridosso in base alla direzione del vento, fondale, "
               "servizi, pratiche doganali, parchi marini e meteo per ancoraggi, porti e marina di tutti i mari.\n\nGrazie per l'attenzione e buon vento,\nBenoit Bouffard",
    visuel_requis=f"logo : {V}logo-512.png",
    prochaine_action="le fondateur crée le compte opérateur ou envoie l'e-mail ; dire que le site n'a pas de version italienne"))

# ───────────────────────── DE ─────────────────────────
L.append(ligne("SkipperGuide.de", "SkipperGuide.de : section « Weblinks » de l'article Karibik (et Mittelmeer)", langue="de",
    url_soumission="https://www.skipperguide.de/wiki/Karibik (section Weblinks) ; https://www.skipperguide.de/wiki/Mittelmeer si l'article a une section Weblinks",
    compte_requis="non obligatoire ; compte wiki conseillé (le fondateur le crée, ou édition anonyme)",
    champs="une ligne wiki par article : [URL Beschreibung]",
    texte_titre="Portolea",
    texte_court="Karibik : * [https://portolea.com/de/karibik/ Portolea – Karibik] – kostenloser Törnführer für Ankerplätze, Häfen und Marinas: Schutz je nach Windrichtung, Ankergrund, Versorgung, Einklarieren, Regeln der Meeresschutzgebiete; Angaben ohne Gewähr",
    texte_long="Mittelmeer : * [https://portolea.com/de/mittelmeer/ Portolea – Mittelmeer] – Ankerplätze, Häfen und Marinas mit Windschutz, Ankergrund, Bojen, Versorgung und Seewetter, von Crews bewertet und korrigiert; nicht zur Navigation",
    visuel_requis="aucun",
    prochaine_action="deux liens au plus, dans les articles où Portolea a un vrai contenu ; liens nofollow (valeur : lecteurs, pas SEO)"))

L.append(ligne("Curlie (ex-DMOZ) — World/Deutsch", "Curlie : World › Deutsch › Sport › Wassersport › Segel- und Motorbootsport › Segeln", langue="de",
    compte_requis="non : e-mail + contrôle anti-robot (fondateur)",
    champs="URL https://portolea.com/de/ ; Titel ; Beschreibung 25–30 Wörter, sachlich ; e-mail",
    texte_titre="Portolea",
    texte_court="Mehrsprachiger Führer zu Ankerplätzen, Häfen und Marinas weltweit mit Schutz je nach Windrichtung, Ankergrund, Versorgung an Land, Einklarieren, Regeln der Meeresschutzgebiete und Seewetter. Crews bewerten und korrigieren die Einträge.",
    texte_long="",
    visuel_requis="aucun",
    prochaine_action="après la fiche EN ; catégorie mise à jour 10/2024, résultat incertain"))

L.append(ligne("webwiki.de", "webwiki.de (annuaire généraliste, fiche gratuite sans badge)", langue="de",
    compte_requis="oui : compte webwiki (e-mail) du fondateur",
    champs="Domain ; Kurzbeschreibung ; Kategorie Sport & Freizeit ; pas de badge, pas d'offre Pro",
    texte_titre="Portolea – Törnführer für Ankerplätze, Häfen und Marinas",
    texte_court="Portolea beschreibt Ankerplätze, Häfen und Marinas auf allen Meeren: Windschutz, Ankergrund, Bojen, Versorgung an Land, Einklarieren, Regeln der Meeresschutzgebiete und Seewetter. Kostenlos, ohne Konto lesbar, in fünf Sprachen, von den Crews vor Ort ergänzt und korrigiert.",
    texte_long="",
    visuel_requis="aucun",
    prochaine_action="priorité basse ; refuser le badge (lien retour) et l'offre Pro ; lien nofollow par défaut"))

# ───────────────────────── NL ─────────────────────────
L.append(ligne("Zeilen Startpagina", "Zeilen Startpagina (zeilen.startpagina.nl) : lien régulier", langue="nl",
    compte_requis="non : formulaire de contact, sujet « Ik wil een reguliere link aanmelden »",
    champs="formulaire : onderwerp, naam, e-mail, bericht (URL, titre court, rubrique souhaitée)",
    texte_titre="Portolea – gratis gids voor ankerplaatsen, havens en jachthavens wereldwijd",
    texte_court="Rubriek Zeilvakanties of Navigatie.",
    texte_long="Beste beheerder,\n\nGraag meld ik een reguliere link aan voor de rubriek Zeilvakanties (of Navigatie, wat u het beste lijkt).\n\n"
               "Portolea (https://portolea.com/en/) is een gratis gids voor ankerplaatsen, havens en jachthavens over de hele wereld. Per plek staat er hoe goed de ankerplaats beschut is bij "
               "elke windrichting, wat de bodem is en hoe het anker houdt, of er boeien liggen, waar u inklaart, welke regels in het zeereservaat gelden, wat er aan wal te vinden is en het "
               "zeeweerbericht, elke zes uur ververst. Een routeplanner zet een tocht dag voor dag op papier. De pagina's worden samen met de bemanningen die er varen geschreven en door hen "
               "verbeterd. Lezen kan zonder account.\n\nDe site is in het Engels, Frans, Duits, Spaans en Pools; een Nederlandse versie is er nog niet.\n\n"
               "Linktekst: Portolea – gratis gids voor ankerplaatsen, havens en jachthavens wereldwijd\n\nMet vriendelijke groet,\nBenoit Bouffard",
    visuel_requis="aucun",
    prochaine_action="lien nofollow ; décision du beheerder ; pas de version NL du site, dit dans le message"))

L.append(ligne("Varen Startpagina", "Varen Startpagina (varen.startpagina.nl) : lien régulier", langue="nl",
    compte_requis="non : formulaire de contact",
    champs="formulaire libre (URL, titre, rubrique « Varen & Reizen »)",
    texte_titre="Portolea – ankerplaatsen en havens wereldwijd, gratis en meertalig",
    texte_court="Rubriek Varen & Reizen.",
    texte_long="Beste beheerder,\n\nU schrijft dat u linksuggesties graag hoort, dus hierbij één voor de rubriek Varen & Reizen.\n\n"
               "Portolea (https://portolea.com/en/) beschrijft ankerplaatsen, havens en jachthavens op alle zeeën waar gevaren wordt: beschutting per windrichting, bodem en houvast, "
               "boeien, inklaren, regels van zeereservaten, voorzieningen aan wal en een zeeweerbericht dat elke zes uur wordt bijgewerkt. Wie wil, laat de planner een tocht dag voor dag "
               "uitwerken. De gids is gratis, zonder account te lezen, en wordt door de bemanningen zelf aangevuld en gecorrigeerd. Talen: Engels, Frans, Duits, Spaans en Pools "
               "(nog geen Nederlands).\n\nVoorgestelde linktekst: Portolea – ankerplaatsen en havens wereldwijd, gratis en meertalig\n\nHartelijke groet,\nBenoit Bouffard",
    visuel_requis="aucun",
    prochaine_action="lien nofollow ; décision du beheerder"))

L.append(ligne("Watersport Startpagina", "Watersport Startpagina (watersport.startpagina.nl) : lien régulier", langue="nl",
    compte_requis="non : formulaire de contact",
    champs="formulaire libre (URL, titre, rubrique « Navigatie » ou « Vaarroutes »)",
    texte_titre="Portolea – waar lig je vannacht voor anker? Gratis gids, 5 talen",
    texte_court="Rubriek Navigatie of Vaarroutes.",
    texte_long="Beste beheerder,\n\nMag ik een link voorstellen voor de rubriek Navigatie (of Vaarroutes)?\n\nPortolea (https://portolea.com/en/) helpt een bemanning de ankerplaats of haven "
               "van vannacht te kiezen: beschutting bij de wind van vandaag, bodem, boeien, inklaren, zeereservaten, voorzieningen aan wal en het actuele zeeweer. De gids beslaat ankerplaatsen, "
               "havens en jachthavens wereldwijd, is gratis en zonder account te lezen, en wordt verbeterd door de zeilers die er geweest zijn. Beschikbaar in het Engels, Frans, Duits, "
               "Spaans en Pools; een Nederlandse versie volgt nog.\n\nLinktekst: Portolea – waar lig je vannacht voor anker? Gratis gids, 5 talen\n\nMet vriendelijke groet,\nBenoit Bouffard",
    visuel_requis="aucun",
    prochaine_action="secondaire ; lien nofollow"))

L.append(ligne("Zeilen Startkabel", "Zeilen Startkabel (zeilen.startkabel.nl) : « Link aanmelden »", langue="nl",
    compte_requis="inconnu : formulaire en JavaScript, CGV derrière un captcha (à ouvrir dans Chrome, captcha au fondateur)",
    champs="probablement : URL, titre, description, rubrique (Zeilen in het Buitenland ou Jachthavens), e-mail",
    texte_titre="Portolea – gratis havengids: ankerplaatsen, havens, jachthavens",
    texte_court="Gratis gids voor ankerplaatsen, havens en jachthavens wereldwijd: beschutting per windrichting, bodem, boeien, inklaren, zeereservaten, voorzieningen en zeeweer. Geschreven met de bemanningen die er varen; in het Engels, Frans, Duits, Spaans en Pools.",
    texte_long="",
    visuel_requis="aucun",
    prochaine_action="lire les CGV dans Chrome avant de soumettre (captcha : fondateur) ; refuser tout échange de liens ; dofollow"))

L.append(ligne("Zeilen Jouwpagina", "Zeilen Jouwpagina (zeilen.jouwpagina.nl) : « Submit link »", langue="nl",
    compte_requis="inconnu : formulaire en JavaScript, CGV derrière un captcha (à ouvrir dans Chrome)",
    champs="probablement : URL, titre, description, rubrique, e-mail ; ne pas utiliser « Exchange link »",
    texte_titre="Portolea – ankerplaatsen, havens en jachthavens, gratis gids in vijf talen",
    texte_court="Welke ankerplaats is vannacht veilig? Portolea geeft per ankerplaats, haven en jachthaven de beschutting bij elke windrichting, de bodem, de boeien, het inklaren, de regels van het zeereservaat en de voorzieningen aan wal, met zeeweer dat elke zes uur wordt ververst. Gratis, zonder account; Nederlands nog niet beschikbaar.",
    texte_long="",
    visuel_requis="aucun",
    prochaine_action="priorité basse (page datée) ; pas d'échange de liens ; dofollow"))

L.append(ligne("Zeilersforum.nl", "Zeilersforum.nl : page « Links », catégorie Navigatie en planning (contact de l'association)", langue="nl",
    compte_requis="non : formulaire de contact de la Vereniging Zeilersforum.nl (pas de post dans le forum)",
    champs="message libre : URL, titre, courte description, catégorie souhaitée",
    texte_titre="Portolea – gratis gids voor ankerplaatsen, havens en jachthavens",
    texte_court="Catégorie « Navigatie en planning ».",
    texte_long="Beste bestuur van Zeilersforum.nl,\n\nOp uw pagina Links staat een categorie Navigatie en planning; graag hoor ik of Portolea daar een plaats verdient.\n\n"
               "Portolea (https://portolea.com/en/) is een gratis gids voor ankerplaatsen, havens en jachthavens, geschreven met de bemanningen die er varen. Per plek: beschutting bij "
               "elke windrichting, bodem en houvast, boeien, waar inklaren, regels van zeereservaten, voorzieningen aan wal en het actuele zeeweerbericht. Een planner werkt een tocht "
               "dag voor dag uit, afgestemd op schip en bemanning. Lezen kan zonder account; zeilers beoordelen de ankerplaatsen en verbeteren de pagina's. Beschikbaar in het Engels, "
               "Frans, Duits, Spaans en Pools, nog niet in het Nederlands. De site wordt bekostigd met bescheiden advertenties.\n\nIk stuur dit via het contactformulier in plaats van op het forum.\n\n"
               "Met vriendelijke groet,\nBenoit Bouffard, al twintig jaar zeiler, maker van Portolea",
    visuel_requis="aucun",
    prochaine_action="le fondateur envoie via le formulaire ; dofollow ; ne rien poster dans le forum"))

# ───────────────────────── PL ─────────────────────────
L.append(ligne("Curlie — World/Polski", "Curlie : World › Polski › Sport › Sporty wodne › Żeglarstwo", langue="pl",
    compte_requis="non : e-mail + contrôle anti-robot (fondateur)",
    champs="Adres https://portolea.com/pl/ ; Tytuł ; Opis 25–30 słów ; e-mail ; akceptacja regulaminu",
    texte_titre="Portolea",
    texte_court="Przewodnik po kotwicowiskach, portach i marinach świata w pięciu językach: osłona od wiatru, dno, usługi, odprawa, parki morskie i prognoza pogody. Załogi oceniają i poprawiają strony.",
    texte_long="",
    visuel_requis="aucun",
    prochaine_action="après la fiche EN ; catégorie peu active (09/2023)"))

L.append(ligne("SailForum.pl", "SailForum.pl : sous-forum « Strony www » (section de liens ouverte aux éditeurs)", langue="pl",
    url_soumission="https://sailforum.pl/viewforum.php?f=32 (nouveau sujet)",
    compte_requis="oui : compte SailForum.pl à créer par le fondateur",
    champs="sujet : tytuł + treść (URL, opis)",
    texte_titre="Portolea – bezpłatny przewodnik po kotwicowiskach, portach i marinach, także po polsku",
    texte_court="Post dans la section de liens « Strony www », qui invite explicitement les éditeurs de sites à y poser leur lien.",
    texte_long="Cześć,\n\nkorzystam z zaproszenia tego działu i przedstawiam Portolea (https://portolea.com/pl/): bezpłatny przewodnik po kotwicowiskach, portach i marinach na morzach, "
               "po których się żegluje, dostępny po polsku.\n\nKażde miejsce ma swoją stronę: osłona przy danym kierunku wiatru, rodzaj dna i trzymanie kotwicy, boje, gdzie zrobić odprawę, "
               "zasady parku morskiego, co jest na lądzie (woda, paliwo, zaopatrzenie, naprawy) i prognoza morska odświeżana co sześć godzin. Planer układa rejs dzień po dniu, "
               "dopasowany do jachtu i załogi.\n\nStrony piszemy razem z załogami, które tam pływają: każdy może ocenić kotwicowisko, dodać zdjęcie albo poprawić błąd. Czytanie nie wymaga konta; "
               "serwis utrzymuje się ze skromnych reklam. Wszystkie informacje są orientacyjne, nie zastępują map i komunikatów urzędowych.\n\nBędę wdzięczny za uwagi, zwłaszcza o "
               "miejscach, które znacie lepiej niż ja.\n\nPozdrawiam,\nBenoit",
    visuel_requis="aucun",
    prochaine_action="le fondateur crée le compte ; je poste le texte validé ; un seul sujet, pas de relance"))

# ───────────────────────── Écartés (inventaires des agents + décisions de cette session) ─────────────────────────
RETENUS_PREFIXES = set()
for x in L:
    pass
ECARTES_FORCES = {
    "Fazier": "écarté : la fiche gratuite exige un badge-lien vers Fazier dans le pied de page de portolea.com (lien retour), les autres paliers sont payants",
    "Curlie — ramo italiano": "écarté : Curlie exige un site dans la langue de la catégorie et Portolea n'a pas de version italienne",
    "Wiki OSM — Worldwide web maps": "écarté : page inactive depuis 12/2024, doublon de List of OSM-based services, condition de fond de carte OSM par défaut à démontrer",
}
noms_retenus = {x["annuaire"] for x in L}
pris = set()
for x in L:
    pass
for x in INVENT:
    statut = str(x["statut"])
    nom = x["annuaire"]
    force = next((v for k, v in ECARTES_FORCES.items() if nom.startswith(k)), None)
    deja = any(nom.startswith(p) for p in ("AlternativeTo", "SaaSHub", "Product Hunt", "Uneed", "Peerlist", "MicroLaunch", "Launching Next", "StartupStash",
                                           "Indie Hackers", "PWA Directory", "PWAStore", "Crunchbase", "Gralon", "Bateaux.com", "Horaire-marée", "Curlie (ex-DMOZ) — branche",
                                           "Curlie — rama", "Velanet", "SkipperGuide", "Curlie (ex-DMOZ) — World/Deutsch", "webwiki", "Zeilen Startpagina", "Varen Startpagina",
                                           "Watersport Startpagina", "Zeilen Startkabel", "Zeilen Jouwpagina", "Zeilersforum", "Curlie — World/Polski", "SailForum",
                                           "Wiki OSM — List", "Wiki OSM — page OpenSeaMap", "Wiki OSM — They", "Wiki OSM — page logiciel", "Registre Taginfo", "Forum OpenSeaMap",
                                           "GitHub — osmlab", "GitHub — sshuair", "GitHub — hemanth", "GitHub — willingham", "Curlie (ex-DMOZ) — Recreation", "Latitude 38", "RYA"))
    if deja and not force:
        continue
    if nom.startswith("Curlie World — catégories"):
        continue  # couvert par les quatre lignes Curlie par langue
    motif = force or (statut if statut.lower().startswith("écarté") else "écarté : " + statut)
    L.append({"annuaire": nom, "url_soumission": x.get("url_soumission", ""), "langue": x["langue"], "regle": x.get("regle", ""), "page_regle": x.get("page_regle", ""),
              "compte_requis": x.get("compte_requis", ""), "champs": j(x.get("champs")), "texte_titre": "", "texte_court": "", "texte_long": "", "tags": "",
              "visuel_requis": "", "statut": motif if motif.startswith("écarté") else "écarté : " + motif, "prochaine_action": "", "lien_obtenu": "", "date": DATE})

# Contrôles : longueurs imposées, unicité des textes.
ph = next(x for x in L if x["annuaire"] == "Product Hunt")
assert len(ph["texte_court"]) <= 60, len(ph["texte_court"])
assert len(ph["texte_long"].split("\n\n")[0]) <= 500, len(ph["texte_long"].split("\n\n")[0])
ln = next(x for x in L if x["annuaire"] == "Launching Next")
assert 5 <= len(ln["texte_court"].split()) <= 8 and len(ln["texte_long"]) <= 2500, (len(ln["texte_court"].split()), len(ln["texte_long"]))
pwa = next(x for x in L if x["annuaire"].startswith("PWA Directory"))
assert len(pwa["texte_long"]) <= 600, len(pwa["texte_long"])
for x in L:
    if x["annuaire"].startswith("Curlie :"):
        n = len(x["texte_court"].replace(":", " ").split())
        assert 20 <= n <= 30, (x["annuaire"], n)
textes = [t for x in L for t in (x["texte_court"], x["texte_long"]) if len(t) > 40]
assert len(textes) == len(set(textes)), "texte en double"

with CSV.open("w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=COLONNES, lineterminator="\n")
    w.writeheader()
    w.writerows({c: x.get(c, "") for c in COLONNES} for x in L)
n_val = sum(1 for x in L if x["statut"].startswith("à valider"))
n_att = sum(1 for x in L if x["statut"].startswith("en attente"))
n_ec = sum(1 for x in L if x["statut"].startswith("écarté"))
print(f"{len(L)} lignes : {n_val} à valider, {n_att} en attente, {n_ec} écartés → {CSV}")
