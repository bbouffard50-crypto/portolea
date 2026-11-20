/* Nootic — accueil : onglets, recherche, itinéraire, animation de la carte. Sans dépendance. */
(function () {
  'use strict';
  var page = document.querySelector('.s-page');
  if (!page) return;
  page.classList.add('js');

  var SVG = 'http://www.w3.org/2000/svg';
  var RAYON_TERRE = 3440.065; // milles marins
  var VITESSE = 5;            // nœuds, pour estimer une durée
  var COULOIR = 5;            // milles de part et d'autre de la route directe
  var apercu = page.hasAttribute('data-apercu');
  var message = page.querySelector('.s-message');
  var minuterie;

  function dire(texte) {
    message.textContent = texte;
    message.hidden = false;
    clearTimeout(minuterie);
    minuterie = setTimeout(function () { message.hidden = true; }, 4500);
  }
  function aller(url) {
    if (apercu) dire('Cette page reste à construire : ' + url);
    else window.location.href = url;
  }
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

  // Aperçu : les pages liées n'existent pas encore.
  if (apercu) {
    page.addEventListener('click', function (e) {
      var lien = e.target.closest('a[href^="/"]');
      if (lien) { e.preventDefault(); dire('Cette page reste à construire : ' + lien.getAttribute('href')); }
    });
  }

  // ---------- Onglets ----------
  var onglets = [].slice.call(page.querySelectorAll('.h-onglet'));
  function choisir(onglet, focus) {
    onglets.forEach(function (o) {
      var actif = o === onglet;
      o.setAttribute('aria-selected', String(actif));
      o.tabIndex = actif ? 0 : -1;
      document.getElementById(o.getAttribute('aria-controls')).hidden = !actif;
    });
    if (focus) onglet.focus();
  }
  onglets.forEach(function (o, i) {
    o.addEventListener('click', function () { choisir(o); });
    o.addEventListener('keydown', function (e) {
      if (e.key !== 'ArrowRight' && e.key !== 'ArrowLeft') return;
      e.preventDefault();
      choisir(onglets[(i + (e.key === 'ArrowRight' ? 1 : onglets.length - 1)) % onglets.length], true);
    });
  });
  if (onglets.length) choisir(onglets[0]);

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

  // ---------- Chercher un lieu ----------
  var q = document.getElementById('q');
  var formulaire = page.querySelector('.h-recherche');
  if (q && formulaire) {
    suggestions(q, { surChoix: function (x) { aller(x.u); } });
    formulaire.addEventListener('submit', function (e) {
      var texte = q.value.trim();
      if (!texte) { e.preventDefault(); q.focus(); return; }
      if (apercu) { e.preventDefault(); aller(formulaire.getAttribute('action') + '?q=' + encodeURIComponent(texte)); }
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

  // ---------- Animation de la carte : pause, reprise, rejouer ----------
  var carte = page.querySelector('.h-carte');
  var bouton = carte && carte.querySelector('.h-carte__bouton');
  var bateau = carte && carte.querySelector('.h-bateau');
  var LIBELLES = { lecture: 'Mettre l’animation en pause', pause: 'Reprendre l’animation', fin: 'Rejouer l’animation' };
  if (bouton && bateau && window.matchMedia('(prefers-reduced-motion: no-preference)').matches) {
    var etat = 'lecture';
    var montrer = function () {
      bouton.setAttribute('data-etat', etat);
      bouton.setAttribute('aria-label', LIBELLES[etat]);
      carte.classList.toggle('est-en-pause', etat === 'pause');
    };
    bouton.hidden = false;
    montrer();
    bateau.addEventListener('animationend', function () { etat = 'fin'; montrer(); });
    bouton.addEventListener('click', function () {
      if (etat === 'fin') {
        carte.classList.add('sans-animation');
        void carte.offsetWidth; // relance les animations depuis le début
        carte.classList.remove('sans-animation');
        etat = 'lecture';
      } else {
        etat = etat === 'lecture' ? 'pause' : 'lecture';
      }
      montrer();
    });
    if ('IntersectionObserver' in window) {
      new IntersectionObserver(function (vues) {
        carte.classList.toggle('hors-champ', !vues[0].isIntersecting);
      }, { threshold: 0.4 }).observe(carte); // l'histoire commence quand la carte est assez visible
    }
  }
})();
