/* Portolea — marées (D118) : hauteur d'eau prédite à partir des constantes harmoniques d'un lieu (etl/marees.py, modèle
   EOT20), calculée dans le navigateur pour n'importe quelle date, sans serveur ni réseau.
   h(t) = z0 + Σ f·A·cos(V(t) + u − G) : A et G (amplitude en m, retard de phase en degrés, Greenwich) viennent du modèle ;
   V, f et u (argument astronomique et corrections nodales) suivent Schureman (1958), comme les annuaires de la NOAA.
   z0 : niveau moyen au-dessus du plus bas niveau prédit sur 19 ans, approximation du zéro des cartes.
   Sur la fiche, la section [data-maree] reçoit ses constantes et affiche pleines et basses mers sur trois jours. */
(function () {
  'use strict';
  var RAD = Math.PI / 180, H = 3600000;

  // Arguments en (T, s, h, p, p1) et décalage en degrés ; nœud lunaire N pour f et u.
  var ONDES = {
    M2: [2, -2, 2, 0, 0, 0, 'M2'], S2: [2, 0, 0, 0, 0, 0], N2: [2, -3, 2, 1, 0, 0, 'M2'], K2: [2, 0, 2, 0, 0, 0, 'K2'],
    '2N2': [2, -4, 2, 2, 0, 0, 'M2'], T2: [2, 0, -1, 0, 1, 0],
    O1: [1, -2, 1, 0, 0, 90, 'O1'], K1: [1, 0, 1, 0, 0, -90, 'K1'], P1: [1, 0, -1, 0, 0, 90], Q1: [1, -3, 1, 1, 0, 90, 'O1'],
    J1: [1, 1, 1, -1, 0, -90, 'J1'], S1: [1, 0, 0, 0, 0, 0],
    M4: [4, -4, 4, 0, 0, 0, 'M4'], Mm: [0, 1, 0, -1, 0, 0, 'Mm'], Mf: [0, 2, 0, 0, 0, 0, 'Mf'], Sa: [0, 0, 1, 0, 0, 0], Ssa: [0, 0, 2, 0, 0, 0]
  };

  function astro(ms) {
    var j = (ms - Date.UTC(2000, 0, 1, 12)) / 86400000;   // jours depuis J2000.0
    return {
      T: ((ms / 86400000) % 1) * 360 + 180,
      s: 218.3164477 + 13.17639648 * j, h: 280.4664567 + 0.98564736 * j, p: 83.3532465 + 0.11140353 * j,
      N: (125.0445479 - 0.05295377 * j) * RAD, p1: 282.9373 + 0.00004708 * j
    };
  }

  // Corrections nodales (f facteur, u degrés) selon la longitude du nœud lunaire.
  function nodal(type, N) {
    var c = Math.cos, s = Math.sin;
    switch (type) {
      case 'M2': return [1.0004 - 0.0373 * c(N) + 0.0002 * c(2 * N), -2.14 * s(N)];
      case 'M4': var m = nodal('M2', N); return [m[0] * m[0], 2 * m[1]];
      case 'K1': return [1.006 + 0.115 * c(N) - 0.0088 * c(2 * N) + 0.0006 * c(3 * N), -8.86 * s(N) + 0.68 * s(2 * N) - 0.07 * s(3 * N)];
      case 'O1': return [1.0089 + 0.1871 * c(N) - 0.0147 * c(2 * N) + 0.0014 * c(3 * N), 10.8 * s(N) - 1.34 * s(2 * N) + 0.19 * s(3 * N)];
      case 'K2': return [1.0241 + 0.2863 * c(N) + 0.0083 * c(2 * N) - 0.0015 * c(3 * N), -17.74 * s(N) + 0.68 * s(2 * N) - 0.04 * s(3 * N)];
      case 'J1': return [1.0129 + 0.1676 * c(N) - 0.017 * c(2 * N) + 0.0016 * c(3 * N), -12.94 * s(N) + 1.34 * s(2 * N) - 0.19 * s(3 * N)];
      case 'Mf': return [1.0429 + 0.4135 * c(N) - 0.004 * c(2 * N), -23.74 * s(N) + 2.68 * s(2 * N) - 0.38 * s(3 * N)];
      case 'Mm': return [1 - 0.13 * c(N) + 0.0013 * c(2 * N), 0];
      default: return [1, 0];
    }
  }

  /* {onde: [f·cos(V+u), f·sin(V+u)]} à l'instant `ms` : la part du calcul commune à tous les lieux. */
  function termes(ms) {
    var a = astro(ms), o = {};
    Object.keys(ONDES).forEach(function (k) {
      var d = ONDES[k], fu = nodal(d[6], a.N);
      var v = (d[0] * a.T + d[1] * a.s + d[2] * a.h + d[3] * a.p + d[4] * a.p1 + d[5] + fu[1]) * RAD;
      o[k] = [fu[0] * Math.cos(v), fu[0] * Math.sin(v)];
    });
    return o;
  }

  /* Hauteur en mètres au-dessus du zéro (z0 + marée) à l'instant `ms` ; `m` = { c: [[onde, A, G], …], z0 } ;
     cos(V + u − G) = cos(V + u)·cos G + sin(V + u)·sin G. `t` : termes(ms) déjà calculés (plusieurs lieux, même instant). */
  function hauteur(m, ms, t) {
    t = t || termes(ms);
    var h = m.z0 || 0;
    m.c.forEach(function (o) {
      var x = t[o[0]];
      if (x) h += o[1] * (x[0] * Math.cos(o[2] * RAD) + x[1] * Math.sin(o[2] * RAD));
    });
    return h;
  }

  /* Pleines et basses mers entre `debut` et `fin` (ms) : pas de 10 min, puis affinage parabolique.
     Rend [{ t: ms, h: m, haute: bool }, …]. */
  function extremes(m, debut, fin) {
    var pas = H / 6, res = [], a = hauteur(m, debut - pas), b = hauteur(m, debut);
    for (var t = debut; t < fin; t += pas) {
      var c = hauteur(m, t + pas);
      if ((b > a && b >= c) || (b < a && b <= c)) {
        var den = a - 2 * b + c, x = den ? (a - c) / (2 * den) : 0;   // sommet de la parabole par a, b, c
        var tx = Math.round(t + x * pas);
        res.push({ t: tx, h: hauteur(m, tx), haute: b > a });
      }
      a = b; b = c;
    }
    return res;
  }

  var racine = typeof window !== 'undefined' ? window : globalThis;
  racine.portolea = racine.portolea || {};
  racine.portolea.maree = { hauteur: hauteur, extremes: extremes, termes: termes, ONDES: ONDES };

  /* ---- fiche : la section des marées (site/page_lieu.py, bloc_marees) ---- */
  if (typeof document === 'undefined') return;   // sous Node (tests) : le calcul seul
  var section = document.querySelector('[data-maree]');
  var donnees = section && section.querySelector('[data-maree-donnees]');
  if (!donnees || !racine.portolea.T) return;
  afficher(section, JSON.parse(donnees.textContent));

  function afficher(section, m) {
    var P = racine.portolea, T = P.T, el = P.creer, fuseau = m.fuseau, maintenant = Date.now();
    function nombre(x) { return x.toLocaleString(P.LANGUE, { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + ' m'; }
    function heure(t) { return P.date(t, { timeZone: fuseau, hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }); }
    var cle = new Intl.DateTimeFormat('en-CA', { timeZone: fuseau, year: 'numeric', month: '2-digit', day: '2-digit' });
    // De minuit (heure du lieu, à quelques heures près : la veille sert à trouver le premier extrême) à trois jours plus tard.
    var liste = extremes(m, maintenant - 30 * H, maintenant + 3 * 24 * H), aujourdhui = cle.format(maintenant);
    var prochain = liste.filter(function (x) { return x.t > maintenant; })[0];
    if (!prochain) return;
    section.querySelector('[data-maree-maintenant]').textContent = T(prochain.haute ? 'Marée montante · pleine mer à {h} ({m})' : 'Marée descendante · basse mer à {h} ({m})',
      { h: heure(prochain.t), m: nombre(prochain.h) }) + ' · ' + T('hauteur actuelle {m}', { m: nombre(hauteur(m, maintenant)) });
    var jours = section.querySelector('[data-maree-jours]'), parJour = {}, ordre = [];
    liste.forEach(function (x) {
      var j = cle.format(x.t);
      if (j < aujourdhui) return;
      if (!parJour[j]) { parJour[j] = []; ordre.push(j); }
      parJour[j].push(x);
    });
    ordre.slice(0, 3).forEach(function (j) {
      var bloc = el('div', 'l-maree__jour');
      bloc.appendChild(el('h3', 't-etiquette', P.date(parJour[j][0].t, { timeZone: fuseau, weekday: 'long', day: 'numeric', month: 'long' })));
      var ul = el('ul');
      parJour[j].forEach(function (x) {
        var li = el('li', x.haute ? 'l-maree__pm' : 'l-maree__bm');
        li.appendChild(el('span', '', x.haute ? T('Pleine mer') : T('Basse mer')));
        li.appendChild(el('strong', '', heure(x.t)));
        li.appendChild(el('span', '', nombre(x.h)));
        if (x.haute && m.acces) li.appendChild(el('small', 'l-maree__acces', T('accès de {a} à {b}',   // seuil ou écluse (D118)
          { a: heure(x.t - m.acces * H), b: heure(x.t + m.acces * H) })));
        ul.appendChild(li);
      });
      bloc.appendChild(ul);
      jours.appendChild(bloc);
    });
    section.hidden = false;
  }
})();
