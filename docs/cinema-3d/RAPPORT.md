> Archive du chantier du 27-28/11/2026 : les chemins /private/tmp/… et ensemble/ étaient ceux du dossier de travail ; les modules sont maintenant dans site/assets/cine3d/, le branchement dans site/assets/itineraire-page.js (D086).

# Ensemble du cinéma 3D : rapport de l'assembleur (retouche 3, après le 2e jury)

## Ce qui est livré

| fichier | rôle |
|---|---|
| `cine3d.js` | ciel, mer, vent, bateau, scène, concaténés dans cet ordre par `assembler.sh` (145 501 octets) |
| `cine3d.min.js` | **le fichier à mettre en ligne** : le même, minifié et **renommé** par `minifier.js` (84 987 octets, 33 183 octets en gzip ; même image que les cinq modules, à l’écart près de deux chargements) |
| `ciel.js`, `mer.js`, `vent.js`, `bateau.js`, `scene.js` | mes copies retouchées (les dossiers des modules n'ont pas été touchés) ; `essais/r2/` = la version jugée au 2e tour |
| `large.py` | **nouveau** : les points « au large » du graphe de navigation (ETL déterministe, bibliothèque standard + Pillow) |
| `banc/` | **nouveau** : le banc d'intégration sur la **vraie** page Itinéraire et le **vrai** moteur (repris du juré) : `brancher.py`, `scenarios.py`, `lancer.sh`, `pilote.mjs`, `relief.js` et `code-3d.js` (les blocs du mode d'emploi), `itineraire-large.json`, `journaux/`, `captures/` |
| `index.html` | la démonstration : carte réelle, relief de toute la zone, voyage Le Marin → Bequia en 60 s |
| `MODE-D-EMPLOI.md` | pour brancher le cinéma dans `itineraire-page.js` ; `verifier.py` contrôle que ses blocs sont ceux du banc et que le banc s'applique |
| `r3/` | captures de cette retouche (planches) ; `mesures3/` : mesures de cette retouche |
| `integration/` | l'ancien banc (programme écrit à la main) : **remplacé par `banc/`**, gardé pour mémoire |

