/* Nootic — fiche lieu : navires AIS au mouillage, relevé quotidien (etl/frequentation_ais.py, D032).
   Un instantané, partiel par nature : seuls les navires équipés d'un émetteur AIS et reçus par le réseau comptent.
   La ligne sous la carte le dit avec la date, l'heure et le détail par catégorie ; les points se posent sur la carte
   interactive, colorés par catégorie, grossis par taille, anonymes (au clic : catégorie et classe de taille, rien d'autre).
   Sans relevé (zone hors flux, fichier absent) ou relevé de plus de 7 jours : rien ne s'affiche. */
(function () {
  'use strict';
  var figure = document.querySelector('.l-carte[data-ais]');
  if (!figure) return;
  var ligne = figure.querySelector('.l-carte__ais');
  var integre = figure.querySelector('.l-carte__ais-donnees');
  if (integre) afficher(JSON.parse(integre.textContent));
  else if (window.fetch) {
    fetch(figure.getAttribute('data-ais')).then(function (r) { return r.ok ? r.json() : null; })
      .then(function (r) { if (r) afficher(r); }).catch(function () {});
  }

  // Catégories dans l'ordre d'affichage : [clé, singulier, pluriel]. Taille : classe → libellé.
  var CATEGORIES = [['voilier', 'voilier', 'voiliers'], ['moteur', 'bateau à moteur', 'bateaux à moteur'],
    ['passagers', 'navire à passagers', 'navires à passagers'], ['peche', 'bateau de pêche', 'bateaux de pêche'],
    ['commerce', 'navire de commerce ou de service', 'navires de commerce ou de service'], [null, 'de type inconnu', 'de type inconnu']];
  var TAILLES = { petit: 'moins de 12 m', moyen: '12 à 18 m', grand: 'plus de 18 m' };

  function detail(positions) {
    var comptes = {};
    positions.forEach(function (p) { var k = p[2] || 'inconnu'; comptes[k] = (comptes[k] || 0) + 1; });
    return CATEGORIES.filter(function (c) { return comptes[c[0] || 'inconnu']; })
      .map(function (c) { var n = comptes[c[0] || 'inconnu']; return n + ' ' + (n > 1 ? c[2] : c[1]); }).join(', ');
  }

  function afficher(r) {
    var releve = new Date(r.releve);
    var age = (Date.now() - releve.getTime()) / 3600000;
    if (!(age < 7 * 24)) return; // trop ancien pour parler du mouillage : la ligne reste cachée
    var jour = new Intl.DateTimeFormat('fr-FR', { timeZone: r.fuseau, day: 'numeric', month: 'long' }).format(releve);
    var heure = new Intl.DateTimeFormat('fr-FR', { timeZone: r.fuseau, hour: 'numeric', minute: '2-digit' }).format(releve);
    var quand = ' le ' + jour + ' à ' + heure + ' (heure locale)';
    ligne.textContent = '';
    var fort = ligne.appendChild(document.createElement('strong'));
    if (r.navires === 0) {
      fort.textContent = 'Aucun navire AIS détecté';
      ligne.classList.add('l-carte__ais--vide');
    } else {
      fort.textContent = r.navires + (r.navires > 1 ? ' navires AIS détectés' : ' navire AIS détecté');
    }
    ligne.appendChild(document.createTextNode((r.zone === 'approx' ? ' dans le secteur approximatif' : ' dans la zone de mouillage') + quand
      + (r.navires ? ' : ' + detail(r.positions) : '')
      + ' — estimation partielle : les bateaux sans émetteur AIS ne sont pas comptés' + (age > 36 ? ' ; relevé ancien.' : '.')));
    ligne.hidden = false;

    if (!r.positions.length) return;
    var points = { type: 'FeatureCollection', features: r.positions.map(function (p) {
      return { type: 'Feature', properties: { c: p[2] || 'inconnu', t: p[3] || '' }, geometry: { type: 'Point', coordinates: [p[0], p[1]] } };
    }) };
    var poser = function (carte) {
      var couche = function () {
        if (carte.getSource('ais')) return;
        var c = function (nom) { return getComputedStyle(figure).getPropertyValue('--' + nom).trim(); };
        var rayon = function (petit, grand) { return ['match', ['get', 't'], 'petit', petit, 'grand', grand, (petit + grand) / 2]; };
        carte.addSource('ais', { type: 'geojson', data: points });
        carte.addLayer({ id: 'ais-navires', type: 'circle', source: 'ais',
          paint: { 'circle-radius': ['interpolate', ['linear'], ['zoom'], 12, rayon(2.5, 4), 16, rayon(4, 8)],
                   'circle-color': ['match', ['get', 'c'], 'voilier', c('encre'), 'moteur', c('large'), 'inconnu', c('encre-douce'), c('alerte')],
                   'circle-stroke-color': c('fond'), 'circle-stroke-width': 1.5 } });
        carte.on('mouseenter', 'ais-navires', function () { carte.getCanvas().style.cursor = 'pointer'; });
        carte.on('mouseleave', 'ais-navires', function () { carte.getCanvas().style.cursor = ''; });
        carte.on('click', 'ais-navires', function (e) {
          var p = e.features[0].properties;
          var cat = CATEGORIES.filter(function (x) { return (x[0] || 'inconnu') === p.c; })[0];
          var el = document.createElement('div');
          el.className = 'l-repere__bulle';
          var type = el.appendChild(document.createElement('p'));
          type.className = 'l-repere__type';
          type.textContent = 'Navire AIS, relevé du jour';
          var nom = el.appendChild(document.createElement('p'));
          nom.className = 'l-repere__nom';
          nom.textContent = (cat ? cat[1].charAt(0).toUpperCase() + cat[1].slice(1) : 'Navire') + (TAILLES[p.t] ? ', ' + TAILLES[p.t] : '');
          new maplibregl.Popup({ offset: 10, maxWidth: '240px' }).setLngLat(e.features[0].geometry.coordinates).setDOMContent(el).addTo(carte);
        });
      };
      carte.on('style.load', couche); // le style change avec le thème : la couche se repose à chaque fois
      if (carte.isStyleLoaded()) couche();
    };
    if (figure.nooticCarte) poser(figure.nooticCarte);
    else figure.addEventListener('nootic:carte', function (e) { poser(e.detail); });
  }
})();
