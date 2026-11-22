/* Nootic — fiche lieu : galerie de photos, vidéos YouTube lues au clic, carte interactive chargée à l'approche.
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
  var outils = window.nootic && window.nootic.carte;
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
})();
