/* Portolea — fiche lieu : météo marine (etl/meteo.py), affichée à l'heure de l'escale.
   La section reste cachée sans prévision, ou si la prévision a plus de 72 h. */
(function () {
  'use strict';
  var page = document.querySelector('.s-page');
  if (!page) return;
  var P = window.portolea, T = P.T, el = P.creer;
  var LANGUE = P.LANGUE, EN = LANGUE !== 'fr';  // EN : toute autre langue que le français (heures en 05:00)
  var NIVEAUX = [T('faible'), T('à surveiller'), T('moyen'), T('fort')];
  var meteo = page.querySelector('[data-meteo]');
  if (meteo) {
    var integree = meteo.querySelector('[data-meteo-donnees]');
    if (integree) afficherMeteo(meteo, JSON.parse(integree.textContent));
    else if (window.fetch) {
      fetch(meteo.getAttribute('data-meteo')).then(function (r) { return r.ok ? r.json() : null; })
        .then(function (p) { if (p) afficherMeteo(meteo, p); }).catch(function () {});
    }
  }


  function afficherMeteo(section, p) {
    var maintenant = Date.now();
    var produite = new Date(p.produite).getTime();
    var age = (maintenant - produite) / 3600000;
    if (!(age < 72)) return; // trop ancienne pour servir : la section reste cachée
    var pas = p.pas.map(function (l) { return { t: new Date(l[0] + ':00:00Z'), kt: l[1], dir: l[2], houle: l[3], periode: l[4], hdir: l[5], mer: l[6], air: l[7] }; })
      .filter(function (x) { return x.t.getTime() >= maintenant - 90 * 60000; });
    if (!pas.length) return;
    var fuseau = p.fuseau;
    function heure(t) { return P.date(t, EN ? { timeZone: fuseau, hour: '2-digit', minute: '2-digit', hourCycle: 'h23' } : { timeZone: fuseau, hour: 'numeric' }); }
    function jour(t) { return P.date(t, { timeZone: fuseau, weekday: 'long', day: 'numeric', month: 'long' }); }
    var cle = new Intl.DateTimeFormat('en-CA', { timeZone: fuseau, year: 'numeric', month: '2-digit', day: '2-digit' });

    section.querySelector('[data-meteo-chapo]').textContent = T('Au large, à {km} km de l’escale. Prévision du {date} à {h}, heure locale.', { km: p.distance_km, date: jour(produite).replace(/^\S+,? /, ''), h: heure(produite) });
    if (age > 18) {
      section.querySelector('[data-meteo-retard]').appendChild(el('p', 'n-badge n-badge--alerte', T('Mise à jour en retard : vérifiez une prévision plus récente.')));
    }

    var premier = pas[0];
    // Le vent prévu face aux secteurs abrités, la houle prévue face aux secteurs rouleurs (attributs des fiches).
    var abri = section.getAttribute('data-abri'), houleDe = section.getAttribute('data-houle-de');
    var croise = section.querySelector('[data-meteo-abri]');
    if (abri) {
      var v = secteur(premier.dir), ok = abri.split(';').indexOf(v) >= 0;
      croise.appendChild(el('span', 'n-badge n-badge--' + (ok ? 'succes' : 'alerte'), T('Vent {secteur}', { secteur: afficher(v) }) + ' · ' + (ok ? T('secteur abrité') : T('abri non confirmé de ce côté'))));
    }
    if (houleDe && premier.houle != null) {
      var h = secteur(premier.hdir), roule = houleDe.split(';').indexOf(h) >= 0;
      croise.appendChild(el('span', 'n-badge n-badge--' + (roule ? 'alerte' : 'succes'), T('Houle {secteur}', { secteur: afficher(h) }) + ' · ' + (roule ? T('le mouillage peut rouler') : T('hors des secteurs rouleurs connus'))));
    }
    croise.hidden = !croise.childNodes.length;
    var resume = section.querySelector('[data-meteo-maintenant]');
    section.querySelector('[data-meteo-heure]').textContent = T('· vers {h}', { h: heure(premier.t) });
    [[T('Vent'), ventTexte(premier)], [T('Houle'), houleTexte(premier)], [T('Mer'), metres(premier.mer)],
      [T('Eau'), degres(p.eau)]].forEach(function (c) {
      var bloc = el('div');
      bloc.appendChild(el('dt', '', c[0]));
      bloc.appendChild(el('dd', '', c[1]));
      resume.appendChild(bloc);
    });
    // Sargasses (etl/sargasses.py) : constat satellite de la veille, retiré au-delà de 3 jours (D104).
    var sg = p.sargasses;
    if (sg && NIVEAUX[sg.niveau] && (maintenant - new Date(sg.observe + 'T12:00:00Z').getTime()) / 86400000 < 3) {
      var cellule = el('div', 'l-meteo__sargasses');
      cellule.title = T('Risque d’échouage sur la côte la plus proche, observé par satellite (NOAA/AOML). Pas une prévision.');
      cellule.appendChild(el('dt', '', T('Sargasses')));
      var dd = el('dd');
      dd.appendChild(el('span', ['n-badge n-badge--succes', 'n-badge', 'n-badge n-badge--alerte', 'n-badge n-badge--danger'][sg.niveau], NIVEAUX[sg.niveau]));
      dd.appendChild(el('small', '', ' ' + T('satellite, {date}', { date: P.date(sg.observe, { day: 'numeric', month: 'short' }) })));
      cellule.appendChild(dd);
      resume.appendChild(cellule);
    }

    var jours = [], parJour = {};
    pas.forEach(function (x) {
      var k = cle.format(x.t);
      if (!parJour[k]) { parJour[k] = []; jours.push(k); }
      parJour[k].push(x);
    });
    var conteneur = section.querySelector('[data-meteo-jours]');
    jours.forEach(function (k, i) {
      var liste = parJour[k];
      var details = el('details', 'l-meteo__jour');
      var titre = el('summary');
      var nom = jour(liste[0].t);
      titre.appendChild(el('span', 'l-meteo__date', nom.charAt(0).toUpperCase() + nom.slice(1)));
      titre.appendChild(el('span', 'l-meteo__bref', bref(liste)));
      details.appendChild(titre);
      var table = el('table', 'l-meteo__table');
      var tete = el('tr');
      [T('Heure'), T('Vent'), T('Houle'), T('Mer'), T('Air')].forEach(function (t) { var th = el('th', '', t); th.scope = 'col'; tete.appendChild(th); });
      table.appendChild(el('thead')).appendChild(tete);
      var corps = table.appendChild(el('tbody'));
      liste.forEach(function (x) {
        var ligne = el('tr');
        var h = el('th', '', heure(x.t));
        h.scope = 'row';
        ligne.appendChild(h);
        var v = el('td');
        v.appendChild(fleche(x.dir));
        v.appendChild(document.createTextNode(ventTexte(x)));
        ligne.appendChild(v);
        var o = el('td');
        if (x.houle != null) o.appendChild(fleche(x.hdir));
        o.appendChild(document.createTextNode(houleTexte(x)));
        ligne.appendChild(o);
        ligne.appendChild(el('td', '', metres(x.mer)));
        ligne.appendChild(el('td', '', degres(x.air)));
        corps.appendChild(ligne);
      });
      var defile = el('div', 'l-meteo__defile');
      defile.appendChild(table);
      details.appendChild(defile);
      conteneur.appendChild(details);
    });
    section.hidden = false;
  }

  function nombre(x, n) { return x.toLocaleString(LANGUE, { minimumFractionDigits: n, maximumFractionDigits: n }); }
  function metres(x) { return x == null ? '—' : nombre(x, 1) + ' m'; }
  function degres(x) { return x == null ? '—' : nombre(x, Math.round(x) === x ? 0 : 1) + ' °C'; }
  function secteur(d) { return ['N', 'NE', 'E', 'SE', 'S', 'SO', 'O', 'NO'][Math.round(d / 45) % 8]; }
  function cardinal(d) { return ['N', 'NNE', 'NE', 'ENE', 'E', 'ESE', 'SE', 'SSE', 'S', 'SSO', 'SO', 'OSO', 'O', 'ONO', 'NO', 'NNO'][Math.round(d / 22.5) % 16]; }
  // Les secteurs restent en français (N, SO, O…) pour être comparés aux attributs des fiches ; seul l'affichage change.
  function afficher(c) {
    if (LANGUE === 'de') return c.replace(/[EO]/g, function (x) { return x === 'E' ? 'O' : 'W'; });  // Ost, West
    return LANGUE === 'en' || LANGUE === 'pl' ? c.replace(/O/g, 'W') : c;  // l'espagnol garde O (oeste)
  }
  function ventTexte(x) { return T('{kt} nds {dir}', { kt: x.kt, dir: afficher(cardinal(x.dir)) }); }
  function houleTexte(x) { return x.houle == null ? '—' : metres(x.houle) + ' · ' + x.periode + ' s ' + afficher(cardinal(x.hdir)); }

  // Flèche dans le sens où vont le vent ou la houle (la direction donnée est celle d'où ils viennent).
  function fleche(d) {
    var f = el('span', 'l-meteo__fleche', '↓');
    f.setAttribute('aria-hidden', 'true');
    f.style.transform = 'rotate(' + d + 'deg)';
    return f;
  }

  function bref(liste) {
    var vents = liste.map(function (x) { return x.kt; });
    var houles = liste.map(function (x) { return x.houle; }).filter(function (x) { return x != null; });
    var min = Math.min.apply(null, vents), max = Math.max.apply(null, vents);
    var texte = T('Vent {vent} nds', { vent: min === max ? min : T('{min} à {max}', { min: min, max: max }) });
    if (houles.length) {
      var hmin = Math.min.apply(null, houles), hmax = Math.max.apply(null, houles);
      texte += ' · ' + T('houle {houle}', { houle: hmin === hmax ? metres(hmin) : T('{min} à {max}', { min: nombre(hmin, 1), max: metres(hmax) }) });
    }
    return texte;
  }
})();
