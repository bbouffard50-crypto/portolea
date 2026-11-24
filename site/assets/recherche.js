/* Nootic — recherche d'un lieu, commune à toutes les pages : index (chargé à la première saisie), suggestions,
   ouverture d'une fiche. L'accueil s'en sert (accueil.js) ; ailleurs, le champ de l'en-tête (D031). site.js d'abord. */
(function () {
  'use strict';
  var page = document.querySelector('.s-page');
  if (!page || !window.nootic) return;

  var SVG = 'http://www.w3.org/2000/svg';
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

  function aUneFiche(x) { return x.f === 1; }

  // Le formulaire d'un champ de recherche : la suggestion choisie s'ouvre ; « Entrée » ouvre la fiche la mieux classée.
  function relier(formulaire, champ) {
    suggestions(champ, { filtre: aUneFiche, surChoix: ouvrir });
    formulaire.addEventListener('submit', function (e) {
      e.preventDefault();
      var texte = champ.value.trim();
      if (!texte) { champ.focus(); return; }
      charger().then(function () {
        var premier = chercher(texte, aUneFiche)[0];
        if (premier) ouvrir(premier);
        else dire('Aucune fiche pour « ' + texte + ' » : essayez un autre nom.');
      });
    });
  }

  var entete = page.querySelector('[data-recherche-entete]');
  if (entete) relier(entete, entete.querySelector('input'));

  window.nootic.recherche = { charger: charger, chercher: chercher, suggestions: suggestions, ouvrir: ouvrir, relier: relier,
                              norme: norme };
})();
