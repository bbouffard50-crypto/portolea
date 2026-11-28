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
- **Relief** (`etl/relief.py`, Terrain Tiles d'AWS, attribution page Crédits) : `site/assets/carte/relief-mer.pmtiles`
  (zooms 0-8, profondeurs lissées, terre à 0 m) et `relief-terre.pmtiles` (zooms 5-10 autour des escales, mer à 0 m, aiguilles
  retirées), 11 Mo chacun, hors Git, publiés avec les fonds par `etl/binaires.py`. Servis par un protocole `relief://` à part
  du `pmtiles://` du fond ; le TileJSON rendu par la bibliothèque pmtiles doit être réécrit vers `relief://`. Défaut de
  MapLibre contourné : avec le terrain, les textures drapées ne sont pas refaites quand la couleur de la mer arrive après le
  relief (zones de mer pâle à bords droits) ; la page bascule l'opacité de `relief-mer` à chaque rafale de tuiles.
- **Points au large** (`etl/points_au_large.py`) : le pion, grossi pour se lire (≈ 7 km au zoom 10,2), mouillerait sur la
  terre au nœud réel d'un port. Chaque nœud du graphe trop près de la terre dessinée a son point d'eau dégagé de 5 km, et les
  arêtes qui touchent la terre un détour. `site/contenu/itineraire-large.json`, recalculé par le build quand le graphe change
  (clé = empreinte des nœuds et arêtes ; ≈ 75 s sur 8 cœurs, Pillow requis) ; sinon la page compare le nombre de nœuds et garde
  la 2D.

## Déterminisme

Une image ne dépend que du temps et de l'état passé à la scène : c'est ce qui permettra un jour d'encoder une vidéo image par
image dans le navigateur (film souvenir, étude du 27/11, « pas maintenant » du fondateur). Ne pas introduire d'horloge, de
hasard ni d'état accumulé dans les modules.

## Défauts connus (V2)

Remarques du fondateur (28/11) : le bateau fait parfois des marches arrière ; il change de taille (grand, petit, grand) ;
les numéros des escales apparaissent et disparaissent ; la 3D des îlets et du relief est « bof » (zoom 10 ≈ 150 m par pixel :
îlets plats, Pitons peu reconnaissables ; un jeu au zoom 11 autour des escales serait à chiffrer) ; on ne sent pas l'heure
(matin, après-midi, nuit).
Revue du jury (28/11, beauté 7, performance 7, intégration 7,5 sur 10) : risées en taches d'encre et reflets en poussière ;
sillage en deux fils fins ; vent illisible sur une image fixe ; le nom d'un pays sur la voile en fin de voyage ; voiles
hissées au mouillage certains jours ; pion immobile sur une étape très courte en baie ; qualité adaptative trop optimiste sans
minuteur GPU (Safari, Firefox) ; `retirer()` pendant une perte du contexte ; poids au-dessus de la cible (60 Ko) ; rien mesuré
sur un vrai téléphone ni sur un GPU Intel.

## Vérifier

`python3 -m unittest tests.test_itineraire_page` (site/) ; `python3 -m unittest tests.test_relief tests.test_points_au_large`
(etl/). À l'écran : Chrome sans écran rend WebGL2 et la carte sur le GPU de ce Mac (outil de capture par le protocole de
débogage, voir la mémoire « Headless WebGL capture ») ; la page Itinéraire en démonstration (sans Supabase) se calcule sans
compte.
