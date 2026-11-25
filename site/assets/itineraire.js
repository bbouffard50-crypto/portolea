/* Portolea — moteur d'itinéraire (D040, docs/ITINERAIRE.md) : calcul seul, sans page ni réseau.
   Entrée : les données de assets/itineraire.json (site/itineraire_donnees.py) et une demande : départ, retour, destinations
   souhaitées (`visiter`), dates (`debut`, `fin`) ou seulement `nuits` et `mois`, bateau, équipage.
   Sortie : un programme jour par jour, avec le calcul de chaque étape, les ponts, les formalités et la marge avant la nuit.
   Tout est déterministe : mêmes données, même demande, même programme. Les constantes de REGLES sont les hypothèses du §2 au §5,
   que la demande peut régler (`reglages` : voile, moteur, marge, seuilMoteur ; seuilMoteur à 0 : toujours à la voile). Un programme n'est pas une route de navigation. */
(function () {
  'use strict';
  var RAD = Math.PI / 180, MIN = 60000, H = 3600000, JOUR = 86400000;

  var REGLES = {
    // Vitesse de plan en nœuds (voile, moteur) selon la longueur en pieds : moyennes constatées en traversée, pas des pointes.
    mono: [[32, 4.5, 5], [38, 5, 5.5], [46, 5.5, 6], [53, 6, 6.5], [999, 6.5, 7]],
    cata: [[43, 5.5, 6.5], [48, 6, 7], [999, 6.5, 7.5]],
    moteur: { moteur_lent: 8, moteur_semi: 14, moteur_rapide: 22 },
    rapideExpose: 12,          // nœuds : un bateau planant ralentit dans la mer du large
    pres: { mono: 45, cata: 55 },                 // degrés du vent en dessous desquels on louvoie
    louvoyage: { mono: 1.4, cata: 1.7 },          // distance parcourue en tirant des bords
    coef: { louvoyage: 0.75, pres: 0.85, travers: 1, arriere: 0.85 },
    detour: { pres: 1.05, arriere: 1.05 },
    ventPlein: 12,             // nœuds de vent à partir desquels la vitesse de plan est tenue
    devent: 0.5,               // part du vent qui reste sous le vent d'une terre
    canal: 6.5 / 5.5,          // à la voile dans un canal entre deux îles : l'alizé y est renforcé, le catamaran de référence
                               // (5,5 nœuds de plan) y marche à 6,5 nœuds (fondateur, 25/11/2026)
    faceMer: 0.8,              // au moteur, face à la mer (moins de 60° du vent)
    courant: 0.5,              // nœuds portant à l'ouest dans les canaux
    seuilMoteur: 0.75,         // part de la vitesse de plan sous laquelle on passe au moteur (4 nœuds pour 5,5 nœuds de plan)
    marge: 0.15, manoeuvres: 0.5, etapeMin: 1,     // marge sur la durée, heures d'appareillage et de mouillage, durée minimale
    auVent: 0.5,               // un mille exposé à la mer du large (côte au vent d'une île) compte 1,5 fois dans le choix de la route :
                               // assez pour longer les îles sous le vent, pas assez pour détourner une traversée vers une escale au vent
    depart: 510, departTot: 420, etapeLongue: 5,  // 8 h 30 ; 7 h quand l'étape dépasse 5 heures
    traversee: 8,              // heures : au-delà, une traversée ; on appareille au lever du soleil
    margeNuit: { large: 90, normale: 60 },        // minutes avant le coucher du soleil
    // Milles et heures d'une étape de jour. Confirmé : toutes les traversées de jour entre deux îles (Sainte-Lucie → Bequia,
    // 54 milles) ; la lumière du jour fait le reste. Junior : on reste près des côtes.
    niveau: { junior: { nm: 20, h: 4 }, confirme: { nm: 60, h: 10.5 }, expert: { nm: 75, h: 11.5 } },
    rythme: { detente: { nm: [8, 15], repos: 1 / 3, grandes: 1 }, equilibre: { nm: [15, 25], repos: 1 / 5, grandes: 1 },
              intense: { nm: [25, 40], repos: 0, grandes: 2 } },
    grande: 25, grandeDeTrop: 4,   // milles d'une « grande étape » ; points perdus quand elle dépasse la part du rythme
    premiere: 3, premiereTard: 1, tard: 900,      // heures de la première étape ; 1 heure si le départ est après 15 h
    priseEnMain: 600,          // 10 h : premier appareillage d'un bateau loué quand l'équipage a embarqué la veille au soir
                               // (inventaire et mise en main le matin : aucun programme de loueur ne part avant)
    priseRoute: 5.25,          // heures de mer au plus ce jour-là, même en route vers une destination : parti à 10 h, on mouille vers 15 h
    margeRetour: 60,           // minutes entre l'arrivée au port de retour et l'heure de restitution : plein et état des lieux
    derniere: 2,               // heures de la dernière étape quand le retour est le matin
    nuitEnMer: { nm: [60, 130], depart: [900, 1020], arriveeMax: 720 },
    pont: 15,                  // minutes pour franchir un pont
    interne: 60,               // minutes de formalité à chaque port d'un pays qui l'exige
    bureauInconnu: [[540, 720]],                  // heures supposées d'un bureau sans horaires : 9 h-12 h en semaine
    avitaillement: { famille: 3, autres: 4 },     // jours entre deux escales où l'on trouve des commerces
    eau: 7,                    // nuits entre deux points d'eau (réservoirs d'un bateau de location, usage économe)
    classique: 2,              // points d'une escale où tous les programmes du secteur passent la nuit ; en proportion sinon
    classiqueVoeu: 3,          // de plus, la première fois, pour un coin classique de la destination (les Tobago Cays, Salt Whistle Bay)
    inconnue: 3.5,             // note au plus d'une escale que le guide ne connaît que par son nom
    sansAvis: 4.5,             // note au plus d'une escale sans avis sur la nuit (port de commerce, baie sans note) : on y passe, on n'y séjourne pas
    rouleur: 1.5,              // points en moins pour la nuit au port d'entrée d'un pays fermé (voir fermes), que le roulis classe « de jour »
    pause: { note: 7, detour: 3, duree: 120, etape: 3 },
    saut: 1.5,                 // milles : en dessous, changer d'escale n'est pas une navigation
    repos: { note: 7, jour: 2, du: 5 },           // un jour sans navigation : escale notée 7 au moins, pas avant le troisième jour ;
                               // points du repos quand il est dû (un jour sur trois ou sur cinq selon le rythme)
    cap: { poids: 0.12, max: 2.5, rayon: 0.35 },   // points par mille gagné : on s'éloigne la première moitié, jusqu'au rayon
                               // (part des milles de la croisière au rythme choisi), on revient la seconde
    deja: 5, evite: 3,         // points perdus à revenir sur une escale, ou à reprendre celle d'un programme déjà proposé
    voeu: 30,                  // points d'approche d'une destination souhaitée, gagnés à mesure qu'on s'en approche
    proche: 0.08,              // points perdus par mille entre deux escales d'une destination souhaitée
    sejour: 5, ile: 3, coin: 1.5, // points par nuit passée dans une destination souhaitée, et pour un coin nouveau (à plus de 1,5 mille
                               // des escales déjà faites là-bas) : on fait le tour de l'archipel plutôt que du même mouillage
    sortieValide: 24,          // heures pour quitter un pays après la clearance de sortie, quand la table ne le dit pas
    faisceau: 12, faisceauVoeu: 3   // états gardés par jour ; trois fois plus quand une destination est souhaitée
  };

  function milles(a, b) {
    var la = a[1] * RAD, lb = b[1] * RAD;
    var h = Math.pow(Math.sin((lb - la) / 2), 2) + Math.cos(la) * Math.cos(lb) * Math.pow(Math.sin((b[0] - a[0]) * RAD / 2), 2);
    return 2 * 3440.065 * Math.asin(Math.sqrt(h));
  }

  function cap(a, b) {
    var la = a[1] * RAD, lb = b[1] * RAD, dl = (b[0] - a[0]) * RAD;
    return (Math.atan2(Math.sin(dl) * Math.cos(lb), Math.cos(la) * Math.sin(lb) - Math.sin(la) * Math.cos(lb) * Math.cos(dl)) / RAD + 360) % 360;
  }

  function ecart(a, b) { var d = Math.abs(a - b) % 360; return d > 180 ? 360 - d : d; }

  /* Lever et coucher du soleil (ms UTC) pour la date civile dont `minuit` est le minuit UTC : formules de la NOAA. */
  function soleil(la, lo, minuit) {
    var d = new Date(minuit), n = Math.floor((minuit - Date.UTC(d.getUTCFullYear(), 0, 1)) / JOUR);
    var g = 2 * Math.PI / 365 * (n + 0.2);   // vers midi aux Antilles
    var eq = 229.18 * (0.000075 + 0.001868 * Math.cos(g) - 0.032077 * Math.sin(g) - 0.014615 * Math.cos(2 * g) - 0.040849 * Math.sin(2 * g));
    var decl = 0.006918 - 0.399912 * Math.cos(g) + 0.070257 * Math.sin(g) - 0.006758 * Math.cos(2 * g) + 0.000907 * Math.sin(2 * g)
               - 0.002697 * Math.cos(3 * g) + 0.00148 * Math.sin(3 * g);
    var ha = Math.acos(Math.cos(90.833 * RAD) / (Math.cos(la * RAD) * Math.cos(decl)) - Math.tan(la * RAD) * Math.tan(decl)) / RAD;
    return { lever: minuit + (720 - 4 * (lo + ha) - eq) * MIN, coucher: minuit + (720 - 4 * (lo - ha) - eq) * MIN };
  }

  /* Vitesses de plan d'un bateau {type, longueur en mètres}, réglables par {voile, moteur}. */
  function vitesses(bateau, reglages) {
    var pieds = (bateau.longueur || 12.8) / 0.3048, r = reglages || {}, v;
    if (REGLES.moteur[bateau.type]) v = { voile: 0, moteur: REGLES.moteur[bateau.type] };
    else {
      var table = REGLES[bateau.type === 'mono' ? 'mono' : 'cata'], ligne = table.filter(function (l) { return pieds < l[0]; })[0];
      v = { voile: ligne[1], moteur: ligne[2] };
    }
    if (r.voile && v.voile) v.voile = r.voile;
    if (r.moteur) v.moteur = r.moteur;
    return v;
  }

  var formats = {}, decalages = {};
  /* Minutes d'avance d'un fuseau sur l'heure universelle à l'instant donné (négatif aux Antilles). Gardé par fuseau et par
     heure : le calcul d'un programme le demande des dizaines de milliers de fois. */
  function decalage(zone, ms) {
    var cle = zone + '|' + Math.floor(ms / H);
    if (decalages[cle] !== undefined) return decalages[cle];
    var f = formats[zone] || (formats[zone] = new Intl.DateTimeFormat('en-US', { timeZone: zone, hourCycle: 'h23', year: 'numeric',
      month: 'numeric', day: 'numeric', hour: 'numeric', minute: 'numeric', second: 'numeric' }));
    var p = {};
    f.formatToParts(new Date(ms)).forEach(function (x) { p[x.type] = +x.value; });
    return (decalages[cle] = Math.round((Date.UTC(p.year, p.month - 1, p.day, p.hour, p.minute, p.second) - ms) / MIN));
  }

  function hhmm(minutes) {
    var m = Math.round(minutes);
    return ('0' + Math.floor(m / 60) % 24).slice(-2) + ':' + ('0' + m % 60).slice(-2);
  }

  function creer(D) {
    var lieux = D.lieux, parCle = {}, voisins = D.noeuds.map(function () { return []; }), arbres = {}, etapes = {}, courant = {};
    lieux.forEach(function (l, i) { l.i = i; parCle[l.k] = l; });
    /* Pays fermés : ils ont des ports d'entrée, mais aucun où dormir d'après les fiches (tous « de jour », réglementés sans avis…). */
    var fermes = {}, ouverts = {};
    lieux.forEach(function (l) {
      var c = D.clearance[l.k];
      if (!c || c.en === 0) return;
      var dort = l.st !== 'interdit' && l.t !== 'r' && l.nuit !== 'jour' && !(l.rep && !l.nuit) && !(l.st === 'restreint' && l.note == null && !l.nuit && (l.us || {}).nuit == null);
      if (dort) ouverts[l.p] = 1; else if (!ouverts[l.p]) fermes[l.p] = 1;
    });
    Object.keys(ouverts).forEach(function (p) { delete fermes[p]; });
    D.aretes.forEach(function (a) {
      var nm = milles(D.noeuds[a[0]], D.noeuds[a[1]]);
      voisins[a[0]].push([a[1], nm, a[2] / 10, a[3] / 10]);
      voisins[a[1]].push([a[0], nm, a[2] / 10, a[3] / 10]);
    });

    /* Routes depuis un nœud : nœud précédent et milles parcourus (`dist`) sur la route choisie. La route est la moins chère, pas
       la plus courte : un mille exposé à la mer du large (côte au vent d'une île) compte REGLES.auVent fois plus, si bien qu'on
       longe les îles sous le vent, comme le font les équipages aux Antilles, sauf quand l'escale est elle-même au vent.
       `borne` (milles) : on s'arrête là, les nœuds plus lointains restent à l'infini (les escales d'un jour sont près). */
    function arbre(source, borne) {
      var lim = borne || Infinity, garde = arbres[source], cher = 1 + REGLES.auVent;
      if (garde && garde.borne >= lim) return garde;
      var n = D.noeuds.length, dist = new Float64Array(n).fill(Infinity), cout = new Float64Array(n).fill(Infinity), avant = new Int32Array(n).fill(-1), tas = [[0, source]];
      dist[source] = 0; cout[source] = 0;
      while (tas.length) {
        if (tas[0][0] > lim * cher) {   // tout ce qui reste dans le tas est au-delà de la borne, même tout au vent
          for (var x = 0; x < n; x++) if (dist[x] > lim) { dist[x] = Infinity; avant[x] = -1; }
          break;
        }
        var haut = tas[0], dernier = tas.pop();
        if (tas.length) {  // on redescend le dernier depuis la racine
          var i = 0;
          for (;;) {
            var g = 2 * i + 1, d = g + 1, m = g;
            if (g >= tas.length) break;
            if (d < tas.length && tas[d][0] < tas[g][0]) m = d;
            if (tas[m][0] >= dernier[0]) break;
            tas[i] = tas[m]; i = m;
          }
          tas[i] = dernier;
        }
        if (haut[0] > cout[haut[1]]) continue;
        voisins[haut[1]].forEach(function (v) {
          var c = haut[0] + v[1] * (1 + REGLES.auVent * v[2]);   // v[2] : part de l'arête exposée à la mer du large
          if (c < cout[v[0]]) {
            cout[v[0]] = c; dist[v[0]] = dist[haut[1]] + v[1]; avant[v[0]] = haut[1];
            var j = tas.length;
            tas.push(null);
            while (j > 0 && tas[(j - 1) >> 1][0] > c) { tas[j] = tas[(j - 1) >> 1]; j = (j - 1) >> 1; }
            tas[j] = [c, v[0]];
          }
        });
      }
      if (!isFinite(lim * cher)) return (arbres[source] = { dist: dist, avant: avant, borne: lim });
      for (var y = 0; y < n; y++) if (dist[y] > lim) { dist[y] = Infinity; avant[y] = -1; }
      return (arbres[source] = { dist: dist, avant: avant, borne: lim });
    }

    var LOCAL = 140;   // milles : au-delà d'une nuit en mer, aucune étape
    /* Milles par la mer entre deux escales ; l'infini au-delà de LOCAL. */
    function distance(a, b) { return arbre(a.nd, LOCAL).dist[b.nd] + (a.ec || 0) + (b.ec || 0); }

    /* Vent moyen du mois (1 à 12) dans la case de 2° du point, ou de la case de mer la plus proche. */
    function vent(la, lo, mois) {
      var cla = 2 * Math.round((la - 1) / 2) + 1, clo = 2 * Math.round((lo - 1) / 2) + 1, mieux = null, pres = 1e9;
      for (var a = -2; a <= 2; a += 2) for (var o = -2; o <= 2; o += 2) {
        var c = D.vent[(cla + a) + ',' + (clo + o)], d = Math.abs(cla + a - la) + Math.abs(clo + o - lo);
        if (c && c[mois - 1] && d < pres) { pres = d; mieux = c[mois - 1]; }
      }
      return mieux ? { dir: mieux[0], force: mieux[1] } : { dir: 80, force: 14 };
    }

    /* Temps (heures) et nature d'un tronçon, en trois parts calculées à part : exposée à la mer du large (mer formée,
       courant), déventée sous une terre large (vent réduit), abritée de la mer mais dans le vent (mer plate, vent entier). */
    function troncon(nm, route, expo, devente, v, w, bateau, r) {
      var angle = ecart(route, w.dir), voilier = v.voile > 0, coque = bateau.type === 'mono' ? 'mono' : 'cata';
      var allure = angle < REGLES.pres[coque] ? 'louvoyage' : angle < 60 ? 'pres' : angle <= 150 ? 'travers' : 'arriere';
      var res = { heures: 0, parcouru: 0, moteur: 0, allure: allure };
      [[expo, true, 1], [devente, false, REGLES.devent], [1 - expo - devente, false, 1]].forEach(function (p) {
        if (p[0] <= 1e-9) return;
        var d = nm * p[0], force = w.force * p[2], vit, moteur = !voilier, fd = 1;
        if (voilier) {
          var porte = v.voile * Math.min(1, force / REGLES.ventPlein);   // ce que le vent permet, toutes allures confondues
          vit = porte * REGLES.coef[allure] * (p[1] ? REGLES.canal : 1);
          fd = allure === 'louvoyage' ? REGLES.louvoyage[coque] : REGLES.detour[allure] || 1;
          // Au moteur par petit temps ou dans le dévent, et au près quand la voile avance de moins de `seuilMoteur` nœuds vers le but.
          if (porte < r.seuilMoteur || ((allure === 'louvoyage' || allure === 'pres') && vit / fd < r.seuilMoteur)) moteur = true;
        }
        if (moteur) {
          fd = 1;
          vit = bateau.type === 'moteur_rapide' && p[1] ? Math.min(v.moteur, REGLES.rapideExpose) : v.moteur;
          if (p[1] && angle < 60) vit *= REGLES.faceMer;
        }
        if (p[1]) vit += REGLES.courant * Math.cos((route - 270) * RAD);
        var h = d * fd / Math.max(vit, 1);
        res.heures += h; res.parcouru += d * fd;
        if (moteur) res.moteur += h;
      });
      return res;
    }

    /* Étape entre deux escales pour un bateau et un mois : milles, heures (marge et manœuvres comprises), détail du calcul. */
    function etape(a, b, bateau, mois, reglages) {
      // Une table par bateau, mois et réglages ; la dernière est gardée sous la main (un programme en demande des milliers).
      if (courant.bateau !== bateau || courant.mois !== mois || courant.reglages !== reglages) {
        var sig = mois + '|' + bateau.type + '|' + bateau.longueur + '|' + JSON.stringify(reglages || {});
        courant = { bateau: bateau, mois: mois, reglages: reglages, table: etapes[sig] || (etapes[sig] = new Map()) };
      }
      var etapes_ = courant.table, cle = a.i * 8192 + b.i;
      if (etapes_.has(cle)) return etapes_.get(cle);
      var r = { seuilMoteur: null, marge: REGLES.marge };
      Object.keys(reglages || {}).forEach(function (k) { if (reglages[k] != null) r[k] = reglages[k]; });
      var t = arbre(a.nd, LOCAL);
      if (!isFinite(t.dist[b.nd])) t = arbre(a.nd);
      if (!isFinite(t.dist[b.nd])) { etapes_.set(cle, null); return null; }
      var v = vitesses(bateau, r), noeuds = [b.nd], n = b.nd;
      if (r.seuilMoteur == null) r.seuilMoteur = REGLES.seuilMoteur * v.voile;   // en nœuds quand l'équipage le règle, sinon en part de la vitesse de plan
      while (t.avant[n] >= 0) { n = t.avant[n]; noeuds.push(n); }
      noeuds.reverse();
      var w = vent((a.la + b.la) / 2, (a.lo + b.lo) / 2, mois);
      var res = { nm: 0, parcouru: 0, brut: 0, moteur: 0, expose: 0, devente: 0, vent: w, trace: noeuds.map(function (x) { return D.noeuds[x]; }), allures: {} };
      for (var i = 0; i + 1 < noeuds.length; i++) {
        var p = D.noeuds[noeuds[i]], q = D.noeuds[noeuds[i + 1]];
        var arete = voisins[noeuds[i]].filter(function (x) { return x[0] === noeuds[i + 1]; })[0];
        var s = troncon(arete[1], cap(p, q), arete[2], arete[3], v, w, bateau, r);
        res.nm += arete[1]; res.parcouru += s.parcouru; res.brut += s.heures; res.moteur += s.moteur;
        res.expose += arete[1] * arete[2]; res.devente += arete[1] * arete[3];
        res.allures[s.allure] = (res.allures[s.allure] || 0) + s.heures;
      }
      var acces = (a.ec || 0) + (b.ec || 0);   // du point d'accès à l'escale, au moteur
      res.nm += acces; res.parcouru += acces; res.brut += acces / v.moteur; res.moteur += acces / v.moteur;
      res.expose = res.nm ? res.expose / res.nm : 0; res.devente = res.nm ? res.devente / res.nm : 0;
      res.partMoteur = res.brut ? res.moteur / res.brut : 0;
      res.allure = res.partMoteur >= 0.6 ? 'moteur' : Object.keys(res.allures).sort(function (x, y) { return res.allures[y] - res.allures[x]; })[0] || 'travers';
      res.vitesse = res.brut ? res.nm / res.brut : 0;   // vitesse utile vers le but, avant marge
      res.marge = r.marge;
      res.heures = Math.max(REGLES.etapeMin, Math.ceil((res.brut * (1 + r.marge) + REGLES.manoeuvres) * 4 - 1e-9) / 4);
      res.nm = Math.round(res.nm * 10) / 10; res.parcouru = Math.round(res.parcouru * 10) / 10;
      etapes_.set(cle, res);
      return res;
    }

    function territoire(pays) { return D.formalites[pays] ? D.formalites[pays].t : pays; }

    /* Suite de ponts ouverts à franchir depuis la mer pour atteindre l'escale : [] sans pont, null si aucun accès n'est sûr.
       Seul l'accès direct (la première suite) compte : la route de la carte passe par lui. Un détour par l'intérieur d'un lagon
       (Marina Royale par Simpson Bay puis le Causeway, quand Sandy Ground est incertain) n'est pas tracé : pas d'escale alors. */
    function ponts(l) {
      var suites = D.acces[l.k];
      if (!suites) return [];
      return suites[0].every(function (p) { return D.ponts[p].etat === 'ouvert'; }) ? suites[0].map(function (p) { return D.ponts[p]; }) : null;
    }

    function programme(demande, options) {
      var o = options || {}, depart = parCle[demande.depart], retour = parCle[demande.retour || demande.depart];
      if (!depart || !retour) return { erreur: 'Escale de départ ou de retour inconnue.' };
      var jourDe = function (texte) { var x = texte.split('-'); return Date.UTC(+x[0], x[1] - 1, +x[2]); };
      var base, suppose = !demande.debut;
      if (demande.debut) base = jourDe(demande.debut);
      else {   // premier samedi à partir du 8 du mois : le jour habituel d'un embarquement
        var auj = new Date(), m = +demande.mois || auj.getUTCMonth() + 1;
        base = Date.UTC(+demande.annee || auj.getUTCFullYear() + (m < auj.getUTCMonth() + 1 ? 1 : 0), m - 1, 8);
        base += (6 - new Date(base).getUTCDay() + 7) % 7 * JOUR;
      }
      var nuits = demande.fin ? Math.round((jourDe(demande.fin) - base) / JOUR) : +demande.nuits;
      if (!(nuits >= 1 && nuits <= 30) || nuits % 1) return { erreur: 'La croisière doit durer de 1 à 30 nuits, en nuits entières.' };
      var bateau = demande.bateau || { type: 'cata', longueur: 12.8, tirant: 1.3 };
      var niveau = REGLES.niveau[demande.niveau] ? demande.niveau : 'confirme', cap_ = REGLES.niveau[niveau];
      var famille = demande.equipage === 'famille_enfants' || demande.equipage === 'famille';
      var loue = demande.loue !== false, style = demande.style || 'mix';
      var mois = new Date(base).getUTCMonth() + 1, jourAn = mois * 100 + new Date(base).getUTCDate();
      var noel = jourAn >= 1215 || jourAn <= 131;   // vents de Noël
      var ordre = ['detente', 'equilibre', 'intense'], nomRythme = REGLES.rythme[demande.rythme] ? demande.rythme : 'equilibre';
      if (noel && (niveau === 'junior' || famille) && nomRythme !== 'detente') nomRythme = ordre[ordre.indexOf(nomRythme) - 1];
      var rythme = REGLES.rythme[nomRythme], v = vitesses(bateau, demande.reglages);
      var nuitPermise = demande.nuit && demande.nuit !== 'non' && niveau === 'expert' && (!loue || demande.derogation);
      var heureDepart = minutes(demande.heureDepart, loue ? 1020 : 540), heureRetour = minutes(demande.heureRetour, 600);   // à bord à 17 h en location, 9 h sur son bateau
      // Embarquement en fin de journée sur un bateau loué : nuit à bord au port, mise en main le lendemain matin.
      var soir = loue && heureDepart >= REGLES.tard;
      var versRetour = arbre(retour.nd).dist, duDepart = arbre(depart.nd).dist, imposes = demande.imposes || {};
      var limiteAvit = REGLES.avitaillement[famille ? 'famille' : 'autres'];
      var reposCible = Math.floor(nuits * rythme.repos + 1e-9);
      var dernierMax = heureRetour <= 720 ? REGLES.derniere : 4;
      var rayon = nuits * (rythme.nm[0] + rythme.nm[1]) / 2 * REGLES.cap.rayon;   // milles : où une boucle fait demi-tour

      function minutes(texte, defaut) {
        var m = /^(\d{1,2}):(\d\d)$/.exec(texte || '');
        return m ? +m[1] * 60 + +m[2] : defaut;
      }
      function zone(l) { return D.fuseaux[l.p] || 'America/Martinique'; }
      function instant(j, min, l) { var t = base + j * JOUR + min * MIN; return t - decalage(zone(l), t) * MIN; }
      function local(ms, j, l) { return (ms + decalage(zone(l), ms) * MIN - base - j * JOUR) / MIN; }  // minutes depuis le minuit du jour j
      function semaine(j) { return (new Date(base + j * JOUR).getUTCDay() + 6) % 7; }                  // 0 = lundi
      function soleilDe(l, j) { return soleil(l.la, l.lo, base + j * JOUR); }

      /* Destinations souhaitées (`visiter` : clés d'escale, d'île, d'archipel ou de pays, avec les zones qui leur sont liées) :
         atteinte par une nuit sur place. `dist` : milles de chaque nœud à l'escale la plus proche de la destination ; `d0` :
         depuis le départ. `masque[i]` : les destinations dont l'escale i fait partie. */
      var masque = new Int32Array(lieux.length);
      var inconnus = [], voeux = (demande.visiter || []).map(function (w) {
        var zones = [w].concat((D.liees || {})[w] || []);
        var cibles = lieux.filter(function (l) { return zones.some(function (z) { return l.k === z || l.z === z || (l.z || '').indexOf(z + '/') === 0; }); });
        if (!cibles.length) { inconnus.push(w); return null; }
        var dist = new Float64Array(D.noeuds.length).fill(Infinity);
        cibles.forEach(function (c) {
          var t = arbre(c.nd).dist;
          for (var x = 0; x < dist.length; x++) if (t[x] < dist[x]) dist[x] = t[x];
        });
        return { cle: w, cibles: cibles, dist: dist, d0: Math.max(1, dist[depart.nd]) };
      }).filter(Boolean), tousFaits = (1 << voeux.length) - 1, enVoeu = voeux.length > 0;
      voeux.forEach(function (w, x) { w.cibles.forEach(function (c) { masque[c.i] |= 1 << x; }); });
      /* Points d'approche des destinations : entiers une fois sur place, en proportion du chemin fait sinon. Ils guident la
         recherche vers la destination sans changer le classement final : tout programme qui l'atteint les touche en entier. */
      function acquis(l, faits) {
        return voeux.reduce(function (s, w, x) {
          return s + REGLES.voeu * (faits >> x & 1 ? 1 : Math.max(0, Math.min(1, 1 - w.dist[l.nd] / w.d0)) * 0.9);
        }, 0);
      }
      /* Un coin nouveau de la destination : aucune escale déjà faite là-bas à moins de quelques milles. */
      function nouveau(e, b) { return e.coins.every(function (c) { return milles(c, [b.lo, b.la]) > REGLES.coin; }); }

      /* Escales à portée de la croisière : aller et retour tiennent dans les milles que ses jours permettent. */
      var portee = voeux.reduce(function (r, w) { return Math.max(r, 2 * w.d0 + 60); }, nuits * 30 + 40);
      var region = lieux.filter(function (l) { return duDepart[l.nd] + versRetour[l.nd] <= portee; });

      /* Première minute (du jour j, locale) ≥ `apres` où une formalité de `duree` minutes tient dans les heures du bureau. */
      function fenetre(c, j, apres, duree) {
        var plages = Object.keys(c.h).length ? c.h[semaine(j)] || [] : semaine(j) < 5 ? REGLES.bureauInconnu : [];
        for (var i = 0; i < plages.length; i++) {
          var debut = Math.max(plages[i][0], apres);
          if (debut + duree <= plages[i][1]) return debut;
        }
        return null;
      }
      function ouverture(pont, sens, j, apres) {
        if (pont.j.indexOf(semaine(j)) < 0) return null;
        var h = pont[sens].filter(function (m) { return m >= apres - 1e-6; })[0];
        return h === undefined ? null : h;
      }

      /* Mouillage que le seul roulis classe « de jour » : ni dit par le guide (`nf`), ni dû à une tenue médiocre. */
      function rouleur(l) { return l.nuit === 'jour' && !l.nf && !((l.cr || {}).tenue <= 3); }
      /* On y dort quand même s'il est le port d'entrée d'un pays fermé (aucun autre port d'entrée où dormir : Portsmouth en Dominique,
         Road Bay à Anguilla), pour un équipage confirmé ; la journée le dit (`rouleuse`). Partout ailleurs, la fiche fait foi. */
      function ouvreur(l) { return rouleur(l) && fermes[l.p] && entrable(l) && niveau !== 'junior' && !famille; }
      /* Escale dont on ne sait rien pour la nuit : connue par son seul nom ; mouillage sans note ni avis sur la nuit que les programmes
         ne nomment pas ; port sans eau ni carburant connus, sans table d'avitaillement ni bureau. On y passe s'il le faut (clearance,
         étape), on n'y séjourne pas. */
      function sansAvis(l) {
        if (l.osm) return true;
        if (l.t === 'm') return l.note == null && !l.nuit && (l.us || {}).nuit == null && !(l.cl >= 0.15);
        return l.t === 'p' && !l.av && !D.clearance[l.k] && !l.eau && !l.gaz;
      }
      /* Pourquoi l'escale ne convient pas pour la nuit, ou null. Le départ et le retour, choisis par l'équipage, y échappent. */
      function refusNuit(l) {
        if (l === depart || l === retour) return null;
        if (l.st === 'interdit') return 'mouillage interdit';
        if (l.t === 'r') return 'chantier';   // on y va pour des travaux, pas en croisière
        if (l.nuit === 'jour' && !ouvreur(l)) return 'mouillage de jour';   // comme sa fiche (« Mouillage de jour »)
        if (l.rep && !l.nuit) return 'repère sans avis sur la nuit';   // îlot ou récif où l'on mouille de jour, faute de mieux savoir
        // Zone réglementée dont on ne sait rien d'autre (ni note, ni avis sur la nuit) : pas d'étape de nuit à l'aveugle.
        if (l.st === 'restreint' && l.note == null && !l.nuit && (l.us || {}).nuit == null) return 'mouillage réglementé sans avis sur la nuit';
        if (bateau.tirant) {
          if (l.te != null && l.te < bateau.tirant) return 'tirant d’eau ' + bateau.tirant + ' m pour ' + l.te + ' m admis';
          if (l.te == null && l.pr != null && l.pr < bateau.tirant + 0.5) return 'profondeur ' + l.pr + ' m pour ' + bateau.tirant + ' m de tirant d’eau';
        }
        if (l.lg != null && bateau.longueur && l.lg < bateau.longueur) return 'longueur limitée à ' + l.lg + ' m';
        var cr = l.cr || {};
        if (niveau === 'junior' && cr.approche != null && cr.approche < 8) return 'approche délicate pour un équipage junior';
        if (niveau === 'junior' && cr.roulis != null && cr.roulis < 8) return 'mouillage rouleur pour un équipage junior';
        if (demande.equipage === 'famille_enfants' && l.ex && l.ex.famille) return 'famille : ' + l.ex.famille;
        if (ponts(l) === null) return 'derrière un pont dont l’ouverture n’est pas sûre';
        return null;
      }

      /* Ouvert à la houle de nord, l'hiver : le mouillage reste possible, mais il roule quand cette houle rentre (quelques
         jours par mois). Un point de moins, et le programme le dit ; la prévision tranchera à l'approche du départ. */
      function houleDeNord(l) { return (mois >= 11 || mois <= 3) && (l.hd || []).some(function (h) { return h === 'N' || h === 'NO'; }); }

      /* Note de l'escale sur 10 pour le style de croisière ; 5,5 pour un port ; sans note d'ensemble, celle de l'usage « nuit »
         quand on la connaît, 5 sinon. */
      function note(l) {
        var us = l.us || {}, cr = l.cr || {}, n = l.t !== 'm' ? 5.5 : l.note != null ? l.note : us.nuit != null ? us.nuit : 5;
        if (houleDeNord(l)) n -= 1;
        if (l.cl) n += REGLES.classique * l.cl;   // une escale classique : là où vont la plupart des équipages
        if (ouvreur(l)) n -= REGLES.rouleur;
        if (sansAvis(l)) n = Math.min(n, l.osm ? REGLES.inconnue : REGLES.sansAvis);   // port de pêche, quai de commerce, baie sans note… à défaut d'autre chose
        if (style === 'famille') n = us.famille != null ? us.famille : n - 1;
        else if (style === 'sport') n += Math.min(2, 0.7 * (l.act || 0));
        else if (style === 'culture') n += (cr.avitaillement >= 8 ? 1.5 : 0) + (l.t === 'p' ? 1 : 0);
        return Math.max(0, Math.min(10, n));
      }
      /* Vivres et eau : la table d'avitaillement du port quand elle existe (`av` : vivres 0 à 2, eau, carburant), sinon ce que
         disent la fiche du mouillage ou les services du port. */
      function commerces(l) { return l.av ? l.av[0] >= 2 : (l.t === 'p' && !l.osm) || ((l.cr || {}).avitaillement >= 8); }   // un port connu par son seul nom : rien de sûr
      function pointEau(l) { return l.av ? l.av[1] === 1 : !!l.eau; }
      function margeNuit(l) {
        var approche = (l.cr || {}).approche;
        if (niveau === 'junior' || famille || (approche != null && approche <= 6)) return REGLES.margeNuit.large;
        if (niveau === 'expert' && !loue && approche === 10) return 0;
        return REGLES.margeNuit.normale;
      }
      function validite(pays) { var f = D.formalites[pays]; return f && f.v != null ? f.v : REGLES.sortieValide; }   // heures pour partir après la sortie

      /* Clearance de sortie avant de quitter le territoire de `a` vers `b` : {refus} ou {formalite, depMin}. */
      function sortie(e, a, b, j, dep) {
        if (territoire(a.p) === territoire(b.p)) return {};
        var f = D.formalites[a.p];
        if (f && f.s === 'non') return {};
        if (f && f.g && e.entree != null && dep - e.entree <= f.g * H) {
          return { formalite: { type: 'sortie', lieu: a.k, quand: 'groupee', note: 'faite à l’entrée : séjour de ' + f.g + ' h au plus' } };
        }
        if (e.sortie && e.sortie.terr === territoire(a.p) && dep - e.sortie.t <= validite(a.p) * H) {   // faite la veille à un bureau du pays
          return { formalite: { type: 'sortie', lieu: e.sortie.lieu, bureau: e.sortie.bureau, quand: 'faite', debut: e.sortie.t } };
        }
        var c = D.clearance[a.k];
        if (!c) return { refus: 'pas de bureau de clearance à ' + a.n + ' pour quitter le pays' };
        var duree = c.d * 60, fo = { type: 'sortie', lieu: a.k, bureau: c.nom, duree: duree, fiabilite: c.f, inconnu: !Object.keys(c.h).length };
        if (e.arrivee == null) {   // port de départ : au bureau entre l'embarquement et l'appareillage, aux heures d'ouverture
          fo.quand = 'avant';
          var m0 = fenetre(c, j, j === 0 ? heureDepart : 360, duree);
          if (m0 != null && instant(j, m0, a) + duree * MIN <= dep) { fo.debut = instant(j, m0, a); return { formalite: fo }; }
          var mv = j >= 1 ? fenetre(c, j - 1, j - 1 === 0 ? heureDepart : 0, duree) : null;
          if (mv != null && dep - instant(j - 1, mv, a) - duree * MIN <= validite(a.p) * H) { fo.debut = instant(j - 1, mv, a); return { formalite: fo }; }
          if (m0 == null) return { refus: 'bureau de clearance de ' + a.n + ' fermé avant le départ' };
          fo.debut = instant(j, m0, a);
          return { formalite: fo, depMin: fo.debut + duree * MIN };   // on appareille au sortir du bureau
        }
        // Pas au bureau pendant l'entrée du même jour (`finEntree`), ni plus tôt que la validité ne le permet avant le départ.
        if (e.jArrivee < j) {
          var debutVeille = Math.max(e.jArrivee === j - 1 ? local(e.arrivee, j - 1, a) : 0, e.finEntree ? local(e.finEntree, j - 1, a) : 0,
                                     local(dep - validite(a.p) * H, j - 1, a) - duree);
          var veille = fenetre(c, j - 1, debutVeille, duree);
          if (veille != null) { fo.quand = 'veille'; fo.debut = instant(j - 1, veille, a); return { formalite: fo }; }
        }
        var matin = fenetre(c, j, Math.max(360, e.finEntree ? local(e.finEntree, j, a) : 0), duree);
        if (matin == null) return { refus: 'bureau de clearance de ' + a.n + ' fermé ce jour-là' };
        fo.quand = 'matin'; fo.debut = instant(j, matin, a);
        return { formalite: fo, depMin: fo.debut + duree * MIN };
      }

      /* Clearance de sortie faite au bureau de `a` avant d'appareiller vers une autre escale du même pays : elle reste valable
         quelques heures (24 le plus souvent), le temps d'une dernière nuit plus près de la traversée. {formalite, depMin, fait}. */
      function anticiper(e, a, j, premier) {
        var c = D.clearance[a.k], f = D.formalites[a.p];
        if (!c || (f && f.s === 'non')) return null;
        var duree = c.d * 60, fo = { type: 'sortie', lieu: a.k, bureau: c.nom, duree: duree, fiabilite: c.f, inconnu: !Object.keys(c.h).length,
                                     anticipee: true, valide: validite(a.p) };
        // Le jour de l'embarquement, dès l'arrivée à bord ; sinon le matin, après l'entrée si elle se fait ce matin-là. Aux heures du bureau.
        var m = fenetre(c, j, premier ? heureDepart : Math.max(360, e.finEntree ? local(e.finEntree, j, a) : 0), duree);
        if (m == null) return null;
        fo.quand = premier ? 'avant' : 'matin'; fo.debut = instant(j, m, a); fo.fait = fo.debut + duree * MIN;
        return { formalite: fo, depMin: fo.fait, fait: fo.fait };
      }

      /* Entre-t-on dans le pays par cette escale ? Un bureau, qui ne soit pas de sortie seulement, et dans sa baie (`en`). */
      function entrable(b) { var c = D.clearance[b.k]; return !!c && c.en !== 0; }
      /* Clearance d'entrée à l'arrivée à `b` (jour j) ou le lendemain matin : {refus} ou {formalite, libre}. */
      function entree(a, b, j, arrivee) {
        if (territoire(a.p) === territoire(b.p)) return {};
        var c = D.clearance[b.k];
        if (!entrable(b)) return { refus: b.n + ' n’est pas un port d’entrée' };
        var duree = c.d * 60, fo = { type: 'entree', lieu: b.k, bureau: c.nom, duree: duree, fiabilite: c.f, inconnu: !Object.keys(c.h).length };
        var f = D.formalites[b.p];
        if (f) { fo.declaration = f.d; fo.preavis = f.pr; }
        var m = fenetre(c, j, local(arrivee, j, b), duree);
        if (m != null) { fo.quand = 'arrivee'; fo.debut = instant(j, m, b); return { formalite: fo, libre: 0 }; }
        m = fenetre(c, j + 1, 0, duree);
        if (m == null) return { refus: 'bureau de clearance de ' + b.n + ' fermé à l’arrivée et le lendemain' };
        fo.quand = 'lendemain'; fo.debut = instant(j + 1, m, b);
        return { formalite: fo, libre: fo.debut + duree * MIN };
      }

      /* Une navigation de jour de a vers b le jour j : {refus} ou la journée horodatée. Départ à `depMinutes` (8 h 30) ; à 7 h
         pour une étape de plus de 5 heures ; au lever du soleil pour une traversée de plus de 8 heures. `fixe` : heure imposée
         (premier et dernier jour). `anticipe` : clearance de sortie faite ici avant d'appareiller (voir anticiper). */
      function naviguer(e, a, b, j, depMinutes, arriveeMax, fixe, anticipe) {
        var et = etape(a, b, bateau, mois, demande.reglages);
        if (!et) return { refus: 'pas de route' };
        var lever = local(soleilDe(a, j).lever, j, a), traversee = !fixe && et.heures > REGLES.traversee;
        var min = traversee ? Math.min(depMinutes, lever)
          : !fixe && et.heures > REGLES.etapeLongue ? Math.min(depMinutes, Math.max(REGLES.departTot, lever + 30)) : depMinutes;
        var dep = instant(j, Math.max(min, traversee ? lever : lever + 30), a), formalites = [], passages = [];
        var s = sortie(e, a, b, j, dep);
        if (s.refus) return s;
        if (s.formalite) formalites.push(s.formalite);
        if (anticipe) formalites.push(anticipe.formalite);
        dep = Math.max(dep, e.libre || 0, s.depMin || 0, anticipe ? anticipe.depMin : 0);
        var pa = ponts(a), pb = ponts(b), t = dep, i, m;
        if (pa === null || pb === null) return { refus: 'pont dont l’ouverture n’est pas sûre' };
        for (i = pa.length - 1; i >= 0; i--) {
          m = ouverture(pa[i], 's', j, local(t, j, a));
          if (m == null) return { refus: 'plus d’ouverture du pont ' + pa[i].nom + ' ce jour-là' };
          t = instant(j, m, a); passages.push({ nom: pa[i].nom, heure: t, sens: 'sortie' }); t += REGLES.pont * MIN;
          if (i === pa.length - 1) dep = instant(j, m, a);
        }
        var appareillage = pa.length ? dep : t;
        t += et.heures * H;
        for (i = 0; i < pb.length; i++) {
          m = ouverture(pb[i], 'e', j, local(t, j, b));
          if (m == null) return { refus: 'plus d’ouverture du pont ' + pb[i].nom + ' à l’arrivée' };
          t = instant(j, m, b); passages.push({ nom: pb[i].nom, heure: t, sens: 'entree' }); t += REGLES.pont * MIN;
        }
        var fb = D.formalites[b.p];
        if (fb && fb.i === 'port') { formalites.push({ type: 'interne', lieu: b.k, duree: REGLES.interne, debut: t, fiabilite: fb.f }); t += REGLES.interne * MIN; }
        var coucher = soleilDe(b, j).coucher, limite = arriveeMax != null ? arriveeMax : coucher - margeNuit(b) * MIN;
        if (t > limite + 1000) return { refus: 'arrivée à ' + hhmm(local(t, j, b)) + ', après ' + hhmm(local(limite, j, b)) };
        var en = entree(a, b, j, t);
        if (en.refus) return en;
        if (en.formalite) formalites.push(en.formalite);
        return { de: a.k, vers: b.k, depart: appareillage, arrivee: t, limite: limite, coucher: coucher, etape: et, ponts: passages,
                 formalites: formalites, libre: en.libre || 0, changeTerritoire: !!en.formalite,
                 finEntree: en.formalite ? en.formalite.debut + en.formalite.duree * MIN : 0,   // le bureau est pris jusque-là
                 aube: local(appareillage, j, a) <= lever + 5,   // appareillage au lever du soleil
                 departLocal: hhmm(local(appareillage, j, a)), arriveeLocal: hhmm(local(t, j, b)), limiteLocal: hhmm(local(limite, j, b)),
                 coucherLocal: hhmm(local(coucher, j, b)) };
      }

      /* Points pour le sens de la marche. Sans destination souhaitée : s'éloigner du retour la première moitié d'une boucle,
         s'en rapprocher ensuite ; en aller simple, s'en rapprocher toujours. Avec des destinations : elles donnent le sens à
         l'aller (voir acquis) ; une fois toutes vues, on ne compte que le chemin du retour, hors de leurs eaux. */
      function versLeLarge(a, b, j, faits) {
        var da = versRetour[a.nd], db = versRetour[b.nd], gagne = da - db;
        if (enVoeu && (faits !== tousFaits || masque[b.i])) return 0;
        if (!enVoeu && depart === retour && j < (nuits - 1) / 2) gagne = Math.min(db, rayon) - Math.min(da, rayon);
        // Seconde moitié d'une boucle : chaque mille qui éloigne du retour coûte trois fois, sans plafond (pas de rebond vers le large).
        else if (!enVoeu && depart === retour && gagne < 0) return gagne * REGLES.cap.poids * 3;
        return Math.max(-REGLES.cap.max, Math.min(REGLES.cap.max, gagne * REGLES.cap.poids));
      }

      function grandesRecentes(e, j) { return e.grandes.filter(function (g) { return g > j - 7; }).length; }

      /* Étape d'un jour de a vers b, sans regarder la clearance ni les heures : milles du niveau, durée, ponts. */
      var lumiere = (function () { var sol = soleilDe(retour, 0); return (sol.coucher - sol.lever) / H; })();
      /* Heures de mer qu'une arrivée à `b` permet : du lever du soleil à la limite d'arrivée de cette escale. */
      function jourUtile(b) { return Math.min(cap_.h, lumiere - margeNuit(b) / 60); }
      function saut(a, b, maxH) {
        if (!(distance(a, b) <= cap_.nm) || ponts(a) === null || ponts(b) === null) return false;
        var et = etape(a, b, bateau, mois, demande.reglages);
        return !!et && et.heures <= maxH;
      }
      /* Clearance : peut-on passer de a à b, la sortie du pays étant déjà faite (`s`) ou non ? Optimiste sur les heures. */
      function franchit(a, b, s) {
        if (territoire(a.p) === territoire(b.p)) return true;
        var f = D.formalites[a.p];
        return (s || !!D.clearance[a.k] || !!(f && (f.s === 'non' || f.g))) && entrable(b);
      }
      var dormable = new Uint8Array(lieux.length), proches_ = {};
      region.forEach(function (l) { if (!refusNuit(l)) dormable[l.i] = 1; });
      /* Escales où dormir à une journée de l : calculé à la demande, gardé. */
      function proches(l) {
        return proches_[l.i] || (proches_[l.i] = region.filter(function (q) { return q !== l && dormable[q.i] && saut(l, q, jourUtile(q)); }));
      }

      /* joignable[d][s][i] : de l'escale i, avec d jours pleins avant la dernière matinée, le retour reste possible ; s = 1
         quand la clearance de sortie du pays vient d'être faite. Calcul à rebours, sans horaires : une condition nécessaire,
         qui écarte tôt les programmes sans retour. Jusqu'à 30 jours, pour dire aussi combien de nuits demande une destination. */
      var joignable = [];
      (function () {
        var n = lieux.length, zero = [new Uint8Array(n), new Uint8Array(n)];
        region.forEach(function (l) {
          for (var s = 0; s < 2; s++) zero[s][l.i] = l === retour || (saut(l, retour, dernierMax) && franchit(l, retour, s)) ? 1 : 0;
        });
        joignable.push(zero);
        for (var d = 1; d <= 30; d++) {
          var avant = joignable[d - 1], ici = [new Uint8Array(n), new Uint8Array(n)], change = false;
          region.forEach(function (l) {
            var bureau = !!D.clearance[l.k] && validite(l.p) >= 20;
            for (var s = 0; s < 2; s++) {
              var ok = avant[0][l.i] === 1 || proches(l).some(function (q) {   // rester un jour, ou gagner une autre escale
                return franchit(l, q, s) && avant[bureau && territoire(l.p) === territoire(q.p) ? 1 : 0][q.i] === 1;
              });
              ici[s][l.i] = ok ? 1 : 0;
              if (ok && !avant[s][l.i]) change = true;
            }
          });
          joignable.push(ici);
          if (!change && d >= nuits) break;
        }
      })();
      function faisable(l, joursPleins, s) {
        return joursPleins >= 0 && joignable[Math.min(joursPleins, joignable.length - 1)][s ? 1 : 0][l.i] === 1;
      }

      /* Nuits qu'il faut au moins pour passer une nuit dans un groupe d'escales et rentrer : jours d'aller depuis le départ,
         plus jours de retour. null quand c'est hors de portée. */
      var aller = null;
      function nuitsPour(cibles) {
        if (!aller) {
          aller = new Int16Array(lieux.length).fill(-1);
          aller[depart.i] = 0;
          for (var front = [depart], d = 1; front.length && d <= 30; d++) {
            var suite = [];
            front.forEach(function (l) {
              proches(l).forEach(function (q) { if (aller[q.i] < 0 && franchit(l, q, 1)) { aller[q.i] = d; suite.push(q); } });
            });
            front = suite;
          }
        }
        var mieux = null;
        cibles.forEach(function (c) {
          if (aller[c.i] < 1) return;
          for (var k = 0; k < joignable.length; k++) {
            if (joignable[k][0][c.i]) { if (mieux == null || aller[c.i] + k < mieux) mieux = aller[c.i] + k; break; }
          }
        });
        return mieux == null ? null : mieux + (soir ? 1 : 0);   // la nuit de l'embarquement se passe au port
      }
      if (o.portee) {   // îles, archipels et pays où l'on peut passer une nuit et rentrer, avec le nombre de nuits qu'il faut
        var parZone = {};
        region.forEach(function (l) {
          var morceaux = (l.z || '').split('/');
          for (var x = 1; x <= morceaux.length; x++) { var z = morceaux.slice(0, x).join('/'); (parZone[z] = parZone[z] || []).push(l); }
        });
        return Object.keys(parZone).filter(function (z) { return D.zones[z]; }).map(function (z) {
          return { zone: z, nom: D.zones[z], nuits: nuitsPour(parZone[z]), escales: parZone[z].length, ici: (depart.z || '').indexOf(z) === 0 };
        }).filter(function (x) { return x.nuits != null; }).sort(function (x, y) { return x.nuits - y.nuits || y.escales - x.escales; });
      }

      function suivant(e, b, j, journee, gain) {
        var n = { lieu: b, arrivee: journee.arrivee != null ? journee.arrivee : e.arrivee, jArrivee: journee.jArrivee != null ? journee.jArrivee : e.jArrivee,
                  libre: journee.libre || 0, finEntree: journee.finEntree || (b === e.lieu ? e.finEntree : 0), entree: journee.changeTerritoire ? journee.arrivee : e.entree, grandes: e.grandes, repos: e.repos,
                  sansAvit: commerces(b) ? 0 : e.sansAvit + (journee.nuits || 1), sansEau: pointEau(b) ? 0 : e.sansEau + (journee.nuits || 1), vus: Object.assign({}, e.vus), jours: e.jours.concat(journee.fiches),
                  score: e.score + gain, mer: e.mer, faits: e.faits | masque[b.i], finis: e.finis | (e.faits & ~masque[b.i]), coins: e.coins,
                  sortie: journee.sortie || (e.sortie && e.sortie.terr === territoire(b.p) ? e.sortie : null) };
        if (masque[b.i] && b !== e.lieu) n.coins = e.coins.concat([[b.lo, b.la]]);
        n.score += acquis(b, n.faits) - acquis(e.lieu, e.faits);
        n.vus[b.k] = 1;
        if (n.sansAvit > limiteAvit) n.score -= 2 * (n.sansAvit - limiteAvit);
        if (n.sansEau > REGLES.eau) n.score -= 2 * (n.sansEau - REGLES.eau);
        return n;
      }
      /* La sortie déjà faite vaudra-t-elle encore au départ du lendemain matin ? */
      function sortieTient(n, j) { return !!n.sortie && instant(j + 1, REGLES.departTot, n.lieu) - n.sortie.t <= validite(n.lieu.p) * H; }

      /* Tous les états possibles après la nuit j (ou j + 1 après une nuit en mer), depuis l'état `e` au matin du jour j. */
      function transitions(e, j, souple, evites) {
        var a = e.lieu, sorties = [], t = arbre(a.nd, LOCAL), premier = j === 0, enRoute = enVoeu && e.faits !== tousFaits;
        // Lendemain d'un embarquement du soir : on n'appareille pas avant la fin de la mise en main.
        var prise = j === 1 && soir && a === depart;
        // Première étape : courte, pour prendre le bateau en main, sauf s'il faut déjà faire route vers une destination souhaitée.
        // Le lendemain d'un embarquement du soir, même en route : parti à 10 h après la mise en main, on ne traverse pas à la limite du jour.
        var maxH = (premier || prise) && !enRoute ? (premier && heureDepart >= REGLES.tard ? REGLES.premiereTard : REGLES.premiere)
          : prise ? Math.min(cap_.h, REGLES.priseRoute) : cap_.h;
        // À une journée d'ici (voir proches), ou rester ; pour une nuit en mer, toute la région.
        // À bord après 15 h sur un bateau loué : la nuit se passe au port (D049).
        var candidats = imposes[j] ? [parCle[imposes[j]]].filter(Boolean) : premier && soir ? [a]
          : [a].concat(nuitPermise && !premier && !e.mer ? region.filter(function (q) { return q !== a && dormable[q.i]; }) : proches(a));
        // Faut-il quitter ce pays un jour ? Alors la sortie peut se faire ici, avant une dernière escale sans bureau.
        var aQuitter = territoire(a.p) !== territoire(retour.p) || enRoute;
        candidats.forEach(function (b) {
          // `ici` : l'escale est dans une destination souhaitée dont le séjour n'est pas fini (on n'y gagne rien à revenir).
          // (une escale connue par son seul nom ne vaut pas un séjour : on ne s'y arrête pas pour « faire » la destination)
          var joursPleins = nuits - j - 1, fiche, gain, n = note(b), ici = (masque[b.i] & ~e.finis) !== 0 && !sansAvis(b);
          if (b === a) {                       // jour sans navigation (ou nuit au port de départ)
            if (!faisable(b, joursPleins, 0)) return;
            // Un jour de repos se mérite : pas avant le troisième jour, sur une bonne escale ou après une grande étape, pas
            // deux fois de suite, et sur place quand une destination est souhaitée (pas en chemin).
            var merite = j >= REGLES.repos.jour && !e.auRepos && (e.dernierGrand || n >= REGLES.repos.note) && (!enVoeu || ici);
            // Le repos tombe à intervalles réguliers : dû quand la croisière a dépassé la part de jours qui lui revient.
            // En aller simple, pas de repos dû avant la première grande étape : on ne s'arrête pas à 15 milles du départ.
            var du = merite && e.repos < reposCible && (j + 1) >= (e.repos + 1) * nuits / (reposCible + 1) && (depart === retour || e.grandes.length > 0);
            gain = n * 0.9 + (premier ? -2 : du ? REGLES.repos.du : merite && e.repos < reposCible ? 1.5 : -4) + (merite && (e.dernierGrand || n >= 8) ? 0.5 : 0)
              + (ici ? REGLES.sejour : 0);
            fiche = { j: j, type: premier ? 'attente' : 'repos', de: a.k, vers: a.k, nuit: a.k, note: n, sejour: ici };
            if (premier && soir) fiche.embarquement = true;   // nuit à bord après un embarquement en fin de journée
            var r = suivant(e, b, j, { fiches: [fiche], libre: 0 }, gain);
            r.libre = 0; r.repos = e.repos + (premier ? 0 : 1); r.dernierGrand = false; r.auRepos = true;
            sorties.push(r);
            return;
          }
          var nm = t.dist[b.nd] + (a.ec || 0) + (b.ec || 0);
          if (!isFinite(nm) || (nm < REGLES.saut && !premier && !imposes[j])) return;
          if (imposes[j] ? refusNuit(b) : !dormable[b.i]) return;
          // En chemin : l'étape rapproche d'une destination qui reste à voir, ou du retour une fois les séjours finis. Alors ni
          // minimum ni maximum de milles : on fait route. Sur place : de proche en proche. Sinon, le rythme choisi.
          var surPlace = ici && (masque[a.i] & ~e.finis) !== 0;
          var transit = !surPlace && (enRoute ? voeux.some(function (w, x) { return !(e.faits >> x & 1) && w.dist[b.nd] < w.dist[a.nd] - 1; })
            : enVoeu && versRetour[b.nd] < versRetour[a.nd] - 1);
          if (nm <= cap_.nm || imposes[j]) {   // navigation de jour
            var grande = nm > REGLES.grande;
            // Une grande étape de trop pour le rythme (deux de suite, ou plus que sa part sur sept jours) : possible, mais coûteuse.
            var deTrop = grande && !souple && !transit && !imposes[j] && (e.dernierGrand || grandesRecentes(e, j) >= rythme.grandes);
            gain = n - (e.vus[b.k] ? REGLES.deja : 0) - (evites[b.k] ? REGLES.evite : 0) - (a.t === 'p' && b.t === 'p' ? 1 : 0) + versLeLarge(a, b, j, e.faits)
              + (ici ? REGLES.sejour + (nouveau(e, b) ? REGLES.ile + REGLES.classiqueVoeu * (b.cl || 0) : 0) : 0) - (deTrop ? REGLES.grandeDeTrop : 0);
            // Le rythme : hors de sa fourchette de milles, des points en moins. Dans une destination souhaitée, les îles sont
            // proches : pas de minimum, et chaque mille coûte un peu, pour faire le tour de proche en proche.
            if (surPlace) gain -= nm * REGLES.proche + (nm > rythme.nm[1] ? (nm - rythme.nm[1]) * 0.2 : 0);
            else if (!premier && !transit) gain -= nm < rythme.nm[0] ? (rythme.nm[0] - nm) * 0.15 : nm > rythme.nm[1] ? (nm - rythme.nm[1]) * 0.2 : 0;
            var facons = [null];
            // Sortie faite ici d'avance (A) même vers une escale à bureau : sous le vent de Saint-Vincent, le bureau est souvent fermé.
            if (aQuitter && territoire(a.p) === territoire(b.p)) facons.push(anticiper(e, a, j, premier));
            var sansAvance = null;   // la même journée sans sortie d'avance : reprise par finir() si la sortie ne sert pas
            facons.forEach(function (ant, x) {
              if (x && !ant) return;
              var jr = naviguer(e, a, b, j, premier ? heureDepart : prise ? REGLES.priseEnMain : REGLES.depart, null, premier || prise, ant);
              if (jr.refus || (jr.etape.heures > maxH && !imposes[j])) return;
              jr.j = j; jr.type = 'navigation'; jr.nuit = b.k; jr.note = n; jr.sejour = ici; jr.grande = grande;
              if (ant) jr.sansAvance = sansAvance; else sansAvance = jr;
              var s = suivant(e, b, j, { fiches: [jr], arrivee: jr.arrivee, jArrivee: j, libre: jr.libre, changeTerritoire: jr.changeTerritoire, finEntree: jr.finEntree,
                sortie: ant ? { t: ant.fait, terr: territoire(a.p), lieu: a.k, bureau: ant.formalite.bureau } : null }, gain - (ant ? 0.05 : 0));   // à égalité, sans formalité d'avance
              if (!faisable(b, joursPleins, sortieTient(s, j))) return;
              s.dernierGrand = grande;
              if (grande) s.grandes = e.grandes.concat(j);
              sorties.push(s);
            });
          }
          var mer = REGLES.nuitEnMer;
          // Nuit en mer : pas contre une nuit imposée, et vers un mouillage d'approche facile (§5.3) ou un port.
          if (nuitPermise && !premier && nm >= mer.nm[0] && nm <= mer.nm[1] && j + 2 <= nuits && !e.mer && faisable(b, joursPleins - 1, 0)
              && !imposes[j] && !(imposes[j + 1] && imposes[j + 1] !== b.k) && (b.t === 'p' || (b.cr || {}).approche >= 8)) {
            var et = etape(a, b, bateau, mois, demande.reglages), lever = soleilDe(b, j + 1).lever + 30 * MIN;
            // Départ entre 15 h et 17 h, le plus tôt qui arrive de jour ; arrivée avant midi.
            var dep = Math.max(instant(j, mer.depart[0], a), lever - et.heures * H);
            if (dep > instant(j, mer.depart[1], a) || dep + et.heures * H > instant(j + 1, mer.arriveeMax, b)) return;
            var faux = { arrivee: e.arrivee, jArrivee: e.jArrivee, entree: e.entree, libre: 0, sortie: e.sortie };
            var so = sortie(faux, a, b, j + 1, dep);   // le bateau est là depuis la veille ou le matin : toute la journée pour la sortie
            if (so.refus || (so.formalite && so.formalite.quand === 'matin') || ponts(a).length || ponts(b).length) return;
            // La sortie se fait le jour du départ, avant d'appareiller (la « veille » de l'arrivée) : finie avant le départ de 15 h-17 h.
            if (so.formalite && so.formalite.debut != null && so.formalite.debut + so.formalite.duree * MIN > dep) return;
            if (so.formalite && so.formalite.quand === 'veille') so.formalite.quand = 'avant';
            var arr = dep + et.heures * H, en = entree(a, b, j + 1, arr);
            if (en.refus) return;
            var fo = [so.formalite, en.formalite].filter(Boolean);
            var f1 = { j: j, type: 'nuit_en_mer', de: a.k, vers: b.k, depart: dep, arrivee: arr, etape: et, formalites: fo, ponts: [],
                       departLocal: hhmm(local(dep, j, a)), arriveeLocal: hhmm(local(arr, j + 1, b)) };
            var f2 = { j: j + 1, type: 'repos', de: b.k, vers: b.k, nuit: b.k, note: n, apresNuitEnMer: true, sejour: ici };
            gain = 5 + n + (demande.nuit === 'voulue' ? 6 : 0) - (e.vus[b.k] ? REGLES.deja : 0) - (evites[b.k] ? REGLES.evite : 0) + versLeLarge(a, b, j, e.faits)
              + (ici ? REGLES.sejour + (nouveau(e, b) ? REGLES.ile + REGLES.classiqueVoeu * (b.cl || 0) : 0) : 0);
            var sm = suivant(e, b, j, { fiches: [f1, f2], arrivee: arr, jArrivee: j + 1, libre: en.libre, changeTerritoire: !!en.formalite, nuits: 2 }, gain);
            sm.mer = true; sm.apres = j + 2; sm.dernierGrand = false; sm.repos = e.repos + 1;
            sorties.push(sm);
          }
        });
        return sorties;
      }

      function chercher(souple, evites, largeur) {
        var etats = [], finis = [], j;
        for (j = 0; j <= nuits; j++) etats.push({});
        etats[0].d = { lieu: depart, arrivee: null, jArrivee: -1, libre: 0, entree: null, grandes: [], repos: 0, sansAvit: 0, sansEau: 0, vus: {}, jours: [],
                       score: 0, faits: 0, finis: 0, coins: [], sortie: null };
        etats[0].d.vus[depart.k] = 1;
        var w = (o.faisceau || REGLES.faisceau * (enVoeu ? REGLES.faisceauVoeu : 1)) * (largeur || 1);
        for (j = 0; j < nuits; j++) {
          var tous = Object.keys(etats[j]).map(function (k) { return etats[j][k]; })
            .sort(function (x, y) { return y.score - x.score || (x.lieu.k < y.lieu.k ? -1 : 1); });
          var garde = tous.filter(function (e) { return !e.mer; }).slice(0, w).concat(tous.filter(function (e) { return e.mer; }).slice(0, w / 2));
          garde.forEach(function (e) {
            transitions(e, j, souple, evites || {}).forEach(function (n) {
              var jour = n.apres || j + 1, cle = n.lieu.k + '|' + n.faits + '|' + n.finis + (n.mer ? '|m' : '') + (sortieTient(n, jour - 1) ? '|s' : '');
              delete n.apres;
              if (!etats[jour][cle] || etats[jour][cle].score < n.score) etats[jour][cle] = n;
            });
          });
        }
        Object.keys(etats[nuits]).forEach(function (k) {   // dernière matinée : retour avant l'heure dite
          var e = etats[nuits][k], fin;
          if (e.lieu === retour) fin = { j: nuits, type: 'arrivee', de: retour.k, vers: retour.k };
          else {
            // Le bureau d'entrée est celui du port de retour (dernière nuit au mouillage voisin) : on rentre d'abord, la formalité se fait à quai.
            var auPort = e.libre && D.clearance[e.lieu.k] && D.clearance[retour.k] && D.clearance[e.lieu.k].nom === D.clearance[retour.k].nom;
            fin = naviguer(auPort ? Object.assign({}, e, { libre: 0 }) : e, e.lieu, retour, nuits, REGLES.departTot, instant(nuits, heureRetour - REGLES.margeRetour, retour), true);
            if (fin.refus || fin.etape.heures > dernierMax) return;
            if (fin.formalites.some(function (fo) { return fo.type === 'entree' && fo.quand === 'lendemain'; })) return;   // bureau fermé à l'arrivée du dernier jour
            fin.j = nuits; fin.type = 'retour';
          }
          finis.push({ jours: e.jours.concat([fin]), score: e.score, etat: e });
        });
        return { finis: finis.sort(function (x, y) { return y.score - x.score; }), etats: etats };
      }

      /* Nombre de destinations souhaitées atteintes par le meilleur programme d'une recherche. */
      function atteints(r) {
        if (!r.finis.length) return -1;
        for (var x = 0, n = 0; x < voeux.length; x++) n += r.finis[0].etat.faits >> x & 1;
        return n;
      }
      /* Le programme sans les destinations `manquees`, qui les signale : trop loin pour ces dates (`nuitsMin` dit combien de
         nuits il faudrait au moins, quand on le sait), ou à portée sur le papier mais que les horaires ne laissent pas atteindre. */
      /* Les nuits qu'il faut vraiment pour une destination à portée sur le papier mais manquée aux heures des bureaux et du jour :
         la même croisière, allongée d'une à trois nuits, essayée pour de bon. Au-delà, une borne basse (« au moins »). */
      function essayer(w) {
        for (var k = nuits + 1; k <= Math.min(30, nuits + 3); k++) {
          var plus = Object.assign({}, demande, { visiter: [w.cle], imposes: {} });
          if (demande.debut) plus.fin = new Date(base + k * JOUR).toISOString().slice(0, 10); else plus.nuits = k;
          var q = programme(plus, { sansRepli: true, sansVariante: true });
          if (!q.erreur && q.souhaits[0] && q.souhaits[0].atteint) return k;
        }
        return Math.min(30, nuits + 4);
      }
      function sansElles(manquees, parHoraires) {
        var garde = voeux.filter(function (w) { return manquees.indexOf(w) < 0; }).map(function (w) { return w.cle; });
        var r = programme(Object.assign({}, demande, { visiter: garde }), Object.assign({}, o, { sansRepli: true }));
        if (r.erreur || o.suite != null) return r;
        var besoins = manquees.map(function (w) { var n = nuitsPour(w.cibles); return n == null ? null : parHoraires ? essayer(w) : n; });
        [r].concat(r.variantes || []).forEach(function (q) {
          // Le programme rendu peut y dormir quand même, en chemin : alors c'est atteint, avec ses nuits.
          var dits = manquees.map(function (w, x) {
            var dedans = q.jours.filter(function (f) { return f.nuit && w.cibles.indexOf(parCle[f.nuit]) >= 0; }).length;
            return dedans ? { cle: w.cle, atteint: true, nuits: dedans, nuitsMin: nuitsPour(w.cibles) } : { cle: w.cle, atteint: false, nuits: 0, nuitsMin: besoins[x] };
          });
          q.souhaits = q.souhaits.concat(dits, inconnus.map(function (w) { return { cle: w, atteint: false, inconnu: true }; }));
          if (q.souhaits.some(function (s) { return !s.atteint; }) && q.alertes.indexOf('souhait_non_atteint') < 0) q.alertes.push('souhait_non_atteint');
        });
        return r;
      }
      if (enVoeu && !o.sansRepli) {   // une destination qui demande plus de nuits que la croisière n'en a
        var loin = voeux.filter(function (w) { var n = nuitsPour(w.cibles); return n == null || n > nuits; });
        if (loin.length) return sansElles(loin);
      }

      var res = chercher(false), tendu = false;
      if (!res.finis.length) { res = chercher(true); tendu = true; }
      if (!res.finis.length) res = chercher(true, null, 4);
      if (enVoeu && atteints(res) < voeux.length) {   // une destination manque : faisceau élargi, sans la limite des grandes étapes
        var large = chercher(true, null, 4);
        if (atteints(large) > atteints(res)) res = large;
        if (!o.sansRepli && atteints(res) < voeux.length) {   // toujours manquée (ou aucun programme) : un programme sans elle, plutôt qu'une errance
          return sansElles(res.finis.length ? voeux.filter(function (w, x) { return !(res.finis[0].etat.faits >> x & 1); }) : voeux.slice(), true);
        }
      }
      if (o.suite != null) {   // autres escales possibles pour la nuit `suite`, les nuits d'avant étant imposées
        var vus = {};
        return Object.keys(res.etats[o.suite + 1]).map(function (k) { return res.etats[o.suite + 1][k]; })
          .sort(function (x, y) { return y.score - x.score; })
          .map(function (e) { return { lieu: e.lieu.k, note: Math.round(note(e.lieu) * 10) / 10, journee: e.jours[e.jours.length - 1] }; })
          .filter(function (x) { if (vus[x.lieu]) return false; vus[x.lieu] = 1; return true; });
      }

      if (!res.finis.length) {
        return { erreur: versRetour[depart.nd] === Infinity ? 'Aucune route entre le départ et le retour.'
          : !faisable(depart, nuits, 0) ? 'Le retour est hors de portée dans ces dates pour ce niveau : étapes trop longues ou formalités impossibles.'
          : 'Aucun programme ne tient dans ces dates avec ces réglages : allonger la croisière, changer le retour ou assouplir le rythme.' };
      }

      function finir(p) {
        var jours = p.jours.map(function (f) { return Object.assign({ date: new Date(base + f.j * JOUR).toISOString().slice(0, 10) }, f); });
        // Une sortie faite d'avance ne se montre que si elle a servi : un jour suivant, on quitte le pays avec elle. Sinon la journée
        // reprend sa jumelle, calculée sans elle (départ à l'heure, pas de passage au bureau).
        jours.forEach(function (f, x) {
          var avance = (f.formalites || []).filter(function (fo) { return fo.anticipee; })[0];
          var sert = avance && jours.slice(x + 1).some(function (g) {
            return (g.formalites || []).some(function (fo) { return fo.type === 'sortie' && fo.quand === 'faite' && fo.debut === avance.fait; });
          });
          if (avance && !sert) {
            if (f.sansAvance) jours[x] = f = Object.assign({ date: f.date }, f.sansAvance);
            else f.formalites = f.formalites.filter(function (fo) { return !fo.anticipee; });
          }
          delete f.sansAvance;
        });
        var nm = 0, heures = 0, canaux = 0, longue = 0, mer = false, visites = {}, traversees = 0, aubes = 0;
        jours.forEach(function (f) { if (f.nuit) visites[f.nuit] = 1; });
        jours.forEach(function (f, x) {
          if (f.type === 'nuit_en_mer') mer = true;
          if (!f.etape) return;
          nm += f.etape.nm; heures += f.etape.heures; longue = Math.max(longue, f.etape.nm);
          // Un canal : plus de la moitié d'une étape de 10 milles à découvert, ou 6 milles de mer ouverte dans une étape plus longue.
          if ((f.etape.expose >= 0.5 && f.etape.nm > 10) || f.etape.expose * f.etape.nm >= 6) canaux++;
          if (f.etape.heures > REGLES.traversee && f.type !== 'nuit_en_mer') traversees++;
          if (f.aube) aubes++;
          // Pause déjeuner : une courte étape, sans pont ni formalité à l'arrivée, qui passe près d'un beau mouillage de jour.
          if (f.type !== 'navigation' || f.etape.heures >= REGLES.pause.etape || f.ponts.length || f.formalites.length) return;
          if (jours[x + 1] && (jours[x + 1].formalites || []).some(function (fo) { return fo.quand === 'veille'; })) return;   // le bureau attend ce soir
          var a = parCle[f.de], b = parCle[f.vers], mieux = null;
          region.forEach(function (l) {
            if (l.t !== 'm' || visites[l.k] || l === a || l === b || !(l.us && l.us.midi >= REGLES.pause.note) || l.st === 'interdit') return;
            if (bateau.tirant && ((l.te != null && l.te < bateau.tirant) || (l.te == null && l.pr != null && l.pr < bateau.tirant + 0.5))) return;
            var detour = distance(a, l) + distance(l, b) - f.etape.nm;
            if (detour > REGLES.pause.detour) return;
            var fin = f.arrivee + REGLES.pause.duree * MIN + Math.max(0, detour) / v.moteur * H;
            if (fin > f.limite) return;
            if (!mieux || l.us.midi > mieux.note) mieux = { lieu: l.k, note: l.us.midi, detour: Math.round(Math.max(0, detour) * 10) / 10, arrivee: fin };
          });
          if (mieux) {
            f.pause = mieux; f.arrivee = mieux.arrivee; visites[mieux.lieu] = 1;
            f.arriveeLocal = hhmm(local(mieux.arrivee, jours[x].j, b));
          }
        });
        // Vivres : où l'on trouve des commerces, et combien de nuits on reste sans en voir ensuite.
        var nuitees = jours.filter(function (f) { return f.nuit; }), sansAuDepart = 0, sansEauMax = 0, sansEau = pointEau(depart) ? 0 : 1;
        nuitees.forEach(function (f) { if (ouvreur(parCle[f.nuit])) f.rouleuse = true; });   // port d'entrée d'un pays fermé : nuit souvent rouleuse
        nuitees.forEach(function (f, x) {
          var sans = 0, sec = 0, l = parCle[f.nuit];
          for (var y = x + 1; y < nuitees.length && !commerces(parCle[nuitees[y].nuit]); y++) sans++;
          for (y = x + 1; y < nuitees.length && !pointEau(parCle[nuitees[y].nuit]); y++) sec++;
          // `sans`, `sansEau` : nuits qui suivent sans commerce, sans point d'eau (ici, c'est le moment de faire le plein)
          f.avit = { ici: commerces(l), eau: pointEau(l), sans: sans, sansEau: sec };
          sansEau = f.avit.eau ? 0 : sansEau + 1;
          sansEauMax = Math.max(sansEauMax, sansEau);
          if (houleDeNord(l)) f.houle = true;
        });
        while (sansAuDepart < nuitees.length && !nuitees[sansAuDepart].avit.ici) sansAuDepart++;
        // Pays traversés, dans l'ordre, et toutes les formalités du voyage.
        var pays = [], formalites = [];
        jours.forEach(function (f, x) {
          (f.formalites || []).forEach(function (fo) { formalites.push(Object.assign({ jour: x }, fo)); });
          if (!f.nuit) return;
          var p = parCle[f.nuit].p;
          if (pays.length && pays[pays.length - 1].p === p) pays[pays.length - 1].nuits++;
          else pays.push({ p: p, nuits: 1 });
        });
        var alertes = [];
        if (mois >= 6 && mois <= 11) alertes.push('saison_cyclonique');
        if (noel) alertes.push('vents_de_noel');
        if (tendu || traversees >= 3) alertes.push('programme_tendu');
        if (sansEauMax > REGLES.eau) alertes.push('eau_a_prevoir');
        if (nuitees.filter(function (f) { return parCle[f.nuit].note == null; }).length * 2 > nuitees.length) alertes.push('escales_peu_documentees');
        var souhaits = voeux.map(function (w, x) {
          var atteint = !!(p.etat.faits >> x & 1);
          // `nuitsMin` : les nuits qu'il faut au moins pour y dormir une fois et rentrer ; chaque nuit de plus se passe sur place
          return { cle: w.cle, atteint: atteint, nuits: nuitees.filter(function (f) { return masque[parCle[f.nuit].i] >> x & 1; }).length, nuitsMin: nuitsPour(w.cibles) };
        }).concat(inconnus.map(function (w) { return { cle: w, atteint: false, inconnu: true }; }));
        if (souhaits.some(function (s) { return !s.atteint; })) alertes.push('souhait_non_atteint');
        // Atteintes de justesse : moins d'une nuit sur quatre dans les destinations souhaitées, le reste en route.
        var surPlace = nuitees.filter(function (f) { return masque[parCle[f.nuit].i]; }).length;
        if (voeux.length && p.etat.faits && surPlace * 4 < nuits) alertes.push('souhait_effleure');
        return { jours: jours, nuits: nuits, total: { nm: Math.round(nm * 10) / 10, heures: heures, traversees: traversees, aubes: aubes },
                 score: Math.round(p.score * 10) / 10, souhaits: souhaits, datesSupposees: suppose, pays: pays, formalites: formalites,
                 avitaillement: { sansAuDepart: sansAuDepart, limite: limiteAvit, sansEau: sansEauMax, eauMax: REGLES.eau },
                 embarquement: { heure: hhmm(heureDepart), soir: soir, retour: hhmm(heureRetour) },
                 // Vent : la moyenne du mois (saison). La prévision la remplacera quand le départ sera à moins d'une semaine.
                 meteo: { source: 'saison', mois: mois, vent: vent(depart.la, depart.lo, mois) },
                 niveau: mer || longue > 30 || canaux >= 2 ? 3 : canaux === 1 || longue > 15 ? 2 : 1, rythme: nomRythme, alertes: alertes,
                 vitesses: v, escales: nuitees.map(function (f) { return f.nuit; }) };
      }

      var choisis = [res.finis[0]], evites = {};   // deux variantes : la même recherche, en évitant les escales déjà proposées
      for (var essai = 0; essai < 2 && !o.sansVariante; essai++) {
        choisis[choisis.length - 1].jours.forEach(function (f) { if (f.nuit && f.nuit !== depart.k && f.nuit !== retour.k) evites[f.nuit] = 1; });
        var autre = chercher(tendu, evites).finis[0] || chercher(true, evites, 3).finis[0];
        if (!autre) break;
        var nouvelles = autre.jours.filter(function (f) { return f.nuit && !choisis.some(function (c) { return c.jours.some(function (g) { return g.nuit === f.nuit; }); }); });
        if (nouvelles.length < Math.min(2, nuits)) break;
        choisis.push(autre);
      }
      // Le programme montré : d'abord celui qui atteint le plus de destinations souhaitées, puis la nuit en mer voulue, puis les points.
      var bits = function (q) { for (var x = 0, n = 0; x < voeux.length; x++) n += q.etat.faits >> x & 1; return n; };
      var enMer = function (q) { return demande.nuit === 'voulue' && q.etat.mer ? 1 : 0; };
      if (demande.nuit === 'voulue' && nuitPermise && !choisis.some(enMer) && !o.sansVariante) {
        var avecMer = chercher(true, null, 4).finis.filter(enMer)[0];
        if (avecMer) { choisis.unshift(avecMer); choisis.length = Math.min(choisis.length, 3); }
      }
      choisis.sort(function (x, y) { return bits(y) - bits(x) || enMer(y) - enMer(x) || y.score - x.score; });
      choisis = choisis.filter(function (q) { return bits(q) >= bits(choisis[0]); });   // une variante atteint les mêmes destinations
      var sortie_ = finir(choisis[0]);
      sortie_.variantes = choisis.slice(1).map(finir);
      return sortie_;
    }

    /* Autres escales possibles pour la nuit `j` d'un programme, les nuits précédentes gardées : [{lieu, note, journee}]. */
    function alternatives(demande, prog, j, combien) {
      var imposes = {};
      prog.jours.forEach(function (f) { if (f.nuit && f.j < j) imposes[f.j] = f.nuit; });
      var choisie = (prog.jours.filter(function (f) { return f.j === j && f.nuit; })[0] || {}).nuit, sortie = [];
      var liste = programme(Object.assign({}, demande, { imposes: imposes }), { suite: j, faisceau: 40 }).filter(function (x) { return x.lieu !== choisie; });
      // Chacune essayée pour de bon, nuits d'avant gardées : « Changer d'escale » ne propose rien que le recalcul refuserait.
      for (var x = 0; x < liste.length && sortie.length < (combien || 3); x++) {
        var essai = Object.assign({}, imposes);
        essai[j] = liste[x].lieu;
        if (!programme(Object.assign({}, demande, { imposes: essai }), { sansVariante: true, sansRepli: true }).erreur) sortie.push(liste[x]);
      }
      return sortie;
    }

    /* Où peut-on aller ? Îles, archipels et pays à portée de cette croisière, avec les nuits qu'il faut au moins pour y
       passer une nuit et rentrer : [{zone, nom, nuits, escales, ici}], du plus proche au plus lointain. */
    function destinations(demande) { return programme(Object.assign({}, demande, { visiter: [], imposes: {} }), { portee: true }); }

    return { programme: programme, alternatives: alternatives, destinations: destinations, etape: etape, distance: distance, vent: vent, lieu: function (k) { return parCle[k]; },
             territoire: territoire, ponts: ponts };
  }

  /* Les libellés des destinations que l'on saisit : pays, archipels, îles. Deux zones du même nom : celle qui descend de
     l'autre avec les mêmes escales s'efface (l'île d'Anguilla sous le pays) ; sinon chacune dit ce qu'elle est (« Grenade
     (pays) », « Grenade (île) ») ou, d'un pays à l'autre, son pays : « Grenadines (Saint-Vincent-et-les-Grenadines) » et
     « Grenadines (Grenade) » ne sont ni les mêmes îles ni les mêmes nuits de mer.
     Rend {noms: zone → libellé, table: libellé → zone, poids: zone → nombre d'escales}. */
  function libelles(D) {
    var poids = {}, parNom = {}, noms = {}, table = {}, GENRES = { archipel: 'archipel', ile: 'île' };
    D.lieux.forEach(function (l) { for (var m = l.z.split('/'), n = 1; n <= m.length; n++) { var z = m.slice(0, n).join('/'); poids[z] = (poids[z] || 0) + 1; } });
    Object.keys(D.zones).forEach(function (z) { (parNom[D.zones[z]] = parNom[D.zones[z]] || []).push(z); });
    Object.keys(parNom).forEach(function (nom) {
      var groupe = parNom[nom].filter(function (z) { return !parNom[nom].some(function (y) { return y !== z && z.indexOf(y + '/') === 0 && poids[y] === poids[z]; }); });
      parNom[nom].forEach(function (z) { noms[z] = nom; });
      groupe.forEach(function (z) {
        var voisine = groupe.some(function (y) { return y !== z && y.slice(0, 2) === z.slice(0, 2); });   // même pays : dire le genre
        var texte = groupe.length < 2 ? nom : nom + ' (' + (voisine ? z.length === 2 ? 'pays' : GENRES[z.split('/').pop().split(':')[0]] || 'zone' : D.zones[z.slice(0, 2)]) + ')';
        table[texte] = z; noms[z] = texte;
      });
    });
    return { noms: noms, table: table, poids: poids };
  }
  /* La clé d'un libellé saisi (`table` : libellé → clé), ou null. Dans l'ordre : le libellé exact (entier, sans sa zone ou sans sa
     parenthèse), le même sans article (« les Grenadines » : l'archipel), puis un libellé qui contient la saisie en mots entiers, qui
     commence par elle, qui la contient. Entre plusieurs, la zone qui a le plus d'escales (`poids` : « Grenadines » seul, celles de
     Saint-Vincent), puis le libellé le plus court. `strict` (port de départ ou de retour) : hors de l'exact, un seul candidat, sinon
     null : « Marin » ne choisit pas au hasard entre trente-sept escales, la page demande de choisir dans la liste. */
  function trouver(saisie, table, poids, strict) {
    var t = String(saisie || '').trim(), p = poids || {};
    var simple = function (x) { return x.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[^a-z0-9]+/g, ' ').trim(); };
    var nu = function (x) { return x.replace(/^(?:les|le|la|l|aux|au|du|des|de|d) /, ''); };
    var parties = function (c) { return [c, c.split(' — ')[0], c.split(' (')[0]].map(simple); };
    if (!t) return null;
    if (Object.prototype.hasOwnProperty.call(table, t)) return table[t];
    var s = simple(t), sn = nu(s), cles = Object.keys(table);
    if (!s) return null;
    var mieux = function (liste) { return table[liste.sort(function (c1, c2) { return (p[table[c2]] || 0) - (p[table[c1]] || 0) || c1.length - c2.length; })[0]]; };
    var exact = cles.filter(function (c) { return parties(c).indexOf(s) >= 0; });
    if (exact.length) return mieux(exact);
    exact = cles.filter(function (c) { return parties(c).map(nu).indexOf(sn) >= 0; });
    if (exact.length) return mieux(exact);
    var mot = new RegExp('(^| )' + s.replace(/ /g, ' ') + '( |$)');
    var niveaux = [function (c) { return mot.test(simple(c)); }, function (c) { return simple(c).indexOf(s) === 0; }, function (c) { return simple(c).indexOf(s) >= 0; }];
    for (var n = 0; n < niveaux.length; n++) {
      var liste = cles.filter(niveaux[n]);
      if (liste.length) return strict && liste.length > 1 ? null : mieux(liste);
    }
    return null;
  }

  var racine = typeof window !== 'undefined' ? window : globalThis;
  racine.portolea = racine.portolea || {};
  racine.portolea.itineraire = { creer: creer, soleil: soleil, vitesses: vitesses, decalage: decalage, hhmm: hhmm, REGLES: REGLES, libelles: libelles, trouver: trouver };
})();
