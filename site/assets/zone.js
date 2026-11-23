/* Nootic — page de pays ou d'île : carte des mouillages et ports, chargée quand elle approche de l'écran. site.js et carte.js d'abord. */
(function () {
  'use strict';
  var figure = document.querySelector('.z-carte[data-zone-fond]');
  var outils = window.nootic && window.nootic.carte;
  if (!figure || !outils) return;
  var escales = JSON.parse(figure.querySelector('[data-points]').textContent);

  function creer(balise, classe, texte) {
    var el = document.createElement(balise);
    if (classe) el.className = classe;
    if (texte) el.textContent = texte;
    return el;
  }
  function bulle(x) {
    var boite = creer('div', 'l-repere__bulle');
    boite.appendChild(creer('p', 'l-repere__type', x.s));
    boite.appendChild(creer('p', 'l-repere__nom', x.n));
    if (x.u) {
      var lien = creer('a', 'n-btn n-btn--secondaire', 'Ouvrir la fiche');
      lien.href = x.u;
      boite.appendChild(lien);
    } else boite.appendChild(creer('p', 'l-repere__type', 'Fiche à venir'));
    return boite;
  }

  function ouvrir(archive) {
    outils.protocoles(archive, outils.polices(figure.getAttribute('data-zone-polices')));
    var points = { type: 'FeatureCollection', features: escales.map(function (x, i) {
      return { type: 'Feature', id: i, geometry: { type: 'Point', coordinates: [x.lo, x.la] }, properties: { n: x.n.split(/ \/ | : |, /)[0], t: x.t } };
    }) };
    var lo = escales.map(function (x) { return x.lo; }), la = escales.map(function (x) { return x.la; });
    var carte;
    try {
      carte = new maplibregl.Map({
        container: figure.querySelector('.l-carte__vue'), style: outils.style(figure), locale: outils.TEXTES, attributionControl: { compact: true },
        bounds: [[Math.min.apply(null, lo) - 0.02, Math.min.apply(null, la) - 0.02], [Math.max.apply(null, lo) + 0.02, Math.max.apply(null, la) + 0.02]],
        fitBoundsOptions: { padding: 32, maxZoom: 12 }, maxZoom: 15,
        cooperativeGestures: true, dragRotate: false, pitchWithRotate: false, touchPitch: false
      });
    } catch (erreur) { return; }  // pas de WebGL : la carte reste vide, la liste des escales suit
    carte.touchZoomRotate.disableRotation();
    carte.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'top-right');
    carte.addControl(new maplibregl.FullscreenControl({ container: figure }), 'top-right');
    carte.on('style.load', function () {
      var calcule = getComputedStyle(figure);
      var c = function (nom) { return calcule.getPropertyValue('--' + nom).trim(); };
      carte.addSource('escales', { type: 'geojson', data: points });
      carte.addLayer({ id: 'escales', type: 'circle', source: 'escales', paint: {
        'circle-radius': ['interpolate', ['linear'], ['zoom'], 6, 4, 12, 8],
        'circle-color': ['match', ['get', 't'], 'port', c('encre'), c('large')],
        'circle-stroke-color': c('surface'), 'circle-stroke-width': 1.5 } });
      carte.addLayer({ id: 'noms', type: 'symbol', source: 'escales', minzoom: 9, layout: {
        'text-field': ['get', 'n'], 'text-font': ['Noto Sans Medium'], 'text-size': 12,
        'text-offset': [0, 0.9], 'text-anchor': 'top', 'text-optional': true },
        paint: { 'text-color': c('encre'), 'text-halo-color': c('fond'), 'text-halo-width': 1.5 } });
    });
    carte.on('click', 'escales', function (e) {
      var x = escales[e.features[0].id];
      new maplibregl.Popup({ offset: 12, maxWidth: '260px' }).setLngLat([x.lo, x.la]).setDOMContent(bulle(x)).addTo(carte);
    });
    carte.on('mouseenter', 'escales', function () { carte.getCanvas().style.cursor = 'pointer'; });
    carte.on('mouseleave', 'escales', function () { carte.getCanvas().style.cursor = ''; });
    window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', function () { carte.setStyle(outils.style(figure)); });
  }

  function charger() {
    Promise.all([outils.bibliotheques(), outils.fond(figure.getAttribute('data-zone-fond'))])
      .then(function (r) { ouvrir(r[1]); })
      .catch(function () {});  // réseau ou bibliothèque indisponible : le fond uni reste
  }
  // Le fond pèse plus d'un mégaoctet : on attend que la carte approche de l'écran.
  if (!('IntersectionObserver' in window)) return charger();
  var guet = new IntersectionObserver(function (entrees) {
    if (entrees[0].isIntersecting) { guet.disconnect(); charger(); }
  }, { rootMargin: '400px' });
  guet.observe(figure);
})();
