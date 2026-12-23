# Cinéma 3D de l'itinéraire (D086)

« Dérouler le voyage » (page Itinéraire) rejoue le programme en plein écran : un bateau 3D navigue d'escale en escale sur la
carte du site, au-dessus d'une mer animée, du vent, d'un ciel qui suit l'heure et du relief de toute la zone. V1 acceptée par
le fondateur le 28/11/2026 telle quelle (« ça sera bien pour la V1 ») ; les défauts connus sont listés plus bas, pour la V2.

## Ce qui tourne

- **Modules** (`site/assets/cine3d/`, WebGL2, sans bibliothèque) : `ciel.js` (lumière selon l'heure, ciel, voile
  d'étalonnage de la carte), `mer.js` (houle, reflets, moutons, sillage), `vent.js` (filets d'air, ombres de nuages),
  `bateau.js` (catamaran, monocoque, bateau à moteur ; voiles bordées selon le vent), `scene.js` (couches personnalisées
  MapLibre, matrices, ordre des passes, qualité adaptative, perte du contexte). Le build les assemble dans
  `assets/cine3d.js` (`build.cine3d()`, ordre ciel, mer, vent, bateau, scène), chargé au clic seulement (≈ 145 Ko, ≈ 49 Ko
  compressé).
- **Branchement** (`site/assets/itineraire-page.js`) : `relief()` (relief de toute la zone), puis le code du pion 3D
  (`charger3d`, `entrer3d`, `jour3d`, `regler3d`, `sortir3d`…) inséré avant `ouvrirCinema`. La 2D tourne pendant le
  chargement et reprend si la 3D est impossible : pas de WebGL2, relief absent, « réduire les animations », fichier
  injoignable, deuxième perte du contexte. Détail et pièges : `docs/cinema-3d/MODE-D-EMPLOI.md`.
