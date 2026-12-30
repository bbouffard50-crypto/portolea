/* Portolea — moteur d'itinéraire (D040, docs/ITINERAIRE.md) : calcul seul, sans page ni réseau.
   Entrée : les données de assets/itineraire.json (site/itineraire_donnees.py) et une demande : départ, retour, destinations
   souhaitées (`visiter`), dates (`debut`, `fin`) ou seulement `nuits` et `mois`, bateau, équipage.
   Sortie : un programme jour par jour, avec le calcul de chaque étape, les ponts, les formalités et la marge avant la nuit.
   Tout est déterministe : mêmes données, même demande, même programme. Les constantes de REGLES sont les hypothèses du §2 au §5,
   que la demande peut régler (`reglages` : voile, moteur, marge, seuilMoteur ; seuilMoteur à 0 : toujours à la voile). Un programme n'est pas une route de navigation. */
(function () {
  'use strict';
  // Libellés montrés dans la langue de la page (noyau site.js) ; sous Node (tests), le français avec ses {valeurs}.
  var T = (typeof window !== 'undefined' && window.portolea && window.portolea.T) || function (s, v) {
    return v ? s.replace(/\{(\w+)\}/g, function (m, k) { return k in v ? v[k] : m; }) : s;
  };
  var RAD = Math.PI / 180, MIN = 60000, H = 3600000, JOUR = 86400000;

  var REGLES = {
    // Vitesse de plan en nœuds (voile, moteur) selon la longueur en pieds : moyennes constatées en traversée, pas des pointes.
    mono: [[32, 4.5, 5], [38, 5, 5.5], [46, 5.5, 6], [53, 6, 6.5], [999, 6.5, 7]],
    cata: [[43, 5.5, 6.5], [48, 6, 7], [999, 6.5, 7.5]],
    moteur: { moteur_lent: 8, moteur_semi: 14, moteur_rapide: 22 },
    rapideExpose: 12,          // nœuds : un bateau planant ralentit dans la mer du large
    // Bateau à moteur (fondateur, 27/11/2026 : « il va beaucoup plus vite qu'un voilier ») : les milles d'une étape de jour, du
    // rythme et de la portée suivent sa vitesse, rapportée aux 6,5 nœuds d'un catamaran dans les canaux ; les heures du niveau
    // restent. `etapeMax` : milles au plus d'une étape au moteur (autonomie en carburant, avec la réserve).
    moteurRef: 6.5, etapeMax: 150,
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
    longue: 1,                 // points perdus par traversée : trois font un programme tendu (alerte) ; à égalité, la moins fatigante
    margeNuit: { large: 90, normale: 60 },        // minutes avant le coucher du soleil
    // Milles et heures d'une étape de jour. Confirmé : toutes les traversées de jour entre deux îles (Sainte-Lucie → Bequia,
    // 54 milles) ; la lumière du jour fait le reste. Junior : on reste près des côtes.
    niveau: { junior: { nm: 20, h: 4 }, confirme: { nm: 60, h: 10.5 }, expert: { nm: 75, h: 11.5 } },
    rythme: { detente: { nm: [8, 15], repos: 1 / 3, grandes: 1 }, equilibre: { nm: [15, 25], repos: 1 / 5, grandes: 1 },
              intense: { nm: [25, 40], repos: 0, grandes: 2 },
              // Les quatre styles de croisière du formulaire (fondateur, 27/11/2026, D071) : chacun porte son rythme.
              farniente: { nm: [8, 18], repos: 1 / 3, grandes: 1 }, terroir: { nm: [15, 28], repos: 1 / 4, grandes: 1 },
              cap: { nm: [25, 50], repos: 0, grandes: 7 } },
    // Style de croisière (D071) : un rythme (ci-dessus) et des points d'escale, `poids` par point de critère au-dessus ou au-dessous
    // de 6 (critère inconnu : 6) ; `port` : points perdus par un port (gagnés s'il est négatif). Découverte et farniente : abri,
    // plan d'eau calme, eau claire, plage, débarquement en annexe. Escales et terroir : commerces et ports (comme « culture »), débarquement. Cap et traversées : un
    // refuge sûr en fin d'étape ; une crique isolée (usage « sauvage » 7 ou plus) perd `isole`. Équilibré : la note seule.
    styles: { farniente: { poids: { abri_vent: 0.3, roulis: 0.3, eau: 0.2, plage: 0.2, debarquement: 0.1 }, port: 1 },
              terroir: { poids: { debarquement: 0.2 }, commerces: 1.5, port: -1 },
              cap: { poids: { abri_vent: 0.15, tenue: 0.1 }, isole: 0.5 },
              equilibre: { poids: {} } },
    difficile: { approche: 3, roulis: 3, debarquement: 3 },
    // Un événement du calendrier la nuit passée à l'escale (fondateur, 27/11/2026, D074) : une édition datée qui couvre cette
    // nuit (carnaval, régate, festival), ou le jour d'un rendez-vous hebdomadaire ; une fois par événement, pas sans dates.
    // `jours` : durée au plus d'une édition datée qui compte (une saison de courses, un mois de festival : affichés, pas comptés).
    evenement: { date: 1.5, hebdo: 0.5, jours: 16 },   // notes au plus d'un mouillage « difficile d'accès » (case du formulaire)
    grande: 25, grandeDeTrop: 4,   // milles d'une « grande étape » ; points perdus quand elle dépasse la part du rythme
    premiere: 3, premiereTard: 1, tard: 900,      // heures de la première étape ; 1 heure si le départ est après 15 h
    priseEnMain: 600,          // 10 h : premier appareillage d'un bateau loué quand l'équipage a embarqué la veille au soir
                               // (inventaire et mise en main le matin : aucun programme de loueur ne part avant)
    priseRoute: 5.25,          // heures de mer au plus ce jour-là, même en route vers une destination : parti à 10 h, on mouille vers 15 h
    margeRetour: 60,           // minutes entre l'arrivée au port de retour et l'heure de restitution : plein et état des lieux
    derniere: 2,               // heures de la dernière étape quand le retour est le matin
    nuitEnMer: { nm: [60, 130], depart: [900, 1020], arriveeMax: 720 },
    // Traversée de plusieurs jours vers une destination lointaine, et retour (Los Roques depuis la Martinique : 379 milles) :
    // milles au plus, heure d'appareillage, ports d'arrivée essayés par destination, traversées au plus dans une croisière ;
    // `soleilHaut` : minutes après le lever avant d'entrer dans un mouillage dont l'approche n'est pas notée facile (récifs) ;
    // `sejour` : nuits sur place au moins entre deux traversées ; `marge` : jours gardés avant la restitution au retour d'une
    // traversée (fenêtre météo) ; `longe` : milles en deçà desquels la route « passe au large » d'un pays déconseillé.
    large: { nm: 700, depart: 480, arrivees: 3, max: 4, soleilHaut: 150, sejour: 2, marge: 1, longe: 50 },
    pont: 15,                  // minutes pour franchir un pont
    interne: 60,               // minutes de formalité à chaque port d'un pays qui l'exige
    bureauInconnu: [[540, 720]],                  // heures supposées d'un bureau sans horaires : 9 h-12 h en semaine
    avitaillement: { famille: 3, autres: 4 },     // jours entre deux escales où l'on trouve des commerces
    eau: 7,                    // nuits entre deux points d'eau (réservoirs d'un bateau de location, usage économe)
    classique: 2,              // points d'une escale où tous les programmes du secteur passent la nuit ; en proportion sinon
    classiqueVoeu: 5,          // de plus, la première fois, pour un coin classique de la destination (les Tobago Cays, Salt Whistle Bay) ;
                               // 3 jusqu'au 27/11/2026 : depuis Le Marin en dix nuits, une troisième nuit à Bequia passait avant les
                               // Tobago Cays, que font 20 programmes réels sur 22 (dont 12knots et GlobeSailor, donnés par le fondateur)
    inconnue: 3.5,             // note au plus d'une escale que le guide ne connaît que par son nom
    connue: 0.75,              // part connue des critères à partir de laquelle la note d'une escale vaut entière (confiance « élevée »)
    paysage: 0.25,             // points par point de paysage au-dessus ou au-dessous de 6 : un port de commerce (2) perd 1, les Pitons (10) gagnent 1
    sansAvis: 2,               // note au plus d'une escale sans avis sur la nuit (port de commerce, baie sans note) : on y passe, on n'y séjourne pas
                               // (à 4,5, Grand'Rivière, La Cherry ou le port de Basse-Terre servaient de nuit sans nécessité)
    rouleur: 1.5,              // points en moins pour la nuit au port d'entrée d'un pays fermé (voir fermes), que le roulis classe « de jour »
    pause: { note: 7, detour: 3, duree: 120, etape: 3 },
    saut: 1.5,                 // milles : en dessous, changer d'escale n'est pas une navigation
    repos: { note: 7, jour: 2, du: 5 },           // un jour sans navigation : escale notée 7 au moins, pas avant le troisième jour ;
                               // points du repos quand il est dû (un jour sur trois ou sur cinq selon le rythme)
    cap: { poids: 0.12, max: 2.5, rayon: 0.35 },   // points par mille gagné : on s'éloigne la première moitié, jusqu'au rayon
                               // (part des milles de la croisière au rythme choisi), on revient la seconde
    deja: 5, evite: 3,         // points perdus à revenir sur une escale, ou à reprendre celle d'un programme déjà proposé
    // Croisière de référence (D147) : le programme public du secteur qui ressemble à la demande ; une nuit là où il dort ce
    // jour-là vaut `jour`, la veille ou le lendemain `voisin`. Les contraintes dures (heures de jour, clearance, fermetures,
    // tirant d'eau) passent avant ; le programme dit chaque écart et sa raison.
    reference: { jour: 10, voisin: 5, premierSoir: 25 },   // `premierSoir` : milles au moins d'une nuit en mer dès le soir de l'embarquement (skipper pro)
    memeBaie: 1.2,             // milles : en deçà d'une escale déjà faite, une autre escale compte comme un retour (voir dejaVu)
    frontiereRetour: 3,        // points perdus à passer une frontière le matin du retour : la clearance avant de rendre le bateau
    dernierSoir: 4,            // points perdus quand une famille passe le dernier soir à la base ou dans sa baie (fondateur,
                               // 26/11) : comme chez les loueurs, le dernier soir au mouillage voisin (Sainte-Anne pour Le Marin)
    crochet: 3,                // points perdus pour une seule nuit dans un pays avant de revenir au pays d'avant : deux clearances
                               // pour une nuit (Montserrat depuis Antigua, Saba depuis Saint-Martin)
    zigzag: 5,                 // points perdus à un troisième séjour dans un même pays (l'aller et le retour en font deux) :
                               // deux clearances de plus, que le reste du score ne voit pas
    // Calés sur 327 croisières jugées par des skippers (26/11/2026) : plus chers, la frontière et le près font hésiter le moteur à
    // sortir du pays (Antigua seule de 14 à 21 nuits) ou le laissent au port (Montserrat, Little Bay cinq nuits).
    frontiere: 0.5,            // points perdus à chaque frontière passée : sortie et entrée, une demi-matinée et des frais
    contre: 0.6,               // points perdus par heure de mer au près ou en louvoyage, à la voile comme au moteur : on tape dans la mer
    // Une escale classique (`cl` : part des vingt programmes réels qui y dorment) vaut ses points une fois : pas à un retour dans
    // la même baie. Une seconde nuit sur place vaut `classiqueRepos` × la part des programmes qui y passent deux nuits (`cl2` :
    // Bequia 7 sur 20, Tobago Cays 4) : à la part des escales, Bequia prenait quatre nuits et plus dans 44 programmes sur 327.
    classiqueRepos: 5,
    voeu: 30,                  // points d'approche d'une destination souhaitée, gagnés à mesure qu'on s'en approche
    proche: 0.08,              // points perdus par mille entre deux escales d'une destination souhaitée
    sejour: 12, ile: 10, coin: 1.5, // points par nuit passée dans une destination souhaitée, et pour un coin nouveau (à plus de 1,5 mille
                               // des escales déjà faites là-bas) : on fait le tour de l'archipel plutôt que du même mouillage.
                               // 5 et 3 jusqu'au 03/12/2026 (D090) : « Grenadines » demandé, on veut y passer le plus de nuits, le reste
                               // n'est que la route ; Le Marin en dix nuits rentrait par Kingstown au lieu d'une quatrième nuit sur place,
                               // et en quatorze ne voyait ni Union ni Petit-Saint-Vincent.
    sortieValide: 24,          // heures pour quitter un pays après la clearance de sortie, quand la table ne le dit pas
    faisceau: 12, faisceauVoeu: 3,  // états gardés par jour ; trois fois plus quand une destination est souhaitée
    faisceauFaits: 6,               // et au moins autant par ensemble de destinations déjà vues
    // Sans destination, une seconde recherche deux fois plus large garde aussi un second chemin par escale quand il n'a pas fait
    // les mêmes escales : il en garde de bonnes pour la suite. Son programme est retenu s'il vaut au moins un point de plus que
    // les autres.
    seconde: { faisceau: 24, gain: 1, parPays: 8 }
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
    if (lo > 180) lo -= 360;   // Pacifique : longitudes continues au-delà de l'antiméridien (D116)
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

  function moteur(D) {
    var lieux = D.lieux, parCle = {}, voisins = D.noeuds.map(function () { return []; }), arbres = {}, etapes = {}, courant = {};
    lieux.forEach(function (l, i) { l.i = i; parCle[l.k] = l; });
    /* Pays fermés : ils ont des ports d'entrée, mais aucun où dormir d'après les fiches (tous « de jour », réglementés sans avis…). */
    var fermes = {}, ouverts = {};
    lieux.forEach(function (l) {
      var c = D.clearance[l.k];
      if (!c || c.en === 0) return;
      var dort = l.st !== 'interdit' && l.t !== 'r' && !l.cm && l.nuit !== 'jour' && !(l.rep && !l.nuit) && !(l.st === 'restreint' && l.note == null && !l.nuit && (l.us || {}).nuit == null);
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

    /* Zone de courant (D123) qui contient le point ce mois-ci : [id, vers (degrés), nœuds, lon, lat, lon, lat, nom, type, max, mois
       de début, mois de fin], la première de la liste ; null hors zone. Type g : courant établi ; m : de marée ; v : variable. */
    function zoneCourant(lo, la, mois) {
      for (var i = 0, z; (z = (D.courants || [])[i]); i++) {
        if (z[10] && (z[10] <= z[11] ? mois < z[10] || mois > z[11] : mois < z[10] && mois > z[11])) continue;
        if (z[3] <= lo && lo <= z[5] && z[4] <= la && la <= z[6]) return z;
      }
      return null;
    }

    /* Le conseil de l'étape (D123) : la zone où le bateau passe le plus d'heures dans le courant, la dérive sans correction (milles,
       positive vers la droite de la route) et la correction de cap (degrés) ; `cote` : direction où viser plus. Rien sous 1,5 mille ou 3°. */
    function conseilCourant(res, zc, route) {
      var z = Object.keys(zc).sort(function (x, y) { return zc[y] - zc[x]; })[0], angle = res.enCourant ? res.angle / res.enCourant : 0;
      if (!z || Math.abs(res.derive) < 1.5 || Math.abs(angle) < 3) return null;
      var q = (D.courants || []).filter(function (x) { return x[0] === z; })[0];
      return { zone: z, nom: q[7], vers: q[1], nd: q[2], angle: Math.round(Math.abs(angle)), derive: Math.round(Math.abs(res.derive) * 2) / 2,
               cote: Math.round((route + (res.derive > 0 ? -90 : 90) + 360) % 360) };
    }

    /* Temps (heures) et nature d'un tronçon, en trois parts calculées à part : exposée à la mer du large (mer formée,
       courant), déventée sous une terre large (vent réduit), abritée de la mer mais dans le vent (mer plate, vent entier). */
    function troncon(nm, route, expo, devente, v, w, bateau, r, alize, cz) {
      var angle = ecart(route, w.dir), voilier = v.voile > 0, coque = bateau.type === 'mono' ? 'mono' : 'cata';
      var allure = angle < REGLES.pres[coque] ? 'louvoyage' : angle < 60 ? 'pres' : angle <= 150 ? 'travers' : 'arriere';
      var res = { heures: 0, parcouru: 0, moteur: 0, allure: allure, derive: 0, angle: 0, enCourant: 0 };
      [[expo, true, 1], [devente, false, REGLES.devent], [1 - expo - devente, false, 1]].forEach(function (p) {
        if (p[0] <= 1e-9) return;
        var d = nm * p[0], force = w.force * p[2], vit, moteur = !voilier, fd = 1;
        if (voilier) {
          var porte = v.voile * Math.min(1, force / REGLES.ventPlein);   // ce que le vent permet, toutes allures confondues
          vit = porte * REGLES.coef[allure] * (p[1] && alize ? REGLES.canal : 1);
          fd = allure === 'louvoyage' ? REGLES.louvoyage[coque] : REGLES.detour[allure] || 1;
          // Au moteur par petit temps ou dans le dévent, et au près quand la voile avance de moins de `seuilMoteur` nœuds vers le but.
          if (porte < r.seuilMoteur || ((allure === 'louvoyage' || allure === 'pres') && vit / fd < r.seuilMoteur)) moteur = true;
        }
        if (moteur) {
          fd = 1;
          vit = bateau.type === 'moteur_rapide' && p[1] ? Math.min(v.moteur, REGLES.rapideExpose) : v.moteur;
          if (p[1] && angle < 60) vit *= REGLES.faceMer;
        }
        // Courant de la zone (D123, data/courants) sur la part exposée ; à défaut, l'alizé des Antilles (D116) : 0,5 nœud vers l'ouest.
        var cv = cz ? cz[2] : alize ? REGLES.courant : 0, cd = cz ? cz[1] : 270, eau = vit, tr = 0;
        if (p[1] && cv) { vit += cv * Math.cos((route - cd) * RAD); tr = cv * Math.sin((cd - route) * RAD); }
        var h = d * fd / Math.max(vit, 1);
        if (tr) { res.derive += h * tr; res.angle += h * Math.asin(Math.max(-1, Math.min(1, tr / Math.max(eau, 1)))) / RAD; res.enCourant += h; }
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
      var res = { nm: 0, parcouru: 0, brut: 0, moteur: 0, expose: 0, devente: 0, vent: w, trace: noeuds.map(function (x) { return D.noeuds[x]; }), allures: {},
                  derive: 0, angle: 0, enCourant: 0 }, zc = {}, avis = {};
      for (var i = 0; i + 1 < noeuds.length; i++) {
        var p = D.noeuds[noeuds[i]], q = D.noeuds[noeuds[i + 1]];
        var arete = voisins[noeuds[i]].filter(function (x) { return x[0] === noeuds[i + 1]; })[0];
        var cz = zoneCourant((p[0] + q[0]) / 2, (p[1] + q[1]) / 2, mois);
        if (cz && cz[8] && cz[8] !== 'g') { if (!avis[cz[0]]) avis[cz[0]] = { zone: cz[0], nom: cz[7], type: cz[8], max: cz[9] }; cz = null; }   // conseil seul
        var s = troncon(arete[1], cap(p, q), arete[2], arete[3], v, w, bateau, r, !a.bs, cz);
        res.derive += s.derive; res.angle += s.angle; res.enCourant += s.enCourant;
        if (cz && s.enCourant) zc[cz[0]] = (zc[cz[0]] || 0) + s.enCourant;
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
      res.courant = conseilCourant(res, zc, cap([a.lo, a.la], [b.lo, b.la]));
      res.avisCourant = Object.keys(avis).map(function (k) { return avis[k]; });   // courants de marée et variables traversés
      res.heures = Math.max(REGLES.etapeMin, Math.ceil((res.brut * (1 + r.marge) + REGLES.manoeuvres) * 4 - 1e-9) / 4);
      res.nm = Math.round(res.nm * 10) / 10; res.parcouru = Math.round(res.parcouru * 10) / 10;
      etapes_.set(cle, res);
      return res;
    }

    /* La saison cyclonique couvre-t-elle ce mois à cette escale ? `cy` : ses saisons [début, fin] (D116) ; sans `cy`, juin à novembre. */
    function cyclones(l, mois) {
      return (l.cy || [[6, 11]]).some(function (s) { return s[0] <= s[1] ? s[0] <= mois && mois <= s[1] : mois >= s[0] || mois <= s[1]; });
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

    var BARRE = { pro: { skipper: true, nuit: 'utile' }, debutant: { skipper: false, niveau: 'junior', nuit: 'non', equipage: 'famille' },
                  cotier: { skipper: false, niveau: 'confirme', nuit: 'non' }, large: { skipper: false, niveau: 'expert', nuit: 'utile' } };
    function programme(demande, options) {
      var o = options || {}, depart = parCle[demande.depart], retour = parCle[demande.retour || demande.depart];
      if (!depart || !retour) return { erreur: T('Escale de départ ou de retour inconnue.') };
      // Port derrière un pont dont l'ouverture n'est pas sûre (Marina Royale, pont de Sandy Ground) : le dire, et le port voisin.
      var bloque = [depart, retour].filter(function (l) { return ponts(l) === null; })[0];
      if (bloque) {
        var voisin = lieux.filter(function (l) { return l.t === 'p' && l.p === bloque.p && ponts(l) !== null; })
          .sort(function (x, y) { return milles([x.lo, x.la], [bloque.lo, bloque.la]) - milles([y.lo, y.la], [bloque.lo, bloque.la]); })[0];
        var pont = D.ponts[D.acces[bloque.k][0][0]];
        var nomPont = pont.nom.charAt(0).toLowerCase() + pont.nom.slice(1);
        return { erreur: voisin
          ? T('{escale} est derrière le {pont}, dont les ouvertures ne sont pas sûres en ce moment : choisissez {voisin}, tout près.', { escale: bloque.n, pont: nomPont, voisin: voisin.n })
          : T('{escale} est derrière le {pont}, dont les ouvertures ne sont pas sûres en ce moment.', { escale: bloque.n, pont: nomPont }) };
      }
      var jourDe = function (texte) { var x = texte.split('-'); return Date.UTC(+x[0], x[1] - 1, +x[2]); };
      var base, suppose = !demande.debut;
      if (demande.debut) base = jourDe(demande.debut);
      else {   // premier samedi à partir du 8 du mois : le jour habituel d'un embarquement
        var auj = new Date(), m = +demande.mois || auj.getUTCMonth() + 1;
        base = Date.UTC(+demande.annee || auj.getUTCFullYear() + (m < auj.getUTCMonth() + 1 ? 1 : 0), m - 1, 8);
        base += (6 - new Date(base).getUTCDay() + 7) % 7 * JOUR;
      }
      var nuits = demande.fin ? Math.round((jourDe(demande.fin) - base) / JOUR) : +demande.nuits;
      if (!(nuits >= 1 && nuits <= 30) || nuits % 1) return { erreur: T('La croisière doit durer de 1 à 30 nuits, en nuits entières.') };
      // Qui tient la barre (D147, fondateur 29/12/2026) : une seule réponse d'usager règle skipper, niveau, navigation de nuit et
      // équipage ; les anciens champs restent lus pour les demandes enregistrées avant. La réponse est consommée ici : les essais
      // dérivés de la demande (pistes « navigation de nuit » ou « skipper professionnel », variantes) changent ces champs un à un.
      if (BARRE[demande.barre]) demande = Object.assign({}, demande, BARRE[demande.barre], { barre: null });
      var bateau = demande.bateau || { type: 'cata', longueur: 12.8, tirant: 1.3 };
      // Avec un skipper professionnel à bord, c'est lui qui fixe ce qui est possible : étapes d'un équipage expert, navigation de nuit.
      var skipper = !!demande.skipper;
      var niveau = skipper ? 'expert' : REGLES.niveau[demande.niveau] ? demande.niveau : 'confirme', cap_ = REGLES.niveau[niveau];
      var famille = demande.equipage === 'famille_enfants' || demande.equipage === 'famille';
      var loue = demande.loue !== false, style = demande.style || 'mix';
      var mois = new Date(base).getUTCMonth() + 1, jourAn = mois * 100 + new Date(base).getUTCDate();
      var noel = !depart.bs && (jourAn >= 1215 || jourAn <= 131);   // vents de Noël : l'alizé des Antilles, pas ailleurs (D116)
      // Un style de croisière (D071) fixe le rythme ; sans lui, le rythme saisi (demandes d'avant le 27/11/2026).
      var ordre = ['detente', 'equilibre', 'intense'], nomRythme = REGLES.styles[style] ? style : REGLES.rythme[demande.rythme] ? demande.rythme : 'equilibre';
      if (noel && (niveau === 'junior' || famille) && ordre.indexOf(nomRythme) > 0) nomRythme = ordre[ordre.indexOf(nomRythme) - 1];
      var rythme = REGLES.rythme[nomRythme], v = vitesses(bateau, demande.reglages);
      // Une famille ne dépasse pas les milles de son rythme (détente : 15) : la fourchette devient un plafond (D068, fondateur).
      if (famille && rythme.nm[1] < cap_.nm) cap_ = { nm: rythme.nm[1], h: cap_.h };
      // Bateau à moteur : ses milles d'une journée suivent sa vitesse (le rythme et la portée aussi), ses heures non.
      var plusVite = REGLES.moteur[bateau.type] ? Math.max(1, v.moteur / REGLES.moteurRef) : 1;
      if (plusVite > 1) {
        cap_ = { nm: Math.min(REGLES.etapeMax, Math.round(cap_.nm * plusVite)), h: cap_.h };
        rythme = Object.assign({}, rythme, { nm: rythme.nm.map(function (m) { return Math.round(m * plusVite); }) });
      }
      // Navigation de nuit : la case « J'autorise la navigation de nuit » suffit (fondateur, 27/11/2026), sauf à un équipage
      // amateur (junior) ; en location, le contrat du loueur doit le permettre, et la page le rappelle.
      var nuitPermise = !!demande.nuit && demande.nuit !== 'non' && niveau !== 'junior';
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
      function zone(l) { return l.fz || D.fuseaux[l.p] || 'America/Martinique'; }   // fz : fuseau de la région (D116)
      function instant(j, min, l) { var t = base + j * JOUR + min * MIN; return t - decalage(zone(l), t) * MIN; }
      function local(ms, j, l) { return (ms + decalage(zone(l), ms) * MIN - base - j * JOUR) / MIN; }  // minutes depuis le minuit du jour j
      function semaine(j) { return (new Date(base + j * JOUR).getUTCDay() + 6) % 7; }                  // 0 = lundi
      function soleilDe(l, j) { return soleil(l.la, l.lo, base + j * JOUR); }

      /* Destinations souhaitées (`visiter` : clés d'escale, d'île, d'archipel ou de pays, avec les zones qui leur sont liées) :
         atteinte par une nuit sur place. `dist` : milles de chaque nœud à l'escale la plus proche de la destination ; `d0` :
         depuis le départ. `masque[i]` : les destinations dont l'escale i fait partie. */
      var masque = new Int32Array(lieux.length);
      // Une destination qui en vaut une autre (`vaut`, D090) : « Saint-Vincent-et-les-Grenadines », ce sont les Grenadines.
      var vaut = D.vaut || {}, inconnus = [], voeux = (demande.visiter || []).map(function (w) { return vaut[w] || w; }).filter(function (w, x, t) { return t.indexOf(w) === x; }).map(function (w) {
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
      // Lointaine : au-delà d'une nuit en mer, jugée sur son port d'arrivée (la plus proche de ses escales par où entrer dans le
      // pays), pas sur son premier caillou : Tobago est à 119 milles de Saint-Vincent par un mouillage de jour, à 134 par Scarborough.
      voeux.forEach(function (w) {
        w.dPorte = w.cibles.reduce(function (r, c) { return territoire(c.p) === territoire(depart.p) || entrable(c) ? Math.min(r, duDepart[c.nd]) : r; }, Infinity);
      });
      var lointain = function (w) { return isFinite(w.dPorte) && w.dPorte > REGLES.nuitEnMer.nm[1]; };
      // Traversée de plusieurs jours : nuit permise, et pas une vedette (autonomie).
      var hauturier = nuitPermise && !/^moteur_(semi|rapide)$/.test(bateau.type);
      var auLarge = hauturier && voeux.some(lointain), maxMer = auLarge ? REGLES.large.max : 1;
      // Une destination lointaine que l'on gagne par une traversée n'élargit pas le cercle : ses abords suffisent.
      var portee = voeux.reduce(function (r, w) { return hauturier && lointain(w) ? r : Math.max(r, 2 * w.d0 + 60); }, (nuits * 30 + 40) * plusVite);
      var region = lieux.filter(function (l) {
        return duDepart[l.nd] + versRetour[l.nd] <= portee || (auLarge && voeux.some(function (w) { return lointain(w) && w.dist[l.nd] <= cap_.nm; }));
      });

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
      /* On y dort quand même dans un pays fermé (aucun port d'entrée où dormir : la Dominique, Anguilla), pour un équipage confirmé :
         au port d'entrée pour la clearance (Portsmouth, Road Bay), et dans les autres mouillages autorisés que le roulis classe
         « de jour » (Mahaut, Dublanc ; pas une réserve à bouées de jour comme Champagne Beach), sans lesquels le retour de la
         Dominique ne tient pas dans la journée. La journée le dit (`rouleuse`). Partout ailleurs, la fiche fait foi. */
      function ouvreur(l) { return rouleur(l) && fermes[l.p] && (entrable(l) || l.st !== 'restreint') && niveau !== 'junior' && !famille; }
      /* … et hors du port d'entrée, une seule nuit par programme : celle qu'il faut pour rentrer (de Mahaut à Saint-Pierre), pas un
         tour des rades rouleuses de la Dominique au lieu de rester à Portsmouth. */
      function rouleurPays(l) { return ouvreur(l) && !entrable(l); }
      /* Escale dont on ne sait rien pour la nuit : connue par son seul nom ; mouillage sans note ni avis sur la nuit que les programmes
         ne nomment pas ; port sans note, avis sur la nuit, eau, carburant ni table d'avitaillement, même avec un bureau de douane
         (Fort Bay à Saba, le port de commerce de Basse-Terre, Heritage Quay). On y passe s'il le faut (clearance, étape), on n'y
         séjourne pas. */
      function sansAvis(l) {
        if (l.osm) return true;
        if (l.t === 'm') return !l.nuit && (l.us || {}).nuit == null && !(l.cl >= 0.15);   // une note d'ensemble ne dit rien de la nuit (La Cherry)
        return l.t === 'p' && !l.av && !l.eau && !l.gaz && l.note == null && !l.nuit && !(l.cl >= 0.15);   // un bureau de douane seul ne dit rien de la nuit ; une escale des programmes réels, si (Canouan)
      }
      /* Pourquoi l'escale ne convient pas pour la nuit, ou null. Le départ et le retour, choisis par l'équipage, y échappent. */
      function refusNuit(l) {
        if (l === depart || l === retour) return null;
        if (l.st === 'interdit') return 'mouillage interdit';
        if (l.t === 'r') return 'chantier';   // on y va pour des travaux, pas en croisière
        // Connue par la seule carte OpenStreetMap : chantier, shipchandler, terminal de paquebots, bouée sans nom… pas une nuit.
        if (l.osm) return 'escale connue par son seul nom';
        if (l.cm) return 'port de commerce, pas d’accueil plaisance';   // D129 : port d'entrée ou repère, on n'y dort pas
        if (l.nuit === 'jour' && !ouvreur(l)) return 'mouillage de jour';   // comme sa fiche (« Mouillage de jour »)
        if (l.rep && !l.nuit) return 'repère sans avis sur la nuit';   // îlot ou récif où l'on mouille de jour, faute de mieux savoir
        // Zone réglementée dont on ne sait rien d'autre (ni note, ni avis sur la nuit) : pas d'étape de nuit à l'aveugle.
        if (l.st === 'restreint' && l.note == null && !l.nuit && (l.us || {}).nuit == null) return 'mouillage réglementé sans avis sur la nuit';
        if (l.as === 'oui' && !demande.echouage) return 'assèche à basse mer : bateau qui ne peut pas s’échouer';   // D118
        if (bateau.tirant) {
          if (l.te != null && l.te < bateau.tirant) return 'tirant d’eau ' + bateau.tirant + ' m pour ' + l.te + ' m admis';
          if (l.te == null && l.pr != null && l.pr < bateau.tirant + 0.5) return 'profondeur ' + l.pr + ' m pour ' + bateau.tirant + ' m de tirant d’eau';
        }
        if (l.lg != null && bateau.longueur && l.lg < bateau.longueur) return 'longueur limitée à ' + l.lg + ' m';
        var cr = l.cr || {};
        // Junior (D067) : ni approche délicate ni technique (récifs non balisés, passe étroite, courant) ; « facile » et « dangers
        // balisés » lui conviennent, de jour. Le roulis est une affaire de confort, pas d'expérience : il pèse dans la note du
        // mouillage, il n'écarte pas un équipage junior.
        if (niveau === 'junior' && cr.approche != null && cr.approche <= 3) return 'approche délicate pour un équipage junior';
        if (demande.equipage === 'famille_enfants' && l.ex && l.ex.famille) return 'famille : ' + l.ex.famille;
        // « J'exclus les mouillages difficiles d'accès » (D071) : approche délicate ou technique, très rouleur, débarquement difficile.
        if (demande.exclureDifficiles && l.t === 'm') {
          var dif = REGLES.difficile;
          if (cr.approche != null && cr.approche <= dif.approche) return 'approche difficile (vous excluez les mouillages difficiles d’accès)';
          if (cr.roulis != null && cr.roulis <= dif.roulis) return 'souvent rouleur (vous excluez les mouillages difficiles d’accès)';
          if (cr.debarquement != null && cr.debarquement <= dif.debarquement) return 'débarquement difficile (vous excluez les mouillages difficiles d’accès)';
        }
        if (ponts(l) === null) return 'derrière un pont dont l’ouverture n’est pas sûre';
        return null;
      }

      /* Ouvert à la houle de nord, l'hiver : le mouillage reste possible, mais il roule quand cette houle rentre (quelques
         jours par mois). Un point de moins, et le programme le dit ; la prévision tranchera à l'approche du départ. */
      function houleDeNord(l) { return (mois >= 11 || mois <= 3) && (l.hd || []).some(function (h) { return h === 'N' || h === 'NO'; }); }

      /* Note de l'escale sur 10 pour le style de croisière ; 5,5 pour un port ; sans note d'ensemble, celle de l'usage « nuit »
         quand on la connaît, 5 sinon. Une note fondée sur peu de critères est ramenée vers 5, en proportion de la part connue
         (`pc`) : tenue et commerces seuls donnaient 7,8 à une rade de pêche, plus qu'aux Tobago Cays. Le paysage compte en plus. */
      function note(l) {
        var us = l.us || {}, cr = l.cr || {}, n = l.t !== 'm' ? 5.5 : l.note != null ? l.note : us.nuit != null ? us.nuit : 5;
        if (l.t === 'm' && l.note != null && l.pc != null) n = 5 + (n - 5) * Math.min(1, l.pc / REGLES.connue);
        if (cr.paysage != null) n += (cr.paysage - 6) * REGLES.paysage;
        if (houleDeNord(l)) n -= 1;
        if (l.cl) n += REGLES.classique * l.cl;   // une escale classique : là où vont la plupart des équipages
        if (ouvreur(l)) n -= REGLES.rouleur;
        if (sansAvis(l)) n = Math.min(n, l.osm ? REGLES.inconnue : REGLES.sansAvis);   // port de pêche, quai de commerce, baie sans note… à défaut d'autre chose
        if (style === 'famille') n = us.famille != null ? us.famille : n - 1;
        else if (style === 'sport') n += Math.min(2, 0.7 * (l.act || 0));
        else if (style === 'culture') n += (cr.avitaillement >= 8 ? 1.5 : 0) + (l.t === 'p' ? 1 : 0);
        else if (REGLES.styles[style]) {
          var st = REGLES.styles[style];
          Object.keys(st.poids).forEach(function (c) { n += st.poids[c] * ((cr[c] != null ? cr[c] : 6) - 6); });
          if (st.port && l.t === 'p') n -= st.port;
          if (st.commerces && cr.avitaillement >= 8) n += st.commerces;
          if (st.isole && l.t === 'm' && us.sauvage >= 7) n -= st.isole;
        }
        return Math.max(0, Math.min(10, n));
      }
      /* Vivres et eau : la table d'avitaillement du port quand elle existe (`av` : vivres 0 à 2, eau, carburant), sinon ce que
         disent la fiche du mouillage ou les services du port. */
      function commerces(l) { return l.av ? l.av[0] >= 2 : (l.t === 'p' && !l.osm) || ((l.cr || {}).avitaillement >= 8); }   // un port connu par son seul nom : rien de sûr
      function pointEau(l) { return l.av ? l.av[1] === 1 : !!l.eau || (!!l.bs && l.t === 'p' && !l.osm); }   // hors Antilles, sans table : un port a son eau, comme ses commerces (D116)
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
          // Le jour de l'embarquement, après l'arrivée à bord ; avec un skipper professionnel, dans la journée, avant les équipiers (D147).
          var m0 = fenetre(c, j, j === 0 && !skipper ? heureDepart : 360, duree);
          if (m0 != null && instant(j, m0, a) + duree * MIN <= dep) { fo.debut = instant(j, m0, a); return { formalite: fo }; }
          var mv = j >= 1 ? fenetre(c, j - 1, j - 1 === 0 && !skipper ? heureDepart : 0, duree) : null;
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
        // Pays où l'on déclare en ligne puis l'on mouille (îles françaises, États-Unis : `ed` = 0) : la dernière nuit, le bureau du
        // port de retour vise l'attestation le matin de la restitution (D147 : Sainte-Anne la veille, la capitainerie du Marin au retour).
        var cr = D.clearance[retour.k];
        if (f && f.ed === 0 && j === nuits - 1 && cr && b !== retour && territoire(retour.p) === territoire(b.p)) {
          var mr = fenetre(cr, j + 1, 0, cr.d * 60);
          if (mr != null && mr + cr.d * 60 <= heureRetour) {
            fo.quand = 'retour'; fo.bureau = cr.nom; fo.debut = instant(j + 1, mr, retour); fo.inconnu = !Object.keys(cr.h).length; fo.fiabilite = cr.f;
            return { formalite: fo, libre: 0 };
          }
        }
        m = fenetre(c, j + 1, 0, duree);
        if (m == null) return { refus: 'bureau de clearance de ' + b.n + ' fermé à l’arrivée et le lendemain' };
        fo.quand = 'lendemain'; fo.debut = instant(j + 1, m, b);
        return { formalite: fo, libre: fo.debut + duree * MIN };
      }

      /* La formalité du port, à l'arrivée, dans un pays où chaque port en demande une (Trinité-et-Tobago, Cuba…) ; null ailleurs. */
      function formalitePort(b, arrivee) {
        var fb = D.formalites[b.p];
        return fb && fb.i === 'port' ? { type: 'interne', lieu: b.k, duree: REGLES.interne, debut: arrivee, fiabilite: fb.f } : null;
      }
      /* Une navigation de jour de a vers b le jour j : {refus} ou la journée horodatée. Départ à `depMinutes` (8 h 30) ; à 7 h
         pour une étape de plus de 5 heures ; au lever du soleil pour une traversée de plus de 8 heures. `fixe` : heure imposée
         (premier et dernier jour). `anticipe` : clearance de sortie faite ici avant d'appareiller (voir anticiper). */
      /* Seuil ou écluse (D118) : l'escale ne s'ouvre que `ac[1]` heures de part et d'autre de la pleine mer. Rend la fenêtre
         qui contient `t` ou la suivante ({ t: instant de passage, debut, fin }), ou null sans fenêtre connue. Les pleines mers
         viennent des constantes de marée de l'escale (`mc`, maree.js). */
      function fenetreMaree(l, t) {
        var M = racine.portolea && racine.portolea.maree, h = l.ac && l.ac[1];
        if (!h || !l.mc || !M) return null;
        var pm = M.extremes(l.mc, t - (h + 7) * H, t + 30 * H).filter(function (x) { return x.haute && t <= x.t + h * H; })[0];
        return pm ? { t: Math.max(t, pm.t - h * H), debut: pm.t - h * H, fin: pm.t + h * H, pm: pm.t } : null;
      }
      function passageMaree(l, w, sens, j) {
        return { lieu: l.k, nom: l.n, sens: sens, type: l.ac[0], debut: w && hhmm(local(w.debut, j, l)), fin: w && hhmm(local(w.fin, j, l)),
                 pm: w && hhmm(local(w.pm, j, l)) };
      }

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
        var marees = [], wa = a.ac && fenetreMaree(a, dep);   // D118 : sortir par le seuil ou l'écluse pendant sa fenêtre
        if (wa) dep = wa.t;
        if (a.ac && a !== b) marees.push(passageMaree(a, wa, 'sortie', j));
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
        var wb = b.ac && fenetreMaree(b, t);   // D118 : arriver au seuil ou à l'écluse pendant sa fenêtre
        if (wb) {
          if (!pa.length && !wa) appareillage += wb.t - t;   // on part plus tard plutôt que d'attendre devant la porte
          t = wb.t;
        }
        if (b.ac) marees.push(passageMaree(b, wb, 'entree', j));
        var auPort = formalitePort(b, t);
        if (auPort) { formalites.push(auPort); t += REGLES.interne * MIN; }
        var coucher = soleilDe(b, j).coucher, limite = arriveeMax != null ? arriveeMax : coucher - margeNuit(b) * MIN;
        if (t > limite + 1000) return { refus: 'arrivée à ' + hhmm(local(t, j, b)) + ', après ' + hhmm(local(limite, j, b)) };
        var en = entree(a, b, j, t);
        if (en.refus) return en;
        if (en.formalite) formalites.push(en.formalite);
        return { de: a.k, vers: b.k, depart: appareillage, arrivee: t, limite: limite, coucher: coucher, etape: et, ponts: passages, marees: marees,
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
      /* Escale déjà faite, ou une autre de la même baie (à moins de REGLES.memeBaie milles d'une escale faite : Admiralty Bay à
         Bequia, le lagon de Simpson Bay, English Harbour et Falmouth, Rodney Bay et sa marina) : y revenir n'est pas changer d'escale.
         Pas le premier jour : la courte étape de prise en main peut finir à la marina voisine du mouillage de départ ; ni, pour le
         port de départ et de retour, la dernière nuit (Rodney Bay avant de rendre le bateau à la marina, pas Choc Bay). */
      function dejaVu(e, b, derniere) {
        if (e.vus[b.k]) return true;
        for (var k in e.vus) {
          if (derniere && (k === depart.k || k === retour.k)) continue;   // la dernière nuit au mouillage voisin de la base : la règle
          if (milles([parCle[k].lo, parCle[k].la], [b.lo, b.la]) < REGLES.memeBaie) return true;
        }
        return false;
      }
      /* Points perdus aux heures de l'étape au près ou en louvoyage (REGLES.contre). */
      function auPres(et) { var a = (et && et.allures) || {}; return REGLES.contre * ((a.louvoyage || 0) + (a.pres || 0)); }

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
      /* Croisière de référence (D147) : parmi les programmes publics du secteur (`D.refs`), ceux qui partent du même port (ou de sa
         baie), y reviennent, durent autant à une nuit près, avec ou sans skipper professionnel comme la demande, et passent par
         chaque destination souhaitée. On suit le plus représentatif : la même durée d'abord, puis celui dont les nuits se
         retrouvent le plus, au même rang, chez les autres de sa durée, puis le plus d'escales connues. Un programme à part ne fait
         pas référence, même s'il nomme toutes ses escales : au Marin, un seul des sept programmes de sept nuits dort à quai le
         premier soir ; suivi, il ne laissait que 3 nuits communes sur 7. Ses nuits sont alignées sur les nôtres (une de plus : on
         saute la sienne du milieu ; une de moins : on double celle du milieu). */
      var ref = null, candidats = [];
      (D.refs || []).forEach(function (r) {
        var de = parCle[r.de], re = parCle[r.re || r.de];
        if (!de || !re || Math.abs(r.n - nuits) > 1 || !!r.sk !== skipper) return;
        if (de !== depart && milles([de.lo, de.la], [depart.lo, depart.la]) > REGLES.memeBaie) return;
        if (re !== retour && milles([re.lo, re.la], [retour.lo, retour.la]) > REGLES.memeBaie) return;
        var escs = r.e.map(function (k) { return k && parCle[k] || null; });
        if (voeux.some(function (w) { return !escs.some(function (l) { return l && w.cibles.indexOf(l) >= 0; }); })) return;
        candidats.push({ r: r, connues: escs.filter(Boolean).length });
      });
      candidats.forEach(function (c) {
        var communes = 0;
        candidats.forEach(function (o) {
          if (o !== c && o.r.n === c.r.n) c.r.e.forEach(function (k, j) { if (k && k === o.r.e[j]) communes++; });
        });
        var score = (c.r.n === nuits ? 1e6 : 0) + 100 * communes + c.connues;   // trois critères dans l'ordre : aucun ne déborde sur le précédent
        if (!ref || score > ref.score) ref = { id: c.r.id, n: c.r.n, e: c.r.e.map(voisineOuElle), score: score };
      });
      /* Une escale de référence où ce bateau ne dort pas (mouillage de jour, tirant d'eau) : l'escale voisine de la même baie où
         l'on dort (Soufrière Bay → Malgretoute), sinon elle-même (l'écart dira pourquoi). */
      function voisineOuElle(k) {
        var l = k && k !== 'MER' ? parCle[k] : null;
        if (!l || dormable[l.i]) return k;
        var mieux = null, dm = REGLES.memeBaie * 1.5;
        region.forEach(function (q) { var d = distance(l, q); if (dormable[q.i] && d < dm) { dm = d; mieux = q; } });
        return mieux ? mieux.k : k;
      }
      function refEsc(j) {
        if (!ref || j < 0 || j >= nuits) return null;
        var x = ref.n === nuits ? j : ref.n > nuits ? (j < nuits / 2 ? j : j + 1) : (j < nuits / 2 ? j : j - 1);
        return ref.e[x] || null;
      }
      /* L'escale `l` est-elle celle de la référence pour la nuit j (`x` : sa clé, 'MER' ou null) ? La même, ou une escale de la
         même baie (Point Bay et Port Elizabeth, Malgretoute et Soufrière). */
      function memeEscale(l, x) {
        if (!x || x === 'MER' || !l) return false;
        var r = parCle[x];
        return !!r && (r === l || distance(r, l) < REGLES.memeBaie);
      }
      function refPoints(l, j) {
        if (!ref) return 0;
        if (memeEscale(l, refEsc(j))) return REGLES.reference.jour;
        return memeEscale(l, refEsc(j - 1)) || memeEscale(l, refEsc(j + 1)) ? REGLES.reference.voisin : 0;
      }
      /* Escales où dormir à une journée de l : calculé à la demande, gardé. */
      function proches(l) {
        return proches_[l.i] || (proches_[l.i] = region.filter(function (q) { return q !== l && dormable[q.i] && saut(l, q, jourUtile(q)); }));
      }

      /* Traversée de plusieurs jours (navigation de nuit permise) : atterrissage à b d'un bateau parti de a à l'instant `dep`,
         {etape, arrivee, j}. De jour : on ralentit pour attendre l'aube plutôt que d'arriver de nuit. */
      function atterrir(a, b, dep) {
        var et = etape(a, b, bateau, mois, demande.reglages);
        if (!et) return null;
        var arr = dep + et.heures * H, jA = Math.floor(local(arr, 0, b) / 1440), sol = soleilDe(b, jA);
        // Un port ou une approche notée facile : dès le jour levé ; sinon le soleil haut, pour lire les fonds (Gran Roque : 3 sur 10).
        var tot = (b.t === 'm' && !((b.cr || {}).approche >= 7) ? REGLES.large.soleilHaut : 30) * MIN;
        if (arr < sol.lever + tot) arr = sol.lever + tot;
        else if (arr > sol.coucher - margeNuit(b) * MIN) { jA++; arr = soleilDe(b, jA).lever + tot; }
        return { etape: et, arrivee: arr, j: jA };
      }
      /* Pays que les conseils aux voyageurs déconseillent (`sec` des formalités) et dont une escale est à moins de
         REGLES.large.longe milles de la route de a à b : on ne s'y arrête pas, mais on passe au large. `sauf` : pays déjà dits. */
      var surveilles = lieux.filter(function (l) { return (D.formalites[l.p] || {}).sec; });
      function longes(et, a, b, sauf) {
        var pts = et ? [[a.lo, a.la]].concat(et.trace || [], [[b.lo, b.la]]) : [], vus = {};
        surveilles.forEach(function (l) {
          if (vus[l.p] || sauf.indexOf(l.p) >= 0) return;
          for (var k = Math.cos(l.la * Math.PI / 180) * 60, i = 1; i < pts.length; i++) {   // distance de l'escale au segment, en milles
            var ax = (pts[i - 1][0] - l.lo) * k, ay = (pts[i - 1][1] - l.la) * 60, dx = (pts[i][0] - l.lo) * k - ax, dy = (pts[i][1] - l.la) * 60 - ay;
            var u = dx || dy ? Math.max(0, Math.min(1, -(ax * dx + ay * dy) / (dx * dx + dy * dy))) : 0;
            if (Math.hypot(ax + dx * u, ay + dy * u) < REGLES.large.longe) { vus[l.p] = 1; return; }
          }
        });
        return Object.keys(vus);
      }
      /* Nuits de mer d'une telle traversée, appareillage le matin ; null hors de portée (REGLES.large) ou derrière un pont. */
      var mers_ = {};
      function nuitsDeMer(a, b) {
        var cle = a.i * 8192 + b.i;
        if (cle in mers_) return mers_[cle];
        var res = null, pa = ponts(a), pb = ponts(b);
        if (hauturier && a !== b && pa && !pa.length && pb && !pb.length) {
          var d = arbre(b.nd).dist[a.nd] + (a.ec || 0) + (b.ec || 0);
          if (d > cap_.nm && d <= REGLES.large.nm) {   // au-delà d'une étape de jour : Gran Roque - Bonaire, 102 milles, se fait en une nuit
            var t = atterrir(a, b, instant(1, REGLES.large.depart, a));
            if (t) res = t.j - 1;
          }
        }
        return (mers_[cle] = res);
      }
      /* Ports d'arrivée d'une traversée vers un groupe d'escales : les plus proches du départ où dormir, par où entrer dans le pays. */
      function portesDe(cibles) {
        return cibles.portes_ || (cibles.portes_ = cibles.filter(function (c) { return dormable[c.i] && (territoire(c.p) === territoire(depart.p) || entrable(c)); })
          .sort(function (x, y) { return duDepart[x.nd] - duDepart[y.nd]; }).slice(0, REGLES.large.arrivees));
      }
      var portesRetour = entrable(retour) ? [retour]
        : region.filter(function (l) { return l !== retour && dormable[l.i] && entrable(l) && territoire(l.p) === territoire(retour.p); })
          .sort(function (x, y) { return versRetour[x.nd] - versRetour[y.nd]; }).slice(0, 2);
      /* Retour direct depuis une escale d'une destination souhaitée : {k : nuits de mer, vers : port d'arrivée} ; null sinon. */
      function retourParMer(l) {
        if (!hauturier || !masque[l.i] || !(versRetour[l.nd] > REGLES.nuitEnMer.nm[1])) return null;
        var mieux = null;
        (territoire(l.p) === territoire(retour.p) ? [retour] : portesRetour).forEach(function (r) {
          var k = nuitsDeMer(l, r);
          if (k != null && (!mieux || k < mieux.k)) mieux = { k: k, vers: r };
        });
        return mieux;
      }

      /* Escales où dormir au bout d'une nuit en mer depuis l : au-delà d'une journée, dans les milles de REGLES.nuitEnMer. */
      var horsJour_ = {};
      function horsJour(l) {
        if (horsJour_[l.i]) return horsJour_[l.i];
        var pres = proches(l), mer = REGLES.nuitEnMer.nm;
        return (horsJour_[l.i] = region.filter(function (q) {
          if (q === l || !dormable[q.i] || pres.indexOf(q) >= 0) return false;
          var d = distance(l, q);
          return d >= mer[0] && d <= mer[1];
        }));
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
              if (!ok) {   // ou rentrer d'une traite : k nuits de mer, la nuit au port d'arrivée, et la marge d'une traversée
                var rm = retourParMer(l), apres = rm ? d - rm.k - 1 - (rm.k >= 2 ? REGLES.large.marge : 0) : -1;
                ok = apres >= 0 && franchit(l, rm.vers, s) && joignable[apres][0][rm.vers.i] === 1;
              }
              if (!ok && auLarge) {   // ou gagner par mer une destination lointaine d'où l'on rentre (port de retour là-bas : aller simple)
                ok = voeux.some(function (w) {
                  return lointain(w) && portesDe(w.cibles).some(function (c) {
                    var k = c === l ? null : nuitsDeMer(l, c);
                    return k != null && d - k - 1 >= 0 && franchit(l, c, s) && joignable[d - k - 1][0][c.i] === 1;
                  });
                });
              }
              ici[s][l.i] = ok ? 1 : 0;
              if (ok && !avant[s][l.i]) change = true;
            }
          });
          joignable.push(ici);
          if (!change && d >= nuits && !auLarge) break;   // une traversée de retour demande plusieurs jours d'un coup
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
        if (auLarge) {   // ou par une traversée de plusieurs jours, du départ ou d'une escale gagnée de jour où faire la sortie
          portesDe(cibles).forEach(function (c) {
            var versC = arbre(c.nd).dist, retourC = null;
            for (var k = 0; k < joignable.length && retourC == null; k++) if (joignable[k][0][c.i]) retourC = k;
            if (retourC == null) return;
            var departs = region.filter(function (l) {
              return l !== depart && aller[l.i] > 0 && dormable[l.i] && (territoire(l.p) === territoire(c.p) || !!D.clearance[l.k]);
            }).sort(function (x, y) { return versC[x.nd] - versC[y.nd]; }).slice(0, 6);
            [depart].concat(departs).forEach(function (l) {
              var km = nuitsDeMer(l, c);
              if (km == null || !franchit(l, c, 1)) return;
              var total = aller[l.i] + km + 1 + retourC, rm = retourParMer(c);
              if (mieux == null || total < mieux) {
                mieux = total;
                cibles.mer_ = { total: total + (soir && !skipper ? 1 : 0), aller: km, retour: rm ? rm.k : null, de: l.k, vers: c.k, nm: Math.round(arbre(c.nd).dist[l.nd] + (l.ec || 0) + (c.ec || 0)) };
              }
            });
          });
        }
        return mieux == null ? null : mieux + (soir && !skipper ? 1 : 0);   // la nuit de l'embarquement se passe au port, sauf skipper pro
      }
      if (o.besoin) {   // les nuits qu'il faut pour la première destination, avec ces réglages (voir piste)
        var nb = voeux.length ? nuitsPour(voeux[0].cibles) : null, dm = voeux.length ? voeux[0].cibles.mer_ : null;
        if (dm && dm.total === nb) dm.longes = longes(etape(parCle[dm.de], parCle[dm.vers], bateau, mois, demande.reglages), parCle[dm.de], parCle[dm.vers], [parCle[dm.vers].p]);
        return { nuits: nb, mer: dm && dm.total === nb ? dm : null };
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

      /* L'événement le mieux noté à l'escale `b` la nuit `nuit`, hors ceux déjà comptés (`deja` : « |3|17| ») ; null sinon. */
      function fete(b, nuit, deja) {
        if (suppose || !b.ev) return null;
        var t = new Date(base + nuit * JOUR), iso = t.toISOString().slice(0, 10), m = t.getUTCMonth() + 1, js = (t.getUTCDay() + 6) % 7, mieux = null;
        b.ev.forEach(function (x) {
          var ev = D.ev[x], pts = 0;
          if (deja.indexOf('|' + x + '|') >= 0) return;
          if (ev.p && ev.p[0] <= iso && iso <= ev.p[1] && (Date.parse(ev.p[1]) - Date.parse(ev.p[0])) / JOUR < REGLES.evenement.jours) pts = REGLES.evenement.date;
          else if (ev.j && ev.m.indexOf(m) >= 0 && ev.j.indexOf(js) >= 0) pts = REGLES.evenement.hebdo;
          if (pts > (mieux ? mieux.pts : 0)) mieux = { x: x, pts: pts };
        });
        return mieux;
      }
      function suivant(e, b, j, journee, gain) {
        var n = { lieu: b, arrivee: journee.arrivee != null ? journee.arrivee : e.arrivee, jArrivee: journee.jArrivee != null ? journee.jArrivee : e.jArrivee,
                  libre: journee.libre || 0, finEntree: journee.finEntree || (b === e.lieu ? e.finEntree : 0), entree: journee.changeTerritoire ? journee.arrivee : e.entree, grandes: e.grandes, repos: e.repos,
                  sansAvit: commerces(b) ? 0 : e.sansAvit + (journee.nuits || 1), sansEau: pointEau(b) ? 0 : e.sansEau + (journee.nuits || 1), vus: Object.assign({}, e.vus), jours: e.jours.concat(journee.fiches),
                  score: e.score + gain, mer: e.mer, merSoir: e.merSoir, debarque: e.debarque, faits: e.faits | masque[b.i], finis: e.finis | (e.faits & ~masque[b.i]), coins: e.coins,
                  sortie: journee.sortie || (e.sortie && e.sortie.terr === territoire(b.p) ? e.sortie : null) };
        if (masque[b.i] && b !== e.lieu) n.coins = e.coins.concat([[b.lo, b.la]]);
        n.score += acquis(b, n.faits) - acquis(e.lieu, e.faits);
        n.vus[b.k] = 1;
        var tb = territoire(b.p), ta = territoire(e.lieu.p), nuitsJour = journee.nuits || 1;   // séjours par pays : un de plus à chaque frontière
        var deja = e.fetes || '|', ev = fete(b, j + nuitsJour - 1, deja);   // la nuit passée à l'escale : la dernière de la journée (après une nuit en mer)
        n.fetes = ev ? deja + ev.x + '|' : deja;
        if (ev) { n.score += ev.pts; var fd = journee.fiches[journee.fiches.length - 1]; if (fd) fd.fete = 1; }   // la journée vaut par son événement (ecarts : `evenement`)
        if (tb !== ta) {
          n.sejours = Object.assign({}, e.sejours); n.sejours[tb] = (n.sejours[tb] || 0) + 1;
          n.score -= REGLES.frontiere + (n.sejours[tb] > 2 ? REGLES.zigzag : 0) + (e.nuitsIci === 1 && e.terrAvant === tb ? REGLES.crochet : 0);
          n.terrAvant = ta; n.nuitsIci = 1;
        } else { n.sejours = e.sejours; n.terrAvant = e.terrAvant; n.nuitsIci = e.nuitsIci + nuitsJour; }
        n.rouleurs = e.rouleurs + (b !== e.lieu && rouleurPays(b) ? 1 : 0);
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
        // Aller simple vers un port à plus d'une journée : on fait déjà route, comme vers une destination souhaitée (Bas-du-Fort →
        // Saint-Martin, fondateur 27/11 : sans cela, le lendemain de l'embarquement se passait à quai, faute d'escale à 3 h).
        var faitRoute = enRoute || retour !== depart && duDepart[retour.nd] > cap_.nm;
        // Première étape : courte, pour prendre le bateau en main, sauf s'il faut déjà faire route vers une destination souhaitée.
        // Le lendemain d'un embarquement du soir, même en route : parti à 10 h après la mise en main, on ne traverse pas à la limite du jour.
        var maxH = (premier || prise) && !faitRoute ? (premier && heureDepart >= REGLES.tard ? REGLES.premiereTard : REGLES.premiere)
          : prise ? Math.min(cap_.h, REGLES.priseRoute) : cap_.h;
        // À une journée d'ici (voir proches), ou rester ; pour une nuit en mer, les escales au-delà d'une journée aussi.
        // À bord après 15 h sur un bateau loué : la nuit se passe au port (D049).
        // Avec un skipper professionnel, le soir même : la nuit au port, ou une nuit en mer vers une escale à portée (D147).
        var candidats = imposes[j] ? [parCle[imposes[j]]].filter(Boolean) : premier && soir ? (skipper && nuitPermise ? [a].concat(proches(a), horsJour(a)) : [a])
          : [a].concat(proches(a), nuitPermise && !premier && (e.mer || 0) < maxMer ? horsJour(a) : []);
        // Faut-il quitter ce pays un jour ? Alors la sortie peut se faire ici, avant une dernière escale sans bureau.
        var aQuitter = territoire(a.p) !== territoire(retour.p) || enRoute;
        candidats.forEach(function (b) {
          // `ici` : l'escale est dans une destination souhaitée dont le séjour n'est pas fini (on n'y gagne rien à revenir).
          // (une escale connue par son seul nom ne vaut pas un séjour : on ne s'y arrête pas pour « faire » la destination)
          var joursPleins = nuits - j - 1, fiche, gain, n = note(b), ici = (masque[b.i] & ~e.finis) !== 0 && !sansAvis(b);
          if (b === a) {                       // jour sans navigation (ou nuit au port de départ)
            if (!faisable(b, joursPleins, 0) || rouleurPays(b)) return;
            // Un jour de repos se mérite : pas avant le troisième jour, sur une bonne escale ou après une grande étape, pas
            // deux fois de suite, et sur place quand une destination est souhaitée (pas en chemin).
            var merite = j >= REGLES.repos.jour && !e.auRepos && (e.dernierGrand || n >= REGLES.repos.note) && (!enVoeu || ici);
            // Au bout d'une traversée de plusieurs jours, on reste : la destination lointaine n'a pas d'autre escale connue à côté
            // (Gran Roque à Los Roques). On ne fait pas quatre jours de mer pour deux nuits sur place.
            var captif = ici && !premier && voeux.some(function (w, x) { return (masque[b.i] >> x & 1) && lointain(w); })
              && !proches(b).some(function (q) { return (masque[q.i] & masque[b.i]) && !dejaVu(e, q) && !sansAvis(q); });   // la marina de la même baie n'est pas « à voir »
            if (captif) merite = true;
            // Le repos tombe à intervalles réguliers : dû quand la croisière a dépassé la part de jours qui lui revient.
            // En aller simple, pas de repos dû avant la première grande étape : on ne s'arrête pas à 15 milles du départ.
            var du = merite && e.repos < reposCible && (j + 1) >= (e.repos + 1) * nuits / (reposCible + 1) && (depart === retour || e.grandes.length > 0);
            gain = (n - REGLES.classique * (b.cl || 0)) * 0.9 + (premier ? -2 : du ? REGLES.repos.du : merite && (captif || e.repos < reposCible) ? 1.5 : -4)
              + (merite && (e.dernierGrand || n >= 8) ? 0.5 : 0) + (ici ? REGLES.sejour : 0) + (merite ? REGLES.classiqueRepos * (b.cl2 || 0) : 0) + refPoints(a, j);
            fiche = { j: j, type: premier ? 'attente' : 'repos', de: a.k, vers: a.k, nuit: a.k, note: n, sejour: ici };
            if (premier && soir) fiche.embarquement = true;   // nuit à bord après un embarquement en fin de journée
            var r = suivant(e, b, j, { fiches: [fiche], libre: 0 }, gain);
            r.libre = 0; r.repos = e.repos + (premier ? 0 : 1); r.dernierGrand = false; r.auRepos = true;
            sorties.push(r);
            return;
          }
          var nm = t.dist[b.nd] + (a.ec || 0) + (b.ec || 0);
          if (!isFinite(nm) || (nm < REGLES.saut && !premier && !imposes[j])) return;
          if (imposes[j] ? refusNuit(b) : !dormable[b.i] || (rouleurPays(b) && e.rouleurs)) return;
          // En chemin : l'étape rapproche d'une destination qui reste à voir, ou du retour une fois les séjours finis. Alors ni
          // minimum ni maximum de milles : on fait route. Sur place : de proche en proche. Sinon, le rythme choisi.
          var surPlace = ici && (masque[a.i] & ~e.finis) !== 0;
          var transit = !surPlace && (enRoute ? voeux.some(function (w, x) { return !(e.faits >> x & 1) && w.dist[b.nd] < w.dist[a.nd] - 1; })
            : enVoeu && versRetour[b.nd] < versRetour[a.nd] - 1);
          if (nm <= cap_.nm || imposes[j]) {   // navigation de jour
            var grande = nm > REGLES.grande;
            // Une grande étape de trop pour le rythme (deux de suite, ou plus que sa part sur sept jours) : possible, mais coûteuse.
            var deTrop = grande && !souple && !transit && !imposes[j] && (e.dernierGrand || grandesRecentes(e, j) >= rythme.grandes);
            var revu = premier ? e.vus[b.k] : dejaVu(e, b, j === nuits - 1);   // un retour dans la baie : ni ses points de classique, ni rien à découvrir
            gain = n - (revu ? REGLES.deja + REGLES.classique * (b.cl || 0) : 0) - (evites[b.k] ? REGLES.evite : 0) - (a.t === 'p' && b.t === 'p' ? 1 : 0) + versLeLarge(a, b, j, e.faits)
              + (ici ? REGLES.sejour + (nouveau(e, b) ? REGLES.ile + REGLES.classiqueVoeu * (b.cl || 0) : 0) : 0) - (deTrop ? REGLES.grandeDeTrop : 0) + refPoints(b, j);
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
                sortie: ant ? { t: ant.fait, terr: territoire(a.p), lieu: a.k, bureau: ant.formalite.bureau } : null }, gain - (ant ? 0.05 : 0) - auPres(jr.etape)
                - (jr.etape.heures > REGLES.traversee ? REGLES.longue : 0));   // à égalité, sans formalité d'avance
              if (!faisable(b, joursPleins, sortieTient(s, j))) return;
              s.dernierGrand = grande;
              if (grande) s.grandes = e.grandes.concat(j);
              sorties.push(s);
            });
          }
          var mer = REGLES.nuitEnMer;
          // Nuit en mer : pas contre une nuit imposée, et vers un mouillage d'approche facile (§5.3) ou un port.
          // Le soir de l'embarquement, un skipper professionnel appareille dans l'heure et navigue de nuit (D147 : c'est ce que font les
          // croisières à la cabine du Marin) ; l'étape peut être plus courte, on attend le jour pour atterrir.
          var soirPro = premier && soir && skipper;
          if (nuitPermise && (!premier || soirPro) && nm >= (soirPro ? REGLES.reference.premierSoir : mer.nm[0]) && nm <= mer.nm[1] && j + 2 <= nuits && (e.mer || 0) < maxMer && faisable(b, joursPleins - 1, 0)
              && !imposes[j] && !(imposes[j + 1] && imposes[j + 1] !== b.k) && (b.t === 'p' || (b.cr || {}).approche >= 8)) {
            var et = etape(a, b, bateau, mois, demande.reglages), lever = soleilDe(b, j + 1).lever + 30 * MIN;
            // Départ entre 15 h et 17 h (dans l'heure ou les deux qui suivent l'embarquement, le premier soir), le plus tôt qui
            // arrive de jour ; arrivée avant midi.
            // Le premier soir, on part dans l'heure et l'on ralentit au besoin pour atterrir au jour (Le Marin 18 h → Bequia au lever).
            var dep = soirPro ? instant(j, heureDepart + 60, a) : Math.max(instant(j, mer.depart[0], a), lever - et.heures * H);
            if ((!soirPro && dep > instant(j, mer.depart[1], a)) || Math.max(dep + et.heures * H, lever) > instant(j + 1, mer.arriveeMax, b)) return;
            if (dep < (e.libre || 0)) return;   // l'entrée remise à ce matin n'est pas finie
            var faux = { arrivee: e.arrivee, jArrivee: e.jArrivee, entree: e.entree, libre: 0, sortie: e.sortie, finEntree: e.finEntree };
            var so = sortie(faux, a, b, j + 1, dep);   // le bateau est là depuis la veille ou le matin : toute la journée pour la sortie
            if (so.refus || (so.formalite && so.formalite.quand === 'matin') || ponts(a).length || ponts(b).length) return;
            // La sortie se fait le jour du départ, avant d'appareiller (la « veille » de l'arrivée) : finie avant le départ de 15 h-17 h.
            if (so.formalite && so.formalite.debut != null && so.formalite.debut + so.formalite.duree * MIN > dep) return;
            if (so.formalite && so.formalite.quand === 'veille') so.formalite.quand = 'avant';
            var arr = Math.max(dep + et.heures * H, lever), auPort = formalitePort(b, arr), en = entree(a, b, j + 1, arr + (auPort ? auPort.duree * MIN : 0));
            if (en.refus) return;
            var fo = [so.formalite, auPort, en.formalite].filter(Boolean);
            var f1 = { j: j, type: 'nuit_en_mer', de: a.k, vers: b.k, depart: dep, arrivee: arr, etape: et, formalites: fo, ponts: [],
                       departLocal: hhmm(local(dep, j, a)), arriveeLocal: hhmm(local(arr, j + 1, b)) };
            var f2 = { j: j + 1, type: 'repos', de: b.k, vers: b.k, nuit: b.k, note: n, apresNuitEnMer: true, sejour: ici };
            gain = 5 + n + (demande.nuit === 'voulue' && !e.mer ? 6 : 0) - (dejaVu(e, b) ? REGLES.deja + REGLES.classique * (b.cl || 0) : 0) - (evites[b.k] ? REGLES.evite : 0) + versLeLarge(a, b, j, e.faits)
              + (ici ? REGLES.sejour + (nouveau(e, b) ? REGLES.ile + REGLES.classiqueVoeu * (b.cl || 0) : 0) : 0)
              + (refEsc(j) === 'MER' ? REGLES.reference.jour : 0) + refPoints(b, j + 1);
            var sm = suivant(e, b, j, { fiches: [f1, f2], arrivee: arr, jArrivee: j + 1, libre: en.libre, finEntree: en.formalite ? en.formalite.debut + en.formalite.duree * MIN : 0, changeTerritoire: !!en.formalite, nuits: 2 }, gain - auPres(et));
            sm.mer = (e.mer || 0) + 1; sm.apres = j + 2; sm.dernierGrand = false; sm.repos = e.repos + 1;
            if (soirPro) sm.merSoir = 1;   // la nuit du soir de l'embarquement ne compte pas comme une « branche en mer » dans le faisceau
            sorties.push(sm);
          }
        });
        // Traversée de plusieurs jours : vers une destination lointaine pas encore vue, ou retour direct une fois tout vu.
        if (auLarge && !premier && (e.mer || 0) < maxMer && !imposes[j]) {
          var arrivees = [];
          voeux.forEach(function (w, x) { if (!(e.faits >> x & 1) && lointain(w)) arrivees = arrivees.concat(portesDe(w.cibles)); });
          // Le retour par mer s'ouvre dès qu'une destination est vue : deux destinations lointaines que rien ne relie
          // (Gran Roque et Bonaire, à 102 milles) ne retiennent pas le bateau à la première.
          var rm = e.faits ? retourParMer(a) : null;
          arrivees.forEach(function (b) { var s = traverser(e, a, b, j, evites, prise); if (s) sorties.push(s); });
          if (rm && arrivees.indexOf(rm.vers) < 0) { var sr = traverser(e, a, rm.vers, j, evites, prise, true); if (sr) sorties.push(sr); }
        }
        return sorties;
      }

      /* Traversée de plusieurs jours de a vers b, partie le jour j : l'état au lendemain de l'arrivée, ou null. Sortie du pays avant
         d'appareiller, nuits en mer, atterrissage de jour, entrée à l'arrivée ; la nuit de l'arrivée se passe à b. */
      function traverser(e, a, b, j, evites, prise, retourMer) {
        if (b === a || !dormable[b.i] || nuitsDeMer(a, b) == null) return null;
        var dep = instant(j, prise ? Math.max(REGLES.large.depart, REGLES.priseEnMain) : REGLES.large.depart, a);
        var so = sortie(e, a, b, j, dep);
        if (so.refus) return null;
        dep = Math.max(dep, e.libre || 0, so.depMin || 0);
        var t = atterrir(a, b, dep), x;
        if (t && t.j === j + 1) {   // une seule nuit en mer : partir plus tard et arriver avec le jour, plutôt qu'attendre l'aube au large
          var tard = Math.min(instant(j, REGLES.nuitEnMer.depart[1], a), t.arrivee - t.etape.heures * H);
          if (tard > dep) { dep = tard; t = atterrir(a, b, dep); }
        }
        if (!t || t.j <= j) return null;
        var longue = t.j - j >= 2;
        // Au retour d'une traversée de plusieurs jours, un jour de marge avant la restitution (fenêtre météo) ; entre deux
        // traversées, des nuits sur place : on ne fait pas quatre jours de mer pour repartir le lendemain.
        if (t.j > nuits - 1 - (retourMer && longue ? REGLES.large.marge : 0) || !faisable(b, nuits - t.j - 1, 0)) return null;
        if (longue && e.debarque != null && j - e.debarque < REGLES.large.sejour) return null;
        for (x = j + 1; x <= t.j; x++) if (imposes[x] && !(x === t.j && imposes[x] === b.k)) return null;
        var auPort = formalitePort(b, t.arrivee), en = entree(a, b, t.j, t.arrivee + (auPort ? auPort.duree * MIN : 0));
        if (en.refus) return null;
        var n = note(b), ici = (masque[b.i] & ~e.finis) !== 0 && !sansAvis(b), k = t.j - j;
        var fiches = [{ j: j, type: 'nuit_en_mer', de: a.k, vers: b.k, depart: dep, arrivee: t.arrivee, etape: t.etape, formalites: [so.formalite, auPort, en.formalite].filter(Boolean),
                        ponts: [], departLocal: hhmm(local(dep, j, a)), arriveeLocal: hhmm(local(t.arrivee, t.j, b)), nuitsEnMer: k, jArrivee: t.j }];
        for (x = j + 1; x < t.j; x++) fiches.push({ j: x, type: 'en_mer', de: a.k, vers: b.k, jourDeMer: x - j + 1, nuitsEnMer: k });
        fiches.push({ j: t.j, type: 'repos', de: b.k, vers: b.k, nuit: b.k, note: n, apresNuitEnMer: true, sejour: ici });
        var gain = 5 + n - (dejaVu(e, b) ? REGLES.deja + REGLES.classique * (b.cl || 0) : 0) - (evites[b.k] ? REGLES.evite : 0) + versLeLarge(a, b, j, e.faits)
          + (ici ? REGLES.sejour + (nouveau(e, b) ? REGLES.ile + REGLES.classiqueVoeu * (b.cl || 0) : 0) : 0) + refPoints(b, t.j);
        var sm = suivant(e, b, j, { fiches: fiches, arrivee: t.arrivee, jArrivee: t.j, libre: en.libre, finEntree: en.formalite ? en.formalite.debut + en.formalite.duree * MIN : 0, changeTerritoire: !!en.formalite, nuits: k + 1 }, gain);
        sm.mer = (e.mer || 0) + 1; sm.apres = t.j + 1; sm.dernierGrand = false; sm.repos = e.repos + 1;
        if (longue) sm.debarque = t.j;
        return sm;
      }

      /* Range l'état `n` dans la table d'un jour : le mieux noté de sa clé (escale, destinations faites, sortie en poche). Avec
         `deux`, un second aussi, quand aucun des deux n'a autant de points en ayant fait moins d'escales. */
      function inclus(a, b) { for (var x in a) if (!b[x]) return false; return true; }
      function ranger(table, cle, n, deux) {
        var liste = [table[cle], table[cle + '+']].filter(Boolean);
        if (liste.some(function (s) { return s.score >= n.score && (!deux || inclus(s.vus, n.vus)); })) return;
        liste = liste.filter(function (s) { return !deux || n.score < s.score || !inclus(n.vus, s.vus); }).concat([n])
          .sort(function (x, y) { return y.score - x.score; });
        table[cle] = liste[0]; liste[0].second = false;
        if (deux && liste[1]) { table[cle + '+'] = liste[1]; liste[1].second = true; } else delete table[cle + '+'];
      }

      function chercher(souple, evites, largeur, deux) {
        var etats = [], finis = [], j;
        for (j = 0; j <= nuits; j++) etats.push({});
        etats[0].d = { lieu: depart, arrivee: null, jArrivee: -1, libre: 0, entree: null, grandes: [], repos: 0, sansAvit: 0, sansEau: 0, vus: {}, jours: [],
                       score: 0, fetes: '|', faits: 0, finis: 0, coins: [], sortie: null, sejours: {}, terrAvant: null, nuitsIci: 1, rouleurs: 0 };
        etats[0].d.vus[depart.k] = 1;
        etats[0].d.sejours[territoire(depart.p)] = 1;
        var w = (o.faisceau || (deux ? REGLES.seconde.faisceau : REGLES.faisceau * (enVoeu ? REGLES.faisceauVoeu : 1))) * (largeur || 1);
        for (j = 0; j < nuits; j++) {
          var tous = Object.keys(etats[j]).map(function (k) { return etats[j][k]; })
            .sort(function (x, y) { return y.score - x.score || (x.lieu.k < y.lieu.k ? -1 : 1); });
          // Les premiers de chaque clé, puis la moitié autant de seconds (voir ranger) et d'états après une nuit en mer. Dans la
          // seconde recherche, quelques états de plus par pays : une branche partie à l'étranger paie tôt ses clearances et ses ports
          // d'entrée, et la coupe l'écartait avant qu'elle ne rapporte (Le Marin, 12 nuits, restait en Martinique).
          // En mer : une nuit en mer en cours de croisière ; celle du soir de l'embarquement (skipper pro, D147) est une branche comme les autres.
          var enMer_ = function (e) { return (e.mer || 0) > (e.merSoir || 0); };
          var premiers = tous.filter(function (e) { return !enMer_(e) && !e.second; }), garde = premiers.slice(0, w), parPays = {};
          if (deux) {
            garde.forEach(function (e) { var t = territoire(e.lieu.p); parPays[t] = (parPays[t] || 0) + 1; });
            premiers.slice(w).forEach(function (e) { var t = territoire(e.lieu.p); if ((parPays[t] || 0) < REGLES.seconde.parPays) { parPays[t] = (parPays[t] || 0) + 1; garde.push(e); } });
          }
          garde = garde.concat(tous.filter(function (e) { return !enMer_(e) && e.second; }).slice(0, w / 2), tous.filter(enMer_).slice(0, w / 2));
          // La branche qui dort là où dort la croisière de référence (D147) reste dans le faisceau : elle paie tôt (nuit en mer,
          // clearance) ce qu'elle rapporte ensuite.
          if (ref) tous.forEach(function (e) { if (garde.indexOf(e) < 0 && memeEscale(e.lieu, refEsc(j - 1))) garde.push(e); });
          // Quelques places par ensemble de destinations déjà vues : qui a passé quatre nuits en mer pour Los Roques a moins de
          // points que ceux restés sur place, et c'est lui que l'on cherche.
          if (enVoeu) {
            var parFaits = {};
            garde.forEach(function (e) { parFaits[e.faits] = (parFaits[e.faits] || 0) + 1; });
            tous.forEach(function (e) {
              if ((parFaits[e.faits] || 0) >= REGLES.faisceauFaits || garde.indexOf(e) >= 0) return;
              parFaits[e.faits] = (parFaits[e.faits] || 0) + 1; garde.push(e);
            });
          }
          garde.forEach(function (e) {
            transitions(e, j, souple, evites || {}).forEach(function (n) {
              var jour = n.apres || j + 1, cle = n.lieu.k + '|' + n.faits + '|' + n.finis + (n.mer ? '|m' + n.mer : '') + (sortieTient(n, jour - 1) ? '|s' : '');
              delete n.apres;
              ranger(etats[jour], cle, n, deux);
            });
          });
        }
        Object.keys(etats[nuits]).forEach(function (k) {   // dernière matinée : retour avant l'heure dite
          var e = etats[nuits][k], fin;
          if (e.lieu === retour) {
            if (e.libre && e.libre > instant(nuits, heureRetour - REGLES.margeRetour, retour)) return;   // l'entrée remise à ce matin finit trop tard
            fin = { j: nuits, type: 'arrivee', de: retour.k, vers: retour.k };
          }
          else {
            // Le bureau d'entrée est celui du port de retour (dernière nuit au mouillage voisin) : on rentre d'abord, la formalité se fait à quai.
            var auPort = e.libre && D.clearance[e.lieu.k] && D.clearance[retour.k] && D.clearance[e.lieu.k].nom === D.clearance[retour.k].nom;
            if (auPort && e.libre > instant(nuits, heureRetour, retour)) return;   // la formalité finirait après l'heure de restitution
            fin = naviguer(auPort ? Object.assign({}, e, { libre: 0 }) : e, e.lieu, retour, nuits, REGLES.departTot, instant(nuits, heureRetour - REGLES.margeRetour, retour), true);
            if (fin.refus || fin.etape.heures > dernierMax) return;
            if (fin.formalites.some(function (fo) { return fo.type === 'entree' && fo.quand === 'lendemain'; })) return;   // bureau fermé à l'arrivée du dernier jour
            fin.j = nuits; fin.type = 'retour';
          }
          // Le retour du dernier matin passe aussi une frontière, et compte comme un séjour dans le pays d'arrivée (voir zigzag).
          var tr = territoire(retour.p), passe = tr !== territoire(e.lieu.p);
          var cout = (passe ? REGLES.frontiere + REGLES.frontiereRetour + ((e.sejours[tr] || 0) >= 2 ? REGLES.zigzag : 0) + (e.nuitsIci === 1 && e.terrAvant === tr ? REGLES.crochet : 0) : 0)
            + auPres(fin.etape);
          // Une famille : le dernier soir au mouillage voisin de la base, pas à la base ni dans sa baie (REGLES.dernierSoir).
          if (famille && milles([e.lieu.lo, e.lieu.la], [retour.lo, retour.la]) < REGLES.memeBaie) cout += REGLES.dernierSoir;
          finis.push({ jours: e.jours.concat([fin]), score: e.score - cout, etat: e });
        });
        // D'abord les programmes qui atteignent le plus de destinations souhaitées, puis les points : une traversée de plusieurs jours
        // ne rapporte rien en mer, et un programme resté sur place aurait plus de points que celui qui va à Los Roques.
        var vues = function (f) { for (var x = 0, n = 0; x < voeux.length; x++) n += f >> x & 1; return n; };
        return { finis: finis.sort(function (x, y) { return vues(y.etat.faits) - vues(x.etat.faits) || y.score - x.score; }), etats: etats };
      }

      /* Nombre de destinations souhaitées atteintes par le meilleur programme d'une recherche. */
      function atteints(r) {
        if (!r.finis.length) return -1;
        for (var x = 0, n = 0; x < voeux.length; x++) n += r.finis[0].etat.faits >> x & 1;
        return n;
      }
      /* Le programme sans les destinations `manquees`, qui les signale : trop loin pour ces dates (`nuitsMin` dit combien de
         nuits il faudrait au moins, quand on le sait), ou à portée sur le papier mais que les horaires ne laissent pas atteindre. */
      /* Les nuits qu'il faut vraiment pour une destination manquée : la même croisière, allongée nuit par nuit à partir de
         `depuis` (le compte sur le papier ; sans lui, une nuit de plus que la demande), essayée pour de bon, quatre fois au plus
         (trois sans `depuis`). Au-delà, une borne basse (« au moins »), qui peut dépasser les 30 nuits d'un programme. `avec` :
         les destinations que le programme atteint déjà, gardées dans l'essai comme le bouton de la page les garde. `budget` :
         calculs permis, partagés entre les destinations manquées (le temps de la page) ; épuisé, il reste la borne basse. */
      function essayer(w, depuis, autre, avec, budget) {
        var de = depuis || nuits + 1;
        for (var k = de; k <= Math.min(30, de + 2 + (depuis ? 1 : 0)) && (!budget || budget.n-- > 0); k++) {
          var plus = Object.assign({}, autre || demande, { visiter: (avec || []).concat([w.cle]), imposes: {} });
          if (demande.debut) plus.fin = new Date(base + k * JOUR).toISOString().slice(0, 10); else plus.nuits = k;
          var q = programme(plus, { sansRepli: true, sansVariante: true });
          if (!q.erreur && q.souhaits.length && q.souhaits.every(function (s) { return s.atteint; })) return { nuits: k, verifie: true };
        }
        return { nuits: k, verifie: false };   // au-delà : une borne basse, pas une promesse
      }
      /* Ce qu'il faudrait pour atteindre une destination manquée : plus de nuits avec les mêmes réglages (`besoin`) ; sinon un
         équipage expert ; sinon la navigation de nuit, donc les traversées de plusieurs jours. {nuits, niveau, nuit, mer, verifie} :
         `verifie` quand un programme l'atteint pour de bon avec ces nuits, sinon c'est une borne basse. null : hors de portée. */
      function piste(w, besoin, avec) {
        if (besoin != null) return besoin;
        // Les étapes de jour d'un niveau au-dessus (un junior essaie d'abord confirmé), sans navigation de nuit ; puis la nuit.
        var essais = [];
        // (fondateur, 27/11/2026) : la navigation de nuit, une case du formulaire, avant le skipper professionnel.
        if (niveau === 'junior') essais.push({ niveau: 'confirme', nuit: 'non' });
        if (!nuitPermise) essais.push({ niveau: niveau === 'junior' ? 'confirme' : niveau, nuit: 'utile' });
        if (niveau !== 'expert') essais.push({ niveau: 'expert', skipper: true, nuit: 'non' });
        if (niveau !== 'expert' && !nuitPermise) essais.push({ niveau: 'expert', skipper: true, nuit: 'utile' });
        for (var x = 0; x < essais.length; x++) {
          var autre = Object.assign({}, demande, essais[x], { visiter: [w.cle], imposes: {} });
          var q = programme(autre, { besoin: true });
          if (q.erreur || q.nuits == null) continue;
          var essai = essayer(w, Math.max(q.nuits, nuits), autre, avec);   // essayée pour de bon
          return { nuits: essai.nuits, niveau: essais[x].niveau !== niveau ? essais[x].niveau : null, nuit: essais[x].nuit !== 'non', mer: q.mer, verifie: essai.verifie };
        }
        return null;
      }
      function sansElles(manquees, parHoraires) {
        var garde = voeux.filter(function (w) { return manquees.indexOf(w) < 0; }).map(function (w) { return w.cle; });
        var r = programme(Object.assign({}, demande, { visiter: garde }), Object.assign({}, o, { sansRepli: true }));
        if (r.erreur || o.suite != null) return r;
        // Les nuits qu'il faut, toujours essayées pour de bon : le compte sur le papier ignore les bureaux de clearance, le jour
        // et les traversées, et s'y trompe d'une à quatre nuits ; « Passer à N nuits » doit mener à la destination. Quatre calculs
        // au plus pour toutes les destinations seulement trop loin : chacun coûte de 0,1 à 0,5 s sur un ordinateur.
        var budget = { n: 4 };
        var besoins = manquees.map(function (w) {
          var n = nuitsPour(w.cibles);
          return n == null ? null : parHoraires ? essayer(w, null, null, garde) : essayer(w, Math.max(n, nuits + 1), null, garde, budget);
        });
        var pistes = manquees.map(function (w, x) { return piste(w, besoins[x], garde); });
        [r].concat(r.variantes || []).forEach(function (q) {
          // Le programme rendu peut y dormir quand même, en chemin : alors c'est atteint, avec ses nuits.
          var dits = manquees.map(function (w, x) {
            var dedans = q.jours.filter(function (f) { return f.nuit && w.cibles.indexOf(parCle[f.nuit]) >= 0; }).length;
            return dedans ? { cle: w.cle, atteint: true, nuits: dedans, nuitsMin: nuitsPour(w.cibles) }
              : { cle: w.cle, atteint: false, nuits: 0, nuitsMin: besoins[x] && besoins[x].nuits, piste: pistes[x], milles: Math.round(w.d0) };   // `milles` : du départ, par la mer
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
        var echec = { erreur: versRetour[depart.nd] === Infinity ? T('Aucune route entre le départ et le retour.')
          : !faisable(depart, nuits, 0) ? T('Le retour est hors de portée dans ces dates pour ce niveau : étapes trop longues ou formalités impossibles.')
          : T('Aucun programme ne tient dans ces dates avec ces réglages : allonger la croisière, changer le retour ou prendre un style plus soutenu.') };
        if (versRetour[depart.nd] < Infinity && !o.besoin && !o.sansRepli && o.suite == null) echec.piste = pisteRetour();
        return echec;
      }
      /* Sans programme, ce qui en donnerait un (fondateur, 27/11/2026 : Saint-Martin → Bas-du-Fort « pas possible » en dix nuits,
         huit avec une nuit en mer de Nevis à la Guadeloupe, douze de jour : quatre pays, entrée et sortie à chaque bureau) :
         la navigation de nuit avec les mêmes nuits, sinon deux ou quatre nuits de plus. Trois calculs au plus. */
      function pisteRetour() {
        var seul = { sansRepli: true, sansVariante: true };
        var avec = function (k) {
          var d = Object.assign({}, demande, { imposes: {} });
          if (demande.debut) d.fin = new Date(base + k * JOUR).toISOString().slice(0, 10); else d.nuits = k;
          return d;
        };
        if (!nuitPermise && niveau !== 'junior' && !programme(Object.assign(avec(nuits), { nuit: 'utile' }), seul).erreur) return { nuits: nuits, nuit: true };
        for (var k = nuits + 2; k <= Math.min(30, nuits + 4); k += 2) if (!programme(avec(k), seul).erreur) return { nuits: k };
        return null;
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
        var nm = 0, heures = 0, canaux = 0, longue = 0, mer = false, visites = {}, traversees = 0, aubes = 0, nuitsMer = 0;
        jours.forEach(function (f) { if (f.nuit) visites[f.nuit] = 1; });
        jours.forEach(function (f, x) {
          if (f.type === 'nuit_en_mer') { mer = true; nuitsMer += f.nuitsEnMer || 1; }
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
        // Pays fermé : nuit souvent rouleuse, au port d'entrée (« entree ») ou dans un autre mouillage du pays (« pays »).
        nuitees.forEach(function (f) { var l = parCle[f.nuit]; if (ouvreur(l)) f.rouleuse = entrable(l) ? 'entree' : 'pays'; });
        // Les nuits dans l'ordre, à l'escale ou en mer (null : ni commerce ni eau) : douze nuits séparent deux pleins quand on
        // va à Los Roques en quinze nuits, pas cinq.
        var suite = [];
        jours.forEach(function (f) {
          if (f.nuit) suite.push(f);
          else if (f.type === 'nuit_en_mer') for (var k = f.nuitsEnMer || 1; k > 0; k--) suite.push(null);
        });
        suite.forEach(function (f, x) {
          if (!f) { sansEau++; sansEauMax = Math.max(sansEauMax, sansEau); return; }
          var sans = 0, sec = 0, l = parCle[f.nuit];
          for (var y = x + 1; y < suite.length && !(suite[y] && commerces(parCle[suite[y].nuit])); y++) sans++;
          for (y = x + 1; y < suite.length && !(suite[y] && pointEau(parCle[suite[y].nuit])); y++) sec++;
          // `sans`, `sansEau` : nuits qui suivent sans commerce, sans point d'eau (ici, c'est le moment de faire le plein)
          f.avit = { ici: commerces(l), eau: pointEau(l), sans: sans, sansEau: sec };
          sansEau = f.avit.eau ? 0 : sansEau + 1;
          sansEauMax = Math.max(sansEauMax, sansEau);
          if (houleDeNord(l)) f.houle = true;
        });
        while (sansAuDepart < suite.length && !(suite[sansAuDepart] && suite[sansAuDepart].avit.ici)) sansAuDepart++;
        // Pays traversés, dans l'ordre, et toutes les formalités du voyage.
        var pays = [], formalites = [];
        jours.forEach(function (f, x) {
          // En traversée, l'entrée se fait le jour de l'atterrissage, pas celui du départ.
          (f.formalites || []).forEach(function (fo) {
            formalites.push(Object.assign({ jour: fo.type !== 'sortie' && f.type === 'nuit_en_mer' ? x + (f.nuitsEnMer || 1) : x }, fo));
          });
          if (!f.nuit) return;
          var p = parCle[f.nuit].p;
          if (pays.length && pays[pays.length - 1].p === p) pays[pays.length - 1].nuits++;
          else pays.push({ p: p, nuits: 1 });
        });
        var alertes = [];
        if (nuitees.some(function (f) { return cyclones(parCle[f.nuit], mois); })) alertes.push('saison_cyclonique');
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
        // Pays que les conseils aux voyageurs déconseillent (table des formalités, colonne securite) : le programme le dit en tête.
        var deconseilles = pays.map(function (q) { return q.p; }).filter(function (c, x, t) { return (D.formalites[c] || {}).sec && t.indexOf(c) === x; });
        var longesIci = [];
        jours.forEach(function (f) {
          if (f.etape) longes(f.etape, parCle[f.de], parCle[f.vers], deconseilles.concat(longesIci)).forEach(function (c) { longesIci.push(c); });
        });
        if (deconseilles.length || longesIci.length) alertes.push('zone_deconseillee');
        // Atteintes de justesse : moins d'une nuit sur quatre dans les destinations souhaitées, le reste en route.
        var surPlace = nuitees.filter(function (f) { return masque[parCle[f.nuit].i]; }).length;
        if (voeux.length && p.etat.faits && surPlace * 4 < nuits) alertes.push('souhait_effleure');
        return { jours: jours, nuits: nuits, total: { nm: Math.round(nm * 10) / 10, heures: heures, traversees: traversees, aubes: aubes, nuitsEnMer: nuitsMer },
                 score: Math.round(p.score * 10) / 10, souhaits: souhaits, datesSupposees: suppose, pays: pays, formalites: formalites,
                 avitaillement: { sansAuDepart: sansAuDepart, limite: limiteAvit, sansEau: sansEauMax, eauMax: REGLES.eau },
                 embarquement: { heure: hhmm(heureDepart), soir: soir, retour: hhmm(heureRetour) },
                 // Vent : la moyenne du mois (saison). La prévision la remplacera quand le départ sera à moins d'une semaine.
                 meteo: { source: 'saison', mois: mois, vent: vent(depart.la, depart.lo, mois) },
                 niveau: mer || longue > 30 || canaux >= 2 ? 3 : canaux === 1 || longue > 15 ? 2 : 1, rythme: nomRythme, alertes: alertes,
                 vitesses: v, escales: nuitees.map(function (f) { return f.nuit; }), deconseilles: deconseilles, longes: longesIci, skipper: skipper,
                 reference: ecarts(jours) };
      }
      /* La croisière de référence suivie et ses écarts (D147) : pour chaque nuit où le programme ne dort pas là où elle dort (ni la
         veille ni le lendemain), la raison : escale fermée à ce bateau ou cette nuit (`ferme`, le motif de refusNuit), pas de page
         sur le site (`inconnue`), houle de nord l'hiver (`houle`), un événement à l'escale choisie (`evenement`), nuit en mer que
         notre profil ne fait pas (`nuit`) ou que nous faisons pour arriver de jour là où elle arrive de nuit (`jour`), sinon une
         escale mieux notée (`choix`). */
      function ecarts(jours) {
        if (!ref) return null;
        var nuitJ = {}, feteJ = {};
        jours.forEach(function (f) {
          if (f.nuit) { nuitJ[f.j] = f.nuit; if (f.fete) feteJ[f.j] = 1; }
          else if (f.type === 'nuit_en_mer' || f.type === 'en_mer') nuitJ[f.j] = 'MER';
        });
        var liste = [], suivies = 0;
        for (var j = 0; j < nuits; j++) {
          var k = refEsc(j), notre = nuitJ[j] || null, ln = notre && notre !== 'MER' ? parCle[notre] : null;
          if (!k) continue;
          if ((k === 'MER' && notre === 'MER') || memeEscale(ln, k) || memeEscale(ln, refEsc(j - 1)) || memeEscale(ln, refEsc(j + 1))
              || memeEscale(parCle[nuitJ[j - 1]], k) || memeEscale(parCle[nuitJ[j + 1]], k)) { suivies++; continue; }
          var l = k === 'MER' ? null : parCle[k], code, detail = null;
          if (k === 'MER') code = 'nuit';
          else if (!l) code = 'inconnue';
          else if (refusNuit(l)) { code = 'ferme'; detail = refusNuit(l); }
          else if (notre === 'MER') code = 'jour';
          else if (tropLoin(j > 0 ? nuitJ[j - 1] : depart.k, l)) code = 'heures';
          else if (houleDeNord(l)) code = 'houle';
          else if (feteJ[j]) code = 'evenement';
          else code = 'choix';
          liste.push({ j: j, lieu: k === 'MER' ? null : k, mer: k === 'MER', notre: notre === 'MER' ? null : notre, code: code, detail: detail });
        }
        return { id: ref.id, nuits: ref.n, suivies: suivies, ecarts: liste };
      }
      /* L'escale `l` est-elle hors d'une étape de jour depuis la nuit `k` (milles du niveau, ou heures de jour) ? */
      function tropLoin(k, l) {
        var a = k && k !== 'MER' ? parCle[k] : null;
        if (!a) return false;
        var nm = arbre(a.nd).dist[l.nd] + (a.ec || 0) + (l.ec || 0), et = nm <= cap_.nm ? etape(a, l, bateau, mois, demande.reglages) : null;
        return !isFinite(nm) || nm > cap_.nm || !et || et.heures > cap_.h;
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
      // Sans destination : la seconde recherche (voir ranger) propose un programme de plus, retenu s'il vaut un point de plus que
      // tous les autres. Sans elle, au départ du Marin, 10 et 11 nuits restaient en Martinique quand 7 à 9 passaient par
      // Sainte-Lucie (fiches du 25/11/2026 au soir). Jusqu'au 26/11 limitée à 13 nuits : au-delà, avant que le score ne compte
      // frontières et près, elle trouvait des points que les skippers jugeaient mal placés.
      if (!enVoeu && !o.sansVariante) {
        var seconde = chercher(tendu, null, 1, true).finis[0];
        if (seconde && choisis.every(function (q) { return seconde.score >= q.score + REGLES.seconde.gain; })) choisis.push(seconde);
      }
      choisis.sort(function (x, y) { return bits(y) - bits(x) || enMer(y) - enMer(x) || y.score - x.score; });
      choisis = choisis.filter(function (q) { return bits(q) >= bits(choisis[0]); });   // une variante atteint les mêmes destinations
      // Une variante dort au moins dans deux escales que n'a aucun des programmes gardés avant elle, le programme montré compris.
      var autres = function (q, c) {
        var vues = {};
        q.jours.forEach(function (f) { if (f.nuit && !c.jours.some(function (g) { return g.nuit === f.nuit; })) vues[f.nuit] = 1; });
        return Object.keys(vues).length;
      }, gardes = [];
      choisis.forEach(function (q) { if (gardes.every(function (c) { return autres(q, c) >= Math.min(2, nuits); })) gardes.push(q); });
      var sortie_ = finir(gardes[0]);
      sortie_.variantes = gardes.slice(1, 3).map(finir);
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
        noms[z] = texte;
        if (!(D.vaut || {})[z]) table[texte] = z;   // « Saint-Vincent-et-les-Grenadines » saisi : trouver() rend les Grenadines (D090)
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
  racine.portolea.itineraire = { creer: moteur, soleil: soleil, vitesses: vitesses, decalage: decalage, hhmm: hhmm, REGLES: REGLES, libelles: libelles, trouver: trouver };
})();
