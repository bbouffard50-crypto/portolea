/* Portolea — fiche lieu : galerie de photos, vidéos YouTube lues au clic, carte interactive chargée à l'approche.
   La carte s'appuie sur carte.js (bibliothèques, données, style). */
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

  // ---------- Vidéos : lecteur YouTube chargé au clic, en fenêtre (plein écran sur téléphone, le retour la ferme) ----------
  var lecteur = !apercu && page.querySelector('.l-lecteur');
  if (lecteur && lecteur.showModal) {
    var cadre = lecteur.querySelector('.l-lecteur__cadre'), empile = false;
    page.addEventListener('click', function (e) {
      var lien = e.target.closest('[data-video]');
      if (!lien) return;
      e.preventDefault();
      var titre = lien.getAttribute('data-titre');
      cadre.innerHTML = '<iframe src="https://www.youtube-nocookie.com/embed/' + encodeURIComponent(lien.getAttribute('data-video'))
        + '?autoplay=1&playsinline=1&rel=0" allow="autoplay; encrypted-media; picture-in-picture; fullscreen" allowfullscreen></iframe>';
      cadre.firstChild.title = lecteur.querySelector('.l-lecteur__titre').textContent = titre;
      lecteur.classList.toggle('l-lecteur--court', !!lien.closest('.l-video--court'));
      lecteur.showModal();
      document.documentElement.classList.add('s-sans-defilement');
      history.pushState(null, '');
      empile = true;
    });
    lecteur.addEventListener('click', function (e) {
      if (e.target === lecteur || e.target.closest('[data-lecteur-fermer]')) lecteur.close();
    });
    lecteur.addEventListener('close', function () {
      cadre.innerHTML = '';  // arrête la lecture
      document.documentElement.classList.remove('s-sans-defilement');
      if (empile) { empile = false; history.back(); }
    });
    window.addEventListener('popstate', function () { empile = false; if (lecteur.open) lecteur.close(); });
  }

  // ---------- Onglets : la section en cours surlignée ; nom et pastilles rappelés quand « En bref » sort de l'écran ----------
  var sommaire = page.querySelector('.l-sommaire');
  var bref = page.querySelector('.l-bref');
  if (sommaire && bref && 'IntersectionObserver' in window) {
    var rappel = sommaire.querySelector('.l-sommaire__rappel');
    if (rappel) new IntersectionObserver(function (x) { rappel.hidden = x[0].isIntersecting; }).observe(bref);
    var onglets = sommaire.querySelectorAll('.n-filtre[href^="#"]');
    var courant = function (id) {
      chaque(onglets, function (a) {
        var actif = a.getAttribute('href') === '#' + id;
        if (actif) a.setAttribute('aria-current', 'true'); else a.removeAttribute('aria-current');
        if (actif && (a.offsetLeft < a.parentNode.scrollLeft || a.offsetLeft + a.offsetWidth > a.parentNode.scrollLeft + a.parentNode.clientWidth)) {
          a.parentNode.scrollTo({ left: a.offsetLeft - 16, behavior: doux ? 'smooth' : 'auto' });
        }
      });
    };
    var guetteur = new IntersectionObserver(function (entrees) {
      entrees.forEach(function (x) { if (x.isIntersecting) courant(x.target.id); });
    }, { rootMargin: '-25% 0px -65% 0px' });
    chaque(onglets, function (a) {
      var cible = document.getElementById(a.getAttribute('href').slice(1));
      if (cible) guetteur.observe(cible);
    });
  }

  // ---------- Pictos : sur téléphone, les quatre premiers, puis tous au bouton ----------
  page.addEventListener('click', function (e) {
    var b = e.target.closest('[data-pictos]');
    if (!b) return;
    b.previousElementSibling.classList.add('l-pictos--ouvert');
    b.parentNode.removeChild(b);
  });

  // ---------- Colonne latérale (D022) : collée sous l'en-tête si elle tient dans l'écran, sinon par son bas ----------
  var cote = page.querySelector('.l-cote');
  if (cote && 'ResizeObserver' in window) {
    var caler = function () {
      var libre = window.innerHeight - cote.offsetHeight - 16;
      cote.style.setProperty('--cote-haut', Math.min(64 + 16, libre) + 'px');
    };
    new ResizeObserver(caler).observe(cote);
    window.addEventListener('resize', caler);
  }

  // ---------- Invitation à créer un compte (D088) : dès la 2e fiche vue sans être connecté, au plus une fois tous les 7 jours ----------
  var invite = page.querySelector('.l-invite');
  if (invite && invite.showModal) {
    var lire = function (cle) { try { return localStorage.getItem(cle); } catch (e) { return null; } };
    var ecrire = function (cle, v) { try { localStorage.setItem(cle, v); } catch (e) { /* stockage refusé */ } };
    var vues = (lire('portolea.fiches') || '').split('|').filter(Boolean);
    if (vues.indexOf(location.pathname) < 0) vues = vues.concat(location.pathname).slice(-2);
    ecrire('portolea.fiches', vues.join('|'));
    var derniere = +lire('portolea.invite') || 0;
    if (!lire('portolea.session') && vues.length > 1 && Date.now() - derniere > 7 * 864e5) {
      setTimeout(function () {
        // Une vidéo ou une photo ouverte, ou le bandeau cookies sans réponse : pas de seconde fenêtre, on réessaie à la fiche suivante
        if (document.querySelector('dialog[open], .s-cookies')) return;
        ecrire('portolea.invite', String(Date.now()));
        invite.showModal();
        window.portolea.suivre('invite_compte', { action: 'vue' });
      }, 4000);
    }
    invite.addEventListener('click', function (e) {
      if (e.target === invite || e.target.closest('[data-invite-fermer]')) { invite.close(); window.portolea.suivre('invite_compte', { action: 'fermee' }); return; }
      if (e.target.closest('a[href*="/compte/"]')) {
        try { sessionStorage.setItem('portolea.retour', location.pathname); } catch (x) { /* stockage refusé */ }
        if (e.target.closest('[data-invite-inscription]')) window.portolea.suivre('invite_compte', { action: 'inscription' });
      }
    });
  }

  // ---------- Carte ----------
  var figure = page.querySelector('.l-carte[data-fond]');
  var outils = window.portolea && window.portolea.carte;
  if (!figure || !outils) return;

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

  var police = outils.polices(figure.getAttribute('data-polices'));
  var style = function () { return outils.style(figure); };

  function demarrer(archive) {
    outils.protocoles(archive, police);

    var cadre = figure.getAttribute('data-cadre').split(',').map(Number);
    var limites = figure.getAttribute('data-limites').split(',').map(Number);
    var zone = document.createElement('div');
    zone.className = 'l-carte__mobile';
    figure.querySelector('.l-carte__vue').appendChild(zone);
    var carte;
    try {
      carte = new maplibregl.Map({
        container: zone, style: style(), locale: outils.TEXTES, attributionControl: { compact: true },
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
    figure.portoleaCarte = carte;  // frequentation.js (navires AIS, D032) y accroche sa couche
    figure.dispatchEvent(new CustomEvent('portolea:carte', { detail: carte }));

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
        var visible = r.c === 'lieu' || r.c === 'ponton' || r.c === 'fondateur' || (actifs[r.c] && z >= r.zoom);
        r.el.hidden = !visible;
        if (!visible && r.bulle.isOpen()) r.bulle.remove();
      });
    };
    carte.on('zoom', appliquer);
    appliquer();

    // Zone de mouillage tracée par le fondateur, ou secteur approximatif autour d'un simple repère (D026).
    var zone = figure.querySelector('.l-carte__zone');
    var forme = zone && JSON.parse(zone.textContent);
    if (forme) {
      carte.on('style.load', function () {
        var c = function (nom) { return getComputedStyle(figure).getPropertyValue('--' + nom).trim(); };
        var approx = forme.properties.genre === 'approx';
        carte.addSource('zone', { type: 'geojson', data: forme });
        if (!approx) carte.addLayer({ id: 'zone-aplat', type: 'fill', source: 'zone', paint: { 'fill-color': c('large'), 'fill-opacity': 0.18 } });
        carte.addLayer({ id: 'zone-trait', type: 'line', source: 'zone',
          paint: approx ? { 'line-color': c('large'), 'line-width': 1.5, 'line-dasharray': [4, 3] } : { 'line-color': c('large'), 'line-width': 2 } });
      });
    }

    // Bulle d'un objet de la carte (type, nom) et curseur sur une couche cliquable.
    var bulle = function (p, lngLat) {
      var el = document.createElement('div');
      el.className = 'l-repere__bulle';
      [['l-repere__type', p.t], ['l-repere__nom', p.n]].forEach(function (x) {
        if (!x[1]) return;
        var ligne = el.appendChild(document.createElement('p'));
        ligne.className = x[0];
        ligne.textContent = x[1];
      });
      new maplibregl.Popup({ offset: 10, maxWidth: '240px' }).setLngLat(lngLat).setDOMContent(el).addTo(carte);
    };
    var curseur = function (couche) {
      carte.on('mouseenter', couche, function () { carte.getCanvas().style.cursor = 'pointer'; });
      carte.on('mouseleave', couche, function () { carte.getCanvas().style.cursor = ''; });
    };

    // Plan du port (OpenStreetMap / OpenSeaMap) : ouvrages, chenal et balisage, redessinés à chaque changement de style.
    var source = figure.querySelector('.l-carte__plan');
    var plan = source && JSON.parse(source.textContent);
    if (plan) {
      var epaisseur = function (a, b) { return ['interpolate', ['linear'], ['zoom'], 13, a, 17, b]; };
      var genre = function (v) { return ['==', ['get', 'k'], v]; };
      var ligne = ['==', ['geometry-type'], 'LineString'];
      carte.on('style.load', function () {
        var c = function (nom) { return getComputedStyle(figure).getPropertyValue('--' + nom).trim(); };
        carte.addSource('plan', { type: 'geojson', data: plan });
        carte.addLayer({ id: 'plan-bassins', type: 'fill', source: 'plan', minzoom: 12, filter: ['==', ['geometry-type'], 'Polygon'],
          paint: { 'fill-color': c('surface-creux'), 'fill-outline-color': c('encre-douce') } });
        carte.addLayer({ id: 'plan-digues', type: 'line', source: 'plan', minzoom: 12, filter: ['all', genre('digue'), ligne],
          paint: { 'line-color': c('encre-douce'), 'line-width': epaisseur(2, 7) } });
        carte.addLayer({ id: 'plan-pontons', type: 'line', source: 'plan', minzoom: 12,
          filter: ['all', ['in', ['get', 'k'], ['literal', ['ponton', 'quai']]], ligne], paint: { 'line-color': c('encre'), 'line-width': epaisseur(1, 4) } });
        carte.addLayer({ id: 'plan-chenal', type: 'line', source: 'plan', filter: genre('chenal'),
          paint: { 'line-color': '#c2185b', 'line-width': 1.5, 'line-dasharray': [4, 3] } });
        carte.addLayer({ id: 'plan-marques', type: 'circle', source: 'plan', minzoom: 11, filter: genre('marque'),
          paint: { 'circle-color': ['get', 'c'], 'circle-radius': ['interpolate', ['linear'], ['zoom'], 11, 3, 16, 7],
            'circle-stroke-color': c('encre'), 'circle-stroke-width': 1.5 } });
      });
      carte.on('click', 'plan-marques', function (e) { bulle(e.features[0].properties, e.features[0].geometry.coordinates); });
      curseur('plan-marques');
      var bouton = figure.querySelector('[data-plan]');
      if (bouton) bouton.addEventListener('click', function () {
        var b = bouton.getAttribute('data-plan').split(',').map(Number);
        carte.fitBounds([[b[0], b[1]], [b[2], b[3]]], { padding: 32, maxZoom: 17.5, duration: doux ? 600 : 0 });
      });
    }
    // Zones réglementées, espaces protégés et mouillages balisés des environs (OpenStreetMap / OpenSeaMap, etl/reglementation.py).
    var sourceRegl = figure.querySelector('.l-carte__regl');
    var regl = sourceRegl && JSON.parse(sourceRegl.textContent);
    if (regl) {
      carte.on('style.load', function () {
        var c = function (nom) { return getComputedStyle(figure).getPropertyValue('--' + nom).trim(); };
        carte.addSource('regl', { type: 'geojson', data: regl });
        carte.addLayer({ id: 'regl-aplat', type: 'fill', source: 'regl', filter: ['==', ['geometry-type'], 'Polygon'],
          paint: { 'fill-color': ['get', 'c'], 'fill-opacity': 0.18 } });
        carte.addLayer({ id: 'regl-trait', type: 'line', source: 'regl', filter: ['!=', ['geometry-type'], 'Point'],
          paint: { 'line-color': ['get', 'c'], 'line-width': 1.5, 'line-dasharray': [3, 2] } });
        carte.addLayer({ id: 'regl-points', type: 'circle', source: 'regl', minzoom: 12, filter: ['==', ['geometry-type'], 'Point'],
          paint: { 'circle-color': ['get', 'c'], 'circle-radius': ['interpolate', ['linear'], ['zoom'], 12, 3, 16, 6],
            'circle-stroke-color': c('encre'), 'circle-stroke-width': 1.5 } });
      });
      ['regl-aplat', 'regl-points'].forEach(function (couche) {
        carte.on('click', couche, function (e) { bulle(e.features[0].properties, e.lngLat); });
        curseur(couche);
      });
    }
    carte.once('load', function () {
      figure.classList.add('l-carte--active');
      figure.querySelector('.l-carte__fixe').setAttribute('aria-hidden', 'true');
    });
    window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', function () { carte.setStyle(style()); });
  }

  function lancer() {
    Promise.all([outils.bibliotheques(), outils.fond(figure.getAttribute('data-fond'))])
      .then(function (r) { demarrer(r[1]); })
      .catch(function () {});  // réseau ou bibliothèque indisponible : la carte fixe reste affichée
  }
  if (!('IntersectionObserver' in window)) { lancer(); return; }
  var guet = new IntersectionObserver(function (entrees) {
    if (!entrees.some(function (x) { return x.isIntersecting; })) return;
    guet.disconnect();
    lancer();
  }, { rootMargin: '400px 0px' });
  guet.observe(figure);

  // ---------- Embarquer ici (D120 lot 8, maquette G1) : trois annonces ouvertes au départ du lieu ----------
  var embarquer = page.querySelector('[data-embarquer]');
  if (embarquer && !apercu && window.portolea && window.portolea.sb) {
    var P = window.portolea, cle = embarquer.getAttribute('data-embarquer'), chercher = embarquer.querySelector('[data-embarquer-chercher]');
    chercher.href = P.chemin('equipiers') + '?depart=' + encodeURIComponent(embarquer.getAttribute('data-embarquer-nom'));
    var jour = new Date().toISOString().slice(0, 10);
    P.sb.api('/rest/v1/' + (/(^|\.)portolea\.com$/.test(location.hostname) && !/^dev\./.test(location.hostname) ? 'annonces_publiques' : 'annonces_essais') + '?select=id,sens,depart_nom,arrivee_nom,depart_cle,arrivee_cle,date_debut,places&statut=eq.publiee&depart_cle=eq.'
      + encodeURIComponent(cle) + '&date_fin=gte.' + jour + '&order=date_debut&limit=3', { anonyme: true }).then(function (rows) {
      var ol = embarquer.querySelector('[data-embarquer-liste]');
      rows.forEach(function (a) {
        var li = P.creer('li'), lien = P.bourse && P.bourse.lien ? P.bourse.lien(a) : P.chemin('equipiers') + 'annonce/' + a.id + '/';
        li.innerHTML = '<a href="' + P.esc(lien) + '">' + P.esc(!a.arrivee_nom || a.depart_cle === a.arrivee_cle ? a.depart_nom : a.depart_nom + ' → ' + a.arrivee_nom) + '</a> '
          + '<span class="t-petit">' + P.esc((a.sens === 'equipiers' ? P.T('cherche des équipiers') : P.T('cherche un bateau')) + ' · ' + P.date(a.date_debut)) + '</span>';
        ol.appendChild(li);
      });
      ol.hidden = !rows.length;
    }, function () { /* la bourse n'est pas encore ouverte : le bloc garde ses liens */ });
  }
})();
