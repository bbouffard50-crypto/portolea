/* Portolea — fiche lieu : météo marine (etl/meteo.py), affichée à l'heure de l'escale.
   La section reste cachée sans prévision, ou si la prévision a plus de 72 h. */
(function () {
  'use strict';
  var page = document.querySelector('.s-page');
  if (!page) return;
  var LANGUE = document.documentElement.lang, EN = LANGUE !== 'fr';  // EN : toute autre langue que le français (heures en 05:00)
  var LOCALE = { en: 'en-GB', de: 'de-DE', es: 'es-ES', pl: 'pl-PL' }[LANGUE] || 'fr-FR';
  var T = LANGUE === 'de' ? {
    chapo: function (km, date, h) { return 'Auf See, ' + km + ' km vom Liegeplatz entfernt. Vorhersage vom ' + date + ' um ' + h + ', Ortszeit.'; },
    retard: 'Aktualisierung überfällig: neuere Vorhersage prüfen.', vers: '· gegen ', a: ' bis ', nds: 'kn',
    abrite: 'geschützter Sektor', nonAbrite: 'Schutz auf dieser Seite nicht bestätigt',
    roule: 'am Ankerplatz kann es rollen', calme: 'außerhalb der bekannten Schwell-Sektoren',
    vent: 'Wind', houle: 'Dünung', houleBas: 'Dünung', mer: 'See', eau: 'Wasser', heure: 'Zeit', air: 'Luft',
    sargasses: 'Sargassum', niveaux: ['gering', 'beobachten', 'mittel', 'hoch'], vu: 'Satellit, ', source: 'Anlandungsrisiko an der nächsten Küste, per Satellit beobachtet (NOAA/AOML). Keine Vorhersage.'
  } : LANGUE === 'es' ? {
    chapo: function (km, date, h) { return 'Mar adentro, a ' + km + ' km de la escala. Previsión del ' + date + ' a las ' + h + ', hora local.'; },
    retard: 'Actualización atrasada: consulte una previsión más reciente.', vers: '· hacia las ', a: ' a ', nds: 'kn',
    abrite: 'sector abrigado', nonAbrite: 'abrigo no confirmado por este lado',
    roule: 'puede haber balanceo en el fondeadero', calme: 'fuera de los sectores de balanceo conocidos',
    vent: 'Viento', houle: 'Mar de fondo', mer: 'Mar', eau: 'Agua', heure: 'Hora', air: 'Aire',
    sargasses: 'Sargazo', niveaux: ['bajo', 'a vigilar', 'medio', 'alto'], vu: 'satélite, ', source: 'Riesgo de varamiento en la costa más cercana, observado por satélite (NOAA/AOML). No es una previsión.'
  } : LANGUE === 'pl' ? {
    chapo: function (km, date, h) { return 'Na morzu, ' + km + ' km od miejsca postoju. Prognoza z ' + date + ', godz. ' + h + ' czasu lokalnego.'; },
    retard: 'Aktualizacja opóźniona: sprawdź nowszą prognozę.', vers: '· około ', a: ' do ', nds: 'kn',
    abrite: 'sektor osłonięty', nonAbrite: 'osłona z tej strony niepotwierdzona',
    roule: 'kotwicowisko może być rozkołysane', calme: 'poza znanymi sektorami rozkołysu',
    vent: 'Wiatr', houle: 'Martwa fala', mer: 'Morze', eau: 'Woda', heure: 'Godzina', air: 'Powietrze',
    sargasses: 'Sargasy', niveaux: ['niskie', 'do obserwacji', 'średnie', 'wysokie'], vu: 'satelita, ', source: 'Ryzyko wyrzucenia na najbliższy brzeg, obserwowane z satelity (NOAA/AOML). To nie prognoza.'
  } : LANGUE === 'en' ? {
    chapo: function (km, date, h) { return 'Offshore, ' + km + ' km from the anchorage. Forecast issued ' + date + ' at ' + h + ', local time.'; },
    retard: 'Update overdue: check a more recent forecast.', vers: '· around ', a: ' to ', nds: 'kn',
    abrite: 'sheltered sector', nonAbrite: 'shelter not confirmed on this side',
    roule: 'the anchorage may roll', calme: 'outside known rolly sectors',
    vent: 'Wind', houle: 'Swell', mer: 'Sea', eau: 'Water', heure: 'Time', air: 'Air',
    sargasses: 'Sargassum', niveaux: ['low', 'watch', 'medium', 'high'], vu: 'satellite, ', source: 'Risk of strandings on the nearest coast, observed by satellite (NOAA/AOML). Not a forecast.'
  } : {
    chapo: function (km, date, h) { return 'Au large, à ' + km + ' km de l’escale. Prévision du ' + date + ' à ' + h + ', heure locale.'; },
    retard: 'Mise à jour en retard : vérifiez une prévision plus récente.', vers: '· vers ', a: ' à ', nds: 'nds',
    abrite: 'secteur abrité', nonAbrite: 'abri non confirmé de ce côté',
    roule: 'le mouillage peut rouler', calme: 'hors des secteurs rouleurs connus',
    vent: 'Vent', houle: 'Houle', mer: 'Mer', eau: 'Eau', heure: 'Heure', air: 'Air',
    sargasses: 'Sargasses', niveaux: ['faible', 'à surveiller', 'moyen', 'fort'], vu: 'satellite, ', source: 'Risque d’échouage sur la côte la plus proche, observé par satellite (NOAA/AOML). Pas une prévision.'
  };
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
    var heure = new Intl.DateTimeFormat(LOCALE, EN ? { timeZone: fuseau, hour: '2-digit', minute: '2-digit' } : { timeZone: fuseau, hour: 'numeric' });
    var jour = new Intl.DateTimeFormat(LOCALE, { timeZone: fuseau, weekday: 'long', day: 'numeric', month: 'long' });
    var cle = new Intl.DateTimeFormat('en-CA', { timeZone: fuseau, year: 'numeric', month: '2-digit', day: '2-digit' });

    section.querySelector('[data-meteo-chapo]').textContent = T.chapo(p.distance_km, jour.format(produite).replace(/^\S+,? /, ''), heure.format(produite));
    if (age > 18) {
      section.querySelector('[data-meteo-retard]').appendChild(el('p', 'n-badge n-badge--alerte', T.retard));
    }

    var premier = pas[0];
    // Le vent prévu face aux secteurs abrités, la houle prévue face aux secteurs rouleurs (attributs des fiches).
    var abri = section.getAttribute('data-abri'), houleDe = section.getAttribute('data-houle-de');
    var croise = section.querySelector('[data-meteo-abri]');
    if (abri) {
      var v = secteur(premier.dir), ok = abri.split(';').indexOf(v) >= 0;
      croise.appendChild(el('span', 'n-badge n-badge--' + (ok ? 'succes' : 'alerte'), T.vent + ' ' + afficher(v) + ' · ' + (ok ? T.abrite : T.nonAbrite)));
    }
    if (houleDe && premier.houle != null) {
      var h = secteur(premier.hdir), roule = houleDe.split(';').indexOf(h) >= 0;
      croise.appendChild(el('span', 'n-badge n-badge--' + (roule ? 'alerte' : 'succes'), T.houle + ' ' + afficher(h) + ' · ' + (roule ? T.roule : T.calme)));
    }
    croise.hidden = !croise.childNodes.length;
    var resume = section.querySelector('[data-meteo-maintenant]');
    section.querySelector('[data-meteo-heure]').textContent = T.vers + heure.format(premier.t);
    [[T.vent, ventTexte(premier)], [T.houle, houleTexte(premier)], [T.mer, metres(premier.mer)],
      [T.eau, degres(p.eau)]].forEach(function (c) {
      var bloc = el('div');
      bloc.appendChild(el('dt', '', c[0]));
      bloc.appendChild(el('dd', '', c[1]));
      resume.appendChild(bloc);
    });
    // Sargasses (etl/sargasses.py) : constat satellite de la veille, retiré au-delà de 3 jours (D104).
    var sg = p.sargasses;
    if (sg && T.niveaux[sg.niveau] && (maintenant - new Date(sg.observe + 'T12:00:00Z').getTime()) / 86400000 < 3) {
      var cellule = el('div', 'l-meteo__sargasses');
      cellule.title = T.source;
      cellule.appendChild(el('dt', '', T.sargasses));
      var dd = el('dd');
      dd.appendChild(el('span', ['n-badge n-badge--succes', 'n-badge', 'n-badge n-badge--alerte', 'n-badge n-badge--danger'][sg.niveau], T.niveaux[sg.niveau]));
      dd.appendChild(el('small', '', ' ' + T.vu + new Intl.DateTimeFormat(LOCALE, { day: 'numeric', month: 'short', timeZone: 'UTC' }).format(new Date(sg.observe + 'T12:00:00Z'))));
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
      var nom = jour.format(liste[0].t);
      titre.appendChild(el('span', 'l-meteo__date', nom.charAt(0).toUpperCase() + nom.slice(1)));
      titre.appendChild(el('span', 'l-meteo__bref', bref(liste)));
      details.appendChild(titre);
      var table = el('table', 'l-meteo__table');
      var tete = el('tr');
      [T.heure, T.vent, T.houle, T.mer, T.air].forEach(function (t) { var th = el('th', '', t); th.scope = 'col'; tete.appendChild(th); });
      table.appendChild(el('thead')).appendChild(tete);
      var corps = table.appendChild(el('tbody'));
      liste.forEach(function (x) {
        var ligne = el('tr');
        var h = el('th', '', heure.format(x.t));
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

  function el(tag, classe, texte) {
    var n = document.createElement(tag);
    if (classe) n.className = classe;
    if (texte != null) n.textContent = texte;
    return n;
  }

  function nombre(x, n) { return x.toLocaleString(LOCALE, { minimumFractionDigits: n, maximumFractionDigits: n }); }
  function metres(x) { return x == null ? '—' : nombre(x, 1) + ' m'; }
  function degres(x) { return x == null ? '—' : nombre(x, Math.round(x) === x ? 0 : 1) + ' °C'; }
  function secteur(d) { return ['N', 'NE', 'E', 'SE', 'S', 'SO', 'O', 'NO'][Math.round(d / 45) % 8]; }
  function cardinal(d) { return ['N', 'NNE', 'NE', 'ENE', 'E', 'ESE', 'SE', 'SSE', 'S', 'SSO', 'SO', 'OSO', 'O', 'ONO', 'NO', 'NNO'][Math.round(d / 22.5) % 16]; }
  // Les secteurs restent en français (N, SO, O…) pour être comparés aux attributs des fiches ; seul l'affichage change.
  function afficher(c) {
    if (LANGUE === 'de') return c.replace(/[EO]/g, function (x) { return x === 'E' ? 'O' : 'W'; });  // Ost, West
    return LANGUE === 'en' || LANGUE === 'pl' ? c.replace(/O/g, 'W') : c;  // l'espagnol garde O (oeste)
  }
  function ventTexte(x) { return x.kt + ' ' + T.nds + ' ' + afficher(cardinal(x.dir)); }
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
    var texte = T.vent + ' ' + (min === max ? min : min + T.a + max) + ' ' + T.nds;
    if (houles.length) {
      var hmin = Math.min.apply(null, houles), hmax = Math.max.apply(null, houles);
      texte += ' · ' + (T.houleBas || T.houle.toLowerCase()) + ' ' + (hmin === hmax ? metres(hmin) : nombre(hmin, 1) + T.a + metres(hmax));
    }
    return texte;
  }
})();