- **Relief** (`etl/relief.py`, Terrain Tiles d'AWS, attribution page Crédits) : un jeu par bassin (lot 3, le monde) —
  `relief-mer-<bassin>.pmtiles` (zooms 0-8 sur le cadre des escales du bassin, profondeurs lissées, terre à 0 m) et
  `relief-terre-<bassin>.pmtiles` (zooms 5-11 autour des escales, le 11 sur 4 tuiles de rayon, mer à 0 m, aiguilles retirées
  en deux passes), chacun en parties de moins de 24 Mo (Cloudflare refuse 25 Mio ; la première archive porte la liste des
  parties dans ses métadonnées). La page n'allume la 3D que si le relief du bassin du départ est publié
  (`data-relief-bassins`, écrit par `page_itineraire.bassins_relief()`) ; `relief-mer.pmtiles` et `relief-terre.pmtiles`
  (Antilles, 11/2026) restent publiés tant que la production les lit. Les
  tuiles plates (0 m) n'y sont pas : la page les fabrique ; au zoom 11, une absente laisse MapLibre reprendre la tuile mère. Hors
  Git, publiés avec les fonds par `etl/binaires.py`. Servis par un protocole `relief://` à part
  du `pmtiles://` du fond ; le TileJSON rendu par la bibliothèque pmtiles doit être réécrit vers `relief://`. Défaut de
  MapLibre contourné : avec le terrain, les textures drapées ne sont pas refaites quand la couleur de la mer arrive après le
  relief (zones de mer pâle à bords droits) ; la page bascule l'opacité de `relief-mer` à chaque rafale de tuiles.
- **Points au large** (`etl/points_au_large.py`) : le pion, grossi pour se lire (92 px, ≈ 5 km au zoom 10,4, taille fixe), mouillerait sur la
  terre au nœud réel d'un port. Chaque nœud du graphe trop près de la terre dessinée a son point d'eau dégagé de 5 km, et les
  arêtes qui touchent la terre un détour. `site/contenu/itineraire-large.json`, recalculé par le build quand le graphe change
  (clé = empreinte des nœuds et arêtes ; ≈ 75 s sur 8 cœurs, Pillow requis) ; sinon la page compare le nombre de nœuds et garde
  la 2D.

## Déterminisme

Une image ne dépend que du temps et de l'état passé à la scène : c'est ce qui permettra un jour d'encoder une vidéo image par
image dans le navigateur (film souvenir, étude du 27/11, « pas maintenant » du fondateur). Ne pas introduire d'horloge, de
hasard ni d'état accumulé dans les modules.

## V2, lot 1 : les bugs (02/12/2026)

- **Marches arrière** : la route au large passe par `lisser3d` (points doublés fondus, allers-retours sautés quand le raccourci
  reste en eau, virages arrondis) ; l'étrave suit la route de 0,3 s avant à 0,3 s après (elle entre dans les virages en avance),
  360°/s au plus ; au départ d'une escale, elle vire sur place avant de partir ; départ et arrivée en douceur (0,6 s). Le jour
  suivant part d'où est le pion (à moins de 3 km), sinon c'est un saut et l'étrave se pose d'un coup.
- **Taille** : fixe, 92 px au zoom 10,4 (la V1 la faisait varier de 70 à 110 px avec le dégagement).
- **Étape en baie** (Le Marin → Sainte-Anne, même point au large aux deux bouts) : le pion fait 1,5 à 2,5 km vers l'escale.
- **Voiles** : hautes en route et pendant l'escale courte entre deux étapes ; ferlées en 0,8 s au moteur, un jour sans
  navigation et à l'arrivée du dernier jour.
- **Repères qui clignotaient** : MapLibre les voilait quand le relief les couvrait, décision qui battait d'une image à l'autre ;
  en 3D, seul le pion les efface (marges d'hystérésis, 0,8 s au moins entre deux bascules).
- **Noms de la carte sur la voile** : un symbole transparent posé sur le pion (`pion-temoin`, au sommet de la pile) écarte les
  noms qui le chevauchent à l'écran.
- **Perte du contexte WebGL** : `retirer()` sans style défait au retour du style ; quitter le voyage pendant la perte ferme
  l'écran tout de suite et rend la carte à son retour ; les autres commandes attendent.
- **Qualité sans minuteur GPU** (Safari, Firefox) : une baisse sans effet visible appelle le palier suivant ; tout n'est défait
  qu'au dernier palier sans gain (navigateur bridé à 30 i/s).

Mesures (banc du 28/11 rejoué sur le site d'essai : Le Marin 8 jours, Grenadines 15 jours, traversée de nuit), V1 → lot 1 :
images où le pion recule 36 → 0 et 65 → 0 ; en crabe 56 → 2 et 97 → 2 ; taille 70-110 px → 92 px ; noms de la carte sous le
pion 30 et 92 relevés → 0 ; bascules des repères 8 à 30 par repère (relief) → 2 à 7 (pion seul). Sans minuteur GPU, sous forte
charge, la qualité descend jusqu'à la densité 1 et y reste tant que dure la charge (la V1 revenait à la pleine qualité) ; bridé
à 30 i/s, 3 s d'essai puis pleine qualité. Quitter pendant une perte du contexte : carte rendue intacte au retour du style.

## V2, lot 2 : la beauté (03/12/2026)

Trois agents (mer et vent, heure, relief), puis trois jurés (beauté 7,5, performance 7, intégration 7 sur 10), puis corrections.
- **Mer** (`mer.js`) : risées en voile léger allongé dans le vent ; chemin de l'astre long et doré au soleil bas, éclats d'un
  point (sans croix), reflet de lune la nuit ; sillage d'écume blanche et bras de Kelvin ; moutons selon la force, traînées
  d'écume au-delà de 13 nœuds ; reflet atténué sur les hauts-fonds (halo de projecteur aux Bahamas). `vent.js` : ombres de
  nuages plus nettes.
- **Heure** (page, `ciel.js`) : l'heure avance toujours ; à chaque escale du soir se jouent le coucher, la nuit (feu de
  mouillage, voiles ferlées) et l'aube, ≈ 3 s, jusqu'au départ du lendemain (durée tirée des instants réels d'arrivée et de
  départ) ; la page mène l'heure (`etat.heureSuivie` : la scène ne fond aucun saut). Horloge au bandeau (soleil ou lune) ; titre
  « Nuit au mouillage, … » au coucher. Au large à minuit, plus d'arrêt. Le film du Marin (8 jours) passe de 25 à 38 s.
- **Relief** : zoom 11 (voir plus haut) ; une tuile reçue sert l'ombrage et le terrain (mémoire des 128 dernières) ; ombrage
  limité au zoom 10 sur écran tactile (mémoire graphique).
- **Divers** : noms de pays cachés en 3D (ils se posaient sur le bandeau ; les tampons les donnent), noms en couleurs de nuit
  dès le coucher ; sillage sans plaque au départ (points trop proches sautés) ; fuite de textures de MapLibre 5.24 parée
  (`sansFuite`, ≈ 18 Mo de mémoire graphique par voyage) ; qualité automatique droit au palier de densité sous forte surcharge ;
  WebGL2 testé sur le canevas de la carte (sans lui, la carte devenait blanche) ; les archives `relief-*` exclues des fonds de
  carte des fiches (`fiche_auto.archives`).

## V2, lot 3 : le monde et la nuit (22/12/2026, go du fondateur du 17/12)

- **Tous les bassins** : relief par bassin (voir plus haut) ; `sansRelief()` lit `data-relief-bassins` au lieu de refuser tout
  bassin hors Antilles (D116 levé par le fondateur le 17/12) ; les archives du bassin s'enregistrent au premier voyage
  (`relief-<jeu>-<bassin>.pmtiles`), longitudes continues dans le Pacifique.
- **Végétation** (page) : couche `relief-vegetation` (color-relief sur la source de l'ombrage) — plage sous 6 m, verts francs
  puis kaki et roche vers les sommets, alpha qui laisse le sable du fond en frange littorale ; dessine aussi les îlots plus
  finement que le fond (zoom 7) ; palette sombre dédiée, palette claire rétablie en 3D (`CLAIR3D`).
- **Nuit** : passe `lumieres` (ciel.js, points additifs testés contre la profondeur, posés à 40 m) — un foyer par port
  (plus 4 foyers de bourg à 300-800 m) et un faible par mouillage, en Mercator (`lumieres3d()`, page), scintillement
  déterministe par graine ; reflet du feu de mouillage : traînée de points qui tremblent sous le bateau.
- **Aube ≠ soir** (ciel.js) : crépuscule du soir en braise orange-rouge (HORIZON, LUEUR, GAIN, LEVE de base réchauffés),
  aube bleutée puis rose pâle (tables _AUBE refroidies).
- **Mouillage** : zoom 11 pendant la nuit au mouillage (caméra), 10,4 en route : l'île grandit face au pion fixe, le relief
  du zoom 11 la dessine (petites îles qui passaient sous la coque).

## Défauts connus (à décider)

Côtes en escalier du fond de l'accueil ; risées en chapelets, moutons en poussière vus de loin ; un pan de ciel plus sombre à
angles droits parfois visible au crépuscule en 1080 carré (non revu en 1280 × 960, à surveiller) ; `cine3d.js` non minifié.
Rien mesuré sur un vrai téléphone ni sur un GPU Intel. Les lumières d'un village à flanc de morne (posées à 40 m) peuvent
être voilées par son relief.

## Vérifier

`python3 -m unittest tests.test_itineraire_page` (site/) ; `python3 -m unittest tests.test_relief tests.test_points_au_large`
(etl/). À l'écran : Chrome sans écran rend WebGL2 et la carte sur le GPU de ce Mac (outil de capture par le protocole de
débogage, voir la mémoire « Headless WebGL capture ») ; la page Itinéraire en démonstration (sans Supabase) se calcule sans
compte.
