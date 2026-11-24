/* Nootic — accueil : recherche, itinéraire, carte des îles et mini-fiche des zones. site.js et carte.js d'abord. */
(function () {
  'use strict';
  var page = document.querySelector('.s-page');
  if (!page || !window.nootic || !window.nootic.recherche) return;

  var SVG = 'http://www.w3.org/2000/svg';
  var RAYON_TERRE = 3440.065; // milles marins
  var VITESSE = 5;            // nœuds, pour estimer une durée
  var COULOIR = 5;            // milles de part et d'autre de la route directe
  var apercu = window.nootic.apercu;
  var dire = window.nootic.dire;
  var aller = window.nootic.aller;
  function creer(balise, classe, texte) {
    var el = document.createElement(balise);
    if (classe) el.className = classe;
    if (texte) el.textContent = texte;
    return el;
  }
  function icone(nom) {
    var s = document.createElementNS(SVG, 'svg');
    s.setAttribute('class', 'lucide');
    s.setAttribute('viewBox', '0 0 24 24');
    s.setAttribute('aria-hidden', 'true');
    s.appendChild(document.createElementNS(SVG, 'use')).setAttribute('href', '#i-' + nom);
    return s;
  }

  // ---------- Itinéraire : le bouton de la barre ouvre et ferme le panneau ----------
  var btnRoute = document.getElementById('btn-route');
  var panneauRoute = document.getElementById('panneau-route');
  if (btnRoute && panneauRoute) {
    btnRoute.addEventListener('click', function () {
      var ouvert = panneauRoute.hidden;
      panneauRoute.hidden = !ouvert;
      btnRoute.setAttribute('aria-expanded', String(ouvert));
      if (ouvert) document.getElementById('depart').focus();
    });
  }

  // ---------- Recherche : recherche.js (index, suggestions, ouverture d'une fiche), partagée avec l'en-tête des autres pages ----------
  var R = window.nootic.recherche;
  var index = null;
  function charger() { return R.charger().then(function (liste) { index = liste; return liste; }); }
  var chercher = R.chercher, suggestions = R.suggestions;

  // ---------- Chercher un lieu ----------
  var q = document.getElementById('q');
  var formulaire = page.querySelector('.h-recherche');
  if (q && formulaire) R.relier(formulaire, q);

  // ---------- Préparer un itinéraire ----------
  function place(x) { return x.la !== undefined; }
  function rad(d) { return d * Math.PI / 180; }
  function milles(a, b) {
    var h = Math.pow(Math.sin(rad(b.la - a.la) / 2), 2)
      + Math.cos(rad(a.la)) * Math.cos(rad(b.la)) * Math.pow(Math.sin(rad(b.lo - a.lo) / 2), 2);
    return 2 * RAYON_TERRE * Math.asin(Math.sqrt(h));
  }
  // Distance d'un lieu à la route directe a-b, en milles (projection plane autour du milieu).
  function ecart(p, a, b) {
    var lat0 = (a.la + b.la) / 2;
    var k = Math.cos(rad(lat0)) * 60;
    var ax = a.lo * k, ay = a.la * 60, bx = b.lo * k, by = b.la * 60, px = p.lo * k, py = p.la * 60;
    var dx = bx - ax, dy = by - ay;
    var t = Math.max(0, Math.min(1, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy || 1)));
    return Math.sqrt(Math.pow(px - ax - t * dx, 2) + Math.pow(py - ay - t * dy, 2));
  }
  function duree(heures) {
    var minutes = Math.round(heures * 4) * 15;
    if (minutes < 60) return minutes + ' min';
    return Math.floor(minutes / 60) + ' h' + (minutes % 60 ? ' ' + minutes % 60 : '');
  }
  function pluriel(n, un, plusieurs) { return n + ' ' + (n === 1 ? un : plusieurs); }

  var champDepart = document.getElementById('depart');
  var champArrivee = document.getElementById('arrivee');
  var route = page.querySelector('.h-route');
  var resultat = document.getElementById('route-resultat');
  if (champDepart && champArrivee && route && resultat) {
    var depart = suggestions(champDepart, { filtre: place });
    var arrivee = suggestions(champArrivee, { filtre: place });
    route.addEventListener('submit', function (e) {
      e.preventDefault();
      charger().then(function () {
        var a = depart.lieu();
        var b = arrivee.lieu();
        resultat.textContent = '';
        if (!a || !b || a === b) {
          resultat.appendChild(creer('p', null, 'Choisissez un départ et une arrivée dans la liste des suggestions.'));
          (a ? champArrivee : champDepart).focus();
          return;
        }
        var d = milles(a, b);
        var mouillages = 0, ports = 0;
        index.forEach(function (x) {
          if (x === a || x === b || !place(x) || (x.t !== 'mouillage' && x.t !== 'port') || ecart(x, a, b) > COULOIR) return;
          if (x.t === 'mouillage') mouillages++; else ports++;
        });
        resultat.appendChild(creer('p', 'h-route__distance', Math.round(d) + ' M en route directe'));
        resultat.appendChild(creer('p', null, a.n + ' → ' + b.n + ' : environ ' + duree(d / VITESSE) + ' à ' + VITESSE + ' nœuds.'));
        resultat.appendChild(creer('p', null, mouillages + ports
          ? pluriel(mouillages, 'mouillage', 'mouillages') + ' et ' + pluriel(ports, 'port', 'ports') + ' à moins de ' + COULOIR + ' M de cette route.'
          : 'Aucun mouillage ni port renseigné à moins de ' + COULOIR + ' M de cette route.'));
        var suite = creer('a', 'n-btn n-btn--secondaire', 'Ouvrir l’itinéraire');
        suite.href = route.getAttribute('action') + '?depart=' + encodeURIComponent(a.u) + '&arrivee=' + encodeURIComponent(b.u);
        resultat.appendChild(suite);
        resultat.appendChild(creer('p', 'h-route__note', 'Distance à vol d’oiseau. Ce n’est pas une route de navigation.'));
      });
    });
  }

  // ---------- Carte des îles, en plein écran sous la recherche (carte.js) ----------
  // Elle ne montre que les zones (pays de loin, îles de près) : les escales sont sur les pages de zone.
  var plan = page.querySelector('.h-plan[data-fond]');
  var outils = window.nootic.carte;
  var COUCHES_ZONES = ['zones-pays', 'zones-iles'];
  var ATTENTE_FICHE = 600;  // ms de survol avant la mini-fiche (le clic l'ouvre tout de suite)
  // Vue d'ouverture choisie par le fondateur : de la Jamaïque à la Barbade, la mer des Caraïbes au centre, l'arc des
  // Petites Antilles à droite. Sur écran étroit, on part de la Jamaïque pour que l'arc reste lisible.
  var VUE = [[-85.5, 9.3], [-58.1, 21.1]];
  var VUE_ETROITE = [[-79, 9.3], [-58.1, 21.1]];
  var LANGUES = { EN: 'Anglais', FR: 'Français', ES: 'Espagnol', NL: 'Néerlandais' };

  // Le compte n'existe pas encore (D005) : la page ne porte jamais data-utilisateur, le bouton invite donc à se connecter.
  function connecte() { return page.hasAttribute('data-utilisateur'); }
  function enregistres() {
    try { return JSON.parse(localStorage.getItem('nootic.enregistres')) || []; } catch (e) { return []; }
  }
  function drapeau(code, alt, hauteur) {
    if (apercu) return creer('span', 'h-fiche__ou', alt);  // l'aperçu est un fichier seul : pas d'images du site
    var img = creer('img', 'z-drapeau');
    img.src = '/assets/drapeaux/' + code + '.png';
    img.alt = alt;
    img.height = hauteur;
    return img;
  }
  // La mini-fiche d'une zone : drapeau et pavillon, nom, mouillages et ports, monnaie, langues, « Enregistrer ».
  function ficheZone(z) {
    var boite = creer('div', 'h-fiche');
    var pays = z.s.indexOf(' · ') > 0 ? z.s.split(' · ')[1] : z.n;
    boite.setAttribute('role', 'group');
    boite.setAttribute('aria-label', z.n);
    var fermer = creer('button', 'h-fiche__fermer');
    fermer.type = 'button';
    fermer.setAttribute('aria-label', 'Fermer');
    fermer.appendChild(icone('x'));
    boite.appendChild(fermer);
    var tete = creer('div', 'h-fiche__tete');
    var drapeaux = creer('span', 'h-fiche__drapeaux');
    drapeaux.appendChild(drapeau(z.p, 'Drapeau : ' + pays, 20));
    if (z.cp) drapeaux.appendChild(drapeau(z.cp, 'Pavillon de courtoisie', 12));
    tete.appendChild(drapeaux);
    var titre = creer('div');
    var nom = creer('p', 'h-fiche__nom');
    var lien = creer('a', null, z.n);
    lien.href = z.u;
    nom.appendChild(lien);
    titre.appendChild(nom);
    titre.appendChild(creer('p', 'h-fiche__ou', z.s));
    tete.appendChild(titre);
    boite.appendChild(tete);
    var faits = creer('ul', 'h-fiche__faits');
    [['anchor', z.m && pluriel(z.m, 'mouillage', 'mouillages')], ['sailboat', z.po && pluriel(z.po, 'port', 'ports')], ['coins', z.mo]].forEach(function (f) {
      if (!f[1]) return;
      var li = creer('li');
      li.appendChild(icone(f[0]));
      li.appendChild(creer('span', null, f[1]));
      faits.appendChild(li);
    });
    if (z.lg && z.lg.length) {
      var li = creer('li');
      var langues = creer('span', 'h-fiche__langues');
      langues.setAttribute('aria-label', 'Langues : ' + z.lg.map(function (c) { return LANGUES[c]; }).join(', '));
      z.lg.forEach(function (c) { langues.appendChild(drapeau(c, LANGUES[c], 12)); });
      li.appendChild(langues);
      faits.appendChild(li);
    }
    boite.appendChild(faits);
    var actions = creer('div', 'h-fiche__actions');
    var garder = creer('button', 'n-btn n-btn--secondaire h-fiche__enregistrer');
    garder.type = 'button';
    garder.setAttribute('aria-pressed', String(connecte() && enregistres().indexOf(z.u) >= 0));
    garder.appendChild(icone('bookmark'));
    garder.appendChild(creer('span', null, garder.getAttribute('aria-pressed') === 'true' ? 'Enregistrée' : 'Enregistrer'));
    actions.appendChild(garder);
    var voir = creer('a', 'n-btn n-btn--discret', 'Voir la page');
    voir.href = z.u;
    actions.appendChild(voir);
    boite.appendChild(actions);
    var invite = creer('p', 'h-fiche__invite');
    invite.hidden = true;
    invite.appendChild(document.createTextNode('Pour garder cette destination, '));
    var connexion = creer('a', null, 'connectez-vous');
    connexion.href = '/fr/compte/connexion/';
    invite.appendChild(connexion);
    invite.appendChild(document.createTextNode(' ou '));
    var inscription = creer('a', null, 'créez un compte');
    inscription.href = '/fr/compte/inscription/';
    invite.appendChild(inscription);
    invite.appendChild(document.createTextNode('.'));
    boite.appendChild(invite);
    garder.addEventListener('click', function () {
      if (!connecte()) { invite.hidden = false; connexion.focus(); return; }
      // Compte connecté : l'enregistrement local attend l'API du compte (D005).
      var liste = enregistres().filter(function (u) { return u !== z.u; });
      var actif = garder.getAttribute('aria-pressed') !== 'true';
      if (actif) liste.push(z.u);
      try { localStorage.setItem('nootic.enregistres', JSON.stringify(liste)); } catch (e) { /* stockage refusé */ }
      garder.setAttribute('aria-pressed', String(actif));
      garder.lastChild.textContent = actif ? 'Enregistrée' : 'Enregistrer';
    });
    return boite;
  }

  function ouvrirPlan(archive) {
    outils.protocoles(archive, outils.polices(plan.getAttribute('data-polices')));
    var zones = index.filter(function (x) { return x.t === 'zone' && x.ce; });
    var pointsZones = { type: 'FeatureCollection', features: zones.map(function (z, i) {
      return { type: 'Feature', id: i, geometry: { type: 'Point', coordinates: [z.ce[1], z.ce[0]] }, properties: { n: z.n, nv: z.nv } };
    }) };
    var large = window.matchMedia('(min-width: 900px)').matches;
    var carte;
    try {
      carte = new maplibregl.Map({
        container: plan.querySelector('.h-plan__vue'), style: outils.style(plan), locale: outils.TEXTES, attributionControl: { compact: true },
        bounds: large ? VUE : VUE_ETROITE, fitBoundsOptions: { padding: large ? 0 : 8 },
        maxBounds: [[-92, 4], [-52, 32]], minZoom: 3, maxZoom: 10,
        cooperativeGestures: true, dragRotate: false, pitchWithRotate: false, touchPitch: false
      });
    } catch (erreur) { return; }  // pas de WebGL : le fond uni reste
    carte.touchZoomRotate.disableRotation();
    carte.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'top-right');
    var survol = ['boolean', ['feature-state', 'survol'], false];
    carte.on('style.load', function () {
      var calcule = getComputedStyle(plan);
      var c = function (nom) { return calcule.getPropertyValue('--' + nom).trim(); };
      var couleur = ['case', survol, c('large'), c('encre')];
      carte.addSource('zones', { type: 'geojson', data: pointsZones });
      // Le fond ne nomme plus les pays que Nootic nomme déjà (le continent garde les siens).
      var nomsPays = ['literal', zones.filter(function (z) { return z.nv === 'pays' || z.nv === 'seul'; }).map(function (z) { return z.n; })];
      if (carte.getLayer('places_country')) {
        carte.setFilter('places_country', ['all', ['==', ['get', 'kind'], 'country'],
          ['!', ['any', ['in', ['get', 'name'], nomsPays], ['in', ['coalesce', ['get', 'name:fr'], ''], nomsPays]]]]);
      }
      // Halo sous le nom survolé : la zone change de couleur pour dire qu'on peut l'ouvrir.
      carte.addLayer({ id: 'zones-halo', type: 'circle', source: 'zones', paint: {
        'circle-radius': ['interpolate', ['linear'], ['zoom'], 3, 14, 8, 36], 'circle-color': c('large'),
        'circle-opacity': ['case', survol, 0.18, 0], 'circle-stroke-color': c('large'), 'circle-stroke-width': ['case', survol, 1.5, 0] } });
      // Noms des zones, posés en dernier : ils l'emportent sur les étiquettes du fond. Pays de loin, îles de près.
      // Les noms s'écartent de leur point plutôt que de disparaître quand ils se gênent (arc serré des Petites Antilles).
      var place = { 'text-variable-anchor': ['center', 'top', 'bottom', 'left', 'right'], 'text-radial-offset': 0.4, 'text-justify': 'auto' };
      carte.addLayer({ id: 'zones-pays', type: 'symbol', source: 'zones', filter: ['in', ['get', 'nv'], ['literal', ['pays', 'seul']]], maxzoom: 6.5, layout: Object.assign({
        'text-field': ['upcase', ['get', 'n']], 'text-font': ['Noto Sans Medium'], 'text-letter-spacing': 0.12, 'text-padding': 6,
        'text-size': ['interpolate', ['linear'], ['zoom'], 3, 11, 6, 14] }, place),
        paint: { 'text-color': ['case', survol, c('large'), c('encre-douce')], 'text-halo-color': c('fond'), 'text-halo-width': 1.5 } });
      carte.addLayer({ id: 'zones-iles', type: 'symbol', source: 'zones', filter: ['!=', ['get', 'nv'], 'pays'], minzoom: 5.5, layout: Object.assign({
        'text-field': ['get', 'n'], 'text-font': ['Noto Sans Medium'], 'text-padding': 4,
        'text-size': ['interpolate', ['linear'], ['zoom'], 5.5, 12, 9, 15] }, place),
        paint: { 'text-color': couleur, 'text-halo-color': c('fond'), 'text-halo-width': 1.5 } });
    });
    window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', function () { carte.setStyle(outils.style(plan)); });

    // Survol : la zone s'allume ; après ATTENTE_FICHE, ou au clic (toucher), sa mini-fiche s'ouvre.
    var fiche = null, zoneFiche = null, epinglee = false, allumee = null, minuterie = null, attente = null;
    function allumer(i) {
      if (allumee === i) return;
      if (allumee !== null) carte.setFeatureState({ source: 'zones', id: allumee }, { survol: false });
      allumee = i;
      if (i !== null) carte.setFeatureState({ source: 'zones', id: i }, { survol: true });
      carte.getCanvas().style.cursor = i !== null ? 'pointer' : '';
    }
    function cacher() {
      clearTimeout(minuterie);
      if (fiche) plan.removeChild(fiche);
      fiche = null; zoneFiche = null; epinglee = false;
    }
    function bientotCacher() {
      clearTimeout(minuterie);
      if (!epinglee) minuterie = setTimeout(cacher, 250);
    }
    function montrer(z, point, epingler) {
      clearTimeout(minuterie);
      if (zoneFiche !== z) {
        cacher();
        fiche = ficheZone(z);
        zoneFiche = z;
        fiche.addEventListener('mouseenter', function () { clearTimeout(minuterie); });
        fiche.addEventListener('mouseleave', bientotCacher);
        fiche.querySelector('.h-fiche__fermer').addEventListener('click', cacher);
        plan.appendChild(fiche);
        // Près du pointeur, dans la carte ; de l'autre côté quand elle déborderait.
        var x = point.x + 14, y = point.y + 14;
        if (x + fiche.offsetWidth > plan.clientWidth - 8) x = Math.max(8, point.x - fiche.offsetWidth - 14);
        if (y + fiche.offsetHeight > plan.clientHeight - 8) y = Math.max(8, point.y - fiche.offsetHeight - 14);
        fiche.style.left = x + 'px';
        fiche.style.top = y + 'px';
      }
      epinglee = epinglee || epingler;
    }
    function sous(point) {
      var f = carte.queryRenderedFeatures(point, { layers: COUCHES_ZONES })[0];
      return f ? f.id : null;
    }
    carte.on('mousemove', function (e) {
      var i = sous(e.point);
      if (i === allumee) return;
      clearTimeout(attente);
      allumer(i);
      if (i !== null) {
        if (!epinglee) attente = setTimeout(function () { montrer(zones[i], e.point, false); }, ATTENTE_FICHE);
      } else bientotCacher();
    });
    carte.on('mouseout', function () { clearTimeout(attente); allumer(null); bientotCacher(); });
    carte.on('click', function (e) {
      var i = sous(e.point);
      clearTimeout(attente);
      if (i !== null) { allumer(i); montrer(zones[i], e.point, true); }
      else if (fiche) cacher();
    });
    carte.on('movestart', function () { clearTimeout(attente); if (!epinglee) cacher(); });
  }
  if (plan && outils) {
    Promise.all([outils.bibliotheques(), outils.fond(plan.getAttribute('data-fond')), charger()])
      .then(function (r) { ouvrirPlan(r[1]); })
      .catch(function () {});  // réseau ou bibliothèque indisponible : le fond uni reste
  }
})();
