# État du projet

Historique complet des lots : `docs/STATUS-historique.md` (chercher par date ou Dxxx, ne pas lire en entier). État au 17/12/2026.

## En production (portolea.com)
- Site live depuis le 03/12 ; D112 (repères de carte), D115 (type d'installation ports/mouillages), lien Facebook, D117 (avis de port, lien vidéo) promus ; fiche Pointe du Bout corrigée.
- Pas en prod : globe D109 (attend les points mondiaux du fondateur), D114 (4 bassins par océan), D116 (itinéraire monde), D118 (marées), D119, D120 lot 1.

## Sur dev, en attente de validation
- D130 en production le 20/12 (prod 7e23da3, oui du fondateur) : verrou (liste = tous les lieux de la prod, 2 430), faits de 289 fiches
  (869 mouillage, 4 664 port), 297 sites sources, traduits ; aucune page retirée (13 616 construites des deux côtés).
  Reste : lot 3 (106/250 au seuil, essai), textes D125 et Croatie/Occitanie à venir ; l'agent réécrit les lignes IA d'une fiche (à corriger).
- D128 (18/12, validé par le fondateur ; en production le 19/12, a7f3748, _redirects : règles fixes avant les « * », sinon Cloudflare n'en applique que ~100) : noms de navigation des zones (`data/ref/noms-zones-navigation.json`),
  54 zones dont la Croatie en 5 régions nautiques (choix B), Maroc, Grèce, Irlande, Portugal… ; clés inchangées, fusions, 301 par le registre D124 ;
  textes-zones refera les textes riches de ces zones aux nouveaux chemins.
- D109 globe, D114 (184 escales Gemini), D116 lot 1 (« Créer mon itinéraire » 5 bassins), D118 marées (lots 1–3), D119 clics sortants, D120 lot 1 « Mes bateaux » (migration 028).
- Recettes ROUGES : 1650eed (8 bloquants : fiches nouveaux bassins en français seul, textes antillais en croisière Corse, tests admin, Lighthouse carte 70) et 52293e3 (contact non testable hors site en ligne). PV dans `docs/recettes/`. Aucune promotion sans le oui du fondateur.

- Accueil 17/12 : « Les mouillages les mieux notés du monde » ; vivier des 3 meilleurs de chaque bassin (plancher 7,5 pour varier les pays),
  accueil.js en montre un par bassin, différent chaque jour ; liens vers le classement de chaque bassin. Sur dev, attend l'œil du fondateur avant prod.
  Note estimée signalée sur la carte (Atlantique, océan Indien, Pacifique n'ont encore aucun mouillage classé).

## Chantiers ouverts / prochaines étapes
- Corriger les bloquants de recette, puis nouvelle recette avant tout dev → prod.
- D118 : traduire les nouveaux libellés ; faits marée « à confirmer ».
- D116 lot 2 (Traversée) ; D110 San Blas : traductions, photos, fonds de carte après validation.
- D120 bourse aux équipiers : les 9 lots sont sur dev depuis le 16/12 (branche `bourse`, migrations 029–034 passées) ; tests du fondateur puis son oui avant prod (lot 1 déjà en prod).
- D113 partenaires payants : structure qui facture, bloc « Partenaire » et rapport à coder.
- Campagne marinas : répondre à Pointe du Bout (`data/campagne/reponse-marina-pointe-du-bout.md`) ; page Facebook, un post par jour.
- Après lancement : app mobile.

## Notes de lot récentes
- 22/12 D134 Calendrier des événements hors Antilles (sur dev, pas en prod) : 664 événements ajoutés, 784 au CSV, 754 publiés, 30 en confiance faible
  à relire (`relu = non`). Par bassin (événements rattachés à au moins une escale) : Méditerranée 318, Atlantique 223, Antilles 109, Pacifique 92, océan Indien 46 ;
  zones couvertes : Atlantique 65/76, Méditerranée 94/111, océan Indien 23/41, Pacifique 26/47 (escales avec un événement : 894/1 283).
  Zones encore vides : petites îles sans source officielle lisible (Hoëdic, Sein, Glénan, Graciosa, Flores, Sal, Boa Vista, Gavdos, Méganissi, Kerkennah, Cabrera,
  Capri…), atolls des Maldives (seule une page nationale sur l'Aïd), Fidji (fiji.travel bloque les robots), Marquises et Vava'u (confiance faible, à relire),
  Louisiades (organisateur disparu), Dar es Salaam, Tanga, Krabi, Komodo, Raja Ampat (escales à plus de 10 M de toute fête). Registre de veille : 656 sources (582 suivies).
  Traductions EN/DE/ES/PL faites le 22/12 (≈4 400 blocs par langue, 77 refusés par le contrôle restent en français : `data/review/traductions-defauts.csv`).
- 22/12 Vidéos du jour : l'agent plantait depuis le 21/12 (KeyError duration) sur une vidéo YouTube sans durée (direct ou à venir) ; `etl/videos.py` l'ignore désormais. État : 2 049 fiches port/mouillage, 765 avec candidates, 1 284 sans — 937 jamais cherchées (quota ≈ 94 recherches/jour, parcours dans l'ordre des chemins arrêté dans « france » ; les deux plantages ont perdu leurs recherches du jour), 347 cherchées sans retenue (286 par le filtre « tous les mots du nom »).
  Correctifs : mots génériques multilingues ignorés (puerto, porto, bahía, luka…), préfixes (« Sarandës » / « Saranda »), tous les mots sauf un à partir de trois, 50 résultats par recherche, second essai sur les autres noms du libellé puis l'île ou l'archipel, `data/review/videos-sans-source.csv` (100 fiches, raison), `VIDEOS_QUOTA` pour une recherche locale. 844 fiches avec candidates ; 1 105 attendent le quota : ≈ 12 jours de workflow quotidien. 17 tests verts.
  22/12 D132 (demande du fondateur) : mémoire par vidéo de l'agent des vidéos (`data/raw/videos/lectures/`, branche `donnees` → `videos-lectures`), seules les vidéos jamais lues partent à l'agent ; ancien cache migré : 375 escales, 533 lectures (506 ce_lieu, 22 autre_lieu, 5 illisibles). 10 tests verts.
  22/12 D133 (demande du fondateur : plus rien sur le Mac) : les vidéos validées sont regardées par Gemini depuis GitHub Actions (`videos-lecture.yml`, 9 h 15 UTC, secret `GEMINI_API_KEY`), une vidéo par appel, 7 h de vidéo par jour ; voie Chrome retirée. Retard au 22/12 : 0 vidéo validée à lire (512 lues) ; 955 candidates sur 360 fiches attendent le choix du fondateur (40 par mail) ; 1 096 fiches attendent le quota YouTube.
- 18-19/12 Pages de zone niveau Martinique (validées par le fondateur le 18/12, en production le 21/12) : `etl/rediger_zones.py` (Opus rédige, Sonnet vérifie, refus si fait faux) ; 232 zones hors Antilles, traduites EN/DE/ES/PL. Restent : Îles Loyauté et 9 zones refusées, Bretagne/Normandie/France et îles atlantiques (données pas encore sur main).
- 18/12 Robot de l'admin en ligne : `node admin/cloudflare/robot_admin.mjs` après chaque déploiement du Worker (jeton « portolea-recette », lecture seule, règle Service Auth sur l'app Access). Il enregistre aussi (fiche, sources, zone, En bref, Tableaux, photos, vidéo, import Google Earth, tracé, écart) sur une branche d'essai, et avis / lieu proposé / membre sur le seul compte « recette » : 47/47 vert. Les 3 contenus d'essai restés d'un passage raté (avis 20, signalement 6, suggestion 1) ont été effacés en SQL le 19/12 (oui du fondateur). Bugs trouvés et corrigés : « À valider » (TypeError carte.on), enregistrer un port en ligne (réponse illisible depuis le 13/12), « Signalement : publié » au lieu de « traité ».
- 18/12 D129 : le moteur d'itinéraire ne fait plus dormir dans un port de commerce fermé aux plaisanciers (nature `commerce` et visiteurs `non` : fondateur, sinon IA non écartée, sinon auto ; 19 lieux, dont Saint-Nazaire).
  `itineraire_donnees.ports_commerce` → drapeau `cm`, `refusNuit` dans `itineraire.js` ; test `test_pas_de_nuit_dans_un_port_de_commerce` (Basse-Terre refusé, Rivière-Sens accepté, Grand-Bourg gardé).
  18/12 : visiteurs des 18 ports inconnus cherchés sur le web (attributs-ports-ia.csv, relu vide) : 6 non (Casablanca, Bridgetown DWH, Port of Spain, Colombo, quai paquebots SXM, Ponce), 12 oui/réservation ; 19 exclus en tout.
- 18/12 Admin, sources par fiche (validé par le fondateur, commité) : bloc « Sources de la fiche » (`admin/sources_lieu.py`, `admin/cloudflare/sources_lieu.js`) : adresses de `sources-reference.csv` de la fiche, de ses zones et de son pays, genre, statut, dernier passage et dernier changement de la surveillance (branche `donnees`).
  Ajouter (statut valide, aussi dans `sources-reference-recherche.csv` : relue dès le passage suivant, gardée par l'inventaire), retirer (adresses des recherches), ne plus suivre (ecarte). Worker : un commit par geste, Python et JS identiques octet pour octet (test croisé).
- 17/12 D106 suite, sources par fiche (non commité) : `etl/couverture_sources.py` mesure port / office de tourisme / agenda par fiche. 990 fiches : port 26 → 48 %, tourisme 58 → 93 %, agenda 59 → 82 %, complètes 328 → 581 ; 250 fiches Méditerranée : tourisme et agenda 100 %, port 1/178. +601 adresses (6 agents, Wikidata par case de 10°, OSM). Overpass public refuse les robots (429) ; mail.ru trop lent : `--osm` à reprendre. D107 relit le CSV tel quel. D126 : les pages changées de la semaine → mail de validation du lundi ; Gemini en tire des mises à jour que le fondateur accepte, aucune fiche ne change sans lui ; prix des grilles désormais vus. Non commité, non essayé avec Gemini (essai avec Haiku).
- 17/12 D124 : Search Console, 3 fiches en 404 (Union Island déplacée de « grenadines » vers sa zone). Registre `site/contenu/adresses-publiees.json` + 301 auto vers l'adresse actuelle ; 25 redirections, tests i18n verts. Non commité, pas en prod.
- 17/12 Recette du 14/12 (a76beb7), B3–B6 : B3, B4 (alerte coupée exprès pour le compte « recette », migration 021) et B5 ne se reproduisent plus sur dev. B6 corrigé (fc9c5b4, sur dev en a09acb3) : supprimer son avis retire ses photos ; vérifié sur la vraie base le 17/12 (PV `docs/recettes/2026-12-17-a09acb3.md`). Reste : supprimer le signalement de test 4, robot à relancer, puis oui du fondateur pour la prod.
- 17/12 Reliquats du fondateur : clearance de Marigot réécrite (en ligne sur clairance.portdemarigot.com, puis Galisbay ; PAF à la gare maritime ; Fort-Louis et Anse Marcel agréés, vérifié sur portdemarigot.com, liste Douane, Metimer) ; « Grenadines · Grenadines » dédoublé ; robots.txt sans /compte/ ni /recherche/ (noindex ajouté à /recherche/) ; Union Island sans « à vérifier ». Beef Island déjà indexée en prod. Promu en production le 17/12 (oui du fondateur).
- 19/12 Côte atlantique française (oui du fondateur pour dev et prod, même sans note) : 232 escales de Dunkerque à Hendaye (Manche, Bretagne nord et sud, Loire → Charente, Gironde → Pays basque ; recherches `data/raw/atlantique/recherche/*.geojson`, faits web sourcés « à confirmer », sites sources propres au lieu), 49 escales OSM (D122) remplacées par leur fiche (adresses 301 vers la nouvelle), graphe d'itinéraire `passages-atlantique.json` recalculé, les 246 fiches FR atlantiques dans `fiches-production.json`. Page pays à deux bassins (D114) : une page par pays, zones regroupées par bassin (test `PaysAPlusieursBassins`). Textes étoffés (D125) : à venir avec le lot « Fiches complètes ».
- 18/12 Méditerranée orientale (en prod le 19/12, oui du fondateur) : 224 escales en Crète, Grèce, Chypre, Malte, Tunisie, Slovénie, Monténégro et Albanie, issues de la recherche web du 17/12 (`data/raw/mediterranee/recherche/*.geojson` → `georef-recherche.csv`). 31 doublons d'escales D122 écartés (même port à moins de 350 m) ; faits « à confirmer ».
  Chypre du Nord publiée avec un avertissement (entrée illégale pour la République), Lara avec l'interdiction du 1er mai au 31 octobre ; régions Chypre et Tunisie ajoutées au bassin, zones d'îles grecques sous les régions D122. Restent : Croatie (hors côte D122), Sardaigne et Sicile détaillées.
