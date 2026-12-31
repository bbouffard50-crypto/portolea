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
  var P = window.portolea, T = P.T, sb = P.sb, dire = P.dire;
  var URL_SB = racine.getAttribute('data-supabase-url');
  var FORMALITES = { sortie: T('Clearance de sortie'), entree: T('Clearance d’entrée'), interne: T('Formalités au port') };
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
  function date(iso, annee) { return P.date(iso, { weekday: 'long', day: 'numeric', month: 'long', year: annee ? 'numeric' : undefined, timeZone: 'UTC' }); }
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
  /* « au Marin », « aux Saintes », « d’Admiralty Bay » : la contraction est française ; les autres langues reçoivent « à {lieu} », « de {lieu} » traduits. */
  function aLieu(n) {
    if (P.LANGUE === 'fr' && /^les /i.test(n)) return 'aux ' + n.slice(4);
    if (P.LANGUE === 'fr' && /^le /i.test(n)) return 'au ' + n.slice(3);
    return T('à {lieu}', { lieu: n });
  }
  function deLieu(n) {
    if (P.LANGUE === 'fr') {
      if (/^les /i.test(n)) return 'des ' + n.slice(4);
      if (/^le /i.test(n)) return 'du ' + n.slice(3);
      if (!/^(la |l’|l')/i.test(n) && /^[aeiouéèîh]/i.test(n)) return T('d’{lieu}', { lieu: n });
    }
    return T('de {lieu}', { lieu: n });
  }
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
      if (it.auteur) zone.appendChild(el('span', 'p-marque__ligne', T('Préparé par {auteur}', { auteur: it.auteur })));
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
  var TYPES = { cata: T('Catamaran'), mono: T('Voilier monocoque'), moteur_lent: T('Bateau à moteur (trawler)'), moteur_semi: T('Vedette'), moteur_rapide: T('Bateau à moteur rapide') };
  function bateau(b) {
    if (!b || typeof b.modele !== 'string') return;
    var f = b.fiche || {}, dl = racine.querySelector('[data-bateau-fiche]'), m = function (x) { return nombre(x, 2) + ' m'; };
    racine.querySelector('[data-bateau-modele]').textContent = b.modele + (b.annee ? ', ' + b.annee : '') + (TYPES[b.type] ? ' · ' + TYPES[b.type] : '');
    [[T('Longueur'), b.longueur_m, m], [T('Largeur'), f.largeur_m, m], [T('Tirant d’eau'), b.tirant_m, m], [T('Cabines'), f.cabines], [T('Couchettes'), f.couchettes],
      [T('Salles d’eau'), f.salles_eau], [T('Moteurs'), f.moteurs], [T('Eau douce'), f.eau_l, function (x) { return x + ' l'; }],
      [T('Gasoil'), f.gasoil_l, function (x) { return x + ' l'; }]].forEach(function (c) {
      if (c[1] == null || c[1] === '' || (typeof c[1] !== 'number' && typeof c[1] !== 'string')) return;
      var d = el('div');
      d.appendChild(el('dt', null, c[0]));
      d.appendChild(el('dd', null, c[2] ? c[2](c[1]) : String(c[1])));
      dl.appendChild(d);
    });
    racine.querySelector('[data-bateau]').hidden = false;
  }

  /* « 2 milles » pour 1,96 : l'accord suit le nombre écrit ; le singulier va jusqu'à 2 en français, à 1 seul ailleurs (comme itineraire-page.js). */
  function milles(x) {
    var n = nombre(x, x < 10 ? 1 : 0);
    return (P.LANGUE === 'fr' ? +n.replace(',', '.') < 2 : n === '1') ? T('{n} mille', { n: n }) : T('{n} milles', { n: n });
  }
  /* Le dernier jour, sans nuit : le lien vers la fiche du port d'arrivée, comme sur la page de l'itinéraire (recette du 31/12). */
  function ficheArrivee(cle) {
    var a = lienLieu(cle), p = el('p', 'p-nuit'), n = lieu(cle).n;
    if (!a.href) return null;
    a.textContent = T('La fiche complète {lieu}', { lieu: P.LANGUE === 'fr' ? deLieu(n) : n });
    p.appendChild(ico('anchor')); p.appendChild(a);
    return p;
  }
  function titreJour(f, x, dernier) {
    var vers = lieu(f.nuit || f.vers).n;
    if (f.type === 'nuit_en_mer') return f.nuitsEnMer > 1 ? T('Traversée de {n} nuits vers {lieu}', { n: f.nuitsEnMer, lieu: vers }) : T('Nuit en mer vers {lieu}', { lieu: vers });
    if (f.type === 'en_mer') return T('En mer vers {lieu}', { lieu: vers });
    if (f.type === 'repos') return T('Journée {a_lieu}', { a_lieu: aLieu(vers) });
    if (f.type === 'arrivee') return T('Fin de croisière {a_lieu}', { a_lieu: aLieu(vers) });
    if (f.type === 'embarquement' || (x === 0 && !f.nm)) return T('Embarquement {a_lieu}', { a_lieu: aLieu(vers) });
    if (dernier) return T('Retour {a_lieu}', { a_lieu: aLieu(vers) });
    return f.nm ? lieu(f.de).n + ' → ' + vers : vers;
  }

  // La base du loueur (D066) : ponton, contact et consignes lus à jour (itineraire_partage, migration 013, entreprise vérifiée
  // seulement) ; heures du rendez-vous gelées à l'envoi (resultat.embarquement), contrôlées avant usage.
  function baseDe(cle) { return it.marque && Array.isArray(it.bases) ? it.bases.filter(function (b) { return b && b.ext_key === cle; })[0] || null : null; }
  function accueil(e, soir) {
    var h = /^\d\d:\d\d$/.test(e.accueil || '') ? e.accueil : null, prise = typeof e.prise === 'number' && e.prise >= 15 && e.prise <= 480 ? e.prise : null;
    var t = h ? (prise ? T('Accueil à {heure}, puis {duree} de prise en main du bateau.', { heure: heure(h), duree: duree(prise / 60) }) : T('Accueil à {heure}.', { heure: heure(h) }))
      : prise ? T('Prise en main du bateau : {duree}.', { duree: duree(prise / 60) }) : '';
    return t && soir ? t + ' ' + T('Première nuit à bord, au port : on appareille le lendemain matin.') : t;
  }
  function blocBase(titre, cle, b, quand, consignes) {
    var bloc = el('section', 'p-base'), tete = el('h3', 'p-base__titre'), ul = el('ul', 'p-base__faits'), ou = el('span'), contact = el('span');
    var ligne = function (icone, contenu) { var li = el('li'); li.appendChild(ico(icone)); li.appendChild(contenu); ul.appendChild(li); };
    tete.appendChild(ico('map-pin'));
    // titre : 'Rendez-vous chez' ou 'Retour chez' (code de l'appelant), traduit ici avec le nom du loueur
    tete.appendChild(el('span', null, titre === 'Retour chez' ? T('Retour chez {nom}', { nom: it.marque.nom }) : T('Rendez-vous chez {nom}', { nom: it.marque.nom })));
    bloc.appendChild(tete);
    if (b.ponton) ou.appendChild(document.createTextNode(b.ponton + ', '));
    ou.appendChild(lienLieu(cle));
    ligne('anchor', ou);
    if (quand) ligne('clock', el('span', null, quand));
    if (b.telephone && /^[0-9 +().-]+$/.test(b.telephone)) { var t = el('a', null, b.telephone); t.href = 'tel:' + b.telephone.replace(/[^0-9+]/g, ''); contact.appendChild(t); }
    if (b.vhf) contact.appendChild(document.createTextNode((contact.firstChild ? ' · ' : '') + T('VHF canal {canal}', { canal: b.vhf })));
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
      tete.appendChild(el('p', 'p-jour__date', f.date ? T('Jour {n} · {date}', { n: x + 1, date: capitale(date(f.date)) }) : T('Jour {n}', { n: x + 1 })));
      tete.appendChild(el('h2', 't-h3 p-jour__titre', titreJour(f, x, dernier)));
      li.appendChild(tete);
      if (it.apercu && x > 0) {
        var voir = el('button', 'n-btn n-btn--discret p-jour__voir', T('Voir le détail'));
        voir.type = 'button'; voir.setAttribute('data-voir-tout', '');
        voir.insertBefore(ico('lock'), voir.firstChild);
        li.className += ' p-jour--ferme'; li.appendChild(voir); ol.appendChild(li);
        return;
      }
      if (x === 0 && depart) li.appendChild(blocBase('Rendez-vous chez', r.depart, depart, accueil(e, !f.nm), true));
      if (f.nm) {
        var faits = el('ul', 'p-faits');
        [['route', T('Distance'), milles(f.nm)], ['clock', T('En mer'), f.heures ? duree(f.heures) : null],
          ['sailboat', T('Départ'), f.depart ? heure(f.depart) : null],
          ['anchor', T('Arrivée'), f.arrivee ? (f.type !== 'nuit_en_mer' ? heure(f.arrivee) : f.nuitsEnMer > 1 ? T('{heure}, après {n} nuits en mer', { heure: heure(f.arrivee), n: f.nuitsEnMer })
            : T('{heure}, le lendemain', { heure: heure(f.arrivee) })) : null]].forEach(function (t) {
          if (!t[2]) return;
          var i = el('li'); i.appendChild(ico(t[0])); i.appendChild(el('span', 'p-faits__nom', t[1])); i.appendChild(el('strong', null, t[2]));
          faits.appendChild(i);
        });
        li.appendChild(faits);
      }
      (f.formalites || []).forEach(function (fo) {
        var p = el('p', 'p-formalite');
        p.appendChild(ico('stamp'));
        p.appendChild(el('span', null, (FORMALITES[fo.type] || T('Formalités')) + ' ' + aLieu(lieu(fo.lieu).n) + (fo.bureau ? ' (' + fo.bureau + ')' : '')));
        li.appendChild(p);
      });
      if (f.nuit) {
        var n = el('p', 'p-nuit'), l = lieu(f.nuit);
        n.appendChild(ico('moon'));
        n.appendChild(el('span', null, T('Nuit : ')));
        n.appendChild(lienLieu(f.nuit));
        if (l.i || l.p) n.appendChild(el('span', 'p-nuit__ile', ' · ' + [l.i, l.i !== l.p ? l.p : null].filter(Boolean).join(', ')));
        li.appendChild(n);
      } else if (dernier && f.vers) {
        var fin = ficheArrivee(f.vers);
        if (fin) li.appendChild(fin);
      }
      if (dernier && retour) li.appendChild(blocBase('Retour chez', r.retour || r.depart, retour,
        /^\d\d:\d\d$/.test(e.retour || '') ? T('Bateau rendu avant {heure}, pour l’état des lieux.', { heure: heure(e.retour) }) : '', false));
      ol.appendChild(li);
    });
  }

  function afficher() {
    var r = it.resultat;
    document.title = it.titre + ' | Portolea';
    marque(it.marque);
    racine.querySelector('[data-titre]').textContent = it.titre;
    var premier = r.jours[0] && r.jours[0].date, fin = r.jours.length && r.jours[r.jours.length - 1].date;
    var quand = premier && fin ? T('du {debut} au {fin}', { debut: date(premier), fin: date(fin, true) })
      : r.mois ? T('en {mois}, dates à préciser', { mois: P.date('2026-' + ('0' + r.mois).slice(-2) + '-01', { month: 'long' }) }) : '';
    var resume = [r.nuits > 1 ? T('{n} nuits', { n: r.nuits }) : T('{n} nuit', { n: r.nuits }), T('{n} milles', { n: nombre(r.nm, 0) })];
    if (r.heures) resume.push(T('{duree} de mer', { duree: duree(r.heures) }));
    resume.push(T('au départ {de_lieu}', { de_lieu: deLieu(lieu(r.depart).n) }));
    resume.push(r.retour && r.retour !== r.depart ? T('arrivée {a_lieu}', { a_lieu: aLieu(lieu(r.retour).n) }) : T('retour au départ'));
    if (quand) resume.push(quand);
    racine.querySelector('[data-resume]').textContent = resume.join(', ') + '.';
    (r.reserves || []).forEach(function (texte) { racine.querySelector('.p-tete').appendChild(el('p', 'p-reserve', texte)); });
    if (it.message) {
      racine.querySelector('[data-message]').hidden = false;
      racine.querySelector('[data-message-texte]').textContent = it.message;
      racine.querySelector('[data-message-auteur]').textContent = '— ' + (it.marque ? it.marque.nom : it.auteur || T('l’auteur de l’itinéraire'));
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
      + '<metadata><name>' + x(it.titre) + '</name><desc>' + x(T('Repères indicatifs, pas des points d’approche.')) + '</desc></metadata>\n'
      + points().map(function (l) { return '<wpt lat="' + l.la + '" lon="' + l.lo + '"><name>' + x(l.n) + '</name></wpt>'; }).join('\n') + '\n</gpx>\n';
    var a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([texte], { type: 'application/gpx+xml' }));
    a.download = 'itineraire-portolea.gpx'; a.click();
    setTimeout(function () { URL.revokeObjectURL(a.href); }, 1000);
  }
  function partager() {
    var lien = location.href.split('#')[0];
    if (navigator.share && matchMedia('(pointer: coarse)').matches) { navigator.share({ title: it.titre, url: lien }).catch(function () {}); return; }
    (navigator.clipboard ? navigator.clipboard.writeText(lien) : Promise.reject()).then(function () { dire(T('Lien copié.')); },
      function () { window.prompt(T('Copiez le lien :'), lien); });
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
    }).catch(function () { bouton.disabled = false; dire(T('Carte indisponible pour l’instant : le programme reste complet.')); });
  }

  var m = /^\/[a-z]{2}\/i\/([0-9a-f]{36})\/?$/.exec(location.pathname);
  if (!m || !URL_SB) {
    if (!URL_SB) racine.querySelector('[data-introuvable]').textContent = T('Site de test : les itinéraires partagés ne sont pas encore activés.');
    etat('introuvable');
    return;
  }
  // Membre connecté : jeton de sa session (rafraîchi s'il expire) ; sans session valable, l'aperçu.
  function jetonMembre() {
    return sb.rafraichir().then(function (s) { return s.access_token; }, function () { return null; });
  }
  function lire(jeton) {
    return sb.api('/rest/v1/rpc/itineraire_partage', { method: 'POST', corps: { p_jeton: m[1] }, anonyme: !jeton })
      .catch(function (e) {
        if (e.statut === 401 && jeton) return lire(null);   // session refusée : l'aperçu
        throw e;
      });
  }
  var invite = racine.querySelector('.p-invite');
  var fenetre = P.modale(invite, { fermeture: '[data-invite-fermer]' });
  function inviter() {
    if (invite.showModal) fenetre.ouvrir();
    else location.href = invite.querySelector('[data-invite-compte]').href;
  }

  jetonMembre().then(lire)
    .then(function (j) {
      if (!j || !j.resultat || !Array.isArray(j.resultat.jours)) { etat('introuvable'); return; }
      it = j;
      afficher();
    })
    .catch(function () {
      racine.querySelector('[data-introuvable]').textContent = T('L’itinéraire ne peut pas être chargé pour l’instant. Réessayez dans quelques minutes.');
      etat('introuvable');
    });

  racine.addEventListener('click', function (e) {
    if (!it) return;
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
