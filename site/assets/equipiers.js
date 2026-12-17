/* Portolea — bourse aux équipiers (D120 lot 2). HTML : site/page_equipiers.py ; base : migration 029 (table annonces, vue
   annonces_publiques). Après site.js, carte.js (et avis.js sur la page de publication : boutons de connexion). Trois vues :
   « liste » (recherche par départ, arrivée et dates ; liste et carte), « annonce » (une annonce, par l'adresse
   /{lg}/equipiers/annonce/{id}-{trajet}/), « publier » (formulaire, pré-rempli par Mes bateaux ou un itinéraire). Les lieux
   viennent de l'index de recherche de la page (sa langue) : nom, île ou pays, position, clé de fiche. */
(function () {
  'use strict';
  var racine = document.querySelector('.q-bourse');
  if (!racine || !window.portolea) return;
  var P = window.portolea, T = P.T, esc = P.esc, sb = P.sb;
  var dire = P.dire || function (t) { window.alert(t); };
  var LG = P.LANGUE, BASE = P.chemin('equipiers');
  var vue = racine.getAttribute('data-vue'), URL_SB = racine.getAttribute('data-supabase-url');
  var COLONNES = 'id,membre_id,sens,depart_cle,depart_nom,depart_lat,depart_lon,depart_pays,arrivee_cle,arrivee_nom,arrivee_lat,arrivee_lon,'
    + 'arrivee_pays,escales,date_debut,date_fin,dates_souples,places,experience,caisse,langues,texte,langue,statut,cree_le,modifie_le,'
    + 'depuis_itineraire,auteur,auteur_depuis,bateau,regate,postes,jauge_kg,zone_depart,zone_arrivee,periode,pro,essai';
  // 035 : les annonces d'essai (essai) ne paraissent que sur les sites de test ; la production lit la vue qui les écarte.
  var HOTE = typeof location === 'undefined' ? 'portolea.com' : location.hostname;   // banc d'essai Node : pas de location
  var VUE = /(^|\.)portolea\.com$/.test(HOTE) && !/^dev\./.test(HOTE) ? 'annonces_publiques' : 'annonces_essais';
  var SENS = { equipiers: T('Cherche des équipiers'), embarquement: T('Cherche un bateau'), pro: T('Marin pro, cherche un embarquement payé') };
  function sensDe(a) { return a.pro ? SENS.pro : SENS[a.sens]; }
  var EXPERIENCE = { aucune: T('Aucune expérience demandée'), navigue: T('A déjà navigué'), quarts: T('Sait tenir un quart de nuit'), confirme: T('Équipier confirmé') };
  var EXPERIENCE_EQUIPIER = { aucune: T('Débutant'), navigue: T('A déjà navigué'), quarts: T('Sait tenir un quart de nuit'), confirme: T('Équipier confirmé') };
  var LANGUES = { fr: T('Français'), en: T('Anglais'), es: T('Espagnol'), de: T('Allemand'), it: T('Italien'), pl: T('Polonais'), nl: T('Néerlandais'), pt: T('Portugais') };
  var POSTES_REGATE = { barreur: T('Barreur'), tacticien: T('Tacticien'), navigateur: T('Navigateur'), regleur: T('Régleur'), piano: T('Piano'),
    embraqueur: T('Embraqueur'), numero_un: T('Numéro un (avant)'), mat: T('Mât'), equipier: T('Équipier polyvalent') };
  function lienRegate(id) { return P.chemin('regates') + String(id).split('/')[1] + '/'; }
  function postesTexte(a) {
    return (a.postes || []).map(function (p) { return POSTES_REGATE[p] || p; }).join(', ')
      + (a.jauge_kg ? ((a.postes || []).length ? ' · ' : '') + T('jauge : {n} kg d’équipage', { n: a.jauge_kg }) : '');
  }
  var TYPES = { cata: T('Catamaran'), mono: T('Voilier monocoque'), trimaran: T('Trimaran'), moteur_lent: T('Moteur, trawler'), moteur_semi: T('Moteur, vedette'), moteur_rapide: T('Moteur rapide') };
  var SECURITE = { balise: T('Balise de détresse'), ais: T('AIS'), vhf_asn: T('VHF avec ASN'), lignes_vie: T('Harnais et lignes de vie') };
  var CONFORT = { dessalinisateur: T('Dessalinisateur'), annexe: T('Annexe'), solaire: T('Panneaux solaires'), eolienne: T('Éolienne'), groupe: T('Groupe électrogène'), internet: T('Internet en mer') };
  var REFUS = {
    annonce_refusee_age: T('Votre texte pose un critère d’âge : Portolea refuse les annonces qui choisissent par l’âge. Retirez-le, vous choisirez ensuite qui vous rencontrez.'),
    annonce_refusee_genre: T('Votre texte pose un critère de genre (« une équipière », « women only »…) : Portolea le refuse. Retirez-le, vous choisirez ensuite qui vous rencontrez.'),
    annonce_refusee_acompte: T('Votre texte demande un acompte ou un paiement d’avance : la caisse de bord se règle à bord, à la fin du voyage. Retirez cette demande.'),
    annonce_refusee_numero: T('Votre texte contient un numéro, un e-mail ou un lien : les membres s’écrivent par Portolea. Retirez-le.'),
    lieu_inconnu: T('Départ, arrivée ou escale : choisissez un port ou un mouillage dans la liste.'),
    annonce_passee: T('La date de départ est passée.'),
    quota_annonces: T('Vous avez déjà dix annonces ouvertes : marquez-en une pourvue ou retirez-la.'),
    quota_annonces_jour: T('Cinq annonces publiées en un jour : revenez demain.'),
    bateau_inconnu: T('Ce bateau n’est pas dans Mes bateaux.'),
    reserve_aux_moderateurs: T('Cette annonce a été suspendue par un modérateur : écrivez-nous pour la rouvrir.')
  };
  var NOM_PAYS = (function () {
    try { var d = new Intl.DisplayNames([LG], { type: 'region' }); return function (c) { try { return d.of(c); } catch (e) { return c; } }; }
    catch (e) { return function (c) { return c; }; }
  })();

  /* ---- outils ---- */
  function sel(s) { return racine.querySelector(s); }
  function montrer(etat) { racine.querySelectorAll('[data-etat]').forEach(function (el) { el.hidden = el.getAttribute('data-etat') !== etat; }); }
  function aujourdhui() { var d = new Date(); return new Date(d.getTime() - d.getTimezoneOffset() * 6e4).toISOString().slice(0, 10); }
  function jours(a, b) { return Math.round((Date.parse(b) - Date.parse(a)) / 864e5); }
  function slug(s) {
    return String(s || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 60) || 'trajet';
  }
  function nomDepart(a) { return a.depart_nom || (a.zone_depart && a.zone_depart.n) || ''; }
  function nomArrivee(a) { return a.arrivee_nom || (a.zone_arrivee && a.zone_arrivee.n) || ''; }
  function lien(a) { return BASE + 'annonce/' + a.id + '-' + slug(nomDepart(a)) + (nomArrivee(a) ? '--' + slug(nomArrivee(a)) : '') + '/'; }
  // Une annonce partie d'une zone (035) : le nom de la zone dans la langue de la page et son centre, comme un port.
  function normaliser(I, a) {
    [['depart', a.zone_depart], ['arrivee', a.zone_arrivee]].forEach(function (c) {
      var z = c[1], x = z && I && I.parZone[z.k], cle = c[0];
      if (a[cle + '_cle'] && I && I.parCle[a[cle + '_cle']]) {
        var l = I.parCle[a[cle + '_cle']];
        if (!a[cle + '_nom']) a[cle + '_nom'] = l.n;
        if (a[cle + '_lat'] === undefined || a[cle + '_lat'] === null) { a[cle + '_lat'] = l.la; a[cle + '_lon'] = l.lo; }
      }
      if (!z) return;
      a[cle + '_nom'] = x ? x.n : z.n; a[cle + '_lat'] = z.la; a[cle + '_lon'] = z.lo; a[cle + '_zone'] = x ? x.u : null;
    });
    return a;
  }
  function milles(la1, lo1, la2, lo2) {
    var r = Math.PI / 180, x = (lo2 - lo1) * r * Math.cos((la1 + la2) / 2 * r), y = (la2 - la1) * r;
    return Math.sqrt(x * x + y * y) * 3440.065;
  }
  function periode(a) {
    if (a.periode === 'mois') return T('En {mois}', { mois: P.mois(a.date_fin) });
    if (a.periode === 'saison') return T('De {debut} à {fin}', { debut: P.mois(a.date_debut), fin: P.mois(a.date_fin) });
    var memeAnnee = a.date_debut.slice(0, 4) === a.date_fin.slice(0, 4);
    var debut = P.date(a.date_debut, memeAnnee ? { day: 'numeric', month: 'long' } : { day: 'numeric', month: 'long', year: 'numeric' });
    if (a.date_debut === a.date_fin) return T('Le {date}', { date: P.date(a.date_debut) });
    return T('Du {debut} au {fin}', { debut: debut, fin: P.date(a.date_fin) });
  }
  function montant(m, devise) {
    try { return new Intl.NumberFormat(LG, { style: 'currency', currency: devise || 'EUR', maximumFractionDigits: m % 1 ? 2 : 0 }).format(m); }
    catch (e) { return m + ' ' + (devise || ''); }
  }
  function totalCaisse(c) { return ((c && c.postes) || []).reduce(function (s, p) { return s + (+p.m || 0); }, 0); }
  function titre(a) {
    var d = nomDepart(a), r = nomArrivee(a);
    if (!r) return T('Au départ de {depart}', { depart: d });
    return a.depart_cle && a.depart_cle === a.arrivee_cle ? T('{depart}, en boucle', { depart: d }) : d + ' → ' + r;
  }

  /* L'index de recherche de la page : {parCle, parLibelle, lieux (ports et mouillages à clé), tous (avec les îles)}. */
  var indexPromesse = null;
  function index() {
    if (!indexPromesse) indexPromesse = fetch(racine.getAttribute('data-index')).then(function (r) { return r.ok ? r.json() : []; }, function () { return []; })
      .then(function (liste) {
        var I = { parCle: {}, parLibelle: {}, parZone: {}, lieux: [], tous: [] };
        (liste.lieux || liste || []).forEach(function (x) {
          var pos = x.la !== undefined ? [x.la, x.lo] : (x.ce || null);
          if (!pos || !x.f) return;
          var ou = String(x.s || '').split(' · ').pop().split(', ').filter(function (v, i, t) { return t.indexOf(v) === i; }).join(', ');
          var e = { k: x.k || null, z: x.t === 'zone' ? x.z || null : null, n: x.n, u: x.u, t: x.t, la: pos[0], lo: pos[1], libelle: x.t === 'zone' ? x.n + ' (' + x.s + ')' : x.n + ' (' + ou + ')' };
          if (e.z) I.parZone[e.z] = e;
          if (x.t === 'zone' || x.t === 'port' || x.t === 'mouillage') { I.tous.push(e); I.parLibelle[e.libelle.toLowerCase()] = e; }
          if (e.k && (x.t === 'port' || x.t === 'mouillage')) { I.lieux.push(e); I.parCle[e.k] = e; }
        });
        return I;
      });
    return indexPromesse;
  }
  function remplirListe(liste, id) {
    var dl = document.getElementById(id || 'q-lieux');
    if (!dl) return;
    dl.innerHTML = '';
    liste.forEach(function (x) { var o = document.createElement('option'); o.value = x.libelle; dl.appendChild(o); });
  }
  function ficheDe(I, cle) { var x = I.parCle[cle]; return x ? x.u : null; }

  /* ---- lire un post collé (Facebook, forum) : D120 lot 4, lecture seule, rien n'est envoyé ----
     lirePost(texte, lieux [{k, n, libelle}], 'AAAA-MM-JJ') → {sens, depart, arrivee (lieux), debut, fin, places, texte, retires}.
     Le texte rendu est sans numéro, e-mail ni lien (règle de 029) ; retires dit combien ont été ôtés. */
  var MOIS = { jan: 1, janv: 1, janvier: 1, january: 1, enero: 1, januar: 1, feb: 2, fev: 2, fevr: 2, fevrier: 2, february: 2, febrero: 2, februar: 2,
    mar: 3, mars: 3, march: 3, marzo: 3, marz: 3, apr: 4, avr: 4, avril: 4, april: 4, abril: 4, mai: 5, may: 5, mayo: 5, juin: 6, june: 6, jun: 6, junio: 6, juni: 6,
    juil: 7, juillet: 7, july: 7, jul: 7, julio: 7, juli: 7, aout: 8, august: 8, aug: 8, agosto: 8, sep: 9, sept: 9, septembre: 9, september: 9, septiembre: 9,
    oct: 10, octobre: 10, october: 10, octubre: 10, oktober: 10, nov: 11, novembre: 11, november: 11, noviembre: 11, dec: 12, decembre: 12, december: 12, diciembre: 12, dezember: 12 };
  function sansAccents(t) { return String(t || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase(); }
  function lirePost(texte, lieux, jour) {
    var brut = String(texte || ''), t = sansAccents(brut), r = { retires: 0 };
    if (/(cherch\w* (un |une |a |mon )?(bateau|embarqu|voilier|place)|looking for a (boat|berth|ride|crew position)|suche (ein )?(boot|mitsegel)|busco (barco|embarque))/.test(t)) r.sens = 'embarquement';
    else if (/(cherch\w* (des |un |une |deux |trois |\d+ )?(co)?equipi|looking for crew|seeking crew|crew wanted|places? (libres?|dispo)|berths? available|suche (crew|mitsegler)|busco tripula)/.test(t)) r.sens = 'equipiers';
    var p = /(\d{1,2})\s*(places?|equipier\w*|crew|personnes?|berths?|pers\b)/.exec(t);
    if (p && +p[1] >= 1 && +p[1] <= 20) r.places = +p[1];
    // Dates : 15/01(/2027), 15 janvier (2027), January 15(, 2027) ; l'année manquante est la prochaine.
    var mois = '(' + Object.keys(MOIS).sort(function (a, b) { return b.length - a.length; }).join('|') + ')';
    var annee0 = +jour.slice(0, 4), dates = [], m, re = new RegExp('(\\b\\d{1,2})[/.](\\d{1,2})(?:[/.](\\d{2,4}))?\\b|\\b(\\d{1,2})(?:er)?\\s+' + mois
      + '\\b\\.?(?:\\s+(\\d{4}))?|\\b' + mois + '\\b\\.?\\s+(\\d{1,2})(?:st|nd|rd|th)?\\b(?:,?\\s+(\\d{4}))?', 'g');
    function date(j, mo, a) {
      if (!(mo >= 1 && mo <= 12 && j >= 1 && j <= 31)) return null;
      var an = a ? (a < 100 ? 2000 + a : a) : annee0, iso = function (y) { return y + '-' + String(mo).padStart(2, '0') + '-' + String(j).padStart(2, '0'); };
      if (!a && iso(an) < jour) an++;
      return iso(an);
    }
    while ((m = re.exec(t)) && dates.length < 2) {
      var d = m[1] ? date(+m[1], +m[2], m[3] && +m[3]) : m[4] ? (MOIS[m[5]] ? date(+m[4], MOIS[m[5]], m[6] && +m[6]) : null)
        : (MOIS[m[7]] ? date(+m[8], MOIS[m[7]], m[9] && +m[9]) : null);
      if (d) dates.push(d);
    }
    if (dates[0]) { r.debut = dates[0]; r.fin = dates[1] && dates[1] >= dates[0] ? dates[1] : dates[0]; }
    // Lieux : les noms de fiches présents dans le texte, dans l'ordre du texte ; le plus long l'emporte à la même place.
    var vus = [];
    (lieux || []).forEach(function (x) {
      var n = sansAccents(x.n);
      if (n.length < 4) return;
      var i = (' ' + t.replace(/[^a-z0-9]+/g, ' ') + ' ').indexOf(' ' + n.replace(/[^a-z0-9]+/g, ' ').trim() + ' ');
      if (i >= 0) vus.push({ i: i, l: n.length, x: x });
    });
    vus.sort(function (a, b) { return a.i - b.i || b.l - a.l; });
    vus = vus.filter(function (v, i) { return !i || v.i >= vus[i - 1].i + vus[i - 1].l || v.x === vus[i - 1].x ? true : false; })
      .filter(function (v, i, tout) { return tout.findIndex(function (w) { return w.x.k === v.x.k; }) === i; });
    if (vus[0]) r.depart = vus[0].x;
    if (vus.length > 1) r.arrivee = vus[vus.length - 1].x;
    r.texte = brut.replace(/https?:\/\/\S+|www\.\S+|[^\s@]+@[^\s@]+\.[^\s@]+|\+?\d[\d .\-()]{7,}\d/g, function () { r.retires++; return ''; })
      .replace(/[ \t]{2,}/g, ' ').trim().slice(0, 2000);
    return r;
  }

  /* ---- partager dans les groupes du bassin (D120 lot 5) : le membre copie le texte et colle lui-même ---- */
  function bassinDe(la, lo) {
    if (la >= 5 && la <= 28 && lo >= -90 && lo <= -58) return 'antilles';
    if (la >= 30 && la <= 46 && lo >= -6 && lo <= 37) return 'mediterranee';
    if (lo < -100 || lo > 140) return 'pacifique';
    if (lo >= 30 && lo <= 100 && la < 25) return 'ocean indien';
    return 'atlantique';
  }
  function texteAnnonce(a) {
    return '⛵ ' + titre(a) + '\n' + periode(a) + (a.dates_souples ? ' (' + T('dates souples') + ')' : '') + '\n'
      + (a.sens === 'equipiers' ? (a.places > 1 ? T('Bateau cherche {n} équipiers', { n: a.places }) : T('Bateau cherche 1 équipier')) : sensDe(a))
      + '\n' + T('Détails et contact : {lien}', { lien: location.origin + lien(a) });
  }
  function partager(a) {
    var bloc = sel('[data-partage]');
    if (!bloc) return;
    sel('[data-partage-texte]').value = texteAnnonce(a);
    var bassins = [bassinDe(a.depart_lat, a.depart_lon), bassinDe(a.arrivee_lat, a.arrivee_lon)];
    if (bassins[0] !== bassins[1] || milles(a.depart_lat, a.depart_lon, a.arrivee_lat, a.arrivee_lon) > 1000) bassins.push('atlantique');
    fetch('/assets/canaux-bourse.json').then(function (r) { return r.json(); }).then(function (canaux) {
      var rang = function (c) { return (bassins.indexOf(sansAccents(c.b)) >= 0 ? 0 : 10) + (c.l === LG ? 0 : c.l === 'en' ? 1 : 3) + (c.p ? 1 : 0); };
      var choisis = canaux.filter(function (c) { return (bassins.indexOf(sansAccents(c.b)) >= 0 || c.b === 'International') && /^facebook|^telegram/.test(c.c); })
        .sort(function (x, y) { return rang(x) - rang(y); }).slice(0, 8);
      var ul = sel('[data-partage-groupes]');
      ul.innerHTML = '';
      choisis.forEach(function (c) {
        var li = P.creer('li', 'q-groupe');
        li.innerHTML = '<span><strong>' + esc(c.n) + '</strong> <span class="t-petit">' + esc([c.z, c.l.toUpperCase(), c.p ? T('groupe privé : adhésion d’abord') : ''].filter(Boolean).join(' · ')) + '</span></span>';
        var b = P.creer('button', 'n-btn n-btn--secondaire', T('Copier le texte et ouvrir'));
        b.type = 'button';
        b.addEventListener('click', function () {
          var t = sel('[data-partage-texte]').value;
          (navigator.clipboard ? navigator.clipboard.writeText(t) : Promise.reject()).then(function () { dire(T('Texte copié : collez-le dans le groupe.')); },
            function () { sel('[data-partage-texte]').select(); });
          window.open(c.u, '_blank', 'noopener');
          P.suivre('annonce_partagee', { canal: c.c });
        });
        li.appendChild(b);
        ul.appendChild(li);
      });
      bloc.hidden = !choisis.length;
    }, function () {});
  }

  /* ---- carte ---- */
  function carteTrajets(conteneur, annonces, ouvrir) {
    var outils = P.carte;
    if (!outils || !conteneur || !window.fetch) return Promise.resolve(null);
    var police = outils.polices(racine.getAttribute('data-polices'));
    return Promise.all([outils.bibliotheques(), outils.fond(racine.getAttribute('data-fond'))]).then(function (r) {
      outils.protocoles(r[1], police);
      var c = getComputedStyle(racine), principale = c.getPropertyValue('--p-principale').trim() || '#0b5cad';
      var carte = new maplibregl.Map({ container: conteneur, style: outils.style(racine), locale: outils.TEXTES, attributionControl: { compact: true },
        center: [-61.5, 14.5], zoom: 5, minZoom: 1.5, maxZoom: 12, cooperativeGestures: true, dragRotate: false, touchPitch: false });
      carte.addControl(new maplibregl.NavigationControl({ showCompass: false }));
      carte.on('load', function () {
        var lignes = [], points = [], bornes = new maplibregl.LngLatBounds();
        annonces.forEach(function (a) {
          if (a.depart_lat === null || a.depart_lat === undefined) return;
          var arrivee = a.arrivee_lat !== null && a.arrivee_lat !== undefined;
          var pts = [[a.depart_lon, a.depart_lat]].concat((a.trace || []), arrivee ? [[a.arrivee_lon, a.arrivee_lat]] : []);
          if (pts.length > 1) lignes.push({ type: 'Feature', properties: { id: a.id, sens: a.sens }, geometry: { type: 'LineString', coordinates: pts } });
          points.push({ type: 'Feature', properties: { id: a.id, role: 'depart' }, geometry: { type: 'Point', coordinates: pts[0] } });
          if (arrivee) points.push({ type: 'Feature', properties: { id: a.id, role: 'arrivee' }, geometry: { type: 'Point', coordinates: pts[pts.length - 1] } });
          pts.forEach(function (p) { bornes.extend(p); });
        });
        carte.addSource('trajets', { type: 'geojson', data: { type: 'FeatureCollection', features: lignes } });
        carte.addSource('ports', { type: 'geojson', data: { type: 'FeatureCollection', features: points } });
        carte.addLayer({ id: 'trajets', type: 'line', source: 'trajets', filter: ['==', ['get', 'sens'], 'equipiers'],
          layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': principale, 'line-width': 2.5 } });
        carte.addLayer({ id: 'souhaits', type: 'line', source: 'trajets', filter: ['==', ['get', 'sens'], 'embarquement'],   // un équipier : tirets
          layout: { 'line-join': 'round' }, paint: { 'line-color': principale, 'line-width': 2.5, 'line-dasharray': [2, 2] } });
        carte.addLayer({ id: 'ports', type: 'circle', source: 'ports', paint: { 'circle-radius': 5, 'circle-stroke-width': 2, 'circle-stroke-color': principale,
          'circle-color': ['case', ['==', ['get', 'role'], 'depart'], '#ffffff', principale] } });
        if (!bornes.isEmpty()) carte.fitBounds(bornes, { padding: 40, maxZoom: 9, duration: 0 });
        if (ouvrir) {
          ['trajets', 'souhaits', 'ports'].forEach(function (couche) {
            carte.on('click', couche, function (e) { ouvrir(e.features[0].properties.id); });
            carte.on('mouseenter', couche, function () { carte.getCanvas().style.cursor = 'pointer'; });
            carte.on('mouseleave', couche, function () { carte.getCanvas().style.cursor = ''; });
          });
        }
      });
      return carte;
    }).catch(function () { conteneur.hidden = true; return null; });
  }

  /* ================= vue « liste » ================= */
  function vueListe() {
    var form = sel('[data-recherche]'), toutes = [], carte = null;
    var params = new URLSearchParams(location.search);
    ['depart', 'arrivee', 'du', 'au'].forEach(function (n) { if (params.get(n)) form.elements[n].value = params.get(n); });
    if (params.get('sens')) { var r = form.querySelector('input[name="sens"][value="' + params.get('sens').replace(/[^a-z]/g, '') + '"]'); if (r) r.checked = true; }

    function point(I, saisie) {
      saisie = String(saisie || '').trim().toLowerCase();
      if (!saisie) return null;
      var x = I.parLibelle[saisie] || I.tous.filter(function (y) { return y.n.toLowerCase() === saisie; })[0]
        || I.tous.filter(function (y) { return y.n.toLowerCase().indexOf(saisie) === 0; })[0];
      return x ? { la: x.la, lo: x.lo, rayon: x.t === 'zone' ? 60 : 25, nom: x.n } : { inconnu: true };
    }
    function filtrer(I) {
      var f = form.elements, d = point(I, f.depart.value), a = point(I, f.arrivee.value), du = f.du.value, au = f.au.value;
      var sens = (form.querySelector('input[name="sens"]:checked') || {}).value || '';
      var pres = function (p, la, lo, large) { return !p || (!p.inconnu && (la === null || la === undefined ? large === 'partout' : milles(p.la, p.lo, la, lo) <= p.rayon + (large ? 60 : 0))); };
      return toutes.filter(function (x) {
        var marge = x.dates_souples ? 7 : 0;
        return (!sens || x.sens === sens) && pres(d, x.depart_lat, x.depart_lon, !!x.zone_depart)
          && pres(a, x.arrivee_lat, x.arrivee_lon, x.arrivee_lat === null || x.arrivee_lat === undefined ? 'partout' : !!x.zone_arrivee)
          && (!du || jours(du, x.date_fin) >= -marge) && (!au || jours(x.date_debut, au) >= -marge);
      });
    }
    function carteAnnonce(x) {
      var li = P.creer('li', 'q-annonce-ligne');
      var c = x.caisse && x.caisse.postes ? totalCaisse(x.caisse) : null;
      var resume = [x.sens === 'equipiers' ? T('{n} places libres', { n: x.places }).replace(/^1 places libres$/, T('1 place libre'))
        : (x.places > 1 ? T('{n} personnes', { n: x.places }) : T('1 personne')),
        (x.sens === 'equipiers' ? EXPERIENCE : EXPERIENCE_EQUIPIER)[x.experience]];
      if (x.bateau && x.bateau.type) resume.unshift(TYPES[x.bateau.type] + (x.bateau.longueur_m ? ' ' + String(x.bateau.longueur_m).replace('.', ',') + ' m' : ''));
      li.innerHTML = '<p class="q-annonce-ligne__tete"><span class="n-badge q-sens q-sens--' + esc(x.sens) + '">' + esc(sensDe(x)) + '</span>'
        + (x.essai ? '<span class="n-badge n-badge--attention">' + esc(T('Annonce d’essai')) + '</span>' : '')
        + '<span class="t-petit">' + esc(periode(x)) + (x.dates_souples ? ' · ' + esc(T('dates souples')) : '') + '</span></p>'
        + '<h2 class="t-h3"><a href="' + esc(lien(x)) + '">' + esc(titre(x)) + '</a></h2>'
        + '<p class="t-petit">' + esc(resume.join(' · ')) + '</p>'
        + (c !== null && x.sens === 'equipiers' ? '<p class="t-petit">' + esc(T('Caisse de bord : {montant} par jour', { montant: montant(c, x.caisse.devise) })) + '</p>' : '')
        + '<p class="t-petit q-annonce-ligne__auteur">' + esc(T('Par {pseudo}', { pseudo: x.auteur || T('un membre') })) + '</p>';
      li.setAttribute('data-id', x.id);
      return li;
    }
    // Alerte de trajet (031) : le départ (et l'arrivée) de la recherche, ses dates et son type d'annonce.
    function proposerAlerte(I) {
      var f = form.elements, d = point(I, f.depart.value), a = point(I, f.arrivee.value), bloc = sel('[data-alerte]');
      bloc.hidden = !(URL_SB && d && !d.inconnu && !(a && a.inconnu));
      sel('[data-alerte-retour]').textContent = '';
      bloc.alerte = bloc.hidden ? null : { depart_nom: d.nom, depart_lat: d.la, depart_lon: d.lo, rayon_nm: Math.max(d.rayon, a ? a.rayon : 0),
        arrivee_nom: a ? a.nom : null, arrivee_lat: a ? a.la : null, arrivee_lon: a ? a.lo : null, du: f.du.value || null, au: f.au.value || null,
        sens: (form.querySelector('input[name="sens"]:checked') || {}).value || null, langue: LG };
    }
    sel('[data-alerte] button').addEventListener('click', function () {
      var bloc = sel('[data-alerte]'), dit = sel('[data-alerte-retour]');
      if (!bloc.alerte) return;
      if (!sb.session()) {
        try { sessionStorage.setItem('portolea.retour', location.pathname + location.search); } catch (e) { /* stockage refusé */ }
        location.href = '/' + LG + '/compte/connexion/';
        return;
      }
      sb.rafraichir().then(function (s) {
        return sb.api('/rest/v1/alertes_trajets', { method: 'POST', corps: Object.assign({ membre_id: sb.sujet(s.access_token) }, bloc.alerte) });
      }).then(function () { dit.textContent = T('Alerte créée : vous recevrez un e-mail à chaque nouvelle annonce sur ce trajet.'); },
        function (x) { dit.textContent = /quota_alertes/.test(String(x && x.message)) ? T('Dix alertes au plus : supprimez-en une dans Mes annonces.') : sb.erreur(x); });
    });
    function afficher(I) {
      proposerAlerte(I);
      var liste = filtrer(I), ol = sel('[data-annonces]');
      ol.innerHTML = '';
      liste.forEach(function (x) { ol.appendChild(carteAnnonce(x)); });
      sel('[data-compte]').textContent = !toutes.length ? T('Aucune annonce ouverte pour l’instant.')
        : liste.length === 1 ? T('1 annonce') : T('{n} annonces', { n: liste.length });
      sel('[data-vide]').hidden = liste.length > 0;
      var zone = document.getElementById('q-carte');
      if (carte) { carte.remove(); carte = null; }
      zone.hidden = !liste.length;
      if (liste.length) carteTrajets(zone, liste, function (id) { location.href = lien(liste.filter(function (x) { return x.id === id; })[0]); })
        .then(function (c) { carte = c; });
    }
    function chercher(I) {
      var p = new URLSearchParams();
      ['depart', 'arrivee', 'du', 'au'].forEach(function (n) { if (form.elements[n].value.trim()) p.set(n, form.elements[n].value.trim()); });
      var sens = (form.querySelector('input[name="sens"]:checked') || {}).value;
      if (sens) p.set('sens', sens);
      history.replaceState(null, '', location.pathname + (p.toString() ? '?' + p.toString() : ''));
      afficher(I);
    }
    index().then(function (I) {
      remplirListe(I.tous);
      form.addEventListener('submit', function (e) { e.preventDefault(); chercher(I); });
      form.addEventListener('change', function (e) { if (e.target.name === 'sens' || e.target.type === 'date') chercher(I); });
      if (!URL_SB) { sel('[data-compte]').textContent = T('Site de test : les annonces arrivent avec l’ouverture.'); return; }
      sel('[data-compte]').textContent = T('Chargement des annonces…');
      sb.api('/rest/v1/' + VUE + '?select=' + COLONNES + '&statut=eq.publiee&date_fin=gte.' + aujourdhui() + '&order=date_debut&limit=500', { anonyme: true })
        .then(function (rows) { toutes = (rows || []).map(function (a) { return normaliser(I, a); }); afficher(I); }, function (e) { sel('[data-compte]').textContent = sb.erreur(e); });
    });
  }

  /* ================= vue « annonce » ================= */
  function vueAnnonce() {
    var m = /\/annonce\/(\d+)/.exec(location.pathname);   // segment traduit selon la langue (lot 8)
    if (!m || !URL_SB) { montrer('introuvable'); return; }
    var id = +m[1];
    Promise.all([index(), sb.api('/rest/v1/' + VUE + '?select=' + COLONNES + '&id=eq.' + id, { anonyme: true })]).then(function (r) {
      var a = r[1] && r[1][0];
      if (!a) { montrer('introuvable'); return; }
      normaliser(r[0], a);
      remplirAnnonce(r[0], a);
      montrer('annonce');
      var pts = trajetDe(a);
      carteTrajets(document.getElementById('q-carte'), [Object.assign({}, a, { trace: pts.slice(1, -1).filter(function (p) { return p.la !== undefined; })
        .map(function (p) { return [p.lo, p.la]; }) })]);
      if (location.pathname !== lien(a)) history.replaceState(null, '', lien(a) + location.search);
    }, function () { montrer('introuvable'); });
  }
  function trajetDe(a) {
    var flou = a.periode && a.periode !== 'dates';
    return [{ k: a.depart_cle, n: nomDepart(a), u: a.depart_zone, d: flou ? null : a.date_debut, la: a.depart_lat, lo: a.depart_lon }]
      .concat((a.escales || []).map(function (x) { return { k: x.k, n: x.n, d: x.d }; }),
        nomArrivee(a) ? [{ k: a.arrivee_cle, n: nomArrivee(a), u: a.arrivee_zone, d: flou ? null : a.date_fin, la: a.arrivee_lat, lo: a.arrivee_lon }] : []);
  }
  function remplirAnnonce(I, a) {
    var passee = a.date_fin < aujourdhui();
    document.title = titre(a) + ', ' + P.mois(a.date_debut) + ' | Portolea';
    sel('[data-sens]').innerHTML = '<span class="n-badge q-sens q-sens--' + esc(a.sens) + '">' + esc(sensDe(a)) + '</span>'
      + (a.essai ? ' <span class="n-badge n-badge--attention">' + esc(T('Annonce d’essai : ne pas y répondre')) + '</span>' : '');
    sel('[data-publiee]').textContent = T('Publiée le {date}', { date: P.date(a.cree_le) })
      + (a.modifie_le && a.modifie_le.slice(0, 10) !== a.cree_le.slice(0, 10) ? ' · ' + T('mise à jour le {date}', { date: P.date(a.modifie_le) }) : '');
    sel('[data-titre]').textContent = titre(a);
    var places = a.sens === 'equipiers' ? (a.places > 1 ? T('{n} places libres', { n: a.places }) : T('1 place libre'))
      : (a.places > 1 ? T('{n} personnes', { n: a.places }) : T('1 personne'));
    sel('[data-dates]').textContent = periode(a) + (a.dates_souples ? ' (' + T('dates souples') + ')' : '') + ' · ' + places;
    if (a.regate) {   // 033 : l'annonce vise une régate du calendrier
      var rg = sel('[data-regate]');
      rg.innerHTML = '<a href="' + esc(lienRegate(a.regate)) + '">' + esc(T('Voir la page de la régate')) + '</a>' + (postesTexte(a) ? ' · ' + esc(T('Postes : {postes}', { postes: postesTexte(a) })) : '');
      rg.hidden = false;
    }
    var alerte = sel('[data-pourvue]');
    alerte.hidden = !(a.statut === 'pourvue' || passee);
    alerte.textContent = a.statut === 'pourvue' ? T('Équipage complet : cette annonce est pourvue.') : T('Ce voyage est passé.');
    if (a.texte) { sel('[data-texte]').textContent = a.texte; sel('[data-bloc-texte]').hidden = false; }

    // Le trajet, escale par escale : la fiche de chaque lieu, la date et la distance depuis le point précédent.
    var ol = sel('[data-trajet]'), pts = trajetDe(a), prec = null;
    pts.forEach(function (p) {
      var x = I.parCle[p.k];
      if (x) { p.la = p.la === undefined ? x.la : p.la; p.lo = p.lo === undefined ? x.lo : p.lo; }
      var li = P.creer('li', 'q-escale');
      var u = x ? x.u : p.u, nom = u ? '<a href="' + esc(u) + '">' + esc(p.n) + '</a>' : esc(p.n);
      var nm = prec && p.la !== undefined && prec.la !== undefined ? Math.round(milles(prec.la, prec.lo, p.la, p.lo)) : null;
      li.innerHTML = (p.d ? '<span class="q-escale__date">' + esc(P.date(p.d, { day: 'numeric', month: 'long' })) + '</span>' : '<span class="q-escale__date"></span>')
        + '<span class="q-escale__nom">' + nom + (nm ? ' <span class="t-petit">· ' + esc(T('{n} M', { n: nm })) + '</span>' : '') + '</span>';
      ol.appendChild(li);
      if (p.la !== undefined) prec = p;
    });

    // La caisse : postes par jour et par personne, total du voyage.
    if (a.sens === 'equipiers' && a.caisse && a.caisse.postes) {
      var tb = sel('[data-caisse]'), total = totalCaisse(a.caisse), n = Math.max(1, jours(a.date_debut, a.date_fin));
      a.caisse.postes.forEach(function (p) {
        var tr = document.createElement('tr');
        tr.innerHTML = '<td>' + esc(p.l) + '</td><td>' + esc(montant(p.m, a.caisse.devise)) + '</td>';
        tb.appendChild(tr);
      });
      sel('[data-caisse-total]').textContent = T('{jour} par jour, soit {voyage} pour le voyage ({n} jours)',
        { jour: montant(total, a.caisse.devise), voyage: montant(total * n, a.caisse.devise), n: n });
      sel('[data-bloc-caisse]').hidden = false;
    }

    // Le bateau et l'équipage : la fiche publique du bateau (028), l'expérience et les langues.
    var dl = sel('[data-fiche]'), b = a.bateau, f = (b && b.fiche) || {};
    var ligne = function (dt, dd) { if (dd) dl.insertAdjacentHTML('beforeend', '<dt>' + esc(dt) + '</dt><dd>' + esc(dd) + '</dd>'); };
    if (b) {
      ligne(T('Bateau'), [TYPES[b.type], b.modele, b.nom ? T('« {nom} »', { nom: b.nom }) : '', b.annee].filter(Boolean).join(' · '));
      ligne(T('Dimensions'), [b.longueur_m ? T('{n} m de long', { n: String(b.longueur_m).replace('.', ',') }) : '',
        f.largeur_m ? T('{n} m de large', { n: String(f.largeur_m).replace('.', ',') }) : '',
        b.tirant_m ? T('tirant d’eau {n} m', { n: String(b.tirant_m).replace('.', ',') }) : ''].filter(Boolean).join(', '));
      ligne(T('Pavillon'), b.pavillon ? NOM_PAYS(b.pavillon) : '');
      ligne(T('Couchage'), [f.cabines ? T('{n} cabines', { n: f.cabines }) : '', f.couchettes ? T('{n} couchettes', { n: f.couchettes }) : '',
        f.salles_eau ? T('{n} salles d’eau', { n: f.salles_eau }) : ''].filter(Boolean).join(', '));
      ligne(T('Sécurité'), Object.keys(SECURITE).filter(function (k) { return f[k]; }).map(function (k) { return SECURITE[k]; })
        .concat(f.radeau_places ? [T('radeau de survie de {n} places', { n: f.radeau_places })] : []).join(', '));
      ligne(T('Confort'), Object.keys(CONFORT).filter(function (k) { return f[k]; }).map(function (k) { return CONFORT[k]; }).join(', '));
      ligne(T('Catégorie CE'), f.categorie_ce || '');
      if (b.photos && b.photos.length && URL_SB) {   // 035 : de 1 à 5 photos, bucket public « bateaux »
        var ph = P.creer('div', 'q-photos q-photos--annonce');
        b.photos.forEach(function (c) {
          ph.insertAdjacentHTML('beforeend', '<a href="' + esc(URL_SB + '/storage/v1/object/public/bateaux/' + c) + '" target="_blank" rel="noopener"><img loading="lazy" alt="'
            + esc(T('Photo du bateau')) + '" src="' + esc(URL_SB + '/storage/v1/object/public/bateaux/' + c) + '"></a>');
        });
        dl.parentNode.insertBefore(ph, dl);
      }
    }
    ligne(a.sens === 'equipiers' ? T('Expérience demandée') : T('Expérience'), (a.sens === 'equipiers' ? EXPERIENCE : EXPERIENCE_EQUIPIER)[a.experience]);
    ligne(T('Langues à bord'), (a.langues || []).map(function (l) { return LANGUES[l] || l; }).join(', '));
    if (a.depuis_itineraire) ligne(T('Programme'), T('Préparé avec le planificateur d’itinéraire de Portolea'));

    sel('[data-auteur]').textContent = a.auteur || T('Un membre');
    sel('[data-auteur-depuis]').textContent = a.auteur_depuis ? T('Membre depuis {mois}', { mois: P.mois(a.auteur_depuis) }) : '';
    var ecrire = sel('[data-ecrire]'), s = sb.session(), moi = s && sb.sujet(s.access_token);
    if (moi && moi === a.membre_id) {
      ecrire.outerHTML = '<a class="n-btn n-btn--primaire n-btn--large" href="' + BASE + 'publier/?id=' + a.id + '">' + esc(T('Modifier mon annonce')) + '</a>';
      if (a.statut === 'publiee' && a.date_fin >= aujourdhui()) partager(a);
    } else {
      sel('[data-ecrire-texte]').textContent = T('Écrire à {pseudo}', { pseudo: a.auteur || T('ce membre') });
      ecrire.addEventListener('click', function (e) { ouvrirEcrire({ annonce: a.id, pseudo: a.auteur }, e.currentTarget); });
    }
    auteurBourse(a.membre_id);
    signaler('annonce', String(a.id));
  }

  /* ---- l'auteur : papiers lus sur l'appareil, avis croisés, profil (030 : auteur_bourse) ---- */
  var NOMS_PAPIERS = { identite: T('Pièce d’identité'), permis_cotier: T('Permis côtier'), permis_hauturier: T('Permis hauturier'), crr: T('Certificat radio'),
    stcw: T('STCW'), yachtmaster: T('Yachtmaster'), premiers_secours: T('Premiers secours'), plongee: T('Plongée') };
  function badges(ul, papiers) {
    ul.innerHTML = '';
    Object.keys(NOMS_PAPIERS).forEach(function (k) {
      var x = papiers && papiers[k];
      if (!x) return;
      var lu = typeof x === 'string' ? x : x.lu_le;
      ul.insertAdjacentHTML('beforeend', '<li class="q-badge"><strong>' + esc(NOMS_PAPIERS[k]) + '</strong> <span class="t-petit">'
        + esc(T('lu sur l’appareil le {date}', { date: P.date(lu) })) + '</span></li>');
    });
    if (!ul.children.length) ul.innerHTML = '<li class="t-petit">' + esc(T('Aucun papier lu pour l’instant.')) + '</li>';
  }
  function noteTexte(n, note) { return n ? T('{note} sur 5, {n} avis croisés', { note: String(note).replace('.', ','), n: n }) : ''; }
  function auteurBourse(uid) {
    sb.api('/rest/v1/rpc/auteur_bourse', { method: 'POST', corps: { p: uid }, anonyme: true }).then(function (r) {
      if (!r) return;
      badges(sel('[data-auteur-papiers]'), r.papiers);
      var note = sel('[data-auteur-note]');
      note.textContent = noteTexte(+r.avis, r.note); note.hidden = !+r.avis;
      var lien = sel('[data-auteur-profil]');
      if (r.profil) { lien.hidden = false; lien.href = BASE + 'membre/' + uid + '/'; }
    }, function () { /* avant la migration 030 : rien */ });
  }

  /* ---- écrire (030 : ecrire_a) : compte, puis profil vérifié, puis le message ---- */
  function ouvrirEcrire(cible, declencheur) {
    var dialog = sel('[data-dialogue-ecrire]');
    if (!dialog || !P.modale) return;
    var m = dialog._modale || (dialog._modale = P.modale(dialog)), form = sel('[data-form-ecrire]');
    sel('[data-ecrire-a]').textContent = cible.pseudo || T('ce membre');
    var etat = function (x) { form.querySelectorAll('[data-ecrire-etat]').forEach(function (el) { el.hidden = el.getAttribute('data-ecrire-etat') !== x; }); };
    form.querySelector('.k-erreur').hidden = true;
    if (!sb.session()) {
      etat('connexion');
      try { sessionStorage.setItem('portolea.retour', location.pathname); } catch (e) { /* stockage refusé */ }
      m.ouvrir(declencheur);
      return;
    }
    sb.rafraichir().then(function (s) {
      return sb.api('/rest/v1/rpc/membre_verifie', { method: 'POST', corps: { p: sb.sujet(s.access_token) } });
    }).then(function (ok) { etat(ok ? 'formulaire' : 'verifier'); m.ouvrir(declencheur); }, function () { etat('connexion'); m.ouvrir(declencheur); });
    form.onsubmit = function (e) {
      e.preventDefault();
      var texte = form.elements.texte.value.trim(), err = form.querySelector('.k-erreur');
      if (!texte) return;
      sb.api('/rest/v1/rpc/ecrire_a', { method: 'POST', corps: { p_annonce: cible.annonce || null, p_membre: cible.membre || null, p_texte: texte } })
        .then(function (id) {
          form.elements.texte.value = '';
          sel('[data-ecrire-fil]').href = '/' + LG + '/compte/#messages-' + id;
          etat('envoye');
          P.suivre('message_envoye', { depuis: cible.annonce ? 'annonce' : 'profil' });
        }, function (x) {
          var msg = String((x && x.message) || '');
          if (/profil_non_verifie/.test(msg)) { etat('verifier'); return; }
          err.textContent = /annonce_fermee/.test(msg) ? T('Cette annonce est pourvue ou fermée.') : /quota_conversations/.test(msg)
            ? T('Vingt nouvelles conversations en un jour : reprenez demain.') : sb.erreur(x);
          err.hidden = false;
        });
    };
  }
  function signaler(objet, id) {
    var dialog = sel('[data-dialogue-signaler]'), form = sel('[data-form-signaler]');
    if (!dialog || !P.modale) return;
    var m = P.modale(dialog), connecte = !!sb.session();
    sel('[data-signal-email]').hidden = connecte;
    sel('[data-signaler]').addEventListener('click', function (e) { m.ouvrir(e.currentTarget); });
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      var err = form.querySelector('.k-erreur'), f = form.elements;
      var corps = { objet: objet, objet_id: id, motif: f.motif.value, texte: f.texte.value.trim() || null };
      if (!connecte) {
        if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(f.email.value.trim())) { err.textContent = T('Votre e-mail, pour la réponse : il est obligatoire sans compte.'); err.hidden = false; return; }
        corps.email = f.email.value.trim();
      }
      sb.api('/rest/v1/signalements', { method: 'POST', corps: corps, anonyme: !connecte }).then(function () {
        m.fermer(); form.reset(); dire(T('Merci : un modérateur lit votre signalement.'));
      }, function (x) { err.textContent = sb.erreur(x); err.hidden = false; });
    });
  }

  /* ================= vue « membre » : le profil public d'un équipier (030 : equipiers_publics) ================= */
  var COMPETENCES = { cuisine: T('Cuisine'), mecanique: T('Mécanique'), electricite: T('Électricité'), voilerie: T('Voilerie, matelotage'),
    navigation: T('Navigation, cartes'), meteo: T('Météo'), premiers_secours: T('Premiers secours'), plongee: T('Plongée'), peche: T('Pêche'),
    photo: T('Photo, vidéo'), enfants: T('S’occuper d’enfants'), regate: T('Régate') };
  var CRITERES = { fiabilite: T('Fiabilité'), ambiance: T('Ambiance à bord'), competence: T('Compétence'), securite: T('Sécurité'), partage: T('Partage des tâches et des frais') };
  function vueMembre() {
    var m = /\/membre\/([0-9a-f-]{36})/.exec(location.pathname);
    if (!m || !URL_SB) { montrer('introuvable'); return; }
    var uid = m[1];
    Promise.all([sb.api('/rest/v1/equipiers_publics?select=*&membre_id=eq.' + uid, { anonyme: true }),
      sb.api('/rest/v1/avis_equipage_publics?select=*&cible_id=eq.' + uid + '&order=cree_le.desc&limit=50', { anonyme: true }).catch(function () { return []; }),
      sb.api('/rest/v1/' + VUE + '?select=id,sens,depart_nom,arrivee_nom,depart_cle,arrivee_cle,date_debut,date_fin,zone_depart,zone_arrivee,periode,pro&membre_id=eq.' + uid
        + '&statut=eq.publiee&date_fin=gte.' + aujourdhui() + '&order=date_debut&limit=20', { anonyme: true }).catch(function () { return []; })]).then(function (r) {
      var x = r[0] && r[0][0];
      if (!x) { montrer('introuvable'); return; }
      document.title = T('{pseudo}, équipier', { pseudo: x.pseudo }) + ' | Portolea';
      sel('[data-pseudo]').textContent = x.pseudo;
      sel('[data-depuis]').textContent = T('Membre depuis {mois}', { mois: P.mois(x.membre_depuis) }) + (x.verifie ? ' · ' + T('profil vérifié') : '');
      var note = sel('[data-note]'); note.textContent = noteTexte(+x.avis, x.note); note.hidden = !+x.avis;
      if (x.presentation) { sel('[data-presentation]').textContent = x.presentation; sel('[data-bloc-presentation]').hidden = false; }
      var dl = sel('[data-fiche]'), ligne = function (dt, dd) { if (dd) dl.insertAdjacentHTML('beforeend', '<dt>' + esc(dt) + '</dt><dd>' + esc(dd) + '</dd>'); };
      ligne(T('Expérience'), EXPERIENCE_EQUIPIER[x.experience]);
      ligne(T('Milles'), [x.milles ? T('{n} déclarés', { n: x.milles }) : '', +x.milles_confirmes ? T('{n} confirmés par les avis', { n: x.milles_confirmes }) : ''].filter(Boolean).join(', '));
      ligne(T('Langues'), (x.langues || []).map(function (l) { return LANGUES[l] || l; }).join(', '));
      ligne(T('Sait faire'), (x.competences || []).map(function (c) { return COMPETENCES[c] || c; }).join(', '));
      ligne(T('Zones'), x.zones); ligne(T('Disponible'), x.disponible);
      badges(sel('[data-papiers]'), x.papiers);
      var ol = sel('[data-avis]');
      if (!r[1].length) ol.innerHTML = '<li class="t-petit">' + esc(T('Pas encore d’avis croisé.')) + '</li>';
      r[1].forEach(function (v) {
        var crit = Object.keys(v.criteres || {}).map(function (k) { return (CRITERES[k] || k) + ' ' + v.criteres[k] + '/5'; }).join(' · ');
        ol.insertAdjacentHTML('beforeend', '<li class="q-avis__ligne"><p><strong>' + esc(v.note + '/5') + '</strong> · '
          + esc(v.role === 'skipper' ? T('comme skipper, par {pseudo}', { pseudo: v.auteur }) : T('comme équipier, par {pseudo}', { pseudo: v.auteur }))
          + ' · <span class="t-petit">' + esc(v.depart_nom + ' → ' + v.arrivee_nom + ', ' + P.mois(v.voyage_le)) + '</span></p>'
          + (crit ? '<p class="t-petit">' + esc(crit) + '</p>' : '') + (v.texte ? '<p class="q-texte">' + esc(v.texte) + '</p>' : '') + '</li>');
      });
      if (r[2].length) {
        var ul = sel('[data-annonces-membre]');
        r[2].forEach(function (a) { ul.insertAdjacentHTML('beforeend', '<li><a href="' + esc(lien(a)) + '">' + esc(titre(a)) + '</a> <span class="t-petit">' + esc(periode(a)) + '</span></li>'); });
        sel('[data-bloc-annonces]').hidden = false;
      }
      var ecrire = sel('[data-ecrire]'), s = sb.session();
      if (s && sb.sujet(s.access_token) === uid) ecrire.outerHTML = '<a class="n-btn n-btn--secondaire n-btn--large" href="/' + LG + '/compte/#equipier">' + esc(T('Modifier mon profil')) + '</a>';
      else {
        sel('[data-ecrire-texte]').textContent = T('Écrire à {pseudo}', { pseudo: x.pseudo });
        ecrire.addEventListener('click', function (e) { ouvrirEcrire({ membre: uid, pseudo: x.pseudo }, e.currentTarget); });
      }
      signaler('equipier', uid);
      montrer('membre');
    }, function () { montrer('introuvable'); });
  }
  function equipiersDisponibles() {
    var ul = sel('[data-equipiers]');
    if (!ul || !URL_SB) return;
    sb.api('/rest/v1/equipiers_publics?select=membre_id,pseudo,experience,langues,zones,disponible,verifie,avis,note&order=modifie_le.desc&limit=12', { anonyme: true })
      .then(function (rows) {
        rows.forEach(function (x) {
          var li = P.creer('li', 'q-annonce-ligne');
          li.innerHTML = '<h3 class="t-h3"><a href="' + BASE + 'membre/' + esc(x.membre_id) + '/">' + esc(x.pseudo) + '</a>'
            + (x.verifie ? ' <span class="n-badge n-badge--succes">' + esc(T('vérifié')) + '</span>' : '') + '</h3>'
            + '<p class="t-petit">' + esc([EXPERIENCE_EQUIPIER[x.experience], (x.langues || []).map(function (l) { return LANGUES[l] || l; }).join(', '), x.zones].filter(Boolean).join(' · ')) + '</p>'
            + (x.disponible ? '<p class="t-petit">' + esc(x.disponible) + '</p>' : '') + (+x.avis ? '<p class="t-petit">' + esc(noteTexte(+x.avis, x.note)) + '</p>' : '');
          ul.appendChild(li);
        });
        sel('[data-bloc-equipiers]').hidden = !rows.length;
      }, function () {});
  }

  /* ================= vue « publier » ================= */
  // D126 (17/12/2026) : « Que cherchez-vous ? » d'abord, six cartes ; le choix décide du formulaire. Le bateau se saisit ici
  // (enregistré dans Mes bateaux), l'équipier embarque d'une île ou d'une zone, sur une période floue ; le texte est proposé.
  var POUR = { equipier: 'embarquement', pro: 'embarquement', regate: 'embarquement', equipiers: 'equipiers', 'equipage-regate': 'equipiers' };
  var NOMS_POUR = { equipier: T('Embarquer comme équipier'), pro: T('Un embarquement payé'), regate: T('Un bateau pour régater'),
    equipiers: T('Des équipiers pour mon bateau'), 'equipage-regate': T('Un équipage pour une régate') };
  var SAISONS = [[12, 3, T('Hiver')], [4, 6, T('Printemps')], [7, 9, T('Été')], [10, 11, T('Automne')]];
  function finDeMois(y, m) { return new Date(Date.UTC(y, m, 0)).toISOString().slice(0, 10); }
  function saisons(jour) {
    var l = [], y0 = +jour.slice(0, 4) - 1;
    for (var y = y0; y <= y0 + 3; y++) {
      SAISONS.forEach(function (s) {
        var y2 = s[1] < s[0] ? y + 1 : y, du = y + '-' + String(s[0]).padStart(2, '0') + '-01', au = finDeMois(y2, s[1]);
        if (au >= jour) l.push({ v: du + '|' + au, n: s[2] + ' ' + (y2 === y ? y : y + '-' + y2) + ' (' + T('{debut} à {fin}', { debut: P.mois(du).split(' ')[0], fin: P.mois(au).split(' ')[0] }) + ')' });
      });
    }
    return l.sort(function (a, b) { return a.v < b.v ? -1 : 1; }).slice(0, 5);
  }
  function minuscules(t) { return /^(fr|es|it|pl)$/.test(LG) ? t.toLocaleLowerCase(LG) : t; }
  function alleger(fichier) {   // comme les photos d'avis : WebP, 1600 px au plus, dans le navigateur
    return new Promise(function (ok, ko) {
      var img = new Image(), url = URL.createObjectURL(fichier);
      img.onload = function () {
        var k = Math.min(1, 1600 / Math.max(img.width, img.height)), c = document.createElement('canvas');
        c.width = Math.round(img.width * k); c.height = Math.round(img.height * k);
        c.getContext('2d').drawImage(img, 0, 0, c.width, c.height);
        URL.revokeObjectURL(url);
        c.toBlob(function (b) { if (b && b.type === 'image/webp') ok(b); else ko(new Error(T('Image illisible.'))); }, 'image/webp', 0.82);
      };
      img.onerror = function () { URL.revokeObjectURL(url); ko(new Error(T('Image illisible.'))); };
      img.src = url;
    });
  }
  function vuePublier() {
    var form = sel('[data-form-annonce]'), I = null, uid = null, bateaux = [], itineraires = [], escales = [], edition = null;
    var params = new URLSearchParams(location.search), pour = params.get('pour'), photos = [], texteAuto = '';
    if (!POUR[pour]) pour = params.get('itineraire') ? 'equipiers' : params.get('sens') === 'embarquement' ? 'equipier' : null;
    function erreur(t) { var el = form.querySelector('.k-erreur'); el.textContent = t || ''; el.hidden = !t; if (t) el.scrollIntoView({ block: 'nearest' }); }
    function lieu(saisie) {   // un port ou un mouillage à fiche
      saisie = String(saisie || '').trim().toLowerCase();
      if (!saisie) return null;
      return I.parLibelle[saisie] && I.parLibelle[saisie].k ? I.parLibelle[saisie]
        : I.lieux.filter(function (x) { return x.n.toLowerCase() === saisie; })[0] || null;
    }
    function lieuOuZone(saisie) {   // l'équipier : une île, une zone ou un port
      saisie = String(saisie || '').trim().toLowerCase();
      if (!saisie) return null;
      var x = I.parLibelle[saisie] || I.tous.filter(function (y) { return y.n.toLowerCase() === saisie; })[0];
      return x && (x.k || x.z) ? x : null;
    }
    function libelleDe(cle, nom) { var x = I.parCle[cle]; return x ? x.libelle : (nom || ''); }
    function bateau() { return POUR[pour] === 'equipiers'; }
    function regate() { return pour === 'regate' || pour === 'equipage-regate'; }
    function appliquerPour() {
      form.elements.sens.value = POUR[pour];
      form.querySelectorAll('[data-si]').forEach(function (el) { el.hidden = el.getAttribute('data-si').split(' ').indexOf(pour) < 0; });
      sel('[data-pour-nom]').textContent = NOMS_POUR[pour];
      form.elements.regate.required = regate();
      form.querySelector('label[for="q-places"]').textContent = bateau() ? T('Places libres') : T('Nombre de personnes');
      form.querySelector('label[for="q-experience"]').textContent = bateau() ? T('Expérience demandée') : T('Votre expérience');
      Array.prototype.forEach.call(form.elements.experience.options, function (o) { o.textContent = (bateau() ? EXPERIENCE : EXPERIENCE_EQUIPIER)[o.value]; });
      form.elements.depart.required = form.elements.arrivee.required = bateau();
      form.elements.z_depart.required = !bateau();
    }
    function quand() { return (form.querySelector('input[name="quand"]:checked') || {}).value || 'mois'; }
    function montrerQuand() { form.querySelectorAll('[data-quand]').forEach(function (el) { el.hidden = el.getAttribute('data-quand') !== quand(); }); }
    function choisirQuand(v) { var r = form.querySelector('input[name="quand"][value="' + v + '"]'); if (r) { r.checked = true; montrerQuand(); } }
    // Les dates de l'équipier : un mois (à partir d'aujourd'hui s'il est commencé), une saison, ou des dates.
    function datesEquipier() {
      var f = form.elements, j = aujourdhui(), q = quand(), du, au;
      if (q === 'mois') { if (!f.mois.value) return null; du = f.mois.value + '-01'; au = finDeMois(+f.mois.value.slice(0, 4), +f.mois.value.slice(5, 7)); }
      else if (q === 'saison') { if (!f.saison.value) return null; du = f.saison.value.split('|')[0]; au = f.saison.value.split('|')[1]; }
      else { if (!f.q_du.value || !f.q_au.value) return null; du = f.q_du.value; au = f.q_au.value; }
      if (q !== 'dates' && du < j) du = j;
      return { du: du, au: au, periode: q };
    }
    function dessinerEscales() {
      var ol = sel('[data-escales]');
      ol.innerHTML = '';
      escales.forEach(function (x, i) {
        var li = P.creer('li', 'q-escale-saisie');
        li.innerHTML = '<span>' + esc(x.n) + (x.d ? ' <span class="t-petit">· ' + esc(P.date(x.d, { day: 'numeric', month: 'long' })) + '</span>' : '') + '</span>'
          + '<button class="n-btn n-btn--discret" type="button" data-escale-retirer="' + i + '" aria-label="' + esc(T('Retirer cette escale')) + '">×</button>';
        ol.appendChild(li);
      });
      if (escales.length) form.querySelector('.q-escales').closest('details').open = true;
    }
    function postesCaisse() {
      var postes = [];
      form.querySelectorAll('.q-poste').forEach(function (li) {
        var l = li.querySelector('[name="poste_l"]').value.trim(), m = li.querySelector('[name="poste_m"]').value;
        if (l && m !== '') postes.push({ l: l.slice(0, 40), m: Math.round(parseFloat(m) * 100) / 100 });
      });
      return postes;
    }
    function total() {
      var t = 0;
      form.querySelectorAll('[name="poste_m"]').forEach(function (x) { t += parseFloat(x.value) || 0; });
      var f = form.elements, n = f.date_debut.value && f.date_fin.value ? Math.max(1, jours(f.date_debut.value, f.date_fin.value)) : 0;
      sel('[data-total]').textContent = t ? (n ? T('{jour} par jour et par personne, soit {voyage} pour {n} jours', { jour: montant(t, f.devise.value), voyage: montant(t * n, f.devise.value), n: n })
        : T('{jour} par jour et par personne', { jour: montant(t, f.devise.value) })) : '';
    }
    function ajouterPoste(l, m) {
      var modele = form.querySelector('.q-poste');
      var li = modele ? modele.cloneNode(true) : null;
      if (!li) return;
      li.querySelector('[name="poste_l"]').value = l || '';
      li.querySelector('[name="poste_m"]').value = m === undefined ? '' : m;
      sel('[data-postes]').appendChild(li);
    }
    function dessinerPhotos() {
      var ul = sel('[data-photos]');
      ul.innerHTML = '';
      photos.forEach(function (p, i) {
        var li = P.creer('li', 'q-photo');
        li.innerHTML = '<img alt="" src="' + p.url + '"><button class="n-btn n-btn--discret" type="button" data-photo-retirer="' + i + '" aria-label="'
          + esc(T('Retirer cette photo')) + '">×</button>';
        ul.appendChild(li);
      });
    }
    function choisirBateau() {
      var v = form.elements.bateau_id.value;
      sel('[data-bateau-nouveau]').hidden = bateaux.length > 0 && v !== 'nouveau';
    }
    function remplirBateaux(choisi) {
      var s = form.elements.bateau_id;
      s.innerHTML = '';
      bateaux.forEach(function (b) {
        var o = document.createElement('option'); o.value = b.id;
        o.textContent = [b.nom ? T('« {nom} »', { nom: b.nom }) : '', b.modele, b.longueur_m ? String(b.longueur_m).replace('.', ',') + ' m' : ''].filter(Boolean).join(' · ');
        if (choisi ? +choisi === b.id : b.par_defaut) o.selected = true;
        s.appendChild(o);
      });
      var n = document.createElement('option'); n.value = 'nouveau'; n.textContent = T('Un autre bateau…'); s.appendChild(n);
      sel('[data-bateaux-existants]').hidden = !bateaux.length;
      choisirBateau();
    }
    function remplirDepuisItineraire(it) {
      var r = it && it.resultat;
      if (!r || !r.jours) return;
      var f = form.elements, noms = r.lieux || {};
      if (I.parCle[r.depart]) f.depart.value = libelleDe(r.depart);
      if (I.parCle[r.retour || r.depart]) f.arrivee.value = libelleDe(r.retour || r.depart);
      var dates = r.jours.map(function (j) { return j.date; }).filter(Boolean);
      if (dates.length) { f.date_debut.value = dates[0]; f.date_fin.value = dates[dates.length - 1]; }
      var vues = {};
      escales = [];
      r.jours.forEach(function (j) {
        var k = j.nuit;
        if (!k || k === r.depart || k === (r.retour || r.depart) || vues[k] || escales.length >= 20) return;
        vues[k] = 1;
        escales.push({ k: k, n: (noms[k] && noms[k].n) || (I.parCle[k] && I.parCle[k].n) || k, d: j.date || undefined });
      });
      dessinerEscales();
      total();
    }
    function pourDe(a) {
      if (a.sens === 'equipiers') return a.regate ? 'equipage-regate' : 'equipiers';
      return a.pro ? 'pro' : a.regate ? 'regate' : 'equipier';
    }
    function libelleZone(z) { var x = z && I.parZone[z.k]; return x ? x.libelle : (z ? z.n : ''); }
    function remplirEdition(a) {
      var f = form.elements;
      pour = pourDe(a); appliquerPour();
      if (a.bateau_id) remplirBateaux(a.bateau_id);
      if (bateau()) {
        f.depart.value = libelleDe(a.depart_cle); f.arrivee.value = libelleDe(a.arrivee_cle);
        f.date_debut.value = a.date_debut; f.date_fin.value = a.date_fin; f.dates_souples.checked = a.dates_souples;
      } else {
        f.z_depart.value = a.zone_depart ? libelleZone(a.zone_depart) : libelleDe(a.depart_cle);
        f.z_arrivee.value = a.zone_arrivee ? libelleZone(a.zone_arrivee) : a.arrivee_cle ? libelleDe(a.arrivee_cle) : '';
        choisirQuand(a.periode || 'dates');
        if (a.periode === 'mois') f.mois.value = a.date_fin.slice(0, 7);
        else if (a.periode === 'saison') {
          if (!Array.prototype.some.call(f.saison.options, function (o) { return o.value.split('|')[1] === a.date_fin; })) {
            var o = document.createElement('option'); o.value = a.date_debut + '|' + a.date_fin; o.textContent = periode(a); f.saison.appendChild(o);
          }
          Array.prototype.forEach.call(f.saison.options, function (o) { if (o.value.split('|')[1] === a.date_fin) f.saison.value = o.value; });
        } else { f.q_du.value = a.date_debut; f.q_au.value = a.date_fin; }
      }
      f.places.value = a.places; f.experience.value = a.experience; f.texte.value = a.texte || ''; texteAuto = '';
      sel('[data-compteur]').textContent = String((a.texte || '').length);
      (a.langues || []).forEach(function (l) { if (f['langue_' + l]) f['langue_' + l].checked = true; });
      escales = (a.escales || []).slice(); dessinerEscales();
      if (a.caisse && a.caisse.postes) {
        sel('[data-postes]').querySelectorAll('.q-poste').forEach(function (li, i) { if (i > 0) li.remove(); });
        a.caisse.postes.forEach(function (p, i) {
          if (i === 0) { var li = form.querySelector('.q-poste'); li.querySelector('[name="poste_l"]').value = p.l; li.querySelector('[name="poste_m"]').value = p.m; }
          else ajouterPoste(p.l, p.m);
        });
        f.devise.value = a.caisse.devise;
        sel('[data-postes]').closest('details').open = true;
      }
      if (a.itineraire_id) f.itineraire_id.value = a.itineraire_id;
      remplirRegate(a.regate, a.postes, a.jauge_kg);
      sel('[data-titre-page]').textContent = T('Modifier l’annonce');
      sel('[data-publier]').textContent = T('Enregistrer');
    }
    function remplirRegate(id, postes, jauge) {
      var f = form.elements;
      if (id) f.regate.value = id;
      (postes || []).forEach(function (p) { if (f['poste_' + p]) f['poste_' + p].checked = true; });
      if (jauge) f.jauge_kg.value = jauge;
    }
    function nomRegate() { var o = form.elements.regate.selectedOptions[0]; return o && o.value ? o.textContent : ''; }
    function postesChoisis() { return Object.keys(POSTES_REGATE).filter(function (p) { var c = form.elements['poste_' + p]; return c && c.checked; }); }
    function languesChoisies() { return Object.keys(LANGUES).filter(function (l) { var c = form.elements['langue_' + l]; return c && c.checked; }); }

    // « Votre mot » proposé à partir des réponses, par modèle de phrases (CLAUDE.md § 3.5 : pas de LLM pour du déterministe).
    function proposerTexte() {
      var f = form.elements, p = [], n = parseInt(f.places.value, 10) || 1, xp = f.experience.value;
      var langues = languesChoisies().map(function (l) { return minuscules(LANGUES[l]); }).join(', ');
      var postes = postesChoisis().map(function (k) { return minuscules(POSTES_REGATE[k]); }).join(', ');
      if (bateau()) {
        var d = lieu(f.depart.value), a = lieu(f.arrivee.value), b = bateaux.filter(function (x) { return String(x.id) === f.bateau_id.value; })[0];
        if (regate() && nomRegate()) p.push(T('Je complète mon équipage pour {regate}.', { regate: nomRegate() }) + (postes ? ' ' + T('Postes à pourvoir : {postes}.', { postes: postes }) : ''));
        if (d && a && f.date_debut.value && f.date_fin.value) {
          p.push(d.k === a.k ? T('Je pars de {depart} le {debut} pour une boucle qui y revient le {fin}.', { depart: d.n, debut: P.date(f.date_debut.value), fin: P.date(f.date_fin.value) })
            : T('Je pars de {depart} le {debut} pour {arrivee}, arrivée prévue le {fin}.', { depart: d.n, arrivee: a.n, debut: P.date(f.date_debut.value), fin: P.date(f.date_fin.value) }));
          if (f.dates_souples.checked) p.push(T('Les dates peuvent bouger de quelques jours.'));
        }
        if (escales.length) p.push(T('Escales prévues : {escales}.', { escales: escales.map(function (x) { return x.n; }).join(', ') }));
        var desc = b ? [TYPES[b.type], b.modele, b.longueur_m ? String(b.longueur_m).replace('.', ',') + ' m' : ''].filter(Boolean)
          : [({ mono: T('Monocoque'), cata: T('Catamaran'), trimaran: T('Trimaran'), moteur_lent: T('Bateau à moteur') })[f.b_type.value], f.b_modele.value.trim(),
            f.b_longueur.value ? String(f.b_longueur.value).replace('.', ',') + ' m' : '', f.b_cabines.value ? T('{n} cabines', { n: f.b_cabines.value }) : ''].filter(Boolean);
        if (desc.length > 1) p.push(T('Le bateau : {bateau}.', { bateau: desc.join(', ') }));
        p.push(n > 1 ? T('Je cherche {n} équipiers.', { n: n }) : T('Je cherche 1 équipier.'));
        p.push(({ aucune: T('Aucune expérience n’est demandée : vous apprendrez à bord.'), navigue: T('Il faut avoir déjà navigué.'),
          quarts: T('Il faut savoir tenir un quart de nuit.'), confirme: T('Je cherche des équipiers confirmés.') })[xp]);
        if (langues) p.push(T('À bord, on parle {langues}.', { langues: langues }));
        var c = postesCaisse(), t = c.reduce(function (s, x) { return s + x.m; }, 0);
        if (t) p.push(T('La caisse de bord est d’environ {montant} par jour et par personne ({postes}), réglée à bord à la fin du voyage.',
          { montant: montant(t, f.devise.value), postes: c.map(function (x) { return minuscules(x.l); }).join(', ') }));
        p.push(T('Écrivez-moi pour faire connaissance !'));
      } else {
        var z = lieuOuZone(f.z_depart.value), za = lieuOuZone(f.z_arrivee.value), dt = datesEquipier(), q = '';
        if (dt) q = dt.periode === 'mois' ? T('en {mois}', { mois: P.mois(dt.au) }) : dt.periode === 'saison' ? T('entre {debut} et {fin}', { debut: P.mois(dt.du), fin: P.mois(dt.au) })
          : T('du {debut} au {fin}', { debut: P.date(dt.du), fin: P.date(dt.au) });
        var ou = z ? z.n : '';
        if (pour === 'pro') p.push(ou ? T('Marin professionnel, je cherche un embarquement rémunéré au départ de {depart}{quand}.', { depart: ou, quand: q ? ', ' + q : '' })
          : T('Marin professionnel, je cherche un embarquement rémunéré.'));
        else if (pour === 'regate') {
          p.push(nomRegate() ? T('Je cherche une place à bord pour {regate}.', { regate: nomRegate() }) : T('Je cherche une place à bord pour une régate.'));
          if (postes) p.push(T('Postes : {postes}.', { postes: postes }));
          if (ou) p.push(T('Je peux embarquer à {depart}{quand}.', { depart: ou, quand: q ? ', ' + q : '' }));
        } else p.push(ou ? T('Je cherche un bateau au départ de {depart}{quand}.', { depart: ou, quand: q ? ', ' + q : '' }) : T('Je cherche un bateau.'));
        if (za) p.push(T('J’aimerais aller vers {arrivee}.', { arrivee: za.n }));
        if (n > 1) p.push(T('Nous sommes {n}.', { n: n }));
        p.push(({ aucune: T('Je débute et j’ai envie d’apprendre.'), navigue: T('J’ai déjà navigué.'), quarts: T('Je sais tenir un quart de nuit.'),
          confirme: T('Je suis un marin confirmé.') })[xp]);
        if (pour === 'pro') p.push(T('Mes diplômes sont lus sur mon profil d’équipier.'));
        else p.push(T('Je partage les frais du voyage (caisse de bord) et je participe à la vie du bord.'));
        if (langues) p.push(T('Je parle {langues}.', { langues: langues }));
        p.push(T('Au plaisir de vous lire !'));
      }
      return p.filter(Boolean).join(' ').slice(0, 2000);
    }
    function rediger(forcer) {
      var t = form.elements.texte;
      if (!forcer && t.value.trim() && t.value !== texteAuto) return;   // le membre a écrit : son texte reste
      texteAuto = proposerTexte();
      t.value = texteAuto;
      sel('[data-compteur]').textContent = String(t.value.length);
    }

    function lire() {
      var f = form.elements, s = POUR[pour], places = parseInt(f.places.value, 10), c = { sens: s, pro: pour === 'pro' }, nouveau = null;
      if (!(places >= 1 && places <= 20)) return { erreur: T('Une valeur sort des limites : {champ}.', { champ: bateau() ? T('Places libres') : T('Nombre de personnes') }) };
      if (regate() && !f.regate.value) return { erreur: T('Choisissez la régate.') };
      if (bateau()) {
        var d = lieu(f.depart.value), a = lieu(f.arrivee.value);
        if (!d || !a) return { erreur: REFUS.lieu_inconnu };
        if (!f.date_debut.value || !f.date_fin.value) return { erreur: T('Indiquez les dates du voyage.') };
        if (f.date_fin.value < f.date_debut.value) return { erreur: T('La date d’arrivée vient avant celle du départ.') };
        if (!edition && f.date_debut.value < aujourdhui()) return { erreur: REFUS.annonce_passee };
        if (d.k === a.k && !escales.length) return { erreur: T('Une boucle revient au port de départ : ajoutez au moins une escale.') };
        if (!bateaux.length || f.bateau_id.value === 'nouveau') {
          var modele = f.b_modele.value.trim();
          if (modele.length < 2) return { erreur: T('Le bateau : indiquez au moins son type et son modèle.') };
          nouveau = { type: f.b_type.value, modele: modele.slice(0, 80) };
          if (f.b_longueur.value) nouveau.longueur_m = Math.round(parseFloat(f.b_longueur.value) * 10) / 10;
          if (f.b_annee.value) nouveau.annee = parseInt(f.b_annee.value, 10);
          nouveau.fiche = f.b_cabines.value ? { cabines: parseInt(f.b_cabines.value, 10) } : {};
          if ((nouveau.longueur_m && !(nouveau.longueur_m >= 4 && nouveau.longueur_m <= 60)) || (nouveau.annee && !(nouveau.annee >= 1970 && nouveau.annee <= 2100))
            || (nouveau.fiche.cabines !== undefined && !(nouveau.fiche.cabines >= 0 && nouveau.fiche.cabines <= 30))) return { erreur: T('Une valeur sort des limites : {champ}.', { champ: T('Le bateau') }) };
        } else c.bateau_id = +f.bateau_id.value;
        var postes = postesCaisse();
        if (postes.some(function (p) { return !(p.m >= 0 && p.m <= 300); })) return { erreur: T('Une valeur sort des limites : {champ}.', { champ: T('Caisse de bord') }) };
        Object.assign(c, { depart_cle: d.k, arrivee_cle: a.k, zone_depart: null, zone_arrivee: null, periode: 'dates',
          escales: escales.map(function (x) { var o = { k: x.k, n: String(x.n).slice(0, 120) }; if (x.d) o.d = x.d; return o; }),
          date_debut: f.date_debut.value, date_fin: f.date_fin.value, dates_souples: f.dates_souples.checked,
          caisse: postes.length ? { devise: f.devise.value, postes: postes.slice(0, 8) } : {}, itineraire_id: f.itineraire_id.value || null });
      } else {
        var z = lieuOuZone(f.z_depart.value), za = f.z_arrivee.value.trim() ? lieuOuZone(f.z_arrivee.value) : null, dt = datesEquipier();
        if (!z || (f.z_arrivee.value.trim() && !za)) return { erreur: T('Où embarquer, où aller : choisissez une île, une zone ou un port dans la liste.') };
        if (!dt) return { erreur: T('Indiquez quand : un mois, une saison ou des dates.') };
        if (dt.au < dt.du) return { erreur: T('La date d’arrivée vient avant celle du départ.') };
        if (!edition && dt.du < aujourdhui()) return { erreur: REFUS.annonce_passee };
        var enZone = function (x) { return x.k ? null : { k: x.z, n: String(x.n).slice(0, 80), la: Math.round(x.la * 1e4) / 1e4, lo: Math.round(x.lo * 1e4) / 1e4 }; };
        Object.assign(c, { depart_cle: z.k || null, zone_depart: enZone(z), arrivee_cle: za && za.k || null, zone_arrivee: za ? enZone(za) : null,
          periode: dt.periode, date_debut: dt.du, date_fin: dt.au, dates_souples: dt.periode !== 'dates', escales: [], caisse: {}, bateau_id: null, itineraire_id: null });
      }
      return { nouveau: nouveau, corps: Object.assign(c, { places: places, experience: f.experience.value, langues: languesChoisies(),
        texte: f.texte.value.trim(), langue: LG, regate: regate() ? f.regate.value : null, postes: regate() ? postesChoisis() : [],
        jauge_kg: pour === 'equipage-regate' && f.jauge_kg.value ? parseInt(f.jauge_kg.value, 10) : null }) };
    }
    function traduire(e) {
      var m = String((e && e.message) || '');
      for (var cle in REFUS) if (m.indexOf(cle) >= 0) return REFUS[cle];
      if (/quota_bateaux/.test(m)) return T('Cinq bateaux au plus dans Mes bateaux : choisissez-en un dans la liste.');
      if (e && (e.code === '23514' || /check constraint/.test(m))) return T('Une valeur sort des limites : vérifiez les dates (un an au plus), la caisse et les escales.');
      return sb.erreur(e);
    }
    // Le bateau saisi : une ligne de Mes bateaux (028), puis ses photos dans le dossier du membre (bucket « bateaux », 035).
    function creerBateau(b) {
      return sb.api('/rest/v1/flotte', { method: 'POST', corps: Object.assign({ membre_id: uid }, b), prefer: 'return=representation' }).then(function (rows) {
        var cree = rows[0], chemins = [];
        bateaux.push(cree); remplirBateaux(cree.id);
        return photos.reduce(function (suite, p) {
          return suite.then(function () {
            var chemin = uid + '/' + Date.now().toString(36) + Math.random().toString(36).slice(2, 8) + '.webp';
            return sb.api('/storage/v1/object/bateaux/' + chemin, { method: 'POST', corps: p.blob }).then(function () { chemins.push(chemin); });
          });
        }, Promise.resolve()).then(function () {
          photos = []; dessinerPhotos();
          return chemins.length ? sb.api('/rest/v1/flotte?id=eq.' + cree.id, { method: 'PATCH', corps: { photos: chemins } }) : null;
        }).then(function () { return cree.id; });
      });
    }
    var envoi = false;
    function envoyer() {
      if (envoi) return;
      var x = lire();
      if (x.erreur) { erreur(x.erreur); return; }
      erreur('');
      envoi = true;
      var bouton = sel('[data-publier]'); bouton.disabled = true;
      sb.rafraichir().then(function () {
        return x.nouveau ? creerBateau(x.nouveau).then(function (id) { x.corps.bateau_id = id; }) : null;
      }).then(function () {
        return edition
          ? sb.api('/rest/v1/annonces?id=eq.' + edition.id, { method: 'PATCH', corps: x.corps, prefer: 'return=representation' })
          : sb.api('/rest/v1/annonces', { method: 'POST', corps: Object.assign({ membre_id: uid }, x.corps), prefer: 'return=representation' });
      }).then(function (rows) {
        var a = Object.assign({}, x.corps, { id: rows[0].id });
        try { sessionStorage.removeItem('portolea.annonce'); } catch (e) { /* stockage refusé */ }
        normaliser(I, a);
        sel('[data-voir]').href = lien(a);
        if (!edition) partager(a);
        montrer('publiee');
        window.scrollTo(0, 0);
        P.suivre('annonce_publiee', { sens: x.corps.sens, pour: pour });
      }, function (e) { erreur(traduire(e)); }).then(function () { envoi = false; bouton.disabled = false; });
    }
    function brouillon() {
      try { sessionStorage.setItem('portolea.annonce', JSON.stringify({ pour: pour, texte: form.elements.texte.value === texteAuto ? '' : form.elements.texte.value, escales: escales })); } catch (e) { /* stockage refusé */ }
    }

    form.addEventListener('submit', function (e) { e.preventDefault(); envoyer(); });
    form.addEventListener('input', function (e) {
      if (e.target.name === 'texte') { sel('[data-compteur]').textContent = String(e.target.value.length); brouillon(); return; }
      if (e.target.name === 'poste_m' || e.target.name === 'date_debut' || e.target.name === 'date_fin') total();
      if (e.target.name !== 'post') rediger(false);
      brouillon();
    });
    form.addEventListener('change', function (e) {
      var n = e.target.name;
      if (n === 'quand') montrerQuand();
      if (n === 'devise') total();
      if (n === 'bateau_id') choisirBateau();
      if (n === 'itineraire_id') remplirDepuisItineraire(itineraires.filter(function (it) { return it.id === e.target.value; })[0]);
      if ((n === 'depart' || n === 'arrivee') && e.target.value.trim() && !lieu(e.target.value)) erreur(REFUS.lieu_inconnu);
      if ((n === 'z_depart' || n === 'z_arrivee') && e.target.value.trim() && !lieuOuZone(e.target.value)) erreur(T('Où embarquer, où aller : choisissez une île, une zone ou un port dans la liste.'));
      if (n === 'b_photos') {
        var fichiers = Array.prototype.slice.call(e.target.files || [], 0, Math.max(0, 5 - photos.length));
        e.target.value = '';
        Promise.all(fichiers.map(alleger)).then(function (blobs) {
          blobs.forEach(function (b) { photos.push({ blob: b, url: URL.createObjectURL(b) }); });
          dessinerPhotos();
          if (photos.length >= 5) erreur(T('Cinq photos au plus.')); else erreur('');
        }, function (x) { erreur(x.message); });
      }
      if (n !== 'texte' && n !== 'post' && n !== 'b_photos') rediger(false);
    });
    racine.addEventListener('click', function (e) {
      var fo = e.target.closest('[data-fournisseur]');
      if (fo) {
        if (fo.hasAttribute('data-bientot')) { dire(T('Ce mode de connexion arrive bientôt.')); return; }
        sessionStorage.setItem('portolea.retour', location.pathname + location.search);
        sb.connecter(fo.getAttribute('data-fournisseur'));
        return;
      }
      var io = e.target.closest('[data-import-ouvrir]');
      if (io) {
        var corps = sel('[data-import]');
        corps.hidden = !corps.hidden; io.setAttribute('aria-expanded', String(!corps.hidden));
        if (!corps.hidden) form.elements.post.focus();
        return;
      }
      if (e.target.closest('[data-rediger]')) { rediger(true); return; }
      if (e.target.closest('[data-lire-post]')) {   // D120 lot 4 : un post collé remplit le formulaire
        var lu = lirePost(form.elements.post.value, I.lieux, aujourdhui()), f = form.elements, rempli = [], dit = sel('[data-post-retour]');
        if (bateau()) {
          if (lu.depart) { f.depart.value = lu.depart.libelle; rempli.push(T('départ')); }
          if (lu.arrivee) { f.arrivee.value = lu.arrivee.libelle; rempli.push(T('arrivée')); }
          if (lu.debut) { f.date_debut.value = lu.debut; f.date_fin.value = lu.fin; rempli.push(T('dates')); }
        } else {
          if (lu.depart) { f.z_depart.value = lu.depart.libelle; rempli.push(T('départ')); }
          if (lu.arrivee && (!lu.depart || lu.arrivee.k !== lu.depart.k)) { f.z_arrivee.value = lu.arrivee.libelle; rempli.push(T('arrivée')); }
          if (lu.debut) { choisirQuand('dates'); f.q_du.value = lu.debut; f.q_au.value = lu.fin; rempli.push(T('dates')); }
        }
        if (lu.places) { f.places.value = lu.places; rempli.push(T('places')); }
        if (lu.texte) { f.texte.value = lu.texte; texteAuto = ''; sel('[data-compteur]').textContent = String(lu.texte.length); rempli.push(T('texte')); }
        dit.hidden = false;
        dit.className = 'n-alerte ' + (rempli.length > 1 ? 'n-alerte--succes' : 'n-alerte--attention');
        dit.textContent = (rempli.length ? T('Rempli : {champs}. Vérifiez chaque champ avant de publier.', { champs: rempli.join(', ') }) : T('Rien de reconnu : remplissez le formulaire à la main.'))
          + (lu.retires ? ' ' + T('{n} numéro(s), e-mail(s) ou lien(s) retiré(s) du texte.', { n: lu.retires }) : '');
        total();
        return;
      }
      if (e.target.closest('[data-escale-ajouter]')) {
        var champ = form.elements.escale, x = lieu(champ.value);
        if (!x) { erreur(REFUS.lieu_inconnu); return; }
        if (escales.length >= 20) { erreur(T('Vingt escales au plus.')); return; }
        escales.push({ k: x.k, n: x.n }); champ.value = ''; erreur(''); dessinerEscales(); rediger(false); brouillon();
        return;
      }
      var r = e.target.closest('[data-escale-retirer]');
      if (r) { escales.splice(+r.getAttribute('data-escale-retirer'), 1); dessinerEscales(); rediger(false); brouillon(); return; }
      var ph = e.target.closest('[data-photo-retirer]');
      if (ph) { var i = +ph.getAttribute('data-photo-retirer'); URL.revokeObjectURL(photos[i].url); photos.splice(i, 1); dessinerPhotos(); return; }
      if (e.target.closest('[data-poste-ajouter]')) { if (form.querySelectorAll('.q-poste').length < 8) ajouterPoste(); return; }
      var po = e.target.closest('[data-poste-retirer]');
      if (po) { var li = po.closest('.q-poste'); if (form.querySelectorAll('.q-poste').length > 1) li.remove(); else { li.querySelector('[name="poste_l"]').value = ''; li.querySelector('[name="poste_m"]').value = ''; } total(); rediger(false); }
    });

    // Que cherchez-vous ? Les cartes gardent les paramètres reçus (régate, port de départ) ; le marin pro mène aux missions.
    function choix() {
      racine.querySelectorAll('[data-pour]').forEach(function (a) {
        var v = a.getAttribute('data-pour');
        if (v === 'marin-pro') return;
        var q = new URLSearchParams(location.search); q.delete('pour'); q.delete('sens'); q.set('pour', v);
        a.href = location.pathname + '?' + q.toString();
      });
      montrer('choix');
    }
    function demarrer() {
      if (!pour && !params.get('id')) { choix(); return; }
      if (!URL_SB) { montrer('demo'); return; }
      if (!sb.session()) {
        montrer('connexion');
        fetch('/assets/avis.json').then(function (r) { return r.json(); }).then(function (ref) {
          sel('[data-fournisseurs-liste]').innerHTML = P.avisFormulaire ? P.avisFormulaire.fournisseurs(ref) : '';
        }, function () { sel('[data-fournisseurs-liste]').innerHTML = '<li class="t-petit">' + esc(T('Connexion indisponible hors ligne.')) + '</li>'; });
        return;
      }
      montrer('attente');
      sb.rafraichir().then(function (s) {
        uid = sb.sujet(s.access_token);
        return Promise.all([index(), sb.api('/rest/v1/profils?select=pseudo&id=eq.' + uid),
          sb.api('/rest/v1/flotte?select=id,nom,modele,type,longueur_m,par_defaut&membre_id=eq.' + uid + '&order=cree_le').catch(function () { return []; }),
          sb.api('/rest/v1/itineraires?select=id,titre,resultat,cree_le&auteur_id=eq.' + uid + '&order=cree_le.desc&limit=20').catch(function () { return []; }),
          params.get('id') ? sb.api('/rest/v1/annonces?select=*&id=eq.' + (+params.get('id'))) : Promise.resolve(null)]);
      }).then(function (r) {
        I = r[0];
        if (!r[1] || !r[1][0]) throw new Error('profil');
        bateaux = r[2] || []; itineraires = r[3] || [];
        remplirListe(I.lieux);
        remplirListe(I.tous, 'q-zones');
        saisons(aujourdhui()).forEach(function (s) { var o = document.createElement('option'); o.value = s.v; o.textContent = s.n; form.elements.saison.appendChild(o); });
        form.elements.mois.min = aujourdhui().slice(0, 7);
        if (!pour) pour = 'equipiers';
        appliquerPour();
        remplirBateaux();
        if (itineraires.length) {
          var si = form.elements.itineraire_id;
          itineraires.forEach(function (it) { var o = document.createElement('option'); o.value = it.id; o.textContent = it.titre; si.appendChild(o); });
          sel('[data-itineraires]').hidden = false;
        }
        if (params.get('regate')) remplirRegate(params.get('regate'));   // depuis la page d'une régate (lot 6)
        if (params.get('depart') && I.parCle[params.get('depart')]) form.elements[bateau() ? 'depart' : 'z_depart'].value = libelleDe(params.get('depart'));
        if (r[4]) {
          if (!r[4][0]) { erreur(T('Cette annonce n’est pas à vous, ou elle a été supprimée.')); }
          else { edition = r[4][0]; remplirEdition(edition); }
        } else if (params.get('itineraire')) {
          form.elements.itineraire_id.value = params.get('itineraire');
          remplirDepuisItineraire(itineraires.filter(function (it) { return it.id === params.get('itineraire'); })[0]);
        } else {
          try {
            var b = JSON.parse(sessionStorage.getItem('portolea.annonce') || 'null');
            if (b && b.pour === pour) { form.elements.texte.value = b.texte || ''; escales = b.escales || []; dessinerEscales(); }
          } catch (e) { /* brouillon illisible */ }
        }
        sel('[data-changer]').hidden = !!edition;
        montrerQuand();
        total();
        rediger(false);
        montrer('formulaire');
      }).catch(function (e) {
        if (e.message === 'anonyme' || e.statut === 401) { sb.oublier(); demarrer(); }
        else if (e.message === 'profil') { sessionStorage.setItem('portolea.retour', location.pathname + location.search); location.href = '/' + LG + '/compte/'; }
        else { montrer('demo'); sel('[data-etat="demo"] p').textContent = T('Formulaire indisponible hors ligne : réessayez une fois connecté à Internet.'); }
      });
    }
    demarrer();
  }

  /* ---- page d'une régate (lot 6) : bateaux qui cherchent, équipiers disponibles ---- */
  function vueRegate() {
    var id = racine.getAttribute('data-regate');
    if (!URL_SB) return;
    sb.api('/rest/v1/' + VUE + '?select=id,sens,depart_nom,arrivee_nom,depart_cle,arrivee_cle,date_debut,date_fin,zone_depart,zone_arrivee,periode,pro,places,postes,jauge_kg,auteur'
      + '&statut=eq.publiee&date_fin=gte.' + aujourdhui() + '&regate=eq.' + encodeURIComponent(id) + '&order=date_debut', { anonyme: true }).then(function (rows) {
      ['equipiers', 'embarquement'].forEach(function (s) {
        var ol = sel(s === 'equipiers' ? '[data-annonces-bateaux]' : '[data-annonces-equipiers]'), liste = rows.filter(function (a) { return a.sens === s; });
        liste.forEach(function (a) {
          var li = P.creer('li', 'q-annonce-ligne');
          li.innerHTML = '<h3 class="t-h3"><a href="' + esc(lien(a)) + '">' + esc(titre(a)) + '</a></h3><p class="t-petit">' + esc(periode(a)) + ' · '
            + esc(s === 'equipiers' ? (a.places > 1 ? T('{n} places libres', { n: a.places }) : T('1 place libre')) : (a.places > 1 ? T('{n} personnes', { n: a.places }) : T('1 personne')))
            + (postesTexte(a) ? ' · ' + esc(postesTexte(a)) : '') + '</p><p class="t-petit">' + esc(T('Par {pseudo}', { pseudo: a.auteur || T('un membre') })) + '</p>';
          ol.appendChild(li);
        });
        sel(s === 'equipiers' ? '[data-vide-bateaux]' : '[data-vide-equipiers]').hidden = liste.length > 0;
      });
    }, function () { sel('[data-vide-bateaux]').hidden = false; sel('[data-vide-equipiers]').hidden = false; });
  }

  /* ---- pages par trajet et par port de départ (lot 8) : la liste du jour remplace l'instantané de l'assemblage ---- */
  function vueTrajet() {
    var d = racine.getAttribute('data-depart'), r = racine.getAttribute('data-arrivee'), ol = sel('[data-annonces-trajet]');
    if (!URL_SB || !d) return;
    sb.api('/rest/v1/' + VUE + '?select=id,sens,depart_cle,depart_nom,arrivee_cle,arrivee_nom,date_debut,date_fin,zone_depart,zone_arrivee,periode,pro,places,statut&depart_cle=eq.'
      + encodeURIComponent(d) + (r ? '&arrivee_cle=eq.' + encodeURIComponent(r) : '') + '&order=date_debut&limit=100', { anonyme: true }).then(function (rows) {
      if (!rows.length) return;   // rien de neuf : l'instantané reste
      var jour = aujourdhui();
      rows.sort(function (a, b) { return (a.date_fin < jour) - (b.date_fin < jour) || (a.date_debut < b.date_debut ? -1 : 1); });
      ol.innerHTML = '';
      rows.forEach(function (a) {
        var li = P.creer('li', 'q-annonce-ligne'), passee = a.statut !== 'publiee' || a.date_fin < jour;
        li.innerHTML = '<p class="t-petit">' + esc(SENS[a.sens] + ' · ' + periode(a) + (passee ? ' · ' + T('passée') : '')) + '</p>'
          + '<h3 class="t-h3"><a href="' + esc(lien(a)) + '">' + esc(titre(a)) + '</a></h3>';
        ol.appendChild(li);
      });
    }, function () { /* l'instantané reste */ });
  }

  if (vue === 'liste') { vueListe(); equipiersDisponibles(); }
  else if (vue === 'trajet') vueTrajet();
  else if (vue === 'regate') vueRegate();
  else if (vue === 'membre') vueMembre();
  else if (vue === 'annonce') vueAnnonce();
  else if (vue === 'publier') vuePublier();
  P.bourse = P.bourse || {};
  P.bourse.lien = lien;
  // Lot 7 : missions.js (chargé après) reprend ces outils.
  P.bourse.outils = { index: index, remplirListe: remplirListe, slug: slug, montant: montant, signaler: signaler, montrer: montrer, aujourdhui: aujourdhui };
  P.bourse.lirePost = lirePost;
})();
