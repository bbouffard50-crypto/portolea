/* Portolea — carte des Antilles (/fr/carte/, D060 lot B) : les zones sur le fond du bassin, pays de loin et îles de près ;
   le survol allume un nom, un clic ou un toucher ouvre la page de la zone. site.js et carte.js d'abord. */
(function () {
  'use strict';
  var plan = document.querySelector('.m-plan[data-fond]');
  var outils = window.portolea && window.portolea.carte;
  if (!plan || !outils) return;
  var aller = window.portolea.aller, T = window.portolea.T;
  var attente = plan.querySelector('.m-plan__attente');
  var COUCHES = ['zones-pays', 'zones-iles', 'halo-pays', 'halo-iles'];
  var PAYS = ['in', ['get', 'nv'], ['literal', ['pays', 'seul']]];  // nommés de loin, en capitales
  var ILES = ['!=', ['get', 'nv'], 'pays'];  // nommées de près (un pays « seul » est les deux)
  // Vue d'ouverture choisie par le fondateur : de la Jamaïque à la Barbade, la mer des Caraïbes au centre, l'arc des
  // Petites Antilles à droite. Sur écran étroit, on part de la Jamaïque pour que l'arc reste lisible.
  var VUE = [[-85.5, 9.3], [-58.1, 21.1]];
  var VUE_ETROITE = [[-79, 9.3], [-58.1, 21.1]];
  var LIMITES = [[-92, 4], [-52, 32]];
  // D109 : la carte d'un autre bassin porte sa vue et ses limites.
  if (plan.getAttribute('data-vue')) {
    VUE = VUE_ETROITE = JSON.parse(plan.getAttribute('data-vue'));
    LIMITES = JSON.parse(plan.getAttribute('data-limites'));
  }

  function ouvrir(archive, zones) {
    outils.protocoles(archive, outils.polices(plan.getAttribute('data-polices')));
    var points = { type: 'FeatureCollection', features: zones.map(function (z, i) {
      return { type: 'Feature', id: i, geometry: { type: 'Point', coordinates: [z.ce[1], z.ce[0]] }, properties: { n: z.n, nv: z.nv } };
    }) };
    var large = window.matchMedia('(min-width: 900px)').matches;
    var carte;
    try {
      // La page est la carte : la molette zoome et un doigt la déplace (pas de gestes coopératifs, contrairement aux fiches).
      carte = new maplibregl.Map({
        container: plan.querySelector('.m-plan__vue'), style: outils.style(plan), locale: outils.TEXTES, attributionControl: { compact: true },
        bounds: large ? VUE : VUE_ETROITE, fitBoundsOptions: { padding: large ? 0 : 8 },
        maxBounds: LIMITES, minZoom: 3, maxZoom: 10,
        dragRotate: false, pitchWithRotate: false, touchPitch: false
      });
    } catch (erreur) { echec(); return; }  // pas de WebGL : le fond uni reste, l'annuaire suit
    carte.touchZoomRotate.disableRotation();
    carte.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'top-right');
    var survol = ['boolean', ['feature-state', 'survol'], false];
    carte.on('style.load', function () {
      var calcule = getComputedStyle(plan);
      var c = function (nom) { return calcule.getPropertyValue('--' + nom).trim(); };
      carte.addSource('zones', { type: 'geojson', data: points });
      // Le fond ne nomme plus les pays que Portolea nomme déjà (le continent garde les siens).
      var nomsPays = ['literal', zones.filter(function (z) { return z.nv === 'pays' || z.nv === 'seul'; }).map(function (z) { return z.n; })];
      if (carte.getLayer('places_country')) {
        carte.setFilter('places_country', ['all', ['==', ['get', 'kind'], 'country'],
          ['!', ['any', ['in', ['get', 'name'], nomsPays], ['in', ['coalesce', ['get', 'name:fr'], ''], nomsPays]]]]);
      }
      // Halo sous le nom survolé, et cible du doigt autour du point ; comme les noms, les pays de loin et les îles de près.
      function halo(id, filtre, zooms) {
        carte.addLayer(Object.assign({ id: id, type: 'circle', source: 'zones', filter: filtre, paint: {
          'circle-radius': ['interpolate', ['linear'], ['zoom'], 3, 14, 8, 36], 'circle-color': c('large'),
          'circle-opacity': ['case', survol, 0.18, 0], 'circle-stroke-color': c('large'), 'circle-stroke-width': ['case', survol, 1.5, 0] } }, zooms));
      }
      halo('halo-pays', PAYS, { maxzoom: 6.5 });
      halo('halo-iles', ILES, { minzoom: 5.5 });
      // Noms des zones, posés en dernier : ils l'emportent sur les étiquettes du fond. Pays de loin, îles de près.
      // Les noms s'écartent de leur point plutôt que de disparaître quand ils se gênent (arc serré des Petites Antilles).
      var place = { 'text-variable-anchor': ['center', 'top', 'bottom', 'left', 'right'], 'text-radial-offset': 0.4, 'text-justify': 'auto' };
      carte.addLayer({ id: 'zones-pays', type: 'symbol', source: 'zones', filter: PAYS, maxzoom: 6.5, layout: Object.assign({
        'text-field': ['upcase', ['get', 'n']], 'text-font': ['Noto Sans Medium'], 'text-letter-spacing': 0.12, 'text-padding': 6,
        'text-size': ['interpolate', ['linear'], ['zoom'], 3, 11, 6, 14] }, place),
        paint: { 'text-color': ['case', survol, c('large'), c('encre-douce')], 'text-halo-color': c('fond'), 'text-halo-width': 1.5 } });
      carte.addLayer({ id: 'zones-iles', type: 'symbol', source: 'zones', filter: ILES, minzoom: 5.5, layout: Object.assign({
        'text-field': ['get', 'n'], 'text-font': ['Noto Sans Medium'], 'text-padding': 4,
        'text-size': ['interpolate', ['linear'], ['zoom'], 5.5, 12, 9, 15] }, place),
        paint: { 'text-color': ['case', survol, c('large'), c('encre')], 'text-halo-color': c('fond'), 'text-halo-width': 1.5 } });
    });
    carte.on('load', function () { plan.classList.add('m-plan--prete'); });
    window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', function () { carte.setStyle(outils.style(plan)); });

    // Survol : la zone s'allume et le curseur dit qu'on peut l'ouvrir ; clic ou toucher : sa page.
    var allumee = null;
    function allumer(i) {
      if (allumee === i) return;
      if (allumee !== null) carte.setFeatureState({ source: 'zones', id: allumee }, { survol: false });
      allumee = i;
      if (i !== null) carte.setFeatureState({ source: 'zones', id: i }, { survol: true });
      carte.getCanvas().style.cursor = i !== null ? 'pointer' : '';
    }
    function sous(point) {
      if (!carte.getLayer('zones-iles')) return null;  // le style se recharge (jour, nuit)
      var f = carte.queryRenderedFeatures(point, { layers: COUCHES })[0];
      return f ? f.id : null;
    }
    carte.on('mousemove', function (e) { allumer(sous(e.point)); });
    carte.on('mouseout', function () { allumer(null); });
    carte.on('click', function (e) {
      var i = sous(e.point);
      if (i === null) return;
      allumer(i);
      aller(zones[i].u);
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
  Promise.all([outils.bibliotheques(), outils.fond(plan.getAttribute('data-fond')), zonesJson(plan.getAttribute('data-zones'))])
    .then(function (r) { ouvrir(r[1], r[2]); })
    .catch(echec);  // réseau ou bibliothèque indisponible : le fond uni reste, l'annuaire suit
})();
