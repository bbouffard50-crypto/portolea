/* Cinéma 3D — le bateau (passe 'bateau'). Dessiné dans un tampon multi-échantillonné cadré sur lui, puis recopié sur la carte en
   alpha prémultiplié : bords nets, coût borné, toujours au-dessus de la carte. */
(function () {
  'use strict';
  var RAD = Math.PI / 180;

  // Matières, repris par les shaders sous le même nom ; après BOME, les feux.
  var MATIERES = ['COQUE', 'LISERE', 'PONT', 'TECK', 'VITRE', 'INOX', 'TRAMPOLINE', 'TOILE', 'GRAND_VOILE', 'GENOIS', 'SELLERIE',
    'SOLAIRE', 'FIL', 'CARENE', 'HUBLOT', 'BOME', 'FEU_BABORD', 'FEU_TRIBORD', 'FEU_POUPE', 'FEU_TETE', 'FEU_MOUILLAGE'];
  var M = {};
  MATIERES.forEach(function (nom, i) { M[nom] = i; });
  var DEFINES = MATIERES.map(function (nom, i) { return '#define ' + nom + ' ' + i; }).join('\n');
  // toile (taud de bôme, bande anti-UV, génois roulé) : gris-bleu moyen, jamais un bâton noir ; panneaux solaires bleu-gris
  var COULEURS = [.97, .96, .93, .07, .15, .22, .87, .87, .84, .725, .541, .353, .09, .13, .16, .86, .88, .9, .2, .25, .29,
    .36, .44, .53, .984, .98, .96, .984, .98, .96, .9, .86, .75, .25, .31, .41, .604, .651, .678, .08, .16, .26, .09, .13, .16, .86, .88, .9];

  function lisse(a, b, x) { var t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); }
  function moins(a, b) { return [a[0] - b[0], a[1] - b[1], a[2] - b[2]]; }
  function vectoriel(a, b) { return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]; }
  function unitaire(a) { var l = Math.hypot(a[0], a[1], a[2]); return l > 1e-9 ? [a[0] / l, a[1] / l, a[2] / l] : [0, 0, 1]; }
  function entre(a, b, t) { return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t]; }

  /* Géométrie en mètres : x tribord, y étrave, z haut (0 = flottaison). Sommet : position, normale, matière, coordonnées
     (voile : u, v ; feu : coin ; fil : côté, épaisseur ; hublot : coin, allongement, allumage). */
  var D, graine, RIEN = [0, 0, 0, 0];
  function sommet(p, n, m, t) { t = t || RIEN; D.push(p[0], p[1], p[2], n[0], n[1], n[2], m, t[0], t[1], t[2], t[3]); }
  function quad(a, b, c, d, n, m, t) {
    t = t || [RIEN, RIEN, RIEN, RIEN];
    sommet(a, n[0], m, t[0]); sommet(b, n[1], m, t[1]); sommet(c, n[2], m, t[2]);
    sommet(a, n[0], m, t[0]); sommet(c, n[2], m, t[2]); sommet(d, n[3], m, t[3]);
  }
  function nappe(G, matiere, lissee) {
    var I = G.length, J = G[0].length, i, j, f;
    function normale(i, j) {
      return vectoriel(moins(G[i][Math.min(j + 1, J - 1)], G[i][Math.max(j - 1, 0)]), moins(G[Math.min(i + 1, I - 1)][j], G[Math.max(i - 1, 0)][j]));
    }
    for (i = 0; i < I - 1; i++) for (j = 0; j < J - 1; j++) {
      f = vectoriel(moins(G[i + 1][j + 1], G[i][j]), moins(G[i + 1][j], G[i][j + 1]));
      quad(G[i][j], G[i][j + 1], G[i + 1][j + 1], G[i + 1][j],
        lissee ? [normale(i, j), normale(i, j + 1), normale(i + 1, j + 1), normale(i + 1, j)] : [f, f, f, f],
        typeof matiere === 'function' ? matiere(i, j) : matiere);
    }
  }
  function eventail(P, m, c) { // tourné vers l'arrière
    var k = P.length, n = [0, -1, 0], i;
    if (!c) { c = [0, 0, 0]; P.forEach(function (p) { for (i = 0; i < 3; i++) c[i] += p[i] / k; }); }
    for (i = 0; i < k; i++) { sommet(c, n, m); sommet(P[i], n, m); sommet(P[(i + 1) % k], n, m); }
  }
  function boite(x0, x1, y0, y1, z0, z1, m, pente) { // ouverte dessous
    nappe([y0, y0, y1, y1].map(function (y, i) {
      var h = i % 3 ? z1 : z0, dz = i > 1 ? pente || 0 : 0;
      return [[x0, y, z0 + dz], [x0, y, h + dz], [x1, y, h + dz], [x1, y, z0 + dz]];
    }), m);
  }
  function tube(a, b, ra, rb, m, cotes) {
    var x = unitaire(moins(b, a)), e = unitaire(vectoriel(x, Math.abs(x[2]) < .9 ? [0, 0, 1] : [1, 0, 0])), f = vectoriel(x, e), G = [[], []], i, s, c;
    for (i = 0; i <= cotes; i++) {
      c = Math.cos(i / cotes * 2 * Math.PI); s = Math.sin(i / cotes * 2 * Math.PI);
      G[0].push([0, 1, 2].map(function (k) { return a[k] + (e[k] * c + f[k] * s) * ra; }));
      G[1].push([0, 1, 2].map(function (k) { return b[k] + (e[k] * c + f[k] * s) * rb; }));
    }
    nappe(G, m, true);
  }
  // Fil : un ruban que le shader tourne vers la caméra ; la normale porte sa direction.
  function fil(a, b, epaisseur) {
    var d = unitaire(moins(b, a));
    quad(a, a, b, b, [d, d, d, d], M.FIL, [[-1, epaisseur, 0, 0], [1, epaisseur, 0, 0], [1, epaisseur, 0, 0], [-1, epaisseur, 0, 0]]);
  }
  function grilleVoile(m) {
    for (var i = 0, j, z = [0, 0, 1], N = [z, z, z, z], O = [0, 0, 0]; i < 10; i++) for (j = 0; j < 16; j++) {
      quad(O, O, O, O, N, m, [[i / 10, j / 16, 0, 0], [(i + 1) / 10, j / 16, 0, 0], [(i + 1) / 10, (j + 1) / 16, 0, 0], [i / 10, (j + 1) / 16, 0, 0]]);
    }
  }
  function feux(positions) {
    var z = [0, 0, 1];
    positions.forEach(function (p, k) { quad(p, p, p, p, [z, z, z, z], M.FEU_BABORD + k, [[-1, -1, 0, 0], [1, -1, 0, 0], [1, 1, 0, 0], [-1, 1, 0, 0]]); });
  }
  function hasard() { graine = graine * 16807 % 2147483647; return graine / 2147483647; }
  // Hublot sur la surface S(a, b), a et b de -1 à 1 ; allumage tiré une fois, un sur quatre éteint.
  function hublot(S, dehors) {
    var A = S(-1, -1), B = S(1, -1), C = S(1, 1), Q = S(-1, 1), n = unitaire(vectoriel(moins(B, A), moins(Q, A)));
    var allongement = Math.hypot.apply(null, moins(B, A)) / Math.hypot.apply(null, moins(Q, A)), allume = hasard() < .75 ? .75 + .25 * hasard() : 0;
    if (n[0] * dehors[0] + n[1] * dehors[1] + n[2] * dehors[2] < 0) n = [-n[0], -n[1], -n[2]];
    function pose(p) { return [p[0] + n[0] * .02, p[1] + n[1] * .02, p[2] + n[2] * .02]; }
    quad(pose(A), pose(B), pose(C), pose(Q), [n, n, n, n], M.HUBLOT,
      [[-1, -1, allongement, allume], [1, -1, allongement, allume], [1, 1, allongement, allume], [-1, 1, allongement, allume]]);
  }
  // Hublots sur la bande j..j+1 des rangées R(t), de f0 à f1 en travers.
  function hublotsBande(k, R, j, centres, demi, f0, f1, dehors) {
    centres.forEach(function (yc) {
      hublot(function (a, b) {
        var P = R((yc + demi * a - k.arriere) / (k.avant - k.arriere));
        return entre(P[j], P[j + 1], f0 + (f1 - f0) * (b + 1) / 2);
      }, dehors);
    });
  }

  // Couple à l'abscisse t (0 arrière, 1 étrave), livet tribord → quille → livet bâbord, 17 points ; bouchain : point doublé (arête vive).
  function couple(k, t, x0) {
    var forme = t < k.maitre ? 1 - (1 - k.tableau) * Math.pow((k.maitre - t) / k.maitre,
      2) : Math.pow(Math.max(0, 1 - Math.pow((t - k.maitre) / (1 - k.maitre), 2)), .6);
    var b = k.largeur * forme, w = b * k.flottaison * (1 - .3 * lisse(.7, 1, t)), d = k.tirant * (.3 + .7 * Math.pow(Math.sin(Math.PI * Math.min(1, t * 1.1)), .5)),
      h = (k.francAr + (k.francAv - k.francAr) * t * t) * (1 - (k.jupe || 0) * Math.max(0, 1 - t / (k.longJupe || .1))),
      y = k.arriere + (k.avant - k.arriere) * t, q = k.elancement * Math.pow(t, 6), L = (k.liston || 0) * t * t,
      zb = k.bouchain ? k.bouchain + .5 * t * t : 0, Z = [h, (.88 + .08 * L) * h, (.72 + .18 * L) * h, .4 * h, zb || .14, zb], P = [], i, a;
    for (i = 0; i < 6; i++) P.push([w + (b - w) * Math.pow(Z[i] / h, .8), Z[i]]);
    for (i = 1; i < 4; i++) { a = i * Math.PI / 6; P.push([P[5][0] * Math.pow(Math.cos(a), 2 / k.rondeur), zb - (d + zb) * Math.pow(Math.sin(a), 2 / k.rondeur)]); }
    for (i = 7; i >= 0; i--) P.push([-P[i][0], P[i][1]]);
    return P.map(function (p) { return [x0 + p[0], y + q * (p[1] + d) / (h + d), p[1]]; });
  }
  function abscisse(i) { return 1 - Math.pow(1 - i / 23, 1.35); }
  function coupleDe(k, x0) { return function (t) { return couple(k, t, x0); }; }
  function coque(k, x0, zc) {
    var T = [], i, G;
    for (i = 0; i < 24; i++) T.push(abscisse(i));
    G = T.concat(k.ajouts || []).sort(function (a, b) { return a - b; }).map(coupleDe(k, x0));
    nappe(G, function (i, j) { return k.bandes[j < 8 ? j : 15 - j]; }, true);
    eventail(G[0].map(function (p) { return [p[0], p[1], Math.min(p[2], zc)]; }), M.COQUE);
  }
  // Station du pont : [t, sorte, passavant, hauteur, bancs, matières des 7 bandes vers l'avant] ; sortes : 0 plat bombé, 1 roof,
  // 2 cockpit creusé (hiloires, bancs), 3 marche (z). Deux stations au même t font une cloison ou une contremarche.
  function profil(s, b, h) {
    var w = Math.max(.02, b - s[2]), a = s[3], f = s[4], c = f ? .22 : .1, z = h + .03;
    return s[1] === 0 ? [[b, h], [w, z], [.8 * w, z + .36 * a], [.6 * w, z + .64 * a], [.4 * w, z + .84 * a], [.22 * w, z + .95 * a], [.08 * w, z + .99 * a], [0, z + a]]
      : s[1] === 1 ? [[b, h], [w, z], [.99 * w, z + .45 * a], [.97 * w, z + .82 * a], [.94 * w, h + a], [.7 * w, h + a + .03], [.35 * w, h + a + .05], [0, h + a + .055]]
      : s[1] === 2 ? [[b, h], [w, z], [w, h + c], [w - .06, h + c], [w - .1, h - a + (f ? .42 : 0)], [w - .1 - f, h - a + (f ? .4 : 0)], [w - .12 - f, h - a], [0, h - a]]
      : [[b, h], [w, z], [w, z], [w, z], [.96 * w, a], [.6 * w, a], [.3 * w, a], [0, a]];
  }
  function rangee(k, x0, s) {
    var P = couple(k, s[0], x0)[0], d = profil(s, P[0] - x0, P[2]);
    return d.map(function (p) { return [-p[0], p[1]]; }).concat(d.slice(0, 7).reverse()).map(function (p) { return [x0 + p[0], P[1], p[1]]; });
  }
  function pont(k, x0, S, zc) {
    var G = S.map(function (s) { return rangee(k, x0, s); });
    nappe(G, function (i, j) { return S[i][5][j < 7 ? j : 13 - j]; });
    if (S[0][1] === 2) [0, 14].forEach(function (e) { // tableau ouvert : flancs du cockpit
      var P = [0, 1, 2, 3, 4, 5, 6].map(function (j) { return G[0][Math.abs(e - j)]; }), x = P[1][0];
      P.push([P[0][0] * .97, P[0][1], zc]);
      eventail(P, M.COQUE, [x - Math.sign(x) * .05, P[0][1], zc + .3]);
    });
  }
  function greement(g) {
    var capelage = [0, g.mat, g.capelage];
    tube([0, g.mat, g.pied], [0, g.mat, g.tete], .14, .09, M.INOX, 10);
    tube([0, g.mat - .12, g.bome], [0, g.mat - .12 - g.longBome, g.bome], .1, .08, M.BOME, 8); // le shader la fait pivoter
    fil([0, g.etai[0], g.etai[1]], capelage, .05);
    [1, -1].forEach(function (s) {
      var C = [g.cadene[0] * s, g.cadene[1], g.cadene[2]];
      fil(capelage, C, .05);
      [.42, .72].forEach(function (z) {
        var u = (1 - z) * (g.capelage - g.pied) / (g.capelage - C[2]);
        tube([0, g.mat, g.pied + (g.capelage - g.pied) * z], [C[0] * u, g.mat + (C[1] - g.mat) * u, g.capelage + (C[2] - g.capelage) * u], .045, .03, M.INOX, 4);
      });
      if (g.pataras) fil([0, g.mat, g.tete], [g.pataras[0] * s, g.pataras[1], g.pataras[2]], .04);
    });
    grilleVoile(M.GRAND_VOILE); grilleVoile(M.GENOIS);
  }

  /* Les trois bateaux (12,8 m). Gîte, roulis, tangage, cabrage en degrés ; coque : demi-largeur à la flottaison, étrave, arrière,
     écart des coques. Feux : bâbord, tribord, poupe, tête de mât, mouillage. */
  var P_ = M.PONT, C_ = M.COQUE, T_ = M.TECK, V_ = M.VITRE;
  var PLAT = [P_, P_, P_, P_, P_, P_, P_], CLOISON = [P_, C_, C_, C_, C_, C_, C_], ROOF = [P_, C_, V_, C_, C_, C_, C_],
    VITRAGE = [P_, C_, V_, V_, V_, V_, V_], COCKPIT = [P_, C_, C_, C_, T_, C_, T_], MARCHE = [P_, C_, C_, C_, T_, T_, T_];
  function stations(liste, sorte, passavant, hauteur, mat) { return liste.map(function (t) { return [t, sorte, passavant, hauteur, 0, mat]; }); }
  var TYPES = {
    cata: function () {
      var k = { largeur: .95, tableau: .82, maitre: .45, flottaison: .62, tirant: .7, rondeur: 1.7, francAr: 1.5, francAv: 1.7, elancement: 0,
        arriere: -6.4, avant: 6.4, jupe: .55, longJupe: .135, ajouts: [.045, .09, .135],
        bandes: [M.COQUE, M.COQUE, M.COQUE, M.COQUE, M.LISERE, M.CARENE, M.CARENE, M.CARENE] };
      // jupes : plateforme et deux marches
      var S = [[0, 3, .12, .675, 0, MARCHE], [.045, 3, .12, .675, 0, CLOISON], [.045, 3, .12, .95, 0, MARCHE], [.09, 3, .12, .95, 0, CLOISON],
        [.09, 3, .12, 1.225, 0, MARCHE], [.135, 3, .12, 1.225, 0, CLOISON]], i, s;
      for (i = 2; i < 24; i++) S.push([Math.max(.135, abscisse(i)), 0, .45, .05, 0, PLAT]);
      for (s = -1; s < 2; s += 2) {
        coque(k, 2.85 * s, 9); pont(k, 2.85 * s, S);
        boite(2.85 * s - .22, 2.85 * s + .22, 3.6, 4.1, 1.66, 1.75, M.VITRE); // panneau de pont
        hublotsBande(k, coupleDe(k, 2.85 * s), s > 0 ? 2 : 13, [-1.7, .3, 2.2], .62, .2, .8, [s, 0, 0]);
      }
      // nacelle (y, dessous, dessus)
      nappe([[-4.4, 1.42, 1.42], [-4.4, .85, 1.42], [-1, .85, 1.42], [2.6, .85, 1.42], [3.5, 1.2, 1.2]].map(function (r) {
        return [[-1.95, r[0], r[1]], [-1.95, r[0], r[2]], [1.95, r[0], r[2]], [1.95, r[0], r[1]], [-1.95, r[0], r[1]]];
      }), function (i, j) { return i === 1 && j === 1 ? M.TECK : M.COQUE; });
      // roof bombé, vitrages filants qui tournent en pare-brise incliné ; rangées [y, hauteur, largeur]
      var travers = [[3.35, 0], [3.35, .55], [3.12, 1.4], [2.85, 1.58], [1.5, 1.63], [0, 1.65]];
      travers = travers.concat(travers.slice(0, 5).reverse().map(function (p) { return [-p[0], p[1]]; }));
      nappe([[-1, 0, 1], [-1, 1, 1], [1.5, 1, 1], [2.2, .97, .99], [3, .4, .95], [3.2, 0, .96]].map(function (r) {
        return travers.map(function (p) { return [-p[0] * r[2], r[0], 1.45 + p[1] * r[1]]; });
      }), function (i, j) { j = j < 5 ? j : 9 - j; return (i === 0 ? j > 2 : i === 3 ? j > 0 : i < 3 && j === 1) ? M.VITRE : M.COQUE; });
      [-1, 1].forEach(function (s) {
        [-.15, 1.35].forEach(function (yc) { // vitres du carré
          hublot(function (a, b) { var f = .5 + .4 * b; return [s * (3.35 - .23 * f), yc + .62 * a, 2 + .85 * f]; }, [s, 0, 0]);
        });
        hublot(function (a, b) { return [s * 1.05 + .8 * a, -1, 2.2 + .62 * b]; }, [0, -1, 0]); // portes arrière
      });
      [-1.9, 0, 1.9].forEach(function (xc) { // pare-brise
        hublot(function (a, b) { var y = 2.6 + .25 * b; return [xc + .78 * a, y, 3.06 - .94 * (y - 2.2) / .8]; }, [0, 1, 1]);
      });
      // hard-top mince, bombé, bord arrondi ; panneaux solaires sur sa courbe
      function bombe(x) { return .1 * (1 - Math.pow(x / 3.3, 4)); }
      var ht = [[3.3, -.05], [3.29, -.015], [3.18, bombe(3.18)], [2.6, bombe(2.6)], [1.5, bombe(1.5)], [0, .1]];
      ht = ht.concat(ht.slice(0, 5).reverse().map(function (p) { return [-p[0], p[1]]; }));
      nappe([[-4.62, .97, -.035], [-4.55, 1, 0], [-1, 1, .02]].map(function (r) {
        return ht.map(function (p) { return [-p[0] * r[1], r[0], 3 + r[2] + (r[2] < 0 ? -.015 : p[1])]; });
      }), M.COQUE);
      quad([-3.25, -4.55, 2.95], [3.25, -4.55, 2.95], [3.25, -1, 2.97], [-3.25, -1, 2.97], [[0, 0, -1], [0, 0, -1], [0, 0, -1], [0, 0, -1]], M.COQUE);
      [[-2.5, -1.35, -.2], [.2, 1.35, 2.5]].forEach(function (X) {
        nappe([-4, -1.6].map(function (y) { return X.map(function (x) { return [x, y, 3.015 + .02 * (y + 4.55) / 3.55 + bombe(x)]; }); }), M.SOLAIRE);
      });
      boite(-3.17, -3.09, -4.45, -4.37, 1.5, 2.96, M.INOX); boite(3.09, 3.17, -4.45, -4.37, 1.5, 2.96, M.INOX);
      boite(-.8, .8, -3.4, -2.4, 1.76, 1.82, M.TECK); boite(-.1, .1, -3, -2.8, 1.42, 1.76, M.INOX); // table
      boite(-1.95, 1.95, 3.4, 5.95, 1.3, 1.34, M.TRAMPOLINE);
      tube([-2.5, 6, 1.42], [2.5, 6, 1.42], .1, .1, M.COQUE, 8); // poutre avant
      var g = { mat: 1.6, pied: 1.4, tete: 19.4, bome: 3.75, longBome: 5.6, etai: [6, 1.5], capelage: 17.8, cadene: [3.6, .5, 1.62],
        tetiere: 1.9, rond: .7, bordure: 5.3, relevement: 1.4 };
      greement(g);
      feux([[-2.85, 6.25, 1.85], [2.85, 6.25, 1.85], [0, -4.62, 3.02], [0, 1.78, 11], [0, 1.6, 19.6]]);
      return { greement: g, gite: 2.6, roulis: .5, tangage: .8, coque: [.6, 6.4, -6.4, 2.85] };
    },
    mono: function () {
      var k = { largeur: 2.08, tableau: .86, maitre: .4, flottaison: .8, tirant: .55, rondeur: 2.4, francAr: 1.1, francAv: 1.58, elancement: .4,
        arriere: -6.4, avant: 6, bandes: [M.COQUE, M.LISERE, M.COQUE, M.COQUE, M.LISERE, M.CARENE, M.CARENE, M.CARENE] };
      coque(k, 0, .6);
      var S = stations([0, .09, .18, .27, .35], 2, .5, .5, COCKPIT).concat(stations([.35, .43, .5, .57], 1, .56, .44, ROOF),
        stations([.66, .74], 0, .56, .05, PLAT), [[.82, 0, .5, .05, 0, PLAT], [.89, 0, .45, .04, 0, PLAT], [.95, 0, .4, .03, 0, PLAT], [1, 0, .4, .02, 0, PLAT]]);
      S.forEach(function (s) { if (s[1] === 2) s[4] = .55; });
      S[4][5] = CLOISON; S[8][5] = [P_, C_, V_, V_, C_, C_, C_];
      pont(k, 0, S, .6);
      [2, 11].forEach(function (j) { // hublots du roof
        hublotsBande(k, function (t) { return rangee(k, 0, [t, 1, .56, .44]); }, j, [-1.45, -.6, .25], .3, .22, .78, [j < 7 ? -1 : 1, 0, .3]);
      });
      [2, 13].forEach(function (j) { hublotsBande(k, coupleDe(k, 0), j, [.3, 1.25], .24, .3, .7, [j < 8 ? 1 : -1, 0, 0]); }); // de coque
      var capote = [[-1.75, 1.98], [-2.3, 1.94], [-2.7, 1.86]].map(function (r) { // trois arceaux
        for (var P = [], i = 0, a; i <= 6; i++) { a = Math.PI * (1 - i / 6); P.push([.95 * Math.cos(a), r[0], 1.3 + (r[1] - 1.3) * Math.sin(a)]); }
        return P;
      });
      nappe(capote, M.PONT, true); eventail(capote[2], M.VITRE);
      boite(-.25, .25, -4.1, -2.9, .6, .98, M.TECK); // table
      var g = { mat: .6, pied: 1.5, tete: 17.6, bome: 2.75, longBome: 5.05, etai: [6.3, 1.62], capelage: 17.3, cadene: [1.95, .1, 1.3],
        pataras: [1.55, -6.3, 1.12], tetiere: .4, rond: .5, bordure: 5.7, relevement: .5 };
      greement(g);
      var F = couple(k, .95, 0)[0]; // feux de côté sur les flancs, hors du génois
      feux([[-F[0] - .03, F[1], F[2] - .1], [F[0] + .03, F[1], F[2] - .1], [0, -6.42, 1.02], [0, .78, 9.5], [0, .6, 17.85]]);
      return { greement: g, gite: 18, roulis: 1.5, tangage: 1.2, coque: [1.7, 6.2, -6.4, 0] };
    },
    moteur: function () {
      var k = { largeur: 1.98, tableau: .93, maitre: .36, flottaison: .97, tirant: .72, rondeur: 1, francAr: 1.3, francAv: 1.9, elancement: .9,
        arriere: -5.9, avant: 5.5, liston: 1, bouchain: .1, bandes: [M.COQUE, M.LISERE, M.COQUE, M.COQUE, M.COQUE, M.LISERE, M.CARENE, M.CARENE] };
      coque(k, 0, .88);
      var S = stations([0, .1, .2, .29], 2, .3, .42, [P_, C_, C_, C_, C_, C_, T_]).concat(stations([.29, .37, .45], 1, .34, .98, ROOF),
        [[.47, 1, .34, .92, 0, VITRAGE], [.585, 1, .34, .14, 0, CLOISON]], stations([.6, .73, .8, .88], 0, .4, .04, PLAT), stations([.94, 1], 0, .35, .02, PLAT));
      S[3][5] = S[6][5] = CLOISON;
      pont(k, 0, S, .88);
      [2, 13].forEach(function (j) { hublotsBande(k, coupleDe(k, 0), j, [.15, 1.25, 2.35], .38, .3, .7, [j < 8 ? 1 : -1, 0, 0]); }); // de coque
      [2, 11].forEach(function (j) { // vitres du carré
        hublotsBande(k, function (t) { return rangee(k, 0, [t, 1, .34, .98]); }, j, [-2.15, -1.2], .38, .15, .85, [j < 7 ? -1 : 1, 0, 0]);
      });
      var P = couple(k, .29, 0)[0], F = couple(k, .684, 0)[0]; // le pare-brise reste sombre la nuit : la barre ne s'éclaire pas
      hublot(function (a, b) { return [.38 * a, P[1], P[2] + .3 + .65 * b]; }, [0, -1, 0]); // porte du carré
      boite(-1.62, 1.62, -4.95, -2.45, 2.37, 2.42, M.COQUE, .06); // hard-top, en débord
      boite(-1.5, -1.42, -4.6, -4.52, .95, 2.37, M.INOX); boite(1.42, 1.5, -4.6, -4.52, .95, 2.37, M.INOX);
      boite(-1.85, 1.85, -6.45, -5.9, .22, .36, M.TECK); // plateforme de bain
      boite(-1.3, 1.3, -5.75, -5.3, .88, 1.28, M.SELLERIE); // banquette arrière
      boite(-.85, .85, 2.3, 3.7, 1.6, 1.8, M.SELLERIE); // bain de soleil
      boite(-.28, .28, -1.5, -.95, 2.4, 2.54, M.COQUE); // radôme
      tube([0, -2.2, 2.43], [0, -2.2, 3.25], .05, .04, M.INOX, 6); // mât de feux
      feux([[.05 - F[0], F[1], F[2] + .15], [F[0] - .05, F[1], F[2] + .15], [0, -6, 1.42], [0, -2.2, 3.32], [0, -2.2, 3.34]]);
      return { gite: 0, roulis: .8, tangage: .9, cabre: 4.5, coque: [1.9, 5.5, -5.9, 0] };
    }
  };

  var VS = `#version 300 es
${DEFINES}
layout(location=0) in vec3 aPosition; layout(location=1) in vec3 aNormale; layout(location=2) in float aMatiere; layout(location=3) in vec4 aCoord;
uniform mat4 uVP; uniform mat3 uRot; uniform vec3 uOeil;
uniform vec4 uPose; // x, y, pilonnement, échelle
uniform vec4 uGV, uGV2; // y du mât, z de bôme, z de têtière, bordure ; têtière, rond, creux
uniform vec4 uGE, uGE2; // amure (y, z), drisse (y, z) ; bordure, relèvement, creux
uniform vec4 uBorde, uEtat, uFeux, uPix; // bôme, génois, vrillages | faseyement, phase, ferlages | route, tête, mouillage, allumage | px/m, tampon
uniform vec2 uHalo;
out vec3 vModele, vMonde, vNormale; out vec4 vCoord; out float vAlpha; flat out int vMatiere;
#define PI 3.14159265
float corde;
vec3 voile(vec2 q, bool grand) { // ferlée : boudin sur la bôme (grand-voile) ou rouleau sur l'étai (génois)
  float u = clamp(q.x, 0., 1.), v = q.y, angle, creux, r, t; vec3 guindant, dir, ferlee;
  if (grand) {
    guindant = vec3(0., uGV.x - .16, mix(uGV.y + .1, uGV.z, v)); corde = mix(uGV.w, uGV2.x, v) + uGV2.y * sin(PI * v);
    angle = uBorde.x + uBorde.z * v; dir = vec3(sin(angle), -cos(angle), 0.); creux = uGV2.z;
    r = .2 - .08 * u; t = v * 2. * PI;
    ferlee = vec3(0., uGV.x - .2, uGV.y + .26) + vec3(sin(uBorde.x), -cos(uBorde.x), 0.) * u * uGV.w * .97
      + vec3(cos(uBorde.x) * cos(t), sin(uBorde.x) * cos(t), 1.2 * sin(t)) * r;
  } else {
    guindant = vec3(0., mix(uGE.xy, uGE.zw, v)); corde = mix(uGE2.x, .25, v);
    angle = uBorde.y + uBorde.w * v; dir = vec3(sin(angle), -cos(angle), uGE2.y * (1. - v) / uGE2.x); creux = uGE2.z;
    vec2 s = normalize(uGE.zw - uGE.xy); r = .03 + .1 * (1. - v); t = u * 2. * PI;
    ferlee = guindant + vec3(cos(t), -s.y * sin(t), s.x * sin(t)) * r;
  }
  float faseye = uEtat.x * .09 * sin(2. * PI * (1.6 * u - uEtat.y) + 3. * v) * sin(PI * min(u * 1.6, 1.));
  vec3 tendue = guindant + dir * u * corde + vec3(cos(angle), sin(angle), 0.) * corde * (creux * sin(PI * pow(u, .8)) * (1. - uEtat.x) + faseye);
  return mix(tendue, ferlee, grand ? uEtat.z : uEtat.w);
}
void main() {
  int k = int(aMatiere + .5); vec3 p = aPosition, n = aNormale;
  vMatiere = k; vCoord = aCoord; vAlpha = 1.;
  if (k == GRAND_VOILE || k == GENOIS) {
    bool g = k == GRAND_VOILE; vec2 e = vec2(.01, 0.);
    p = voile(aCoord.xy, g); vCoord.zw = vec2(1. - aCoord.x, 1.) * corde; // m jusqu'à la chute, corde
    n = cross(voile(aCoord.xy + e, g) - voile(aCoord.xy - e, g), voile(aCoord.xy + e.yx, g) - voile(aCoord.xy - e.yx, g));
  } else if (k == BOME) {
    mat2 m = mat2(cos(uBorde.x), sin(uBorde.x), -sin(uBorde.x), cos(uBorde.x)); vec2 o = vec2(0., uGV.x);
    p.xy = o + m * (p.xy - o); n.xy = m * n.xy;
  }
  vModele = p; vMonde = uPose.xyz + uRot * (p * uPose.w); vNormale = uRot * n;
  gl_Position = uVP * vec4(vMonde, 1.);
  if (k == FIL) { // ruban d'au moins 1,2 px : ce qui manque au fil passe dans l'alpha
    vec4 b = uVP * vec4(vMonde + vNormale * uPose.w, 1.);
    vec2 d = (b.xy / b.w - gl_Position.xy / gl_Position.w) * uPix.yz; d /= max(length(d), 1e-6);
    float largeur = aCoord.y * uPix.x, trace = max(largeur, 1.2);
    vAlpha = largeur / trace;
    gl_Position.xy += vec2(-d.y, d.x) * aCoord.x * trace / uPix.yz * gl_Position.w;
  } else if (k >= FEU_BABORD) { // secteurs sur le relèvement (gîte exclue), rouge et vert ensemble droit devant ; halo avancé vers l'œil
    vec2 av = normalize(uRot[1].xy), c = (uOeil - vMonde).xy; float f = degrees(atan(dot(c, vec2(av.y, -av.x)), dot(c, av))), af = abs(f);
    vAlpha = uFeux.w * (k == FEU_BABORD ? smoothstep(-116., -109., f) * smoothstep(5., 2., f) * uFeux.x
      : k == FEU_TRIBORD ? smoothstep(116., 109., f) * smoothstep(-5., -2., f) * uFeux.x
      : k == FEU_POUPE ? smoothstep(109., 116., af) * uFeux.x : k == FEU_TETE ? smoothstep(116., 109., af) * uFeux.y : uFeux.z);
    gl_Position = uVP * vec4(vMonde + normalize(uOeil - vMonde) * .3 * uPose.w, 1.);
    gl_Position.xy += aCoord.xy * uHalo * gl_Position.w;
  }
}`;
  var FS = `#version 300 es
precision highp float; precision highp sampler2DShadow;
${DEFINES}
in vec3 vModele, vMonde, vNormale; in vec4 vCoord; in float vAlpha; flat in int vMatiere;
uniform vec3 uCouleurs[16], uSol, uSolC, uAmb, uZen, uHor, uOeil;
uniform vec4 uPose, uOmbre; // carte de la coque, prises, écart normal, carte des voiles
uniform vec2 uTexel, uFerle; uniform float uNuit;
uniform mat4 uLum; uniform sampler2DShadow uCarteCoque, uCarteVoile;
out vec4 o;
float prises(sampler2DShadow carte, vec3 s, float pas) {
  if (uOmbre.y < 2.) return texture(carte, s);
  vec2 e = vec2(.9, -.9) * pas;
  return .25 * (texture(carte, vec3(s.xy + e.xx, s.z)) + texture(carte, vec3(s.xy + e.yy, s.z))
    + texture(carte, vec3(s.xy + e.xy, s.z)) + texture(carte, vec3(s.xy + e.yx, s.z)));
}
// Soleil reçu : coque et gréement l'arrêtent, une voile en laisse passer 60 %. Référence bornée sous 1 (Metal ne la borne pas).
float soleil(vec3 w) {
  vec3 s = (uLum * vec4(w, 1.)).xyz * .5 + .5; s.z = min(s.z, .9999);
  return prises(uCarteCoque, s, uTexel.x) * (uOmbre.w > .5 ? 1. - .4 * (1. - prises(uCarteVoile, s, uTexel.y)) : 1.);
}
float trait(float x) { return 1. - smoothstep(0., fwidth(x), abs(fract(x + .5) - .5)); }
void main() {
  int k = vMatiere; vec3 V = normalize(uOeil - vMonde);
  if (k >= FEU_BABORD) {
    float d = length(vCoord.xy), i = min(1., vAlpha * (exp(-d * d * 30.) * 1.4 + exp(-d * d * 6.) * .7) * max(1. - d, 0.));   // halo lisible : 6 à 10 px
    o = vec4((k == FEU_BABORD ? vec3(1., .165, .1) : k == FEU_TRIBORD ? vec3(.1, 1., .42) : vec3(1., .93, .8)) * i, i); return;
  }
  // ombres froides (bleu du zénith), désaturées sous la lune
  vec3 am = mix(uAmb, uZen * dot(uAmb, vec3(.333)) / max(dot(uZen, vec3(.333)), .01), .35), N = normalize(vNormale), A = uCouleurs[k], c;
  am = mix(am, vec3(dot(am, vec3(.333))), .3 * uNuit);
  vec3 solC = mix(uSolC, vec3(dot(uSolC, vec3(.333))), .3 * uNuit);
  float bas = (1. - smoothstep(.05, .45, uSol.z)) * (1. - uNuit), contre = smoothstep(0., .6, -dot(V, uSol)) * (1. - uNuit);
  if (k == FIL) { // cylindre éclairé par sa tangente
    float td = dot(N, uSol), sombre = max(.8 * smoothstep(.1, .7, -dot(V, uSol)), uNuit), a = vAlpha * mix(.58, .9, sombre);
    c = mix(A * (mix(am, vec3(dot(am, vec3(.333))), .5) + solC * .55 * sqrt(max(1. - td * td, 0.))), vec3(.08, .1, .13), sombre);
    o = vec4(c * a, a); return;
  }
  bool voile = k == GRAND_VOILE || k == GENOIS;
  if ((voile || k == TRAMPOLINE || k == HUBLOT) && dot(N, V) < 0.) N = -N;
  float l = dot(N, uSol), fr = pow(1. - max(dot(N, V), 0.), 4.), sh = uOmbre.x > .5 ? soleil(vMonde + (l > 0. ? N : -N) * uOmbre.z) : 1.;
  vec3 hemi = mix(vec3(.2, .45, .5) * (am.b + .15), am, .5 + .5 * N.z), R = reflect(-V, N);
  if (k == COQUE || k == PONT) hemi = mix(hemi, vec3(dot(hemi, vec3(.333))), .5); // gelcoat : blanc chaud, pas cyan
  if (voile) {
    // L'ombre reçue n'éteint que la part directe (en l) : étirée sous un soleil rasant, elle s'efface d'autant.
    float f = k == GRAND_VOILE ? uFerle.x : uFerle.y, fw = max(fwidth(vCoord.z), 1e-5), s = mix(1., sh, .75);
    float bande = (1. - smoothstep(.22 - fw, .22 + fw, vCoord.z)) * smoothstep(1.5, 3., .22 / fw) * smoothstep(.5, 1., vCoord.w); // anti-UV, nulle sous 1,5 px et vers la têtière
    A = mix(A, uCouleurs[TOILE], k == GRAND_VOILE ? smoothstep(.75, 1., f) : max(bande * (1. - f), smoothstep(.5, 1., f)));
    vec3 ciel = mix(am, vec3(dot(am, vec3(.333))), .7) * (1.25 - .45 * bas) + vec3(.1, .12, .17) * uNuit;
    vec3 traverse = solC * mix(vec3(1.), vec3(1., .9, .75), bas) * .6 * pow(max(-l, 0.), .6) * (1. - uNuit) * s;
    c = A * (ciel + solC * ((l > 0. ? .35 + .65 * l : .35 * (1. + l)) - .65 * max(l, 0.) * (1. - s)) * (.85 + .7 * bas) + traverse);
    float bord = min((1. - vCoord.x) / max(fwidth(vCoord.x), 1e-5), vCoord.y / max(fwidth(vCoord.y), 1e-5)); // px jusqu'à la chute ou la bordure
    c += solC * (1. - smoothstep(.5, 2.5, bord)) * contre * .6 * (1. - f);
  } else c = A * (hemi + solC * max(l, 0.) * sh);
  if (k == TECK || k == SELLERIE) c += A * solC * .3 * (1. - sh) * (1. - uNuit); // rebond chaud du gelcoat
  if (k == VITRE || k == SOLAIRE || k == HUBLOT) c = mix(c, mix(uHor, uZen, clamp(R.z * 2., 0., 1.)) * .75,
    .25 + .55 * fr) + solC * pow(max(dot(R, uSol), 0.), 150.) * sh;
  else if (k <= LISERE || k == INOX || k == BOME) c += solC * pow(max(dot(R, uSol), 0.), 30.) * .22 * sh + uHor * fr * .12;
  if (k == TRAMPOLINE) c *= .85 + .15 * max(trait(vModele.x * 4.), trait(vModele.y * 4.));
  if (!voile) c += solC * pow(1. - abs(dot(N, V)), 4.) * contre * .9; // liseré à contre-jour
  // flottaison : écume, puis la carène vue à travers l'eau
  float z = vMonde.z / uPose.w, w = fwidth(z), dessous = 1. - smoothstep(-w, w, z);
  if (k <= LISERE || k == CARENE) c = mix(c, vec3(.97, .99, 1.) * (hemi + solC * .5), (1. - smoothstep(0., max(.05, w * 1.5), abs(z - .03))) * .5);
  c = mix(c, vec3(.06, .36, .46) * (uAmb + solC * .6), dessous * (.5 + .4 * (1. - exp(z * 2.))));
  float a = 1. - dessous * (1. - .7 * exp(z * 1.6)), m = max(c.r, max(c.g, c.b));
  // épaule douce : par canal le jour (blancs nets), teinte gardée au soleil bas (abricot)
  c = mix(min(c, .8 + .2 * (1. - exp(-max(c - .8, 0.) * 5.))), c * (.8 + .2 * (1. - exp(-max(m - .8, 0.) * 5.))) / max(m, .8), .75 * bas);
  if (k == HUBLOT) {
    vec2 q = vec2(abs(vCoord.x) * vCoord.z, abs(vCoord.y));
    float d = length(max(q - vec2(vCoord.z - .55, .45), 0.)) - .55, aa = fwidth(d), forme = 1. - smoothstep(-aa, aa, d);
    c = mix(c, vec3(1., .64, .32) * (.5 + .2 * smoothstep(0., -.5, d)), vCoord.w * smoothstep(.2, .7, uNuit) * mix(1., .3, smoothstep(.6, .85, N.z)));
    o = vec4(c * forme, forme); return;
  }
  if (voile) { // laizes visibles au-delà de 5 px de pas ; lattes
    float n = k == GRAND_VOILE ? 24. : 19., x = vCoord.y * n, pas = 1. / max(fwidth(x), 1e-4), ferlee = k == GRAND_VOILE ? uFerle.x : uFerle.y;
    float lattes = k == GRAND_VOILE ? trait(vCoord.y * 5.) * smoothstep(3., 5., pas * n / 5.) * 1.2 : 0.;
    c *= 1. - (l < 0. ? .12 : .05) * (1. - ferlee) * max(trait(x) * smoothstep(4., 6., pas), lattes);
  }
  o = vec4(c * a, a);
}`;
  // Vue du soleil : profondeur, et masque de l'ombre sur l'eau (1 sous un solide, 0,4 sous une voile).
  var FS_OMBRE = `#version 300 es
precision mediump float;
${DEFINES}
in vec3 vMonde; flat in int vMatiere; out vec4 o;
void main() { if (vMonde.z < 0.) discard; o = vec4(vMatiere == GRAND_VOILE || vMatiere == GENOIS ? .4 : 1.); }`;
  // Sur la mer : ombre portée (mipmap qui croît avec la distance : la pénombre s'élargit) et occlusion autour des coques.
  var VS_MER = `#version 300 es
layout(location=0) in vec2 aQ; uniform mat4 uVP; uniform vec4 uCadre; uniform vec2 uDemi; out vec2 vP, vQ;
void main() { vQ = aQ; vP = uCadre.xy + uCadre.zw * aQ.x * uDemi.x + vec2(-uCadre.w, uCadre.z) * aQ.y * uDemi.y; gl_Position = uVP * vec4(vP, 0., 1.); }`;
  var FS_MER = `#version 300 es
precision highp float;
in vec2 vP, vQ; uniform sampler2D uMasque; uniform mat4 uLum;
uniform vec4 uBateau, uCoque, uPortee, uForce; // x, y, sin, cos du cap | coque | portée, rayon, échelle | ombre, occlusion, masque, texels/m
out vec4 o;
float distanceCoque(vec2 q) {
  float x = uCoque.w > 0. ? abs(abs(q.x) - uCoque.w) : abs(q.x), demi = uCoque.x * sqrt(clamp((uCoque.y - q.y) / 5., 0., 1.));
  return length(max(vec2(x - demi, max(q.y - uCoque.y, uCoque.z - q.y)), 0.));
}
void main() {
  vec2 r = vP - uBateau.xy, q = mat2(uBateau.w, uBateau.z, -uBateau.z, uBateau.w) * r / uPortee.z;
  float ombre = 0.;
  if (uForce.z > .5) { // e : 0 au pied, 1 au bout de l'ombre
    float e = length(r) / uPortee.x;
    vec2 s = (uLum * vec4(vP, 0., 1.)).xy * .5 + .5;
    ombre = textureLod(uMasque, s, log2(1. + (.06 + 1.6 * e) * uForce.w)).r * step(abs(s.x - .5), .5) * step(abs(s.y - .5), .5)
      * exp(-.7 * e) * (1. - smoothstep(.9, 1.25, e)) * (1. - smoothstep(.7, 1., abs(vQ.y)));
  }
  float a = 1. - (1. - ombre * uForce.x) * (1. - uForce.y * exp(-distanceCoque(q) / .5));
  o = vec4(vec3(0., .06, .11) * a, a);
}`;
  var VS_COPIE = '#version 300 es\nlayout(location=0) in vec2 aQ; uniform vec4 uRe; uniform vec2 uUV; out vec2 vT;\n' +
    'void main() { vec2 t = aQ * .5 + .5; vT = t * uUV; gl_Position = vec4(mix(uRe.xy, uRe.zw, t), 0., 1.); }';
  var FS_COPIE = '#version 300 es\nprecision mediump float; in vec2 vT; uniform sampler2D uTex; out vec4 o; void main() { o = texture(uTex, vT); }';

  var ALLURES = [0, 35, 60, 100, 140, 180], BOMES = [4, 5, 15, 38, 60, 80];   // bôme choquée au largue (≈ 50° à 125° du vent)
  function angleBome(twa) {
    for (var i = 1; i < 6; i++) if (twa <= ALLURES[i]) return BOMES[i - 1] + (BOMES[i] - BOMES[i - 1]) * (twa - ALLURES[i - 1]) / (ALLURES[i] - ALLURES[i - 1]);
    return 78;
  }
  // Réglage pour un cap : bôme, génois (degrés), bords (+1 : voiles à bâbord). Virement sur ±3°, empannage entre 180 et 182°
  // (hors des allures qu'on tient), ciseaux après 165°.
  var R = [0, 0, 0, 0], SOMME = [0, 0, 0, 0];
  function reglage(cap, vent) {
    var rel = ((vent - cap) % 360 + 540) % 360 - 180, twa = Math.abs(rel), arr = (rel + 360) % 360 - 180, a = angleBome(twa);
    var cote = twa < 90 ? 2 * lisse(-3, 3, rel) - 1 : 1 - 2 * lisse(0, 2, arr), coteG = cote * (1 - 2 * lisse(161, 165, twa));
    R[0] = -cote * a; R[1] = -coteG * .7 * a; R[2] = cote; R[3] = coteG;
  }
  // Moyenne sur les âges [a0, a1] du sillage : la bôme met une seconde à passer, quelle que soit la giration.
  function moyenne(c, a0, a1) {
    var S = c.sillage, n = c.sillageN || 0, tot = 0, i, j, lo, hi, dx, dy;
    SOMME[0] = SOMME[1] = SOMME[2] = SOMME[3] = 0;
    for (i = 0; i + 1 < n && S[i * 3 + 2] < a1; i++) {
      lo = Math.max(S[i * 3 + 2], a0); hi = Math.min(S[i * 3 + 5], a1); dx = S[i * 3] - S[i * 3 + 3]; dy = S[i * 3 + 1] - S[i * 3 + 4];
      if (hi <= lo || dx * dx + dy * dy < 1e-6) continue;
      reglage(Math.atan2(dx, dy) / RAD, c.vent.dir);
      for (j = 0; j < 4; j++) SOMME[j] += R[j] * (hi - lo);
      tot += hi - lo;
    }
    reglage(c.bateau.cap, c.vent.dir);
    for (j = 0; j < 4; j++) SOMME[j] = (SOMME[j] + R[j] * Math.max(0, a1 - a0 - tot)) / Math.max(a1 - a0, tot);
  }

  function creer(gl) {
    var T2 = gl.TEXTURE_2D, FB = gl.FRAMEBUFFER, RB = gl.RENDERBUFFER, AB = gl.ARRAY_BUFFER, TRI = gl.TRIANGLES, BANDE = gl.TRIANGLE_STRIP;
    var modeles = {}, maxEch = gl.getParameter(gl.MAX_SAMPLES), alloue = { w: 0, h: 0, ech: 0 };
    var dessinAvant = gl.getParameter(gl.DRAW_FRAMEBUFFER_BINDING), lectureAvant = gl.getParameter(gl.READ_FRAMEBUFFER_BINDING);
    var rot = new Float32Array(9), lum = new Float32Array(16), cadre = new Float32Array(16), Q = new Float32Array(3);
    function programme(vs, fs) {
      var p = gl.createProgram(), u = {}, i, n, nom;
      [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]].forEach(function (x) {
        var s = gl.createShader(x[0]); gl.shaderSource(s, x[1]); gl.compileShader(s);
        if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) console.error('bateau : ' + gl.getShaderInfoLog(s));
        gl.attachShader(p, s); gl.deleteShader(s);
      });
      gl.linkProgram(p);
      if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error('shader du bateau refusé : ' + gl.getProgramInfoLog(p));   // la scène renonce
      for (i = 0, n = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS); i < n; i++) { nom = gl.getActiveUniform(p, i).name.replace('[0]', '');
        u[nom] = gl.getUniformLocation(p, nom); }
      return { p: p, u: u };
    }
    var progBateau = programme(VS, FS), progOmbre = programme(VS, FS_OMBRE), progMer = programme(VS_MER, FS_MER), progCopie = programme(VS_COPIE, FS_COPIE);
    gl.useProgram(progBateau.p); gl.uniform3fv(progBateau.u.uCouleurs, COULEURS); gl.uniform1i(progBateau.u.uCarteCoque, 1);
    gl.uniform1i(progBateau.u.uCarteVoile, 2);
    gl.useProgram(progMer.p); gl.uniform1i(progMer.u.uMasque, 3);
    gl.useProgram(progCopie.p); gl.uniform1i(progCopie.u.uTex, 0); gl.useProgram(null);
    function texture(comparaison) {
      var t = gl.createTexture();
      gl.bindTexture(T2, t);
      [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]
        .concat(comparaison ? [[gl.TEXTURE_COMPARE_MODE, gl.COMPARE_REF_TO_TEXTURE], [gl.TEXTURE_COMPARE_FUNC, gl.LEQUAL]] : [])
        .forEach(function (x) { gl.texParameteri(T2, x[0], x[1]); });
      return t;
    }
    function carteOmbre(taille) {
      var c = { tex: texture(true), fb: gl.createFramebuffer(), taille: taille };
      gl.texStorage2D(T2, 1, gl.DEPTH_COMPONENT24, taille, taille);
      gl.bindFramebuffer(FB, c.fb); gl.framebufferTexture2D(FB, gl.DEPTH_ATTACHMENT, T2, c.tex, 0);
      return c;
    }
    // 512² : la carte d'ombre et le masque couvrent un pion de 80 à 140 px ; 1024² coûtait deux fois plus sans rien montrer de plus
    var coque = carteOmbre(512), voiles = carteOmbre(512), masque = texture(false);
    gl.texStorage2D(T2, 10, gl.R8, 512, 512); gl.texParameteri(T2, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
    gl.bindFramebuffer(FB, coque.fb); gl.framebufferTexture2D(FB, gl.COLOR_ATTACHMENT0, T2, masque, 0);
    var rbCouleur = gl.createRenderbuffer(), rbProfondeur = gl.createRenderbuffer(), fbMulti = gl.createFramebuffer(), texResolue = texture(false),
      fbResolu = gl.createFramebuffer();
    var tamponQuad = gl.createBuffer(), vaoQuad = gl.createVertexArray();
    gl.bindVertexArray(vaoQuad); gl.bindBuffer(AB, tamponQuad); gl.bufferData(AB, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
    gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
    gl.bindVertexArray(null); gl.bindBuffer(AB, null); gl.bindTexture(T2, null);
    gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER, dessinAvant); gl.bindFramebuffer(gl.READ_FRAMEBUFFER, lectureAvant);

    function allouer(w, h, ech) {
      alloue.w = w; alloue.h = h; alloue.ech = ech;
      gl.bindRenderbuffer(RB, rbCouleur); gl.renderbufferStorageMultisample(RB, ech, gl.RGBA8, w, h);
      gl.bindRenderbuffer(RB, rbProfondeur); gl.renderbufferStorageMultisample(RB, ech, gl.DEPTH_COMPONENT24, w, h); gl.bindRenderbuffer(RB, null);
      gl.bindFramebuffer(FB, fbMulti); gl.framebufferRenderbuffer(FB, gl.COLOR_ATTACHMENT0, RB, rbCouleur);
      gl.framebufferRenderbuffer(FB, gl.DEPTH_ATTACHMENT, RB, rbProfondeur);
      gl.activeTexture(gl.TEXTURE0); gl.bindTexture(T2, texResolue); gl.texImage2D(T2, 0, gl.RGBA8, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
      gl.bindTexture(T2, null);
      gl.bindFramebuffer(FB, fbResolu); gl.framebufferTexture2D(FB, gl.COLOR_ATTACHMENT0, T2, texResolue, 0);
    }
    // Triangles rangés par groupe : solides, voiles, fils, hublots, feux.
    function modele(type) {
      if (!TYPES[type]) type = 'cata';
      if (modeles[type]) return modeles[type];
      D = []; graine = 7;
      var mod = TYPES[type](), g = mod.greement, n = D.length / 11, groupes = [[], [], [], [], []], env = [1e9, -1e9, 1e9, -1e9, 1e9, -1e9], i, j, m, v, o = 0;
      for (i = 0; i < n; i++) {
        v = unitaire([D[i * 11 + 3], D[i * 11 + 4], D[i * 11 + 5]]); D[i * 11 + 3] = v[0]; D[i * 11 + 4] = v[1]; D[i * 11 + 5] = v[2];
        m = D[i * 11 + 6];
        if (m !== M.GRAND_VOILE && m !== M.GENOIS && m < M.FEU_BABORD) for (j = 0; j < 3; j++) { env[j * 2] = Math.min(env[j * 2], D[i * 11 + j]);
          env[j * 2 + 1] = Math.max(env[j * 2 + 1], D[i * 11 + j]); }
        if (i % 3 === 0) groupes[m === M.GRAND_VOILE || m === M.GENOIS ? 1 : m === M.FIL ? 2 : m === M.HUBLOT ? 3 : m >= M.FEU_BABORD ? 4 : 0].push(i);
      }
      var donnees = new Float32Array(D.length);
      mod.bornes = [];
      groupes.forEach(function (gr) { gr.forEach(function (i) { for (var x = 0; x < 33; x++) donnees[o++] = D[i * 11 + x]; }); mod.bornes.push(o / 11); });
      mod.enveloppe = env; mod.coque = new Float32Array(mod.coque);
      if (g) {
        mod.gv = new Float32Array([g.mat, g.bome, g.tete - .3, g.longBome - .2]); mod.gv2 = new Float32Array([g.tetiere, g.rond, 0, 0]);
        mod.ge = new Float32Array([g.etai[0] + (g.mat - g.etai[0]) * .035, g.etai[1] + (g.capelage - g.etai[1]) * .035,
          g.etai[0] + (g.mat - g.etai[0]) * .9, g.etai[1] + (g.capelage - g.etai[1]) * .9]);
        mod.ge2 = new Float32Array([g.bordure, g.relevement, 0, 0]);
      }
      mod.vao = gl.createVertexArray(); mod.tampon = gl.createBuffer();
      gl.bindVertexArray(mod.vao); gl.bindBuffer(AB, mod.tampon); gl.bufferData(AB, donnees, gl.STATIC_DRAW);
      [3, 3, 1, 4].forEach(function (taille, a) { gl.enableVertexAttribArray(a); gl.vertexAttribPointer(a, taille, gl.FLOAT, false, 44, [0, 12, 24, 28][a]); });
      gl.bindVertexArray(null); gl.bindBuffer(AB, null); D = null;
      return (modeles[type] = mod);
    }
    function colonne(x, y, z, o, cg, sg, ct, st, cc, sc) { // gîte, tangage, cap
      var x1 = x * cg - z * sg, z1 = x * sg + z * cg, y2 = y * ct - z1 * st;
      rot[o] = x1 * cc + y2 * sc; rot[o + 1] = -x1 * sc + y2 * cc; rot[o + 2] = y * st + z1 * ct;
    }
    function monde(b, E, pilon, x, y, z) { // → Q
      x *= E; y *= E; z *= E;
      Q[0] = b.x + rot[0] * x + rot[3] * y + rot[6] * z; Q[1] = b.y + rot[1] * x + rot[4] * y + rot[7] * z; Q[2] = pilon + rot[2] * x + rot[5] * y + rot[8] * z;
    }

    function dessiner(c) {
      if (c.passe !== 'bateau') return;
      // seules lectures par image : les tampons liés, pour les rendre
      var dessinCarte = gl.getParameter(gl.DRAW_FRAMEBUFFER_BINDING), lectureCarte = gl.getParameter(gl.READ_FRAMEBUFFER_BINDING);
      var b = c.bateau, mod = modele(b.type), g = mod.greement, t = c.temps, W = c.taille[0], H = c.taille[1], mvp = c.mvp;
      var E = b.echelle * b.longueur / 12.8; // modèle de 12,8 m
      var soleil = c.soleil, sd = soleil.dir, nuit = soleil.nuit, elevation = soleil.elevation != null ? soleil.elevation : Math.asin(sd[2]) / RAD;
      // 2 : tout ; 1 : une passe du soleil, une prise, ×2 ; 0 : ni ombre ni masque
      var niveau = c.qualite >= .75 ? 2 : c.qualite > 0 ? 1 : 0, u, i;

      var rel = ((c.vent.dir - b.cap) % 360 + 540) % 360 - 180, twa = Math.abs(rel);
      var ferle = typeof b.ferlage === 'number' ? Math.min(1, Math.max(0, b.ferlage)) : b.moteur || b.auPort ? 1 : 0;
      var voile = g ? 1 - ferle : 0, enMer = b.auPort ? 0 : 1, vrille = .1 + .2 * lisse(40, 170, twa);
      moyenne(c, 0, 1); var bome = SOMME[0] * RAD * voile, cote = SOMME[2];
      moyenne(c, .12, 1.25); var genois = SOMME[1] * RAD * voile, coteG = SOMME[3]; // le génois suit, en retard
      var faseye = Math.max(1 - lisse(24, 36, twa), 1 - lisse(1, 4, c.vent.force)) * voile;
      var gite = (cote * mod.gite * lisse(3, 24, c.vent.force) * lisse(18, 45, twa) * (1 - .9 * lisse(70, 175, twa)) * voile
        + enMer * mod.roulis * (.6 * Math.sin(.9 * t) + .4 * Math.sin(1.53 * t + 1))) * RAD;
      var tangage = (enMer * mod.tangage * (.6 * Math.sin(1.17 * t + .4) + .4 * Math.sin(.71 * t + 2)) + (mod.cabre || 0) * Math.min(1, b.vitesse / 8)) * RAD;
      var pilon = enMer * .06 * Math.sin(1.17 * t + 1.3) * E, cg = Math.cos(gite), sg = Math.sin(gite), ct = Math.cos(tangage), st = Math.sin(tangage);
      var cc = Math.cos(b.cap * RAD), sc = Math.sin(b.cap * RAD);
      colonne(1, 0, 0, 0, cg, sg, ct, st, cc, sc); colonne(0, 1, 0, 3, cg, sg, ct, st, cc, sc); colonne(0, 0, 1, 6, cg, sg, ct, st, cc, sc);

      // Cadrage : l'enveloppe (élargie aux voiles) projetée à l'écran.
      var B = mod.enveloppe, x0 = B[0], x1 = B[1], ouvert = voile ? (g.longBome + 1.5) * Math.sin(Math.min(1.5, Math.abs(bome) + .4)) : 0;
      var X0 = 1e9, X1 = -1e9, Y0 = 1e9, Y1 = -1e9, Lpx = b.longueur * b.echelle / c.mpp * c.dpr, px, py, wx, wy, wz, cw;
      x0 = Math.min(x0, -ouvert); x1 = Math.max(x1, ouvert);
      for (i = 0; i < 8; i++) {
        monde(b, E, pilon, i & 1 ? x1 : x0, B[i & 2 ? 3 : 2], B[i & 4 ? 5 : 4]); wx = Q[0]; wy = Q[1]; wz = Q[2];
        cw = mvp[3] * wx + mvp[7] * wy + mvp[11] * wz + mvp[15];
        if (cw <= 0) return;
        px = ((mvp[0] * wx + mvp[4] * wy + mvp[8] * wz + mvp[12]) / cw * .5 + .5) * W;
        py = ((mvp[1] * wx + mvp[5] * wy + mvp[9] * wz + mvp[13]) / cw * .5 + .5) * H;
        X0 = Math.min(X0, px); X1 = Math.max(X1, px); Y0 = Math.min(Y0, py); Y1 = Math.max(Y1, py);
      }
      var marge = .14 * Lpx + 3; // halos des feux
      X0 = Math.max(0, Math.floor(X0 - marge)); X1 = Math.min(W, Math.ceil(X1 + marge)); Y0 = Math.max(0, Math.floor(Y0 - marge));
      Y1 = Math.min(H, Math.ceil(Y1 + marge));
      if (!(X1 - X0 >= 2 && Y1 - Y0 >= 2)) return;
      var plafond = niveau === 2 ? 768 : 512, ech = Math.min(niveau === 2 ? 4 : 2, maxEch);
      var kk = Math.min(1, plafond / Math.max(X1 - X0, Y1 - Y0)), fw = Math.ceil((X1 - X0) * kk), fh = Math.ceil((Y1 - Y0) * kk);
      if (fw > alloue.w || fh > alloue.h || (fw < alloue.w / 2 && fh < alloue.h / 2) || ech !== alloue.ech) {
        allouer(Math.min(plafond, Math.ceil(fw / 128) * 128), Math.min(plafond, Math.ceil(fh / 128) * 128), ech);
      }
      var nx0 = X0 / W * 2 - 1, nx1 = (X0 + fw / kk) / W * 2 - 1, ny0 = Y0 / H * 2 - 1, ny1 = (Y0 + fh / kk) / H * 2 - 1;
      var ax = 2 / (nx1 - nx0), bx = -(nx1 + nx0) / (nx1 - nx0), ay = 2 / (ny1 - ny0), by = -(ny1 + ny0) / (ny1 - ny0);
      for (i = 0; i < 4; i++) {
        cadre[i * 4] = ax * mvp[i * 4] + bx * mvp[i * 4 + 3]; cadre[i * 4 + 1] = ay * mvp[i * 4 + 1] + by * mvp[i * 4 + 3];
        cadre[i * 4 + 2] = mvp[i * 4 + 2]; cadre[i * 4 + 3] = mvp[i * 4 + 3];
      }

      // Vue du soleil (ou de la lune), orthographique, cadrée sur la sphère de rayon rs.
      var rs = .5 * Math.sqrt((x1 - x0) * (x1 - x0) + (B[3] - B[2]) * (B[3] - B[2]) + (B[5] - B[4]) * (B[5] - B[4])) * E;   // sans Math.hypot : aucune allocation
      var fx = -sd[0], fy = -sd[1], fz = -sd[2], hx = 0, hy = Math.abs(fz) > .99 ? 1 : 0, hz = 1 - hy;
      var qx = fy * hz - fz * hy, qy = fz * hx - fx * hz, qz = fx * hy - fy * hx, ql = Math.sqrt(qx * qx + qy * qy + qz * qz);
      qx /= ql; qy /= ql; qz /= ql; hx = qy * fz - qz * fy; hy = qz * fx - qx * fz; hz = qx * fy - qy * fx;
      monde(b, E, pilon, (x0 + x1) / 2, (B[2] + B[3]) / 2, (B[4] + B[5]) / 2); wx = Q[0]; wy = Q[1]; wz = Q[2];
      lum[0] = qx / rs; lum[4] = qy / rs; lum[8] = qz / rs; lum[12] = -(qx * wx + qy * wy + qz * wz) / rs;
      lum[1] = hx / rs; lum[5] = hy / rs; lum[9] = hz / rs; lum[13] = -(hx * wx + hy * wy + hz * wz) / rs;
      lum[2] = fx / rs; lum[6] = fy / rs; lum[10] = fz / rs; lum[14] = -(fx * wx + fy * wy + fz * wz) / rs;
      lum[3] = lum[7] = lum[11] = 0; lum[15] = 1;

      // Tout l'état utile (MapLibre comprime depthRange pour ses couches '3d').
      gl.depthRange(0, 1); gl.disable(gl.SCISSOR_TEST); gl.disable(gl.STENCIL_TEST); gl.disable(gl.CULL_FACE); gl.colorMask(true, true, true, true);
      gl.disable(gl.POLYGON_OFFSET_FILL); gl.disable(gl.SAMPLE_ALPHA_TO_COVERAGE); gl.blendEquation(gl.FUNC_ADD);
      gl.depthMask(true); gl.enable(gl.DEPTH_TEST); gl.depthFunc(gl.LEQUAL); gl.bindVertexArray(mod.vao);
      for (i = 0; i < 2; i++) { // shader de sommets commun
        u = i ? progBateau.u : progOmbre.u; gl.useProgram(i ? progBateau.p : progOmbre.p);
        gl.uniformMatrix3fv(u.uRot, false, rot); gl.uniform4f(u.uPose, b.x, b.y, pilon, E);
        gl.uniform4f(u.uBorde, bome, genois, -cote * vrille * voile, -coteG * (vrille * .7 + .08) * voile);
        gl.uniform4f(u.uEtat, faseye, t * 1.7 % 1, ferle, ferle);
        if (g) {
          mod.gv2[2] = -cote * .1; mod.ge2[2] = -coteG * .13;
          gl.uniform4fv(u.uGV, mod.gv); gl.uniform4fv(u.uGV2, mod.gv2); gl.uniform4fv(u.uGE, mod.ge); gl.uniform4fv(u.uGE2, mod.ge2);
        }
      }
      // 1. vue du soleil : solides, puis voiles sans écrire la profondeur ; puis la carte des voiles seules
      var voilesSurPont = niveau === 2 && g;
      if (niveau) {
        gl.bindFramebuffer(FB, coque.fb); gl.viewport(0, 0, coque.taille, coque.taille); gl.clearColor(0, 0, 0, 0); gl.clearDepth(1);
        gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
        gl.enable(gl.BLEND); gl.blendEquation(gl.MAX); gl.blendFunc(gl.ONE, gl.ONE); gl.enable(gl.POLYGON_OFFSET_FILL); gl.polygonOffset(1.5, 3);
        gl.useProgram(progOmbre.p); gl.uniformMatrix4fv(progOmbre.u.uVP, false, lum);
        gl.drawArrays(TRI, 0, mod.bornes[0]);
        if (g) { gl.depthMask(false); gl.drawArrays(TRI, mod.bornes[0], mod.bornes[1] - mod.bornes[0]); gl.depthMask(true); }
        if (voilesSurPont) {
          gl.bindFramebuffer(FB, voiles.fb); gl.viewport(0, 0, voiles.taille, voiles.taille); gl.clear(gl.DEPTH_BUFFER_BIT);
          gl.drawArrays(TRI, mod.bornes[0], mod.bornes[1] - mod.bornes[0]);
        }
        gl.blendEquation(gl.FUNC_ADD); gl.disable(gl.POLYGON_OFFSET_FILL);
      }
      // 2. le bateau dans le tampon ×4, puis la nuit les feux
      gl.bindFramebuffer(FB, fbMulti); gl.viewport(0, 0, fw, fh); gl.clearColor(0, 0, 0, 0); gl.clearDepth(1);
      gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      gl.activeTexture(gl.TEXTURE3); gl.bindTexture(T2, niveau ? masque : null);
      if (niveau) gl.generateMipmap(T2);
      gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
      u = progBateau.u; gl.useProgram(progBateau.p);
      gl.uniformMatrix4fv(u.uVP, false, cadre); gl.uniformMatrix4fv(u.uLum, false, lum); gl.uniform3f(u.uOeil, c.camera[0], c.camera[1], c.camera[2]);
      gl.uniform3fv(u.uSol, sd); gl.uniform3fv(u.uSolC, soleil.couleur); gl.uniform3fv(u.uAmb, soleil.ambiante);
      gl.uniform3fv(u.uZen, soleil.ciel.zenith); gl.uniform3fv(u.uHor, soleil.ciel.horizon);
      gl.uniform1f(u.uNuit, nuit); gl.uniform2f(u.uFerle, ferle, ferle); gl.uniform2f(u.uTexel, 1 / coque.taille, 1 / voiles.taille);
      gl.uniform4f(u.uOmbre, niveau ? 1 : 0, niveau === 2 ? 4 : 1, Math.max(.06 * E, 3 * rs / voiles.taille), voilesSurPont ? 1 : 0);
      gl.uniform4f(u.uFeux, enMer, (b.moteur || !g) && !b.auPort ? 1 : 0, b.auPort ? 1 : 0, lisse(.25, .8, nuit));
      gl.uniform4f(u.uPix, Lpx * kk / 12.8, fw, fh, 0); gl.uniform2f(u.uHalo, .16 * Lpx * kk / fw, .16 * Lpx * kk / fh);
      gl.activeTexture(gl.TEXTURE1); gl.bindTexture(T2, niveau ? coque.tex : null);
      gl.activeTexture(gl.TEXTURE2); gl.bindTexture(T2, voilesSurPont ? voiles.tex : null);
      gl.drawArrays(TRI, 0, mod.bornes[3]);
      if (nuit > .25) { gl.depthMask(false); gl.drawArrays(TRI, mod.bornes[3], mod.bornes[4] - mod.bornes[3]); gl.depthMask(true); }
      gl.bindFramebuffer(gl.READ_FRAMEBUFFER, fbMulti); gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER, fbResolu);
      gl.blitFramebuffer(0, 0, fw, fh, 0, 0, fw, fh, gl.COLOR_BUFFER_BIT, gl.NEAREST);
      // 3. sur la carte (viewport plein, comme MapLibre) : ombre et occlusion sur l'eau, puis le bateau
      gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER, dessinCarte); gl.bindFramebuffer(gl.READ_FRAMEBUFFER, lectureCarte);
      gl.viewport(0, 0, gl.drawingBufferWidth, gl.drawingBufferHeight); gl.disable(gl.DEPTH_TEST); gl.bindVertexArray(vaoQuad);
      var hl = Math.sqrt(sd[0] * sd[0] + sd[1] * sd[1]), ox = hl > 1e-3 ? -sd[0] / hl : 0, oy = hl > 1e-3 ? -sd[1] / hl : -1;
      var portee = Math.min(B[5] * E * hl / Math.max(sd[2], .05), 2.4 * 12.8 * E), r0 = .55 * Math.sqrt((x1 - x0) * (x1 - x0) + (B[3] - B[2]) * (B[3] - B[2])) * E;
      u = progMer.u; gl.useProgram(progMer.p); gl.uniformMatrix4fv(u.uVP, false, mvp); gl.uniformMatrix4fv(u.uLum, false, lum);
      gl.uniform4f(u.uCadre, b.x + ox * portee / 2, b.y + oy * portee / 2, ox, oy); gl.uniform2f(u.uDemi, portee / 2 + r0, r0 * 1.4);
      gl.uniform4f(u.uBateau, b.x, b.y, sc, cc); gl.uniform4fv(u.uCoque, mod.coque); gl.uniform4f(u.uPortee, Math.max(portee, r0), r0, E, 0);
      gl.uniform4f(u.uForce, .5 * (1 - .6 * nuit) * (.45 + .55 * Math.max(nuit, lisse(3, 30, elevation))), .42, niveau ? 1 : 0, coque.taille * E / (2 * rs));
      gl.drawArrays(BANDE, 0, 4);
      u = progCopie.u; gl.useProgram(progCopie.p); gl.activeTexture(gl.TEXTURE0); gl.bindTexture(T2, texResolue);
      gl.uniform4f(u.uRe, nx0, ny0, nx1, ny1); gl.uniform2f(u.uUV, fw / alloue.w, fh / alloue.h);
      gl.drawArrays(BANDE, 0, 4);
      gl.bindTexture(T2, null); gl.activeTexture(gl.TEXTURE1); gl.bindTexture(T2, null); gl.activeTexture(gl.TEXTURE2); gl.bindTexture(T2, null);
      gl.activeTexture(gl.TEXTURE3); gl.bindTexture(T2, null); gl.activeTexture(gl.TEXTURE0); gl.bindVertexArray(null); gl.bindBuffer(AB, null);
    }
    function liberer() {
      Object.keys(modeles).forEach(function (k) { gl.deleteBuffer(modeles[k].tampon); gl.deleteVertexArray(modeles[k].vao); });
      [progBateau, progOmbre, progMer, progCopie].forEach(function (p) { gl.deleteProgram(p.p); });
      [coque, voiles].forEach(function (c) { gl.deleteTexture(c.tex); gl.deleteFramebuffer(c.fb); });
      gl.deleteTexture(masque); gl.deleteTexture(texResolue); [fbMulti, fbResolu].forEach(gl.deleteFramebuffer, gl);
      [rbCouleur, rbProfondeur].forEach(gl.deleteRenderbuffer, gl);
      gl.deleteBuffer(tamponQuad); gl.deleteVertexArray(vaoQuad); modeles = {};
    }
    return { dessiner: dessiner, liberer: liberer };
  }

  window.portolea = window.portolea || {};
  window.portolea.cine3d = window.portolea.cine3d || {};
  window.portolea.cine3d.bateau = { creer: creer };
})();
