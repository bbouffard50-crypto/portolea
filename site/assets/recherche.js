/* Portolea — recherche, commune à toutes les pages : index (chargé à la première saisie), suggestions, page de résultats.
   Noms des îles dans toutes les langues (clé « a » de l'index), synonymes, fautes de frappe, usages et services des fiches,
   coordonnées, lieux autour de soi, recherches récentes, recherches sans résultat comptées (D035).
   L'accueil s'en sert (accueil.js) ; ailleurs, le champ de l'en-tête (D031) ; /fr/recherche/ affiche les résultats. site.js d'abord. */
(function () {
  'use strict';
  var page = document.querySelector('.s-page');
  if (!page || !window.portolea) return;

  var SVG = 'http://www.w3.org/2000/svg';
  var apercu = window.portolea.apercu;
  var dire = window.portolea.dire;
  var aller = window.portolea.aller;
  var LANGUE = (document.documentElement.lang || 'fr').slice(0, 2);
  // Textes de l'interface par langue : le site est en français pour l'instant, les autres langues s'ajoutent ici.
  var TEXTES = {
    fr: {
      suggestions: 'Suggestions', recentes: 'Recherches récentes', phares: 'Destinations phares', effacer: 'Effacer',
      aucun: 'Aucun lieu à ce nom. Essayez une île ou une baie.', autour: 'Autour de moi',
      autourDetail: 'Les escales les plus proches de votre position', autourTitre: 'Autour de vous', pres: 'Près de {q}',
      milles: '{n} M', position: 'Position indisponible : autorisez la localisation ou saisissez des coordonnées.',
      introuvable: 'Aucune fiche pour « {q} » : essayez un autre nom.',
      apercu: '« {q} » trouvé : la page s’ouvre sur le site complet, cet aperçu ne contient que l’accueil.',
      resultats: ['Aucun résultat', '1 résultat', '{n} résultats'], pour: '{compte} pour « {q} »', note: 'Portolea score',
      top: 'Top mouillage', tops: 'Les mouillages les mieux notés'
    }
  };
  var T = TEXTES[LANGUE] || TEXTES.fr;
  function dit(modele, valeurs) {
    return modele.replace(/\{(\w+)\}/g, function (_, k) { return valeurs[k]; });
  }
  function nombre(n, decimales) { return n.toLocaleString(LANGUE, { maximumFractionDigits: decimales }); }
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

  // ---------- Mots : synonymes et usages, communs à toutes les langues ----------
  // Mots génériques ramenés à une forme commune des deux côtés (nom et saisie) : « Saint Lucia » trouve Sainte-Lucie,
  // « Bahía » une baie, « anchorage » les mouillages. Une ligne par sens, une colonne par langue (fr, en, es, nl, de, it).
  var SYNONYMES = {};
  [
    'saint sainte saints st ste san santa santo sint sao',
    'ile iles isle island islands isla islas eiland eilanden insel inseln isola isole',
    'ilet ilets ilot ilots islet islets islote islotes',
    'cay cays caye cayes key keys cayo cayos',
    'baie baies bay bays bahia baai bucht baia',
    'anse anses cove coves ensenada caleta',
    'pointe pte point punta punt',
    'port ports harbour harbor havre haven puerto porto hafen',
    'plage plages beach beaches playa strand spiaggia',
    'recif recifs reef reefs arrecife rif riff',
    'lagon lagoon laguna lagune',
    'mont morne mount mt monte',
    'rocher roche rock rocks roca',
    'grand grande great gran groot',
    'petit petite little pequeno pequena klein',
    'nord north norte noord',
    'sud south zuid',
    'est east este oost',
    'ouest west oeste',
    'mouillage mouillages anchorage anchorages fondeadero',
    'bouee bouees mooring moorings buoy buoys boya boyas',
    'chantier chantiers boatyard shipyard astillero varadero',
    'pays country pais'
  ].forEach(function (ligne) {
    var m = ligne.split(' ');
    m.forEach(function (x) { SYNONYMES[x] = m[0]; });
  });
  // Usages adaptés et services des fiches (clé « g » de l'index), retrouvés par ces mots : « snorkeling martinique », « gazole ».
  var USAGES = {
    nuit: 'nuit nuitee dormir night overnight sleep',
    midi: 'midi dejeuner baignade lunch swim swimming',
    famille: 'famille enfants family kids children',
    snorkeling: 'snorkeling snorkel plongee plonger palmes masque tuba diving dive',
    technique: 'technique avitaillement reparation entretien technical provisioning repair',
    sauvage: 'sauvage calme isole tranquille wild quiet secluded remote',
    escale: 'escale etape stopover marina',
    base: 'base depart embarquement charter location departure',
    budget: 'budget economique cheap',
    cyclonique: 'cyclone cyclonique hivernage hurricane',
    essence: 'essence carburant petrol gasoline fuel',
    gazole: 'gazole gasoil diesel carburant fuel',
    eau: 'eau water',
    douches: 'douche douches shower showers',
    toilettes: 'toilettes wc toilets',
    entree: 'clearance douane immigration entree customs entry'
  };

  function norme(texte) {
    return texte.normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/[’'\-]/g, ' ').toLowerCase();
  }
  function mots(texte) {
    return norme(texte).split(/[^a-z0-9]+/).filter(Boolean).map(function (m) { return SYNONYMES[m] || m; });
  }
  Object.keys(USAGES).forEach(function (cle) { USAGES[cle] = mots(USAGES[cle]); });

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

  function charger() {
    if (index) return Promise.resolve(index);
    if (!attente) {
      attente = (window.PORTOLEA_INDEX ? Promise.resolve(window.PORTOLEA_INDEX)
        : fetch(page.getAttribute('data-index')).then(function (r) { return r.json(); }))
        .then(function (lieux) {
          // Les autres noms d'une zone valent aussi pour ce qu'elle contient : « anchorage grenada » trouve les mouillages de Grenade.
          var autresNoms = {};
          lieux.forEach(function (x) {
            if (x.t === 'zone' && x.a) autresNoms[norme(x.n)] = (autresNoms[norme(x.n)] || []).concat(x.a);
          });
          lieux.forEach(function (x) {
            var ou = (x.s.split(' · ')[1] || '').split(', ').reduce(function (l, z) { return l.concat(autresNoms[norme(z)] || []); }, []);
            x.cle = norme(x.n);
            x.alias = (x.a || []).map(norme);
            x.mots = (x.a || []).reduce(function (liste, a) { return liste.concat(mots(a)); }, mots(x.n));
            x.autres = ou.reduce(function (liste, nom) { return liste.concat(mots(nom)); }, mots(x.s));
            (x.g || []).forEach(function (g) { x.autres = x.autres.concat(USAGES[g] || []); });
          });
          index = lieux;
          return index;
        });
    }
    return attente;
  }

  // ---------- Fautes de frappe ----------
  // Distance d'édition : lettre ajoutée, oubliée, changée, ou deux lettres voisines inversées.
  function distance(a, b) {
    var avant = [], ligne = [], i, j;
    for (j = 0; j <= b.length; j++) ligne[j] = j;
    for (i = 1; i <= a.length; i++) {
      var prec = avant;
      avant = ligne;
      ligne = [i];
      for (j = 1; j <= b.length; j++) {
        ligne[j] = Math.min(avant[j] + 1, ligne[j - 1] + 1, avant[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
        if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) ligne[j] = Math.min(ligne[j], prec[j - 2] + 1);
      }
    }
    return ligne[b.length];
  }
  function tolere(mot) { return mot.length < 4 ? 0 : mot.length < 7 ? 1 : 2; } // fautes admises selon la longueur du mot
  // Fautes entre un mot saisi et un mot du nom ; le dernier mot saisi peut n'en être que le début (saisie en cours).
  function ecart(saisi, mot, debut) {
    var t = tolere(saisi);
    var d = Math.abs(mot.length - saisi.length) <= t ? distance(saisi, mot) : t + 1;
    for (var k = saisi.length - 1; debut && k <= saisi.length + 1; k++) {
      if (k > 0 && k < mot.length) d = Math.min(d, distance(saisi, mot.slice(0, k)));
    }
    return d;
  }
  // Chaque mot saisi doit se retrouver, aux fautes près, dans le nom ou un autre nom, sinon dans la précision
  // (type, île, pays), les usages ou les services : [fautes, un mot pris hors des noms], ou null.
  function approche(saisis, x) {
    var fautes = 0, dehors = false;
    for (var i = 0; i < saisis.length; i++) {
      var s = saisis[i], debut = i === saisis.length - 1, t = tolere(s);
      var pres = function (min, mot) { return Math.min(min, ecart(s, mot, debut)); };
      var d = x.mots.reduce(pres, t + 1);
      if (d > t) {
        d = x.autres.reduce(pres, t + 1);
        if (d > t) return null;
        dehors = true;
      }
      fautes += d;
    }
    return [fautes, dehors];
  }
  function rangDans(cle, q) { // début du nom, début d'un mot, ailleurs ; -1 : absent
    var p = cle.indexOf(q);
    return p < 0 ? -1 : p === 0 ? 0 : cle.charAt(p - 1) === ' ' ? 1 : 2;
  }
  // À égalité : la zone qui compte le plus d'escales, le lieu le mieux noté, puis le nom le plus court.
  function poids(x) { return x.t === 'zone' ? (x.m || 0) + (x.po || 0) : x.q || 0; }

  function chercher(texte, filtre, combien) {
    var q = norme(texte).trim();
    if (q.length < 2) return [];
    var saisis = mots(texte);
    var trouves = [];
    index.forEach(function (x) {
      if (filtre && !filtre(x)) return;
      var rang = rangDans(x.cle, q);
      x.alias.forEach(function (a) { // un autre nom (« Grenada ») vient juste après le nom affiché
        var p = rangDans(a, q);
        if (p >= 0 && (rang < 0 || p + 1 < rang)) rang = Math.min(p + 1, 2);
      });
      if (rang < 0) {
        var a = saisis.length ? approche(saisis, x) : null;
        if (!a) return;
        rang = (a[1] ? 8 : 3) + a[0]; // mots des noms aux fautes près, puis lieux de l'île, du type ou de l'usage saisi
      }
      trouves.push({ x: x, score: rang * 10 + ORDRE[x.t] });
    });
    trouves.sort(function (a, b) { return a.score - b.score || poids(b.x) - poids(a.x) || a.x.n.length - b.x.n.length; });
    return trouves.slice(0, combien || 7).map(function (t) { return t.x; });
  }

  // Lettres du nom qui répondent à la saisie, à mettre en gras : [[début, fin]].
  function reperes(x, texte) {
    if (x.cle.length !== x.n.length) return [];
    var q = norme(texte).trim(), p = x.cle.indexOf(q);
    if (p >= 0) return [[p, p + q.length]];
    var saisis = mots(texte), res = [], m, re = /[a-z0-9]+/g;
    while ((m = re.exec(x.cle))) {
      var mot = SYNONYMES[m[0]] || m[0];
      if (saisis.some(function (s, i) { return ecart(s, mot, i === saisis.length - 1) <= tolere(s); })) res.push([m.index, m.index + m[0].length]);
    }
    return res;
  }
  function nommer(el, x, texte) {
    var fin = 0;
    (texte ? reperes(x, texte) : []).forEach(function (r) {
      el.appendChild(document.createTextNode(x.n.slice(fin, r[0])));
      el.appendChild(creer('mark', null, x.n.slice(r[0], r[1])));
      fin = r[1];
    });
    el.appendChild(document.createTextNode(x.n.slice(fin)));
    return el;
  }
  // « Autour de moi » (Lucide locate-fixed) : dessinée ici plutôt qu'en symbole dans chaque page (budget de poids des fiches).
  function iconeLocaliser() {
    var s = icone('');
    s.removeChild(s.firstChild);
    [[2, 5, 12, 12], [19, 22, 12, 12], [12, 12, 2, 5], [12, 12, 19, 22]].forEach(function (l) {
      var trait = s.appendChild(document.createElementNS(SVG, 'line'));
      ['x1', 'x2', 'y1', 'y2'].forEach(function (a, i) { trait.setAttribute(a, l[i]); });
    });
    [7, 3].forEach(function (r) {
      var cercle = s.appendChild(document.createElementNS(SVG, 'circle'));
      cercle.setAttribute('cx', 12);
      cercle.setAttribute('cy', 12);
      cercle.setAttribute('r', r);
    });
    return s;
  }
  function signe(x) {
    var el = creer('span', 'h-option__signe');
    if (x.t === 'zone') el.appendChild(icone('map-pin'));
    else if (x.t === 'autour') el.appendChild(iconeLocaliser());
    else {
      var marque = creer('span', SIGNE[x.t][0]);
      if (SIGNE[x.t][1]) marque.appendChild(icone(SIGNE[x.t][1]));
      el.appendChild(marque);
    }
    return el;
  }

  // ---------- Coordonnées et position ----------
  // « 14.47, -61.08 », « 14,47 ; -61,08 », « 14°28.5'N 61°05'W », « N14 28.5 W061 05 », degrés, minutes, secondes.
  // Sans signe ni lettre, la latitude est nord et la longitude ouest (Antilles). {la, lo} ou null.
  function coordonnees(texte) {
    var t = texte.toUpperCase().replace(/(\d),(\d)/g, '$1.$2');
    if (!/^[\s\d.;,:°º'′"″NSEWO+\-]+$/.test(t)) return null;
    var groupes = [], g = { n: [], h: null, signe: 1 };
    function clore() { if (g.n.length) groupes.push(g); g = { n: [], h: null, signe: 1 }; }
    (t.match(/\d+(?:\.\d+)?|[NSEWO]|-/g) || []).forEach(function (j) {
      if (j === '-') { clore(); g.signe = -1; }
      else if (/[NSEWO]/.test(j)) {
        if (g.n.length && !g.h) { g.h = j; clore(); } // lettre après les chiffres
        else { clore(); g.h = j; }                   // lettre avant les chiffres
      } else g.n.push(parseFloat(j));
    });
    clore();
    if (groupes.length === 1 && groupes[0].n.length % 2 === 0 && groupes[0].n.length <= 6) { // « 14 28.5 61 05 »
      var n = groupes[0].n, moitie = n.length / 2;
      groupes = [{ n: n.slice(0, moitie), h: null, signe: 1 }, { n: n.slice(moitie), h: null, signe: 1 }];
    }
    if (groupes.length !== 2) return null;
    var v = groupes.map(function (g) {
      if (g.n.length > 3 || g.n.slice(1).some(function (x) { return x >= 60; })) return NaN;
      return (g.h === 'S' || g.h === 'W' || g.h === 'O' ? -1 : g.signe) * (g.n[0] + (g.n[1] || 0) / 60 + (g.n[2] || 0) / 3600);
    });
    if (/[EWO]/.test(groupes[0].h || '') && /[NS]/.test(groupes[1].h || '')) v.reverse(); // longitude d'abord
    else if (!groupes[1].h && groupes[1].signe > 0) v[1] = -v[1];
    if (!(Math.abs(v[0]) <= 90 && Math.abs(v[1]) <= 180)) return null;
    return { la: v[0], lo: v[1] };
  }
  function milles(a, b) {
    var rad = Math.PI / 180;
    var h = Math.pow(Math.sin((b.la - a.la) * rad / 2), 2)
      + Math.cos(a.la * rad) * Math.cos(b.la * rad) * Math.pow(Math.sin((b.lo - a.lo) * rad / 2), 2);
    return 2 * 3440.065 * Math.asin(Math.sqrt(h));
  }
  // Les lieux (ou, avec `zones`, les îles et pays) les plus proches d'une position : [{x, detail}].
  function proches(pos, filtre, combien, zones) {
    return index.filter(function (x) { return (!filtre || filtre(x)) && (zones ? x.ce : x.la !== undefined); })
      .map(function (x) { return { x: x, d: milles(pos, zones ? { la: x.ce[0], lo: x.ce[1] } : x) }; })
      .sort(function (a, b) { return a.d - b.d; }).slice(0, combien)
      .map(function (p) { return { x: p.x, detail: dit(T.milles, { n: nombre(p.d, p.d < 10 ? 1 : 0) }) + ' · ' + p.x.s }; });
  }
  function localiser(suite) {
    if (!navigator.geolocation) { dire(T.position); return; }
    navigator.geolocation.getCurrentPosition(function (p) { suite({ la: p.coords.latitude, lo: p.coords.longitude }); },
      function () { dire(T.position); }, { timeout: 10000, maximumAge: 300000 });
  }

  // ---------- Recherches récentes : adresses des dernières pages ouvertes, dans ce navigateur seulement ----------
  var RECENTES = 'portolea.recherches';
  function lire() {
    try { return JSON.parse(localStorage.getItem(RECENTES)) || []; } catch (e) { return []; }
  }
  function retenir(x) {
    var liste = [x.u].concat(lire().filter(function (u) { return u !== x.u; })).slice(0, 5);
    try { localStorage.setItem(RECENTES, JSON.stringify(liste)); } catch (e) { /* stockage refusé */ }
  }
  function oublier() {
    try { localStorage.removeItem(RECENTES); } catch (e) { /* stockage refusé */ }
  }
  function recentes(filtre) { // les pages disparues de l'index ne sont plus proposées
    return lire().map(function (u) {
      return index.filter(function (x) { return x.u === u && (!filtre || filtre(x)); })[0];
    }).filter(Boolean);
  }
  function phares(filtre) {
    return index.filter(function (x) { return x.ph && (!filtre || filtre(x)); }).sort(function (a, b) { return a.ph - b.ph; });
  }

  // ---------- Recherches sans résultat (D035) : le texte seul, ni cookie ni identifiant, sur le site en ligne ----------
  var signalees = {}, suivies = {};
  function signaler(texte) {
    var q = norme(texte).replace(/\s+/g, ' ').trim().slice(0, 60);
    if (q.length >= 3 && !suivies[q]) { suivies[q] = 1; window.portolea.suivre('recherche_sans_resultat', { terme: q }); }  // D078
    if (apercu || signalees[q] || q.length < 3 || !navigator.sendBeacon || coordonnees(texte)
        || /^$|^localhost$|^127\.|^\[::1\]$|\.localhost$|\.local$|\.test$/.test(location.hostname)) return;
    signalees[q] = 1;
    try {
      navigator.sendBeacon('/api/recherche-vide', new Blob([JSON.stringify({ q: q, l: LANGUE })], { type: 'application/json' }));
    } catch (e) { /* envoi refusé */ }
  }

  // ---------- Champ à suggestions ----------
  // options : filtre (lieux proposés), surChoix (lieu choisi), recentes (champ vide : autour de moi, dernières recherches).
  function suggestions(champ, options) {
    var boite = champ.closest('.h-combo');
    var liste = creer('ul', 'h-liste');
    var resultats = [];
    var actif = -1;
    var choisi = null;
    var minuterie = null;
    var AUTOUR = { t: 'autour', n: T.autour, s: T.autourDetail };
    liste.id = champ.id + '-liste';
    liste.setAttribute('role', 'listbox');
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
      var lignes = liste.querySelectorAll('[data-i]');
      [].forEach.call(lignes, function (li, k) { li.setAttribute('aria-selected', String(k === i)); });
      actif = i;
      if (i < 0) { champ.removeAttribute('aria-activedescendant'); return; }
      champ.setAttribute('aria-activedescendant', lignes[i].id);
      lignes[i].scrollIntoView({ block: 'nearest' });
    }
    function prendre(x) {
      if (x === AUTOUR) {
        localiser(function (pos) { remplir([{ titre: T.autourTitre }].concat(proches(pos, options.filtre, 7))); });
        return;
      }
      choisi = x;
      window.portolea.suivre('recherche_choix', { type_resultat: x.t, vers: x.u, position: resultats.indexOf(x) + 1, saisie: champ.value.trim().length });
      champ.value = x.n;
      fermer();
      if (options.surChoix) options.surChoix(x);
    }
    // Champ vide : autour de moi, puis les dernières recherches, à défaut les destinations phares.
    function propositions() {
      var deja = recentes(options.filtre);
      var o = navigator.geolocation ? [{ x: AUTOUR }] : [];
      o.push(deja.length ? { titre: T.recentes, effacer: true } : { titre: T.phares });
      return o.concat((deja.length ? deja : phares(options.filtre)).map(function (x) { return { x: x }; }));
    }
    function afficherSuggestions() {
      clearTimeout(minuterie);
      charger().then(function () {
        if (document.activeElement !== champ) return;
        var saisi = champ.value.trim(), pos = coordonnees(saisi);
        if (saisi.length >= 2 && pos) remplir([{ titre: dit(T.pres, { q: saisi }) }].concat(proches(pos, options.filtre, 7)));
        else if (saisi.length >= 2) {
          var trouves = chercher(saisi, options.filtre);
          remplir(trouves.map(function (x) { return { x: x }; }), saisi);
          if (!trouves.length) minuterie = setTimeout(function () { signaler(saisi); }, 2000);
        } else if (options.recentes) remplir(propositions());
        else fermer();
      });
    }
    // lignes : [{x, detail}] ou des titres {titre, effacer} ; `saisi` : le texte à mettre en gras dans les noms.
    function remplir(lignes, saisi) {
      resultats = [];
      liste.textContent = '';
      liste.setAttribute('aria-label', (lignes[0] && lignes[0].titre) || T.suggestions);
      lignes.forEach(function (l) {
        if (l.titre) {
          var tete = creer('li', 'h-liste__titre');
          tete.setAttribute('role', 'presentation');
          tete.appendChild(creer('span', null, l.titre));
          if (l.effacer) {
            var effacer = creer('button', 'h-liste__effacer', T.effacer);
            effacer.type = 'button';
            effacer.tabIndex = -1;
            tete.appendChild(effacer);
          }
          liste.appendChild(tete);
          return;
        }
        var x = l.x, li = creer('li', 'h-option'), texte = creer('span');
        li.id = liste.id + '-' + resultats.length;
        li.setAttribute('role', 'option');
        li.setAttribute('aria-selected', 'false');
        li.dataset.i = resultats.length;
        resultats.push(x);
        texte.appendChild(nommer(creer('span', 'h-option__nom'), x, saisi));
        texte.appendChild(creer('span', 'h-option__zone', l.detail || x.s));
        li.appendChild(signe(x));
        li.appendChild(texte);
        liste.appendChild(li);
      });
      if (!resultats.length) {
        var vide = creer('li', 'h-option h-option--vide', T.aucun);
        vide.setAttribute('role', 'option');
        vide.setAttribute('aria-disabled', 'true');
        liste.appendChild(vide);
      }
      actif = -1;
      liste.hidden = false;
      champ.setAttribute('aria-expanded', 'true');
    }

    champ.addEventListener('input', function () { choisi = null; afficherSuggestions(); });
    champ.addEventListener('focus', function () {
      charger();
      if (!choisi && (champ.value.trim().length >= 2 || options.recentes)) afficherSuggestions();
    });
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
      if (e.target.closest('.h-liste__effacer')) { oublier(); remplir(propositions()); return; }
      var li = e.target.closest('[data-i]');
      if (li) prendre(resultats[+li.dataset.i]);
    });
    // la liste ouverte après la demande de position (le champ a pu perdre le focus) se ferme au premier clic ailleurs
    document.addEventListener('click', function (e) { if (!boite.contains(e.target)) fermer(); });

    return {
      // le lieu choisi dans la liste, sinon celui dont le nom (ou un autre nom) est exactement le texte saisi
      lieu: function () {
        if (choisi || !index) return choisi;
        var saisi = norme(champ.value).trim();
        return index.filter(function (x) {
          return (x.cle === saisi || x.alias.indexOf(saisi) >= 0) && (!options.filtre || options.filtre(x));
        })[0] || null;
      }
    };
  }

  // L'aperçu ne contient que l'accueil : il dit que la page existe plutôt que « page à construire ».
  function ouvrir(x) {
    if (apercu) dire(dit(T.apercu, { q: x.n }));
    else aller(x.u);
  }
  function choisir(x) { retenir(x); ouvrir(x); }

  function aUneFiche(x) { return x.f === 1; }

  // Le formulaire d'un champ de recherche : la suggestion choisie s'ouvre ; « Entrée » ouvre le lieu dont le nom est
  // saisi en entier ou le seul trouvé, sinon la page de résultats (l'aperçu, qui n'en a pas, ouvre le mieux classé).
  function relier(formulaire, champ) {
    var champRelie = suggestions(champ, { filtre: aUneFiche, surChoix: choisir, recentes: true });
    formulaire.addEventListener('submit', function (e) {
      e.preventDefault();
      var saisi = champ.value.trim();
      if (!saisi) { champ.focus(); return; }
      charger().then(function () {
        var trouves = coordonnees(saisi) ? [] : chercher(saisi, aUneFiche);
        window.portolea.suivre('recherche', { terme: norme(saisi).slice(0, 60), nb_resultats: trouves.length });
        var exact = champRelie.lieu();
        if (exact || trouves.length === 1) choisir(exact || trouves[0]);
        else if (!apercu) aller(formulaire.getAttribute('action') + '?q=' + encodeURIComponent(saisi));
        else if (trouves.length) choisir(trouves[0]);
        else { signaler(saisi); dire(dit(T.introuvable, { q: saisi })); }
      });
    });
  }

  // ---------- Page de résultats : liste filtrée par type, ou lieux les plus proches d'une position ----------
  function resultats(racine) {
    var formulaire = racine.querySelector('form');
    var champ = formulaire.querySelector('input');
    var liste = racine.querySelector('.r-liste');
    var compte = racine.querySelector('.r-compte');
    var filtres = racine.querySelectorAll('[data-filtre]');
    var type = '', position = null, minuterie = null, attenteVide = null;
    champ.value = new URLSearchParams(location.search).get('q') || '';

    function garder(x) {
      if (type === 'top') return aUneFiche(x) && !!x.tp; // D045 : les mouillages qui portent le badge
      return aUneFiche(x) && (!type || x.t === type || (type === 'port' && x.t === 'chantier'));
    }
    function ligne(l, saisi) {
      var x = l.x, li = creer('li', 'r-ligne'), texte = creer('div'), lien = creer('a', 'r-ligne__nom');
      lien.href = x.u;
      lien.addEventListener('click', function () { retenir(x); });
      texte.appendChild(nommer(lien, x, saisi));
      texte.appendChild(creer('p', 'r-ligne__zone', l.detail || x.s));
      if (x.tp) texte.appendChild(creer('span', 'n-badge n-badge--top r-ligne__top', T.top));
      li.appendChild(signe(x));
      li.appendChild(texte);
      if (x.q) {
        var note = creer('span', 'r-ligne__note', nombre(x.q, 1));
        note.appendChild(creer('small', null, '/10'));
        note.title = T.note;
        li.appendChild(note);
      }
      return li;
    }
    function afficherResultats() {
      clearTimeout(attenteVide);
      charger().then(function () {
        var saisi = champ.value.trim(), pos = position || coordonnees(saisi), lignes;
        if (pos) lignes = proches(pos, garder, 30, type === 'zone');
        else if (saisi.length >= 2) lignes = chercher(saisi, garder, 60).map(function (x) { return { x: x }; });
        else if (type === 'top') lignes = index.filter(garder).sort(function (a, b) { return b.q - a.q; }).map(function (x) { return { x: x }; });
        else lignes = phares(garder).map(function (x) { return { x: x }; });
        liste.textContent = '';
        lignes.forEach(function (l) { liste.appendChild(ligne(l, pos ? '' : saisi)); });
        var n = dit(T.resultats[Math.min(lignes.length, 2)], { n: nombre(lignes.length, 0) });
        compte.textContent = position ? T.autourDetail : pos ? dit(T.pres, { q: saisi })
          : saisi.length >= 2 ? dit(T.pour, { compte: n, q: saisi }) : type === 'top' ? T.tops : T.phares;
        if (!lignes.length && !pos) attenteVide = setTimeout(function () { signaler(saisi); }, 2000); // saisie finie
        try { history.replaceState(null, '', saisi ? '?q=' + encodeURIComponent(saisi) : location.pathname); } catch (e) { /* aperçu */ }
      });
    }

    formulaire.addEventListener('submit', function (e) { e.preventDefault(); position = null; afficherResultats(); });
    champ.addEventListener('input', function () {
      position = null;
      clearTimeout(minuterie);
      minuterie = setTimeout(afficherResultats, 150);
    });
    [].forEach.call(filtres, function (bouton) {
      bouton.addEventListener('click', function () {
        type = bouton.getAttribute('data-filtre');
        [].forEach.call(filtres, function (b) { b.setAttribute('aria-pressed', String(b === bouton)); });
        afficherResultats();
      });
    });
    racine.querySelector('[data-autour]').addEventListener('click', function () {
      localiser(function (pos) { position = pos; champ.value = ''; afficherResultats(); });
    });
    afficherResultats();
  }

  var entete = page.querySelector('[data-recherche-entete]');
  if (entete) relier(entete, entete.querySelector('input'));
  var pageResultats = page.querySelector('[data-resultats]');
  if (pageResultats) resultats(pageResultats);

  window.portolea.recherche = { charger: charger, chercher: chercher, suggestions: suggestions, ouvrir: ouvrir, relier: relier,
                              norme: norme, coordonnees: coordonnees, proches: proches };
})();