**Servir par 8042** (`outils/serveur_plages.py`, plages d'octets pour les PMTiles du relief) :
`http://127.0.0.1:8042/ensemble/index.html`, `…/ensemble/banc/page.html?depart=/fr/martinique/cote-sud/le-marin-port-de-plaisance/`.

## Retouche 3 : les avis du jury, un par un

### Jury intégration (5/10)

| défaut | fait (avant → après) | preuve |
|---|---|---|
| **Bloquant.** Le pion part et mouille sur la terre (les vraies traces commencent et finissent sur les ports) et traverse la presqu'île sur les étapes courtes | **Points au large** : `large.py` (ETL déterministe) lit la terre dessinée (couche `earth` de `antilles.pmtiles`, zoom 7, décodée sans dépendance), et pour chaque nœud du graphe à moins de 5 km de la terre cherche le point d'eau le plus proche, joint par l'eau, dégagé de 5 km (à défaut le plus dégagé) ; pour chaque arête qui touche la terre ou passe à moins de ≈ 3 km d'un cap, des points de passage par l'eau. Sur le graphe du site (4 359 nœuds, 11 407 arêtes) : 4 266 nœuds déplacés (76 n'atteignent pas 5 km, dans les passes serrées), 1 768 arêtes détournées ; les arêtes qui touchent la terre dessinée passent de **2 993 à 114**. 1 min 14 s sur 8 cœurs, résultat identique à l'octet avec 3 cœurs ; 115 Ko (40 Ko en gzip), chargé au clic avec la 3D. `jour3d` remplace chaque nœud de la trace par son point au large et insère les détours ; un jour sur place, au large de l'escale de la nuit. Les deux bouts au même point (Le Marin → Sainte-Anne) : le pion reste, voiles hautes. Le pion se règle sur le dégagement (15 px d'eau, 70 px au plus petit). §5 et §7 du mode d'emploi corrigés | `banc/journaux/marin.txt` (nœuds extrêmes = ports, pion au large) ; `banc/degagements.py` : les 47 positions du pion relevées dans les scénarios (aller-retour, aller simple, traversée, téléphone, entrée) sont à **4,2 km au moins** de la terre dessinée (le jury : 0,00 km, sur le port) ; `banc/captures/a-*.png`, planche `banc/captures/planche-marin.png` |
| **Bloquant.** Traversée de plusieurs jours : pion téléporté, figé à l'arrivée | `jour3d` prend la trace de la traversée (`m.etape`, `passage(x)`) et les parts du jour (`s.de`, `s.a`) | `banc/journaux/traversee.txt` : Le Marin → Princess Margaret Bay en 3 nuits, navigation de nuit permise (jour 2 `nuit_en_mer` de 93 milles, jour 3 `repos` après la nuit en mer) : le pion descend de 14,31° à 13,70° N le jour 2, de 13,70° à 13,04° N le jour 3, puis mouille au large de Bequia ; ni saut ni pion figé (16 relevés) ; `banc/captures/c-trav-*.png` |
| **Important.** Jour sur place atteint par un saut : pion au mauvais endroit ; « Revoir » sur un aller simple : Le Marin affiché sur Sainte-Lucie | Branche sur place sans état hérité : au large de l'escale de la nuit (du départ le jour 0) | `marin.txt` : saut au jour 4 → pion au large de Rodney Bay ; `simple.txt` : Revoir → jour 1, pion au large du Marin (−60,9398 ; 14,4174) |
| **Important.** L'abandon n'est pas définitif | `abandon3d` pose `cine.sans3d` ; `entrer3d` ne recrée plus la scène jusqu'au prochain voyage | `pertes.txt` : après la 2e perte, 2D (`scene: false`, `sans3d: true`) ; clic de frise : 2D ; Quitter puis un nouveau voyage : 3D de nouveau. Le bandeau dit « Jour 3 Cap sur Rodney Bay » avec x = 2 (plus de décalage) ; `panne.txt` : bateau en panne → 2D au pion, clic de frise → 2D |
| **Important.** Mode d'emploi vérifié sur un programme inventé | Le banc du juré, repris et étendu : `banc/brancher.py` applique les §4 à §6 au vrai `itineraire-page.js` (chaque ancre une fois), la vraie page `dist` sert de support, `banc/lancer.sh` joue 9 scénarios (aller-retour Le Marin, aller simple, traversée de nuit, saut de frise, Revoir, deux pertes, `creer` qui lève, panne, téléphone, sans WebGL2, entrée) ; `verifier.py` vérifie que les blocs du mode d'emploi sont ceux du banc | `banc/journaux/*.txt` |
| Mineur. `creer` qui lève à mi-chemin laisse la carte mutilée | Tout ce qui retouche la carte est dans un `try` ; l'échec appelle `defaire()` (le même que `retirer`) et rend `null` | `creer.txt` : après l'échec, couches `water` à leur place (16, 17), aucune couche `cine3d`, `shaderSource` intact, densité et pitch max rétablis ; le clic de frise suivant reste en 2D |
| Mineur. Deux assertions du test oubliées, emplacement du §5 | §1 : les trois assertions à réécrire, le §5 « juste avant `function ouvrirCinema` » | `MODE-D-EMPLOI.md` |
| Mineur. Étiquette qui flotte au téléphone | `regler` rend la longueur du pion (px) ; l'étiquette se pose à `1,5 × px × sin(inclinaison)/sin(66°)` | `tel.txt` : à 390 × 844 (densité 3), la scène réduit le pion à 86 px (22 % du petit côté) : l'étiquette se pose à 129 px au-dessus de l'ancre (1,5 × 86), sur le mât (le jury : 165 px, 40 px trop haut) ; `g-tel-*.png` |
| Mineur. Repères cachés par la distance au sol ; `animation: none` | Recouvrement à l'écran (`carte.project`, rectangle coque + mât), une image sur quatre ; règle CSS sans `animation` | `marin.txt` (`sous`) |
| Mineur. Bandeau resté sur la veille après une perte | En tête d'`avancer` : rien tant que le style se recharge ; le `try` de la boucle reste en filet | `pertes.txt` |
| Mineur. Première image 3D trouée | La 3D n'entre qu'une fois les tuiles de la vue chargées (1 s au plus) | `banc/captures/i-entree-*.png` |
| Mineur. `relief()` sans garde WebGL2 | `relief()` rend faux sans `WebGL2RenderingContext` | `sanswebgl2.txt` : 2D, aucune couche `color-relief` ; les erreurs GL du journal paraissent aussi sans ouvrir le cinéma (`sanswebgl2-temoin.txt`) : elles viennent du retrait de la classe en cours de page (MapLibre se croit en WebGL1) |

### Jury beauté (6,5/10)

| défaut | fait | preuve |
|---|---|---|
| **Bloquant.** Bateau sur la terre sur un quart du film | Route de la démo refaite avec `large.py` : chaque point à 6 km, chaque segment à **5,1 km au moins** de la terre dessinée (contre 1,1 km avant), deux détours (au sud de Sainte-Lucie, à l'ouest de Saint-Vincent). Règle générale, pour le site : les points au large du graphe et la taille du pion réglée sur le dégagement (bande d'eau de 15 px, pion de 70 px au plus petit) ; au mouillage, l'étrave en travers de la direction de l'escale (la côte de côté, jamais derrière la coque) | `r3/planche-film.png` (t = 0 à 63) ; `large.py --points` |
| Image d'ouverture laide (zoom 11, côte en scie au premier plan) | Zoom 10,2 aux escales (le pion passe à 80 px pour l'approche) ; au départ, la caméra regarde la terre depuis le large (trois quarts avant, la Martinique dans le haut de l'image) puis passe derrière le bateau en 6 s | `r3/f0.png`, `f1.png`, `f3.png`, `f6.png` |
| Mer en bruit procédural (marbrure, agate) | Trois trains de houle analytiques orientés par le vent (cap du vent, +17°, −24°), longueur d'onde 0,33 à 0,52 pion, phases ancrées au monde ; la texture n'est plus qu'un bruit fin (0,4) ; déformation 0,7 → 0,15 ; dispersion des ondes 21° → 11°, crêtes étirées 3:1 ; détail tenu autour du bateau (1 à 2,4 pions, 10 % au-delà) ; **hauts-fonds** : la mer lit la carte peinte (recopie à 1 px CSS) et y tombe au tiers ; soleil bas : relief de la mer réduit de 45 % | `r3/crop-t30.png`, `r3/p-doree-haut.png` |
| Vent illisible (filets en rayures, moutons en grains) | **Filets supprimés** (l'avis le permet) ; moutons en virgules le long des crêtes, la pointe ramenée au vent, la crête blanche visible 1,4 à 2,5 s puis une écume qui s’efface ; atténués loin du bateau. La houle orientée et la dérive des ombres disent le vent | `r3/crop-t30.png` (virgules à droite du bateau), `r3/haut.png` |
| Lumière du soir terne | Le voile du soir coupe moins le bleu (gain à 6° : 1 ; 0,91 ; 0,86 → 1 ; 0,95 ; 0,92), le brouillard commence plus loin au soir et au matin (`fog-ground-blend` 0,4 → 0,65), reflet doré vers l'astre sur la mer (et lueur de lune la nuit), horizon du couchant orange-or, aube rose et bleue ; la démo arrive à 17 h 10 (soleil à ≈ 10°) | `r3/planche-heures.png` (6 h 12, midi, 17 h 12, 17 h 54, 22 h) |
| Sillage forcé (jet-ski, traits de BD, V tordu) | Voilier : écume de coque à moitié, éteinte en 1,2 longueur, blanc franc au tableau seulement ; moteur inchangé ; stries deux fois plus larges (rien sous 2 px) ; moustache d'étrave plus franche ; bras du V droits, symétriques, sans crêtes de Kelvin, effacés par la distance et l'âge ; masqués sur la terre | `r3/crop-t30.png`, `r3/haut.png` (V ouvert, les deux bras) |
| Mineur. Ombres de nuages comme des fosses | Neutres et plus légères (6 % au plus au lieu de 13 % en rouge), pénombre élargie (0,09 → 0,14) | `r3/f18.png` à `f45.png` |
| Mineur. Génois roulé en bâton noir ; panneaux solaires trop sombres | Toile (génois roulé, bande anti-UV, taud) gris-bleu moyen (0,36 ; 0,44 ; 0,53) ; panneaux bleu-gris (0,25 ; 0,31 ; 0,41), reflet du ciel gardé | `r3/cmp-bateau.png` |
| Mineur. Nuit : feux invisibles | Halo des feux élargi (0,1 → 0,16 longueur de pion, terme large 0,45 → 0,7) ; lueur de lune sur la mer du côté de la lune | `r3/cmp-nuit.png` |
| Mineur. Défauts du relief (traits, anneaux) | Non : données du socle (voir Demandes) | — |

### Jury performance et robustesse (7/10)

| défaut | fait | preuve |
|---|---|---|
| **Parade en aller-retour** (deux repeintes de toute la pile par rafale) | Une bascule par rafale (1 ↔ 0,999), 700 ms après la première tuile, quand la source n'a plus de tuile en route (3 s au plus) ; images fixes : 1 posé à la fin. Mode d'emploi, démo | `mesures3/film.txt` : 70 s de film réel en 1280 × 800 d2, même machine : textures du relief repeintes **295 contre 924** pour la version jugée, aucune seconde à plus de 30 (version jugée : 11), pire seconde 24 (99) |
| **Mer sous la terre : pile drapée coupée en deux, réserve doublée** | La mer passe **après toutes les couches drapées** et ne peint rien sur la terre : elle lit la carte déjà peinte (recopie réduite par `blitFramebuffer`, une par image) et reconnaît la terre à sa couleur, brouillard de MapLibre ôté ; le sillage aussi. Une seule pile ; plus de retouche du shader du relief ni de déplacement des couches `water`. Réserve bornée à 64, 32 sur petit écran ou tactile, sans plancher de 30 | `mesures3/matrice.txt` : réserve du relief (textures de 8 Mio) **21 contre 19** pour la carte seule en 1280 × 800 d2 (version jugée : 40), **32 contre 30** en 1920 × 1080 (60), **16 contre 14** au téléphone (30) : 1,07 à 1,14 fois la carte seule (cible du jury : 1,2) ; `r3/cmp-pile.png`, `r3/cmp-rasant.png` (une pile contre deux : même image) |
| **Sans minuteur, une cadence bridée à 30 i/s prise pour un GPU débordé** | 3 s sans juger au début ; une baisse sans gain au bout d'1 s (coût > 95 % d'avant) est défaite aussitôt, et plus rien ne baisse tant que la cadence ne change pas | `mesures3/qualite-e.txt` : qualité 1 → 0,5 à 4,0 s, revenue à 1 à 5,1 s, puis stable 120 s, densité 1,5 gardée (le jury : dégradée de 1,1 à 14,1 s, creux à 41 et 106 s) |
| **Poids** | `minifier.js` renomme les variables locales (analyse des portées ES5, sans dépendance) : `cine3d.min.js` 98 732 → **84 987 octets**, 36 549 → **33 183 en gzip** (avec le retrait des filets : vent.js 17 426 → 10 405) | `assembler.sh` ; image du fichier minifié contre les cinq modules : 0 pixel à t = 24 (`r3/cmp-mod.png`, `cmp-min.png`) ; à t = 30, 2 à 4 pixels sur un million, l'écart qu'ont deux chargements du même fichier (`r3/unique-t30*.png`, `mod-t30*.png`) |
| Mineur. Création synchrone | Non fait (voir « Avis suivis en partie ») | — |
| Mineur. Allocations | `Math.hypot` → `Math.sqrt` (bateau, ciel), doubles de fermeture du vent dans un `Float64Array`, filets retirés | `mesures3/alloc.txt` : même Chrome, octets par appel, livrée contre jugée : ombres 108 contre 204, bateau 1 684 contre 1 840, ciel 252 contre 288, voile 804 contre 840, `regler` 116 à 128 dans les deux ; la mer 1 464 contre 1 320 (trois trains de houle de plus ; une fermeture qui faisait allouer chaque nombre de `dessiner` a été sortie). Les valeurs absolues diffèrent de celles du jury (autre version de Chrome) : seule la comparaison sur la même machine compte |
| Mineur. Remontée lente | Un palier par 1,2 s de calme, appliqué tout de suite ; d'un coup au palier d'avant si le coût tombe sous la moitié du seuil bas | `mesures3/qualite-a.txt`, `qualite-d.txt` : surcharge jusqu'à 12 s avec minuteur : **qualité 1 et densité 2 revenues 2 à 6 s après la fin de la surcharge** (13,9 s d'un coup sur une machine calme, 17,7 s palier par palier sous une charge de 8 à 16 ; le jury : 46,7 s), plus rien ensuite en 75 s ; sans minuteur, qualité 1 stable dès 17,4 à 17,6 s (le jury : 46,1 s). Palier trop lourd à la qualité 1 (`qualite-b.txt`) : un aller-retour, puis plancher pendant 2 min |
| Mineur. Passe du bateau chère | Carte d'ombre et masque 1024² → 512² (image identique à l'œil) | `r3/cmp-ombre.png` ; `mesures3/divers.txt` : en 1280 × 800 d2 (tampon 1920 × 1200), bateau 1,31 ms contre 1,37 pour la version jugée (même machine) ; la mer, elle, coûte plus cher (1,44 contre 0,50 ms : recopie de la carte et passe plein écran), mais l'image entière coûte moins (3,42 contre 4,35 ms de GPU) : la deuxième pile drapée n'est plus peinte |
| Mineur. Densité bridée à 1,5 dès l'entrée | Avec minuteur sur écran à souris : `min(densité, 2)`, et un palier 1,5 avant 1 dans la qualité automatique ; 1,5 sans minuteur ou au tactile | `qualite-a.txt` (2 → 1,5 → 1 → 1,5 → 2) |
| Mineur. Avertissement `cannot calculate elevation…` | Vient du relief (zoom 10) sous un fond au zoom 7, présent carte seule ; la page actuelle du site, sans relief, ne l'a pas. Noté au § 9 du mode d'emploi | `?scene=0` |

