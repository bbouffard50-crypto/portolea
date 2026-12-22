/* Portolea — page de pays ou d'île : carte des mouillages et ports, chargée quand elle approche de l'écran. site.js et carte.js d'abord. */
(function () {
  'use strict';
  var figure = document.querySelector('.z-carte[data-zone-fond]');
  var outils = window.portolea && window.portolea.carte;
  if (!figure || !outils) return;
  var escales = JSON.parse(figure.querySelector('[data-points]').textContent);
  var pictos = JSON.parse(figure.querySelector('[data-icones]').textContent);

  var P = window.portolea, T = P.T, creer = P.creer;
  function bulle(x) {
    var boite = creer('div', 'l-repere__bulle');
    boite.appendChild(creer('p', 'l-repere__type', T(x.s)));
    boite.appendChild(creer('p', 'l-repere__nom', x.n));
    if (x.q) boite.appendChild(creer('p', null, x.q.toLocaleString(document.documentElement.lang || 'fr', { minimumFractionDigits: 1 }) + '/10'));
    if (x.u) {
      var lien = creer('a', 'n-btn n-btn--secondaire', T('Ouvrir la fiche'));
      lien.href = x.u;
      boite.appendChild(lien);
    } else boite.appendChild(creer('p', 'l-repere__type', T('Fiche à venir')));
    return boite;
  }

  // Repères de carte (reperes.py, D112) : la page donne le SVG de chaque repère présent, avec la rose des vents (`cle`) et
  // sans (`cle-s`, carte dézoomée) ; 80 px, affiché à 40 à la taille 1.
  function repere(carte, cle, pret) {
    var image = new Image(80, 80);
    image.onload = function () { if (!carte.hasImage(cle)) carte.addImage(cle, image, { pixelRatio: 2 }); pret(); };
    image.onerror = pret;
    image.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(pictos[cle]);
  }
  var cles = Object.keys(pictos);

  function ouvrir(archive) {
    outils.protocoles(archive, outils.polices(figure.getAttribute('data-zone-polices')));
    var points = { type: 'FeatureCollection', features: escales.map(function (x, i) {
      return { type: 'Feature', id: i, geometry: { type: 'Point', coordinates: [x.lo, x.la] }, properties: { n: x.n.split(/ \/ | : |, /)[0], t: x.t, p: x.p } };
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
      // Vue d'un pays entier : Madère ou les Açores n'y font que quelques pixels, les repères semblaient en pleine mer.
      // Un liseré couleur terre, bordé d'un trait clair, grossit les îles tant que la carte est dézoomée ; il s'efface au zoom 8.
      var etiquette = carte.getStyle().layers.find(function (l) { return l.type === 'symbol'; });
      var lisere = ['interpolate', ['linear'], ['zoom'], 3, 14, 6, 8, 8, 0];
      carte.addLayer({ id: 'iles-bord', type: 'line', source: 'protomaps', 'source-layer': 'earth', maxzoom: 8,
        paint: { 'line-color': c('trait-fort'), 'line-width': 1.5, 'line-gap-width': lisere } }, etiquette && etiquette.id);
      carte.addLayer({ id: 'iles', type: 'line', source: 'protomaps', 'source-layer': 'earth', maxzoom: 8,
        paint: { 'line-color': c('sable'), 'line-width': lisere } }, etiquette && etiquette.id);
      var attente = cles.length;
      function pret() {
        if (--attente > 0 || carte.getSource('escales')) return;
        carte.addSource('escales', { type: 'geojson', data: points });
        // Vue large : les repères seuls ; à partir du zoom 10, leur nom dessous quand il a la place.
        carte.addLayer({ id: 'escales', type: 'symbol', source: 'escales', layout: {
          'icon-image': ['step', ['zoom'], ['concat', ['get', 't'], '-s'], 9.5, ['get', 't']],
          'icon-size': ['interpolate', ['linear'], ['zoom'], 4, 0.35, 7, 0.7, 12, 1, 15, 1.2],
          'icon-allow-overlap': true, 'icon-ignore-placement': true, 'symbol-sort-key': ['get', 'p'],
          'text-field': ['step', ['zoom'], '', 10, ['get', 'n']], 'text-font': ['Noto Sans Medium'], 'text-size': 12,
          'text-offset': [0, 1.2], 'text-anchor': 'top', 'text-optional': true, 'text-max-width': 9 },
          paint: { 'text-color': c('encre'), 'text-halo-color': c('fond'), 'text-halo-width': 1.5 } });
      }
      cles.forEach(function (cle) { repere(carte, cle, pret); });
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
