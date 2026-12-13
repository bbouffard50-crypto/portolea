/* Portolea — page « Proposer un lieu » (D042, docs/AVIS.md §7 ; quatre étapes, D077). HTML : site/page_proposer.py. Après site.js, carte.js et avis.js
   (constructeurs du formulaire : window.portolea.avisFormulaire). Carte MapLibre pour placer le repère, doublons d'après
   l'index de recherche (lieux à moins de 1 000 m ; refus à moins de 200 m), envoi dans la table suggestions avec le jeton
   du membre ; connexion à la demande, brouillon dans sessionStorage. Sans configuration : démo. Étapes : genre, position, nom
   (assez pour créer la fiche : on peut envoyer), détails facultatifs. Un quai part comme un port, avec contenu.port.genre = quai. */
(function () {
  'use strict';
  var racine = document.querySelector('.w-proposer');
  var F = window.portolea && window.portolea.avisFormulaire;
  if (!racine || !F) return;
  var cfg = { url: racine.getAttribute('data-supabase-url'), cle: racine.getAttribute('data-supabase-cle') };
  var LANGUE = document.documentElement.lang || 'fr';
  var URL_ESPACE = '/' + LANGUE + '/compte/';
  var CLE_SESSION = 'portolea.session', CLE_BROUILLON = 'portolea.proposer', CLE_OUVRIR = 'portolea.proposer.ouvrir';
  var SCOPES = { google: 'openid email profile', facebook: 'public_profile email', azure: 'openid email profile', linkedin_oidc: 'openid profile email' };
  var NOMS = { google: 'Google', facebook: 'Facebook', azure: 'Microsoft', linkedin_oidc: 'LinkedIn' };
  var REFUS_M = 200, VOISINS_M = 1000, ETAPES = ['Le genre', 'La position', 'Le nom', 'Les détails'];
  var GENRES = { mouillage: 'Mouillage', port_marina: 'Port ou marina', quai: 'Quai ou ponton' };
  var dire = (window.portolea && window.portolea.dire) || function (t) { window.alert(t); };
  var form = racine.querySelector('form'), etape = 1, lieux = [], position = null, carte = null, repere = null, envoiEnCours = false, refPromesse = null;

  /* ---- session (même rangement que compte.js) ---- */
  function session() { try { return JSON.parse(localStorage.getItem(CLE_SESSION)); } catch (e) { return null; } }
  function garder(s) { localStorage.setItem(CLE_SESSION, JSON.stringify(s)); }
  function oublier() { localStorage.removeItem(CLE_SESSION); }
  function delai() {  // 15 s sans réponse : l'appel échoue au lieu de tourner sans fin (anciens navigateurs : pas de délai)
    return (typeof AbortSignal !== 'undefined' && AbortSignal.timeout) ? AbortSignal.timeout(15000) : undefined;
  }
  function api(chemin, options) {
    options = options || {};
    var s = session(), entetes = { apikey: cfg.cle, 'Content-Type': 'application/json' };
    if (s) entetes.Authorization = 'Bearer ' + s.access_token;
    if (options.prefer) entetes.Prefer = options.prefer;
    return fetch(cfg.url + chemin, { method: options.method || 'GET', headers: entetes, signal: delai(), body: options.corps === undefined ? undefined : JSON.stringify(options.corps) })
      .then(function (r) {
        if (r.status === 204) return null;
        return r.text().then(function (t) {
          var json = null;
          try { json = t ? JSON.parse(t) : null; } catch (e) { json = null; }
          if (!r.ok) { var e2 = new Error((json && (json.message || json.msg || json.error_description)) || ('Erreur ' + r.status)); e2.statut = r.status; throw e2; }
          return json;
        });
      });
  }
  function rafraichir() {
    var s = session();
    if (!s) return Promise.reject(new Error('anonyme'));
    if (s.expires_at - Date.now() / 1000 > 60) return Promise.resolve(s);
    return api('/auth/v1/token?grant_type=refresh_token', { method: 'POST', corps: { refresh_token: s.refresh_token } })
      .then(function (j) { garder({ access_token: j.access_token, refresh_token: j.refresh_token, expires_at: Math.floor(Date.now() / 1000) + j.expires_in }); return session(); },
        function () { oublier(); throw new Error('anonyme'); });
  }
  function sujet(jeton) { try { return JSON.parse(atob(jeton.split('.')[1].replace(/-/g, '+').replace(/_/g, '/'))).sub || null; } catch (e) { return null; } }
  function referentiel() {
    if (!refPromesse) refPromesse = fetch('/assets/avis.json').then(function (r) { if (!r.ok) throw new Error('referentiel'); return r.json(); })
      .catch(function () { refPromesse = null; throw new Error('referentiel'); });
    return refPromesse;
  }
  function montrer(etat) { racine.querySelectorAll('[data-etat]').forEach(function (el) { el.hidden = el.getAttribute('data-etat') !== etat; }); }
  function erreur(t) { var el = form.querySelector('[data-erreur]'); el.textContent = t || ''; el.hidden = !t; if (t) el.scrollIntoView({ block: 'nearest' }); }
  function connecter(f) {
    sessionStorage.setItem('portolea.retour', location.pathname);
    sessionStorage.setItem(CLE_OUVRIR, '1');
    brouillon();
    var p = new URLSearchParams({ provider: f, redirect_to: location.origin + URL_ESPACE, scopes: SCOPES[f] || '' });
    location.href = cfg.url + '/auth/v1/authorize?' + p.toString();
  }

  /* ---- coordonnées et doublons ---- */
  function lireCoordonnees(t) {  // « 14°28.5'N 61°05'W », « 14 28.5 N 61 05 W », « 14.475, -61.083 »
    t = String(t).trim().replace(/,/g, function (m, i, s) { return /\d,\d/.test(s.slice(i - 1, i + 2)) && !/\s/.test(s) ? '.' : m; });
    var dm = /(\d{1,2})[°\s]+(\d{1,2}(?:[.,]\d+)?)['’′\s]*([NS])[\s,;]+(\d{1,3})[°\s]+(\d{1,2}(?:[.,]\d+)?)['’′\s]*([EOW])/i.exec(t);
    if (dm) {
      var lat = (+dm[1] + parseFloat(dm[2].replace(',', '.')) / 60) * (/S/i.test(dm[3]) ? -1 : 1);
      var lon = (+dm[4] + parseFloat(dm[5].replace(',', '.')) / 60) * (/[OW]/i.test(dm[6]) ? -1 : 1);
      return { lat: lat, lon: lon };
    }
    var dec = /^(-?\d{1,2}(?:\.\d+)?)[\s,;]+(-?\d{1,3}(?:\.\d+)?)$/.exec(t);
    return dec ? { lat: parseFloat(dec[1]), lon: parseFloat(dec[2]) } : null;
  }
  function valide(p) { return p && isFinite(p.lat) && isFinite(p.lon) && Math.abs(p.lat) <= 90 && Math.abs(p.lon) <= 180; }
  function metres(a, b) {
    var c = Math.cos(a.lat * Math.PI / 180);
    return 1852 * 60 * Math.hypot(b.lat - a.lat, (b.lon - a.lon) * c);
  }
  function voisins(p) {
    return lieux.map(function (x) { return { lieu: x, d: metres(p, { lat: x.la, lon: x.lo }) }; })
      .filter(function (v) { return v.d <= VOISINS_M; }).sort(function (a, b) { return a.d - b.d; }).slice(0, 6);
  }
  function placer(p, depuisCarte) {
    position = valide(p) ? { lat: Math.round(p.lat * 1e6) / 1e6, lon: Math.round(p.lon * 1e6) / 1e6 } : null;
    if (!depuisCarte) form.elements.position.value = position ? position.lat + ', ' + position.lon : form.elements.position.value;
    else form.elements.position.value = position ? position.lat + ', ' + position.lon : '';
    if (carte && position) {
      if (!repere) repere = new maplibregl.Marker({ draggable: true, color: '#e8590c' }).setLngLat([position.lon, position.lat]).addTo(carte)
        .on('dragend', function () { var ll = repere.getLngLat(); placer({ lat: ll.lat, lon: ll.lng }, true); });
      else repere.setLngLat([position.lon, position.lat]);
      if (!depuisCarte) carte.easeTo({ center: [position.lon, position.lat], zoom: Math.max(carte.getZoom(), 12) });
    }
    doublons();
    brouillon();
  }
  function doublons() {
    var zone = racine.querySelector('[data-doublons]');
    if (!position) { zone.hidden = true; return; }
    var v = voisins(position);
    zone.hidden = !v.length;
    if (!v.length) return;
    var refus = v[0].d < REFUS_M;
    zone.className = 'w-doublons' + (refus ? ' w-doublons--refus' : '');
    zone.innerHTML = '<p><strong>' + (refus ? 'Ce lieu existe déjà sur Portolea.' : 'Est-ce l’un de ceux-ci ?') + '</strong>'
      + (refus ? ' À moins de 200 m, on complète la fiche plutôt que d’en créer une autre.' : ' S’il y est, complétez sa fiche plutôt que d’en créer une autre.') + '</p><ul>'
      + v.map(function (x) {
        return '<li><a href="' + F.esc(x.lieu.u) + '">' + F.esc(x.lieu.n) + '</a> <span>· ' + Math.round(x.d) + ' m</span>'
          + (refus && x === v[0] ? ' · <a href="' + F.esc(x.lieu.u) + '#avis">Compléter ou corriger ce lieu</a>' : '') + '</li>';
      }).join('') + '</ul>';
  }

  /* ---- carte ---- */
  function lancerCarte() {
    var outils = window.portolea.carte, conteneur = document.getElementById('w-carte');
    if (!outils || !conteneur || !window.fetch) return;
    var police = outils.polices(racine.getAttribute('data-polices'));
    Promise.all([outils.bibliotheques(), outils.fond(racine.getAttribute('data-fond'))]).then(function (r) {
      outils.protocoles(r[1], police);
      carte = new maplibregl.Map({ container: conteneur, style: outils.style(racine), locale: outils.TEXTES, attributionControl: { compact: true },
        center: position ? [position.lon, position.lat] : [-62.5, 15.5], zoom: position ? 12 : 5.3, minZoom: 4, maxZoom: 17,
        cooperativeGestures: true, dragRotate: false, pitchWithRotate: false, touchPitch: false });
      carte.addControl(new maplibregl.NavigationControl({ showCompass: false }));
      carte.on('click', function (e) { placer({ lat: e.lngLat.lat, lon: e.lngLat.lng }, true); });
      carte.on('load', function () {
        carte.addSource('lieux', { type: 'geojson', data: { type: 'FeatureCollection', features: lieux.map(function (x) {
          return { type: 'Feature', properties: { nom: x.n }, geometry: { type: 'Point', coordinates: [x.lo, x.la] } }; }) } });
        carte.addLayer({ id: 'lieux', type: 'circle', source: 'lieux', paint: { 'circle-color': '#0a7872', 'circle-radius': 4, 'circle-stroke-color': '#fff', 'circle-stroke-width': 1 } });
        if (position) placer(position, false);
      });
      window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', function () { carte.setStyle(outils.style(racine)); });
    }).catch(function () { conteneur.textContent = 'Carte indisponible : écrivez les coordonnées.'; });
  }

  /* ---- étapes ---- */
  function lePlusProche(p) {
    return lieux.length ? lieux.reduce(function (a, b) { return metres(p, { lat: b.la, lon: b.lo }) < metres(p, { lat: a.la, lon: a.lo }) ? b : a; }) : null;
  }
  function recap() {
    var t = GENRES[form.elements.type_lieu.value] || '', proche = position && lePlusProche(position);
    if (position) t += ' · ' + position.lat + ', ' + position.lon + (proche ? ' · près de ' + proche.n : '');
    if (etape === 4 && form.elements.nom.value.trim()) t += ' · ' + form.elements.nom.value.trim();
    racine.querySelectorAll('[data-recap]').forEach(function (el) { el.textContent = t; });
  }
  function verifier(n) {  // ce qu'il faut pour quitter l'étape n vers la suivante (ou pour envoyer, n = 3)
    if (n === 1 && !form.elements.type_lieu.value) return 'Choisissez le genre de lieu.';
    if (n === 2) {
      if (!position) return 'Placez le lieu sur la carte ou écrivez ses coordonnées.';
      var v = voisins(position);
      if (v.length && v[0].d < REFUS_M) return 'Ce lieu existe déjà (' + v[0].lieu.n + ', à ' + Math.round(v[0].d) + ' m) : complétez sa fiche.';
    }
    var nom = form.elements.nom.value.trim();
    if (n === 3 && (nom.length < 3 || nom.length > 80)) return 'Le nom fait 3 à 80 caractères.';
    return '';
  }
  function aller(n) {
    etape = Math.max(1, Math.min(ETAPES.length, n));
    racine.querySelectorAll('[data-etape]').forEach(function (el) { el.hidden = +el.getAttribute('data-etape') !== etape; });
    racine.querySelector('[data-progression]').textContent = 'Étape ' + etape + ' sur ' + ETAPES.length + ' · ' + ETAPES[etape - 1];
    racine.querySelector('[data-barre]').style.width = Math.round(100 * etape / ETAPES.length) + '%';
    erreur('');
    recap();
    if (etape === 2) { if (!carte) lancerCarte(); else carte.resize(); }
    var champ = { 3: form.elements.nom, 4: form.elements.texte }[etape];
    if (champ) champ.focus(); else racine.querySelector('[data-progression]').scrollIntoView({ block: 'nearest' });
    brouillon();
  }
  function suivant() { var t = verifier(etape); if (t) erreur(t); else aller(etape + 1); }

  /* ---- brouillon et formulaire ---- */
  function brouillon() {
    try {
      sessionStorage.setItem(CLE_BROUILLON, JSON.stringify({ etape: etape, type_lieu: form.elements.type_lieu.value, position: position, nom: form.elements.nom.value,
        autres_noms: form.elements.autres_noms.value, texte: form.elements.texte.value, blocs: F.lireBlocs(form) }));
    } catch (e) { /* plein */ }
  }
  function restaurer() {
    var b = null;
    try { b = JSON.parse(sessionStorage.getItem(CLE_BROUILLON)); } catch (e) { b = null; }
    if (!b) return;
    if (b.type_lieu) form.elements.type_lieu.value = b.type_lieu;
    if (b.etape) etape = b.etape;
    form.elements.nom.value = b.nom || ''; form.elements.autres_noms.value = b.autres_noms || ''; form.elements.texte.value = b.texte || '';
    if (b.position) placer(b.position, false);
    var blocs = { cond: (b.blocs || {}).conditions || {}, crit: (b.blocs || {}).criteres || {}, fait: (b.blocs || {}).faits || {} };
    Array.prototype.forEach.call(form.elements, function (el) {
      var m = /^(cond|crit|fait)_(.+)$/.exec(el.name || '');
      if (el.name === 'services') { el.checked = ((b.blocs || {}).services || []).indexOf(el.value) >= 0; return; }
      if (!m || blocs[m[1]][m[2]] === undefined) return;
      var v = blocs[m[1]][m[2]];
      if (el.type === 'radio' || el.type === 'checkbox') el.checked = Array.isArray(v) ? v.indexOf(el.value) >= 0 : String(v) === el.value; else el.value = v;
    });
    typeChange();
  }
  function typeChange() {
    var port = form.elements.type_lieu.value !== 'mouillage';
    racine.querySelector('[data-si-port]').hidden = !port;
    racine.querySelector('[data-niveau2-contenu]').hidden = port;
  }
  function formulaire(ref) {
    var zone = racine.querySelector('[data-niveau2-contenu]');
    if (!zone.childElementCount) {
      zone.innerHTML = F.niveau2(ref, 'mouillage', []);
      zone.querySelectorAll('fieldset').forEach(function (b) { if (b.querySelector('[name^="cond_"]')) b.remove(); });  // conditions du séjour : pas sur une fiche
    }
    montrer('formulaire');
    restaurer();
    aller(etape);
  }
  function demarrer() {
    if (!cfg.url) { montrer('demo'); return; }
    if (!session()) {
      montrer('connexion');
      referentiel().then(function (ref) { racine.querySelector('[data-fournisseurs-liste]').innerHTML = F.fournisseurs(ref); },
        function () { racine.querySelector('[data-fournisseurs-liste]').innerHTML = '<li class="t-petit">Connexion indisponible hors ligne.</li>'; });
      return;
    }
    montrer('attente');
    Promise.all([rafraichir().then(function (s) {
      var uid = sujet(s.access_token);
      return api('/rest/v1/profils?select=pseudo&id=eq.' + uid).then(function (rows) { if (!rows || !rows[0]) throw new Error('profil'); });
    }), referentiel()]).then(function (r) { formulaire(r[1]); }, function (e) {
      if (e.message === 'anonyme' || e.statut === 401) { oublier(); demarrer(); }
      else if (e.message === 'profil') { sessionStorage.setItem('portolea.retour', location.pathname); sessionStorage.setItem(CLE_OUVRIR, '1'); location.href = URL_ESPACE; }
      else { montrer('demo'); racine.querySelector('[data-etat="demo"] p').textContent = 'Formulaire indisponible hors ligne : réessayez une fois connecté à Internet.'; }
    });
  }

  /* ---- envoi ---- */
  function traduire(e) {
    var m = e.message || '';
    if (/schema cache|Could not find the table/i.test(m)) return 'La base n’est pas encore prête pour les propositions (migration 004 à exécuter, docs/SUPABASE.md §3).';
    if (/quota_atteint/.test(m)) return 'Vous avez atteint la limite de 10 propositions par jour. Revenez demain.';
    if (/inscription_non_finalisee/.test(m)) return 'Finalisez d’abord votre inscription dans votre espace membre.';
    if (/type_hors_mvp/.test(m)) return 'Ce type de lieu n’est pas encore accepté.';
    if (/valeur_invalide|champ_inconnu|service_inconnu|valeurs_invalides/.test(m)) return 'Une valeur n’est pas reconnue : rechargez la page et réessayez.';
    if (e.statut === 401) return 'Votre session a expiré : reconnectez-vous.';
    if (e.statut === 403) return 'La base a refusé l’envoi : ' + (m || 'droits insuffisants') + '.';
    return m || 'Envoi impossible pour l’instant.';
  }
  function envoyer() {
    if (envoiEnCours) return;
    var nom = form.elements.nom.value.trim(), texte = form.elements.texte.value.trim();
    for (var n = 1; n <= 3; n++) { var t = verifier(n); if (t) { aller(n); return erreur(t); } }
    if (texte.length > 1000) return erreur('Mille caractères au plus pour « Pourquoi y aller ».');
    erreur('');
    var blocs = F.lireBlocs(form), contenu = {}, genre = form.elements.type_lieu.value, type = genre === 'quai' ? 'port_marina' : genre;
    ['conditions', 'criteres', 'faits'].forEach(function (b) { if (Object.keys(blocs[b]).length && type === 'mouillage') contenu[b] = blocs[b]; });
    if (blocs.services.length && type === 'mouillage') contenu.services = blocs.services;
    if (type === 'port_marina') {
      var port = {};
      ['port_vhf', 'port_telephone', 'port_places', 'port_tirant_m'].forEach(function (n) { var x = form.elements[n].value.trim(); if (x) port[n.slice(5)] = x.slice(0, 40); });
      if (genre === 'quai') port.genre = 'quai';
      if (Object.keys(port).length) contenu.port = port;
    }
    var autres = form.elements.autres_noms.value.trim();
    if (autres) contenu.autres_noms = autres.slice(0, 120);
    var proche = lePlusProche(position);
    var corps = { genre: 'ajout', type_lieu: type, nom: nom, lat: position.lat, lon: position.lon, texte: texte || null, contenu: contenu,
      zone_ext_key: proche ? proche.u.split('/').slice(0, -2).join('/') + '/' : null };  // la page de l'île ou du pays du lieu le plus proche
    var boutons = form.querySelectorAll('[data-envoyer]');
    envoiEnCours = true; boutons.forEach(function (b) { b.disabled = true; });
    api('/rest/v1/suggestions', { method: 'POST', corps: corps, prefer: 'return=minimal' }).then(function () {
      sessionStorage.removeItem(CLE_BROUILLON);
      montrer('merci');
      window.scrollTo({ top: 0 });
    }).catch(function (e) {
      if (e.statut === 401) { oublier(); demarrer(); return; }
      erreur(traduire(e));
    }).then(function () { envoiEnCours = false; boutons.forEach(function (b) { b.disabled = false; }); });
  }

  /* ---- branchement ---- */
  racine.addEventListener('click', function (e) {
    var f = e.target.closest('[data-fournisseur]');
    if (f) {
      if (f.hasAttribute('data-bientot')) { dire(NOMS[f.getAttribute('data-fournisseur')] + ' arrive bientôt. Utilisez un autre compte en attendant.'); return; }
      connecter(f.getAttribute('data-fournisseur')); return;
    }
    if (e.target.closest('[data-suivant]')) { suivant(); return; }
    if (e.target.closest('[data-retour]')) { aller(etape - 1); return; }
    if (e.target.closest('[data-ma-position]')) {
      if (!navigator.geolocation) { dire('Votre navigateur ne donne pas la position.'); return; }
      navigator.geolocation.getCurrentPosition(function (p) { placer({ lat: p.coords.latitude, lon: p.coords.longitude }, false); },
        function () { dire('Position indisponible : écrivez les coordonnées.'); }, { enableHighAccuracy: true, timeout: 10000 });
      return;
    }
    var radio = e.target.matches('input[type="radio"]') && e.target.closest('[data-decochable]') ? e.target : null;
    if (radio) {
      var etait = radio.getAttribute('data-etait') === '1';
      racine.querySelectorAll('input[type="radio"][name="' + radio.name + '"]').forEach(function (r) { r.removeAttribute('data-etait'); });
      if (etait) setTimeout(function () { radio.checked = false; brouillon(); }, 0);
    }
  });
  racine.addEventListener('pointerdown', function (e) {
    var label = e.target.closest('.v-pastille'), radio = label && label.querySelector('input[type="radio"]');
    if (radio && radio.checked) radio.setAttribute('data-etait', '1');
  });
  form.addEventListener('submit', function (e) { e.preventDefault(); if (etape < 3) suivant(); else envoyer(); });  // Entrée avant le nom : étape suivante
  form.addEventListener('input', function (e) {
    if (e.target.name === 'texte') racine.querySelector('[data-compteur]').textContent = String(e.target.value.length);
    if (e.target.name !== 'position') brouillon();
  });
  form.addEventListener('change', function (e) {
    if (e.target.name === 'position') { var p = lireCoordonnees(e.target.value); if (p) placer(p, false); else if (e.target.value.trim()) erreur('Coordonnées illisibles : 14°28.5\'N 61°05\'W ou 14.475, -61.083.'); }
    if (e.target.name === 'type_lieu') { typeChange(); aller(2); return; }  // un clic sur le genre passe à la position
    brouillon();
  });

  fetch(racine.getAttribute('data-index')).then(function (r) { return r.json(); }).then(function (index) {
    lieux = (index.lieux || index || []).filter(function (x) { return x.la !== undefined && x.lo !== undefined && x.u; });
  }).catch(function () { lieux = []; }).then(function () {
    sessionStorage.removeItem(CLE_OUVRIR);
    demarrer();
  });
  window.portolea.proposer = { lireCoordonnees: lireCoordonnees, metres: metres };
})();
