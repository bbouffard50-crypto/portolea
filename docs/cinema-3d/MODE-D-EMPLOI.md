> Archive du chantier du 27-28/11/2026 : les chemins /private/tmp/… et ensemble/ étaient ceux du dossier de travail ; les modules sont maintenant dans site/assets/cine3d/, le branchement dans site/assets/itineraire-page.js (D086).

# Brancher `cine3d.js` dans la page Itinéraire

Pour qui branche le cinéma 3D dans `site/assets/itineraire-page.js` (fonctions `relief`, `ouvrirCinema`, `aller`, `debutJour`,
`placerCinema`, `avancer`, `finCinema`, `quitterCinema`). **Ce mode d'emploi est vérifié sur la vraie page, avec le vrai moteur** :
`ensemble/banc/brancher.py` applique les § 4 à 6 mot pour mot à une copie du vrai `itineraire-page.js` et de `itineraire.css`, sur la
page Itinéraire construite (`dist`, sans Supabase) ; `banc/lancer.sh` y joue les programmes réels (aller-retour depuis Le Marin, aller
simple, traversée de nuit, saut de frise, Revoir, pertes du contexte, panne, téléphone, sans WebGL2) et les capture. `verifier.py`
contrôle que les deux blocs de code ci-dessous sont ceux du banc et que le banc s'applique. Preuves et mesures : `ensemble/RAPPORT.md`.

## 1. Préalables

- **Pas de 3D sans relief.** La mer 3D se pose sur la mer colorée par la profondeur (couche `color-relief`) : `scene.creer` rend
  `null` sans elle, et `charger3d` ne charge rien sans `cine.relief`. La mise en ligne du relief de toute la zone (§ 4) vient d'abord.
