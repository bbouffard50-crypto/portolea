/* Nootic — fiche lieu : galerie de photos, vidéos YouTube lues au clic, carte interactive chargée à l'approche.
   La carte utilise MapLibre GL JS, pmtiles et les styles Protomaps : versions figées, empreintes vérifiées (D010). */
(function () {
  'use strict';
  var page = document.querySelector('.s-page');
  if (!page) return;
  var apercu = page.hasAttribute('data-apercu');
  var doux = !window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var chaque = function (liste, f) { Array.prototype.forEach.call(liste, f); };

  // ---------- Galerie : défilement natif, boutons et compteur en plus ----------
  chaque(page.querySelectorAll('.l-galerie'), function (galerie) {
    var defile = galerie.querySelector('.l-galerie__defile');
    var compte = galerie.querySelector('.l-galerie__compte');
    if (!compte) return;
    var prec = galerie.querySelector('.l-galerie__prec');
    var suiv = galerie.querySelector('.l-galerie__suiv');
    var n = defile.children.length;
    var rang = function () { return Math.round(defile.scrollLeft / defile.clientWidth); };
    var montrer = function (i) { defile.scrollTo({ left: i * defile.clientWidth, behavior: doux ? 'smooth' : 'auto' }); };
    prec.addEventListener('click', function () { montrer(rang() - 1); });
    suiv.addEventListener('click', function () { montrer(rang() + 1); });
    defile.addEventListener('scroll', function () {
      var i = rang();
      compte.textContent = (i + 1) + ' / ' + n;
      prec.disabled = i === 0;
      suiv.disabled = i === n - 1;
    }, { passive: true });
  });

  // ---------- Vidéos : le lecteur YouTube ne se charge qu'au clic (aperçu : la vidéo s'ouvre sur YouTube) ----------
  page.addEventListener('click', function (e) {
    var lien = !apercu && e.target.closest('[data-video]');
    if (!lien) return;
    e.preventDefault();
    var lecteur = document.createElement('iframe');
    lecteur.className = 'l-video__lecteur';
    lecteur.src = 'https://www.youtube-nocookie.com/embed/' + lien.getAttribute('data-video') + '?autoplay=1&playsinline=1&rel=0';
    lecteur.title = lien.getAttribute('data-titre');
    lecteur.allow = 'autoplay; encrypted-media; picture-in-picture; fullscreen';
    lien.parentNode.replaceChild(lecteur, lien);
    lecteur.focus();
  });

  // ---------- Carte ----------
  var figure = page.querySelector('.l-carte[data-fond]');
  if (!figure) return;
  var CDN = 'https://cdn.jsdelivr.net/npm/';
  var BIBLIOTHEQUES = [
    ['maplibre-gl@5.24.0/dist/maplibre-gl.js', 'sha256-RamwepGJzlYFTGIKlHzPQeKR5YyV6bYVM7dAqqZe5cs='],
    ['pmtiles@4.5.0/dist/pmtiles.js', 'sha256-yvmBvEb2Mn7n5l1dyWTYnTimn2DtyivUxciQwhtVTGw='],
    ['@protomaps/basemaps@5.7.2/dist/basemaps.js', 'sha256-VRhk8B2hv+MAXpmYcZfyL1bQw1+aEPoXJ6iJ4kNK8W0=']
  ];
  var TEXTES = {
    'AttributionControl.ToggleAttribution': 'Sources de la carte', 'Popup.Close': 'Fermer',
    'FullscreenControl.Enter': 'Plein écran', 'FullscreenControl.Exit': 'Quitter le plein écran',
    'NavigationControl.ZoomIn': 'Zoomer', 'NavigationControl.ZoomOut': 'Dézoomer',
    'CooperativeGesturesHandler.WindowsHelpText': 'Ctrl + molette pour zoomer la carte',
    'CooperativeGesturesHandler.MacHelpText': '⌘ + molette pour zoomer la carte',
    'CooperativeGesturesHandler.MobileHelpText': 'Deux doigts pour déplacer la carte',
    'Map.Title': 'Carte'
  };

  // Filtres : actifs dès l'affichage, appliqués aux repères quand la carte est prête.
  var actifs = {};
  var appliquer = function () {};
  var filtres = figure.querySelector('.l-carte__filtres');
  chaque(filtres.querySelectorAll('[data-filtre]'), function (b) {
    actifs[b.getAttribute('data-filtre')] = b.getAttribute('aria-pressed') === 'true';
  });
  filtres.addEventListener('click', function (e) {
    var b = e.target.closest('[data-filtre]');
    if (!b) return;
    var c = b.getAttribute('data-filtre');
    actifs[c] = !actifs[c];
    b.setAttribute('aria-pressed', String(actifs[c]));
    appliquer();
  });

  function charger(url, empreinte) {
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
  var source = figure.getAttribute('data-polices');
  var integrees = source.charAt(0) === '#' ? JSON.parse(document.querySelector(source).textContent) : null;
  function police(chemin) {
    if (!integrees) return telecharger(source + chemin + '.pbf');
    return Promise.resolve(integrees[chemin] ? depuisBase64(integrees[chemin]) : new ArrayBuffer(0));
  }
  function fond() {
    var f = figure.getAttribute('data-fond');
    return f.charAt(0) === '#' ? Promise.resolve(depuisBase64(document.querySelector(f).textContent)) : telecharger(f);
  }

  function style() {
    var calcule = getComputedStyle(figure);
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
      version: 8, glyphs: 'nootic://polices/{fontstack}/{range}',
      sources: { protomaps: { type: 'vector', url: 'pmtiles://fond', attribution:
        '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> · <a href="https://protomaps.com">Protomaps</a>' } },
      // Les repères OpenStreetMap du fond demandent des icônes : la fiche pose les siens.
      layers: basemaps.layers('protomaps', palette, { lang: 'fr' }).filter(function (l) { return !(l.layout && l.layout['icon-image']); })
    };
  }

  function demarrer(archive) {
    var protocole = new pmtiles.Protocol();
    maplibregl.addProtocol('pmtiles', protocole.tile);
    protocole.add(new pmtiles.PMTiles({
      getKey: function () { return 'fond'; },
      getBytes: function (debut, longueur) { return Promise.resolve({ data: archive.slice(debut, debut + longueur) }); }
    }));
    maplibregl.addProtocol('nootic', function (params) {
      return police(decodeURIComponent(params.url.replace('nootic://polices/', ''))).then(function (data) { return { data: data }; });
    });

    var cadre = figure.getAttribute('data-cadre').split(',').map(Number);
    var limites = figure.getAttribute('data-limites').split(',').map(Number);
    var zone = document.createElement('div');
    zone.className = 'l-carte__mobile';
    figure.querySelector('.l-carte__vue').appendChild(zone);
    var carte;
    try {
      carte = new maplibregl.Map({
        container: zone, style: style(), locale: TEXTES, attributionControl: { compact: true },
        bounds: [[cadre[0], cadre[1]], [cadre[2], cadre[3]]], fitBoundsOptions: { padding: { top: 32, bottom: 48, left: 32, right: 64 }, maxZoom: 15.5 },
        maxBounds: [[limites[0], limites[1]], [limites[2], limites[3]]], minZoom: 9, maxZoom: 18,
        cooperativeGestures: true, dragRotate: false, pitchWithRotate: false, touchPitch: false
      });
    } catch (erreur) {  // pas de WebGL : la carte fixe reste affichée
      zone.parentNode.removeChild(zone);
      return;
    }
    carte.touchZoomRotate.disableRotation();
    carte.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'top-right');
    var plein = new maplibregl.FullscreenControl({ container: figure });
    carte.addControl(plein, 'top-right');
    carte.addControl(new maplibregl.ScaleControl({ unit: 'nautical' }), 'bottom-left');
    plein.on('fullscreenstart', function () { carte.cooperativeGestures.disable(); });
    plein.on('fullscreenend', function () { carte.cooperativeGestures.enable(); });

    var reperes = [];
    chaque(figure.querySelector('.l-carte__reperes').content.querySelectorAll('.l-repere'), function (r) {
      var bouton = r.querySelector('button').cloneNode(true);
      var nom = bouton.getAttribute('aria-label');
      var position = [+r.getAttribute('data-lon'), +r.getAttribute('data-lat')];
      var bulle = new maplibregl.Popup({ offset: 22, maxWidth: '240px' }).setDOMContent(r.querySelector('.l-repere__bulle').cloneNode(true));
      new maplibregl.Marker({ element: bouton }).setLngLat(position).setPopup(bulle).addTo(carte);
      bouton.setAttribute('aria-label', nom);
      // Le repère choisi vient sous le centre : sa bulle tient au-dessus, entière.
      bulle.on('open', function () { carte.easeTo({ center: position, offset: [0, 60], duration: doux ? 300 : 0 }); });
      reperes.push({ c: r.getAttribute('data-c'), zoom: +(r.getAttribute('data-zoom') || 0), el: bouton, bulle: bulle });
    });
    appliquer = function () {
      var z = carte.getZoom();
      reperes.forEach(function (r) {
        var visible = r.c === 'lieu' || (actifs[r.c] && z >= r.zoom);
        r.el.hidden = !visible;
        if (!visible && r.bulle.isOpen()) r.bulle.remove();
      });
    };
    carte.on('zoom', appliquer);
    appliquer();
    carte.once('load', function () {
      figure.classList.add('l-carte--active');
      figure.querySelector('.l-carte__fixe').setAttribute('aria-hidden', 'true');
    });
    window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', function () { carte.setStyle(style()); });
  }

  function lancer() {
    Promise.all(BIBLIOTHEQUES.map(function (b) { return charger(b[0], b[1]); }).concat(fond()))
      .then(function (r) { demarrer(r[r.length - 1]); })
      .catch(function () {});  // réseau ou bibliothèque indisponible : la carte fixe reste affichée
  }
  if (!('IntersectionObserver' in window)) { lancer(); return; }
  var guet = new IntersectionObserver(function (entrees) {
    if (!entrees.some(function (x) { return x.isIntersecting; })) return;
    guet.disconnect();
    lancer();
  }, { rootMargin: '400px 0px' });
  guet.observe(figure);
})();
