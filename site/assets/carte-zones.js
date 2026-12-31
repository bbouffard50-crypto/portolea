/* Portolea — la carte du monde (/fr/carte/, D060 lot B, D109, D136) : le globe, la Terre photographiée par la NASA (relief et fonds
   marins, sur le ciel étoilé de la page), les bassins nommés avec leur nombre d'escales, une lente rotation jusqu'au premier geste ;
   en zoomant, la carte vectorielle du monde puis le fond de chaque bassin et ses zones, pays de loin et îles de près.
   Le survol allume un nom, un clic ou un toucher ouvre la page de la zone. Les mouillages et les ports de l'index de recherche
   (repères D112) se posent sur la carte à partir du zoom 4 : en grappes comptées de loin, un par un de près, une bulle au clic
   ouvre la fiche ; deux filtres les montrent ou les cachent. Pendant le chargement (bibliothèque, fond, dessin), une jauge et
   l'image fixe du globe (page_carte.AFFICHE, etl/terre.py) tiennent la place ; sur téléphone, MapLibre ne part qu'au premier
   geste (recette B7). site.js et carte.js d'abord.
   Les bassins sont décrits par les liens de .m-plan__bassins (nom, fond, zones, emprise, vue) : la traduction des pages
   traduit leurs noms et leurs adresses comme le reste. data-cadre : la page d'un bassin s'ouvre sur lui plutôt que sur le globe. */