- **Les points au large** (`itineraire-large.json`, nouveau fichier de données). Le pion fait ≈ 7 km au zoom 10,2 : posé sur le nœud
  d'un port, il serait sur la terre. `ensemble/large.py` (bibliothèque standard + Pillow, déterministe) calcule, pour chaque nœud
  du graphe (`itineraire.json` → `noeuds`) à moins de 5 km de la terre **dessinée** (couche `earth` de `antilles.pmtiles`, zoom 7),
  le point d'eau le plus proche, joint par l'eau, dégagé de 5 km (à défaut, le plus dégagé des environs), et pour chaque arête
  (`aretes`) qui touche la terre ou passe à moins de ≈ 3 km d'un cap, ses points de passage par l'eau. À brancher dans
  `site/itineraire_donnees.py` (à côté de `itineraire.json`, même version) : `python3 large.py itineraire.json antilles.pmtiles
  itineraire-large.json` (1 min 14 s sur 8 cœurs, `LARGE_PROCESSUS=8` ; résultat identique quel que soit le nombre de cœurs), à
  ne refaire que si les nœuds ou le fond changent (empreinte des deux entrées → sortie gardée). Le fichier porte le nombre de nœuds (`nn`) : s'il ne correspond pas au
  graphe chargé, la page reste en 2D. Tests à placer dans `etl/tests/` : `ensemble/test_large.py` (un port dessiné dans la terre
  reçoit un point à 5 km au moins, joint par l'eau ; un détour ne touche pas la terre ; résultat déterministe).
- **Les fichiers.** `cine3d.min.js` dans `site/assets/`, `itineraire-large.json` à côté d'`itineraire.json`. Les chemins vont dans
  des attributs de la racine de la page, posés par `page_itineraire.py` (à côté de `data-fond`), **versionnés** (`?v={version}`) :
  `data-cine3d="/assets/cine3d.min.js?v=…"` et `data-large="/assets/itineraire-large.json?v=…"`, seulement si `data-relief` est posé.
- **Le relief** : `relief-mer.pmtiles` et `relief-terre.pmtiles` (`relief-zone/`, 11 Mo chacun) servis avec les plages d'octets
  (Cloudflare Pages le fait), et `zero.webp` (la tuile plate). `data-relief="/assets/relief/"` par exemple.
- **Une règle CSS** dans `itineraire.css` : `.i-cote--cinema .i-repere--sous-bateau { visibility: hidden; }` (`visibility` et non
  `opacity` : avec le relief, MapLibre pose l'opacité des marqueurs en style direct ; pas d'`animation: none`, qui relancerait
  l'animation `i-allume` des repères `--vu` en retombant).
- **Où mettre le code.** Le bloc du § 4 remplace l'actuelle `relief()` (avec `BORNES_RELIEF`) ; le bloc du § 5 va **juste avant
  `function ouvrirCinema`** (pas entre `relief()` et `tracer()` : il entrerait dans la tranche que teste `test_itineraire_page.py`).
- **`site/tests/test_itineraire_page.py`** : trois assertions de la tranche `relief` changent (l. 298-300) — `dem('brut', 9)` devient
  `dem('mer', 8)`, `'relief-terre', dem('terre')` devient `'relief-terre', dem('terre', 10)`, et `assertNotIn("data-relief", HTML)`
  devient : `data-cine3d` et `data-large` n'existent qu'avec `data-relief` et portent `?v=`. Ajouter : `relief()` refuse sans
  `WebGL2RenderingContext` ; `abandon3d` pose `cine.sans3d`.

## 2. Le fichier

`cine3d.js` contient les cinq modules dans l'ordre ciel, mer, vent, bateau, scène (145 Ko). `minifier.js` (sans dépendance,
déterministe) en fait `cine3d.min.js` : commentaires, retraits et espaces, et **renommage des variables locales** (jamais une
propriété, une clé d'objet, un nom global, un nom d'uniforme) : 85 Ko, 33 Ko en gzip, image identique au pixel près. Il s'installe
dans `window.portolea.cine3d` sans rien exécuter d'autre et se charge **au clic**, jamais avec la page.

## 3. L'API

```js
var scene = window.portolea.cine3d.scene.creer(carte, options);   // null : pas de WebGL2, pas de relief coloré, bateau refusé, exception
var px = scene.regler(etat);   // à chaque image, après carte.jumpTo ; rend la longueur du pion à cette image (px CSS)
scene.soleil();       // la lumière du moment (soleil.carte : pour setSky)
scene.pret();         // faux pendant le rechargement du style (perte du contexte) : ne pas appeler setSky alors
scene.retirer();      // rend la carte telle qu'avant creer, réserve de textures comprise
```

`creer` ne laisse jamais la carte à moitié retouchée : une exception en chemin (shader refusé, couche refusée…) défait tout ce qui
était fait et rend `null`.

`options` :

| clé | rôle |
|---|---|
| `dprMax` | densité de pixels au plus pendant le cinéma (défaut 2). La scène entre à `min(densité, 2)` avec un minuteur GPU sur un écran à souris, à 1,5 sans minuteur ou sur écran tactile ; la qualité automatique descend ensuite à 1,5 puis 1 si le GPU peine |
| `taillePx` | longueur du pion en px CSS (défaut 110). Sans `etat.taillePx`, la scène le réduit à 80 px au zoom 9 et en dessous |
| `abandon` | appelée si la scène se retire seule (deuxième perte du contexte WebGL, bateau en panne en route) : revenir au mode 2D |
| `sousLaTerre`, `qualite`, `densite`, `modules` | essais et film souvenir (l'ancienne mer sous cette couche, qualité figée, densité figée, modules de remplacement) |

`etat`, un objet réutilisé à chaque image (aucune allocation) :

| champ | quoi |
|---|---|
| `bateau.lng`, `bateau.lat`, `bateau.cap` | position, cap (degrés, 0 = nord) |
| `bateau.type` | `'cata'`, `'mono'` ou `'moteur'` (`moteur_lent`, `moteur_semi`, `moteur_rapide` → `'moteur'`) |
| `bateau.longueur` | m réels (12,8) |
| `bateau.vitesse` | nœuds (0 à l'arrêt et en pause) |
| `bateau.moteur`, `bateau.auPort` | voiles affalées ; à l'arrêt |
| `bateau.ferlage` | 0 → 1, ou `null` : la scène ferle en 3 s au moteur ou au port |
| `vent` | `{ dir: d'où il vient (°), force: nœuds }` ; la scène le lisse (8 s) |
| `heure`, `jour` | heure locale décimale, jour de l'année ; un saut d'heure se fond en 2,5 s (par le plus court chemin) |
| `sillage`, `sillageN` | `[[lng, lat, âge en s], …]` du plus récent au plus ancien, 48 au plus ; `sillageN` points valides (triplets réutilisés) |
| `taillePx` | le pion à cette image (la page le règle sur le dégagement du point au large, § 5) |
| `temps`, `pas`, `lisser` | **à omettre** en production (horloge réelle, durée d'image mesurée, lissages actifs). Le film souvenir passera `temps` et `lisser: false` : l'image ne dépend plus que de `etat` |

## 4. `relief()` : le relief de toute la zone

À la place de l'actuelle (tuiles `/dem/` du prototype, bornes `BORNES_RELIEF`). Recette éprouvée dans
`scratchpad/relief-essai/index.html` ; la parade de la mer laiteuse est celle de l'addendum du contrat, à une bascule par rafale.

```js
  /* Relief de toute la zone : deux archives PMTiles servies par un protocole « relief:// », à part du « pmtiles:// » du fond. */
  var BORNES_RELIEF = null, reliefProtocole = false;
  function relief() {
    var base = racine.getAttribute('data-relief');
    if (!base || !window.WebGL2RenderingContext) return false;   // la couche color-relief de MapLibre demande WebGL2
    if (carte.getSource('relief-mer')) return true;
    if (!reliefProtocole) {
      reliefProtocole = true;
      var archives = new pmtiles.Protocol(), zero = fetch(base + 'zero.webp').then(function (r) { return r.arrayBuffer(); });
      ['mer', 'terre'].forEach(function (j) { archives.add(new pmtiles.PMTiles(location.origin + base + 'relief-' + j + '.pmtiles')); });
      maplibregl.addProtocol('relief', function (r, abort) {
        return archives.tile(Object.assign({}, r, { url: r.url.replace('relief://', 'pmtiles://') }), abort).then(function (x) {
          // le TileJSON rendu par la bibliothèque pointe vers « pmtiles:// » (le fond) : sans réécriture, ces tuiles ne viennent jamais
          if (r.type === 'json') { x.data.tiles = x.data.tiles.map(function (t) { return t.replace('pmtiles://', 'relief://'); }); return x; }
          return x && x.data && x.data.byteLength ? x : zero.then(function (d) { return { data: d.slice(0) }; });   // hors des escales : 0 m
        });
      });
    }
    var dem = function (jeu, max) { return { type: 'raster-dem', url: 'relief://' + location.origin + base + 'relief-' + jeu + '.pmtiles', encoding: 'terrarium', tileSize: 256, maxzoom: max }; };
    carte.addSource('relief-mer', dem('mer', 8)); carte.addSource('relief-ombre', dem('terre', 10)); carte.addSource('relief-terre', dem('terre', 10));
    var ids = carte.getStyle().layers.map(function (l) { return l.id; }), sombre = getComputedStyle(racine).colorScheme === 'dark';
    var terre = ids.filter(function (id) { return id === 'earth'; })[0], eau = ids.filter(function (id) { return /^water/.test(id); })[0];
    // la parade bascule l'opacité (plus bas) : sans transition, sinon le relief garderait en texture une image intermédiaire
    carte.addLayer({ id: 'relief-mer', type: 'color-relief', source: 'relief-mer', paint: { 'color-relief-opacity': 1, 'color-relief-opacity-transition': { duration: 0, delay: 0 },
      'color-relief-color': ['interpolate', ['linear'], ['elevation'],
      -5000, sombre ? '#041a33' : '#0a3d73', -2000, sombre ? '#07294d' : '#11589a', -600, sombre ? '#0b3d63' : '#1f7cb8', -150, sombre ? '#0f5577' : '#36a3cc',
      -30, sombre ? '#167083' : '#5cc6d6', -6, sombre ? '#1b7f8b' : '#8adbd8', 0, sombre ? '#22909a' : '#a8e7e0'] } }, terre);
    carte.addLayer({ id: 'relief-ombre', type: 'hillshade', source: 'relief-ombre', paint: { 'hillshade-exaggeration': 0.55, 'hillshade-illumination-direction': 300,
      'hillshade-shadow-color': sombre ? '#000000' : '#5b4630', 'hillshade-highlight-color': sombre ? '#3a3a3a' : '#fffaf0', 'hillshade-accent-color': sombre ? '#111111' : '#6b5a44' } }, eau);
    // la mer laisse voir son fond, sans transition : sous le relief, une transition resterait figée dans les textures drapées
    ids.filter(function (id) { return /^water/.test(id) && carte.getLayer(id).type === 'fill'; }).forEach(function (id) {
      carte.setPaintProperty(id, 'fill-opacity-transition', { duration: 0, delay: 0 }); carte.setPaintProperty(id, 'fill-opacity', 0.15); });
    // Parade d'un défaut de MapLibre : quand les tuiles de couleur de la mer arrivent après celles du terrain, les textures drapées ne
    // sont pas refaites (mer pâle par dalles) ; un changement de peinture les y oblige. Une seule bascule par rafale (1 → 0,999, puis
    // 0,999 → 1 à la rafale suivante : chaque bascule repeint toute la pile drapée), 700 ms après sa première tuile, quand la source
    // n'a plus de tuile en route (3 s d'attente au plus).
    var refaire = null, bascule = 1, essais = 0;
    function parade() {
      refaire = null;
      try {
        if (!carte.getSource('relief-mer')) return;   // style en rechargement (perte du contexte) : les prochaines tuiles relanceront
        if (!carte.isSourceLoaded('relief-mer') && ++essais < 12) { refaire = setTimeout(parade, 250); return; }
        essais = 0; bascule = bascule === 1 ? 0.999 : 1;
        carte.setPaintProperty('relief-mer', 'color-relief-opacity', bascule);
      } catch (x) { /* style en rechargement (perte du contexte) */ }
    }
    carte.on('sourcedata', function (e) {
      if (e.sourceId === 'relief-mer' && e.tile && !refaire) refaire = setTimeout(parade, 700);
    });
    return true;
  }
```

## 5. Le code à ajouter (juste avant `function ouvrirCinema`)

```js
  /* ---- Cinéma 3D (cine3d.js) : chargement, entrée, sortie ---- */
  var CIEL = { 'sky-color': '#5fb4e6', 'horizon-color': '#e4f4fb', 'fog-color': '#e4f4fb', 'sky-horizon-blend': 0.6,
    'horizon-fog-blend': 0.7, 'fog-ground-blend': 0.4, 'atmosphere-blend': 0 };   // celui que pose ouvrirCinema
  var ZOOM3D = 10.2, PITCH3D = 66, TAILLE3D = 110, charge3d = null, large3d = null;
  // Thème sombre : la 3D éclaire la carte avec le ciel du moment ; terre, verts et relief y prennent leur palette claire (rétablie
  // en sortant). Les verts viennent du fond clair de basemaps, comme style() de carte.js.
  var CLAIR3D = [['earth', 'fill-color', '#f1e7c9'], ['relief-mer', 'color-relief-color', ['interpolate', ['linear'], ['elevation'], -5000, '#0a3d73', -2000, '#11589a', -600, '#1f7cb8',
    -150, '#36a3cc', -30, '#5cc6d6', -6, '#8adbd8', 0, '#a8e7e0']], ['relief-ombre', 'hillshade-shadow-color', '#5b4630'],
    ['relief-ombre', 'hillshade-highlight-color', '#fffaf0'], ['relief-ombre', 'hillshade-accent-color', '#6b5a44']];
  // En 3D, les tracés s'effacent : la route faite partirait de dessous le pion comme une amarre ; le bilan les remontre.
  var TRACES3D = [['trace-fond', 'line-opacity', 0], ['trace', 'line-opacity', 0], ['trace-fait', 'line-opacity', 0]];
  function retouches3d(liste, pose) {
    liste.forEach(function (r) {
      if (!carte.getLayer(r[0])) return;
      if (pose) { r[3] = carte.getPaintProperty(r[0], r[1]); carte.setPaintProperty(r[0], r[1], r[2]); }
      else if (r.length > 3) { carte.setPaintProperty(r[0], r[1], r[3]); r.length = 3; }
    });
  }
  /* Les points au large (large.py, itineraire-large.json) : le pion de 110 px fait ≈ 7 km au zoom 10,2 ; posé sur le nœud d'un
     port, il serait sur la terre. Chaque nœud trop près de la terre dessinée a son point d'eau dégagé de 5 km (ou le plus dégagé
     des environs), et chaque arête qui toucherait la terre ses points de passage. Clés : « lon,lat » du nœud, « a>b » d'une arête. */
  function larges(j) {
    var n = j.n, k = 0, i, p, q, m = {};
    if (j.v !== 1 || j.nn !== D.noeuds.length) return false;   // fait pour un autre graphe : pas de 3D
    for (i = 0; i < n.length; i += 4) { k += n[i]; p = D.noeuds[k]; m[p[0] + ',' + p[1]] = [p[0] + n[i + 1] / 1e4, p[1] + n[i + 2] / 1e4, n[i + 3] / 10]; }
    j.a.forEach(function (a) {
      var w = [], x, y;
      p = D.noeuds[a[0]]; q = D.noeuds[a[1]]; x = Math.round(p[0] * 1e4); y = Math.round(p[1] * 1e4);
      for (i = 2; i < a.length; i += 3) { x += a[i]; y += a[i + 1]; w.push([x / 1e4, y / 1e4, a[i + 2] / 10]); }
      m[p[0] + ',' + p[1] + '>' + q[0] + ',' + q[1]] = w; m[q[0] + ',' + q[1] + '>' + p[0] + ',' + p[1]] = w.slice().reverse();
    });
    large3d = m;
    return true;
  }
  function charger3d() {   // une fois ; faux sans relief, sans WebGL2, sans fichiers, ou si le système demande moins d'animations
    var src = racine.getAttribute('data-cine3d'), lg = racine.getAttribute('data-large');
    if (!src || !lg || !cine || !cine.relief || calme() || !window.WebGL2RenderingContext) return Promise.resolve(false);
    return charge3d || (charge3d = Promise.all([new Promise(function (ok) {
      var s = document.createElement('script');
      s.src = src; s.onload = function () { ok(!!(window.portolea.cine3d && window.portolea.cine3d.scene)); };
      s.onerror = function () { ok(false); };
      document.head.appendChild(s);
    }), large3d ? true : lire_(lg).then(larges, function () { return false; })]).then(function (r) {
      if (!(r[0] && r[1])) charge3d = null;   // hors ligne : la 2D reste, on réessaiera au prochain voyage
      return r[0] && r[1];
    }));
  }
  function entrer3d() {   // après setTerrain et setSky ; rappelée par aller() (« Revoir ») : sans effet tant que le fichier manque
    var c3 = window.portolea.cine3d, i;
    if (!cine || cine.scene || cine.sans3d || !cine.relief || !large3d || !(c3 && c3.scene)) return;
    carte.setMaxPitch(80);   // 85 coupe les sommets ; remis à 60 en sortant
    try { cine.scene = c3.scene.creer(carte, { dprMax: 2, taillePx: TAILLE3D, abandon: abandon3d }); } catch (e) { cine.scene = null; }
    if (!cine.scene) { carte.setMaxPitch(60); cine.sans3d = true; return; }   // pas de WebGL2, pas de relief coloré, bateau refusé : la 2D reste
    cine.cleCiel = null; cine.etiquette3d = null; cine.pitch3d = null; cine.image3d = 0; cine.haut3d = 0;
    if (!cine.etat) {   // un seul objet, réutilisé à chaque image (48 triplets pour le sillage)
      cine.etat = { bateau: { lng: 0, lat: 0, cap: 0, type: /^moteur/.test(demande.bateau.type) ? 'moteur' : demande.bateau.type,
        longueur: 12.8, vitesse: 0, moteur: false, auPort: true, ferlage: null }, vent: { dir: 80, force: 15 }, heure: 12, jour: 1, sillage: [], sillageN: 0, taillePx: TAILLE3D };
      for (i = 0; i < 48; i++) cine.etat.sillage.push([0, 0, 0]);
      cine.q3 = [0, 0, 0, 99];
    }
    if (navire) navire.getElement().style.visibility = 'hidden';   // le pion 3D remplace le marqueur
    carte.getSource('sillage').setData({ type: 'Feature', geometry: { type: 'LineString', coordinates: [] } });   // et le sillage 2D
    if (getComputedStyle(racine).colorScheme === 'dark') {
      if (!CLAIR3D.fond) {
        CLAIR3D.fond = true;
        basemaps.layers('protomaps', basemaps.namedFlavor('light'), { lang: 'fr' }).forEach(function (l) {
          if (/^(landcover|landuse_park|landuse_urban_green)$/.test(l.id)) CLAIR3D.push([l.id, 'fill-color', l.paint['fill-color']]);
        });
      }
      retouches3d(CLAIR3D, true);
    }
    retouches3d(TRACES3D, true);   // la scène a mis la transition du style à zéro : ces retouches sont immédiates
    jour3d(cine.x);
  }
  // La scène s'est retirée seule (deuxième perte du contexte WebGL, bateau en panne) : pas de nouvel essai avant le prochain voyage.
  function abandon3d() { if (cine) cine.sans3d = true; sortir3d(); }
  function sortir3d() {   // finCinema, quitterCinema (AVANT setTerrain(null)), et abandon3d
    if (!cine || !cine.scene) return;
    var b = cine.etat.bateau;
    retouches3d(CLAIR3D, false); retouches3d(TRACES3D, false);   // avant retirer : encore sans transition
    reperes.forEach(function (m) { m.getElement().classList.remove('i-repere--sous-bateau'); });
    if (cine.etiquette3d) cine.etiquette3d.setOffset([0, -22]);
    try { cine.scene.retirer(); } catch (e) { /* déjà retirée (abandon) */ }
    cine.scene = null;
    carte.setSky(CIEL); carte.setMaxPitch(60);
    if (navire) {   // le marqueur 2D revient là où était le pion 3D
      navire.setLngLat([b.lng, b.lat]); navire.setRotation(b.cap);
      navire.getElement().style.visibility = '';
    }
  }
  function point3d(p) { return large3d[p[0] + ',' + p[1]] || [p[0], p[1], 99]; }   // un nœud du graphe, au large (dégagement en km)
  /* Une fois par jour (debutJour) : la route du pion 3D. Celle de l'étape du jour, ou de la traversée dont le jour fait partie
     (passage), nœud par nœud au large, avec les détours des arêtes ; ses longueurs cumulées. Un jour sur place ou d'embarquement :
     au large de l'escale de la nuit, sans rien hériter du jour d'avant, l'étrave en travers de la direction de l'escale, du côté
     du vent (la caméra, derrière le pion, voit la côte de côté : vue de face, elle passerait derrière la coque). Et le jour de
     l'année, le décalage horaire de l'étape. */
  function jour3d(x) {
    var f = programme.jours[x], s = trajet(x), d = passage(x), m = d >= 0 ? programme.jours[d] : f, t = m.etape && m.etape.trace, i, w, c, l, cum;
    if (s.nm && t && t.length > 1) {
      for (i = 1, c = [point3d(t[0])]; i < t.length; i++) {
        w = large3d[t[i - 1][0] + ',' + t[i - 1][1] + '>' + t[i][0] + ',' + t[i][1]];
        if (w) c.push.apply(c, w);
        c.push(point3d(t[i]));
      }
      for (i = 1, cum = [0]; i < c.length; i++) cum.push(cum[i - 1] + Math.hypot((c[i][0] - c[i - 1][0]) * Math.cos(c[i][1] * Math.PI / 180), c[i][1] - c[i - 1][1]));
      // une étape en baie dont les deux bouts ont le même point au large (Le Marin → Sainte-Anne) : le pion reste, voiles hautes
      w = cum[cum.length - 1] < 0.004;
      for (i = 1; i < cum.length; i++) cum[i] /= cum[cum.length - 1] || 1;
      cine.r3 = { c: c, cum: cum, de: s.de, a: s.a, court: w };
    } else {
      l = lieu(f.nuit || f.vers || demande.depart); c = point3d(D.noeuds[l.nd]);
      cine.r3 = { c: [c, c], cum: [0, 1], de: 0, a: 0 };
      i = Math.atan2((l.lo - c[0]) * Math.cos(c[1] * Math.PI / 180), l.la - c[1]) * 180 / Math.PI + 90;
      w = ((cine.etat.vent.dir - i) % 360 + 540) % 360 - 180;
      cine.cap3d = Math.abs(w) <= 90 ? i : i + 180;
    }
    i = f.date ? Date.parse(f.date + 'T12:00:00Z') : Date.now();
    cine.jour3d = Math.floor((i - Date.UTC(new Date(i).getUTCFullYear(), 0, 0)) / 864e5);
    cine.decal3d = m.etape && m.depart != null ? I.decalage(D.fuseaux[lieu(m.de).p] || 'America/Martinique', m.depart) * 60000 : 0;
  }
  function surRoute3d(k, o) {   // o ← [lng, lat, cap, dégagement] à la part k de la route 3D, sans allocation
    var r = cine.r3, c = r.c, u = r.cum, lo = 0, hi = u.length - 1, m, f;
    k = Math.min(1, Math.max(0, k));
    while (hi - lo > 1) { m = (lo + hi) >> 1; if (u[m] <= k) lo = m; else hi = m; }
    f = u[hi] > u[lo] ? (k - u[lo]) / (u[hi] - u[lo]) : 0;
    o[0] = c[lo][0] + (c[hi][0] - c[lo][0]) * f; o[1] = c[lo][1] + (c[hi][1] - c[lo][1]) * f;
    if (c[hi][0] !== c[lo][0] || c[hi][1] !== c[lo][1]) o[2] = Math.atan2((c[hi][0] - c[lo][0]) * Math.cos(c[lo][1] * Math.PI / 180), c[hi][1] - c[lo][1]) * 180 / Math.PI;
    if (o.length > 3) o[3] = c[lo][2] + (c[hi][2] - c[lo][2]) * f;
    return o;
  }

  /* ---- À chaque image (avancer), à la place du jumpTo de la 2D : l'état, la caméra, la scène, le ciel ---- */
  function regler3d(dt) {
    var e = cine.etat, b = e.bateau, s = cine.s, f = cine.f, d = passage(cine.x), m = d >= 0 ? programme.jours[d] : f, leg = m.etape;
    var r = cine.r3, k = r.de + (r.a - r.de) * cine.t, q = surRoute3d(k, cine.q3), i, n, v, z, pas, tt, p, o, h, px, x, y;
    // l'étrave suit la route, ou au mouillage son cap ; elle tourne de 90°/s au plus (rien ne pivote d'un coup)
    x = r.c[0] === r.c[1] ? cine.cap3d : q[2]; y = ((x - b.cap) % 360 + 540) % 360 - 180;
    b.lng = q[0]; b.lat = q[1]; b.cap = cine.image3d ? (b.cap + Math.max(-0.09 * dt, Math.min(0.09 * dt, y)) + 360) % 360 : x;
    b.auPort = !s.nm || cine.attente > 0 || cine.fin;
    b.moteur = b.type === 'moteur' || !!(leg && leg.allure === 'moteur');
    // en pause et aux escales, le bateau s'arrête avec le décor : gîte, vague d'étrave et sillage s'éteignent en une seconde
    v = b.auPort || !leg || cine.pause || r.court ? 0 : leg.nm / Math.max(leg.heures, 0.1);
    b.vitesse += Math.max(-8 * dt / 1000, Math.min(8 * dt / 1000, v - b.vitesse));
    // voiles : hautes pendant les escales courtes (1,3 s), ferlées (en 3 s, par la scène) au mouillage du dernier jour
    b.ferlage = b.moteur ? 1 : b.auPort && cine.x === programme.jours.length - 1 ? null : 0;
    if (leg && leg.vent) { e.vent.dir = leg.vent.dir; e.vent.force = leg.vent.force || 15; }
    // L'heure locale : celle de l'horaire de l'étape ; sans dates, de 10 h à 15 h ; à l'escale, l'heure d'arrivée. Un saut (jour
    // suivant) se fond en 2,5 s dans la scène. Le décalage horaire et le jour se calculent une fois par jour (debutJour).
    if (leg && m.depart != null) h = ((m.depart + (m.arrivee - m.depart) * k + cine.decal3d) % 864e5) / 36e5;
    else h = 10 + 5 * (s.nm ? cine.t : 1);
    e.heure = h; e.jour = cine.jour3d;
    // Le pion : une bande d'eau de 15 px au moins entre la coque et la terre (dégagement du point au large), 70 px au plus petit.
    z = 40075016.7 * Math.cos(b.lat * Math.PI / 180) / (512 * Math.pow(2, carte.getZoom()));   // m par px CSS
    e.taillePx = Math.max(70, Math.min(TAILLE3D, 1.8 * (q[3] * 1000 / z - 15)));
    // Le sillage : 48 points sur 5 longueurs de pion à l'écran, 1,5 s au moins, au plus un point par 0,45 s (triplets réutilisés).
    n = 0;
    if (!b.auPort && cine.ms && !r.court) {
      v = s.nm * 1852 / (cine.ms / 1000 / (cine.vite ? 2 : 1));   // m/s dans le monde
      pas = Math.min(20, Math.max(1.5, 5 * e.taillePx * z / v)) / 47;
      for (i = 0; i < 48; i++) {
        tt = cine.t - i * pas * 1000 * (cine.vite ? 2 : 1) / cine.ms;
        if (tt < 0) break;
        p = surRoute3d(r.de + (r.a - r.de) * tt, e.sillage[i]); p[2] = i * pas; n++;
      }
    }
    e.sillageN = n;
    camera3d(dt);
    px = cine.scene.regler(e);   // la longueur du pion à cette image, en px CSS
    // Le ciel et le brouillard de MapLibre suivent la lumière : sans clé « -transition » (la scène met la transition du style à
    // zéro), et seulement quand le style est en place (pas pendant son rechargement après une perte du contexte WebGL).
    var so = cine.scene.soleil();
    if (so && so.carte && so.carteCle !== cine.cleCiel && cine.scene.pret()) {
      cine.cleCiel = so.carteCle;
      carte.setSky(Object.assign({}, CIEL, so.carte));
    }
    // Les repères HTML passent au-dessus du canevas : ceux que le pion recouvre à l'écran (coque et mât) s'effacent, une image
    // sur quatre ; l'étiquette d'arrivée se pose au-dessus du mât, à la hauteur qu'il a à cette inclinaison.
    h = 1.5 * px * Math.sin(carte.getPitch() * Math.PI / 180) / Math.sin(PITCH3D * Math.PI / 180);
    if (!(cine.image3d++ & 3)) {
      p = carte.project([b.lng, b.lat]);
      for (i = 0; i < reperes.length; i++) {
        o = carte.project(reperes[i].getLngLat()); x = o.x - p.x; y = o.y - p.y;
        reperes[i].getElement().classList.toggle('i-repere--sous-bateau', Math.abs(x) < 0.45 * px + 12 && y > -h - 12 && y < 0.3 * px + 12);
      }
    }
    if (cine.etiquette && (cine.etiquette3d !== cine.etiquette || Math.abs(h - cine.haut3d) > 2)) {
      cine.etiquette3d = cine.etiquette; cine.haut3d = h;
      cine.etiquette.setLngLat([b.lng, b.lat]).setOffset([0, -Math.round(h)]);
    }
  }
  // Caméra 3D : centrée sur le bateau, cap de la route moins 20° (trois quarts arrière), lissé, 25°/s au plus (plus vite pour un
  // grand écart : l'entrée en 3D pivote d'un demi-tour en 1,5 s) ; pitch 66 ; zoom 10,2 constant en route ET aux escales (rien ne
  // pompe sur une escale de 1,3 s ; au-delà de 10,5 les côtes du fond tournent à l'escalier), rejoint à 3 niveaux/s au plus.
  function camera3d(dt) {
    var b = cine.etat.bateau, s = dt / 1000, e = ((b.cap - 20 - cine.cap) % 360 + 540) % 360 - 180, l = (25 + 0.6 * Math.abs(e)) * s;
    cine.cap += Math.max(-l, Math.min(l, e * 0.06));
    cine.zoom += Math.max(-3 * s, Math.min(3 * s, (ZOOM3D - cine.zoom) * 0.08));
    cine.pitch3d = (cine.pitch3d || carte.getPitch()) + Math.max(-30 * s, Math.min(30 * s, PITCH3D - (cine.pitch3d || carte.getPitch())));
    cine.centre[0] = b.lng; cine.centre[1] = b.lat;
    carte.jumpTo({ center: cine.centre, zoom: cine.zoom, bearing: cine.cap, pitch: cine.pitch3d });
  }
```

## 6. Les branchements dans les fonctions du site

- **`ouvrirCinema`**, après le bloc `setTerrain` / `setSky` (la 2D tourne pendant le chargement ; la 3D n'entre que quand les tuiles
  de la vue sont là, une seconde au plus, pour que la première image 3D n'ait pas de trous) :
  ```js
      charger3d().then(function (ok) {   // la 2D tourne pendant le chargement ; la 3D entre quand les tuiles de la vue sont là (1 s au plus)
        var t0 = Date.now();
        (function attendre() {
          if (!ok || !cine || cine.el !== el) return;
          if (carte.areTilesLoaded() || Date.now() - t0 > 1000) { entrer3d(); placerCinema(); } else setTimeout(attendre, 50);
        })();
      });
  ```
- **`aller`**, avant `debutJour(x)` : `if (cine.relief) entrer3d();` (« Revoir » après le bilan ; sans effet après un abandon).
- **`debutJour`**, juste avant `placerCinema()` : `if (cine.scene) jour3d(x);`.
- **`placerCinema`** : ne plus toucher au marqueur ni à la source `sillage` quand la scène existe :
  `if (navire && !cine.scene) { … }` et `if (s.nm && !cine.scene) carte.getSource('sillage').setData(…)`.
- **`avancer`**, en tête : `if (!carte.style || !carte.style._loaded) return;` (le temps s'arrête pendant le rechargement du style
  après une perte du contexte : sinon `debutJour` lève au milieu, le bandeau reste sur la veille) ; puis, après
  `if (!cine || !cine.cible) return;` : `if (cine.scene && !cine.fin) { regler3d(dt); return; }`.
- **`finCinema`** : `sortir3d();` en premier (le bilan se fait à plat, marqueur 2D à l'arrivée).
- **`quitterCinema`** : `sortir3d();` avant `carte.setTerrain(null)`.
- **La boucle `image` d'`ouvrirCinema`** : `try { avancer(dt); } catch (e) { … }`, filet de sécurité seulement (la garde d'`avancer`
  règle le cas connu).

## 7. Ce que la page coupe ou règle en 3D

- **Le marqueur `navire`** : caché ; à la sortie, posé là où était le pion 3D (au bilan, à l'arrivée et non au départ).
- **Le sillage 2D** : source vidée. Ne pas jouer sur la `visibility` des couches drapées (le relief garde ses textures).
- **Les tracés `trace-*`** : opacité nulle (la route faite partirait de dessous le pion comme une amarre) ; le bilan les remontre.
- **La route du pion** : celle de l'étape du jour, ou de la traversée dont le jour fait partie (`passage`), nœud par nœud **au large**
  (`itineraire-large.json`), avec les détours des arêtes. Les vraies traces commencent et finissent exactement sur les ports : sans
  ces points, le pion part et mouille sur la terre. Une étape en baie dont les deux bouts ont le même point au large (Le Marin →
  Sainte-Anne) : le pion reste, voiles hautes.
- **Le pion** : 110 px, réduit jusqu'à 70 px quand le dégagement du point au large ne laisse pas 15 px d'eau entre la coque et la terre.
- **Les jours sur place** (embarquement, repos, saut de frise, « Revoir ») : au large de l'escale de la nuit (du départ le jour 0),
  sans rien hériter du jour d'avant, l'étrave en travers de la direction de l'escale (la côte de côté à l'écran ; de face, elle
  passerait derrière la coque). L'étrave tourne de 90°/s au plus.
- **Les repères HTML** (`i-repere`), au-dessus du canevas : ceux que le pion recouvre **à l'écran** (coque et mât, d'après
  `carte.project` et la longueur rendue par `regler`) sont cachés par la classe `i-repere--sous-bateau`, une image sur quatre.
  **L'étiquette d'arrivée** se pose sur le pion, au-dessus du mât : `1,5 × px × sin(inclinaison) / sin(66°)`.
- **La caméra** garde le zoom 10,2 aux escales (rien ne pompe ; au-delà de 10,5, les côtes du fond tournent à l'escalier). La
  lumière : de 10 h à 15 h sans dates, l'heure d'arrivée pendant l'escale ; la scène fond le saut vers l'heure suivante en 2,5 s.
- **Thème sombre** : la terre, les verts et le relief prennent leur palette claire pendant la 3D ; tout revient en sortant.

## 8. Repli et enlèvement (vérifiés par le banc)

- **Pas de 3D, sans erreur** : fichier absent, données au large absentes ou d'un autre graphe, pas de WebGL2 (`relief()` refuse,
  pas d'exception de la couche `color-relief`), pas de relief, bateau refusé ou exception à la création (`creer` défait tout et
  rend `null`) : la 2D reste, marqueur, sillage et pitch 60 compris.
- **Bateau en panne en route** : la scène se retire et appelle `abandon` ; la 2D reprend là où était le pion.
- **Perte du contexte WebGL** : à la première, la scène revient d'elle-même ; à la deuxième, elle se retire et appelle `abandon`.
- **L'abandon est définitif jusqu'au prochain voyage** : `abandon3d` pose `cine.sans3d`, et `entrer3d` ne recrée plus la scène
  (frise, repère, « Revoir ») ; un nouveau « Dérouler le voyage » réessaie.
- **`retirer`** rend la carte au pixel près : couches de la scène, routes et frontières, noms (nuit, forte inclinaison), transition
  du style, réserve de textures du relief, densité de pixels. Il ne rétablit pas le ciel ni l'inclinaison maximale : c'est
  `sortir3d` qui le fait.

## 9. Pièges

1. **Ne jamais attendre `idle`** : tant que la scène vit, la carte se repeint sans cesse.
2. **Créer la scène après `setTerrain` et `setSky`**, et la retirer **avant** `setTerrain(null)`.
3. **Transitions.** Pendant le cinéma, la scène met la transition du style à zéro (`stylesheet.transition`). Ne pas passer de clé
   `-transition` à `setSky` : le style ne se rechargerait plus après une perte du contexte.
4. **`isStyleLoaded()` ne sert pas de garde** : il reste faux tant que des tuiles chargent. Utiliser `scene.pret()`.
5. **Ne pas toucher aux couches retouchées par la scène** (routes, noms, `water`) entre `creer` et `retirer`, ni appeler
   `setPixelRatio`.
6. **`setMaxPitch(80)`, pas 85**, remis à 60 en sortant.
7. **Mémoire GPU.** La mer se dessine après toutes les couches drapées (elle lit la carte peinte pour ne rien poser sur la terre) :
   une seule pile de textures sur le relief, la réserve reste celle de la carte seule à 2 textures près (21 contre 19 en 1280 × 800).
   Elle est bornée à 64, 32 sur petit écran ou écran tactile.
8. **Moteur.** Noms internes de MapLibre 5.24 utilisés par la scène, à revérifier à chaque montée de version :
   `painter.renderToTexture.pool` (et `_objects`, `_recentlyUsed`, `_size`, `_createObject`), `renderToTexture._renderableTiles`,
   `_stacks`, `terrain.tileManager.freeRtt`, `painter.context.setDirty`, `style.stylesheet.transition`, `style._loaded`.
9. **Le fond de carte s'arrête au zoom 7** (`antilles.pmtiles`) : au-delà du zoom 10,5, ses côtes tournent à l'escalier. D'où le
   zoom 10,2 constant ; des archives d'île plus fines (comme la page Lieu) permettraient de cadrer plus près.
10. **Avertissement connu** : `cannot calculate elevation if elevation maxzoom > source.maxzoom`, une fois par chargement. Il vient
    du relief (zoom 10) sous un fond qui s'arrête au zoom 7, pas de la 3D : il paraît aussi carte seule (`?scene=0`). Sans effet vu.
11. **Données du relief** : un trait sombre dans la mer au sud du Marin, une diagonale près de Bequia, des anneaux sur les bancs du sud
    de Sainte-Lucie (raccords de `relief-terre` / `relief-mer`) restent visibles : à reprendre au socle.
