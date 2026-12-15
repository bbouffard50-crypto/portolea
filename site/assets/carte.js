/* Portolea — outils communs aux cartes interactives (carte des Antilles, zones, fiches) : bibliothèques, données, style. site.js d'abord.
   MapLibre GL JS, pmtiles et les styles Protomaps : versions figées, empreintes vérifiées (D010), fichiers hébergés par le site
   (etl/vendor.py les télécharge dans site/assets/vendor/ ; aucune ressource extérieure, CLAUDE.md §4). */
(function () {
  'use strict';
  if (!window.portolea) return;
  var CDN = '/assets/vendor/';
  var BIBLIOTHEQUES = [
    ['maplibre-gl@5.24.0/dist/maplibre-gl.js', 'sha256-RamwepGJzlYFTGIKlHzPQeKR5YyV6bYVM7dAqqZe5cs='],
    ['pmtiles@4.5.0/dist/pmtiles.js', 'sha256-yvmBvEb2Mn7n5l1dyWTYnTimn2DtyivUxciQwhtVTGw='],
    ['@protomaps/basemaps@5.7.2/dist/basemaps.js', 'sha256-VRhk8B2hv+MAXpmYcZfyL1bQw1+aEPoXJ6iJ4kNK8W0=']
  ];
  var T = window.portolea.T;
  var TEXTES = {
    'AttributionControl.ToggleAttribution': T('Sources de la carte'), 'Popup.Close': T('Fermer'),
    'FullscreenControl.Enter': T('Plein écran'), 'FullscreenControl.Exit': T('Quitter le plein écran'),
    'NavigationControl.ZoomIn': T('Zoomer'), 'NavigationControl.ZoomOut': T('Dézoomer'),
    'CooperativeGesturesHandler.WindowsHelpText': T('Ctrl + molette pour zoomer la carte'),
    'CooperativeGesturesHandler.MacHelpText': T('⌘ + molette pour zoomer la carte'),
    'CooperativeGesturesHandler.MobileHelpText': T('Deux doigts pour déplacer la carte'),
    'GeolocateControl.FindMyLocation': T('Me localiser'), 'GeolocateControl.LocationNotAvailable': T('Position indisponible'),
    'Map.Title': T('Carte')
  };
  var chargees = null;

  function script(url, empreinte) {
    return new Promise(function (ok, echec) {
      var el = document.createElement('script');
      el.src = CDN + url;
      el.integrity = empreinte;
      el.crossOrigin = 'anonymous';
      el.onload = ok;
      el.onerror = echec;
      document.head.appendChild(el);
    });
  }
  function bibliotheques() {
    chargees = chargees || Promise.all(BIBLIOTHEQUES.map(function (b) { return script(b[0], b[1]); }));
    return chargees;
  }
  function depuisBase64(texte) {
    var brut = atob(texte.trim());
    var octets = new Uint8Array(brut.length);
    for (var i = 0; i < brut.length; i++) octets[i] = brut.charCodeAt(i);
    return octets.buffer;
  }
  function telecharger(url) {
    return fetch(url).then(function (r) {
      if (!r.ok) throw new Error(url + ' : ' + r.status);
      return r.arrayBuffer();
    });
  }
  // Fond et polices : fichiers du site, ou données intégrées à l'aperçu (« #identifiant »).
  // Début de l'archive d'abord : un serveur à plages d'octets répond 206 (seules les tuiles vues suivront), un autre l'envoie entière.
  function fond(valeur) {
    if (valeur.charAt(0) === '#') return Promise.resolve(depuisBase64(document.querySelector(valeur).textContent));
    return plage(valeur, 0, 16384).then(function (r) { return r.status === 206 ? { url: valeur, tete: r.data } : r.data; });
  }
  function plage(url, debut, longueur, signal) {
    return fetch(url, { headers: { Range: 'bytes=' + debut + '-' + (debut + longueur - 1) }, signal: signal }).then(function (r) {
      if (!r.ok) throw new Error(url + ' : ' + r.status);
      return r.arrayBuffer().then(function (data) { return { status: r.status, data: data }; });
    });
  }
  function polices(source) {
    var integrees = source.charAt(0) === '#' ? JSON.parse(document.querySelector(source).textContent) : null;
    return function (chemin) {
      if (!integrees) return telecharger(source + chemin + '.pbf');
      return Promise.resolve(integrees[chemin] ? depuisBase64(integrees[chemin]) : new ArrayBuffer(0));
    };
  }
  // Archive en mémoire (aperçu, serveur sans plages) ou lue par morceaux : pmtiles://fond ; `autres` : {clé : archive}.
  function protocoles(archive, police, autres) {
    var protocole = new pmtiles.Protocol();
    maplibregl.addProtocol('pmtiles', protocole.tile);
    var toutes = Object.assign({ fond: archive }, autres || {});
    Object.keys(toutes).forEach(function (cle) {
      var a = toutes[cle];
      protocole.add(new pmtiles.PMTiles({
        getKey: function () { return cle; },
        getBytes: function (debut, longueur, signal) {
          var t = a.tete || a;
          if (!a.url || debut + longueur <= t.byteLength) return Promise.resolve({ data: t.slice(debut, debut + longueur) });
          return plage(a.url, debut, longueur, signal).then(function (r) {
            return { data: r.status === 206 ? r.data : r.data.slice(debut, debut + longueur) };
          });
        }
      }));
    });
    maplibregl.addProtocol('portolea', function (params) {
      return police(decodeURIComponent(params.url.replace('portolea://polices/', ''))).then(function (data) { return { data: data }; });
    });
  }

  // Les couleurs du fond suivent les jetons de Portolea, de jour comme de nuit.
  function style(element) {
    var calcule = getComputedStyle(element);
    var c = function (nom) { return calcule.getPropertyValue('--' + nom).trim(); };
    var palette = Object.assign({}, basemaps.namedFlavor(calcule.colorScheme === 'dark' ? 'dark' : 'light'), {
      background: c('haut-fond'), water: c('haut-fond'), earth: c('sable'), sand: c('sable'), beach: c('sable'),
      buildings: c('trait'), pier: c('surface-creux'), boundaries: c('trait-fort'),
      other: c('surface'), minor_service: c('surface'), minor_a: c('surface'), minor_b: c('surface'),
      link: c('surface'), major: c('surface'), highway: c('surface'),
      minor_service_casing: c('trait'), minor_casing: c('trait'), link_casing: c('trait'),
      major_casing_early: c('trait'), major_casing_late: c('trait'), highway_casing_early: c('trait'), highway_casing_late: c('trait'),
      ocean_label: c('large'), city_label: c('encre'), city_label_halo: c('fond'),
      subplace_label: c('encre-douce'), subplace_label_halo: c('fond'), state_label: c('encre-douce'), state_label_halo: c('fond'),
      country_label: c('encre-douce'), address_label: c('encre-douce'), address_label_halo: c('fond'),
      roads_label_minor: c('encre-douce'), roads_label_minor_halo: c('surface'),
      roads_label_major: c('encre-douce'), roads_label_major_halo: c('surface')
    });
    return {
      version: 8, glyphs: 'portolea://polices/{fontstack}/{range}',
      sources: { protomaps: { type: 'vector', url: 'pmtiles://fond', attribution:
        '© <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a> · <a href="https://protomaps.com" target="_blank" rel="noopener">Protomaps</a>' } },
      // Les repères OpenStreetMap du fond demandent des icônes : chaque carte pose les siens.
      layers: basemaps.layers('protomaps', palette, { lang: (document.documentElement.lang || 'fr').slice(0, 2) }).filter(function (l) { return !(l.layout && l.layout['icon-image']); })
    };
  }

  window.portolea.carte = { TEXTES: TEXTES, bibliotheques: bibliotheques, fond: fond, polices: polices, protocoles: protocoles, style: style };
})();