(function () {
  'use strict';
  var plan = document.querySelector('.m-plan[data-fond]');
  var outils = window.portolea && window.portolea.carte;
  if (!plan || !outils) return;
  var aller = window.portolea.aller, T = window.portolea.T, creer = window.portolea.creer;
  var attente = plan.querySelector('.m-plan__attente');
  var affiche = plan.querySelector('.m-plan__globe');  // la première vue du globe en image fixe (page_carte.AFFICHE)
  var large = window.matchMedia('(min-width: 900px)').matches;
  var OUVERTURE = { center: [-30, 27], zoom: large ? 2.1 : 0.8 };  // la première vue, celle de l'image fixe (etl/terre.py)
  var partagee = !!location.hash;  // une vue partagée (#zoom/lat/lon) ; lue avant la carte, qui écrit l'adresse dès sa création
  // La jauge d'attente : ce qui se charge, et jusqu'où. Sur un ordinateur lent, la carte met plusieurs secondes à se dessiner.
  var jauge = null, etape = null, avancement = 0;
  if (attente) {
    attente.textContent = '';
    attente.appendChild(window.portolea.creer('span', 'm-attente__texte', T('Chargement de la carte…')));
    etape = attente.appendChild(window.portolea.creer('span', 'm-attente__etape'));
    jauge = attente.appendChild(window.portolea.creer('span', 'm-attente__barre')).appendChild(window.portolea.creer('span', 'm-attente__jauge'));
  }
  function avancer(pct, texte) {
    if (!jauge || pct < avancement) return;
    avancement = pct;
    jauge.style.width = pct + '%';
    if (texte) etape.textContent = texte;
  }
  var BASSINS = [].map.call(plan.querySelectorAll('.m-plan__bassins a'), function (a) {
    return { cle: a.getAttribute('data-bassin'), n: a.textContent.trim(), fond: a.getAttribute('data-fond'), zones: a.getAttribute('data-zones'),
      emprise: JSON.parse(a.getAttribute('data-emprise')), vue: JSON.parse(a.getAttribute('data-vue')) };
  });
  var SEUIL = 4;  // le fond mondial s'arrête au zoom 4 : au-delà, le fond du bassin prend le relais, ses zones avec lui
  var PRES = 3.5;  // zoom à partir duquel Portolea nomme ses pays, quand le nom du bassin s'est effacé
  var FIN_PAYS = 6.5;  // dernier zoom des pays nommés par Portolea ; au-delà, le fond du bassin nomme les pays sans zone
  var HORS_BASSIN = 6;  // zoom maximal loin des bassins, où il n'y a rien de plus à montrer
  var MAX = 13;  // zoom maximal dans un bassin : chaque escale pour elle-même, son nom dessous
  var NET = SEUIL + 0.6;  // fin du fondu : la carte a remplacé la photo
  var FONDU = ['interpolate', ['linear'], ['zoom'], SEUIL, 0, NET, 1];  // la carte se dessine sur la photo
  var COUCHES = ['zones-pays', 'zones-iles', 'cible-pays', 'cible-iles'];
  var MONDE_PAYS = 2.5;  // le globe de loin ne nomme que les bassins et les océans : les pays de l'intérieur n'y disent rien au marin
  var ILES_FIN = 11;  // de plus près, les noms des îles laissent la place à ceux des escales
  var GRAPPES = 8;  // dernier zoom où les escales se groupent en grappes ; au-delà, chaque repère pour lui-même
  var LIEUX = ['lieux-grappes', 'lieux'];
  var PAYS = ['in', ['get', 'nv'], ['literal', ['pays', 'seul']]];  // nommés de loin, en capitales
  var ILES = ['!=', ['get', 'nv'], 'pays'];  // nommées de près (un pays « seul » est les deux)

  /* « 1 379 escales » sous le nom d'un bassin ; en polonais « postoje|postojów » : 2 à 4 (sauf 12 à 14), puis les autres nombres. */
  function compteEscales(n, langue) {
    var f = T('escales').split('|'), d = n % 10, c = n % 100;
    return n.toLocaleString(langue) + ' ' + (f.length > 1 && d >= 2 && d <= 4 && (c < 12 || c > 14) ? f[0] : f[f.length - 1]);
  }
  function dans(b, lon, lat) {
    return lon >= b.emprise[0][0] && lon <= b.emprise[1][0] && lat >= b.emprise[0][1] && lat <= b.emprise[1][1];
  }
  // Une couche du fond Protomaps posée sur la photo : remplissages transparents de loin, noms blancs sur halo sombre.
  // L'eau et la terre prennent les teintes de la carte du monde (--m-eau, --m-terre : plus franches que celles des fiches,
  // pour que les îles se détachent de la mer dès le zoom 5).
  function surPhoto(l, c) {
    var paint = Object.assign({}, l.paint);
    if (/(^|-)(water|earth)$/.test(l.id)) paint['fill-color'] = c(/water$/.test(l.id) ? 'm-eau' : 'm-terre');  // mondial et bassins
    if (l.type === 'fill') {
      var o = paint['fill-opacity'];
      if (o === undefined) paint['fill-opacity'] = FONDU;
      else if (typeof o === 'number') paint['fill-opacity'] = ['interpolate', ['linear'], ['zoom'], SEUIL, 0, NET, o];
      else if (o[0] === 'interpolate' && o[3] > SEUIL) paint['fill-opacity'] = o.slice(0, 3).concat([SEUIL, 0], o.slice(3));  // déjà par zoom
    } else if (l.type === 'symbol' && typeof paint['text-color'] === 'string') {
      // Bascule nette au milieu du fondu : un dégradé de couleur passerait par un gris illisible.
      paint['text-color'] = ['step', ['zoom'], '#fff', SEUIL + 0.3, paint['text-color']];
      paint['text-halo-color'] = ['step', ['zoom'], 'rgba(0,0,0,0.6)', SEUIL + 0.3,
        typeof paint['text-halo-color'] === 'string' ? paint['text-halo-color'] : 'rgba(0,0,0,0)'];
      paint['text-halo-width'] = Math.max(1, paint['text-halo-width'] || 0);
    }
    return Object.assign({}, l, { paint: paint });
  }
  // L'espace noir (fond du conteneur), la Terre et ses nuages de loin, le fond mondial, puis chaque bassin au-delà de SEUIL.
  // Dans l'emprise d'un bassin, les noms du fond mondial s'effacent au profit de ceux, plus justes, du fond du bassin.
  // Les pays que Portolea nomme (zones-pays, à partir de PRES) ne sont plus nommés par les fonds ; de plus loin, le globe les nomme tous.
  function style(nomsPays) {
    var sansNosPays = ['!', ['any', ['in', ['get', 'name'], ['literal', nomsPays]], ['in', ['coalesce', ['get', 'name:fr'], ''], ['literal', nomsPays]]]];
    function expression(f) {  // ancienne syntaxe des filtres Protomaps (« == » ou « in » sur une clé) : on ne la combine qu'en expression
      if (!f || typeof f[1] !== 'string') return f;
      return f[0] === 'in' ? ['in', ['get', f[1]], ['literal', f.slice(2)]] : [f[0], ['get', f[1]], f[2]];
    }
    function etage(l, de, a, filtre) {  // la couche entre les zooms de et a, avec un filtre en plus
      var min = Math.max(l.minzoom || 0, de), max = Math.min(l.maxzoom || 24, a);
      if (min >= max) return null;
      var x = Object.assign({}, l, { minzoom: min, maxzoom: max });
      if (filtre) x.filter = l.filter ? ['all', expression(l.filter), filtre] : filtre;
      return x;
    }
    var base = outils.style(plan);
    var calcule = getComputedStyle(plan);
    var c = function (nom) { return calcule.getPropertyValue('--' + nom).trim(); };
    var couches = base.layers.filter(function (l) { return l.type !== 'background'; });
    var emprises = { type: 'MultiPolygon', coordinates: BASSINS.map(function (b) {
      var o = b.emprise[0][0], s = b.emprise[0][1], e = b.emprise[1][0], n = b.emprise[1][1];
      return [[[o, s], [e, s], [e, n], [o, n], [o, s]]];
    }) };
    var sources = Object.assign(base.sources, { terre: { type: 'raster', url: 'pmtiles://terre', tileSize: 256, attribution: 'NASA' } });
    // L'espace est transparent : le ciel étoilé est le fond CSS de .m-plan, derrière la toile.
    var layers = [{ id: 'espace', type: 'background', paint: { 'background-color': 'rgba(0,0,0,0)' } },
      { id: 'terre', type: 'raster', source: 'terre', paint: { 'raster-fade-duration': 0 } }];
    var hors = ['!', ['within', emprises]];
    function duBassin(b, l, de, filtre) {
      var x = etage(l, de, 24, filtre);
      if (x) layers.push(surPhoto(Object.assign(x, { id: b.cle + '-' + l.id, source: b.cle }), c));
    }
    // Le trait de côte, et de loin un liseré couleur terre bordé d'un trait clair qui grossit les petites îles (comme sur les
    // cartes des pays, zone.js) : au zoom 5, les Grenadines ne font que quelques pixels et semblaient de l'eau.
    var lisere = ['interpolate', ['linear'], ['zoom'], NET, 7, 6, 5, 8, 0];
    function cotes(b) {
      layers.push({ id: b.cle + '-iles-bord', type: 'line', source: b.cle, 'source-layer': 'earth', minzoom: NET, maxzoom: 8,
        paint: { 'line-color': c('m-cote'), 'line-width': 1.2, 'line-gap-width': lisere } });
      layers.push({ id: b.cle + '-iles', type: 'line', source: b.cle, 'source-layer': 'earth', minzoom: NET, maxzoom: 8,
        paint: { 'line-color': c('m-terre'), 'line-width': lisere } });
      layers.push({ id: b.cle + '-cote', type: 'line', source: b.cle, 'source-layer': 'earth', minzoom: 8,
        paint: { 'line-color': c('m-cote'), 'line-width': ['interpolate', ['linear'], ['zoom'], 8, 1.2, 12, 1.6] } });
    }
    var traces = false;
    BASSINS.forEach(function (b) { sources[b.cle] = Object.assign({}, base.sources.protomaps, { url: 'pmtiles://' + b.cle }); });
    // Les fonds se superposent (le mondial, et deux bassins voisins sur leurs tuiles communes) : un remplissage translucide
    // dessiné deux ou trois fois fonce par rectangles de tuiles. Le fondu reste donc au seul fond mondial, les bassins ne
    // dessinent qu'à partir de NET (couches opaques : les doubles ne se voient pas), la végétation (translucide) une seule fois,
    // et chaque couche du mondial est suivie de celles des bassins : toutes les terres, la végétation, puis toutes les eaux.
    couches.forEach(function (l) {
      if (l.type !== 'symbol') {
        // Invisibles sur la photo (fondu dès SEUIL) : ni frontières ni routes sur le globe, et rien à dessiner sous SEUIL.
        var x = etage(l, SEUIL, 24);
        if (x) layers.push(surPhoto(x, c));
        if (l.id !== 'landcover') BASSINS.forEach(function (b) { duBassin(b, l, NET); });
        return;
      }
      if (!traces) { traces = true; BASSINS.forEach(cotes); }  // sous les noms, sur toutes les eaux
      var pays = l.id === 'places_country';
      [etage(l, pays ? MONDE_PAYS : 0, pays ? PRES : SEUIL), pays && etage(l, PRES, SEUIL, sansNosPays),
        etage(l, SEUIL, 24, pays ? ['all', hors, sansNosPays] : hors)].forEach(function (x, i) {
        if (x) layers.push(surPhoto(Object.assign(x, { id: l.id + '-' + i }), c));
      });
    });
    // Tant que Portolea nomme ses pays (jusqu'à FIN_PAYS), le fond du bassin n'en nomme aucun : ses noms (autre graphie,
    // autre langue) doublaient les nôtres dès qu'ils s'écartaient de leur point.
    BASSINS.forEach(function (b) {
      couches.forEach(function (l) {
        if (l.type !== 'symbol') return;
        if (l.id === 'places_country') duBassin(b, l, FIN_PAYS, sansNosPays);
        else duBassin(b, l, SEUIL);
      });
    });
    // Le halo bleu de l'atmosphère autour du globe, qui s'efface quand la carte devient plane.
    return Object.assign(base, { projection: { type: 'globe' }, sources: sources, layers: layers,
      sky: { 'sky-color': '#0b2f4a', 'horizon-color': '#9fd4ff', 'fog-color': '#cfe8ff', 'fog-ground-blend': 0.9,
        'horizon-fog-blend': 0.6, 'sky-horizon-blend': 0.9, 'atmosphere-blend': ['interpolate', ['linear'], ['zoom'], 0, 1, 5, 1, 7, 0] } });
  }

  function ouvrir(archive, listes) {
    var archives = { terre: { url: plan.getAttribute('data-terre') } };
    avancer(55, T('Dessin du globe'));
    BASSINS.forEach(function (b) { archives[b.cle] = { url: b.fond }; });
    outils.protocoles(archive, outils.polices(plan.getAttribute('data-polices')), archives);
    var zones = [].concat.apply([], listes);
    var nomsPays = zones.filter(function (z) { return z.nv === 'pays' || z.nv === 'seul'; }).map(function (z) { return z.n; });
    var points = { type: 'FeatureCollection', features: zones.map(function (z, i) {
      return { type: 'Feature', id: i, geometry: { type: 'Point', coordinates: [z.ce[1], z.ce[0]] }, properties: { n: z.n, nv: z.nv } };
    }) };
    var noms = { type: 'FeatureCollection', features: BASSINS.map(function (b, i) {
      return { type: 'Feature', id: i, properties: { n: b.n }, geometry: { type: 'Point',
        coordinates: [(b.emprise[0][0] + b.emprise[1][0]) / 2, (b.emprise[0][1] + b.emprise[1][1]) / 2] } };
    }) };
    // Les escales : l'index de recherche de la page (langue de la page), les lieux publiés qui ont un repère (D112).
    var icones = JSON.parse(plan.querySelector('[data-icones]').textContent);
    var champ = document.querySelector('[data-index]');
    var lieux = [], filtres = { mouillage: true, port: true };
    // Le filtre suit le repère, comme la fiche (D115) : un port dont les attributs disent « bouées » est montré avec les mouillages.
    function famille(x) { return /^(ancre|bouee|ancre_bouee)$/.test(x.r) ? 'mouillage' : 'port'; }
    function escales() {
      return { type: 'FeatureCollection', features: lieux.filter(function (x) { return filtres[famille(x)]; }).map(function (x) {
        return { type: 'Feature', geometry: { type: 'Point', coordinates: [x.lo, x.la] }, properties: { i: x.i, n: x.n.split(/ \/ | : |, /)[0], r: x.r, p: x.t === 'port' ? 1 : 0 } };
      }) };
    }
    var cadre = BASSINS.filter(function (b) { return b.cle === plan.getAttribute('data-cadre'); })[0];
    var carte;
    try {
      // La page est la carte : la molette zoome et un doigt fait tourner le globe (pas de gestes coopératifs, contrairement aux fiches).
      // L'adresse garde la vue (#zoom/lat/lon) : un lien partagé ou le retour arrière la retrouvent.
      carte = new maplibregl.Map(Object.assign({
        container: plan.querySelector('.m-plan__vue'), style: style(nomsPays), locale: outils.TEXTES, attributionControl: { compact: true },
        minZoom: 0.3, maxZoom: MAX, hash: true, dragRotate: false, pitchWithRotate: false, touchPitch: false
      }, cadre ? { bounds: cadre.vue, fitBoundsOptions: { padding: large ? 0 : 8 } } : OUVERTURE));
    } catch (erreur) { echec(); return; }  // pas de WebGL : l'annuaire suit
    carte.touchZoomRotate.disableRotation();
    carte.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'top-right');
    // Me localiser : la position reste dans le navigateur, rien n'est envoyé. Sans clic, on ne la demande jamais ;
    // déjà autorisée, la carte s'y rend d'elle-même à l'ouverture du globe.
    var ici = new maplibregl.GeolocateControl({ positionOptions: { enableHighAccuracy: false, timeout: 10000 },
      fitBoundsOptions: { maxZoom: 8, duration: 2500 }, trackUserLocation: false, showAccuracyCircle: false });
    carte.addControl(ici, 'top-right');
    if (!cadre && !partagee && navigator.permissions) {
      navigator.permissions.query({ name: 'geolocation' }).then(function (r) {
        if (r.state === 'granted') carte.once('idle', function () { ici.trigger(); });
      }).catch(function () {});
    }
    // Loin des bassins, le fond mondial n'a plus rien à montrer au-delà de HORS_BASSIN.
    carte.on('move', function () {
      var c = carte.getCenter();
      carte.setMaxZoom(BASSINS.some(function (b) { return dans(b, c.lng, c.lat); }) ? MAX : HORS_BASSIN);
    });
    var survol = ['boolean', ['feature-state', 'survol'], false];
    carte.on('style.load', function () {
      var calcule = getComputedStyle(plan);
      var c = function (nom) { return calcule.getPropertyValue('--' + nom).trim(); };
      carte.addSource('zones', { type: 'geojson', data: points });
      carte.addSource('bassins', { type: 'geojson', data: noms });
      // Cible du doigt autour des noms, invisible ; halo sous le nom survolé (le nom lui-même ne change pas de couleur).
      function cible(id, filtre, zooms) {
        carte.addLayer(Object.assign({ id: id, type: 'circle', source: 'zones', filter: filtre, paint: {
          'circle-radius': ['interpolate', ['linear'], ['zoom'], 3, 14, 8, 36], 'circle-color': c('large'),
          'circle-opacity': ['case', survol, 0.18, 0], 'circle-stroke-color': c('large'), 'circle-stroke-width': ['case', survol, 1.5, 0] } }, zooms));
      }
      cible('cible-pays', PAYS, { minzoom: PRES, maxzoom: FIN_PAYS });
      cible('cible-iles', ILES, { minzoom: 5.5 });
      // Les bassins, de loin : le globe les nomme, un clic y mène.
      carte.addLayer({ id: 'bassins', type: 'symbol', source: 'bassins', maxzoom: PRES, layout: {
        'text-field': ['case', ['has', 'c'], ['format', ['upcase', ['get', 'n']], {}, '\n', {}, ['get', 'c'],
          { 'font-scale': 0.62, 'text-font': ['literal', ['Noto Sans Regular']] }], ['upcase', ['get', 'n']]],
        'text-font': ['Noto Sans Medium'], 'text-letter-spacing': 0.2, 'text-padding': 8, 'text-line-height': 1.25,
        'text-size': ['interpolate', ['linear'], ['zoom'], 1, 14, 3.5, 22], 'text-allow-overlap': true },
        paint: { 'text-color': ['case', survol, c('large'), '#fff'], 'text-halo-color': 'rgba(0,0,0,0.7)', 'text-halo-width': 1.5,
          'text-opacity': ['interpolate', ['linear'], ['zoom'], 3, 1, PRES, 0] } });
      // Noms des zones, posés en dernier : ils l'emportent sur les étiquettes des fonds. Pays de loin, îles de près.
      // Les noms s'écartent de leur point plutôt que de disparaître quand ils se gênent (arc serré des Petites Antilles) ;
      // jamais au centre : dès SEUIL, la grappe des escales de la zone l'occupe, et ils s'en écartent d'un rayon de grappe
      // (un palier, pas un dégradé : MapLibre évalue cette propriété au zoom entier de la tuile).
      var place = { 'text-variable-anchor': ['top', 'bottom', 'left', 'right'], 'text-justify': 'auto',
        'text-radial-offset': ['step', ['zoom'], 0.4, SEUIL, 1.9] };
      var encre = function (pres) {
        return ['step', ['zoom'], '#fff', SEUIL + 0.3, c(pres)];  // sans l'état de survol : MapLibre ne calculerait la couleur qu'aux zooms entiers
      };
      var halo = ['step', ['zoom'], 'rgba(0,0,0,0.7)', SEUIL + 0.3, c('fond')];
      carte.addLayer({ id: 'zones-pays', type: 'symbol', source: 'zones', filter: PAYS, minzoom: PRES, maxzoom: FIN_PAYS, layout: Object.assign({
        'text-field': ['upcase', ['get', 'n']], 'text-font': ['Noto Sans Medium'], 'text-letter-spacing': 0.12, 'text-padding': 6,
        'text-size': ['interpolate', ['linear'], ['zoom'], 3, 11, 6, 14] }, place),
        paint: { 'text-color': encre('encre-douce'), 'text-halo-color': halo, 'text-halo-width': 1.5 } });
      carte.addLayer({ id: 'zones-iles', type: 'symbol', source: 'zones', filter: ILES, minzoom: 5.5, maxzoom: ILES_FIN, layout: Object.assign({
        'text-field': ['get', 'n'], 'text-font': ['Noto Sans Medium'], 'text-padding': 4,
        'text-size': ['interpolate', ['linear'], ['zoom'], 5.5, 12, 9, 15] }, place),
        paint: { 'text-color': encre('encre'), 'text-halo-color': halo, 'text-halo-width': 1.5 } });
      poserLieux();
    });
    // Les escales sur la carte : grappes comptées jusqu'à GRAPPES (disques sous les noms de zones, comptes par-dessus, sans
    // jamais évincer un nom), puis les repères, nommés à partir du zoom 10 quand ils ont la place. Les images (SVG de la page)
    // d'abord, toutes, avant la source.
    function poserLieux() {
      if (!lieux.length || carte.getSource('lieux') || !carte.getLayer('zones-iles')) return;
      var calcule = getComputedStyle(plan);
      var c = function (nom) { return calcule.getPropertyValue('--' + nom).trim(); };
      var attente = Object.keys(icones).length;
      function pret() {
        if (--attente > 0 || carte.getSource('lieux') || !carte.getLayer('zones-iles')) return;
        carte.addSource('lieux', { type: 'geojson', data: escales(), cluster: true, clusterMaxZoom: GRAPPES, clusterRadius: 40 });
        carte.addLayer({ id: 'lieux-grappes', type: 'circle', source: 'lieux', filter: ['has', 'point_count'], minzoom: SEUIL, paint: {
          'circle-color': c('large'), 'circle-opacity': 0.92, 'circle-stroke-color': c('surface'), 'circle-stroke-width': 2,
          'circle-radius': ['step', ['get', 'point_count'], 13, 10, 16, 30, 19, 100, 23] } }, 'zones-pays');
        carte.addLayer({ id: 'lieux-grappes-nb', type: 'symbol', source: 'lieux', filter: ['has', 'point_count'], minzoom: SEUIL, layout: {
          'text-field': ['get', 'point_count_abbreviated'], 'text-font': ['Noto Sans Medium'], 'text-size': 12.5,
          'text-allow-overlap': true, 'text-ignore-placement': true }, paint: { 'text-color': c('sur-large') } });
        carte.addLayer({ id: 'lieux', type: 'symbol', source: 'lieux', filter: ['!', ['has', 'point_count']], minzoom: SEUIL, layout: {
          'icon-image': ['step', ['zoom'], ['concat', ['get', 'r'], '-s'], 9.5, ['get', 'r']],
          'icon-size': ['interpolate', ['linear'], ['zoom'], SEUIL, 0.45, 7, 0.6, 10, 0.85, 13, 1],
          'icon-allow-overlap': true, 'icon-ignore-placement': true, 'symbol-sort-key': ['get', 'p'],
          'text-field': ['step', ['zoom'], '', 10, ['get', 'n']], 'text-font': ['Noto Sans Medium'], 'text-size': 12,
          'text-offset': [0, 1.2], 'text-anchor': 'top', 'text-optional': true, 'text-max-width': 9 },
          paint: { 'text-color': c('encre'), 'text-halo-color': c('fond'), 'text-halo-width': 1.5 } });
      }
      Object.keys(icones).forEach(function (cle) {
        if (carte.hasImage(cle)) return pret();
        var image = new Image(80, 80);
        image.onload = function () { if (!carte.hasImage(cle)) carte.addImage(cle, image, { pixelRatio: 2 }); pret(); };
        image.onerror = pret;
        image.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(icones[cle]);
      });
    }
    var ouverte = null;
    function bulle(x, position) {
      var boite = creer('div', 'l-repere__bulle'), parts = x.s.split(' · ');
      boite.appendChild(creer('p', 'l-repere__type', parts[0]));
      boite.appendChild(creer('p', 'l-repere__nom', x.n));
      if (parts[1]) boite.appendChild(creer('p', 'l-repere__ou', parts[1]));
      if (x.q) boite.appendChild(creer('p', 'l-repere__note', T('Portolea score') + ' ' + x.q.toLocaleString(document.documentElement.lang || 'fr', { minimumFractionDigits: 1 }) + '/10'));
      var lien = creer('a', 'n-btn n-btn--secondaire', T('Ouvrir la fiche'));
      lien.href = x.u;
      boite.appendChild(lien);
      if (ouverte) ouverte.remove();
      ouverte = new maplibregl.Popup({ offset: 16, maxWidth: '280px' }).setLngLat(position).setDOMContent(boite).addTo(carte);
    }
    function surLieu(point) {
      return carte.getLayer('lieux') ? carte.queryRenderedFeatures(point, { layers: LIEUX })[0] || null : null;
    }
    [].forEach.call(plan.querySelectorAll('.m-filtre'), function (bouton) {
      bouton.addEventListener('click', function () {
        var actif = bouton.getAttribute('aria-pressed') !== 'true';
        bouton.setAttribute('aria-pressed', String(actif));
        filtres[bouton.getAttribute('data-filtre')] = actif;
        if (carte.getSource('lieux')) carte.getSource('lieux').setData(escales());
      });
    });
    // Le globe tourne lentement (3° par seconde et demie) jusqu'au premier geste, au plus une minute ; pas sur la page d'un
    // bassin, pas sur une vue partagée (#zoom/lat/lon), pas quand le visiteur refuse les animations.
    var tourne = !cadre && !partagee && !window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    function tourner() {
      if (!tourne) return;
      var ce = carte.getCenter();
      carte.easeTo({ center: [ce.lng - 3, ce.lat], duration: 1500, easing: function (t) { return t; } }, { rotation: true });
    }
    function arreter() { tourne = false; }
    carte.on('movestart', function (e) { if (!e.rotation) arreter(); });
    carte.on('moveend', function (e) { if (e.rotation) tourner(); });
    carte.on('data', function () { if (avancement < 90) avancer(avancement + 2); });
    // L'image fixe et la jauge s'effacent quand le globe est dessiné, ou dès que l'on bouge la carte.
    var prete = function () { plan.classList.add('m-plan--prete'); };
    carte.once('movestart', prete);
    carte.on('load', function () {
      avancer(100);
      prete();
      setTimeout(arreter, 60000);
      tourner();
      if (!champ) return;
      fetch(champ.getAttribute('data-index')).then(function (r) { return r.json(); }).then(function (index) {
        lieux = index.filter(function (x) { return x.f && x.r && x.la !== undefined && filtres.hasOwnProperty(x.t); });
        lieux.forEach(function (x, i) { x.i = i; });
        poserLieux();
        // Sous le nom de chaque bassin, de loin : son nombre d'escales.
        var langue = document.documentElement.lang || 'fr';
        noms.features.forEach(function (f, i) {
          var n = lieux.filter(function (x) { return dans(BASSINS[i], x.lo, x.la); }).length;
          if (n) f.properties.c = compteEscales(n, langue);
        });
        if (carte.getSource('bassins')) carte.getSource('bassins').setData(noms);
      }).catch(function () {});  // sans l'index, la carte des zones reste
    });
    window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', function () { carte.setStyle(style(nomsPays)); });

    // Survol : la zone s'allume et le curseur dit qu'on peut l'ouvrir ; clic ou toucher : sa page, ou le bassin cadré.
    var allumee = null;
    function allumer(f) {
      var cle = f ? f.source + ':' + f.id : null;
      if (allumee && allumee.cle === cle) return;
      if (allumee) carte.setFeatureState(allumee.f, { survol: false });
      allumee = f ? { cle: cle, f: { source: f.source, id: f.id } } : null;
      if (f) carte.setFeatureState(allumee.f, { survol: true });
      carte.getCanvas().style.cursor = f ? 'pointer' : '';
    }
    function sous(point) {
      if (!carte.getLayer('zones-iles')) return null;  // le style se recharge (jour, nuit)
      return carte.queryRenderedFeatures(point, { layers: ['bassins'].concat(COUCHES) })[0] || null;
    }
    carte.on('mousemove', function (e) {
      var l = surLieu(e.point);
      allumer(l ? null : sous(e.point));
      if (l) carte.getCanvas().style.cursor = 'pointer';
    });
    carte.on('mouseout', function () { allumer(null); });
    carte.on('click', function (e) {
      var l = surLieu(e.point);
      if (l) {  // une grappe s'ouvre, une escale montre sa bulle
        var ou = l.geometry.coordinates.slice();
        if (l.properties.cluster) {
          carte.getSource('lieux').getClusterExpansionZoom(l.properties.cluster_id).then(function (z) {
            carte.easeTo({ center: ou, zoom: Math.min(Math.max(z + 0.2, carte.getZoom() + 1.5), 12), duration: 700 });
          });
        } else bulle(lieux[l.properties.i], ou);
        return;
      }
      var f = sous(e.point);
      if (!f) return;
      allumer(f);
      if (f.source === 'bassins') carte.fitBounds(BASSINS[f.id].vue, { padding: large ? 40 : 12, duration: 2000 });
      else aller(zones[f.id].u);
    });
  }

  function echec() {
    if (attente) attente.textContent = T('La carte n’a pas pu se charger. Les destinations sont listées ci-dessous.');
  }
  function zonesJson(url) {
    return fetch(url).then(function (r) {
      if (!r.ok) throw new Error(url + ' : ' + r.status);
      return r.json();
    });
  }
  function charger() {
    if (plan.classList.contains('m-plan--charge')) return;
    plan.classList.add('m-plan--charge');
    avancer(6, T('Bibliothèque de carte'));
    Promise.all([outils.bibliotheques().then(function () { avancer(35, T('Fond de carte')); }), outils.fond(plan.getAttribute('data-fond'))]
      .concat(BASSINS.map(function (b) { return zonesJson(b.zones); })))
      .then(function (r) { ouvrir(r[1], r.slice(2)); })
      .catch(echec);  // réseau ou bibliothèque indisponible : l'annuaire suit
  }
  // Une vue partagée (#zoom/lat/lon) n'est pas la première vue du globe : pas d'image fixe.
  if (affiche && partagee) { plan.removeChild(affiche.parentNode); affiche = null; }
  // L'image a le diamètre du globe de MapLibre : caméra à 1,5 hauteur de carte du point visé (champ de 36,87°),
  // rayon 512 × 2^zoom / (2π cos lat) px ; le disque vu de la caméra est un peu plus petit.
  function taille() {
    var R = 512 * Math.pow(2, OUVERTURE.zoom) / (2 * Math.PI * Math.cos(OUVERTURE.center[1] * Math.PI / 180));
    var f = 1.5 * plan.clientHeight;
    affiche.style.width = 2 * f * Math.tan(Math.asin(R / (f + R))) + 'px';
  }
  if (affiche) { taille(); window.addEventListener('resize', taille); }
  // Petit écran : le globe reste une image jusqu'au premier geste (MapLibre, des secondes de calcul sur un téléphone, recette B7).
  if (affiche && !large) {
    ['pointerdown', 'wheel'].forEach(function (type) { plan.addEventListener(type, charger, { once: true, passive: true }); });
  } else charger();
})();
