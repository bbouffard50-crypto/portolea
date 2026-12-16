/* Portolea — la carte du monde (/fr/carte/, D060 lot B, D109) : le globe, la Terre photographiée par la NASA, les bassins nommés ;
   en zoomant, la carte vectorielle du monde puis le fond de chaque bassin et ses zones, pays de loin et îles de près.
   Le survol allume un nom, un clic ou un toucher ouvre la page de la zone. site.js et carte.js d'abord.
   Les bassins sont décrits par les liens de .m-plan__bassins (nom, fond, zones, emprise, vue) : la traduction des pages
   traduit leurs noms et leurs adresses comme le reste. data-cadre : la page d'un bassin s'ouvre sur lui plutôt que sur le globe. */
(function () {
  'use strict';
  var plan = document.querySelector('.m-plan[data-fond]');
  var outils = window.portolea && window.portolea.carte;
  if (!plan || !outils) return;
  var aller = window.portolea.aller, T = window.portolea.T;
  var attente = plan.querySelector('.m-plan__attente');
  var affiche = plan.querySelector('.m-plan__globe');  // la première vue du globe en image fixe (page_carte.AFFICHE)
  var large = window.matchMedia('(min-width: 900px)').matches;
  var OUVERTURE = { center: [-30, 27], zoom: large ? 2.1 : 0.8 };  // la première vue, celle de l'image fixe (etl/terre.py)
  var BASSINS = [].map.call(plan.querySelectorAll('.m-plan__bassins a'), function (a) {
    return { cle: a.getAttribute('data-bassin'), n: a.textContent.trim(), fond: a.getAttribute('data-fond'), zones: a.getAttribute('data-zones'),
      emprise: JSON.parse(a.getAttribute('data-emprise')), vue: JSON.parse(a.getAttribute('data-vue')) };
  });
  var SEUIL = 4;  // le fond mondial s'arrête au zoom 4 : au-delà, le fond du bassin prend le relais, ses zones avec lui
  var PRES = 3.5;  // zoom à partir duquel Portolea nomme ses pays, quand le nom du bassin s'est effacé
  var HORS_BASSIN = 6;  // zoom maximal loin des bassins, où il n'y a rien de plus à montrer
  var NET = SEUIL + 0.6;  // fin du fondu : la carte a remplacé la photo
  var FONDU = ['interpolate', ['linear'], ['zoom'], SEUIL, 0, NET, 1];  // la carte se dessine sur la photo
  var COUCHES = ['zones-pays', 'zones-iles', 'cible-pays', 'cible-iles'];
  var PAYS = ['in', ['get', 'nv'], ['literal', ['pays', 'seul']]];  // nommés de loin, en capitales
  var ILES = ['!=', ['get', 'nv'], 'pays'];  // nommées de près (un pays « seul » est les deux)

  function dans(b, lon, lat) {
    return lon >= b.emprise[0][0] && lon <= b.emprise[1][0] && lat >= b.emprise[0][1] && lat <= b.emprise[1][1];
  }
  // Une couche du fond Protomaps posée sur la photo : remplissages transparents de loin, noms blancs sur halo sombre.
  function surPhoto(l) {
    var paint = Object.assign({}, l.paint);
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
    var couches = base.layers.filter(function (l) { return l.type !== 'background'; });
    var emprises = { type: 'MultiPolygon', coordinates: BASSINS.map(function (b) {
      var o = b.emprise[0][0], s = b.emprise[0][1], e = b.emprise[1][0], n = b.emprise[1][1];
      return [[[o, s], [e, s], [e, n], [o, n], [o, s]]];
    }) };
    var sources = Object.assign(base.sources, {
      terre: { type: 'raster', url: 'pmtiles://terre', tileSize: 256, attribution: 'NASA' },
      nuages: { type: 'raster', url: 'pmtiles://nuages', tileSize: 256 } });
    var layers = [{ id: 'espace', type: 'background', paint: { 'background-color': '#000' } },
      { id: 'terre', type: 'raster', source: 'terre', paint: { 'raster-fade-duration': 0 } },
      { id: 'nuages', type: 'raster', source: 'nuages', maxzoom: 3.5, paint: { 'raster-fade-duration': 0,
        'raster-opacity': ['interpolate', ['linear'], ['zoom'], 2.5, 1, 3.5, 0] } }];
    var hors = ['!', ['within', emprises]];
    couches.forEach(function (l) {
      if (l.type !== 'symbol') { layers.push(surPhoto(l)); return; }
      var pays = l.id === 'places_country';
      [etage(l, 0, pays ? PRES : SEUIL), pays && etage(l, PRES, SEUIL, sansNosPays),
        etage(l, SEUIL, 24, pays ? ['all', hors, sansNosPays] : hors)].forEach(function (x, i) {
        if (x) layers.push(surPhoto(Object.assign(x, { id: l.id + '-' + i })));
      });
    });
    BASSINS.forEach(function (b) {
      sources[b.cle] = Object.assign({}, base.sources.protomaps, { url: 'pmtiles://' + b.cle });
      couches.forEach(function (l) {
        var x = etage(l, SEUIL, 24, l.id === 'places_country' ? sansNosPays : null);
        if (x) layers.push(surPhoto(Object.assign(x, { id: b.cle + '-' + l.id, source: b.cle })));
      });
    });
    return Object.assign(base, { projection: { type: 'globe' }, sources: sources, layers: layers,
      sky: { 'atmosphere-blend': ['interpolate', ['linear'], ['zoom'], 0, 1, 5, 1, 7, 0] } });
  }

  function ouvrir(archive, listes) {
    var archives = { terre: { url: plan.getAttribute('data-terre') }, nuages: { url: plan.getAttribute('data-nuages') } };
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
    var cadre = BASSINS.filter(function (b) { return b.cle === plan.getAttribute('data-cadre'); })[0];
    var carte;
    try {
      // La page est la carte : la molette zoome et un doigt fait tourner le globe (pas de gestes coopératifs, contrairement aux fiches).
      // L'adresse garde la vue (#zoom/lat/lon) : un lien partagé ou le retour arrière la retrouvent.
      carte = new maplibregl.Map(Object.assign({
        container: plan.querySelector('.m-plan__vue'), style: style(nomsPays), locale: outils.TEXTES, attributionControl: { compact: true },
        minZoom: 0.3, maxZoom: 10, hash: true, dragRotate: false, pitchWithRotate: false, touchPitch: false
      }, cadre ? { bounds: cadre.vue, fitBoundsOptions: { padding: large ? 0 : 8 } } : OUVERTURE));
    } catch (erreur) { echec(); return; }  // pas de WebGL : l'annuaire suit
    carte.touchZoomRotate.disableRotation();
    carte.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'top-right');
    // Me localiser : la position reste dans le navigateur, rien n'est envoyé. Sans clic, on ne la demande jamais ;
    // déjà autorisée, la carte s'y rend d'elle-même à l'ouverture du globe.
    var ici = new maplibregl.GeolocateControl({ positionOptions: { enableHighAccuracy: false, timeout: 10000 },
      fitBoundsOptions: { maxZoom: 8, duration: 2500 }, trackUserLocation: false, showAccuracyCircle: false });
    carte.addControl(ici, 'top-right');
    if (!cadre && !location.hash && navigator.permissions) {
      navigator.permissions.query({ name: 'geolocation' }).then(function (r) {
        if (r.state === 'granted') carte.once('idle', function () { ici.trigger(); });
      }).catch(function () {});
    }
    // Loin des bassins, le fond mondial n'a plus rien à montrer au-delà de HORS_BASSIN.
    carte.on('move', function () {
      var c = carte.getCenter();
      carte.setMaxZoom(BASSINS.some(function (b) { return dans(b, c.lng, c.lat); }) ? 10 : HORS_BASSIN);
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
      cible('cible-pays', PAYS, { minzoom: PRES, maxzoom: 6.5 });
      cible('cible-iles', ILES, { minzoom: 5.5 });
      // Les bassins, de loin : le globe les nomme, un clic y mène.
      carte.addLayer({ id: 'bassins', type: 'symbol', source: 'bassins', maxzoom: PRES, layout: {
        'text-field': ['upcase', ['get', 'n']], 'text-font': ['Noto Sans Medium'], 'text-letter-spacing': 0.2, 'text-padding': 8,
        'text-size': ['interpolate', ['linear'], ['zoom'], 1, 14, 3.5, 22], 'text-allow-overlap': true },
        paint: { 'text-color': ['case', survol, c('large'), '#fff'], 'text-halo-color': 'rgba(0,0,0,0.7)', 'text-halo-width': 1.5,
          'text-opacity': ['interpolate', ['linear'], ['zoom'], 3, 1, PRES, 0] } });
      // Noms des zones, posés en dernier : ils l'emportent sur les étiquettes des fonds. Pays de loin, îles de près.
      // Les noms s'écartent de leur point plutôt que de disparaître quand ils se gênent (arc serré des Petites Antilles).
      var place = { 'text-variable-anchor': ['center', 'top', 'bottom', 'left', 'right'], 'text-radial-offset': 0.4, 'text-justify': 'auto' };
      var encre = function (pres) {
        return ['step', ['zoom'], '#fff', SEUIL + 0.3, c(pres)];  // sans l'état de survol : MapLibre ne calculerait la couleur qu'aux zooms entiers
      };
      var halo = ['step', ['zoom'], 'rgba(0,0,0,0.7)', SEUIL + 0.3, c('fond')];
      carte.addLayer({ id: 'zones-pays', type: 'symbol', source: 'zones', filter: PAYS, minzoom: PRES, maxzoom: 6.5, layout: Object.assign({
        'text-field': ['upcase', ['get', 'n']], 'text-font': ['Noto Sans Medium'], 'text-letter-spacing': 0.12, 'text-padding': 6,
        'text-size': ['interpolate', ['linear'], ['zoom'], 3, 11, 6, 14] }, place),
        paint: { 'text-color': encre('encre-douce'), 'text-halo-color': halo, 'text-halo-width': 1.5 } });
      carte.addLayer({ id: 'zones-iles', type: 'symbol', source: 'zones', filter: ILES, minzoom: 5.5, layout: Object.assign({
        'text-field': ['get', 'n'], 'text-font': ['Noto Sans Medium'], 'text-padding': 4,
        'text-size': ['interpolate', ['linear'], ['zoom'], 5.5, 12, 9, 15] }, place),
        paint: { 'text-color': encre('encre'), 'text-halo-color': halo, 'text-halo-width': 1.5 } });
    });
    // L'image fixe s'efface quand le globe est dessiné, ou dès que l'on bouge la carte.
    var prete = function () { plan.classList.add('m-plan--prete'); };
    carte.once('idle', prete);
    carte.once('movestart', prete);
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
    carte.on('mousemove', function (e) { allumer(sous(e.point)); });
    carte.on('mouseout', function () { allumer(null); });
    carte.on('click', function (e) {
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
    Promise.all([outils.bibliotheques(), outils.fond(plan.getAttribute('data-fond'))].concat(BASSINS.map(function (b) { return zonesJson(b.zones); })))
      .then(function (r) { ouvrir(r[1], r.slice(2)); })
      .catch(echec);  // réseau ou bibliothèque indisponible : l'annuaire suit
  }
  // Une vue partagée (#zoom/lat/lon) n'est pas la première vue du globe : pas d'image fixe.
  if (affiche && location.hash) { plan.removeChild(affiche.parentNode); affiche = null; }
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
