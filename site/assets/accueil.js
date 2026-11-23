/* Nootic — accueil : recherche, itinéraire, carte des escales et mini-fiche des zones. site.js et carte.js d'abord. */
(function () {
  'use strict';
  var page = document.querySelector('.s-page');
  if (!page || !window.nootic) return;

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

  // ---------- Index de recherche (chargé à la première saisie) ----------
  var index = null;
  var attente = null;
  var ORDRE = { zone: 0, mouillage: 1, port: 2, chantier: 3, repere: 4 };
  var SIGNE = {
    mouillage: ['n-marqueur n-marqueur--petit', 'anchor'],
    port: ['n-marqueur n-marqueur--petit n-marqueur--port', 'sailboat'],
    chantier: ['n-marqueur n-marqueur--petit n-marqueur--port', 'hammer'],
    repere: ['n-marqueur n-marqueur--repere', null]
  };

  function norme(texte) {
    return texte.normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/[’'\-]/g, ' ').toLowerCase();
  }
  function charger() {
    if (index) return Promise.resolve(index);
    if (!attente) {
      attente = (window.NOOTIC_INDEX ? Promise.resolve(window.NOOTIC_INDEX)
        : fetch(page.getAttribute('data-index')).then(function (r) { return r.json(); }))
        .then(function (lieux) {
          lieux.forEach(function (x) { x.cle = norme(x.n); });
          index = lieux;
          return index;
        });
    }
    return attente;
  }
  function chercher(texte, filtre) {
    var q = norme(texte).trim();
    if (q.length < 2) return [];
    var trouves = [];
    index.forEach(function (x) {
      if (filtre && !filtre(x)) return;
      var p = x.cle.indexOf(q);
      if (p < 0) return;
      var rang = p === 0 ? 0 : x.cle.charAt(p - 1) === ' ' ? 1 : 2; // début du nom, début d'un mot, ailleurs
      trouves.push({ x: x, score: rang * 10 + ORDRE[x.t] });
    });
    trouves.sort(function (a, b) { return a.score - b.score || a.x.n.length - b.x.n.length; });
    return trouves.slice(0, 7).map(function (t) { return t.x; });
  }

  // ---------- Champ à suggestions ----------
  function suggestions(champ, options) {
    var boite = champ.closest('.h-combo');
    var liste = creer('ul', 'h-liste');
    var resultats = [];
    var actif = -1;
    var choisi = null;
    liste.id = champ.id + '-liste';
    liste.setAttribute('role', 'listbox');
    liste.setAttribute('aria-label', 'Suggestions');
    liste.hidden = true;
    boite.appendChild(liste);
    champ.setAttribute('role', 'combobox');
    champ.setAttribute('aria-autocomplete', 'list');
    champ.setAttribute('aria-expanded', 'false');
    champ.setAttribute('aria-controls', liste.id);

    function fermer() {
      liste.hidden = true;
      actif = -1;
      champ.setAttribute('aria-expanded', 'false');
      champ.removeAttribute('aria-activedescendant');
    }
    function marquer(i) {
      [].forEach.call(liste.children, function (li, k) { li.setAttribute('aria-selected', String(k === i)); });
      actif = i;
      if (i < 0) { champ.removeAttribute('aria-activedescendant'); return; }
      champ.setAttribute('aria-activedescendant', liste.children[i].id);
      liste.children[i].scrollIntoView({ block: 'nearest' });
    }
    function prendre(x) {
      choisi = x;
      champ.value = x.n;
      fermer();
      if (options.surChoix) options.surChoix(x);
    }
    function afficher() {
      charger().then(function () {
        if (document.activeElement !== champ) return;
        resultats = chercher(champ.value, options.filtre);
        liste.textContent = '';
        if (champ.value.trim().length < 2) { fermer(); return; }
        if (!resultats.length) {
          var vide = creer('li', 'h-option h-option--vide', 'Aucun lieu à ce nom. Essayez une île ou une baie.');
          vide.setAttribute('role', 'option');
          vide.setAttribute('aria-disabled', 'true');
          liste.appendChild(vide);
        }
        resultats.forEach(function (x, i) {
          var li = creer('li', 'h-option');
          var signe = creer('span', 'h-option__signe');
          var texte = creer('span');
          li.id = liste.id + '-' + i;
          li.setAttribute('role', 'option');
          li.setAttribute('aria-selected', 'false');
          li.dataset.i = i;
          if (x.t === 'zone') signe.appendChild(icone('map-pin'));
          else {
            var marque = creer('span', SIGNE[x.t][0]);
            if (SIGNE[x.t][1]) marque.appendChild(icone(SIGNE[x.t][1]));
            signe.appendChild(marque);
          }
          texte.appendChild(creer('span', 'h-option__nom', x.n));
          texte.appendChild(creer('span', 'h-option__zone', x.s));
          li.appendChild(signe);
          li.appendChild(texte);
          liste.appendChild(li);
        });
        actif = -1;
        liste.hidden = false;
        champ.setAttribute('aria-expanded', 'true');
      });
    }

    champ.addEventListener('input', function () { choisi = null; afficher(); });
    champ.addEventListener('focus', function () { charger(); if (!choisi && champ.value.trim().length >= 2) afficher(); });
    champ.addEventListener('blur', function () { setTimeout(fermer, 150); });
    champ.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') { fermer(); return; }
      if (liste.hidden || !resultats.length) return;
      if (e.key === 'ArrowDown') { e.preventDefault(); marquer((actif + 1) % resultats.length); }
      else if (e.key === 'ArrowUp') { e.preventDefault(); marquer((actif + resultats.length - 1) % resultats.length); }
      else if (e.key === 'Enter' && actif >= 0) { e.preventDefault(); prendre(resultats[actif]); }
    });
    liste.addEventListener('mousedown', function (e) { e.preventDefault(); }); // le champ garde le focus
    liste.addEventListener('click', function (e) {
      var li = e.target.closest('[data-i]');
      if (li) prendre(resultats[+li.dataset.i]);
    });

    return {
      // le lieu choisi dans la liste, sinon celui dont le nom est exactement le texte saisi
      lieu: function () {
        if (choisi || !index) return choisi;
        var saisi = norme(champ.value).trim();
        return index.filter(function (x) { return x.cle === saisi && (!options.filtre || options.filtre(x)); })[0] || null;
      }
    };
  }

  // L'aperçu ne contient que l'accueil : il dit que la fiche existe plutôt que « page à construire ».
  function ouvrir(x) {
    if (apercu) dire('Fiche « ' + x.n + ' » trouvée : elle s’ouvre sur le site complet, cet aperçu ne contient que l’accueil.');
    else aller(x.u);
  }

  // ---------- Chercher un lieu ----------
  var q = document.getElementById('q');
  var formulaire = page.querySelector('.h-recherche');
  if (q && formulaire) {
    var aUneFiche = function (x) { return x.f === 1; };
    suggestions(q, { filtre: aUneFiche, surChoix: ouvrir });
    // Pas encore de page de résultats : « Chercher » ouvre la fiche la mieux classée.
    formulaire.addEventListener('submit', function (e) {
      e.preventDefault();
      var texte = q.value.trim();
      if (!texte) { q.focus(); return; }
      charger().then(function () {
        var premier = chercher(texte, aUneFiche)[0];
        if (premier) ouvrir(premier);
        else window.nootic.dire('Aucune fiche pour « ' + texte + ' » : essayez un autre nom.');
      });
    });
  }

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

  // ---------- Carte des escales, en plein écran sous la recherche (carte.js) ----------
  var plan = page.querySelector('.h-plan[data-fond]');
  var outils = window.nootic.carte;
  var COUCHES_ZONES = ['zones-pays', 'zones-iles'];
  var LANGUES = { EN: 'Anglais', FR: 'Français', ES: 'Espagnol', NL: 'Néerlandais' };
  function nomCourt(nom) { return nom.split(/ \/ | : |, /)[0]; }
  function bulle(x) {
    var boite = creer('div', 'l-repere__bulle');
    boite.appendChild(creer('p', 'l-repere__type', x.s));
    boite.appendChild(creer('p', 'l-repere__nom', x.n));
    var lien = creer('a', 'n-btn n-btn--secondaire', 'Ouvrir la fiche');
    lien.href = x.u;
    lien.addEventListener('click', function (e) { e.preventDefault(); e.stopPropagation(); ouvrir(x); });
    boite.appendChild(lien);
    return boite;
  }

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
    var escales = index.filter(function (x) { return x.f === 1 && place(x); });
    var zones = index.filter(function (x) { return x.t === 'zone' && x.ce; });
    var points = { type: 'FeatureCollection', features: escales.map(function (x, i) {
      return { type: 'Feature', id: i, geometry: { type: 'Point', coordinates: [x.lo, x.la] }, properties: { n: nomCourt(x.n), t: x.t } };
    }) };
    var pointsZones = { type: 'FeatureCollection', features: zones.map(function (z, i) {
      return { type: 'Feature', id: i, geometry: { type: 'Point', coordinates: [z.ce[1], z.ce[0]] }, properties: { n: z.n, nv: z.nv } };
    }) };
    var lo = escales.map(function (x) { return x.lo; }), la = escales.map(function (x) { return x.la; });
    // Sur grand écran, la barre de recherche couvre le haut de la carte : les escales se cadrent dessous.
    var large = window.matchMedia('(min-width: 900px)').matches;
    var carte;
    try {
      carte = new maplibregl.Map({
        container: plan.querySelector('.h-plan__vue'), style: outils.style(plan), locale: outils.TEXTES, attributionControl: { compact: true },
        bounds: [[Math.min.apply(null, lo), Math.min.apply(null, la)], [Math.max.apply(null, lo), Math.max.apply(null, la)]],
        fitBoundsOptions: { padding: large ? { top: 150, bottom: 48, left: 48, right: 72 } : { top: 24, bottom: 56, left: 24, right: 56 } },
        maxBounds: [[-92, 4], [-52, 32]], minZoom: 3, maxZoom: 10,
        cooperativeGestures: true, dragRotate: false, pitchWithRotate: false, touchPitch: false
      });
    } catch (erreur) { return; }  // pas de WebGL : le fond uni reste
    carte.touchZoomRotate.disableRotation();
    carte.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'top-right');
    carte.on('style.load', function () {
      var calcule = getComputedStyle(plan);
      var c = function (nom) { return calcule.getPropertyValue('--' + nom).trim(); };
      var halo = { 'text-color': c('encre'), 'text-halo-color': c('fond'), 'text-halo-width': 1.5 };
      carte.addSource('escales', { type: 'geojson', data: points });
      carte.addSource('zones', { type: 'geojson', data: pointsZones });
      carte.addLayer({ id: 'escales', type: 'circle', source: 'escales', paint: {
        'circle-radius': ['interpolate', ['linear'], ['zoom'], 3, 3.5, 8, 7],
        'circle-color': ['match', ['get', 't'], 'port', c('encre'), c('large')],
        'circle-stroke-color': c('surface'), 'circle-stroke-width': 1.5 } });
      carte.addLayer({ id: 'noms', type: 'symbol', source: 'escales', minzoom: 7, layout: {
        'text-field': ['get', 'n'], 'text-font': ['Noto Sans Medium'], 'text-size': 12,
        'text-offset': [0, 0.9], 'text-anchor': 'top', 'text-optional': true }, paint: halo });
      // Noms des zones, posés en dernier : ils l'emportent sur les étiquettes du fond. Pays de loin, îles de près.
      // Le fond ne nomme plus les pays que Nootic nomme déjà (le continent garde les siens).
      var nomsPays = ['literal', zones.filter(function (z) { return z.nv === 'pays'; }).map(function (z) { return z.n; })];
      if (carte.getLayer('places_country')) {
        carte.setFilter('places_country', ['all', ['==', ['get', 'kind'], 'country'],
          ['!', ['any', ['in', ['get', 'name'], nomsPays], ['in', ['coalesce', ['get', 'name:fr'], ''], nomsPays]]]]);
      }
      carte.addLayer({ id: 'zones-pays', type: 'symbol', source: 'zones', filter: ['==', ['get', 'nv'], 'pays'], maxzoom: 6.5, layout: {
        'text-field': ['upcase', ['get', 'n']], 'text-font': ['Noto Sans Medium'], 'text-letter-spacing': 0.12, 'text-padding': 6,
        'text-size': ['interpolate', ['linear'], ['zoom'], 3, 10.5, 6, 13] },
        paint: { 'text-color': c('encre-douce'), 'text-halo-color': c('fond'), 'text-halo-width': 1.5 } });
      carte.addLayer({ id: 'zones-iles', type: 'symbol', source: 'zones', filter: ['!=', ['get', 'nv'], 'pays'], minzoom: 5.5, layout: {
        'text-field': ['get', 'n'], 'text-font': ['Noto Sans Medium'], 'text-padding': 4,
        'text-size': ['interpolate', ['linear'], ['zoom'], 5.5, 12, 9, 15] }, paint: halo });
    });
    carte.on('click', 'escales', function (e) {
      if (zoneSous(e.point)) return;  // le nom d'une zone recouvre le point : c'est la zone qu'on a touchée
      var x = escales[e.features[0].id];
      new maplibregl.Popup({ offset: 12, maxWidth: '260px' }).setLngLat([x.lo, x.la]).setDOMContent(bulle(x)).addTo(carte);
    });
    carte.on('mouseenter', 'escales', function () { carte.getCanvas().style.cursor = 'pointer'; });
    carte.on('mouseleave', 'escales', function () { carte.getCanvas().style.cursor = ''; });
    window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', function () { carte.setStyle(outils.style(plan)); });

    // Mini-fiche au survol du nom d'une zone ; au toucher, elle reste jusqu'à « Fermer » ou un toucher ailleurs.
    var fiche = null, zoneFiche = null, epinglee = false, survol = false, minuterie = null;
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
    function zoneSous(point) {
      var f = carte.queryRenderedFeatures(point, { layers: COUCHES_ZONES })[0];
      return f ? zones[f.id] : null;
    }
    carte.on('mousemove', function (e) {
      var z = zoneSous(e.point);
      if (z) {
        survol = true;
        carte.getCanvas().style.cursor = 'pointer';
        if (!epinglee) montrer(z, e.point, false);
      } else if (survol) {
        survol = false;
        if (!carte.queryRenderedFeatures(e.point, { layers: ['escales'] }).length) carte.getCanvas().style.cursor = '';
        bientotCacher();
      }
    });
    carte.on('click', function (e) {
      var z = zoneSous(e.point);
      if (z) montrer(z, e.point, true);
      else if (fiche) cacher();
    });
    carte.on('movestart', function () { if (!epinglee) cacher(); });
  }
  if (plan && outils) {
    Promise.all([outils.bibliotheques(), outils.fond(plan.getAttribute('data-fond')), charger()])
      .then(function (r) { ouvrirPlan(r[1]); })
      .catch(function () {});  // réseau ou bibliothèque indisponible : le fond uni reste
  }
})();
