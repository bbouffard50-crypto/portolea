> Archive du chantier du 27-28/11/2026 (contrat donné aux agents qui ont écrit les modules) : les chemins /private/tmp/… étaient ceux du dossier de travail ; les modules sont maintenant dans site/assets/cine3d/.

# Cinéma 3D — contrat commun des modules

## Le but

Portolea est un guide nautique des Antilles (site statique, budget 0 €, tout open source). Sa page « Itinéraire » compose une
croisière jour par jour ; le bouton « Dérouler le voyage » la rejoue en plein écran sur la carte du site (MapLibre GL JS 5.24,
fond Protomaps hébergé par le site, relief Terrarium) : la caméra suit le bateau d'escale en escale.

Le fondateur a vu la version actuelle (bateau = icône SVG à plat, mer immobile) et demande : « une animation qui déchire, un
mode bateau 3D […] un niveau parfait, que ce soit au niveau du bateau mais aussi de l'animation de la mer, du vent… très très
beau, mais optimisé, qui ne met pas 3 heures à se charger ».

On ajoute donc, **dans le contexte WebGL2 de la carte** (couches personnalisées MapLibre), quatre modules de dessin et une
scène qui les branche :

| dossier  | fichier livré | rôle |
|----------|---------------|------|
| `scene/`  | `scene.js`   | la colle : couches MapLibre, matrices, ordre de dessin, qualité, nettoyage |
| `bateau/` | `bateau.js`  | le bateau en 3D (catamaran, monocoque, bateau à moteur), ses voiles, son ombre |
| `mer/`    | `mer.js`     | la mer vivante en surimpression de la carte : houle, scintillement, risées, moutons, sillage |
| `vent/`   | `vent.js`    | le vent visible : filets d'air, ombres de nuages qui dérivent |
| `ciel/`   | `ciel.js`    | la lumière selon l'heure (`lumiere()`), le ciel au-dessus de l'horizon, l'étalonnage jour / crépuscule / nuit |

