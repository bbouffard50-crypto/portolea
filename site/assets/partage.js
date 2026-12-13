/* Portolea — itinéraire partagé (D048, docs/COMPTE-ENTREPRISE.md) : /{lg}/i/{jeton}/, lu sans compte.
   Lit itineraire_partage(jeton) (migration 006 : champs publics, marque seulement si elle est vérifiée) et dessine la page.
   Tout ce qui vient de la base est écrit en texte (textContent) ; liens et couleurs sont contrôlés avant usage.
   PDF : la feuille d'impression du navigateur ; GPX : les escales ; carte : au clic, sur le fond de Portolea (carte.js).
   Sans compte, la base ne renvoie qu'un aperçu (D089, migration 019) : jours suivants fermés ; carte, PDF, GPX et jours fermés
   ouvrent l'invitation à créer un compte, qui ramène ici (portolea.retour, compte.js). Connecté, on lit avec le jeton du membre. */
(function () {
  'use strict';
  var racine = document.querySelector('.p-partage');
  if (!racine) return;
  var URL_SB = racine.getAttribute('data-supabase-url'), CLE = racine.getAttribute('data-supabase-cle');
  var LANGUE = document.documentElement.lang || 'fr';
  var dire = (window.portolea && window.portolea.dire) || function (t) { window.alert(t); };
  var MOIS = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre'];
  var FORMALITES = { sortie: 'Clearance de sortie', entree: 'Clearance d’entrée', interne: 'Formalités au port' };
  var it = null, carte = null;

  function etat(nom) { racine.querySelectorAll('[data-etat]').forEach(function (el) { el.hidden = el.getAttribute('data-etat') !== nom; }); }
  function el(balise, classe, texte) {
    var n = document.createElement(balise);
    if (classe) n.className = classe;
    if (texte != null) n.textContent = texte;
    return n;
  }
  function ico(nom) {
    var s = document.createElementNS('http://www.w3.org/2000/svg', 'svg'), u = document.createElementNS('http://www.w3.org/2000/svg', 'use');
    s.setAttribute('class', 'lucide'); s.setAttribute('viewBox', '0 0 24 24'); s.setAttribute('aria-hidden', 'true');
    u.setAttribute('href', '#i-' + nom); s.appendChild(u);
    return s;
  }
  function nombre(x, d) { return Number(x).toFixed(d == null ? 1 : d).replace('.', ',').replace(/,0$/, ''); }
  function duree(h) { var m = Math.round(h * 60), hh = Math.floor(m / 60), mm = m % 60; return hh ? hh + ' h' + (mm ? ' ' + ('0' + mm).slice(-2) : '') : mm + ' min'; }
  function heure(hhmm) { var p = String(hhmm).split(':'); return +p[0] + ' h' + (p[1] && p[1] !== '00' ? ' ' + p[1] : ''); }
  function date(iso, annee) {
    var d = new Date(iso + 'T12:00:00Z');
    return isNaN(d) ? '' : d.toLocaleDateString('fr-FR', { weekday: 'long', day: 'numeric', month: 'long', year: annee ? 'numeric' : undefined, timeZone: 'UTC' });
  }
  function capitale(t) { return t.charAt(0).toUpperCase() + t.slice(1); }

  // Blanc lisible sur la couleur (contraste AA 4,5), sinon assombrie : même calcul que l'espace membre (compte.js).
  function luminance(hex) {
    return [1, 3, 5].reduce(function (s, i, n) {
      var c = parseInt(hex.substr(i, 2), 16) / 255;
      return s + [0.2126, 0.7152, 0.0722][n] * (c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4));
    }, 0);
  }
  function lisible(hex) {
    if (!/^#[0-9a-f]{6}$/i.test(hex || '')) return null;
    hex = hex.toLowerCase();
    for (var n = 0; n < 60 && 1.05 / (luminance(hex) + 0.05) < 4.5; n++) {
      hex = '#' + [1, 3, 5].map(function (i) { return ('0' + Math.floor(parseInt(hex.substr(i, 2), 16) * 0.92).toString(16)).slice(-2); }).join('');
    }
    return hex;
  }

  window.portolea = window.portolea || {};
  window.portolea.partage = { lisible: lisible };

  function lieu(cle) { return (it.resultat.lieux || {})[cle] || { n: cle }; }
  /* Un nom derrière « à » ou « de » : « au Marin », « aux Saintes », « du Marin », « d’Admiralty Bay » (comme itineraire-page.js). */
  function aLieu(n) { return /^les /i.test(n) ? 'aux ' + n.slice(4) : /^le /i.test(n) ? 'au ' + n.slice(3) : 'à ' + n; }
  function deLieu(n) { return /^les /i.test(n) ? 'des ' + n.slice(4) : /^le /i.test(n) ? 'du ' + n.slice(3) : /^(la |l’|l')/i.test(n) ? 'de ' + n : (/^[aeiouéèîh]/i.test(n) ? 'd’' : 'de ') + n; }
  function lienLieu(cle) {
    var l = lieu(cle);
    if (!l.u || !/^\/[a-z]{2}\/[^\s"'<>]*$/.test(l.u)) return el('strong', null, l.n);
    var a = el('a', null, l.n);
    a.href = l.u; a.target = '_blank'; a.rel = 'noopener';
    return a;
  }

  function marque(m) {
    var zone = racine.querySelector('[data-marque]');
    if (!m) {
      zone.classList.add('p-marque--portolea');
      zone.appendChild(el('strong', 'p-marque__nom', 'Portolea'));
      if (it.auteur) zone.appendChild(el('span', 'p-marque__ligne', 'Préparé par ' + it.auteur));
      return;
    }
    var doc = racine.querySelector('.p-doc'), p = lisible(m.couleur_principale), a = lisible(m.couleur_accent);
    if (p) doc.style.setProperty('--p-principale', p);
    if (a) doc.style.setProperty('--p-accent', a);
    if (m.logo_chemin && /^[0-9a-f-]{36}\/logo-[0-9]{1,15}\.(png|webp)$/.test(m.logo_chemin)) {
      var img = el('img', 'p-marque__logo');
      img.alt = m.nom; img.src = URL_SB + '/storage/v1/object/public/logos/' + m.logo_chemin;
      zone.appendChild(img);
    }
    var bloc = el('div', 'p-marque__texte');
    bloc.appendChild(el('strong', 'p-marque__nom', m.nom));
    var contact = el('p', 'p-marque__ligne');
    if (m.ville) contact.appendChild(el('span', null, m.ville));
    if (m.telephone) { var t = el('a', null, m.telephone); t.href = 'tel:' + m.telephone.replace(/[^0-9+]/g, ''); contact.appendChild(t); }
    if (m.email_contact && /^[^@\s<>"]+@[^@\s<>"]+$/.test(m.email_contact)) { var c = el('a', null, m.email_contact); c.href = 'mailto:' + m.email_contact; contact.appendChild(c); }
    if (m.site_web && /^https?:\/\/[^\s<>"]+$/i.test(m.site_web)) {
      var s = el('a', null, m.site_web.replace(/^https?:\/\/(www\.)?/i, '').replace(/\/$/, ''));
      s.href = m.site_web; s.target = '_blank'; s.rel = 'noopener noreferrer nofollow';
      contact.appendChild(s);
    }
    bloc.appendChild(contact);
    zone.appendChild(bloc);
    if (m.texte_accueil) racine.querySelector('.p-tete').appendChild(el('p', 'p-accueil', m.texte_accueil));
  }

  // La fiche du bateau (D055) : chaque valeur contrôlée, écrite en texte.
  var TYPES = { cata: 'Catamaran', mono: 'Voilier monocoque', moteur_lent: 'Bateau à moteur (trawler)', moteur_semi: 'Vedette', moteur_rapide: 'Bateau à moteur rapide' };
  function bateau(b) {
    if (!b || typeof b.modele !== 'string') return;
    var f = b.fiche || {}, dl = racine.querySelector('[data-bateau-fiche]'), m = function (x) { return nombre(x, 2) + ' m'; };
    racine.querySelector('[data-bateau-modele]').textContent = b.modele + (b.annee ? ', ' + b.annee : '') + (TYPES[b.type] ? ' · ' + TYPES[b.type] : '');
    [['Longueur', b.longueur_m, m], ['Largeur', f.largeur_m, m], ['Tirant d’eau', b.tirant_m, m], ['Cabines', f.cabines], ['Couchettes', f.couchettes],
      ['Salles d’eau', f.salles_eau], ['Moteurs', f.moteurs], ['Eau douce', f.eau_l, function (x) { return x + ' l'; }],
      ['Gasoil', f.gasoil_l, function (x) { return x + ' l'; }]].forEach(function (c) {
      if (c[1] == null || c[1] === '' || (typeof c[1] !== 'number' && typeof c[1] !== 'string')) return;
      var d = el('div');
      d.appendChild(el('dt', null, c[0]));
      d.appendChild(el('dd', null, c[2] ? c[2](c[1]) : String(c[1])));
      dl.appendChild(d);
    });
    racine.querySelector('[data-bateau]').hidden = false;
  }

  function titreJour(f, x, dernier) {
    var vers = lieu(f.nuit || f.vers).n;
    if (f.type === 'nuit_en_mer') return (f.nuitsEnMer > 1 ? 'Traversée de ' + f.nuitsEnMer + ' nuits vers ' : 'Nuit en mer vers ') + vers;
    if (f.type === 'en_mer') return 'En mer vers ' + vers;
    if (f.type === 'repos') return 'Journée ' + aLieu(vers);
    if (f.type === 'arrivee') return 'Fin de croisière ' + aLieu(vers);
    if (f.type === 'embarquement' || (x === 0 && !f.nm)) return 'Embarquement ' + aLieu(vers);
    if (dernier) return 'Retour ' + aLieu(vers);
    return f.nm ? lieu(f.de).n + ' → ' + vers : vers;
  }

  // La base du loueur (D066) : ponton, contact et consignes lus à jour (itineraire_partage, migration 013, entreprise vérifiée
  // seulement) ; heures du rendez-vous gelées à l'envoi (resultat.embarquement), contrôlées avant usage.
  function baseDe(cle) { return it.marque && Array.isArray(it.bases) ? it.bases.filter(function (b) { return b && b.ext_key === cle; })[0] || null : null; }
  function accueil(e, soir) {
    var h = /^\d\d:\d\d$/.test(e.accueil || '') ? e.accueil : null, prise = typeof e.prise === 'number' && e.prise >= 15 && e.prise <= 480 ? e.prise : null;
    var t = h ? 'Accueil à ' + heure(h) + (prise ? ', puis ' + duree(prise / 60) + ' de prise en main du bateau.' : '.') : prise ? 'Prise en main du bateau : ' + duree(prise / 60) + '.' : '';
    return t && soir ? t + ' Première nuit à bord, au port : on appareille le lendemain matin.' : t;
  }
  function blocBase(titre, cle, b, quand, consignes) {
    var bloc = el('section', 'p-base'), tete = el('h3', 'p-base__titre'), ul = el('ul', 'p-base__faits'), ou = el('span'), contact = el('span');
    var ligne = function (icone, contenu) { var li = el('li'); li.appendChild(ico(icone)); li.appendChild(contenu); ul.appendChild(li); };
    tete.appendChild(ico('map-pin'));
    tete.appendChild(el('span', null, titre + ' ' + it.marque.nom));
    bloc.appendChild(tete);
    if (b.ponton) ou.appendChild(document.createTextNode(b.ponton + ', '));
    ou.appendChild(lienLieu(cle));
    ligne('anchor', ou);
    if (quand) ligne('clock', el('span', null, quand));
    if (b.telephone && /^[0-9 +().-]+$/.test(b.telephone)) { var t = el('a', null, b.telephone); t.href = 'tel:' + b.telephone.replace(/[^0-9+]/g, ''); contact.appendChild(t); }
    if (b.vhf) contact.appendChild(document.createTextNode((contact.firstChild ? ' · ' : '') + 'VHF canal ' + b.vhf));
    if (contact.firstChild) ligne(b.telephone ? 'phone' : 'radio', contact);
    bloc.appendChild(ul);
    if (consignes && b.consignes) bloc.appendChild(el('p', 'p-base__consignes', b.consignes));
    return bloc;
  }

  function jours() {
    var r = it.resultat, ol = racine.querySelector('[data-jours]'), e = r.embarquement || {};
    var depart = baseDe(r.depart), retour = baseDe(r.retour || r.depart);
    r.jours.forEach(function (f, x) {
      var li = el('li', 'p-jour'), tete = el('header', 'p-jour__tete'), dernier = x === r.jours.length - 1;
      tete.appendChild(el('p', 'p-jour__date', 'Jour ' + (x + 1) + (f.date ? ' · ' + capitale(date(f.date)) : '')));
      tete.appendChild(el('h2', 't-h3 p-jour__titre', titreJour(f, x, dernier)));
      li.appendChild(tete);
      if (it.apercu && x > 0) {
        var voir = el('button', 'n-btn n-btn--discret p-jour__voir', 'Voir le détail');
        voir.type = 'button'; voir.setAttribute('data-voir-tout', '');
        voir.insertBefore(ico('lock'), voir.firstChild);
        li.className += ' p-jour--ferme'; li.appendChild(voir); ol.appendChild(li);
        return;
      }
      if (x === 0 && depart) li.appendChild(blocBase('Rendez-vous chez', r.depart, depart, accueil(e, !f.nm), true));
      if (f.nm) {
        var faits = el('ul', 'p-faits');
        [['route', 'Distance', nombre(f.nm, f.nm < 10 ? 1 : 0) + (f.nm < 2 ? ' mille' : ' milles')], ['clock', 'En mer', f.heures ? duree(f.heures) : null],
          ['sailboat', 'Départ', f.depart ? heure(f.depart) : null],
          ['anchor', 'Arrivée', f.arrivee ? heure(f.arrivee) + (f.type !== 'nuit_en_mer' ? '' : f.nuitsEnMer > 1 ? ', après ' + f.nuitsEnMer + ' nuits en mer' : ', le lendemain') : null]].forEach(function (t) {
          if (!t[2]) return;
          var i = el('li'); i.appendChild(ico(t[0])); i.appendChild(el('span', 'p-faits__nom', t[1])); i.appendChild(el('strong', null, t[2]));
          faits.appendChild(i);
        });
        li.appendChild(faits);
      }
      (f.formalites || []).forEach(function (fo) {
        var p = el('p', 'p-formalite');
        p.appendChild(ico('stamp'));
        p.appendChild(el('span', null, (FORMALITES[fo.type] || 'Formalités') + ' ' + aLieu(lieu(fo.lieu).n) + (fo.bureau ? ' (' + fo.bureau + ')' : '')));
        li.appendChild(p);
      });
      if (f.nuit) {
        var n = el('p', 'p-nuit'), l = lieu(f.nuit);
        n.appendChild(ico('moon'));
        n.appendChild(el('span', null, 'Nuit : '));
        n.appendChild(lienLieu(f.nuit));
        if (l.i || l.p) n.appendChild(el('span', 'p-nuit__ile', ' · ' + [l.i, l.i !== l.p ? l.p : null].filter(Boolean).join(', ')));
        li.appendChild(n);
      }
      if (dernier && retour) li.appendChild(blocBase('Retour chez', r.retour || r.depart, retour,
        /^\d\d:\d\d$/.test(e.retour || '') ? 'Bateau rendu avant ' + heure(e.retour) + ', pour l’état des lieux.' : '', false));
      ol.appendChild(li);
    });
  }

  function afficher() {
    var r = it.resultat;
    document.title = it.titre + ' | Portolea';
    marque(it.marque);
    racine.querySelector('[data-titre]').textContent = it.titre;
    var premier = r.jours[0] && r.jours[0].date, fin = r.jours.length && r.jours[r.jours.length - 1].date;
    var quand = premier && fin ? 'du ' + date(premier) + ' au ' + date(fin, true) : r.mois ? 'en ' + MOIS[r.mois - 1] + ', dates à préciser' : '';
    racine.querySelector('[data-resume]').textContent = r.nuits + ' nuit' + (r.nuits > 1 ? 's' : '') + ', ' + nombre(r.nm, 0) + ' milles, '
      + (r.heures ? duree(r.heures) + ' de mer, ' : '') + 'au départ ' + deLieu(lieu(r.depart).n)
      + (r.retour && r.retour !== r.depart ? ', arrivée ' + aLieu(lieu(r.retour).n) : ', retour au départ') + (quand ? ', ' + quand : '') + '.';
    (r.reserves || []).forEach(function (texte) { racine.querySelector('.p-tete').appendChild(el('p', 'p-reserve', texte)); });
    if (it.message) {
      racine.querySelector('[data-message]').hidden = false;
      racine.querySelector('[data-message-texte]').textContent = it.message;
      racine.querySelector('[data-message-auteur]').textContent = '— ' + (it.marque ? it.marque.nom : it.auteur || 'l’auteur de l’itinéraire');
    }
    racine.querySelector('[data-apercu]').hidden = !it.apercu;
    bateau(r.bateau);
    jours();
    etat('itineraire');
  }

  function points() {
    var r = it.resultat, cles = [r.depart];
    r.jours.forEach(function (f) { var c = f.nuit || f.vers; if (c && cles[cles.length - 1] !== c) cles.push(c); });
    return cles.map(lieu).filter(function (l) { return typeof l.la === 'number' && typeof l.lo === 'number'; });
  }
  function gpx() {
    var x = function (t) { return String(t).replace(/[<>&"']/g, function (c) { return { '<': '&lt;', '>': '&gt;', '&': '&amp;', '"': '&quot;', "'": '&apos;' }[c]; }); };
    var texte = '<?xml version="1.0" encoding="UTF-8"?>\n<gpx version="1.1" creator="Portolea" xmlns="http://www.topografix.com/GPX/1/1">\n'
      + '<metadata><name>' + x(it.titre) + '</name><desc>Repères indicatifs, pas des points d’approche.</desc></metadata>\n'
      + points().map(function (l) { return '<wpt lat="' + l.la + '" lon="' + l.lo + '"><name>' + x(l.n) + '</name></wpt>'; }).join('\n') + '\n</gpx>\n';
    var a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([texte], { type: 'application/gpx+xml' }));
    a.download = 'itineraire-portolea.gpx'; a.click();
    setTimeout(function () { URL.revokeObjectURL(a.href); }, 1000);
  }
  function partager() {
    var lien = location.href.split('#')[0];
    if (navigator.share) { navigator.share({ title: it.titre, url: lien }).catch(function () {}); return; }
    (navigator.clipboard ? navigator.clipboard.writeText(lien) : Promise.reject()).then(function () { dire('Lien copié.'); },
      function () { window.prompt('Copiez le lien :', lien); });
  }

  function tracer(bouton) {
    var outils = window.portolea && window.portolea.carte, zone = document.getElementById('p-carte');
    if (!outils || carte) return;
    bouton.disabled = true;
    var police = outils.polices(racine.getAttribute('data-polices'));
    Promise.all([outils.bibliotheques(), outils.fond(racine.getAttribute('data-fond'))]).then(function (r) {
      zone.hidden = false; bouton.hidden = true;
      outils.protocoles(r[1], police);
      var pts = points(), c = getComputedStyle(racine.querySelector('.p-doc'));
      carte = new maplibregl.Map({ container: zone, style: outils.style(racine), locale: outils.TEXTES, attributionControl: { compact: true },
        center: [pts[0].lo, pts[0].la], zoom: 7, minZoom: 4, maxZoom: 13, cooperativeGestures: true, dragRotate: false, touchPitch: false });
      carte.addControl(new maplibregl.NavigationControl({ showCompass: false }));
      carte.on('load', function () {
        var lignes = it.resultat.jours.filter(function (f) { return f.nm; }).map(function (f) {
          var a = lieu(f.de), b = lieu(f.vers);
          return { type: 'Feature', properties: {}, geometry: { type: 'LineString', coordinates: [[a.lo, a.la]].concat(f.trace || [], [[b.lo, b.la]]) } };
        });
        carte.addSource('trace', { type: 'geojson', data: { type: 'FeatureCollection', features: lignes } });
        carte.addLayer({ id: 'trace', type: 'line', source: 'trace', paint: { 'line-color': c.getPropertyValue('--p-principale').trim() || '#0b5cad', 'line-width': 3 },
          layout: { 'line-cap': 'round', 'line-join': 'round' } });
        var bornes = new maplibregl.LngLatBounds();
        pts.forEach(function (l, x) {
          var m = el('span', 'p-repere', String(x + 1));
          m.title = l.n;
          new maplibregl.Marker({ element: m }).setLngLat([l.lo, l.la]).addTo(carte);
          bornes.extend([l.lo, l.la]);
        });
        carte.fitBounds(bornes, { padding: 48, maxZoom: 11, duration: 0 });
      });
    }).catch(function () { bouton.disabled = false; dire('Carte indisponible pour l’instant : le programme reste complet.'); });
  }

  var m = /^\/[a-z]{2}\/i\/([0-9a-f]{36})\/?$/.exec(location.pathname);
  if (!m || !URL_SB) {
    if (!URL_SB) racine.querySelector('[data-introuvable]').textContent = 'Site de test : les itinéraires partagés ne sont pas encore activés.';
    etat('introuvable');
    return;
  }
  // Membre connecté : jeton de sa session (rafraîchi s'il expire) ; sans session valable, l'aperçu.
  function jetonMembre() {
    var s;
    try { s = JSON.parse(localStorage.getItem('portolea.session')); } catch (e) { s = null; }
    if (!s || !s.access_token) return Promise.resolve(null);
    if (s.expires_at - Date.now() / 1000 > 60) return Promise.resolve(s.access_token);
    return fetch(URL_SB + '/auth/v1/token?grant_type=refresh_token', { method: 'POST', headers: { apikey: CLE, 'Content-Type': 'application/json' },
      body: JSON.stringify({ refresh_token: s.refresh_token }) })
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (j) {
        localStorage.setItem('portolea.session', JSON.stringify({ access_token: j.access_token, refresh_token: j.refresh_token,
          expires_at: Math.floor(Date.now() / 1000) + j.expires_in }));
        return j.access_token;
      })
      .catch(function () { return null; });
  }
  function lire(jeton) {
    var h = { apikey: CLE, 'Content-Type': 'application/json' };
    if (jeton) h.Authorization = 'Bearer ' + jeton;
    return fetch(URL_SB + '/rest/v1/rpc/itineraire_partage', { method: 'POST', headers: h, body: JSON.stringify({ p_jeton: m[1] }) })
      .then(function (r) {
        if (r.status === 401 && jeton) return lire(null);   // session refusée : l'aperçu
        if (!r.ok) throw new Error(r.status);
        return r.json();
      });
  }
  var invite = racine.querySelector('.p-invite');
  function inviter() {
    if (invite.showModal) invite.showModal();
    else location.href = invite.querySelector('[data-invite-compte]').href;
  }

  jetonMembre().then(lire)
    .then(function (j) {
      if (!j || !j.resultat || !Array.isArray(j.resultat.jours)) { etat('introuvable'); return; }
      it = j;
      afficher();
    })
    .catch(function () {
      racine.querySelector('[data-introuvable]').textContent = 'L’itinéraire ne peut pas être chargé pour l’instant. Réessayez dans quelques minutes.';
      etat('introuvable');
    });

  racine.addEventListener('click', function (e) {
    if (!it) return;
    if (e.target === invite || e.target.closest('[data-invite-fermer]')) { invite.close(); return; }
    if (e.target.closest('[data-invite-compte]')) {
      try { sessionStorage.setItem('portolea.retour', location.pathname); } catch (x) { /* stockage refusé : retour à l'espace */ }
      return;
    }
    if (it.apercu && e.target.closest('[data-voir-tout], [data-imprimer], [data-gpx], [data-carte]')) { inviter(); return; }
    if (e.target.closest('[data-imprimer]')) window.print();
    else if (e.target.closest('[data-gpx]')) gpx();
    else if (e.target.closest('[data-partager]')) partager();
    else if (e.target.closest('[data-carte]')) tracer(e.target.closest('[data-carte]'));
  });
})();
