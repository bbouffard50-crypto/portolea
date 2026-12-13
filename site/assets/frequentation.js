/* Portolea — fiche lieu : navires AIS au mouillage, relevé quotidien (etl/frequentation_ais.py, D032).
   Un instantané, partiel par nature : seuls les navires équipés d'un émetteur AIS et reçus par le réseau comptent.
   La ligne sous la carte le dit avec la date, l'heure et le détail par catégorie ; sur la carte interactive, un picto par
   navire (voilier, moteur, cargo, pêche, passagers, inconnu : les mêmes que dans la ligne), grossi par taille, anonyme
   (au clic : catégorie et classe de taille, rien d'autre). Les pictos viennent de la page (`.l-carte__ais-icones`).
   Sans relevé (zone hors flux, fichier absent) ou relevé de plus de 7 jours : rien ne s'affiche. */
(function () {
  'use strict';
  var figure = document.querySelector('.l-carte[data-ais]');
  if (!figure) return;
  var ligne = figure.querySelector('.l-carte__ais');
  var P = window.portolea, T = P.T;
  var ICONES = JSON.parse(figure.querySelector('.l-carte__ais-icones').textContent);  // catégorie → tracés SVG (24 × 24)
  var integre = figure.querySelector('.l-carte__ais-donnees');
  if (integre) afficher(JSON.parse(integre.textContent));
  else if (window.fetch) {
    fetch(figure.getAttribute('data-ais')).then(function (r) { return r.ok ? r.json() : null; })
      .then(function (r) { if (r) afficher(r); }).catch(function () {});
  }

  // Catégories dans l'ordre d'affichage : [clé, singulier, pluriel]. Taille : classe → libellé.
  var CATEGORIES = [['voilier', T('voilier'), T('voiliers')], ['moteur', T('bateau à moteur'), T('bateaux à moteur')],
    ['passagers', T('navire à passagers'), T('navires à passagers')], ['peche', T('bateau de pêche'), T('bateaux de pêche')],
    ['commerce', T('navire de commerce ou de service'), T('navires de commerce ou de service')], [null, T('de type inconnu'), T('de type inconnu')]];
  var TAILLES = { petit: T('moins de 12 m'), moyen: T('12 à 18 m'), grand: T('plus de 18 m') };

  function picto(cle) {
    var svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    svg.setAttribute('class', 'lucide');
    svg.setAttribute('viewBox', '0 0 24 24');
    svg.setAttribute('aria-hidden', 'true');
    svg.innerHTML = ICONES[cle];
    return svg;
  }

  // « 5 voiliers, 1 bateau à moteur, 1 de type inconnu », chaque catégorie précédée de son picto : la ligne sert de légende.
  function detail(positions) {
    var comptes = {};
    positions.forEach(function (p) { var k = p[2] || 'inconnu'; comptes[k] = (comptes[k] || 0) + 1; });
    var morceaux = document.createDocumentFragment();
    CATEGORIES.filter(function (c) { return comptes[c[0] || 'inconnu']; }).forEach(function (c, i) {
      var k = c[0] || 'inconnu', n = comptes[k];
      if (i) morceaux.appendChild(document.createTextNode(', '));
      morceaux.appendChild(picto(k));
      morceaux.appendChild(document.createTextNode(n + ' ' + (n > 1 ? c[2] : c[1])));
    });
    return morceaux;
  }

  function afficher(r) {
    var releve = new Date(r.releve);
    var age = (Date.now() - releve.getTime()) / 3600000;
    if (!(age < 7 * 24)) return; // trop ancien pour parler du mouillage : la ligne reste cachée
    var jour = P.date(r.releve, { timeZone: r.fuseau, day: 'numeric', month: 'long' });
    var heure = P.date(r.releve, { timeZone: r.fuseau, hour: 'numeric', minute: '2-digit' });
    var quand = ' ' + T('le {jour} à {heure} (heure locale)', { jour: jour, heure: heure });
    ligne.textContent = '';
    var fort = ligne.appendChild(document.createElement('strong'));
    if (r.navires === 0) {
      fort.textContent = T('Aucun navire AIS détecté');
      ligne.classList.add('l-carte__ais--vide');
    } else {
      fort.textContent = r.navires > 1 ? T('{n} navires AIS détectés', { n: r.navires }) : T('{n} navire AIS détecté', { n: r.navires });
    }
    ligne.appendChild(document.createTextNode(' ' + (r.zone === 'approx' ? T('dans le secteur approximatif') : T('dans la zone de mouillage')) + quand
      + (r.navires ? ' : ' : '')));
    if (r.navires) ligne.appendChild(detail(r.positions));
    ligne.appendChild(document.createTextNode(' — ' + (age > 36 ? T('estimation partielle : les bateaux sans émetteur AIS ne sont pas comptés ; relevé ancien.')
      : T('estimation partielle : les bateaux sans émetteur AIS ne sont pas comptés.'))));
    ligne.hidden = false;

    if (!r.positions.length) return;
    var points = { type: 'FeatureCollection', features: r.positions.map(function (p) {
      return { type: 'Feature', properties: { c: p[2] || 'inconnu', t: p[3] || '' }, geometry: { type: 'Point', coordinates: [p[0], p[1]] } };
    }) };
    var poser = function (carte) {
      var c = function (nom) { return getComputedStyle(figure).getPropertyValue('--' + nom).trim(); };
      // Un picto par catégorie, dessiné en image aux couleurs du thème : disque `fond` cerclé d'`encre` (pointillé pour
      // l'inconnu), tracé `encre` ; plus petit que les repères du design system, pour ne pas se confondre avec eux.
      var image = function (cle, pret) {
        var inconnu = cle === 'inconnu';
        var svg = '<svg xmlns="http://www.w3.org/2000/svg" width="40" height="40"><circle cx="20" cy="20" r="17" fill="' + c('fond')
          + '" stroke="' + c(inconnu ? 'encre-douce' : 'encre') + '" stroke-width="2"' + (inconnu ? ' stroke-dasharray="3 3"' : '') + '/>'
          + '<g transform="translate(8 8)" fill="none" stroke="' + c('encre') + '" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
          + ICONES[cle] + '</g></svg>';
        var img = new Image(40, 40);
        img.onload = function () {
          if (carte.hasImage('ais-' + cle)) carte.removeImage('ais-' + cle);
          carte.addImage('ais-' + cle, img, { pixelRatio: 2 });
          pret();
        };
        img.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg);
      };
      var couche = function () {
        if (carte.getSource('ais')) return;
        carte.addSource('ais', { type: 'geojson', data: points });
        var cles = Object.keys(ICONES), attente = cles.length;
        var taille = ['match', ['get', 't'], 'petit', 0.85, 'grand', 1.2, 1];  // classe de longueur → facteur d'échelle
        cles.forEach(function (cle) { image(cle, function () {
          if (--attente || !carte.getSource('ais')) return;  // la dernière image posée ajoute la couche, sauf si le style a changé entre-temps
          carte.addLayer({ id: 'ais-navires', type: 'symbol', source: 'ais', layout: {
            'icon-image': ['concat', 'ais-', ['get', 'c']],
            'icon-size': ['interpolate', ['linear'], ['zoom'], 12, ['*', 0.9, taille], 16, ['*', 1.3, taille]],
            'icon-allow-overlap': true, 'icon-ignore-placement': true } });
          ecouter();
        }); });
      };
      var ecouter = function () {
        carte.on('mouseenter', 'ais-navires', function () { carte.getCanvas().style.cursor = 'pointer'; });
        carte.on('mouseleave', 'ais-navires', function () { carte.getCanvas().style.cursor = ''; });
        carte.on('click', 'ais-navires', function (e) {
          var p = e.features[0].properties;
          var cat = CATEGORIES.filter(function (x) { return (x[0] || 'inconnu') === p.c; })[0];
          var el = document.createElement('div');
          el.className = 'l-repere__bulle';
          var type = el.appendChild(document.createElement('p'));
          type.className = 'l-repere__type';
          type.textContent = T('Navire AIS, relevé du jour');
          var nom = el.appendChild(document.createElement('p'));
          nom.className = 'l-repere__nom';
          nom.textContent = (cat ? cat[1].charAt(0).toUpperCase() + cat[1].slice(1) : T('Navire')) + (TAILLES[p.t] ? ', ' + TAILLES[p.t] : '');
          new maplibregl.Popup({ offset: 14, maxWidth: '240px' }).setLngLat(e.features[0].geometry.coordinates).setDOMContent(el).addTo(carte);
        });
      };
      carte.on('style.load', couche); // le style change avec le thème : la couche se repose à chaque fois
      if (carte.isStyleLoaded()) couche();
    };
    if (figure.portoleaCarte) poser(figure.portoleaCarte);
    else figure.addEventListener('portolea:carte', function (e) { poser(e.detail); });
  }
})();