Racine de travail (servie par http://127.0.0.1:8040/) :
`/private/tmp/claude-501/-Users-benoitbouffard-Downloads-nootic/25ec9281-8a1f-4703-8a46-1d0b43b08c24/scratchpad/cine3d/`

## Direction artistique

- **Une maquette vivante, pas du photoréalisme** : une carte en relief qui s'anime, élégante, lumineuse, lisible. Les Antilles :
  mer du bleu profond au turquoise, sable clair, alizé d'est. Regarde `socle/essai.png` : c'est la carte réelle sur laquelle
  tout se pose (terre couleur sable avec ombrage du relief, mer colorée par la profondeur).
- **Le bateau est le héros** : il est grossi (pas à l'échelle : un « pion » de 80 à 140 px de long), toujours au centre, vu le
  plus souvent de trois quarts arrière et d'en haut (inclinaison de la caméra 55 à 78°), parfois à la verticale. Il doit se lire
  d'un coup d'œil à 90 px comme à 200 px : silhouette nette, voiles blanches, ombres douces, aucun crénelage.
- **Tout bouge doucement** : rien ne clignote, rien ne grouille. Le monde défile vite sous le bateau pendant une étape (jusqu'à
  4 longueurs de bateau par seconde, comme un accéléré) : les motifs doivent rester agréables à cette vitesse comme à l'arrêt.
- Couleurs de la marque : large `#0a5b7c`, lagon `#0a7872`, encre `#0d2331`, sable `#f1e7c9`, voiles `#fbfaf5`.
- Les couleurs sortent en sRGB direct (comme MapLibre), alpha **prémultiplié**.

## Contraintes dures

- **WebGL2 seulement** (GLSL ES 3.00). Aucune bibliothèque, aucun fichier téléchargé, aucune ressource réseau : géométrie et
  shaders procéduraux. De petites textures fabriquées en JS à la création sont permises (256 × 256 au plus, mipmaps permis).
- **Poids** : 16 Ko de source au plus par module (cible), 60 Ko pour le tout. Le fichier est chargé seulement au clic.
- **Fluidité** : 60 images/s à 1280 × 800 en densité 2 sur un GPU intégré de portable ; honorer `c.qualite` (voir plus bas).
- **Aucune allocation par image** (tableaux typés réutilisés), aucune lecture du GPU par image (`getParameter`, `readPixels`…)
  sauf nécessité dite dans le rapport.
- **Déterminisme** : l'image ne dépend que de `c`. Ni `Date.now()`, ni `performance.now()`, ni `Math.random()` au dessin ;
  l'aléa se tire une fois à la création, d'une graine fixe.
- **Style du code** : celui du site. IIFE, `'use strict'`, `var` et `function` (pas de fonctions fléchées, pas de `const`/`let`,
  pas de classes), noms et commentaires en français, commentaires rares qui disent le pourquoi. Exception : les shaders GLSL
  s'écrivent en littéraux gabarits (accents graves).
- Le réglage « réduire les animations » du système est traité par l'appelant (il ne charge pas la 3D).

## L'interface d'un module

```js
(function () {
  'use strict';
  window.portolea = window.portolea || {};
  window.portolea.cine3d = window.portolea.cine3d || {};
  window.portolea.cine3d.<nom> = {
    creer: function (gl) {            // gl : WebGL2RenderingContext, PARTAGÉ avec MapLibre
      // programmes, tampons, textures : une fois
      return {
        dessiner: function (c) { /* une passe, selon c.passe */ },
        liberer: function () { /* supprime toutes les ressources GL créées */ }
      };
    }
  };
})();
```

### Le contexte `c`, fourni à chaque `dessiner`

Repère local : **mètres**, `x` vers l'est, `y` vers le nord, `z` vers le haut ; `z = 0` est la surface de la mer. L'origine est
choisie par l'appelant, près du bateau, et se déplace avec lui.

| champ | sens |
|-------|------|
| `c.passe` | la passe demandée (chaîne) : `'mer'` ; `'bateau'` ; `'ombres'` puis `'filets'` (vent) ; `'ciel'` puis `'voile'` (ciel) |
| `c.mvp` | `Float32Array(16)`, colonnes d'abord : repère local (m) → espace de découpe |
| `c.mvpInverse` | `Float32Array(16)` : l'inverse, pour retrouver le rayon d'un pixel |
| `c.camera` | `[x, y, z]` : la caméra dans le repère local (m) |
| `c.origine` | `[X, Y]` : l'origine du repère local dans un repère monde fixe, en mètres (doubles JS). Sert à **ancrer les motifs au monde** : réduire modulo la période du motif **en JS** avant d'envoyer au shader |
| `c.vitesseMonde` | `[vx, vy]` m/s : vitesse du bateau dans le monde (le décor défile à cette vitesse) |
| `c.temps` | secondes : l'horloge de l'animation |
| `c.taille`, `c.dpr` | `[largeur, hauteur]` du tampon en pixels ; densité |
| `c.mpp` | mètres par pixel CSS au centre de l'écran (≈ 20 à 400 selon le zoom) |
| `c.echelle` | facteur de maquette : le bateau est dessiné `echelle` fois plus grand que nature (≈ 150 à 2 000) |
| `c.qualite` | 1 = tout ; 0,5 = allégé (moins d'octaves, moins de particules) ; 0 = minimum. L'appelant la baisse si l'image dépasse 24 ms |
| `c.soleil` | `{ dir: [x,y,z] unitaire vers le soleil (la lune, la nuit), couleur: [r,g,b], ambiante: [r,g,b], nuit: 0 (jour) → 1 (nuit), elevation, azimut (degrés), ciel: { zenith: [r,g,b], horizon: [r,g,b] } }` |
| `c.vent` | `{ dir: degrés d'où VIENT le vent (90 = vent d'est), force: nœuds }` |
| `c.bateau` | `{ x, y (m, repère local), cap (degrés, 0 = nord, sens des aiguilles), type: 'cata' \| 'mono' \| 'moteur', longueur (m réels, ≈ 12,8), echelle, vitesse (nœuds), moteur (voiles affalées), auPort (à l'arrêt, voiles affalées) }` |
| `c.sillage`, `c.sillageN` | `Float32Array [x, y, âge, …]` : positions passées du bateau (m, repère local ; âge en secondes), de la plus récente à la plus ancienne, 48 points au plus ; `sillageN` = nombre de points valides (0 à l'arrêt) |
| `c.heure` | heure locale décimale (information) |

Longueur du bateau **à l'écran**, en mètres du repère : `c.bateau.longueur * c.bateau.echelle`. Le sillage, l'écume d'étrave,
l'ombre portée se règlent sur cette longueur visuelle, pas sur les mètres réels.

### Règles GL (le contexte est celui de la carte)

- `dessiner` pose **tout** l'état dont il a besoin (programme, VAO, mélange, profondeur, faces) et ne suppose rien de l'état
  trouvé. Mélange de MapLibre : `gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA)` (prémultiplié).
- À la sortie : `gl.bindVertexArray(null)`, `gl.bindBuffer(gl.ARRAY_BUFFER, null)`, unité de texture active remise à
  `TEXTURE0`, `gl.pixelStorei` remis comme trouvé si touché à la création.
- Jamais de `gl.clear` sur le tampon de la carte, jamais de changement de `viewport` ou de tampon lié **sans le rétablir**.
  Un module peut dessiner dans son propre tampon (FBO) s'il rétablit ensuite la liaison et le viewport d'avant.
- Le contexte de la carte **n'a pas d'anticrénelage** (`antialias: false`) : chaque module soigne ses bords lui-même (FBO
  multi-échantillonné puis recopie, bords en dégradé d'alpha, dérivées d'écran…).
- Pas d'extension obligatoire. Perte de contexte : `liberer` puis `creer` suffisent à repartir.

## Les maquettes (une par dossier)

Chaque dossier a un `index.html` autonome qui charge `../commun/harnais.js` (le kit : lis son en-tête) puis le module. Le kit
fournit le contexte `c`, les caméras communes (`?cam=arriere|haut|rasant|travers|face|large|proche`), le décor (mer en dégradé
de profondeur, îles de sable, brume, ciel provisoire), le voyage (le bateau avance en serpentant), la boucle (`?t=3.5` rend
cette image exacte ; sans `t`, l'animation tourne) et le chronomètre (`?mesure=1`). `commun/essai.html` est un exemple complet
(une boîte éclairée) : pars de lui. Le kit ne doit pas être modifié ; s'il te manque quelque chose, fais-le dans ta maquette
et dis-le dans ton rapport.

## Les outils

- **Serveur** : http://127.0.0.1:8040/ sert la racine de travail. Ne l'arrête pas. S'il ne répond plus :
  `cd <racine> && (python3 -m http.server 8040 --bind 127.0.0.1 >/dev/null 2>&1 &)`.
- **Capture** (Chrome sans écran, GPU réel, WebGL2) :
  `node <racine>/outils/capture.mjs --url "http://127.0.0.1:8040/<dossier>/index.html?t=3&cam=arriere" --out <racine>/<dossier>/captures/nom.png --w 1280 --h 800 [--dpr 2] [--images t=0,t=2,t=4]`
  Elle attend `document.body.dataset.pret === '1'`, écrit le PNG et **affiche les erreurs de la console de la page**
  (compilation de shader, exceptions, erreurs GL). Regarde ensuite le PNG avec l'outil Read : c'est ton œil. Capture souvent,
  sous plusieurs caméras, heures et temps ; ne déclare rien « beau » sans l'avoir vu.
- **La carte réelle** : `socle/carte.html` (MapLibre du site + fond + relief ; `?lng=&lat=&zoom=&pitch=&cap=` ; crochet
  `window.apresCarte(carte)`). Les fichiers du site sont sous `/assets/` (liens vers le site construit).
- Le projet lui-même est en **lecture seule** : `/Users/benoitbouffard/Downloads/nootic/` (code du mode cinéma actuel :
  `site/assets/itineraire-page.js`, fonctions `ouvrirCinema`, `placerCinema`, `avancer`, `relief`, `border` ; MapLibre :
  `site/assets/vendor/maplibre-gl@5.24.0/dist/maplibre-gl.js`).

## Interdits

- N'écris **que** dans ton dossier `<racine>/<ton module>/`. Rien dans le projet, rien dans les autres dossiers, rien dans `commun/`.
- Aucun téléchargement, aucune installation (`npm`, `pip`, `brew`…), aucun accès réseau hors 127.0.0.1.
- Aucune commande git qui écrit. N'arrête aucun processus que tu n'as pas lancé toi-même.

## Addendum de l'orchestrateur (27/11, 22 h) — relief : un défaut de MapLibre et sa parade, le relief de toute la zone

**Mer « laiteuse » en grandes zones à bords droits** (vue par la critique de la scène : « un chargement sur deux à quatre ») :
ce n'est ni un module ni la donnée. Avec le relief 3D (`setTerrain`), MapLibre peint les couches drapées dans une texture par
tuile de terrain ; quand les tuiles de la couche `color-relief` (couleur de la mer selon la profondeur) arrivent APRÈS celles du
terrain, la texture n'est jamais refaite : ces tuiles de terrain gardent une mer pâle, délimitée par leurs bords. Preuve :
même vue chargée à fond, puis `carte.setPaintProperty('relief-mer', 'color-relief-opacity', 0.999)` puis `1` → les zones
disparaissent et la mer retrouve son bleu profond. **Parade à appliquer partout où l'on monte la carte** (socle, scène,
ensemble, et dans le mode d'emploi) : à chaque `sourcedata` de la source `relief-mer` portant une tuile (`e.tile`), après un
court délai regroupé (≈ 250 ms, une seule fois par rafale), basculer `color-relief-opacity` de `1` à `0.999` (ou l'inverse) —
le changement de peinture force MapLibre à refaire les textures drapées. Ne jugez plus la couleur de la mer sans cette parade.

**Relief de toute la zone** (de Miami au Venezuela, 705 escales), prêt dans `/relief-zone/` (servi aussi par 8040) :
`relief-mer.pmtiles` (11 Mo, Terrarium en WebP, zooms 0-8, la terre à 0 m, fonds lissés) et `relief-terre.pmtiles` (11 Mo,
zooms 5-10 autour des escales, la mer à 0 m, aiguilles de la donnée source retirées). Le site les servira par un protocole
« relief:// » distinct du « pmtiles:// » du fond de carte. Piège : le TileJSON que rend la bibliothèque pmtiles contient des
adresses « pmtiles://… » ; il faut les réécrire en « relief://… », sinon les tuiles partent vers le gestionnaire du fond, qui
ne les connaît pas, et restent « en chargement » pour toujours (terrain incomplet, carte jamais au repos). Hors des escales,
une tuile absente de `relief-terre` doit valoir une tuile plate (0 m) et non une erreur. Recette complète et éprouvée :
`/private/tmp/claude-501/-Users-benoitbouffard-Downloads-nootic/25ec9281-8a1f-4703-8a46-1d0b43b08c24/scratchpad/relief-essai/index.html`
(servie par un serveur à plages d'octets sur http://127.0.0.1:8041/). La source `relief-mer` a `maxzoom: 8` ; la rampe de couleur
donne au niveau 0 m la couleur des hauts-fonds (`0, '#a8e7e0'`), plus de transparent.

## Addendum de l'orchestrateur (27/11, 22 h 50) — le même moteur servira au « film souvenir »

Le fondateur veut aussi vendre, après la croisière, un **film souvenir** : la vidéo 3D du voyage réellement fait, que le client
partage sur les réseaux (format vertical 9:16, 1080 × 1920, 30 à 60 s). La vidéo sera calculée **dans le navigateur du client**,
image par image, à cadence fixe (30 ou 60 images/s), quelle que soit la vitesse de son appareil. Pour ne rien fermer :
- **Déterminisme absolu** : une image ne dépend que de `c` (dont `c.temps`), jamais de l'horloge, d'une durée d'image mesurée
  ni d'un état accumulé d'une image à l'autre. Tout lissage (caméra, ferlage, qualité adaptative) doit pouvoir être **coupé**
  ou recalculé depuis `temps` ; `scene.regler({ temps })` doit suffire à rendre l'image exacte de cet instant.
- **Taille quelconque** : la scène doit rendre à une taille de tampon fixée (ex. 1080 × 1920, densité 1) sans supposer la
  taille de la fenêtre ; `c.qualite` doit pouvoir être **forcée à 1** (pas d'adaptation pendant un export).
- **Aucun effet qui dépend de l'écran réel** (dpr de l'appareil, vignettage calé sur la fenêtre…) sans passer par `c.taille`.
Ne développez pas le film maintenant ; gardez seulement ces portes ouvertes, et signalez dans RAPPORT.md ce qui les fermerait.