### Avis suivis en partie, et pourquoi

- **Poids à 60 Ko (contrainte du contrat).** Le renommage des variables locales et le retrait des filets font passer le fichier
  minifié de 99 à 85 Ko (gzip : 37 → 33 Ko). Le reste est fait des noms de l'API WebGL et des propriétés (non
  renommables sans casser le contrat des modules), du GLSL (21 Ko : ses noms locaux ne se renomment qu'en connaissant l'assemblage
  des programmes) et de la fabrique du bateau (33 Ko minifiée, dont 25 de JS : une géométrie paramétrée unique la diviserait par
  deux, mais c'est refaire le pion que le jury beauté met en tête de ses points forts). Je propose au fondateur de retenir le poids
  transféré (33 Ko en gzip, chargé au clic, ≈ 0,1 s en 4G) comme cible, à consigner dans `docs/DECISIONS.md` (le projet est en
  lecture seule pour moi).
- **Création asynchrone (`KHR_parallel_shader_compile`).** Non faite : elle demande que la scène garde la 2D tant que le bateau n'est
  pas prêt, donc un état « en préparation » dans les cinq modules et la page. Mineur pour le jury (150 à 220 ms de gel au clic sur
  M5) ; c'est la prochaine retouche de performance.
- **Passe « avant » (`prerender`) pour le bateau et la mer.** Non faite : seule la taille des cartes d'ombre et du masque est
  réduite (1024² → 512²). Déplacer leurs rendus hors de la passe principale touche l'ordre de toute la scène.
- **Grand-voile vue d'en haut en « flocon »** : pas reprise (géométrie du bateau).
- **Nuit** : feux lisibles et lueur de lune sur la mer ; pas de contraste chaud/froid terre-mer ajouté (le voile de nuit est commun
  à toute la carte).
- **Plafond de la qualité sans minuteur.** Un navigateur bridé à 30 i/s et un GPU qui ne tient que 30 i/s se ressemblent sans
  minuteur : la scène essaie une baisse, la défait si elle ne gagne rien (1 s), puis n'essaie plus tant que la cadence ne change pas.
- **Pion vu devant une côte.** Quand la caméra, derrière le bateau, regarde vers la côte, la coque se dessine devant elle même à 5 km
  (en perspective, 5 km dans l'axe de la vue font une trentaine de pixels). La page l'évite au mouillage (étrave en travers de la
  direction de l'escale), pas pendant une approche de face ; il faudrait un dégagement de 10 km dans l'axe de la vue, ou un pion
  réduit, pour l'éviter partout.

## Mesures

Apple M5, Chrome sans écran, machine chargée par d'autres sessions (charge 3 à 5) : à lire en relatif. Méthode du jury
(`jury-perf-2`, recopiée dans `mesures3/`).

| cas | carte seule | carte + 3D | 3D à 1,5 (sans minuteur) | version jugée (1,5) |
|---|---|---|---|---|
| 1280 × 800, densité 2 | 1,54 ms GPU (2,19–2,31 ms/image) ; tampon 2560 × 1600 ; 19 textures | 2,04–2,08 ms GPU (3,26–3,69 ms/image) ; tampon 2560 × 1600 ; 21 textures | 1,80–2,11 ms GPU (2,49–2,54 ms/image) ; tampon 1920 × 1200 ; 21 textures | 1,70–1,72 ms GPU (2,96–3,12 ms/image) ; tampon 1920 × 1200 ; 40 textures |
| 1920 × 1080, densité 1 | 5,11 ms GPU (3,72 ms/image) ; tampon 1920 × 1080 ; 30 textures | 2,33 ms GPU (4,72 ms/image) ; tampon 1920 × 1080 ; 32 textures | — | 4,88 ms GPU (5,18 ms/image) ; tampon 1920 × 1080 ; 60 textures |
| 1920 × 1080, densité 2 | 2,50 ms GPU (3,74 ms/image) ; tampon 3840 × 2160 ; 30 textures | 3,99 ms GPU (6,50 ms/image) ; tampon 3840 × 2160 ; 32 textures | — | 3,23 ms GPU (5,92 ms/image) ; tampon 2880 × 1620 ; 60 textures |
| téléphone 375 × 812, densité 3 | 1,41 ms GPU (2,38 ms/image) ; tampon 1891 × 4096 ; 14 textures | 2,42 ms GPU (4,03 ms/image) ; tampon 1470 × 3183 ; 16 textures | — | 2,65 ms GPU (4,13 ms/image) ; tampon 1470 × 3183 ; 30 textures |

Temps GPU d'une image (requête `TIME_ELAPSED` autour de `redraw`, médiane de 60) et débit (N images puis `readPixels`), `mesures3/matrice.sh`.
Deux tours en 1280 × 800 pour donner l'écart d'une mesure à l'autre. La 3D coûte 0,3 à 0,6 ms de GPU de plus que la carte seule
en 1280 × 800 (densité 1,5 à 2). À densité égale (1,5), le GPU travaille un peu plus que pour la version jugée (1,80 à 2,11 ms
contre 1,70 : la mer lit la carte et passe en plein écran) mais l'image sort plus vite (2,5 contre 3,0 ms) et la réserve de
textures est divisée par deux. La ligne 1920 × 1080 d1 « carte seule » (5,1 ms de GPU) est une mesure prise pendant un chargement
de tuiles : à écarter.

- **Film réel** (`mesures3/film.txt`, 70 s, 1280 × 800 d2) : textures du relief repeintes 295 (version jugée 924) ; aucune seconde
  à plus de 30 (11). Chrome sans écran tourne ici à 30 i/s pour toutes les pages (machine chargée) : les « images longues » du
  relevé sont la cadence de la machine, pas la scène.
- **Qualité automatique** (`mesures3/qualite-*.txt`) : sans minuteur, bridé à 30 i/s : un essai à 4,0 s défait à 5,1 s, puis stable
  120 s (le jury : dégradée 13 s et deux creux de 8 s). Surcharge de 12 s avec minuteur : retour complet à 13,9 à 17,7 s (jury : 46,7 s).
  Sans minuteur : stable à pleine qualité dès 17,6 s (46,1 s). Palier trop lourd : un aller-retour, puis plancher 2 min.
- **Passes** (`mesures3/divers.txt`) : bateau 1,31 ms, mer 1,44 ms (recopie de la carte comprise), ombres 0,23, voile 0,04 en
  1280 × 800 à 1,5 ; qualité 0 : mer 0,54, bateau 0,61.
- **Allocations** (`mesures3/alloc.txt`) : voir le tableau du jury performance.
- **`retirer`** (`retirer.sh`) : la carte avant `creer` et après `retirer` : **6 pixels** sur 1 024 000 (densité 1) et 6 sur 4 096 000 (densité 2) diffèrent, à plat 0 (version jugée : 7 375 et 28 737). La parade bascule maintenant l'opacité du relief **sans transition** (`color-relief-opacity-transition` nulle, aussi au § 4) : avec la transition par défaut, la carte seule gardait en texture une image intermédiaire (un niveau d'écart sur 9 % des pixels).

## Poids

| fichier | version jugée | livré |
|---|---|---|
| `ciel.js` | 17 478 | 17 736 |
| `mer.js` | 26 611 | 30 620 |
| `vent.js` | 17 426 | 10 405 |
| `bateau.js` | 52 862 | 53 315 |
| `scene.js` | 31 711 | 33 182 |
| **`cine3d.js`** | 146 331 (51 473 en gzip) | **145 501 (50 952 en gzip)** |
| **`cine3d.min.js`** | 98 732 (36 549 en gzip) | **84 987 (33 183 en gzip)** |

## Les portes du film souvenir

- Toujours ouvertes : `etat.temps`, `etat.lisser: false`, `options.qualite` (qualité figée) ; nouveau : `options.densite` fige la
  densité. Les trains de houle et les moutons ne dépendent que de `c.temps` et de `c.origine`.
- **Ce qui les fermerait encore** : `c.vitesseMonde` et `c.derive` (appris d'un appel à l'autre), et, côté page, l'étrave lissée à
  90°/s : le film calculera le cap depuis la route plutôt que de rejouer la page.

## Limites

- **Poids** : 85 Ko minifié pour une cible de 60 Ko (voir plus haut).
- **Points au large** : calculés sur le fond au zoom 7 ; 76 nœuds n'atteignent pas 5 km (passes serrées : le pion s'y réduit,
  jusqu'à 70 px), 86 arêtes n'ont pas de chemin par l'eau dans leur fenêtre (lagons fermés au zoom 7) et 114 touchent encore la
  terre dessinée (contre 2 993). Les arêtes longues (traversées, jusqu'à 1 300 km) se détournent sur une trame réduite à 256 cases
  de côté. Le fichier pèse 115 Ko (40 Ko en gzip), chargé au clic avec la 3D ; le calcul prend 1 min 14 s sur
  8 cœurs (`LARGE_PROCESSUS`).
- **Création synchrone** ; **mesures** sur une machine chargée, sans GPU Intel.
- **Données du relief** : traits et anneaux de `relief-terre` / `relief-mer` (sud du Marin, Bequia, bancs du sud de Sainte-Lucie).
- **Fond de carte au zoom 7** : côtes en escalier au-delà du zoom 10,5 ; cadrage d'escale à 10,2.
- **Étiquettes du fond sur le pion** : un nom de pays peut passer sous le bateau (« SAINT-VINCENT-ET-LES-GRENADINES » à l'arrivée
  de la démo) ; MapLibre ne sait pas écarter un nom d'une zone de l'écran sans un symbole témoin, non fait.
- **Moteur** : la scène s'appuie sur des noms internes de MapLibre 5.24 (§ 9 du mode d'emploi), moins nombreux qu'au 2e tour (plus
  de retouche du shader du relief ni de `painter.cache`).
- L'essai « sans WebGL2 » du banc retire `WebGL2RenderingContext` après la création de la carte : MapLibre se croit alors en WebGL1 et
  écrit des erreurs GL qui ne viennent pas de la 3D (`relief()` refuse bien). À confirmer sur un vrai navigateur WebGL1.
- Les retouches restent dans mes copies : à reporter dans les dossiers des modules si elles sont retenues.

## Demandes

- **Site** : brancher selon `MODE-D-EMPLOI.md` : relief de toute la zone en ligne, `large.py` dans la construction des données
  (`itineraire_donnees.py`, fichier `itineraire-large.json` versionné), attributs `data-cine3d` et `data-large`, règle CSS, trois
  assertions du test à réécrire ; jouer `banc/lancer.sh` après chaque changement d'`itineraire-page.js`.
- **Socle et données** : lisser les raccords du relief (sud du Marin, Bequia, bancs de Sainte-Lucie) ; des archives d'île plus fines
  pour cadrer au-delà du zoom 10,5.
- **Fondateur** : trancher le poids (33 Ko en gzip au clic, contre 60 Ko non compressés au contrat).
- **Orchestrateur** : reporter les retouches dans les modules ; refaire les mesures sur une machine au repos et sur un GPU Intel.

## Retouches 1 et 2

Leur détail (avant, après, preuves) est dans `essais/RAPPORT-r2.md` ; la version jugée au 2e tour est dans `essais/r2/`.
