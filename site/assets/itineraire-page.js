/* Portolea — page « Préparer un itinéraire » (D040, docs/ITINERAIRE.md §0, §1 et §8). HTML : site/page_itineraire.py.
   Après site.js, carte.js et itineraire.js (le moteur : window.portolea.itineraire). Le compte se crée après les six
   questions (fondateur, 29/12/2026 ; à l'entrée depuis le 12/12) : sans session, « Créer mon itinéraire » ouvre le bloc de
   connexion à la place du formulaire, le fournisseur ramène sur cette page, l'inscription s'y termine (pseudo, une case) et
   le programme se calcule. Session perdue en route : saisie gardée, calcul relancé au retour.
   Sans configuration Supabase : démonstration, calcul ouvert.
   Rendu du programme : en tête, les destinations hors de portée (pourquoi, et la demande adaptée d'un geste) et les réserves
   (zone déconseillée, nuits en mer) ; couverture (vues, titre, la demande et ses réglages, seul endroit où la modifier :
   style, vitesse, « Modifier ma demande » ; chiffres, envoi et impression, pays), table des journées sous les
   onglets des variantes, carte du tracé qui suit la lecture et où le bateau fait la route, « avant de partir » (formalités,
   avitaillement, vent), puis une journée par feuille : photo de l'escale ou planche de carte, trois chiffres, clearance (où,
   quand), fil heure par heure, à faire sur place, avitaillement, mouillage, vidéos, calcul, escale à échanger ; la frise des
   jours se colle en haut de l'écran pendant leur lecture. Réglage des vitesses, GPX.
   Le contenu des étapes vient de /assets/itineraire-fiches.json (site/itineraire_donnees.py) et les côtes des planches de
   /assets/itineraire-cotes.json (etl/portes_passage.py --cotes) : sans eux, le programme reste complet. */
(function () {
  'use strict';
  var racine = document.querySelector('.i-page');
  var I = window.portolea && window.portolea.itineraire;
  if (!racine || !I) return;
  var cfg = { url: racine.getAttribute('data-supabase-url'), cle: racine.getAttribute('data-supabase-cle'), cgu: racine.getAttribute('data-cgu-version') };
  var LANGUE = document.documentElement.lang || 'fr';
  var CLE_BROUILLON = 'portolea.itineraire', CLE_LANCER = 'portolea.itineraire.lancer', CLE_ADRESSE = 'portolea.itineraire.adresse';
  var sb = window.portolea.sb, NOMS = sb.NOMS;   // D102 : client Supabase du noyau (site.js), session « portolea.session »
  var VIDE = { escales: {}, ports: {}, zones: {}, lib: { cv: {}, sv: {}, ac: {} } };
  var dire = window.portolea.dire || function (t) { window.alert(t); };
  var T = window.portolea.T;
  var form = racine.querySelector('[data-form]'), resultat = racine.querySelector('[data-resultat]');
  var D = null, F = VIDE, moteur = null, escales = {}, destinations = {}, noms = {}, visites = [], reglages = {};
  var candidats = { escales: [], destinations: [] };   // lignes des listes de suggestions : {t: libellé, n: nom, z: île ou pays, g: genre, k: clé}
  var demande = null, principal = null, programme = null, carte = null, reperes = [], navire = null, lecture = null, chargement = null;
  var agenda = null, veille = null, heureChoisie = false, retourChoisi = false, guide = 0, terres = null, poids = {}, pret = null, saisis = {};
  var pro = null;   // mon entreprise et ses bases validées, { nom, verifiee, bases: {clé du port: base} } (itineraire-envoi.js, D066)
  var signaux = { changees: [], rythme: null, enregistre: false }, noteDonnee = null;   // gestes de la session, joints à l'avis (D065)
  var LARGE = '(min-width: 1100px)';   // la carte interactive se charge d'office à côté des journées ; en dessous, à la demande
  function calme() { return !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches); }
  function annoncer(texte) { var el = racine.querySelector('[data-annonce]'); if (el) el.textContent = texte; }

  /* ---- session, appels Supabase : le noyau (site.js, D102) ; un navigateur qui refuse le stockage du site ne bloque pas le calcul ---- */
  var session = sb.session, garder = sb.garder, oublier = sb.oublier, api = sb.api, rafraichir = sb.rafraichir, sujet = sb.sujet;
  /* sessionStorage : `valeur` absente, on lit ; null, on efface ; sinon on écrit. Refusé : rien, et la lecture rend null. */
  function memo(cle, valeur) {
    try {
      if (valeur === undefined) return sessionStorage.getItem(cle);
      if (valeur === null) sessionStorage.removeItem(cle); else sessionStorage.setItem(cle, valeur);
    } catch (e) { /* stockage refusé */ }
    return null;
  }
  /* Le membre a-t-il fini son inscription ? Rend son profil (pseudo, bateau). */
  function membre() {
    return rafraichir().then(function (s) {
      return api('/rest/v1/profils?select=pseudo,bateau&id=eq.' + sujet(s.access_token));
    }).then(function (rangs) { if (!rangs || !rangs[0]) throw new Error('profil'); return rangs[0]; });
  }
  /* Le fournisseur ramène sur cette page, sans détour par l'espace membre ; l'adresse d'arrivée (?depart=…) attend dans l'onglet. */
  function versFournisseur(f) {
    memo(CLE_ADRESSE, location.search);
    sb.connecter(f, location.origin + location.pathname);
  }
  /* Retour du fournisseur : jetons dans le fragment (comme compte.js), rangés puis effacés de l'adresse. Un refus (ou une
     connexion annulée) se dit dans le bloc de connexion, qui revient avec la demande. */
  var refus = '';
  function lireRetour() {
    var p = new URLSearchParams(location.hash.slice(1));
    if (!p.get('access_token') && !p.get('error')) return;
    history.replaceState(null, '', location.pathname + (location.search || memo(CLE_ADRESSE) || ''));
    memo(CLE_ADRESSE, null);
    if (p.get('error')) {
      var texte = p.get('error_description') || p.get('error');
      try { texte = decodeURIComponent(texte); } catch (e) { /* déjà décodé */ }
      refus = T('Connexion refusée : {texte}', { texte: texte });
      return;
    }
    garder({ access_token: p.get('access_token'), refresh_token: p.get('refresh_token'), expires_at: Math.floor(Date.now() / 1000) + (parseInt(p.get('expires_in'), 10) || 3600) });
    window.portolea.enteteMembre();
    window.portolea.suivre('login', {});
  }
  /* Le compte après les six questions (fondateur, 29/12/2026, revient sur l'entrée de D097) : le bloc de connexion prend la
     place du formulaire, la demande dite au-dessus de ses boutons ; le fournisseur ramène ici, où le programme se calcule. */
  function demanderCompte() {
    var alerte = racine.querySelector('[data-acces-erreur]');
    window.portolea.suivre(refus ? 'itineraire_connexion_refusee' : 'itineraire_connexion_demandee', {});
    alerte.textContent = refus; alerte.hidden = !refus; refus = '';
    memo(CLE_LANCER, '1');
    racine.querySelector('[data-acces-demande]').textContent = enBref(demande.fin ? Math.round((Date.parse(demande.fin) - Date.parse(demande.debut)) / 86400000) : demande.nuits);
    etat('connexion');
    var bloc = racine.querySelector('[data-etat="connexion"]');
    bloc.scrollIntoView({ block: 'start' });   // son titre sous l'en-tête du site (scroll-margin-top)
    bloc.querySelector('h2').focus({ preventScroll: true });
  }

  /* ---- bienvenue : l'inscription se termine ici (D038 : conditions, confidentialité et âge acceptés avant toute écriture) ---- */
  var accueil = null, profilCree = false;
  function bienvenue() {
    if (accueil && accueil.open) return;
    if (!accueil) {
      accueil = racine.querySelector('[data-bienvenue]');   // dans la page (page_itineraire.bienvenue), donc traduite avec elle
      accueil.addEventListener('cancel', function (e) { e.preventDefault(); });   // Échap ne ferme pas : on compose ou on annule
      accueil.querySelector('form').addEventListener('submit', function (e) { e.preventDefault(); inscrire(e.target); });
      accueil.querySelector('[data-annuler]').addEventListener('click', function () {
        // La page se recharge : bloc de connexion, en-tête de visiteur (site.js a retiré ses liens à la connexion) et fenêtre remise à neuf.
        api('/rest/v1/rpc/supprimer_mon_compte', { method: 'POST', corps: {} }).then(function () { oublier(); location.reload(); },
          function (e) { ditAccueil(e.message); });
      });
    }
    api('/auth/v1/user').then(function (u) {   // le nom reçu du fournisseur, proposé en pseudo
      var d = ((u.identities || [])[0] || {}).identity_data || {}, champ = accueil.querySelector('[name="pseudo"]');
      var nom = d.name || d.full_name || d.preferred_username || d.user_name || (u.email || '').split('@')[0] || '';
      if (!champ.value) champ.value = nom.replace(/[^\p{L}\p{N} _.-]/gu, '').trim().slice(0, 30);
    }, function () { /* pseudo à saisir */ });
    accueil.showModal();
  }
  function ditAccueil(t) { var el = accueil.querySelector('.k-erreur'); el.textContent = t || ''; el.hidden = !t; }
  function inscrire(f) {
    var pseudo = f.pseudo.value.trim(), id = sujet(session().access_token);
    if (!/^[\p{L}\p{N} _.-]{3,30}$/u.test(pseudo)) return ditAccueil(T('Le pseudo fait 3 à 30 caractères : lettres, chiffres, espaces, points, tirets.'));
    if (!f.cgu.checked) return ditAccueil(T('Il faut accepter les conditions et confirmer votre âge pour créer le compte.'));
    ditAccueil('');
    (profilCree ? Promise.resolve() : api('/rest/v1/profils', { method: 'POST', corps: { id: id, pseudo: pseudo, langue: LANGUE, alertes_email: false, cgu_version: cfg.cgu } }))
      .then(function () {
        profilCree = true;
        return api('/rest/v1/consentements', { method: 'POST', corps: [['cgu', cfg.cgu], ['confidentialite', cfg.cgu], ['age', '15']]
          .map(function (c) { return { membre_id: id, document: c[0], version: c[1] }; }) });
      }).then(function () {
        accueil.close();
        window.portolea.suivre('sign_up', { pro: 'non' });
        dire(T('Bienvenue à bord, {pseudo} !', { pseudo: pseudo }));
        if (memo(CLE_LANCER)) { memo(CLE_LANCER, null); soumettre(); }
      }, function (e) { ditAccueil(e.statut === 409 ? T('Ce pseudo est déjà pris, choisissez-en un autre.') : e.message); });
  }

  /* ---- petits outils d'écriture ---- */
  var esc = window.portolea.esc;
  function ico(nom) { return '<svg class="lucide" viewBox="0 0 24 24" aria-hidden="true"><use href="#i-' + nom + '"></use></svg>'; }
  function nombre(x, decimales) { return x.toFixed(decimales == null ? 1 : decimales).replace('.', LANGUE.slice(0, 2) === 'en' ? '.' : ',').replace(/[.,]0$/, ''); }
  function metres(x) { return String(Math.round(x * 100) / 100).replace('.', LANGUE.slice(0, 2) === 'en' ? '.' : ','); }   // 12,8 ; 1,25 ; 2 : la fiche d'un bateau, au centimètre
  function pointVirgule() { return LANGUE.slice(0, 2) === 'fr' ? ' ; ' : '; '; }   // l'espace avant le point-virgule est française : « 8 nights; Les Saintes »
  function milles(x, decimales) {   // l'accord suit le nombre écrit : 1,96 s'écrit « 2 milles » ; le singulier va jusqu'à 2 en français, à 1 seul ailleurs (« 0,5 millas »)
    var n = nombre(x, decimales);
    return (LANGUE.slice(0, 2) === 'fr' ? +n.replace(',', '.') < 2 : n === '1') ? T('{n} mille', { n: n }) : T('{n} milles', { n: n });
  }
  /* « noce|nocy » (polonais) : 2 à 4 (sauf 12 à 14), puis les autres nombres. */
  function pluriel(n, mot, mots) { return n + ' ' + forme(n, mot, mots); }
  /* Le mot seul, quand le nombre s'écrit à part (« <strong>12</strong> postojów », recette du 30/12) : la même règle. */
  function forme(n, mot, mots) {
    var m = n > 1 ? mots || mot + 's' : mot, f = m.split('|'), d = n % 10, c = n % 100;
    return f.length < 2 ? m : d >= 2 && d <= 4 && (c < 12 || c > 14) ? f[0] : f[1];
  }
  function heure(hhmm) { var p = hhmm.split(':'); return LANGUE.slice(0, 2) !== 'fr' ? +p[0] + ':' + p[1] : +p[0] + ' h' + (p[1] === '00' ? '' : ' ' + p[1]); }
  function duree(h) { var m = Math.round(h * 60), hh = Math.floor(m / 60), mm = m % 60, fr = LANGUE.slice(0, 2) === 'fr'; return hh ? hh + ' h' + (mm ? ' ' + ('0' + mm).slice(-2) + (fr ? '' : ' min') : '') : mm + ' min'; }   // « 1 h 30 », hors français « 1 h 30 min »
  function enJours(h) { var t = Math.round(h); return t < 36 ? duree(h) : Math.floor(t / 24) + ' j' + (t % 24 ? ' ' + t % 24 + ' h' : ''); }   // une traversée : « 3 j 20 h »
  function dateLongue(iso, annee) {
    var o = { weekday: 'long', day: 'numeric', month: 'long', timeZone: 'UTC' };
    if (annee) o.year = 'numeric';
    return window.portolea.date(iso, o);
  }
  function capitale(t) { return t.charAt(0).toUpperCase() + t.slice(1); }
  function enumere(liste) { return liste.length < 2 ? liste.join('') : T('{a} et {b}', { a: liste.slice(0, -1).join(', '), b: liste[liste.length - 1] }); }
  var ROSE = [T('nord'), T('nord-nord-est'), T('nord-est'), T('est-nord-est'), T('est'), T('est-sud-est'), T('sud-est'), T('sud-sud-est'), T('sud'), T('sud-sud-ouest'), T('sud-ouest'),
              T('ouest-sud-ouest'), T('ouest'), T('ouest-nord-ouest'), T('nord-ouest'), T('nord-nord-ouest')];
  var MOIS = [T('janvier'), T('février'), T('mars'), T('avril'), T('mai'), T('juin'), T('juillet'), T('août'), T('septembre'), T('octobre'), T('novembre'), T('décembre')];
  function secteur(deg) { return ROSE[Math.round(deg / 22.5) % 16]; }
  var ALLURES = { travers: T('au travers'), pres: T('au près'), louvoyage: T('en tirant des bords'), arriere: T('au portant'), moteur: T('au moteur') };
  var TYPES = { navigation: T('Navigation'), traversee: T('Traversée'), repos: T('Jour au mouillage'), attente: T('Au port'), embarquement: T('Embarquement'),
                nuit_en_mer: T('Nuit en mer'), en_mer: T('En mer'), atterrissage: T('Atterrissage'), retour: T('Retour au port'), arrivee: T('Fin de croisière') };
  var ICONES = { navigation: 'sailboat', traversee: 'sailboat', repos: 'anchor', attente: 'anchor', embarquement: 'ship', nuit_en_mer: 'moon', en_mer: 'waves', atterrissage: 'anchor', retour: 'flag', arrivee: 'flag' };
  var ALERTES = {
    saison_cyclonique: T('Saison cyclonique : suivez les bulletins et repérez les abris.'),
    vents_de_noel: T('Vents de Noël : alizé renforcé de la mi-décembre à la fin janvier, mer formée dans les canaux.'),
    programme_tendu: T('Programme soutenu : plusieurs grandes étapes rapprochées. Allongez la croisière pour plus de marge.'),
    escales_peu_documentees: T('Peu d’escales documentées dans ce secteur : le guide s’enrichit, le programme aussi.'),
    eau_a_prevoir: T('Longue période sans point d’eau : partez réservoirs pleins et économisez l’eau douce.')
  };
  // Services d'avitaillement d'un port (table des ports) : libellé et icône.
  var SERVICES = { supermarche: [T('Supermarché'), 'shopping-basket'], epicerie: [T('Épicerie'), 'shopping-basket'], marche: [T('Marché'), 'shopping-basket'],
                   boulangerie: [T('Boulangerie'), 'shopping-basket'], eau: [T('Eau'), 'droplets'], carburant: [T('Carburant'), 'fuel'], glace: [T('Glace'), 'shopping-basket'],
                   gaz: [T('Gaz'), 'fuel'], laverie: [T('Laverie'), 'droplets'], livraison: [T('Courses livrées'), 'ship'], drive: [T('Drive'), 'shopping-cart'],
                   vendeurs_barque: [T('Vendeurs en barque'), 'sailboat'], rien: [T('À savoir'), 'info'] };
  // Critères de nature qui valent d'être dits : valeur -> tournure.
  var NATURE = { plage: { remarquable: T('Plage remarquable'), belle: T('Belle plage') },
                 fonds_marins: { exceptionnels: T('Fonds marins exceptionnels'), tres_beaux: T('Très beaux fonds marins'), interessants: T('Fonds marins intéressants') },
                 paysage: { exceptionnel: T('Paysage exceptionnel'), tres_beau: T('Très beau paysage') }, eau: { cristalline: T('Eau cristalline'), claire: T('Eau claire') } };

  function lieu(cle) { return moteur.lieu(cle); }
  function fiche(cle) { return F.escales[cle] || {}; }
  function court(cle) { return fiche(cle).c || lieu(cle).n; }
  function ile(l) { return nomZone(l.z) || nomZone(l.p); }
  /* L'île de l'escale, à défaut son pays (« Bequia », « Martinique ») : ce que l'équipage cherche, quand « Côte sud » ne lui dit rien. */
  function ileOuPays(l) {
    var m = l.z.split('/');
    for (var n = m.length; n > 0; n--) if (m[n - 1].indexOf('ile:') === 0) return nomZone(m.slice(0, n).join('/')) || nomZone(l.p);
    return nomZone(l.p);
  }
  /* Le nom d'un pays dans la langue de la page (D.np, Wikidata) ; en français, celui des zones. Une île qui y porterait le nom de son
     pays garde le sien : Wikidata a donné l'État pour l'île de Saint-Vincent (« Saint Vincent and the Grenadines », recette du 31/12). */
  function nomLocal(code) {
    var lg = LANGUE.slice(0, 2), n = D.np && D.np[code] && D.np[code][lg], etat = code.length > 2 && D.np && D.np[code.slice(0, 2)];
    if (lg === 'fr') return '';
    if (n && etat && n === etat[lg] && D.zones[code] !== D.zones[code.slice(0, 2)]) n = '';
    return n || D.zones[code] || '';
  }
  function pays(code) { return nomLocal(code) || D.zones[code] || code; }
  function nomZone(code) { return nomLocal(code) || D.zones[code] || ''; }   // « Côte sud » : « South coast »
  /* Une destination dans la langue de la page, avec sa précision : « Grenadines (Saint Vincent and the Grenadines) », « Grenada (island) ».
     Le libellé français du moteur (I.libelles) reste la clé de la recherche ; une escale garde le sien, déjà dans la langue (ileOuPays). */
  function nomVu(z) {
    var fr = noms[z] || z, nom = D && D.zones[z], p = nom && fr.indexOf(nom + ' (') === 0 ? fr.slice(nom.length + 2, -1) : '';
    if (!nom) return fr;
    if (p && p === D.zones[z.slice(0, 2)]) p = nomZone(z.slice(0, 2));
    else if (p) p = z.length === 2 ? T('pays') : { archipel: T('archipel'), ile: T('île') }[z.split('/').pop().split(':')[0]] || T('zone');   // le genre, choisi comme I.libelles
    return nomZone(z) + (p ? ' (' + p + ')' : '');
  }
  /* Seuil ou écluse (D118) : la fenêtre d'accès autour de la pleine mer, calculée par le moteur, ou la consigne sans heures. */
  /* Courant général de l'étape (D123) : direction où il porte, correction de cap et dérive sans correction ; indicatif. */
  function rose(d) {
    return [T('au nord'), T('au nord-est'), T('à l’est'), T('au sud-est'), T('au sud'), T('au sud-ouest'), T('à l’ouest'), T('au nord-ouest')][Math.round(((d % 360) + 360) % 360 / 45) % 8];
  }
  function texteCourant(c) {
    return T('Courant portant {vers} (≈ {nd} nœud) {zone} : visez environ {angle}° plus {cote}, sinon {derive} milles de dérive (courant moyen, indicatif).',
             { vers: rose(c.vers), nd: String(c.nd).replace('.', ','), zone: T(c.nom), angle: c.angle, cote: rose(c.cote), derive: String(c.derive).replace('.', ',') });
  }
  function texteAvisCourant(c) {
    var x = { zone: T(c.nom), max: String(c.max).replace('.', ',') };
    if (c.type === 'm') return T('Courant de marée {zone}, jusqu’à {max} nœuds en vives-eaux : passez à l’étale ou avec le courant portant (heures de marée sur la fiche).', x);
    return c.max ? T('Courant variable {zone}, selon le vent ou la saison, jusqu’à {max} nœuds : surveillez votre dérive.', x)
                 : T('Courant variable {zone}, selon le vent ou la saison : surveillez votre dérive.', x);
  }
  function texteMaree(m) {
    var ouvrage = m.type === 'ecluse' ? T('Écluse') : T('Seuil');
    if (!m.debut) return m.sens === 'entree' ? T('{ouvrage} : entrez autour de la pleine mer (voir l’annuaire des marées).', { ouvrage: ouvrage })
      : T('{ouvrage} : sortez autour de la pleine mer (voir l’annuaire des marées).', { ouvrage: ouvrage });
    return T('{ouvrage} : passage de {debut} à {fin}, pleine mer à {pm} (marées calculées, indicatives).',
      { ouvrage: ouvrage, debut: m.debut, fin: m.fin, pm: m.pm });
  }
  function nomLieu(cle, lien) {
    var l = lieu(cle);
    return lien && l.u ? '<a href="' + esc(l.u) + '" target="_blank" rel="noopener">' + esc(court(cle)) + '</a>' : esc(court(cle));
  }
  function drapeau(code) {
    return '<img class="i-drapeau" src="/assets/drapeaux/' + (code === 'BQ' ? 'NL' : code) + '.png" alt="" width="21" height="14" loading="lazy">';
  }
  /* Nom d'une destination avec son article : « les Grenadines », « la Martinique », « Bequia ». */
  function avecArticle(cle) {
    return nomLocal(cle) || articleFr(cle);   // hors français : le nom de la langue, sans article français
  }
  function articleFr(cle) {
    var z = F.zones[cle], nom = D.zones[cle] || (lieu(cle) ? court(cle) : cle), m = z && z.n && /^(les |le |la |l’|l')/i.exec(z.n);
    if (/^(les |le |la |l’|l')/i.test(nom)) return nom.charAt(0).toLowerCase() + nom.slice(1);   // « Les Saintes » porte déjà son article
    // « la Martinique » pour « Martinique », « les Grenadines » (les Grenadines de Saint-Vincent) ; mais ni « la États-Unis »
    // (nom long : la Floride) ni « l’Sucre » (l’État de Sucre).
    var reste = m ? z.n.slice(m[1].length).toLowerCase() : '';
    return m && (reste === nom.toLowerCase() || reste.indexOf(nom.toLowerCase() + ' ') === 0) ? m[1].toLowerCase() + nom : nom;
  }
  /* Un nom derrière « à » ou « de » : « au Marin », « aux Saintes », « du Marin », « d’Admiralty Bay ». En français seulement :
     hors français, la préposition est dans la phrase traduite (« Arrival at {lieu} »), le nom vient seul. */
  var FR = LANGUE.slice(0, 2) === 'fr';
  function a(n) { return !FR ? n : /^les /i.test(n) ? T('aux {n}', { n: n.slice(4) }) : /^le /i.test(n) ? T('au {n}', { n: n.slice(3) }) : T('à {n}', { n: n }); }
  function de(n) { return !FR ? n : /^les /i.test(n) ? T('des {n}', { n: n.slice(4) }) : /^le /i.test(n) ? T('du {n}', { n: n.slice(3) }) : /^(la |l’|l')/i.test(n) ? T('de {n}', { n: n }) : /^[aeiouéèî]/i.test(n) ? T('d’{n}', { n: n }) : T('de {n}', { n: n }); }
  /* Le message d'erreur du formulaire ; `action` : [libellé, geste] d'un bouton qui le règle. */
  function erreur(t, action) {
    var el = form.querySelector('[data-erreur]');
    el.textContent = t || ''; el.hidden = !t;
    if (t && action) {
      var b = document.createElement('button');
      b.type = 'button'; b.className = 'n-btn n-btn--discret i-erreur__action'; b.textContent = action[0];
      b.addEventListener('click', action[1]);
      el.appendChild(document.createTextNode(' ')); el.appendChild(b);
    }
    if (t) el.scrollIntoView({ block: 'nearest' });
  }
  /* L'état de la page : le bloc de connexion, ou l'attente du calcul, tient la place du formulaire. */
  function etat(nom) {
    racine.querySelectorAll('[data-etat]').forEach(function (el) { el.hidden = el.getAttribute('data-etat') !== nom; });
    form.hidden = nom === 'connexion' || nom === 'attente';
  }
  function fuseau(l) { return l.fz || D.fuseaux[l.p] || 'America/Martinique'; }   // fz : fuseau de la région (D116)
  function heureLocale(ms, l) { return I.hhmm(((ms + I.decalage(fuseau(l), ms) * 60000) % 86400000 + 86400000) % 86400000 / 60000); }

  /* ---- images : photos libres des fiches, créditées ; sans photo, une planche de carte ---- */
  function lienLicence(photo) {
    var m = /^CC (BY(?:-SA)?) (\d\.\d)$/.exec(photo[4]);
    if (m) return 'https://creativecommons.org/licenses/' + m[1].toLowerCase() + '/' + m[2] + '/';
    return /^CC0/.test(photo[4]) ? 'https://creativecommons.org/publicdomain/zero/1.0/' : 'https://' + photo[5];
  }
  function credit(photo) {
    if (photo[4] === 'Portolea') return T('Photo {auteur}', { auteur: esc(photo[3]) });
    return T('Photo {auteur}', { auteur: '<a href="https://' + esc(photo[5]) + '" rel="noopener">' + esc(photo[3]) + '</a>' }) + ', <a href="' + esc(lienLicence(photo)) + '" rel="license noopener">' + esc(photo[4]) + '</a>';
  }
  function image(photo, tailles, alt, prioritaire) {
    var base = '/assets/photos/' + photo[0];
    return '<img src="' + esc(base) + '-960.webp" srcset="' + esc(base) + '-480.webp 480w, ' + esc(base) + '-960.webp 960w" sizes="' + tailles + '" width="' + photo[1]
      + '" height="' + photo[2] + '" alt="' + esc(alt) + '" ' + (prioritaire ? 'fetchpriority="high"' : 'loading="lazy"') + ' decoding="async">';
  }
  /* La photo d'une escale : la sienne, sinon celle d'une voisine du même pays à moins de 2 milles (dite comme telle). */
  var photos = {};
  function photoDe(cle) {
    if (photos[cle] !== undefined) return photos[cle];
    var l = lieu(cle), ph = fiche(cle).ph, mieux = null;
    if (ph) return (photos[cle] = { photo: ph[0], toutes: ph, de: null });
    D.lieux.forEach(function (v) {
      var autre = F.escales[v.k];
      if (!autre || !autre.ph || v.p !== l.p) return;
      var ecart = Math.hypot((v.lo - l.lo) * Math.cos(l.la * Math.PI / 180), v.la - l.la) * 60;
      if (ecart <= 2 && (!mieux || ecart < mieux.ecart)) mieux = { photo: autre.ph[0], toutes: [autre.ph[0]], de: v.k, ecart: ecart };
    });
    return (photos[cle] = mieux);
  }
  /* Planche d'une journée sans photo : un extrait de carte aux couleurs des cartes du site (eau, terre), la route du jour
     ou les cercles du mouillage. Les côtes arrivent après le programme : la planche se redessine alors. */
  function cadre(points, L, H, mini) {
    var lons = points.map(function (p) { return p[0]; }), lats = points.map(function (p) { return p[1]; });
    var o = Math.min.apply(null, lons), e = Math.max.apply(null, lons), s = Math.min.apply(null, lats), n = Math.max.apply(null, lats);
    var cx = (o + e) / 2, cy = (s + n) / 2, cos = Math.cos(cy * Math.PI / 180);   // `mini` : milles de haut au moins
    var k = Math.min(L / Math.max((e - o) * cos * 60 * 1.3, mini * L / H), H / Math.max((n - s) * 60 * 1.3, mini)) * 60;   // pixels par degré de latitude
    var x = function (lon) { return Math.round((L / 2 + (lon - cx) * cos * k) * 10) / 10; }, y = function (lat) { return Math.round((H / 2 - (lat - cy) * k) * 10) / 10; };
    var dx = L / 2 / k / cos * 1000, dy = H / 2 / k * 1000, contours = '', fond = '<rect class="n-carte__eau" width="' + L + '" height="' + H + '"/>';
    (terres || []).forEach(function (t) {
      if (t.b[0] > (cx * 1000 + dx) || t.b[2] < (cx * 1000 - dx) || t.b[1] > (cy * 1000 + dy) || t.b[3] < (cy * 1000 - dy)) return;
      for (var i = 0; i < t.p.length; i += 2) contours += (i ? 'L' : 'M') + x(t.p[i] / 1000) + ' ' + y(t.p[i + 1] / 1000);
      contours += 'Z';
    });
    // Le trait de côte sous la terre : les anneaux sont découpés par tuile, le remplissage du voisin couvre la couture.
    if (contours) fond += '<path class="i-planche__cote" d="' + contours + '"/><path class="n-carte__terre" d="' + contours + '"/>';
    return { x: x, y: y, fond: fond,
      /* Les noms des îles du cadre, au milieu de leurs escales, à l'écart des positions déjà prises : la planche dit où l'on est. */
      noms: function (poses) {
        var iles = {}, h = '';
        D.lieux.forEach(function (v) {
          if (Math.abs((v.lo - cx) * 1000) > dx || Math.abs((v.la - cy) * 1000) > dy || !D.zones[v.z] || v.z.length < 3) return;
          var i = iles[v.z] || (iles[v.z] = { lo: 0, la: 0, n: 0 });
          i.lo += v.lo; i.la += v.la; i.n++;
        });
        Object.keys(iles).sort(function (z1, z2) { return iles[z2].n - iles[z1].n; }).forEach(function (z) {
          var px = x(iles[z].lo / iles[z].n), py = y(iles[z].la / iles[z].n);
          if (poses.length > 8 || py < 56 || py > H - 40 || px < 60 || px > L - 60 || poses.some(function (q) { return Math.abs(q[0] - px) < 90 && Math.abs(q[1] - py) < 20; })) return;
          poses.push([px, py]);
          h += '<text class="i-planche__nom" x="' + px + '" y="' + py + '" text-anchor="middle">' + esc(nomZone(z)) + '</text>';
        });
        return h;
      } };
  }
  function dessin(h, L, H) {
    return '<svg class="i-planche" viewBox="0 0 ' + L + ' ' + H + '" preserveAspectRatio="xMidYMid slice" aria-hidden="true" focusable="false">' + h + '</svg>';
  }
  function planche(f, cle, ou) {   // `ou` : part de la route déjà faite, pour y poser le bateau (traversée de plusieurs jours)
    var L = 640, H = 274, l = lieu(cle), route = f.etape && f.etape.nm >= 1.5;
    var pts = route ? [[lieu(f.de).lo, lieu(f.de).la]].concat(f.etape.trace, [[l.lo, l.la]]) : [[l.lo, l.la]];
    var c = cadre(pts, L, H, route ? 8 : 12), h = c.fond, px = c.x(l.lo), py = c.y(l.la);
    if (route) {
      var trace = pts.map(function (p) { return c.x(p[0]) + ',' + c.y(p[1]); }).join(' ');
      h += '<polyline class="i-planche__lisere" points="' + trace + '"/><polyline class="i-planche__route" points="' + trace + '"/>'
        + '<circle class="i-planche__depart" cx="' + c.x(pts[0][0]) + '" cy="' + c.y(pts[0][1]) + '" r="6"/>';
      if (ou != null && ou < 1) { var q = pointSur(pts, ou); h += '<circle class="i-planche__bateau" cx="' + c.x(q[0]) + '" cy="' + c.y(q[1]) + '" r="7"/>'; }
    } else h += [26, 52, 84].map(function (r) { return '<circle class="n-carte__sonde" cx="' + px + '" cy="' + py + '" r="' + r + '"/>'; }).join('');
    h += '<circle class="i-planche__anneau" cx="' + px + '" cy="' + py + '" r="15"/><circle class="i-planche__escale" cx="' + px + '" cy="' + py + '" r="7"/>';
    return dessin(h + c.noms([[px, py]]), L, H);
  }
  /* La planche d'une journée : son étape ou son mouillage ; au large, la traversée entière et le bateau là où il sera le soir. */
  function plancheJour(x) {
    var f = programme.jours[x], d = f.nuit ? -1 : passage(x), m = d >= 0 ? programme.jours[d] : null;
    return m ? planche(m, m.vers, avancement(m, x)[1]) : planche(f, f.nuit || f.vers);
  }
  /* La planche du voyage : toutes les étapes, une escale par nuit, les îles où l'on dort. Elle tient la place de la carte
     tant qu'on ne la demande pas ; dessinée aux dimensions de son cadre, pour que les noms restent lisibles au téléphone. */
  function plancheVoyage(p, L, H) {
    L = L || 343; H = H || 300;
    var pts = [[lieu(demande.depart).lo, lieu(demande.depart).la]], poses = [], vus = {}, iles = {}, points = '', textes = '';
    p.jours.forEach(function (f) { if (f.etape) pts = pts.concat(f.etape.trace, [[lieu(f.vers).lo, lieu(f.vers).la]]); });
    var c = cadre(pts, L, H, 12), h = c.fond;
    var libre = function (x, y, l, t) { return !poses.some(function (q) { return Math.abs(q[0] - x) < l && Math.abs(q[1] - y) < t; }); };
    p.jours.forEach(function (f) {
      if (!f.etape) return;
      var trace = [[lieu(f.de).lo, lieu(f.de).la]].concat(f.etape.trace, [[lieu(f.vers).lo, lieu(f.vers).la]]).map(function (q) { return c.x(q[0]) + ',' + c.y(q[1]); }).join(' ');
      h += '<polyline class="i-planche__lisere" points="' + trace + '"/><polyline class="i-planche__route" points="' + trace + '"/>';
    });
    p.jours.forEach(function (f, n) {
      var cle = f.nuit || (n === p.jours.length - 1 ? f.vers : null);
      if (!cle || vus[cle]) return;
      vus[cle] = 1;
      var l = lieu(cle), px = c.x(l.lo), py = c.y(l.la), m = l.z.split('/'), z, i;
      while (m.length > 1 && !/^(ile|archipel):/.test(m[m.length - 1])) m.pop();   // l'île ou l'archipel, sinon le pays : pas la côte
      z = m.join('/'); i = iles[z] || (iles[z] = { x: -1e9, y: 0, n: 0 });
      i.x = Math.max(i.x, px); i.y += py; i.n++;
      points += '<circle class="i-planche__escale" cx="' + px + '" cy="' + py + '" r="5"/>';
      // Le jour à gauche du point, côté large ; les noms des îles à droite. Sans place, pas de numéro : la table les donne tous.
      if (libre(px - 14, py, 18, 12)) { poses.push([px - 14, py]); textes += '<text class="i-planche__num" x="' + (px - 9) + '" y="' + (py + 4) + '" text-anchor="end">' + (n + 1) + '</text>'; }
    });
    Object.keys(iles).forEach(function (z) {
      var nom = nomZone(z) || nomZone(z.slice(0, 2)), large = nom.length * 6.8, px = Math.min(iles[z].x + 10, L - 6 - large), py = iles[z].y / iles[z].n + 4;
      if (!nom || py < 14 || py > H - 8 || !libre(px + large / 2, py, large / 2 + 12, 13)) return;
      poses.push([px + large / 2, py]);
      textes += '<text class="i-planche__nom" x="' + px + '" y="' + py + '">' + esc(nom) + '</text>';
    });
    return dessin(h + points + textes, L, H);
  }
  function voyage(el) { el.innerHTML = plancheVoyage(programme, el.clientWidth, el.clientHeight); }
  /* Les côtes des planches : chargées après le premier programme, elles redessinent les planches déjà posées. */
  function cotes() {
    var source = racine.getAttribute('data-cotes');
    if (terres || !source) return;
    terres = [];
    lire_(source).then(function (d) {
      terres = d.anneaux.map(function (p) {
        for (var b = [1e9, 1e9, -1e9, -1e9], i = 0; i < p.length; i += 2) { b[0] = Math.min(b[0], p[i]); b[1] = Math.min(b[1], p[i + 1]); b[2] = Math.max(b[2], p[i]); b[3] = Math.max(b[3], p[i + 1]); }
        return { p: p, b: b };
      });
      resultat.querySelectorAll('[data-planche]').forEach(function (el) {
        var quoi = el.getAttribute('data-planche'), f = programme.jours[+quoi], svg = el.querySelector('svg');
        if (!svg) return;
        if (quoi === 'voyage') voyage(el);
        else if (quoi === 'papier') el.innerHTML = plancheVoyage(programme, 900, 380);
        else if (f) svg.outerHTML = plancheJour(+quoi);
      });
    }, function () { terres = null; });
  }

  /* ---- données et listes du formulaire ---- */
  function lire_(url) { return fetch(url).then(function (r) { if (!r.ok) throw new Error(url); return r.json(); }); }
  function charger() {
    if (chargement) return chargement;
    var contenu = lire_(racine.getAttribute('data-fiches')).catch(function () { return VIDE; });   // sans contenu, le programme reste complet
    chargement = Promise.all([lire_(racine.getAttribute('data-donnees')), contenu]).then(function (r) {
      D = r[0]; F = r[1]; moteur = I.creer(D);
      var vus = {};
      candidats = { escales: [], destinations: [] };
      D.lieux.forEach(function (l) {
        var ou = ileOuPays(l), texte = l.n + (ou && l.n.indexOf(ou) < 0 ? ' — ' + ou : '');
        if (vus[texte]) texte += ' (' + (l.t === 'm' ? T('mouillage') : T('port')) + ')';
        vus[texte] = 1; escales[texte] = l.k; noms[l.k] = texte;
        candidats.escales.push({ t: texte, n: l.n, z: ou, g: l.t, k: l.k });
      });
      // Destinations : pays, archipels, îles, chacun sous un libellé qui ne désigne que lui (« Grenadines (Grenade) »).
      var lib = I.libelles(D), alias = {};
      poids = lib.poids;
      Object.keys(lib.noms).forEach(function (z) { noms[z] = lib.noms[z]; });
      Object.keys(lib.table).forEach(function (texte) {
        var z = lib.table[texte];
        destinations[texte] = z;
        var autres = autresNoms(z);
        candidats.destinations.push({ t: texte, n: nomZone(z), z: z.length === 2 ? '' : nomZone(z.slice(0, 2)), g: z.length === 2 ? 'pays' : 'zone', k: z,
          a: nomLocal(z) ? autres.concat(D.zones[z]) : autres });   // le nom français se trouve encore, juste après celui de la langue
        autres.forEach(function (n) { if (!lib.table[n]) alias[n] = z; });
      });
      Object.keys(alias).forEach(function (n) { if (!destinations[n]) destinations[n] = alias[n]; });
      Object.keys(escales).forEach(function (t) { if (!destinations[t]) destinations[t] = escales[t]; });
      candidats.destinations = candidats.destinations.concat(candidats.escales);
      racine.querySelector('[data-fournisseurs-liste]').innerHTML = (D.fournisseurs || []).map(function (f) {   // logos : SVG du build, pas une saisie
        return '<li><button class="n-btn n-btn--secondaire n-btn--large k-tiers" type="button" data-fournisseur="' + esc(f[0]) + '"' + (f[3] ? '' : ' data-bientot="1"') + '>'
          + '<svg class="k-tiers__logo" viewBox="0 0 24 24" aria-hidden="true" focusable="false">' + f[2] + '</svg><span>' + T('Continuer avec {nom}', { nom: esc(f[1]) }) + '</span>'
          + (f[3] ? '' : ' <span class="n-badge k-bientot">' + T('bientôt') + '</span>') + '</button></li>';
      }).join('');
    }).catch(function (e) { chargement = null; throw e; });
    return chargement;
  }
  /* D116 suite : une destination sous ses noms des autres langues (Wikidata) : « Corsica », « Balearic Islands », « Elba ». */
  function autresNoms(z) { return Object.keys((D.np || {})[z] || {}).map(function (lg) { return D.np[z][lg]; }); }
  /* `strict` : port de départ ou de retour, un seul candidat ; « Marin » ne choisit pas au hasard entre trente escales. */
  function trouver(saisie, table, strict) { return I.trouver(saisie, table, poids, strict); }

  /* ---- listes de suggestions : picto, nom, île, les meilleures réponses en tête (huit au plus) ---- */
  var SIGNES = { pays: 'flag', zone: 'map-pin' };
  /* Le repère de carte d'une escale (reperes.py, D112), renvoi au sprite : listes de suggestions, autres escales, étiquette du cinéma. */
  function repereDe(l, taille) {
    return '<svg class="n-repere__svg n-repere--liste" width="' + taille + '" height="' + taille + '" viewBox="0 0 64 64" aria-hidden="true" focusable="false">'
      + '<use href="/assets/reperes.svg#' + (l.r || (l.t === 'm' ? 'ancre' : 'port')) + (taille >= 30 ? '-r' : '-s') + '"/></svg>';
  }
  function simple(x) { return String(x || '').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/[^a-z0-9]+/g, ' ').trim(); }
  /* Rang d'un texte pour une saisie déjà simplifiée : 0 le même, 1 la contient en mots entiers (« marin » : Le Marin avant les
     marinas), 2 commence par elle, 3 un mot commence par elle ; 99 sinon (« le marin » n'est pas « Isle Marina »). */
  function rang(texte, s) {
    var t = simple(texte);
    if (t === s) return 0;
    if (new RegExp('(^| )' + s + '( |$)').test(t)) return 1;
    if (t.indexOf(s) === 0) return 2;
    return new RegExp('(^| )' + s).test(t) ? 3 : 99;
  }
  /* Les candidats qui répondent à la saisie, les mieux classés d'abord : sur le nom, puis sans l'article (« le marin » : Le Marin
     avant les marinas), puis sur l'île (« martinique » : ses escales). À rang égal, les ports avant les mouillages pour un port
     de départ, sinon la zone la plus fournie ; puis le nom le plus court. */
  function classer(saisie, liste, portsDabord) {
    var s = simple(saisie), sn = s.replace(/^(?:les|le|la|l|aux|au|du|des|de|d) /, '');
    if (!s) return [];
    return liste.map(function (c) {
      var r = rang(c.n, s);
      if (sn !== s) r = Math.min(r, rang(c.n, sn) + 5);
      (c.a || []).forEach(function (n) { r = Math.min(r, rang(n, s) + 1); });   // nom d'une autre langue : juste après le nom français
      return [Math.min(r, rang(c.z, s) + 10), c];
    }).filter(function (x) { return x[0] < 50; }).sort(function (a, b) {
      return a[0] - b[0] || (portsDabord ? (a[1].g === 'p' ? 0 : 1) - (b[1].g === 'p' ? 0 : 1) : (poids[b[1].k] || 0) - (poids[a[1].k] || 0))
        || a[1].n.length - b[1].n.length || a[1].n.localeCompare(b[1].n, 'fr');
    }).slice(0, 8).map(function (x) { return x[1]; });
  }
  /* Un champ et sa liste (même forme que la recherche de l'en-tête) : `liste()` rend les candidats, `surChoix(c)` reçoit celui pris. */
  function suggestions(champ, liste, portsDabord, surChoix) {
    var ul = document.createElement('ul'), lignes = [], actif = -1;
    ul.className = 'h-liste'; ul.id = champ.id + '-liste'; ul.setAttribute('role', 'listbox'); ul.hidden = true;
    champ.parentNode.appendChild(ul);
    champ.setAttribute('role', 'combobox'); champ.setAttribute('aria-autocomplete', 'list'); champ.setAttribute('aria-expanded', 'false'); champ.setAttribute('aria-controls', ul.id);
    function fermer() { ul.hidden = true; actif = -1; champ.setAttribute('aria-expanded', 'false'); champ.removeAttribute('aria-activedescendant'); }
    function marquer(i) {
      for (var k = 0; k < ul.children.length; k++) ul.children[k].setAttribute('aria-selected', String(k === i));
      actif = i;
      if (i < 0) champ.removeAttribute('aria-activedescendant');
      else { champ.setAttribute('aria-activedescendant', ul.children[i].id); ul.children[i].scrollIntoView({ block: 'nearest' }); }
    }
    function prendre(c) { champ.value = c.t; fermer(); surChoix(c); }
    function afficher() {
      lignes = D ? classer(champ.value, liste(), portsDabord) : [];
      if (!lignes.length) { fermer(); return; }
      ul.innerHTML = lignes.map(function (c, i) {
        var svg = SIGNES[c.g] ? '<svg class="lucide" viewBox="0 0 24 24" aria-hidden="true"><use href="#i-' + SIGNES[c.g] + '"></use></svg>' : repereDe(lieu(c.k), 22);
        return '<li class="h-option" role="option" id="' + ul.id + '-' + i + '" aria-selected="false" data-i="' + i + '">'
          + '<span class="h-option__signe">' + svg + '</span>'
          + '<span><span class="h-option__nom">' + esc(c.n) + '</span>' + (c.z ? '<span class="h-option__zone">' + esc(c.z) + '</span>' : '') + '</span></li>';
      }).join('');
      actif = -1; ul.hidden = false; champ.setAttribute('aria-expanded', 'true');
    }
    champ.addEventListener('input', function () { if (D) afficher(); else demarrer().then(afficher, function () { /* hors ligne : pas de liste */ }); });
    champ.addEventListener('blur', function () { setTimeout(fermer, 150); });
    champ.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') { fermer(); return; }
      if (ul.hidden || !lignes.length) return;
      if (e.key === 'ArrowDown') { e.preventDefault(); marquer((actif + 1) % lignes.length); }
      else if (e.key === 'ArrowUp') { e.preventDefault(); marquer((actif + lignes.length - 1) % lignes.length); }
      else if (e.key === 'Enter' && actif >= 0) { e.preventDefault(); e.stopPropagation(); prendre(lignes[actif]); }
    });
    ul.addEventListener('mousedown', function (e) { e.preventDefault(); });   // le champ garde le focus
    ul.addEventListener('click', function (e) { var li = e.target.closest('[data-i]'); if (li) prendre(lignes[+li.getAttribute('data-i')]); });
  }
  /* Une croix dans le champ efface le port choisi, comme si on avait tout effacé au clavier ; la feuille de style la cache
     quand le champ est vide (:placeholder-shown), même rempli par le script. */
  function effacable(champ, libelle) {
    var croix = document.createElement('button');
    croix.type = 'button'; croix.className = 'i-effacer'; croix.setAttribute('aria-label', libelle); croix.innerHTML = ico('x');
    champ.insertAdjacentElement('afterend', croix);
    croix.addEventListener('click', function () {
      champ.value = '';
      champ.dispatchEvent(new Event('input', { bubbles: true }));
      champ.dispatchEvent(new Event('change', { bubbles: true }));
      champ.focus();
    });
  }
  function dessinerVisites() {
    var vaut = (D && D.vaut) || {};   // « Saint-Vincent-et-les-Grenadines » choisi : la pastille dit les Grenadines (D090)
    visites = visites.map(function (v) { return vaut[v] || v; }).filter(function (v, x, t) { return t.indexOf(v) === x; });
    racine.querySelector('[data-visites]').innerHTML = visites.map(function (v, x) {
      return '<li class="i-visite">' + esc(nomVu(v)) + '<button type="button" class="i-visite__retirer" data-retirer-visite="' + x + '" aria-label="' + esc(T('Retirer {nom}', { nom: nomVu(v) })) + '">×</button></li>';
    }).join('');
    if (moteur) portee();
  }
  function ajouterVisite() {
    var champ = racine.querySelector('#i-visiter'), cle = trouver(champ.value, destinations);
    if (!cle) { if (champ.value.trim()) dire(T('Destination inconnue : choisissez dans la liste.')); return; }
    if (visites.indexOf(cle) < 0 && visites.length < 5) visites.push(cle);
    champ.value = '';
    dessinerVisites();
  }
  /* Un départ dans un autre bassin (D116 : chaque bassin est un graphe à part) : les envies sans escale dans celui du nouveau
     départ, et un port de retour qui n'y est pas, ne mènent nulle part : on les retire et on le dit. */
  function epurerVisites() {
    var cle = D && form.depart.value.trim() ? trouver(form.depart.value, escales, true) : null;
    if (!cle) return;
    var b = lieu(cle).bs || null, retirees = visites.filter(function (v) {
      var l = lieu(v);
      return l ? (l.bs || null) !== b : !D.lieux.some(function (q) { return (q.bs || null) === b && (q.z === v || (q.z || '').indexOf(v + '/') === 0); });
    }), ret = form.retour.value.trim() ? trouver(form.retour.value, escales, true) : null;
    if (ret && (lieu(ret).bs || null) !== b) { form.retour.value = ''; heureParDefaut(); retirees.push(ret); }
    if (!retirees.length) return;
    visites = visites.filter(function (v) { return retirees.indexOf(v) < 0; });
    dessinerVisites();
    dire(T('Hors de portée : {liste}.', { liste: enumere(retirees.map(function (v) { return nomVu(v); })) }));
  }
  function basculerQuand() {
    var choix = form.quand.value;
    form.querySelectorAll('[data-si]').forEach(function (el) { el.hidden = el.getAttribute('data-si') !== choix; });
  }
  /* Les destinations à proposer pour cette demande, les plus proches d'abord. Aux Antilles : pays, îles et archipels sous le pays.
     D116 suite : ailleurs, îles et archipels sont souvent sous une région (Baléares, Toscane) : toute profondeur, sauf la zone qui
     n'ajoute rien à celle qui la contient (mêmes escales). */
  function aPortee(d) {
    var toutes = moteur.destinations(d), hors = (lieu(d.depart) || {}).bs, escalesDe = {};
    toutes.forEach(function (z) { escalesDe[z.zone] = z.escales; });
    return toutes.filter(function (z) {
      var morceaux = z.zone.split('/');
      if (z.ici || (D.vaut || {})[z.zone]) return false;
      if (hors) return morceaux.length < 2 || escalesDe[morceaux.slice(0, -1).join('/')] !== z.escales;
      return morceaux.length <= 2 && !/region:/.test(z.zone) && !(morceaux.length === 2 && z.nom === D.zones[morceaux[0]]);
    });
  }
  /* Les îles à portée de ce départ et de cette durée, avec les nuits qu'il faut au moins pour y dormir et rentrer : un
     toucher les ajoute aux souhaits. Celles qui demandent plus de nuits sont dites, en clair. Le compte ne regarde ni les
     heures des bureaux ni la durée du jour : à une nuit près, c'est « de justesse », le programme dira s'il y arrive. */
  var attentePortee = null;
  function portee() {
    clearTimeout(attentePortee);
    attentePortee = setTimeout(function () {
      var boite = racine.querySelector('[data-portee]'), d, nuits;
      try { d = lire(); } catch (e) { boite.hidden = true; return; }
      nuits = d.fin ? Math.round((Date.parse(d.fin) - Date.parse(d.debut)) / 86400000) : d.nuits;
      var zones = aPortee(d);
      var proches = zones.filter(function (z) { return z.nuits <= nuits && visites.indexOf(z.zone) < 0; }).slice(0, 8), loin = zones.filter(function (z) { return z.nuits > nuits; }).slice(0, 3);
      boite.hidden = !proches.length && !loin.length;
      boite.innerHTML = (proches.length ? '<span class="i-portee__titre">' + T('À portée en {duree} :', { duree: pluriel(nuits, T('nuit'), T('nuits')) }) + '</span> ' + proches.map(function (z) {
        var juste = z.nuits > nuits - 2;
        return '<button type="button" class="i-portee__ile" data-souhait="' + esc(z.zone) + '"'
          + (juste ? ' title="' + esc(T('Selon les horaires des bureaux et la durée du jour, le programme peut ne pas y arriver.')) + '"' : '') + '>' + esc(noms[z.zone] ? nomVu(z.zone) : z.nom)
          + ' <small>' + (juste ? T('de justesse, {duree} au moins', { duree: pluriel(z.nuits, T('nuit'), T('nuits')) }) : T('dès {duree}', { duree: pluriel(z.nuits, T('nuit'), T('nuits')) })) + '</small></button>';
      }).join('') : '') + (loin.length ? ' <span class="i-portee__loin">' + T('Plus loin : {liste}.', { liste: loin.map(function (z) { return T('{nom}, {duree} au moins', { nom: esc(noms[z.zone] ? nomVu(z.zone) : z.nom), duree: pluriel(z.nuits, T('nuit'), T('nuits')) }); }).join(pointVirgule()) }) + '</span>' : '');
    }, 350);
  }
  /* Embarquement à 17 h, comme en location (le formulaire ne demande plus si le bateau est loué : fondateur, 27/11/2026). Tant que l'équipage n'a pas choisi son heure.
     Au départ d'une base de mon entreprise (D066) : à bord après l'accueil et la prise en main ; rendu à l'heure de la base du retour. */
  function heureParDefaut() {
    var dep = baseSaisie(form.depart), ret = form.retour.value.trim() ? baseSaisie(form.retour) : dep;
    if (!heureChoisie) form.heureDepart.value = dep && dep.accueil_heure ? I.hhmm(Math.min(enMinutes(dep.accueil_heure) + (dep.prise_en_main_min || 0), 1439)) : '17:00';
    if (!retourChoisi) form.heureRetour.value = ret && ret.retour_heure ? ret.retour_heure.slice(0, 5) : '10:00';
  }
  function enMinutes(hhmm) { var p = String(hhmm).split(':'); return +p[0] * 60 + (+p[1] || 0); }
  /* La base validée de mon entreprise au port saisi, une fois les escales chargées. */
  function baseSaisie(champ) { var cle = pro && D && champ.value.trim() ? trouver(champ.value, escales, true) : null; return cle ? pro.bases[cle] || null : null; }
  /* Ce que le programme montre d'une base : pour un bateau loué et une entreprise vérifiée seulement, comme la marque (D048).
     `tous` : vérifiée ou non, pour geler le rendez-vous dans le lien envoyé (la page partagée ne le montre qu'une fois la marque vérifiée). */
  function vitrine(cle, tous) { return pro && (tous || pro.verifiee) && demande.loue !== false && cle ? pro.bases[cle] || null : null; }
  /* Rendez-vous à la base : l'accueil (heure à bord moins la prise en main) et la restitution, si la base les donne ;
     gelés dans le lien envoyé (itineraire-envoi.js). */
  function rendezVous(tous) {
    var d = vitrine(demande.depart, tous), r = vitrine(demande.retour || demande.depart, tous), e = programme.embarquement;
    if (!d && !r) return null;
    return { accueil: d && d.accueil_heure ? I.hhmm(Math.max(0, enMinutes(e.heure) - (d.prise_en_main_min || 0))) : null,
      prise: d && d.prise_en_main_min || null, retour: r && r.retour_heure ? e.retour : null };
  }
  /* Une idée de croisière : le formulaire rempli, le calcul lancé. */
  function idee(bouton) {
    var depart = bouton.getAttribute('data-depart');
    if (!noms[depart]) { dire(T('Cette idée attend que son port de départ soit publié.')); return; }
    form.depart.value = noms[depart]; form.retour.value = '';
    visites = bouton.getAttribute('data-visiter').split(',').filter(function (z) { return D.zones[z] || lieu(z); });   // une zone ou une escale (D116)
    form.quand.value = 'duree'; form.nuits.value = bouton.getAttribute('data-nuits');
    form.mois.value = new Date().getMonth() + 1;
    dessinerVisites(); basculerQuand(); heureParDefaut();   // heures de la base de mon entreprise au port de l'idée
    soumettre();
  }

  /* ---- brouillon : la saisie survit à la connexion et au rechargement ---- */
  var CHAMPS = ['depart', 'retour', 'quand', 'debut', 'fin', 'nuits', 'mois', 'type', 'taille', 'tirant', 'barre', 'style', 'heureDepart', 'heureRetour'];
  function brouillon() {
    var b = { visites: visites, reglages: reglages, exclure: form.exclureDifficiles.checked, echouage: form.echouage.checked, heureChoisie: heureChoisie, retourChoisi: retourChoisi,
      etapes: ETAPES.filter(function (n) { return faites[n]; }), nuitEnMer: nuitEnMer, flotte: choixFlotte };
    CHAMPS.forEach(function (c) { b[c] = form[c].value; });
    try { sessionStorage.setItem(CLE_BROUILLON, JSON.stringify(b)); } catch (e) { /* stockage refusé : tant pis */ }
  }
  var STYLES_AVANT = { mix: 'equilibre', famille: 'farniente', culture: 'terroir', sport: 'cap' };
  /* « J'ai mes dates » par défaut (fondateur, 27/11/2026) : embarquement le prochain samedi, retour du bateau sept jours après. */
  function isoLocal(x) { return x.getFullYear() + '-' + ('0' + (x.getMonth() + 1)).slice(-2) + '-' + ('0' + x.getDate()).slice(-2); }
  function aujourdhui() { return isoLocal(new Date()); }
  function prochainSamedi() { var d = new Date(); d.setDate(d.getDate() + ((6 - d.getDay() + 7) % 7 || 7)); return d; }
  function datesParDefaut() {
    var d = prochainSamedi();
    form.debut.value = isoLocal(d);
    d.setDate(d.getDate() + 7);
    form.fin.value = isoLocal(d);
  }
  /* Le retour du bateau suit l'embarquement : son calendrier n'offre aucun jour plus tôt, et un embarquement repoussé au-delà
     du retour emporte le retour avec lui, à la même durée (sept nuits si rien ne la donne). On n'embarque pas dans le passé :
     le calendrier commence aujourd'hui, et une date tapée avant est ramenée à aujourd'hui (fondateur, 29/12/2026). */
  var debutAvant = '';
  function caleRetour() {
    var jour = aujourdhui();
    form.debut.min = jour;
    if (form.debut.value && form.debut.value < jour) form.debut.value = jour;
    var j = 86400000, debut = Date.parse(form.debut.value), fin = Date.parse(form.fin.value), avant = Date.parse(debutAvant);
    if (debut) {
      form.fin.min = new Date(debut + j).toISOString().slice(0, 10);
      if (fin <= debut) form.fin.value = new Date(debut + (fin > avant ? fin - avant : 7 * j)).toISOString().slice(0, 10);
    }
    debutAvant = form.debut.value;
  }
  function restaurer() {
    var b = null;
    try { b = JSON.parse(sessionStorage.getItem(CLE_BROUILLON)); } catch (e) { b = null; }
    if (!b) return false;
    if (STYLES_AVANT[b.style]) b.style = STYLES_AVANT[b.style];   // brouillon d'avant les quatre styles (D071)
    CHAMPS.forEach(function (c) { if (b[c] != null && b[c] !== '' && form[c]) form[c].value = b[c]; });
    form.exclureDifficiles.checked = !!b.exclure;
    form.echouage.checked = !!b.echouage;
    if (b.flotte != null) choixFlotte = b.flotte;
    (b.etapes || []).forEach(function (n) { faites[n] = 1; }); nuitEnMer = !!b.nuitEnMer;   // les étapes déjà passées restent repliées
    visites = b.visites || []; reglages = b.reglages || {}; heureChoisie = !!b.heureChoisie;
    retourChoisi = b.retourChoisi != null ? !!b.retourChoisi : !!b.heureRetour && b.heureRetour !== '10:00';   // brouillon d'avant D066
    return true;
  }
  /* Arrivée depuis l'accueil (?depart=&arrivee=&mois=) ou depuis une fiche (?arrivee=/fr/…/ : une destination à visiter).
     Un départ donné par l'adresse de sa fiche (/fr/…/) prend le libellé de l'escale, comme l'arrivée. */
  function depuisAdresse() {
    var p = new URLSearchParams(location.search), arrivee = p.get('arrivee') || '', dep = p.get('depart') || '';
    if (dep.charAt(0) === '/') {
      var ld = D.lieux.filter(function (x) { return x.u === dep; })[0];
      if (ld) form.depart.value = noms[ld.k];
    } else if (dep) form.depart.value = dep;
    if (arrivee.charAt(0) === '/') {
      var l = D.lieux.filter(function (x) { return x.u === arrivee; })[0];
      if (l && visites.indexOf(l.k) < 0) visites.push(l.k);
    } else if (arrivee) form.retour.value = arrivee;
    if (+p.get('mois') >= 1 && +p.get('mois') <= 12) { form.quand.value = 'duree'; form.mois.value = +p.get('mois'); }
  }

  /* Plusieurs escales répondent à la saisie : on le dit, plutôt que d'en prendre une au hasard. */
  function plusieurs(saisie) { return saisie.trim() && trouver(saisie, escales) ? T('Plusieurs escales répondent à « {saisie} » : ', { saisie: saisie.trim() }) : ''; }
  /* La demande se lit étape par étape (D147) : « Continuer » contrôle la sienne, l'envoi les relit toutes ; une faute porte son étape. */
  function faute(etape, message) { var e = new Error(message); e.etape = etape; return e; }
  function lireDepart(d) {
    d.depart = trouver(form.depart.value, escales, true);
    if (!d.depart) throw faute('depart', plusieurs(form.depart.value) ? plusieurs(form.depart.value) + T('choisissez le port de départ dans la liste.')
      : T('Choisissez le port de départ dans la liste.'));
    if (form.retour.value.trim()) {
      d.retour = trouver(form.retour.value, escales, true);
      if (!d.retour) throw faute('depart', plusieurs(form.retour.value) ? plusieurs(form.retour.value) + T('choisissez le port de retour dans la liste.')
        : T('Port de retour inconnu : choisissez dans la liste, ou laissez vide pour revenir au départ.'));
    }
    return d;
  }
  function lireQuand(d) {
    if (form.quand.value === 'dates') {
      if (!form.debut.value || !form.fin.value) throw faute('quand', T('Indiquez les deux dates, ou choisissez « Pas encore de dates ».'));
      if (form.fin.value <= form.debut.value) throw faute('quand', T('La date de retour du bateau doit être après la date d’embarquement.'));
      d.debut = form.debut.value; d.fin = form.fin.value;
    } else {
      d.nuits = +form.nuits.value; d.mois = +form.mois.value;
      if (!(d.nuits >= 1 && d.nuits <= 30) || d.nuits % 1) throw faute('quand', T('Indiquez un nombre de nuits entier, de 1 à 30.'));
    }
    return d;
  }
  function lire() {
    var d = lireQuand(lireDepart({ visiter: visites.slice(), reglages: reglages }));
    // Le bateau, le skipper et le style (D147). Embarquement à 17 h comme en location : le formulaire ne demande pas si le bateau
    // est loué (fondateur, 27/11 et 29/12/2026). Une nuit en mer acceptée d'un geste vaut pour cette croisière (`nuitEnMer`).
    d.loue = true;
    d.bateau = bateauLu();
    d.barre = form.barre.value === 'pro' ? 'pro' : nuitEnMer ? 'large' : 'cotier';
    d.style = form.style.value; d.exclureDifficiles = form.exclureDifficiles.checked;
    d.echouage = form.echouage.checked;   // D118 : mouillages qui assèchent
    d.heureDepart = form.heureDepart.value || '17:00'; d.heureRetour = form.heureRetour.value || '10:00';
    return d;
  }

  /* ---- calcul ---- */
  /* `avant` : la demande du programme affiché, quand on le recalcule (nuits, rythme, vitesses) ; si le nouveau calcul
     échoue, ce programme reste, la demande d'avant revient et l'erreur se dit, au lieu d'un écran vide. */
  function calculer(avant) {
    etat('attente'); erreur('');
    setTimeout(function () {   // laisse le navigateur afficher « Calcul du programme… »
      var p;
      try { p = moteur.programme(demande); } catch (e) { p = { erreur: T('Calcul impossible pour cette demande.') }; }
      etat('');
      window.portolea.suivre(p.erreur ? 'itineraire_erreur' : 'itineraire_genere', p.erreur  // D078
        ? { erreur: String(p.erreur).slice(0, 100), piste: p.piste ? (p.piste.nuit ? 'nuit' : 'nuits') : 'aucune', recalcul: avant ? 'oui' : 'non' }
        : { nuits: p.nuits, milles: Math.round(p.total.nm), style: demande.style || demande.rythme || '', recalcul: avant ? 'oui' : 'non',
          hors_portee: p.souhaits.filter(function (s) { return !s.atteint; }).length });
      if (p.erreur) {
        if (avant && programme && !resultat.hidden) { revenir(avant); dire(p.erreur + ' ' + T('Le programme affiché reste celui d’avant.')); return; }
        // Des vitesses réglées à la main suivent la demande : on le dit, et un bouton les remet (sinon rien ne les montre ici).
        var main = Object.keys(reglages).length;
        resultat.hidden = true;
        // Ce qui donnerait un programme (le moteur l'a essayé) : la navigation de nuit, ou plus de nuits, d'un geste.
        var pi = p.piste, plus = pi && pi.nuit ? ' ' + T('Avec la navigation de nuit, {duree} suffisent.', { duree: pluriel(pi.nuits, T('nuit'), T('nuits')) })
          : pi ? ' ' + T('Avec {duree}, le programme tient.', { duree: pluriel(pi.nuits, T('nuit'), T('nuits')) }) : '';
        erreur(p.erreur + plus + (main ? ' ' + T('Vos vitesses réglées à la main comptent dans ce calcul.') : ''), main ? [T('Revenir aux vitesses de Portolea'), function () {
          reglages = {}; demande = Object.assign({}, demande, { reglages: {} }); brouillon(); calculer();
        }] : pi ? [pi.nuit ? T('Autoriser la navigation de nuit') : T('Passer à {duree}', { duree: pluriel(pi.nuits, T('nuit'), T('nuits')) }), function () {
          adapter(pi.nuit ? { nuit: 'utile' } : { nuits: pi.nuits });
        }] : null);
        return;
      }
      principal = programme = p;
      afficher();
      var absents = p.souhaits.filter(function (s) { return !s.atteint; }).map(function (s) { return s.inconnu ? s.cle : capitale(avecArticle(s.cle)); });
      annoncer(T('Programme calculé : {nuits}, {milles}.', { nuits: pluriel(p.nuits, T('nuit'), T('nuits')), milles: milles(p.total.nm, 0) }) + (absents.length ? ' ' + T('Hors de portée : {liste}.', { liste: enumere(absents) }) : ''));
      guide = Date.now() + 2500;   // le retour en haut de page ne fait pas défiler la carte de jour en jour : elle garde le voyage entier
      resultat.scrollIntoView({ behavior: calme() ? 'auto' : 'smooth', block: 'start' });
      rendreFocus();
    }, 30);
  }
  /* La demande d'avant revient, avec les champs du formulaire qu'un recalcul touche. */
  function revenir(avant) {
    demande = avant; reglages = avant.reglages || {};
    if (avant.fin) form.fin.value = avant.fin;
    if (avant.nuits) form.nuits.value = avant.nuits;
    if (avant.style) form.style.value = avant.style;
    if (avant.barre) { form.barre.value = avant.barre === 'pro' ? 'pro' : 'cotier'; nuitEnMer = avant.barre === 'large'; }
    var v = programme && programme.vitesses;   // le panneau des vitesses reprend les valeurs du programme affiché
    if (v) racine.querySelectorAll('[data-reglage]').forEach(function (c) {
      var k = c.getAttribute('data-reglage');
      c.value = k === 'marge' ? Math.round((reglages.marge == null ? 0.15 : reglages.marge) * 100) : v[k];
    });
    brouillon();
  }
  /* Après un nouveau rendu, le focus va où va la vue : la journée montrée, sinon le titre de la couverture. */
  function rendreFocus(selecteur) {
    var el = selecteur ? resultat.querySelector(selecteur) : null;
    if (!el) el = resultat.querySelector('.i-manque__titre') || resultat.querySelector('.i-couv__titre');   // une destination manquée se lit d'abord
    if (!el) return;
    if (!el.hasAttribute('tabindex')) el.setAttribute('tabindex', '-1');
    try { el.focus({ preventScroll: true }); } catch (e) { el.focus(); }
  }
  /* ---- parcours en étapes (D147, fondateur 29/12/2026) : six questions courtes, une seule ouverte ; une étape passée se
     replie sur sa réponse, qu'un toucher rouvre. Le bateau, le skipper et le style sont gardés sur l'appareil : à la croisière
     suivante il reste le départ, les dates et la destination. ---- */
  var CLE_PROFIL = 'portolea.itineraire.profil', PROFIL = ['type', 'taille', 'tirant', 'barre', 'style'];
  var ETAPES = ['depart', 'quand', 'ou', 'bateau', 'barre', 'style'], faites = {}, ouverte = null, nuitEnMer = false;
  // Longueur retenue par taille (pieds, puis mètres) et tirant d'eau usuel par coque et par taille, en mètres : une estimation
  // prudente (quille standard), que l'équipage corrige s'il connaît le sien.
  var PIEDS = { 28: 9, 34: 10.5, 40: 12, 44: 13, 48: 14.5, 54: 16 },
      TIRANTS = { cata: { 28: 1, 34: 1.1, 40: 1.2, 44: 1.3, 48: 1.4, 54: 1.5 }, mono: { 28: 1.5, 34: 1.8, 40: 2, 44: 2.1, 48: 2.3, 54: 2.5 },
                  moteur: { 28: 0.9, 34: 1, 40: 1.1, 44: 1.2, 48: 1.3, 54: 1.5 } };
  function coqueDe(type) { return type === 'cata' || type === 'mono' ? type : 'moteur'; }
  function tirantEstime() { return TIRANTS[coqueDe(form.type.value)][form.taille.value] || 1.3; }
  function tailleDe(metres) { return Object.keys(PIEDS).sort(function (x, y) { return Math.abs(PIEDS[x] - metres) - Math.abs(PIEDS[y] - metres); })[0]; }
  /* La coque, l'allure ou la longueur changent : le type que lit le moteur suit (cata, mono, moteur_lent…) et le tirant d'eau
     repart de l'estimation (fondateur, 29/12/2026 : un monocoque cale plus qu'un catamaran, le champ le montre). */
  function bateauChoisi() {
    var b = bateauFlotte();   // bateau de la flotte dont la fiche n'a pas la longueur : son tirant d'eau reste celui de la fiche
    form.type.value = form.coque.value === 'moteur' ? 'moteur_' + (form.allure.value || 'semi') : form.coque.value;
    racine.querySelector('[data-si-moteur]').hidden = !!b || form.coque.value !== 'moteur';
    form.tirant.value = (b && b.tirant_m) || tirantEstime();
  }
  /* L'inverse, après un brouillon, le profil gardé ou « Mes bateaux » : les cartes suivent le type. */
  function bateauMontre() {
    var type = form.type.value || 'cata';
    form.coque.value = coqueDe(type);
    if (/^moteur_/.test(type)) form.allure.value = type.slice(7);
    racine.querySelector('[data-si-moteur]').hidden = !!bateauFlotte() || form.coque.value !== 'moteur';
  }
  /* ---- bateau de la flotte (itineraire-envoi.js, D055), pour un membre d'une entreprise : il se choisit ici, dans l'étape
     « Quel bateau ? », et sa fiche répond aux questions à sa place ; « Autre bateau » les rend (fondateur, 30/12/2026).
     `choixFlotte` : le numéro du bateau choisi ; 'autre' pour « Autre bateau » ; 'decrit' pour un bateau décrit à la main sans
     la liste sous les yeux (hors session, flotte pas encore validée), gardé le temps de cette demande, pas sur l'appareil ;
     null tant que rien n'est dit. ---- */
  var flotte = [], menuFlotte = null, choixFlotte = null;
  function bateauFlotte() { return (menuFlotte && flotte[+menuFlotte.value]) || null; }
  /* Le bateau que lit le calcul. Celui de la flotte donne la longueur exacte de sa fiche : des ports la limitent. */
  function bateauLu() {
    var b = bateauFlotte();
    return { type: form.type.value || 'cata', longueur: (b && +b.longueur_m) || PIEDS[form.taille.value] || 13, tirant: Math.min(5, Math.max(0.3, +form.tirant.value || tirantEstime())) };
  }
  /* Le bateau du menu passe dans les champs que lit le calcul. Les questions dont sa fiche a la réponse se cachent et la
     fiche se lit sous le menu ; une longueur ou un tirant d'eau qu'elle n'a pas se demandent comme pour tout bateau.
     `meme` : c'est le bateau de la dernière fois, la longueur donnée à la main reste ; `corrige` : son tirant d'eau aussi. Pour
     un autre bateau, la longueur que la fiche n'a pas repart de la tranche par défaut, pas de celle du bateau d'avant. */
  function suivreFlotte(meme, corrige) {
    var b = bateauFlotte(), longueur = form.taille.closest('.n-champ'), tirant = form.tirant.closest('.n-champ'), faits = [];
    if (b) {
      form.type.value = b.type;
      if (b.longueur_m) { form.taille.value = tailleDe(b.longueur_m); faits.push(metres(b.longueur_m) + ' m'); }
      else if (!meme) form.taille.value = tailleDe(13);
      if (b.tirant_m) { form.tirant.value = b.tirant_m; faits.push(T('tirant d’eau {m} m', { m: metres(b.tirant_m) })); }
      else if (!corrige) form.tirant.value = tirantEstime();
    }
    bateauMontre();
    form.querySelector('[name="coque"]').closest('.i-choix').hidden = !!b;
    longueur.hidden = !!(b && b.longueur_m); tirant.hidden = !!(b && b.tirant_m);
    longueur.parentNode.hidden = longueur.hidden && tirant.hidden;
    var ligne = menuFlotte.parentNode.querySelector('[data-flotte-faits]');
    ligne.textContent = faits.join(' · '); ligne.hidden = !faits.length;
    dessinerEtapes();
  }
  /* La flotte arrive, peu après la page : le bateau gardé s'il y est encore, sinon le premier. « Autre bateau » déjà dit, un
     bateau décrit à la main, un calcul déjà parti ou une demande qui attendait le retour de la connexion laissent le bateau
     décrit. Le bateau que lit le calcul a changé (fiche corrigée depuis la dernière visite, ou calcul parti avant la flotte,
     donc sur la longueur de la tranche et non celle de la fiche) : le programme affiché se recalcule, comme pour les bases,
     et un calcul qui attend son tour part avec ce bateau. Les vitesses réglées à la main valent pour un type de bateau. */
  function flotteArrive(detail) {
    var avant = JSON.stringify(bateauLu()), type = form.type.value;
    flotte = detail.bateaux; menuFlotte = detail.menu;
    var b = choixFlotte === 'autre' || choixFlotte === 'decrit' ? null
      : flotte.filter(function (x) { return x.id === choixFlotte; })[0] || (demande || auRetour ? null : flotte[0]) || null;
    var meme = !!b && b.id === choixFlotte, corrige = meme && +form.tirant.value !== tirantEstime();   // estimé la dernière fois : il suit la fiche
    menuFlotte.value = b ? String(flotte.indexOf(b)) : 'autre';
    menuFlotte.dispatchEvent(new Event('change'));   // sans remonter au formulaire : itineraire-envoi.js retient le bateau du dossier
    if (b) choixFlotte = b.id;
    suivreFlotte(meme, corrige);
    if (form.type.value !== type) reglages = {};
    if (moteur) portee();
    var lu = bateauLu();
    if (!demande || JSON.stringify(lu) === avant) return;
    if (programme && !resultat.hidden) soumettre();
    else demande = Object.assign({}, demande, { bateau: lu, reglages: reglages });
  }
  /* Un geste dans l'étape du bateau. Le menu : ce bateau, ou « Autre bateau ». Une question remplie à la main sans bateau de
     la flotte : « Autre bateau » si la liste était sous les yeux, sinon un bateau décrit, que la flotte ne remplacera pas au
     retour de la connexion. */
  function bateauSaisi(cible) {
    if (cible === menuFlotte) { choixFlotte = bateauFlotte() ? bateauFlotte().id : 'autre'; reglages = {}; suivreFlotte(); }
    else if (/^(coque|allure|taille|tirant)$/.test(cible.name) && !bateauFlotte() && choixFlotte !== 'autre') choixFlotte = flotte.length ? 'autre' : 'decrit';
  }
  function lireProfil() {
    var p = null;
    try { p = JSON.parse(localStorage.getItem(CLE_PROFIL)); } catch (e) { p = null; }
    return p && p.v === 2 ? p : null;   // un profil d'avant le parcours en étapes : les questions reviennent
  }
  function garderProfil() {
    var p = { v: 2, echouage: form.echouage.checked, flotte: choixFlotte === 'decrit' ? null : choixFlotte };
    PROFIL.forEach(function (c) { p[c] = form[c].value; });
    try { localStorage.setItem(CLE_PROFIL, JSON.stringify(p)); } catch (e) { /* stockage refusé : les questions reviendront */ }
  }
  function appliquerProfil(p) {
    PROFIL.forEach(function (c) { if (p[c] != null && p[c] !== '') form[c].value = p[c]; });
    form.echouage.checked = !!p.echouage;
    if (p.flotte != null) choixFlotte = p.flotte;
  }
  /* Le libellé du choix coché (carte ou pastille : son texte, sans la précision) ou de l'option choisie. */
  function libelleChoisi(nom) {
    var el = form.querySelector('[name="' + nom + '"]:checked'), sel = form[nom];
    if (el) return [].map.call(el.parentNode.childNodes, function (n) { return n.nodeType === 3 || n.tagName === 'SPAN' ? n.textContent : ''; }).join('').trim();
    return sel && sel.selectedOptions && sel.selectedOptions[0] ? sel.selectedOptions[0].textContent : '';
  }
  function blocEtape(nom) { return racine.querySelector('[data-etape="' + nom + '"]'); }
  function prochaine() { return ETAPES.filter(function (n) { return !faites[n]; })[0] || null; }
  function jourCourt(iso, annee) { var o = { day: 'numeric', month: 'long', timeZone: 'UTC' }; if (annee) o.year = 'numeric'; return window.portolea.date(iso, o); }
  /* La réponse d'une étape, en une ligne. */
  function resume(nom) {
    if (nom === 'depart') return form.retour.value.trim() ? T('{depart}, retour à {retour}', { depart: form.depart.value.trim(), retour: form.retour.value.trim() }) : form.depart.value.trim();
    if (nom === 'quand') {
      if (form.quand.value !== 'dates') return T('{duree} en {mois}', { duree: pluriel(+form.nuits.value || 0, T('nuit'), T('nuits')), mois: MOIS[form.mois.value - 1] });
      return T('Du {debut} au {fin}', { debut: jourCourt(form.debut.value), fin: jourCourt(form.fin.value, true) })
        + ' · ' + pluriel(Math.round((Date.parse(form.fin.value) - Date.parse(form.debut.value)) / 86400000), T('nuit'), T('nuits'));
    }
    if (nom === 'ou') return !visites.length ? T('Portolea compose le tour') : D ? enumere(visites.map(function (v) { return nomVu(v); })) : pluriel(visites.length, T('destination'), T('destinations'));
    if (nom === 'bateau') {   // le bateau de la flotte par son nom ; la longueur que sa fiche n'a pas se lit ici aussi
      var b = bateauFlotte();
      return [b ? libelleChoisi('flotte') : libelleChoisi('coque'), b && b.longueur_m ? '' : libelleChoisi('taille'), T('tirant d’eau {m} m', { m: metres(+form.tirant.value || 0) })].filter(Boolean).join(' · ');
    }
    return libelleChoisi(nom);
  }
  /* L'état de chaque étape : ouverte, faite (repliée sur sa réponse, avec son crayon) ou à venir. Le message d'erreur et le
     bouton suivent l'étape ouverte : « Continuer » tant qu'une autre attend, « Créer mon itinéraire » ensuite. */
  function dessinerEtapes() {
    var attend = ETAPES.filter(function (n) { return !faites[n] && n !== ouverte; }).length;
    ETAPES.forEach(function (nom) {
      var el = blocEtape(nom), ouvert = nom === ouverte, faite = !!faites[nom] && !ouvert, crayon = el.querySelector('[data-etape-ouvrir]');
      el.classList.toggle('i-jalon--ouvert', ouvert);
      el.classList.toggle('i-jalon--fait', faite);
      el.querySelector('[data-etape-corps]').hidden = !ouvert;
      el.querySelector('[data-etape-resume]').textContent = faite ? resume(nom) : '';
      crayon.hidden = !faite; crayon.setAttribute('aria-expanded', String(ouvert));
    });
    racine.querySelector('[data-etape-suite]').hidden = !attend;
    racine.querySelector('[data-creer]').hidden = !!attend;
    if (form.retour.value.trim()) racine.querySelector('[data-retour]').open = true;
  }
  /* `nom` vide : toutes les étapes sont repliées, le bouton « Créer mon itinéraire » ferme le formulaire. */
  function ouvrirEtape(nom, focus) {
    var pied = racine.querySelector('[data-pied]');
    ouverte = nom; erreur('');
    (nom ? blocEtape(nom).querySelector('[data-etape-corps]') : form).appendChild(pied);
    dessinerEtapes();
    if (nom === 'ou' && moteur) portee();
    if (!focus) return;
    var cible = nom ? blocEtape(nom) : pied.querySelector('[data-creer]');   // l'étape, pas son premier champ : le clavier du téléphone ne s'ouvre pas seul
    if (nom) cible.setAttribute('tabindex', '-1');
    try { cible.focus({ preventScroll: true }); } catch (e) { cible.focus(); }
    cible.scrollIntoView({ behavior: calme() ? 'auto' : 'smooth', block: 'nearest' });
  }
  /* « Continuer » : l'étape ouverte se contrôle (le port se choisit dans la liste, le retour suit l'embarquement), se replie
     sur sa réponse et laisse la place à la première qui attend. Chaque étape passée se compte (D078 : où le parcours perd du monde). */
  function continuer() {
    var nom = ouverte, visiter = racine.querySelector('#i-visiter');
    if (!nom) return;
    try {
      if (nom === 'depart') lireDepart({}); else if (nom === 'quand') lireQuand({});
    } catch (e) { erreur(e.message); window.portolea.suivre('itineraire_saisie_invalide', { message: String(e.message).slice(0, 100) }); return; }
    if (nom === 'ou' && visiter.value.trim()) { ajouterVisite(); if (visiter.value.trim()) return; }   // un nom tapé sans « Ajouter » : pris s'il est connu
    if (nom === 'bateau' && !(bateauFlotte() || {}).tirant_m && !(+form.tirant.value >= 0.3 && +form.tirant.value <= 5)) form.tirant.value = tirantEstime();
    faites[nom] = 1;
    if (faites.bateau && faites.barre && faites.style) garderProfil();
    brouillon();
    window.portolea.suivre('itineraire_etape', { etape: nom });
    ouvrirEtape(prochaine(), true);
  }
  /* Un toucher sur l'en-tête : une étape passée se rouvre ; celle qui est ouverte se replie quand plus rien n'attend. */
  function rouvrir(nom) {
    if (nom === ouverte) { if (!prochaine()) ouvrirEtape(null); }
    else if (faites[nom]) ouvrirEtape(nom, true);
  }
  function soumettre() {
    try { demande = lire(); } catch (e) {
      etat('');   // le formulaire revient, même au retour de la connexion
      if (e.etape && e.etape !== ouverte) ouvrirEtape(e.etape);   // la faute se lit dans son étape
      erreur(e.message); window.portolea.suivre('itineraire_saisie_invalide', { message: String(e.message).slice(0, 100) }); return;
    }
    faites.depart = faites.quand = faites.ou = 1;   // le voyage est dit (formulaire, idée de croisière, retour de connexion) : « Modifier ma demande » le montre replié
    ouvrirEtape(prochaine());
    signaux = { changees: [], rythme: demande.style || demande.rythme, enregistre: false };   // le style a remplacé le rythme (D071) : même champ des retours
    brouillon();
    if (!cfg.url) { calculer(); return; }
    if (!session()) { demanderCompte(); return; }
    etat('attente');
    membre().then(function () { calculer(); }, function (e) {
      if (e.message === 'anonyme' || e.statut === 401) { oublier(); demanderCompte(); }
      else if (e.message === 'profil') { memo(CLE_LANCER, '1'); etat(''); bienvenue(); }
      else { etat(''); erreur(T('Connexion à votre compte impossible pour l’instant : réessayez dans un moment.')); }
    });
  }

  /* ---- ce que dit le programme : formalités, avitaillement, à faire ---- */
  function genre(f) {
    return f.embarquement ? 'embarquement' : f.apresNuitEnMer ? 'atterrissage' : f.type === 'navigation' && f.etape.heures > 8 ? 'traversee' : f.type;
  }
  /* Heures d'un bureau le jour où la formalité se fait : « Ouvert 8 h 30-12 h, 13 h-18 h », « Fermé ce jour-là », ou rien sans
     horaires. Sans dates, le programme suppose un embarquement le samedi : le jour est nommé (« Ouvert le dimanche 8 h-12 h 30 »). */
  var JOURS = [T('lundi'), T('mardi'), T('mercredi'), T('jeudi'), T('vendredi'), T('samedi'), T('dimanche')];
  function heuresBureau(c, ms, l) {
    if (!c || !Object.keys(c.h).length || !ms) return '';
    var locale = ms + I.decalage(fuseau(l), ms) * 60000, jour = (new Date(locale).getUTCDay() + 6) % 7, plages = c.h[jour];
    var nomme = programme && programme.datesSupposees ? T('le {jour}', { jour: JOURS[jour] }) + ' ' : '';
    if (!plages || !plages.length) return T('Fermé {quand}.', { quand: (nomme || T('ce jour-là')).trim() });
    return T('Ouvert {quand}{plages}.', { quand: nomme, plages: plages.map(function (p) { return heure(I.hhmm(p[0])) + '-' + heure(I.hhmm(p[1])); }).join(', ') });
  }
  /* Une formalité en une phrase, puis ses précisions : [titre, détail]. */
  function formalite(fo) {
    var l = lieu(fo.lieu), c = D.clearance[fo.lieu], regle = D.formalites[l.p] || {};
    var doute = fo.inconnu ? T('Heures du bureau à confirmer par téléphone.') : fo.fiabilite && fo.fiabilite !== 'officiel' ? T('Heures à confirmer sur place.') : '';
    var ou = fo.bureau ? esc(fo.bureau) + (c && c.a && fo.lieu ? T(', à {distance} du mouillage', { distance: milles(c.a) }) : '') : '', quand, details = [];
    if (fo.type === 'interne') return [T('Formalité du port à l’arrivée'), T('Comptez {duree} au bureau du port.', { duree: duree(fo.duree / 60) })];
    var ouvert = heuresBureau(c, fo.debut, l);
    if (fo.type === 'sortie') {
      if (fo.quand === 'groupee') return [T('Sortie {pays} : déjà faite', { pays: deLe(l.p) }), T('Entrée et sortie se font en une fois pour un court séjour{duree} : à confirmer au bureau en arrivant.', { duree: regle.g ? ' ' + T('({h} h au plus)', { h: regle.g }) : '' })];
      if (fo.quand === 'faite') return [T('Sortie {pays} : déjà faite', { pays: deLe(l.p) }), T('Faite d’avance{bureau} : elle vaut encore au départ{duree}.', { bureau: fo.bureau ? ', ' + esc(fo.bureau) : '', duree: regle.v ? ' (' + regle.v + ' h)' : '' })];
      quand = { avant: T('avant d’appareiller'), veille: T('la veille'), matin: T('le matin, dès l’ouverture') }[fo.quand];
      details.push(T('{ou} : comptez {duree}.', { ou: ou, duree: duree(fo.duree / 60) }));
      if (fo.anticipee) details.push(T('Elle vaut {h} h : le temps d’une dernière nuit au mouillage avant la traversée.', { h: fo.valide }));
      if (ouvert) details.push(ouvert);
      if (c && c.n) details.push(esc(T(c.n)) + '.');
      if (doute) details.push(doute);
      return [T('Sortie {pays} {quand}', { pays: deLe(l.p), quand: quand }), details.join(' ')];
    }
    quand = fo.quand === 'arrivee' ? T('à l’arrivée') : fo.quand === 'retour' ? T('au port de retour, le matin de la restitution') : T('le lendemain matin, dès l’ouverture');
    details.push(T('{ou} : comptez {duree}{heure}.', { ou: ou, duree: duree(fo.duree / 60), heure: fo.debut ? T(', vers {heure}', { heure: heure(heureLocale(fo.debut, l)) }) : '' }));
    if (ouvert) details.push(ouvert);
    if (c && c.n) details.push(esc(T(c.n)) + '.');
    if (fo.declaration) details.push(esc(T(fo.declaration)) + (fo.preavis && !/avant/.test(fo.declaration) ? ' ' + T('({h} h avant)', { h: fo.preavis }) : '') + '.');
    if (regle.frais) details.push(T('Frais : {frais}.', { frais: esc(T(regle.frais)) }));
    if (doute) details.push(doute);
    return [T('Entrée {pays} {quand}', { pays: auLa(l.p), quand: quand }), details.join(' ')];
  }
  /* « de la Martinique », « de Sainte-Lucie » ; « à la Martinique », « à Sainte-Lucie ». */
  function deLe(code) { return nomLocal(code) || de(avecArticle(code)); }   // hors français, la préposition est dans la phrase traduite
  function auLa(code) { return nomLocal(code) || a(avecArticle(code)); }
  /* ---- traversées de plusieurs jours : une journée de départ (nuit_en_mer), des journées au large (en_mer), l'atterrissage ---- */
  /* La traversée dont la journée x fait partie : le rang de sa journée de départ, sinon -1. */
  function passage(x) {
    var jours = programme.jours, f = jours[x];
    if (!f || !(f.type === 'nuit_en_mer' || f.type === 'en_mer' || f.apresNuitEnMer)) return -1;
    while (x > 0 && jours[x].type !== 'nuit_en_mer') x--;
    return jours[x].type === 'nuit_en_mer' ? x : -1;
  }
  function route(f) { return [[lieu(f.de).lo, lieu(f.de).la]].concat(f.etape.trace, [[lieu(f.vers).lo, lieu(f.vers).la]]); }
  function minuit(x, l) { var t = Date.parse(programme.jours[x].date + 'T00:00:00Z'); return t - I.decalage(fuseau(l), t) * 60000; }
  /* Part d'une traversée faite au début et à la fin de la journée x (de 0 à 1), d'après ses heures de départ et d'arrivée. */
  function avancement(m, x) {
    var t = minuit(x, lieu(m.de)), part = function (q) { return Math.min(1, Math.max(0, (q - m.depart) / (m.arrivee - m.depart))); };
    return [part(t), part(t + 86400000)];
  }
  /* Le point d'une route à la part t de sa longueur, et le cap qu'on y suit : [longitude, latitude, cap en degrés ou null]. */
  function pointSur(c, t) {
    var longs = [], total = 0, i, d;
    for (i = 1; i < c.length; i++) { d = Math.hypot((c[i][0] - c[i - 1][0]) * Math.cos(c[i][1] * Math.PI / 180), c[i][1] - c[i - 1][1]); longs.push(d); total += d; }
    if (!total) return [c[0][0], c[0][1], null];
    var reste = total * Math.min(1, Math.max(0, t));
    for (i = 0; i < longs.length - 1 && reste > longs[i]; i++) reste -= longs[i];
    var p = c[i], q = c[i + 1], k = longs[i] ? reste / longs[i] : 0;
    return [p[0] + (q[0] - p[0]) * k, p[1] + (q[1] - p[1]) * k, longs[i] ? Math.atan2((q[0] - p[0]) * Math.cos(p[1] * Math.PI / 180), q[1] - p[1]) * 180 / Math.PI : null];
  }
  /* Les formalités d'arrivée d'une journée : les siennes ; en traversée, elles se font le jour de l'atterrissage. */
  function entrees(x) {
    var f = programme.jours[x];
    if (!f || f.type === 'nuit_en_mer' || f.type === 'en_mer') return [];
    if (f.apresNuitEnMer && passage(x) >= 0) f = programme.jours[passage(x)];
    return (f.formalites || []).filter(function (fo) { return fo.type !== 'sortie'; });
  }
  /* Le jour (AAAA-MM-JJ) où débute une formalité, à l'heure de son bureau. */
  function jourDe(fo) { return new Date(fo.debut + I.decalage(fuseau(lieu(fo.lieu)), fo.debut) * 60000).toISOString().slice(0, 10); }
  /* La sortie portée par la journée x se fait-elle la veille ? Dite telle par le moteur, ou « avant d'appareiller » quand le
     bureau n'ouvre pas à temps le matin du départ (embarquement à midi, clearance l'après-midi, pont de 8 h 30 le lendemain). */
  function sortieLaVeille(fo, x) {
    return fo.type === 'sortie' && (fo.quand === 'veille' || (fo.quand === 'avant' && !!fo.debut && jourDe(fo) < programme.jours[x].date));
  }
  function pourDemain(fo) { return formalite(fo)[0].replace(T('la veille'), T('pour demain')).replace(T('avant d’appareiller'), T('pour demain')); }
  /* Une entrée remise au lendemain parce que les heures du bureau sont inconnues : on s'y présente quand même en arrivant. */
  function desLArrivee(fo) { return formalite(fo)[0].replace(T('le lendemain matin, dès l’ouverture'), T('dès l’arrivée, sinon demain matin')); }
  /* Les formalités à faire dans la journée x, dans l'ordre, chacune avec son titre : l'entrée remise à ce matin, la sortie
     avant d'appareiller, l'entrée ou la formalité du port à l'arrivée, la sortie préparée pour demain. Chacune le jour où l'on
     va au bureau. */
  function clearances(x) {
    var jours = programme.jours, demain = jours[x + 1], liste = [];
    entrees(x - 1).forEach(function (fo) { if (fo.type === 'entree' && fo.quand === 'lendemain') liste.push([fo, formalite(fo)[0].replace(T('le lendemain matin'), T('ce matin'))]); });
    (jours[x].formalites || []).forEach(function (fo) {
      if (fo.type === 'sortie' && (fo.quand === 'matin' || fo.quand === 'avant') && !sortieLaVeille(fo, x)) liste.push([fo, formalite(fo)[0]]);
    });
    entrees(x).forEach(function (fo) {
      if (fo.type === 'interne' || fo.quand === 'arrivee') liste.push([fo, formalite(fo)[0]]);
      else if (fo.inconnu) liste.push([fo, desLArrivee(fo)]);
    });
    ((demain && demain.formalites) || []).forEach(function (fo) { if (sortieLaVeille(fo, x + 1)) liste.push([fo, pourDemain(fo)]); });
    return liste;
  }
  /* D099 : les formulaires en ligne du pays (et du bureau qui a le sien), obligatoires d'abord, puis Bateau et équipage. */
  function formulairesEnLigne(l, c) {
    var liste = (D.formulaires || []).filter(function (f) { return f.p === l.p && (!f.b || (c && f.b === c.b)); })
      .sort(function (a, b) { return b.s - a.s; });
    if (!liste.length) return '';
    return '<div class="i-formulaires"><p class="i-formulaires__titre">' + T('Formulaires en ligne') + '</p><ul>' + liste.map(function (f) {
      return '<li><a class="n-btn n-btn--secondaire" href="' + esc(f.u) + '" target="_blank" rel="noopener nofollow">' + esc(f.n) + ico('external-link') + '</a>'
        + '<span>' + (f.s ? T('Obligatoire') : T('Conseillé')) + (f.o ? '' : ' · ' + T('service privé')) + '</span></li>';
    }).join('') + '</ul><p class="i-formulaires__papiers">' + ico('ship-wheel') + '<span><a href="/' + LANGUE.slice(0, 2) + '/compte/#papiers">' + T('Préparer mes papiers') + '</a> '
      + T('une fois pour toutes : fichier SailClear et liste d’équipage, gardés sur votre appareil.') + '</span></p></div>';
  }
  /* Clearance : où elle se fait, quand, en combien de temps, ce qu'il faut savoir. Le fil de la journée la replace à son heure. */
  function blocClearance(x) {
    var liste = clearances(x);
    if (!liste.length) return '';
    return '<section class="i-bloc i-bloc--clearance"><h4 class="i-bloc__titre">' + ico('stamp') + T('Clearance') + ' <span>' + T('à faire ce jour-là') + '</span></h4><ul class="i-clearances">' + liste.map(function (t) {
      var fo = t[0], l = lieu(fo.lieu), c = D.clearance[fo.lieu], regle = D.formalites[l.p] || {}, savoir = [];
      // Entrée d'un bureau aux heures inconnues, prévue demain matin : la carte est là dès le jour de l'arrivée.
      var quand = fo.debut && jourDe(fo) > programme.jours[x].date
        ? T('Heures du bureau inconnues : présentez-vous dès l’arrivée ; s’il est fermé, la formalité se fera demain matin, vers {heure}.', { heure: heure(heureLocale(fo.debut, l)) })
        : [fo.debut ? T('Vers {heure}.', { heure: heure(heureLocale(fo.debut, l)) }) : '', heuresBureau(c, fo.debut, l),
           fo.inconnu ? T('Heures du bureau à confirmer par téléphone.') : fo.fiabilite && fo.fiabilite !== 'officiel' ? T('Heures à confirmer sur place.') : ''].filter(Boolean).join(' ');
      if (fo.anticipee) savoir.push(T('Elle vaut {h} h : le temps d’une dernière nuit au mouillage avant la traversée.', { h: fo.valide }));
      if (c && c.n) savoir.push(esc(T(c.n)) + '.');
      if (fo.declaration) savoir.push(esc(T(fo.declaration)) + (fo.preavis && !/avant/.test(fo.declaration) ? ' ' + T('({h} h avant)', { h: fo.preavis }) : '') + '.');
      if (fo.type === 'entree' && regle.frais) savoir.push(T('Frais : {frais}.', { frais: esc(T(regle.frais)) }));
      return '<li class="i-clearance"><strong>' + t[1] + '</strong><dl>'
        + [[T('Où'), esc(fo.bureau || T('Bureau du port')) + (c && c.a ? T(', à {distance} du mouillage', { distance: milles(c.a) }) : '') + '.'], [T('Quand'), quand], [T('Durée'), T('Comptez {duree}.', { duree: duree(fo.duree / 60) })], [T('À savoir'), savoir.join(' ')]]
          .filter(function (q) { return q[1]; }).map(function (q) { return '<div><dt>' + q[0] + '</dt><dd>' + q[1] + '</dd></div>'; }).join('') + '</dl>'
        + formulairesEnLigne(l, c) + '</li>';
    }).join('') + '</ul></section>';
  }
  /* Ce qu'on trouve à l'escale : la table d'avitaillement du port quand elle existe, sinon les services de la fiche. */
  function vivres(cle) {
    var l = lieu(cle), port = l.ap && F.ports[l.ap], fi = fiche(cle), sv = fi.sv || [];
    if (port) {
      return { port: port, loin: l.ad || 0, niveau: l.av, noms: port.s.filter(function (s) { return s[0] !== 'rien'; }).map(function (s) { return s[0]; }) };
    }
    var y = function (c) { return sv.indexOf(c) >= 0; }, po = fi.po || '';
    return { port: null, loin: 0, niveau: [y('supermarche') ? 2 : y('boulangerie') || y('marche') ? 1 : l.t === 'p' ? 1 : 0, +(y('eau_quai') || po.charAt(2) === '1'), +(y('gazole') || po.charAt(1) === '1')],
             noms: sv.filter(function (c) { return ['supermarche', 'boulangerie', 'marche', 'glace', 'eau_quai', 'eau_bidons', 'gazole', 'essence', 'laverie', 'gaz'].indexOf(c) >= 0; }) };
  }
  /* Le mot du jour sur les vivres et l'eau : ce qu'il faut faire ici, vu la suite du programme. */
  function conseilVivres(f, x) {
    var v = f.avit, suite = programme.jours.slice(x + 1).filter(function (g) { return g.nuit; }), phrases = [];
    if (!v) return '';
    var prochain = function (cle) { var g = suite.filter(function (h) { return h.avit && h.avit[cle]; })[0]; return g ? court(g.nuit) : null; };
    if (v.ici && v.sans >= 2) phrases.push(T('Dernières courses avant {duree} sans commerce.', { duree: pluriel(v.sans, T('nuit'), T('nuits')) }));
    if (v.eau && v.sansEau >= 3) phrases.push(T('Dernier point d’eau avant {duree} : faites le plein.', { duree: pluriel(v.sansEau, T('nuit'), T('nuits')) }));
    if (!v.ici && prochain('ici')) phrases.push(T('Prochains commerces : {lieu}.', { lieu: esc(prochain('ici')) }));
    if (!v.eau && v.ici && prochain('eau')) phrases.push(T('Pas d’eau ici ; prochain point d’eau : {lieu}.', { lieu: esc(prochain('eau')) }));
    return phrases.join(' ');
  }
  function service(s) {
    return esc(s[1]) + (s[2] ? ' (' + esc(s[2]) + ')' : '') + (s[3] ? T(', à commander {quand}', { quand: esc(s[3]) }) : '') + (s[4] === 2 ? ' <em class="i-doute">' + T('à confirmer') + '</em>' : '');
  }
  /* Courses livrées au bateau ou drive : une ligne par service, avec ce qu'il faut en savoir et l'adresse où commander (le
     site du service lui-même, sans lien d'affiliation). */
  function commandes(port) { return port ? port.s.filter(function (s) { return s[0] === 'livraison' || s[0] === 'drive'; }) : []; }
  function commande(s) {
    return '<li>' + ico(SERVICES[s[0]][1]) + '<span><strong>' + SERVICES[s[0]][0] + '</strong> ' + service(s) + (s[5] ? '. ' + esc(s[5]) + '.' : '')
      + (s[6] ? ' <a class="i-lien" href="https://' + esc(s[6]) + '" target="_blank" rel="noopener nofollow">' + T('Voir le site') + ico('external-link') + '</a>' : '') + '</span></li>';
  }
  function listeServices(port) {
    var par = {}, ordre = [];
    port.s.forEach(function (s) { if (!par[s[0]]) { par[s[0]] = []; ordre.push(s[0]); } par[s[0]].push(s); });
    return '<ul class="i-services">' + ordre.map(function (t) {
      if (t === 'livraison' || t === 'drive') return par[t].map(commande).join('');
      return '<li>' + ico(SERVICES[t][1]) + '<span><strong>' + SERVICES[t][0] + '</strong> ' + par[t].map(service).filter(function (t2) { return t2.trim(); }).join(pointVirgule()) + '</span></li>';
    }).join('') + '</ul>';
  }
  function blocVivres(f, x) {
    var v = vivres(f.nuit), n = v.niveau || [0, 0, 0], titre, texte = [];
    var quoi = [n[0] >= 2 ? T('vivres') : n[0] === 1 ? T('dépannage') : '', n[1] ? T('eau') : '', n[2] ? T('carburant') : ''].filter(Boolean);
    titre = quoi.length ? capitale(enumere(quoi)) + ' ' + (v.loin ? T('à {distance}', { distance: milles(v.loin) }) : T('sur place')) + (v.port ? '' : T(', à confirmer')) : T('Rien sur place');
    if (v.port && v.port.t) texte.push(esc(v.port.t));
    else if (!quoi.length) texte.push(T('Ni commerce, ni eau, ni carburant connus ici : on vit sur les réserves du bord.'));
    var conseil = conseilVivres(f, x);
    if (conseil) texte.push('<strong>' + conseil + '</strong>');
    return '<section class="i-bloc i-bloc--vivres"><h4 class="i-bloc__titre">' + ico('shopping-basket') + T('Avitaillement') + ' <span>' + esc(titre) + '</span></h4>'
      + (texte.length ? '<p>' + texte.join(' ') + '</p>' : '')
      + (v.port && v.port.s.length ? '<details class="i-plus" data-services="' + esc(lieu(f.nuit).ap) + '"><summary>' + (v.loin ? T('Commerces et services {lieu}', { lieu: esc(de(v.port.n)) }) : T('Commerces et services')) + '</summary>'
        + listeServices(v.port) + '</details>' : '') + '</section>';
  }
  /* À faire sur place : activités, atouts de nature, à voir ; l'agenda du mois s'y ajoute quand il est chargé. « À voir » ne
     garde que ce qui porte un nom (« Site historique : Fort Hamilton ») : un genre seul (« Point de vue ») n'apprend rien. */
  function blocFaire(cle, x) {
    var fi = fiche(cle), lib = F.lib, h = '';
    var atouts = Object.keys(fi.cv || {}).map(function (c) { return (NATURE[c] || {})[fi.cv[c]]; }).filter(Boolean);
    var puces = (fi.ac || []).filter(function (c) { return lib.ac[c]; }).map(function (c) { return '<li>' + ico(lib.ac[c][1]) + esc(c === 'observation' && lieu(cle).bs ? T('Nature et faune') : lib.ac[c][0]) + '</li>'; })   // D116 : « oiseaux, tortues, mangrove » est antillais
      .concat(atouts.map(function (t) { return '<li>' + ico('star') + esc(t) + '</li>'; }));
    var voir = (fi.vo || []).filter(function (v) { return v.indexOf(':') > 0; }).map(function (v) { return v.replace(/ \(\d+\)/, ''); });
    if (puces.length) h += '<ul class="i-puces">' + puces.join('') + '</ul>';
    if (voir.length) h += '<p class="i-voir">' + ico('binoculars') + '<span>' + T('À voir : {liste}.', { liste: voir.map(esc).join(pointVirgule()) }) + ' <em class="i-doute">' + T('À confirmer sur place.') + '</em></span></p>';
    h += '<div data-agenda="' + x + '"></div>';
    return '<section class="i-bloc i-bloc--faire"' + (puces.length || voir.length ? '' : ' data-vide hidden') + '><h4 class="i-bloc__titre">' + ico('compass') + T('À faire sur place') + '</h4>' + h + '</section>';
  }
  /* À terre : la vie à terre de la fiche (services, balades, adresses), sous son propre titre. */
  function blocTerre(cle) {
    var te = fiche(cle).te;
    return te ? '<section class="i-bloc i-bloc--terre"><h4 class="i-bloc__titre">' + ico('footprints') + T('À terre') + '</h4><p>' + esc(te) + '</p></section>' : '';
  }
  function blocMouillage(cle, rouleuse) {
    var l = lieu(cle), fi = fiche(cle), faits = [], c = D.clearance[cle];
    // Pays dont la fiche classe tous les mouillages d'entrée « de jour » (roulis) : on y dort quand même, au port d'entrée pour la
    // clearance (« entree »), ou ailleurs dans le pays (« pays »).
    if (rouleuse === 'pays') faits.push(['moon', T('Nuit souvent rouleuse : la fiche classe ce mouillage « de jour », comme tous les ports d’entrée {pays} ; on y dort quand même, car seul le roulis lui vaut ce classement.', { pays: deLe(l.p) })]);
    else if (rouleuse) faits.push(['moon', T('Nuit souvent rouleuse : la fiche classe ce mouillage « de jour ». On y dort pour la clearance, c’est le port d’entrée {pays}.', { pays: deLe(l.p) })]);
    if (fi.am) faits.push([l.t === 'm' ? 'anchor' : 'ship', fi.am]);
    if (fi.fd) faits.push(['waves', T('Fond : {fond}', { fond: fi.fd.charAt(0).toLowerCase() + fi.fd.slice(1) })]);
    if (fi.px) faits.push(['coins', fi.px]);
    if (fi.po) faits.push(['droplets', [T('Essence'), T('Gazole'), T('Eau'), T('Douches'), T('Toilettes')].filter(function (s, n) { return fi.po.charAt(n) === '1'; }).join(', ')]);
    if (fi.vhf) faits.push(['radio', 'VHF ' + fi.vhf.join(', ')]);
    if (l.st === 'bouees' || l.st === 'restreint') faits.push(['shield', l.st === 'bouees' ? T('Bouées obligatoires') : T('Zone réglementée')]);
    if (c && !(programme.formalites || []).some(function (fo) { return fo.lieu === cle; })) faits.push(['stamp', (c.en === 0 ? T('Clearance de sortie possible') : T('Clearance possible')) + ' ' + (c.a ? T('à {distance}', { distance: milles(c.a) }) : T('sur place'))]);
    faits = faits.filter(function (t) { return t[1]; });
    if (!fi.tx && !faits.length && !l.u) return '';
    return '<section class="i-bloc i-bloc--mouillage"><h4 class="i-bloc__titre">' + ico(l.t === 'm' ? 'anchor' : 'ship') + (l.t === 'm' ? T('Le mouillage') : T('Le port'))
      + (fi.rg && fi.rg[3] ? ' <span class="n-badge n-badge--top">' + ico('star') + (fi.rg[3] === 2 ? T('Top champ de bouées') : T('Top mouillage')) + '</span>' : '') + '</h4>'
      + (fi.tx ? '<p>' + esc(fi.tx) + '</p>' : '')
      + (faits.length ? '<ul class="i-faits">' + faits.map(function (t) { return '<li>' + ico(t[0]) + '<span>' + esc(t[1]) + '</span></li>'; }).join('') + '</ul>' : '')
      + lienFiche(cle) + '</section>';
  }
  /* Le lien vers la fiche de l'escale : sous le mouillage d'une nuit, et seul le dernier jour quand il n'a pas de nuit (recette du 30/12). */
  function lienFiche(cle) {
    var l = lieu(cle);
    return l && l.u ? '<p><a class="i-lien" href="' + esc(l.u) + '" target="_blank" rel="noopener">' + T('La fiche complète {lieu}', { lieu: esc(de(court(cle))) }) + ico('chevron-right') + '</a></p>' : '';
  }
  function blocVideos(cle) {
    var vi = fiche(cle).vi;
    if (!vi) return '';
    return '<section class="i-bloc i-bloc--videos"><h4 class="i-bloc__titre">' + ico('play') + T('En vidéo') + '</h4><ul class="i-films">' + vi.map(function (v) {
      var url = v[1] ? 'https://www.youtube.com/shorts/' + v[0] : 'https://www.youtube.com/watch?v=' + v[0];
      return '<li class="l-video' + (v[1] ? ' l-video--court' : '') + '"><a class="l-video__lien" href="' + esc(url) + '" data-video="' + esc(v[0]) + '" data-titre="' + esc(v[3]) + '" target="_blank" rel="noopener" '
        + 'aria-label="' + esc(T('Lire la vidéo « {titre} »', { titre: v[3] })) + '"><img src="https://i.ytimg.com/vi/' + esc(v[0]) + '/hqdefault.jpg" width="480" height="360" alt="" loading="lazy" decoding="async">'
        + '<span class="l-video__lecture">' + ico('play') + '</span><span class="l-video__duree">' + Math.floor(v[2] / 60) + ':' + ('0' + v[2] % 60).slice(-2) + '</span></a>'
        + '<p class="l-video__titre"' + (v[5] !== LANGUE ? ' lang="' + esc(v[5]) + '"' : '') + '>' + esc(v[3]) + '</p><p class="l-video__source">' + esc(v[4]) + '</p></li>';
    }).join('') + '</ul></section>';
  }
  /* La vidéo d'une escale s'ouvre et démarre en fenêtre, comme sur les fiches (lieu.js) : plein écran sur téléphone, où le
     retour la ferme ; la croix, Échap ou le fond aussi. Fermée, elle s'arrête. Sans <dialog>, le lien ouvre YouTube. */
  var fenetre = null, empile = false;
  function video(lien) {
    if (!fenetre) {
      fenetre = document.createElement('dialog');
      fenetre.className = 'l-lecteur'; fenetre.setAttribute('aria-labelledby', 'i-lecteur-titre');
      fenetre.innerHTML = '<div class="l-lecteur__tete"><p class="l-lecteur__titre" id="i-lecteur-titre"></p><button class="l-lecteur__fermer" type="button" data-lecteur-fermer aria-label="' + esc(T('Fermer la vidéo')) + '">'
        + ico('x') + '</button></div><div class="l-lecteur__cadre"></div>';
      racine.appendChild(fenetre);
      fenetre.addEventListener('click', function (e) { if (e.target === fenetre || e.target.closest('[data-lecteur-fermer]')) fenetre.close(); });
      fenetre.addEventListener('close', function () {
        fenetre.querySelector('.l-lecteur__cadre').innerHTML = '';   // arrête la lecture
        document.documentElement.classList.remove('s-sans-defilement');
        if (empile) { empile = false; history.back(); }
      });
      window.addEventListener('popstate', function () { empile = false; if (fenetre.open) fenetre.close(); });
    }
    var cadre = fenetre.querySelector('.l-lecteur__cadre'), titre = lien.getAttribute('data-titre');
    cadre.innerHTML = '<iframe src="https://www.youtube-nocookie.com/embed/' + encodeURIComponent(lien.getAttribute('data-video'))
      + '?autoplay=1&playsinline=1&rel=0" allow="autoplay; encrypted-media; picture-in-picture; fullscreen" allowfullscreen></iframe>';
    cadre.firstChild.title = fenetre.querySelector('.l-lecteur__titre').textContent = titre;
    fenetre.classList.toggle('l-lecteur--court', !!lien.closest('.l-video--court'));
    fenetre.showModal();
    document.documentElement.classList.add('s-sans-defilement');
    history.pushState(null, '');
    empile = true;
  }
  function calcul(e) {
    var v = programme.vitesses, parts = [];
    parts.push(milles(e.nm) + (e.parcouru > e.nm + 0.3 ? T(', {distance} en tirant des bords', { distance: nombre(e.parcouru) }) : '') + T(', à {vitesse} nœuds de moyenne vers le but', { vitesse: nombre(e.vitesse) }));
    parts.push(T('soit {duree}, plus {marge} % de marge et 30 min de manœuvres', { duree: duree(e.brut), marge: Math.round(e.marge * 100) }));
    var detail = [];
    if (e.partMoteur > 0.05) detail.push(T('{part} % au moteur ({vitesse} nœuds)', { part: Math.round(e.partMoteur * 100), vitesse: nombre(v.moteur) }));
    if (e.expose > 0.05) detail.push(T('{part} % dans la mer du large', { part: Math.round(e.expose * 100) }));
    if (e.devente > 0.05) detail.push(T('{part} % sous le vent d’une île', { part: Math.round(e.devente * 100) }));
    return parts.join(', ') + ' : ' + duree(e.heures) + '.' + (detail.length ? ' ' + detail.join(', ') + '.' : '')
      + ' ' + T('Vent moyen de la saison : {secteur}, {force} nœuds.', { secteur: secteur(e.vent.dir), force: nombre(e.vent.force, 0) });
  }

  /* ---- rendu d'une journée ---- */
  /* Le genre d'une journée, dit : « Navigation », « Traversée, 4 nuits en mer », « En mer, jour 2 ». */
  function libelle(f) {
    var g = genre(f);
    return g === 'nuit_en_mer' && f.nuitsEnMer > 1 ? T('Traversée, {n} nuits en mer', { n: f.nuitsEnMer }) : g === 'en_mer' ? T('En mer, jour {n}', { n: f.jourDeMer }) : TYPES[g];
  }
  function vue(f, x, cle) {
    var g = genre(f), nom = court(cle), large = g === 'en_mer' || (g === 'nuit_en_mer' && f.nuitsEnMer > 1), p = large ? null : photoDe(cle);   // au large : la route, pas la photo du but
    var etiquette = '<p class="i-jour__etiquettes"><span class="i-jour__num">' + T('Jour {n}', { n: x + 1 }) + '</span><span class="i-jour__genre">' + ico(ICONES[g]) + libelle(f) + '</span></p>';
    if (!p) return '<div class="i-jour__vue i-jour__vue--planche" data-planche="' + x + '">' + plancheJour(x) + etiquette + '</div>';
    var tailles = '(min-width: 1100px) 660px, 100vw', alt = (p.de ? court(p.de) : nom) + ', ' + ile(lieu(cle));
    if (p.toutes.length < 2) return '<figure class="i-jour__vue">' + image(p.photo, tailles, alt) + etiquette
      + '<figcaption class="l-photo__credit">' + (p.de ? T('{lieu}, tout près.', { lieu: esc(court(p.de)) }) + ' ' : '') + credit(p.photo) + '</figcaption></figure>';
    // Plusieurs photos : la galerie des fiches (défilement natif, boutons, compteur). Les suivantes attendent le premier geste.
    return '<figure class="i-jour__vue l-galerie"><ul class="l-galerie__defile" tabindex="0" aria-label="' + esc(T('Photos {lieu}', { lieu: de(nom) })) + '">' + p.toutes.map(function (ph, i) {
      var img = image(ph, tailles, alt);
      return '<li class="l-photo">' + (i ? img.replace(' src=', ' data-src=').replace(' srcset=', ' data-srcset=') : img) + '<p class="l-photo__credit">' + credit(ph) + '</p></li>';
    }).join('') + '</ul>' + etiquette + '<div class="l-galerie__nav"><button class="l-galerie__prec" type="button" aria-label="' + esc(T('Photo précédente')) + '" disabled>' + ico('chevron-right') + '</button>'
      + '<span class="l-galerie__compte">1 / ' + p.toutes.length + '</span><button class="l-galerie__suiv" type="button" aria-label="' + esc(T('Photo suivante')) + '">' + ico('chevron-right') + '</button></div></figure>';
  }
  function troisFaits(faits) {
    return '<ul class="i-etape">' + faits.map(function (t) {
      return '<li>' + ico(t[0]) + '<span class="i-etape__nom">' + t[1] + '</span><strong>' + t[2] + '</strong>' + (t[3] ? '<span class="i-etape__plus">' + t[3] + '</span>' : '') + '</li>';
    }).join('') + '</ul>';
  }
  function etapeDe(f, x) {
    var e = f.etape, faits = [], marge = f.coucher && f.type === 'navigation' ? (f.coucher - f.arrivee) / 3600000 : null;
    faits.push(['route', T('Distance'), milles(e.nm, e.nm < 10 ? 1 : 0), ALLURES[e.allure]]);
    faits.push(['clock', T('En mer'), enJours(e.heures), e.partMoteur > 0.3 ? T('{part} % au moteur', { part: Math.round(e.partMoteur * 100) }) : T('à la voile')]);
    faits.push(['anchor', T('Arrivée'), heure(f.arriveeLocal), f.type === 'nuit_en_mer' ? atterrissage(f, x) : marge != null ? T('{duree} avant la nuit', { duree: duree(marge) }) : '']);
    return troisFaits(faits);
  }
  /* Un mouillage dont l'approche n'est pas notée facile : après une traversée, le moteur n'y atterrit pas avant le soleil haut. */
  function soleilHaut(l) { return l.t === 'm' && !((l.cr || {}).approche >= 7); }
  /* Le jour où finit une étape partie pour la nuit : « le lendemain matin », « le jour 6 ». */
  function atterrissage(f, x) {
    var k = f.nuitsEnMer || 1;
    return k > 1 ? T('le jour {n}', { n: x + k + 1 }) : +f.arriveeLocal.slice(0, 2) < 12 ? T('le lendemain matin') : T('le lendemain');
  }
  /* Une journée entière au large : où en est la traversée ce soir-là, d'après ses heures de départ et d'arrivée. */
  function auLarge(f, x) {
    var d = passage(x), m = programme.jours[d], total = Math.round(m.etape.nm), fait = Math.round(m.etape.nm * avancement(m, x)[1]);
    return troisFaits([['route', T('Parcouru'), milles(fait, 0), T('ce soir, sur {total}', { total: total })], ['waves', T('Reste'), milles(total - fait, 0), ''],
                       ['anchor', T('Arrivée'), heure(m.arriveeLocal), T('le jour {n}', { n: d + m.nuitsEnMer + 1 })]])
      + '<p>' + T('Journée entière au large, sans escale : quarts, veille permanente, un point météo chaque jour.') + '</p>';
  }
  /* L'accroche de l'île : dite à la première nuit qu'on y passe (ou de son archipel, de son pays, quand l'île n'en a pas). */
  function accroche(cle, x) {
    var l = lieu(cle), morceaux = l.z.split('/'), deja = programme.jours.slice(0, x).filter(function (g) { return g.nuit; }).map(function (g) { return lieu(g.nuit).z; });
    for (var n = morceaux.length; n >= 1; n--) {
      var z = morceaux.slice(0, n).join('/'), t = F.zones[z];
      if (!t || !t.a) continue;
      if (deja.some(function (d) { return d === z || d.indexOf(z + '/') === 0; })) return '';
      var nuits = programme.jours.filter(function (g) { return g.nuit && (lieu(g.nuit).z === z || lieu(g.nuit).z.indexOf(z + '/') === 0); }).length;
      return '<div class="i-chapitre"><p class="i-chapitre__nom">' + drapeau(l.p) + '<strong>' + esc(nomZone(z)) + '</strong><span>' + T('{duree} ici', { duree: pluriel(nuits, T('nuit'), T('nuits')) }) + '</span></p><p>' + esc(t.a) + '</p></div>';
    }
    return '';
  }
  /* Le fil de la journée, heure par heure : formalités à leur place (celles d'hier à finir, celles de demain à préparer),
     appareillage, ponts, pause, arrivée, coucher du soleil. */
  function fil(f, x) {
    var e = f.etape, pas = [], jours = programme.jours, demain = jours[x + 1], dernier = x === jours.length - 1;
    var mer = f.apresNuitEnMer && passage(x) >= 0 ? jours[passage(x)] : null, nuitsMer = f.nuitsEnMer || 1;
    var ajouter = function (h, icone, titre, detail, classe) { pas.push({ h: h, i: icone, t: titre, d: detail || '', c: classe || '' }); };
    // Une formalité qui a sa carte « Clearance » ce jour-là ne redit ici que le bureau ; les autres (faite la veille, groupée) s'expliquent.
    var cartes = clearances(x).map(function (t) { return t[0]; });
    var officiel = function (fo, h, court_, titre) {
      var texte = formalite(fo);
      ajouter(h, 'stamp', titre || texte[0], court_ ? '' : cartes.indexOf(fo) >= 0 && fo.bureau ? esc(fo.bureau) + '.' : texte[1], 'formalite');
    };
    var aHeure = function (fo) { return fo.debut ? heure(heureLocale(fo.debut, lieu(fo.lieu))) : ''; };
    entrees(x - 1).forEach(function (fo) {   // l'entrée remise à ce matin : dite « ce matin », pas « le lendemain matin »
      if (fo.type === 'entree' && fo.quand === 'lendemain') officiel(fo, aHeure(fo), false, formalite(fo)[0].replace(T('le lendemain matin'), T('ce matin')));
      if (fo.type === 'entree' && fo.quand === 'retour') officiel(fo, aHeure(fo), false, formalite(fo)[0]);   // l'attestation visée au port, à la restitution (D147)
    });
    (f.formalites || []).forEach(function (fo) {
      if (fo.type !== 'sortie') return;
      if (sortieLaVeille(fo, x)) officiel(fo, '', true, formalite(fo)[0].replace(T('avant d’appareiller'), T('la veille')));   // dite en détail hier
      else if (fo.quand === 'matin') officiel(fo, aHeure(fo));
      else if (fo.quand === 'avant') officiel(fo, T('Avant'));
      else officiel(fo, '');   // groupée ou déjà faite : un rappel
    });
    if (e) {
      var marge = f.coucher && f.type === 'navigation' ? (f.coucher - f.arrivee) / 3600000 : null;
      ajouter(heure(f.departLocal), ICONES[genre(f)], f.aube ? T('Appareillage, au lever du soleil') : T('Appareillage'),
        T('{distance} {allure}, {duree} de mer. Vent moyen de la saison : {secteur}, {force} nœuds.', { distance: capitale(milles(e.nm, e.nm < 10 ? 1 : 0)), allure: ALLURES[e.allure], duree: enJours(e.heures), secteur: secteur(e.vent.dir), force: nombre(e.vent.force, 0) }));
      (f.marees || []).forEach(function (m) { if (m.sens === 'sortie') ajouter(m.debut ? heure(m.debut) + '–' + heure(m.fin) : '', 'waves', esc(nomLieu(m.lieu, true)), texteMaree(m)); });
      (f.ponts || []).forEach(function (p) { if (p.sens === 'sortie') ajouter(heure(heureLocale(p.heure, lieu(f.de))), 'flag', esc(p.nom), T('Ouverture du pont : on sort avec elle.')); });
      if (f.etape && f.etape.courant) ajouter(T('En route'), 'compass', T('Courant'), texteCourant(f.etape.courant));
      ((f.etape && f.etape.avisCourant) || []).forEach(function (c) { ajouter(T('En route'), 'compass', T('Courant'), texteAvisCourant(c)); });
      if (f.pause) ajouter(T('En route'), 'utensils', T('Pause déjeuner à {lieu}', { lieu: nomLieu(f.pause.lieu, true) }), T('Deux heures au mouillage, sur la route.'));
      (f.marees || []).forEach(function (m) { if (m.sens === 'entree') ajouter(m.debut ? heure(m.debut) + '–' + heure(m.fin) : '', 'waves', esc(nomLieu(m.lieu, true)), texteMaree(m)); });
      (f.ponts || []).forEach(function (p) { if (p.sens === 'entree') ajouter(heure(heureLocale(p.heure, lieu(f.vers))), 'flag', esc(p.nom), T('Ouverture du pont : on entre avec elle.')); });
      // En traversée, l'arrivée se dit le jour où elle a lieu ; une route que le calcul fait au moteur sur plus d'un jour : le carburant.
      if (f.type === 'nuit_en_mer') ajouter('', 'moon', T('{duree} en mer', { duree: capitale(pluriel(nuitsMer, T('nuit'), T('nuits'))) }), T('Quarts et veille permanente. Atterrissage de jour {lieu}', { lieu: esc(a(court(f.vers))) })
        + T(', {quand} vers {heure}.', { quand: atterrissage(f, x), heure: heure(f.arriveeLocal) })
        + (e.heures <= 24 ? '' : !programme.vitesses.voile ? ' ' + T('Toute la traversée au moteur : vérifiez l’autonomie en carburant, avec une marge.')
          : e.partMoteur > 0.5 ? ' ' + T('Route face au vent, comptée au moteur : vérifiez l’autonomie en carburant, ou prévoyez plus long à la voile.') : '')
        + (soleilHaut(lieu(f.vers)) && +f.arriveeLocal.slice(0, 2) < 10 ? ' ' + T('On attend le soleil haut pour entrer : les fonds se lisent mal au lever du jour.') : ''));
      else ajouter(heure(f.arriveeLocal), 'anchor', T('Arrivée {lieu}', { lieu: esc(a(court(f.vers))) }),
        marge != null ? T('{duree} de jour devant vous.', { duree: capitale(duree(marge)) }) : dernier ? T('Bateau au port avant {heure}.', { heure: heure(programme.embarquement.retour) }) : '');
    }
    if (mer) ajouter(heure(mer.arriveeLocal), 'anchor', T('Arrivée {lieu}', { lieu: esc(a(court(f.vers))) }), T('Après {duree} en mer.', { duree: pluriel(mer.nuitsEnMer || 1, T('nuit'), T('nuits')) }));
    entrees(x).forEach(function (fo) {
      if (fo.type === 'interne') officiel(fo, '');
      else if (fo.quand === 'arrivee') officiel(fo, aHeure(fo));
      else if (fo.inconnu) officiel(fo, '', false, desLArrivee(fo));   // heures inconnues : on ne dit pas le bureau fermé
      else ajouter(T('Demain'), 'stamp', formalite(fo)[0], T('Bureau fermé à l’heure d’arrivée : la formalité se fait demain matin.'), 'formalite');
    });
    ((demain && demain.formalites) || []).forEach(function (fo) { if (sortieLaVeille(fo, x + 1)) officiel(fo, aHeure(fo), false, pourDemain(fo)); });
    if (f.coucherLocal && f.type === 'navigation') ajouter(heure(f.coucherLocal), 'sun', T('Coucher du soleil'));
    if (f.apresNuitEnMer) ajouter('', 'moon', mer && mer.nuitsEnMer > 1 ? T('Repos après la traversée') : T('Repos après la nuit en mer'));
    if (f.houle) ajouter('', 'waves', T('Mouillage ouvert à la houle de nord'), T('Il roule quand elle rentre : à surveiller dans le bulletin.'));
    if (dernier && demande.loue !== false && (vivres(f.vers).niveau || [])[2]) ajouter('', 'fuel', T('Plein de carburant avant de rendre le bateau'), T('La veille, la station est plus calme.'));
    if (!pas.length) return '';
    return '<section class="i-bloc i-bloc--fil"><h4 class="i-bloc__titre">' + ico('clock') + T('Au fil de la journée') + '</h4><ol class="i-fil">' + pas.map(function (p) {
      return '<li class="i-fil__pas' + (p.c ? ' i-fil__pas--' + p.c : '') + '"><span class="i-fil__heure">' + p.h + '</span><span class="i-fil__noeud">' + ico(p.i) + '</span>'
        + '<span class="i-fil__texte"><strong>' + p.t + '</strong>' + (p.d ? '<span>' + p.d + '</span>' : '') + '</span></li>';
    }).join('') + '</ol></section>';
  }
  function embarquement(f) {
    var v = vivres(f.de), premier = programme.jours.filter(function (g) { return g.etape; })[0], sortie = premier && (premier.formalites || []).filter(function (fo) { return fo.type === 'sortie' && fo.quand === 'avant'; })[0];
    // À la base de mon entreprise (D066), son rendez-vous dit l'accueil et la prise en main ; ailleurs, la mise en main habituelle.
    var base = vitrine(demande.depart), rdv = base && rendezVous(), soir = programme.embarquement.soir;
    var quand = !rdv ? '' : rdv.accueil ? T('Accueil à {heure}', { heure: heure(rdv.accueil) }) + (rdv.prise ? T(', puis {duree} de prise en main du bateau.', { duree: duree(rdv.prise / 60) }) : '.')
      : rdv.prise ? T('Prise en main du bateau : {duree}.', { duree: duree(rdv.prise / 60) }) : '';
    var liste = quand ? [] : [soir ? T('Inventaire et mise en main du bateau : comptez la matinée du lendemain.') : T('Inventaire et mise en main du bateau.')];
    if (quand && soir) quand += ' ' + T('Première nuit à bord, au port : on appareille le lendemain matin.');
    // Ne promettre que ce que la table du port dit sûr (un service « à confirmer » ne compte pas).
    var n = v.niveau || [0, 0, 0], eau = n[1] && n[2] ? T('eau et carburant sur place') : n[1] ? T('eau sur place, pas de carburant') : n[2] ? T('carburant sur place, pas d’eau') : T('ni eau ni carburant sûrs sur place');
    liste.push(n[0] >= 2 && n[1] && n[2] ? T('Le plein de vivres, d’eau et de carburant : tout se trouve ici.')
      : T('{vivres} ; {eau}.', { vivres: n[0] >= 2 ? T('Le plein de vivres se fait ici') : n[0] === 1 ? T('De quoi compléter les vivres ici ; le gros des courses, avant d’embarquer') : T('Peu de commerces ici : les vivres, avant d’embarquer'), eau: eau }));
    var surCommande = commandes(v.port).map(function (s) { return esc(s[1].replace(/^Par /, 'par ')) + (s[3] ? ' (' + esc(s[3]) + ')' : ''); })
      .filter(function (s, n, tous) { return tous.indexOf(s) === n; });   // un même service, livré et en drive, n'est dit qu'une fois
    if (surCommande.length) liste.push(T('Courses livrées, à bord ou au quai, ou retirées en drive, à commander d’avance : {liste}.', { liste: surCommande.join(pointVirgule()) })
      + ' ' + T('Le détail suit, dans « Avant de partir ».'));
    if (sortie) liste.push(T('Clearance de sortie {pays} : {bureau}, avant d’appareiller.', { pays: deLe(lieu(sortie.lieu).p), bureau: esc(sortie.bureau) }));
    if (programme.pays.some(function (q) { return /Dollar EC/.test((F.zones[q.p] || {}).m || ''); })) liste.push(T('Des dollars EC en petites coupures : bouées, parcs et vendeurs en barque se paient en espèces.'));
    return (base ? blocBase('Rendez-vous chez', demande.depart, base, quand, true) : '')
      + '<section class="i-bloc i-bloc--depart"><h4 class="i-bloc__titre">' + ico('list-checks') + T('Avant de larguer les amarres') + '</h4><ul class="i-liste">'
      + liste.map(function (t) { return '<li>' + t + '</li>'; }).join('') + '</ul></section>';
  }
  /* Le dernier jour, la base du retour (D066) : où et avant quelle heure rendre le bateau, qui prévenir. */
  function restitution() {
    var cle = demande.retour || demande.depart, b = vitrine(cle), r = b && rendezVous();
    return b ? blocBase('Retour chez', cle, b, r.retour ? T('Bateau rendu avant {heure}, pour l’état des lieux.', { heure: heure(r.retour) }) : '', false) : '';
  }
  /* La base de mon entreprise (D066) : ponton et port, heures, téléphone et VHF ; au départ, ses consignes. Saisies par le loueur : échappées. */
  function blocBase(titre, cle, b, quand, consignes) {
    var tel = b.telephone ? '<a href="tel:' + esc(b.telephone.replace(/[^0-9+]/g, '')) + '">' + esc(b.telephone) + '</a>' : '';
    var faits = [['anchor', (b.ponton ? esc(b.ponton) + ', ' : '') + nomLieu(cle, true)], ['clock', quand],
      [tel ? 'phone' : 'radio', [tel, b.vhf ? T('VHF canal {canal}', { canal: esc(b.vhf) }) : ''].filter(Boolean).join(' · ')]];
    return '<section class="i-bloc i-bloc--base"><h4 class="i-bloc__titre">' + ico('map-pin') + (titre === 'Retour chez' ? T('Retour chez {nom}', { nom: esc(pro.nom) }) : T('Rendez-vous chez {nom}', { nom: esc(pro.nom) })) + '</h4><ul class="i-faits">'
      + faits.filter(function (t) { return t[1]; }).map(function (t) { return '<li>' + ico(t[0]) + '<span>' + t[1] + '</span></li>'; }).join('') + '</ul>'
      + (consignes && b.consignes ? '<p class="i-base__consignes">' + esc(b.consignes) + '</p>' : '') + '</section>';
  }
  function journee(f, x) {
    var g = genre(f), cle = f.nuit || f.vers, l = lieu(cle), dernier = x === programme.jours.length - 1;
    var quand = programme.datesSupposees ? '' : capitale(dateLongue(f.date));
    var titre = g === 'embarquement' ? T('Embarquement {lieu}', { lieu: esc(a(court(cle))) }) : g === 'attente' ? T('Une nuit {lieu}', { lieu: esc(a(court(cle))) })
      : g === 'repos' ? T('Une journée {lieu}', { lieu: esc(a(court(cle))) }) : g === 'arrivee' ? T('Fin de croisière {lieu}', { lieu: esc(a(court(cle))) }) : g === 'en_mer' ? T('En mer vers {lieu}', { lieu: esc(court(cle)) })
      : g === 'atterrissage' ? T('Arrivée {lieu}', { lieu: esc(a(court(cle))) })
      : g === 'nuit_en_mer' && f.nuitsEnMer > 1 ? T('Cap sur {lieu}', { lieu: esc(court(cle)) }) : dernier ? T('Retour {lieu}', { lieu: esc(a(court(cle))) }) : esc(court(cle));
    var h = '<li class="i-jour i-jour--' + g + '" id="i-jour-' + x + '" data-jour="' + x + '"' + (g === 'nuit_en_mer' || g === 'en_mer' ? ' data-theme="dark"' : '') + '>' + vue(f, x, cle) + '<div class="i-jour__corps">';
    h += '<header class="i-jour__tete">' + (quand ? '<p class="i-jour__date">' + esc(quand) + '</p>' : '')
      + '<h3 class="i-jour__titre">' + titre + (l.note != null && f.nuit ? ' <span class="n-note" title="Portolea score"><span class="n-note__nombre">' + nombre(l.note) + '</span></span>' : '') + '</h3>'
      + '<p class="i-jour__lieu">' + drapeau(l.p) + '<span>' + esc(ile(l)) + (ile(l) !== pays(l.p) ? ', ' + esc(pays(l.p)) : '') + ((f.etape && !dernier) || g === 'en_mer' ? ' · ' + T('depuis {lieu}', { lieu: nomLieu(f.de) }) : '') + '</span></p></header>';
    if (f.etape) h += etapeDe(f, x);
    if (g === 'en_mer') h += auLarge(f, x);
    if (f.nuit) h += accroche(cle, x);
    if (g === 'embarquement' || (x === 0 && f.nuit)) h += embarquement(f);
    if (x === 0) h += preparer(programme);   // dans la première feuille : on ne le saute pas en ouvrant le premier jour
    h += blocClearance(x) + fil(f, x) + (dernier ? restitution() : '');
    if (f.nuit) h += blocFaire(cle, x) + blocTerre(cle) + blocVivres(f, x) + blocMouillage(cle, f.rouleuse) + blocVideos(cle);
    else if (dernier) h += lienFiche(cle);
    if (f.etape) h += '<details class="i-plus i-calcul"><summary>' + T('Le calcul de l’étape') + '</summary><p>' + calcul(f.etape) + '</p></details>';
    if (f.nuit && !(f.apresNuitEnMer && (programme.jours[passage(x)] || {}).nuitsEnMer > 1)) h += '<div class="i-autres"><button class="n-btn n-btn--discret" type="button" data-autres="' + f.j + '">' + ico('refresh-cw') + T('Changer d’escale') + '</button><ul class="i-autres__liste" data-autres-liste hidden></ul></div>';
    return h + '</div></li>';
  }

  /* ---- rendu du voyage ---- */
  function titreVoyage(p) {
    // un archipel au pluriel garde son article en anglais et en allemand : « the Grenadines », « die Grenadinen »
    var pluriel = { en: 'the ', de: 'die ' }[LANGUE.slice(0, 2)];
    var atteints = p.souhaits.filter(function (s) { return s.atteint; })
      .map(function (s) { var n = avecArticle(s.cle); return pluriel && /^les /.test(articleFr(s.cle)) && !/^(the|die) /i.test(n) ? pluriel + n : n; })
      .filter(function (nom, i, tous) { return tous.indexOf(nom) === i; });   // « Grenadines » des deux pays : une fois
    if (atteints.length) return T('Cap sur {lieux}', { lieux: enumere(atteints) });
    // D116 suite : dans chaque pays, la zone la plus précise qui contient toutes ses nuits (« Autour de la Corse », pas « de la France »)
    var parPays = {}, zones = [], vus = [];
    p.escales.forEach(function (k) { var l = lieu(k); if (l) (parPays[l.p] = parPays[l.p] || []).push(l); });
    p.pays.forEach(function (q) { var z = zoneCommune(parPays[q.p] || [], q.p); if (vus.indexOf(pays(z)) < 0) { vus.push(pays(z)); zones.push(z); } });
    return vus.length > 1 ? enumere(vus) : T('Autour {pays}', { pays: deLe(zones[0]) });
  }
  /* La zone la plus profonde (île, archipel, région) qui contient toutes ces escales d'un pays, avec ses zones liées (les Tobago
     Cays vont avec les Grenadines), sinon le pays. Les régions de la Martinique sont des côtes : elles ne nomment pas une croisière. */
  function zoneCommune(liste, code) {
    var z = code, prof = 0;
    var dans = function (l, cle) { return l.z === cle || l.z.indexOf(cle + '/') === 0; };
    liste.forEach(function (l) {
      for (var m = l.z.split('/'), n = 2; n <= m.length; n++) {
        var cle = m.slice(0, n).join('/'), liees = (D.liees || {})[cle] || [];
        if (n > prof && D.zones[cle] && !/^MQ\/region:/.test(cle)
            && liste.every(function (x) { return dans(x, cle) || liees.some(function (y) { return dans(x, y); }); })) { z = cle; prof = n; }
      }
    });
    return z;
  }
  /* Les plus belles vues du voyage : une photo par escale, celles des destinations souhaitées et des escales classiques d'abord. */
  function vuesVoyage(p, combien) {
    var cles = [], vues = [], prises = {};
    p.jours.forEach(function (f) { if (f.nuit && cles.indexOf(f.nuit) < 0 && fiche(f.nuit).ph) cles.push(f.nuit); });
    var souhaits = (demande.visiter || []).concat.apply(demande.visiter || [], (demande.visiter || []).map(function (z) { return (D.liees || {})[z] || []; }));
    var poids = function (cle) { var l = lieu(cle); return (souhaits.some(function (z) { return l.k === z || l.z === z || l.z.indexOf(z + '/') === 0; }) ? 2 : 0) + (l.cl || 0) + (l.note || 5) / 20; };
    cles.sort(function (a, b) { return poids(b) - poids(a); }).forEach(function (cle) {
      var ph = fiche(cle).ph[0];
      if (vues.length < combien && !prises[ph[5]]) { prises[ph[5]] = 1; vues.push({ cle: cle, photo: ph }); }   // deux escales voisines partagent parfois la même photo
    });
    return vues;
  }
  function couverture(p) {
    var jours = p.jours, premier = jours[0].date, dernier = jours[jours.length - 1].date, vues = vuesVoyage(p, 3);
    var quand = p.datesSupposees ? T('En {mois}, dates à préciser', { mois: MOIS[p.meteo.mois - 1] }) : T('Du {debut} au {fin}', { debut: dateLongue(premier), fin: dateLongue(dernier, true) });
    // Sans dates, le moteur suppose un embarquement le samedi : les heures des bureaux et des ponts en dépendent, on le dit.
    var suppose = p.datesSupposees ? ' ' + T('Programme calculé pour un embarquement un samedi : heures des bureaux à revoir avec vos dates.') : '';
    var iles = [], escalesVues = [];
    jours.forEach(function (f) { if (!f.nuit) return; if (escalesVues.indexOf(f.nuit) < 0) escalesVues.push(f.nuit); var z = lieu(f.nuit).z; if (iles.indexOf(z) < 0) iles.push(z); });
    var h = '<header class="i-couv' + (vues.length ? '' : ' i-couv--sans') + '">';
    if (vues.length) {
      h += '<div class="i-couv__vues i-couv__vues--' + vues.length + '">' + vues.map(function (v, n) {
        return '<figure class="i-couv__vue">' + image(v.photo, n ? '(min-width: 800px) 380px, 100vw' : '(min-width: 800px) 750px, 100vw', court(v.cle) + ', ' + ile(lieu(v.cle)), n === 0)
          + '<figcaption class="l-photo__credit">' + esc(court(v.cle)) + '. ' + credit(v.photo) + '</figcaption></figure>';
      }).join('') + '</div>';
    }
    h += '<div class="i-feuille i-couv__feuille"><div class="i-couv__mots"><p class="i-surtitre">' + (vitrine(demande.depart) ? T('Votre croisière avec {nom}', { nom: esc(pro.nom) }) : T('Votre croisière')) + ' · ' + pluriel(p.nuits, T('nuit'), T('nuits')) + '</p><h2 class="i-couv__titre">' + esc(titreVoyage(p)) + '</h2>'
      + '<p class="i-couv__resume">' + quand + T(', au départ {lieu}', { lieu: esc(de(court(demande.depart))) })
      + (demande.retour && demande.retour !== demande.depart ? T(', bateau rendu {lieu}', { lieu: esc(a(court(demande.retour))) }) : '') + '.' + suppose + '</p>'
      + demandeDite(p) + '</div>'
      + '<ul class="i-totaux"><li><strong>' + nombre(p.total.nm, 0) + '</strong> ' + T('milles') + '</li><li><strong>' + duree(p.total.heures) + '</strong> ' + T('de mer') + '</li>'
      + '<li><strong>' + escalesVues.length + '</strong> ' + forme(escalesVues.length, T('escale'), T('escales')) + '</li><li><strong>' + iles.length + '</strong> ' + forme(iles.length, T('île'), T('îles ou côtes')) + '</li></ul>'
      // Garder, envoyer, imprimer : sous les chiffres au téléphone, à côté du titre à l'ordinateur.
      + '<div class="v-actions i-actions i-actions--tete">' + actions() + '</div>'
      + souhaits(p) + ruban(p)
      + '<ul class="i-badges"><li class="n-badge">' + ico('gauge') + T('Niveau {n} sur 3', { n: p.niveau }) + '</li>'
      + (p.total.nuitsEnMer ? '<li class="n-badge">' + ico('moon') + T('{duree} en mer', { duree: pluriel(p.total.nuitsEnMer, T('nuit'), T('nuits')) }) + '</li>' : '')
      + (p.total.aubes ? '<li class="n-badge">' + ico('sun') + T('{n} à l’aube', { n: pluriel(p.total.aubes, T('départ'), T('départs')) }) + '</li>' : '') + '</ul></div></header>';
    return h;
  }
  /* Garder, envoyer, imprimer : en tête du programme comme à sa fin. */
  function actions() {
    return '<button class="n-btn n-btn--primaire" type="button" data-enregistrer>' + ico('send') + T('Enregistrer / Envoyer') + '</button>'
      + '<button class="n-btn n-btn--secondaire" type="button" data-imprimer>' + ico('file-down') + T('Imprimer ou PDF') + '</button>'
      + '<button class="n-btn n-btn--secondaire" type="button" data-gpx>' + ico('download') + T('Étapes en GPX') + '</button>';
  }
  /* ---- ce que le programme ne fait pas, ou fait avec des réserves : dit en tête, avant la couverture ---- */
  function paysDe(cle) { var l = lieu(cle); return l ? l.p : cle.slice(0, 2); }
  /* La moyenne qu'il faudrait tenir jour et nuit, sans escale, vers une destination hors de portée : dite avec le sourire quand
     elle dépasse ce que fait le bateau. `nm` : les milles de l'aller. */
  function allureQuilFaudrait(nm, p) {
    var v = p.vitesses.voile || p.vitesses.moteur, boucle = !demande.retour || demande.retour === demande.depart;
    var noeuds = (boucle ? 2 : 1) * nm / (p.nuits * 24);
    if (!isFinite(noeuds) || noeuds <= v * 1.2) return '';
    return T('En {duree}{boucle}, il faudrait tenir {vitesse} nœuds de moyenne, jour et nuit, sans jamais mouiller', { duree: pluriel(p.nuits, T('nuit'), T('nuits')), boucle: boucle ? T(', aller et retour') : '', vitesse: nombre(noeuds, noeuds < 10 ? 1 : 0) })
      + (noeuds > 45 ? ' : ' + T('à cette allure, ce n’est plus un bateau qu’il vous faut, c’est une fusée.')
        : noeuds > 14 ? ' : ' + T('c’est l’allure d’un maxi-trimaran de course au large, pas celle d’un bateau de croisière.')
        : ' : ' + T('votre bateau en file {vitesse}, et l’équipage aimerait dormir.', { vitesse: nombre(v) }));
  }
  /* Un pays que les conseils aux voyageurs déconseillent : son avertissement (table des formalités), dit en entier. */
  function avertissement(code, titre) {
    return '<p class="i-reserve i-reserve--danger">' + ico('octagon-alert') + '<span><strong>' + titre + '</strong> ' + esc(D.formalites[code].sec) + '</span></p>';
  }
  var STYLES = { farniente: T('Découverte & farniente'), terroir: T('Escales & terroir'), cap: T('Cap & traversées'), equilibre: T('Équilibré') };
  /* Une destination demandée que le programme n'atteint pas : pourquoi, et ce qui permettrait d'y aller (les pistes du moteur),
     d'un geste, avec ses réserves. Sans cela, on demande Los Roques et on lit « Martinique, Sainte-Lucie » sans comprendre. */
  function manques(p) {
    var absents = p.souhaits.filter(function (s) { return !s.atteint; }), loue = demande.loue !== false;
    if (!absents.length) return '';
    var bouton = function (c, texte) { return '<button type="button" class="n-btn n-btn--secondaire i-adapter" data-adapter="' + esc(JSON.stringify(c)) + '">' + texte + '</button>'; };
    return '<section class="i-manque" aria-label="' + esc(T('Destinations hors de portée')) + '">' + absents.map(function (s) {
      if (s.inconnu) return '<div class="i-manque__une"><h3 class="i-manque__titre">' + ico('circle-alert') + T('{nom} : destination inconnue du guide', { nom: esc(s.cle) }) + '</h3></div>';
      var pi = s.piste, n = pi ? pi.nuits : null, en = n && n !== p.nuits ? ', ' + pluriel(n, T('nuit'), T('nuits')) : '', l = lieu(s.cle), code = paysDe(s.cle), mer = pi && pi.mer;
      var titre = T('hors de portée avec cette demande'), raison, boutons = '', reserve = '', nm = mer && mer.nm ? mer.nm : s.milles;
      // Les nuits de la piste : un minimum quand il en faut plus que la demande ; sinon celles de la demande suffisent.
      var nuitsDites = !pi ? '' : n > p.nuits ? ' ' + T('Comptez {duree} au moins.', { duree: pluriel(n, T('nuit'), T('nuits')) }) : ' ' + T('Vos {duree} y suffisent.', { duree: pluriel(p.nuits, T('nuit'), T('nuits')) });
      var ou = mer && mer.nm ? T('Traversée de {distance}, {de} {a}.', { distance: milles(mer.nm, 0), de: esc(de(court(mer.de))), a: esc(a(court(mer.vers))) }) + ' '
        : s.milles && isFinite(s.milles) ? T('À {distance} {lieu} par la mer.', { distance: milles(s.milles, 0), lieu: esc(de(court(demande.depart))) }) + ' ' : '';
      if (!pi && l && (l.nuit === 'jour' || l.osm)) {   // une escale où le moteur ne dort jamais : rien à voir avec la distance
        titre = T('le programme n’y passe pas la nuit'); nm = 0;
        raison = l.osm ? T('Le guide ne connaît cette escale que par son nom : pas assez pour y prévoir une nuit.')
          : T('Le guide classe ce mouillage « de jour » : faites-y halte dans la journée, depuis une escale voisine.');
      } else if (!pi && code !== lieu(demande.depart).p && !D.lieux.some(function (q) { return q.p === code && D.clearance[q.k] && D.clearance[q.k].en !== 0; })) {
        raison = T('Le guide ne connaît pas encore de port d’entrée dans ce pays : le programme ne peut pas y prévoir les formalités.');
      } else if (!pi && /^moteur_(semi|rapide)$/.test(demande.bateau.type) && s.milles > I.REGLES.nuitEnMer.nm[1]) {
        raison = T('Une vedette n’a pas l’autonomie d’une traversée de plusieurs jours : le programme n’en prévoit pas.');
      } else if (!pi) raison = T('Le calcul ne trouve pas de programme qui y passe une nuit et rentre à temps, même avec plus de nuits, un skipper professionnel ou la navigation de nuit.');
      else if (n > 30) raison = T('Il faudrait au moins {duree} : un programme en compte 30 au plus.', { duree: pluriel(n, T('nuit'), T('nuits')) });
      else if (pi.nuit) {
        raison = T('La route ne se fait pas en étapes de jour : il faut naviguer jour et nuit') + (mer ? T(', {duree} en mer à l’aller', { duree: pluriel(mer.aller, T('nuit'), T('nuits')) })
          + (mer.retour ? ' ' + T('et {n} au retour', { n: mer.retour }) : '') : '') + '.' + nuitsDites;
        // La case « J'autorise la navigation de nuit » d'un geste (fondateur, 27/11/2026) ; avec le niveau qu'il faut, s'il change.
        // Il n'y a plus de niveau à choisir (D071) : un skipper professionnel se dit, sans bouton.
        boutons = pi.niveau ? '' : bouton({ nuits: n, nuit: 'utile' }, ico('moon') + T('Autoriser la navigation de nuit') + en);
        if (pi.niveau) raison += ' ' + T('Avec un skipper professionnel, qui mène de plus longues étapes.');
        reserve = T('Une traversée de plusieurs jours demande un équipage rompu aux quarts de nuit, un bateau armé pour le large et une fenêtre météo choisie.')
          + (loue ? ' ' + T('En location, l’accord écrit du loueur est nécessaire, skipper ou non : navigation de nuit, zone de navigation du contrat.') : '');
      } else if (pi.niveau) {
        var regle = I.REGLES.niveau[pi.niveau];
        raison = T('Les étapes de jour du programme ({nm} milles au plus) n’y mènent pas ; celles d’un skipper professionnel, plus longues, oui.', { nm: I.REGLES.niveau.confirme.nm })
          + nuitsDites;
        reserve = T('Des étapes jusqu’à {nm} milles et {duree} de mer dans la journée', { nm: regle.nm, duree: duree(regle.h) })
          + (pi.niveau === 'expert' ? T(', avec des départs à l’aube : à réserver à un équipage aguerri.') : ' : ' + T('les traversées de jour entre deux îles.'));
      } else {
        raison = n > p.nuits ? T('Il faut au moins {duree} pour y dormir et rentrer : ce programme en compte {n}.', { duree: pluriel(n, T('nuit'), T('nuits')), n: p.nuits })
          : T('Les heures des bureaux de clearance ou la durée du jour ne laissent pas le temps d’y dormir et de rentrer dans ces dates.');
        if (n > p.nuits) boutons = bouton({ nuits: n }, T('Passer à {duree}', { duree: pluriel(n, T('nuit'), T('nuits')) }));
      }
      var drole = nm ? allureQuilFaudrait(nm, p) : '';
      // Avertissements : le pays de la destination, et ceux au large desquels passe la traversée de la piste.
      var pays_ = (D.formalites[code] || {}).sec ? [code] : [];
      ((mer && mer.longes) || []).forEach(function (c) { if (pays_.indexOf(c) < 0) pays_.push(c); });
      return '<div class="i-manque__une"><h3 class="i-manque__titre">' + ico('circle-alert') + esc(capitale(avecArticle(s.cle))) + ' : ' + titre + '</h3>'
        + '<p>' + (nm ? ou : '') + raison + '</p>'
        + (drole ? '<p class="i-manque__sourire">' + drole + '</p>' : '')
        + (boutons ? '<p class="i-manque__titre-pistes">' + T('Pour y aller, relancez le calcul :') + '</p><div class="i-manque__pistes">' + boutons + '</div>' : '')
        + (reserve ? '<p class="i-manque__reserve">' + ico('triangle-alert') + '<span>' + reserve + '</span></p>' : '')
        + pays_.map(function (c) { return avertissement(c, c === code ? esc(pays(c)) + '.' : T('La traversée passe au large {pays}.', { pays: esc(deLe(c)) })); }).join('') + '</div>';
    }).join('') + '<p class="i-manque__suite">' + T('En attendant, voici le meilleur programme que cette demande permet : {titre}.', { titre: esc(titreVoyage(p).replace(/^Cap sur /, '').replace(/^Autour /, 'autour ')) }) + '</p></section>';
  }
  /* Les réserves d'un programme, à plat (la page de partage les redit, D048) : pays que les conseils aux voyageurs déconseillent,
     où l'on dort ou au large desquels on passe ; traversées sans escale, avec leurs nuits, le carburant et la saison. */
  function reservesDe(p) {
    var liste = [], loue = demande.loue !== false;
    (p.deconseilles || []).forEach(function (c) { liste.push({ danger: true, titre: pays(c) + '.', texte: D.formalites[c].sec }); });
    (p.longes || []).forEach(function (c) { liste.push({ danger: true, titre: T('La route passe au large {pays}.', { pays: deLe(c) }), texte: D.formalites[c].sec }); });
    var mers = p.jours.filter(function (f) { return f.type === 'nuit_en_mer' && f.nuitsEnMer > 1; });
    if (!mers.length) return liste;
    var nuits = mers.map(function (f) { return f.nuitsEnMer; });
    liste.push({ icone: 'moon', titre: mers.length === 1 ? T('Une traversée de {n} nuits en mer, sans escale.', { n: nuits[0] }) : T('{n} traversées sans escale, de {nuits} nuits en mer.', { n: mers.length, nuits: enumere(nuits.map(String)) }),
      texte: T('Ce programme demande un équipage rompu aux quarts de nuit, un bateau armé pour le large, des vivres et de l’eau pour chaque traversée, et une fenêtre météo choisie avant de partir.')
        + (p.skipper ? ' ' + T('Le skipper professionnel décide du départ.') : '')
        + (loue ? ' ' + T('En location, l’accord écrit du loueur est nécessaire, skipper ou non : navigation de nuit, zone de navigation du contrat.') : '') });
    // Carburant : un voilier que le calcul fait remonter au moteur, ou un bateau à moteur loin de tout plein.
    var gros = mers.map(function (f) { return { f: f, h: f.etape.heures * (p.vitesses.voile ? f.etape.partMoteur : 1) }; }).sort(function (x, y) { return y.h - x.h; })[0];
    if (gros.h >= 30) {
      var plein = (vivres(gros.f.de).niveau || [])[2];
      liste.push({ icone: 'fuel', titre: T('Carburant.'), texte: (p.vitesses.voile ? T('Face au vent, le calcul compte environ {h} heures de moteur', { h: Math.round(gros.h / 5) * 5 }) : T('Comptez {h} heures de moteur', { h: Math.round(gros.h / 5) * 5 }))
        + ' ' + T('entre {de} et {vers}', { de: court(gros.f.de), vers: court(gros.f.vers) }) + (plein ? '' : T(', sans carburant connu au départ de cette traversée'))
        + ' : ' + T('vérifiez l’autonomie du bateau') + (p.vitesses.voile ? T(', ou prévoyez plus long à la voile.') : T(', avec une marge.')) });
    }
    if (p.alertes.indexOf('saison_cyclonique') >= 0) liste.push({ icone: 'wind', titre: T('Saison cyclonique.'),   // D116 : selon le bassin
      texte: T('Avant une traversée de plusieurs jours, consultez la prévision cyclonique à cinq jours et gardez un moyen de recevoir la météo au large.') });
    return liste;
  }
  function reserves(p) {
    var h = reservesDe(p).map(function (q) {
      return '<p class="i-reserve' + (q.danger ? ' i-reserve--danger' : '') + '">' + ico(q.danger ? 'octagon-alert' : q.icone) + '<span><strong>' + esc(q.titre) + '</strong> ' + esc(q.texte) + '</span></p>';
    }).join('');
    return h ? '<section class="i-reserves" aria-label="' + esc(T('À savoir avant de partir')) + '">' + h + '</section>' : '';
  }
  /* Le voyage en un coup d'œil : une ligne par journée, qui y mène. */
  function table(p) {
    var avant = null;
    return '<ol class="i-table">' + p.jours.map(function (f, x) {
      var cle = f.nuit || f.vers, g = genre(f), e = f.etape, large = g === 'nuit_en_mer' || g === 'en_mer', tete = '';
      var code = large ? avant || lieu(f.de).p : lieu(cle).p;   // en traversée, le pays change à l'atterrissage
      if (code !== avant) { avant = code; tete = '<li class="i-table__pays">' + drapeau(code) + '<strong>' + esc(pays(code)) + '</strong></li>'; }
      return tete + '<li><button type="button" class="i-table__jour" data-voir="' + x + '"><span class="i-table__num">' + T('J{n}', { n: x + 1 }) + '</span>'
        + '<span class="i-table__nom">' + (g === 'en_mer' ? T('En mer') + '<small>' + T('vers {lieu}', { lieu: esc(court(cle)) }) + '</small>' : esc(court(cle)) + '<small>' + esc(ile(lieu(cle))) + '</small>') + '</span>'
        + '<span class="i-table__mer">' + (clearances(x).length ? ico('stamp') : '')
        + (e ? milles(e.nm, 0) + ' · ' + enJours(e.heures) : g === 'embarquement' ? T('embarquement') : g === 'en_mer' ? T('au large')
          : g === 'atterrissage' && passage(x) >= 0 ? T('arrivée {heure}', { heure: heure(p.jours[passage(x)].arriveeLocal) }) : T('au mouillage')) + '</span></button></li>';
    }).join('') + '</ol>';
  }
  function souhaits(p) {
    var juste = p.alertes.indexOf('souhait_effleure') >= 0;   // peu de nuits sur place pour beaucoup de route
    return p.souhaits.filter(function (s) { return s.atteint; }).map(function (s) {   // les destinations manquées : en tête, voir manques()
      var nom = capitale(avecArticle(s.cle)), texte;
      var plus = juste && s.nuitsMin ? Math.min(30, s.nuitsMin + 3) : 0;   // effleurée : trois nuits de plus que le minimum, pour y rester
      if (plus > p.nuits) texte = T('{nom} : {duree} sur place seulement, l’aller et le retour prennent le reste. Avec {plus}, vous y resteriez plus longtemps.', { nom: esc(nom), duree: pluriel(s.nuits, T('nuit'), T('nuits')), plus: pluriel(plus, T('nuit'), T('nuits')) });
      else texte = T('{nom} : {duree} sur place.', { nom: esc(nom), duree: pluriel(s.nuits, T('nuit'), T('nuits')) });
      return '<p class="i-souhait' + (plus > p.nuits ? ' i-souhait--manque' : '') + '">' + ico('check') + '<span>' + texte
        + (plus > p.nuits ? ' <button type="button" class="n-btn n-btn--secondaire i-allonger" data-adapter="' + esc(JSON.stringify({ nuits: plus })) + '">' + T('Passer à {n} nuits', { n: plus }) + '</button>' : '') + '</span></p>';
    }).join('');
  }
  /* Les nuits du voyage, dans l'ordre : par pays, et en mer quand le programme en compte. */
  function ruban(p) {
    var cases = [];
    p.jours.forEach(function (f) {
      var c = f.nuit ? lieu(f.nuit).p : f.type === 'nuit_en_mer' ? 'mer' : null, d = cases[cases.length - 1], n = f.nuit ? 1 : f.nuitsEnMer || 1;
      if (c && d && d.p === c) d.nuits += n; else if (c) cases.push({ p: c, nuits: n });
    });
    return '<ol class="i-ruban" aria-label="' + esc(T('Pays traversés')) + '">' + cases.map(function (q) {
      return '<li style="flex-grow:' + q.nuits + '">' + (q.p === 'mer' ? ico('moon') + '<span class="i-ruban__nom">' + T('En mer') + '</span>' : drapeau(q.p) + '<span class="i-ruban__nom">' + esc(pays(q.p)) + '</span>')
        + '<span class="i-ruban__nuits">' + pluriel(q.nuits, T('nuit'), T('nuits')) + '</span></li>';
    }).join('') + '</ol>';
  }
  function frise(p) {
    var maxi = p.jours.reduce(function (m, f) { return Math.max(m, f.etape ? f.etape.nm : 0); }, 1);
    return '<nav class="i-frise" aria-label="' + esc(T('Les jours du programme')) + '"><ol>' + p.jours.map(function (f, x) {
      var g = genre(f), cle = f.nuit || f.vers, v = f.avit || {};
      return '<li><button type="button" class="i-frise__jour i-frise__jour--' + g + '" data-voir="' + x + '" title="' + libelle(f) + '" aria-label="' + esc(T('Jour {n}', { n: x + 1 })) + ', '
        + (g === 'en_mer' ? esc(T('en mer vers {lieu}', { lieu: court(cle) })) : esc(court(cle))) + (f.etape ? ', ' + milles(f.etape.nm, 0) : '') + '">'
        + '<span class="i-frise__num">' + T('J{n}', { n: x + 1 }) + '</span>' + ico(ICONES[g]) + '<span class="i-frise__nom">' + (g === 'en_mer' ? T('En mer') : esc(court(cle))) + '</span>'
        + '<span class="i-frise__barre"><span style="width:' + (f.etape ? Math.max(6, Math.round(100 * f.etape.nm / maxi)) : 0) + '%"></span></span>'
        + '<span class="i-frise__signes">' + (clearances(x).length ? '<span class="i-frise__signe i-frise__signe--formalites" title="' + esc(T('Clearance')) + '">' + ico('stamp') + '</span>' : '')
        + (v.ici && (x === 0 || v.sans >= 2) ? '<span class="i-frise__signe i-frise__signe--vivres" title="' + esc(T('Avitaillement')) + '">' + ico('shopping-basket') + '</span>' : '') + '</span></button></li>';
    }).join('') + '</ol></nav>';
  }
  /* Avant de partir, dans la feuille du premier jour : les formalités du voyage, le plan d'avitaillement, le vent de la saison. */
  function preparer(p) {
    var jour = function (x) { return T('J{n}', { n: x + 1 }); };
    // Les passages au bureau ; une sortie faite d'avance ou groupée avec l'entrée n'en est pas un de plus.
    var passages = p.formalites.filter(function (fo) { return fo.type !== 'interne' && fo.quand !== 'faite' && fo.quand !== 'groupee'; });
    var groupees = p.formalites.filter(function (fo) { return fo.quand === 'groupee'; }).map(function (fo) { return lieu(fo.lieu).p; });
    var h = '<section class="i-bloc i-bloc--preparer" aria-labelledby="i-preparer-titre"><h4 class="i-bloc__titre" id="i-preparer-titre">' + ico('list-checks') + T('Avant de partir') + '</h4><div class="i-preparer">';
    h += '<article class="i-carton i-carton--formalites"><h5 class="i-carton__titre">' + ico('stamp') + T('Formalités') + '</h5>';
    if (!passages.length) h += '<p>' + T('Aucune frontière à passer : le programme reste dans le même pays.') + '</p>';
    else {
      var vus = {}, regles = [];
      h += '<ol class="i-pas">' + passages.map(function (fo) {
        var l = lieu(fo.lieu), t = formalite(fo);
        if (fo.type === 'entree' && fo.quand === 'lendemain' && fo.inconnu) t = [desLArrivee(fo)];   // heures inconnues : on s'y présente en arrivant
        if (fo.type === 'entree' && !vus[l.p]) { vus[l.p] = 1; var r = D.formalites[l.p] || {}; if (r.note) regles.push('<li><strong>' + esc(pays(l.p)) + '.</strong> ' + esc(T(r.note)) + '.</li>'); }
        return '<li><button type="button" class="i-pas__jour" data-voir="' + fo.jour + '">' + jour(fo.jour) + '</button><span><strong>' + t[0] + '</strong>'
          + (fo.bureau ? ' · ' + esc(fo.bureau) : '') + (fo.type === 'entree' && groupees.indexOf(l.p) >= 0 ? ' · ' + T('sortie faite en même temps') : '') + '</span></li>';
      }).join('') + '</ol>';
      h += '<details class="i-plus"><summary>' + T('Ce qu’il faut savoir par pays') + '</summary><ul class="i-liste">' + regles.join('')
        + '<li>' + T('À bord : papiers du bateau, passeports, liste d’équipage et la clearance de sortie du port précédent.') + '</li></ul></details>'
        + '<p class="t-petit">' + T('Heures et frais indicatifs : vérifiez-les auprès des autorités avant de partir.') + '</p>';
    }
    h += '</article><article class="i-carton"><h5 class="i-carton__titre">' + ico('shopping-basket') + T('Avitaillement') + '</h5>';
    var nuits = p.jours.filter(function (f) { return f.nuit; }), depart = vivres(demande.depart), pleins = [], secs = [], bloc = null;
    nuits.forEach(function (f, n) {
      var x = p.jours.indexOf(f);
      if (n && f.avit.ici && nuits[n - 1].nuit !== f.nuit) pleins.push('<li><button type="button" class="i-pas__jour" data-voir="' + x + '">' + jour(x) + '</button><span><strong>' + esc(court(f.nuit)) + '</strong> · '
        + enumere([T('vivres'), f.avit.eau ? T('eau') : '', (lieu(f.nuit).av || vivres(f.nuit).niveau)[2] ? T('carburant') : ''].filter(Boolean))
        + (commandes(vivres(f.nuit).port).length ? T(', courses livrées sur commande') : '')
        + (lieu(f.nuit).av ? '' : ' <em class="i-doute">' + T('à confirmer') + '</em>') + '</span></li>');
      // Sur les réserves du bord : ni vivres (pas même de quoi dépanner), ni eau. Sans table d'avitaillement, c'est « connus ».
      if (!f.avit.eau && !vivres(f.nuit).niveau[0]) {
        if (!bloc) { bloc = { de: x, a: x, noms: [], inconnu: false }; secs.push(bloc); }
        bloc.a = x; bloc.inconnu = bloc.inconnu || !lieu(f.nuit).av;
        if (bloc.noms.indexOf(court(f.nuit)) < 0) bloc.noms.push(court(f.nuit));
      } else bloc = null;
    });
    h += '<p><strong>' + T('Au départ, {lieu}.', { lieu: esc(court(demande.depart)) }) + '</strong> ' + esc((depart.port && depart.port.t) || (depart.niveau[0] >= 2 ? T('Commerces sur place pour le plein du départ.') : T('Peu de commerces au départ : arrivez avec vos vivres.'))) + '</p>';
    // Courses livrées au bateau, drive : à commander plusieurs jours avant, donc à dire ici.
    if (commandes(depart.port).length) h += '<p class="i-carton__sous">' + T('Courses sur commande') + '</p><ul class="i-services">' + commandes(depart.port).map(commande).join('') + '</ul>';
    if (pleins.length) h += '<p class="i-carton__sous">' + T('En route') + '</p><ol class="i-pas">' + pleins.join('') + '</ol>';
    var auLarge_ = p.jours.map(function (f, x) {   // une traversée de plusieurs jours : tout se prévoit avant d'appareiller
      return f.type === 'nuit_en_mer' && f.nuitsEnMer > 1 ? '<li>' + T('{de} à {a} : traversée vers {lieu}, {duree} en mer. Vivres, eau et carburant pour toute la traversée, avec une marge.', { de: jour(x), a: jour(x + f.nuitsEnMer), lieu: esc(court(f.vers)), duree: pluriel(f.nuitsEnMer, T('nuit'), T('nuits')) })
        + '</li>' : '';
    }).join('');
    if (secs.length || auLarge_) h += '<p class="i-carton__sous">' + T('Sur les réserves du bord') + '</p><ul class="i-liste">' + secs.map(function (s) {
      return '<li>' + (s.de === s.a ? jour(s.de) : T('{de} à {a}', { de: jour(s.de), a: jour(s.a) })) + ' : ' + esc(enumere(s.noms)) + (s.inconnu ? T(', ni commerce ni eau connus.') : T(', ni commerce ni eau.')) + '</li>';
    }).join('') + auLarge_ + '</ul>';
    if (depart.port && depart.port.s.length) h += '<details class="i-plus" data-services="' + esc(lieu(demande.depart).ap) + '"><summary>' + T('Commerces et services {lieu}', { lieu: esc(de(depart.port.n)) }) + '</summary>'
      + listeServices(depart.port) + '</details>';
    h += '</article><article class="i-carton"><h5 class="i-carton__titre">' + ico('wind') + T('Vent et saison') + '</h5>'
      + '<p><strong>' + T('{secteur}, {force} nœuds', { secteur: capitale(secteur(p.meteo.vent.dir)), force: nombre(p.meteo.vent.force, 0) }) + '</strong> ' + (lieu(demande.depart).bs ? T('en moyenne en {mois}.', { mois: MOIS[p.meteo.mois - 1] })   // D116 : les canaux sont ceux des Antilles
        : T('en moyenne en {mois}, souvent plus dans les canaux entre les îles.', { mois: MOIS[p.meteo.mois - 1] })) + '</p>'
      + '<p class="t-petit">' + T('C’est la moyenne de la saison : la prévision la remplacera à l’approche du départ.') + '</p>'
      + p.alertes.filter(function (a) { return ALERTES[a]; }).map(function (a) { return '<p class="i-alerte">' + ico('triangle-alert') + '<span>' + esc(ALERTES[a]) + '</span></p>'; }).join('')
      + '</article></div></section>';
    return h;
  }
  /* Les façons de faire ce voyage : des onglets au-dessus du coup d'œil, le programme conseillé puis une ou deux variantes,
     chacune dite par les escales que le conseillé n'a pas (fondateur, 29/12/2026 : un bloc de moins, et plus de titre qui en
     compte trois quand il y en a deux). */
  function variantes() {
    if (!principal.variantes || !principal.variantes.length) return '';
    return '<div class="i-variantes" role="group" aria-label="' + esc(T('Variantes du programme')) + '">' + [principal].concat(principal.variantes).map(function (q, x) {
      var propres = q.escales.filter(function (c, i, e) { return e.indexOf(c) === i && principal.escales.indexOf(c) < 0; }).map(function (c) { return esc(court(c)); });
      return '<button type="button" class="i-variante' + (q === programme ? ' i-variante--choisie' : '') + '" data-variante="' + x + '" aria-pressed="' + (q === programme) + '">'
        + '<strong>' + (x ? T('Variante {n}', { n: x }) : T('Programme conseillé')) + '</strong><span>' + T('{distance} milles, {duree} de mer', { distance: nombre(q.total.nm, 0), duree: duree(q.total.heures) }) + '</span>'
        + (propres.length ? '<span class="i-variante__etapes">' + T('par {lieux}', { lieux: propres.slice(0, 2).join(', ') + (propres.length > 2 ? '…' : '') }) + '</span>' : '') + '</button>';
    }).join('') + '</div>';
  }
  /* Style et vitesse se règlent dans un même panneau, ouvert d'en haut du programme : en bas de quatorze journées, personne
     ne les trouvait (fondateur, 27/11/2026). Un seul accès, les pastilles de la couverture (fondateur, 29/12/2026 : une barre
     au-dessus, des badges et un bouton de la frise le répétaient). `part` : la partie qui reçoit le focus. */
  function vitesseDe(p) { return T('{n} nœuds', { n: nombre(p.vitesses.voile || p.vitesses.moteur) }); }
  function boutonsReglages(p) {
    return '<button type="button" class="i-pastille-reglage" data-reglages-ouvrir="style">' + ico('sliders-horizontal') + '<span><span class="i-pastille-reglage__mot">' + T('Style :') + ' </span><strong>' + (STYLES[p.rythme] || T('Équilibré')) + '</strong></span></button>'
      + '<button type="button" class="i-pastille-reglage" data-reglages-ouvrir="vitesse">' + ico('gauge') + '<span><span class="i-pastille-reglage__mot">' + T('Vitesse :') + ' </span><strong>' + vitesseDe(p) + '</strong></span></button>';
  }
  function reglagesVitesse(p) {
    var v = p.vitesses;   // le style se change d'un geste, comme le rythme avant lui (D071)
    return '<div class="i-reglages__tete"><h2 class="t-h2" id="i-reglages-titre">' + T('Réglages du programme') + '</h2>'
      + '<button type="button" class="n-btn n-btn--discret i-reglages__fermer" data-reglages-fermer aria-label="' + esc(T('Fermer')) + '">' + ico('x') + '</button></div>'
      + '<section class="i-reglages__part" data-part="style"><h3 class="t-h3">' + T('Style de croisière') + '</h3>'
      + '<div class="i-rythmes" role="group" aria-label="' + esc(T('Style de croisière')) + '">' + Object.keys(STYLES).map(function (r) {
      return '<button type="button" class="n-btn n-btn--secondaire" data-style="' + r + '" aria-pressed="' + (p.rythme === r) + '">' + STYLES[r] + '</button>';
    }).join('') + '</div></section>'
      + '<section class="i-reglages__part" data-part="vitesse"><h3 class="t-h3">' + T('Mon bateau va plus vite, ou moins vite') + '</h3>'
      + '<p class="t-petit v-aide">' + T('Le programme compte {n} nœuds de vitesse de plan', { n: nombre(v.voile || v.moteur) }) + (v.voile ? ' ' + (lieu(demande.depart).bs ? T('à la voile, {moteur} au moteur', { moteur: nombre(v.moteur) })
        : T('à la voile (6,5 dans les canaux pour 5,5 de plan), {moteur} au moteur', { moteur: nombre(v.moteur) })) : '')
      + T(', 15 % de marge et 30 min de manœuvres par étape. Changez ces valeurs : tout se recalcule.') + '</p><div class="i-grille">'
      + (v.voile ? '<div class="n-champ"><label class="n-champ__label" for="r-voile">' + T('Vitesse à la voile (nœuds)') + '</label><input class="n-champ__saisie" id="r-voile" data-reglage="voile" type="number" min="2" max="15" step="0.5" value="' + v.voile + '"></div>' : '')
      + '<div class="n-champ"><label class="n-champ__label" for="r-moteur">' + T('Vitesse au moteur (nœuds)') + '</label><input class="n-champ__saisie" id="r-moteur" data-reglage="moteur" type="number" min="2" max="40" step="0.5" value="' + v.moteur + '"></div>'
      + '<div class="n-champ"><label class="n-champ__label" for="r-marge">' + T('Marge (%)') + '</label><input class="n-champ__saisie" id="r-marge" data-reglage="marge" type="number" min="0" max="30" step="5" value="' + Math.round((reglages.marge == null ? 0.15 : reglages.marge) * 100) + '"></div>'
      + '</div><div class="v-actions"><button class="n-btn n-btn--primaire" type="button" data-recalculer>' + ico('refresh-cw') + T('Recalculer') + '</button>'
      + '<button class="n-btn n-btn--discret" type="button" data-reglages-defaut>' + T('Revenir aux valeurs de Portolea') + '</button></div></section>';
  }
  var panneau = null;
  function ouvrirReglages(part) {
    if (!programme) return;
    if (!panneau) {
      panneau = document.createElement('dialog');
      panneau.className = 'k-dialogue i-reglages';
      panneau.setAttribute('aria-labelledby', 'i-reglages-titre');
      panneau.addEventListener('click', function (e) { if (e.target === panneau) panneau.close(); });   // un clic sur le fond ferme
      racine.appendChild(panneau);   // dans la page : ses boutons passent par les écouteurs de la page
    }
    panneau.innerHTML = reglagesVitesse(programme);
    if (panneau.showModal) panneau.showModal(); else panneau.setAttribute('open', '');
    var cible = panneau.querySelector('[data-part="' + part + '"]');
    var champ = part === 'vitesse' ? cible.querySelector('input') : cible.querySelector('[aria-pressed="true"]') || cible.querySelector('button');
    if (champ) champ.focus();
  }
  function fermerReglages() { if (panneau && panneau.open) panneau.close(); }
  /* Le bateau et qui le mène, en quelques mots. */
  function bateauDit() {
    var b = demande.bateau;
    return { cata: T('catamaran'), mono: T('monocoque'), moteur_lent: T('trawler'), moteur_semi: T('vedette'), moteur_rapide: T('moteur rapide') }[b.type] + ' ' + nombre(b.longueur) + ' m'
      + (demande.barre === 'pro' ? T(', avec skipper professionnel') : '');
  }
  /* La demande en une ligne, dans le bloc de connexion qui précède le programme. */
  function enBref(nuits) {
    var morceaux = [court(demande.depart) + (demande.retour && demande.retour !== demande.depart ? ' → ' + court(demande.retour) : ''), pluriel(nuits, T('nuit'), T('nuits'))];
    (demande.visiter || []).forEach(function (z) {
      var nom = nomZone(z) || (lieu(z) ? court(z) : z);
      if (morceaux.indexOf(nom) < 0) morceaux.push(nom);   // « Grenadines » de la Grenade et de Saint-Vincent : un seul nom
    });
    morceaux.push(bateauDit());
    return morceaux.join(' · ');
  }
  /* La demande sur la couverture (fondateur, 29/12/2026 : une barre la redisait au-dessus du programme) : seulement ce que le
     titre et les dates ne disent pas, le bateau et qui le mène, puis les trois gestes qui la changent. */
  function demandeDite(p) {
    return '<div class="i-couv__demande"><p>' + esc(capitale(bateauDit())) + '</p>' + boutonsReglages(p)
      + '<button type="button" class="i-pastille-reglage" data-modifier>' + ico('pencil') + '<span>' + T('Modifier ma demande') + '</span></button></div>';
  }
  function modifier() {
    demanderAvis('modifie');
    racine.classList.remove('i-page--programme');
    form.scrollIntoView({ block: 'start' });
    var cible = form.querySelector('[data-etape-ouvrir]:not([hidden])') || form.querySelector('[data-creer]');   // les étapes sont repliées : le premier crayon
    if (cible) cible.focus();
  }
  function afficher() {
    if (carte && carte.portoleaFond !== fondDe(lieu(demande.depart))) { carte.remove(); carte = null; navire = null; reperes = []; }   // D116 : autre bassin, autre fond
    var p = programme, garde = carte ? carte.getContainer() : null;
    if (question && questionPour !== programme && question.classList.contains('i-question--flottante')) fermerQuestion();
    photos = {};
    arreter();
    if (garde && garde.parentNode) garde.parentNode.removeChild(garde);
    resultat.innerHTML = manques(p) + reserves(p) + couverture(p)
      + '<div class="i-papier" data-planche="papier">' + plancheVoyage(p, 900, 380) + '</div>'   // la carte du voyage, sur le papier seulement
      + frise(p)
      + '<div class="i-corps"><div class="i-colonne">'
      + '<h3 class="i-rubrique">' + T('Le voyage en un coup d’œil') + '</h3>' + variantes() + table(p)
      + '<h3 class="i-rubrique">' + T('Le programme, jour par jour') + '</h3><ol class="i-jours">' + p.jours.map(journee).join('') + '</ol>'
      + '<div class="v-actions i-actions">' + actions() + '<button class="n-btn n-btn--discret" type="button" data-modifier>' + T('Modifier ma demande') + '</button></div>' + blocAvis() + '</div>'
      + '<aside class="i-cote" aria-label="' + esc(T('Carte du tracé')) + '"><div class="i-carte" id="i-carte"></div>'
      + '<p class="i-carte__mention">' + T('Tracé indicatif : ce n’est pas une route de navigation.') + '</p>'
      + '<button type="button" class="n-btn n-btn--secondaire i-lire" data-carte hidden>' + ico('map') + '<span>' + T('Carte interactive') + '</span></button>'
      + '<button type="button" class="n-btn n-btn--secondaire i-lire" data-lire>' + ico('play') + '<span>' + T('Dérouler le voyage') + '</span></button></aside></div>';
    resultat.hidden = false;
    racine.classList.add('i-page--programme');   // la une se retire : la couverture porte la demande
    var hote = document.getElementById('i-carte');
    if (garde) {   // la carte déjà chargée reprend sa place et reçoit le nouveau tracé
      hote.parentNode.replaceChild(garde, hote);
      carte.resize();
      // Le tracé est-il déjà posé ? Alors on le remplace, même carte en mouvement (isStyleLoaded() est faux tant que des tuiles
      // chargent) ; sinon l'écouteur 'load' posera le programme courant.
      if (carte.getSource('trace')) poser();
    } else {   // la planche du voyage d'abord ; la carte la remplace, d'office à l'ordinateur, à la demande en dessous
      hote.innerHTML = '<div class="i-carte__apercu" data-planche="voyage"></div>';
      voyage(hote.firstChild);
      var large = !!(window.matchMedia && window.matchMedia(LARGE).matches);
      resultat.querySelector('[data-lire]').hidden = large;   // à l'ordinateur, il attend la carte ; en dessous, il la charge (derouler)
      if (large) tracer(); else resultat.querySelector('[data-carte]').hidden = false;
    }
    suivre(); evenements(); cotes();
  }

  /* ---- agenda : les rendez-vous près de l'escale la nuit qu'on y passe (calendrier du site, chargé au premier programme) ----
     D074 : une édition datée qui couvre cette nuit, ou le jour d'un rendez-vous hebdomadaire ; sans dates connues, le mois de
     la nuit (« dates à confirmer ») ; sans dates saisies (programme en « jour 1, jour 2 »), le mois seul. Avec le conseil sur le
     mouillage (« bondé, réservez »). */
  function cetteNuit(ev, iso, suppose) {
    var t = new Date(iso + 'T00:00:00Z'), m = t.getUTCMonth() + 1, js = (t.getUTCDay() + 6) % 7;
    if (suppose) return ev.m.indexOf(m) >= 0 ? { rang: 2, quand: ev.q } : null;
    if (ev.p && ev.p[0] <= iso && iso <= ev.p[1]) {
      var de_ = dateLongue(ev.p[0]).replace(/^\S+ /, ''), au = dateLongue(ev.p[1]).replace(/^\S+ /, '');   // « 6 février »
      return { rang: 0, quand: ev.p[0] === ev.p[1] ? T('ce jour-là') : T('du {debut} au {fin}', { debut: ev.p[0].slice(0, 7) === ev.p[1].slice(0, 7) ? de_.split(' ')[0] : de_, fin: au }) };
    }
    if (ev.j && ev.m.indexOf(m) >= 0 && ev.j.indexOf(js) >= 0) return { rang: 1, quand: T('ce {jour} : {quoi}', { jour: JOURS[js], quoi: ev.q }) };
    if (!ev.p && !ev.j && ev.m.indexOf(m) >= 0) return { rang: 2, quand: T('{quoi}, dates à confirmer', { quoi: ev.q }) };
    return null;
  }
  var agendaJours = {};   // l'agenda de chaque nuit, tel que la feuille du jour le dit : le panneau d'escale du voyage déroulé le reprend
  function evenements() {
    var page = document.querySelector('.s-page'), source = page && page.getAttribute('data-evenements');
    agendaJours = {};
    if (!source || !window.fetch) return;
    agenda = agenda || lire_(source);
    var p = programme;
    agenda.then(function (liste) {
      if (p !== programme) return;
      var dits = {};   // un événement se dit une fois : la première nuit à côté (un rendez-vous hebdomadaire, à chaque semaine)
      p.jours.forEach(function (f, x) {
        var boite = resultat.querySelector('[data-agenda="' + x + '"]');
        if (!f.nuit || !boite) return;
        var l = lieu(f.nuit), proches = liste.map(function (ev) {
          var c = Math.hypot((ev.lo - l.lo) * Math.cos(l.la * Math.PI / 180), ev.la - l.la) * 60 <= 3 && cetteNuit(ev, f.date, p.datesSupposees);
          return c && !dits[ev.i + (c.rang === 1 ? f.date : '')] ? { ev: ev, rang: c.rang, quand: c.quand, cle: ev.i + (c.rang === 1 ? f.date : '') } : null;
        }).filter(Boolean).sort(function (u, w) { return u.rang - w.rang; }).slice(0, 2);
        proches.forEach(function (o) { dits[o.cle] = 1; });
        if (!proches.length) return;
        boite.innerHTML = agendaJours[x] = '<ul class="i-agenda">' + proches.map(function (o) {
          var ev = o.ev;
          return '<li>' + ico('calendar-days') + '<span><strong>' + esc(ev.n) + '</strong>, ' + esc(o.quand) + (ev.v ? ' (' + esc(ev.v) + ')' : '')
            + (ev.c ? '<small class="i-agenda__conseil">' + esc(ev.c) + '</small>' : '') + '</span></li>';
        }).join('') + '</ul>';
        var bloc = boite.closest('[data-vide]');
        if (bloc) bloc.hidden = false;
      });
    }, function () { agenda = null; });
  }

  /* ---- carte du tracé ---- */
  // Le bateau vu de dessus, l'étrave en haut : catamaran, monocoque, bateau à moteur. Son repère tourne avec le cap.
  /* Grand-voile sur sa bôme (pivot au mât) et foc (pivot à l'étai) : dessinées vers l'arrière, creux à tribord ; border() les
     tourne du côté sous le vent. */
  function voiles(my, ty) {
    var m = (my + ty) / 2;
    // Vue de dessus, une voile est la corde (bôme, bordure) et son creux : on dessine l'aire entre les deux, un peu forcée pour se lire.
    return '<g class="i-voiles" data-voiles><g data-foc data-pivot="12 ' + ty + '"><path class="i-voile" d="M12 ' + ty + 'Q16.4 ' + m + ' 12.3 ' + (my + 0.6) + 'z"/></g>'
      + '<g data-gv data-pivot="12 ' + my + '"><path class="i-voile" d="M12 ' + my + 'Q18.2 ' + (my + 5.5) + ' 12 ' + (my + 11) + 'z"/>'
      + '<path class="i-voile__laize" d="M12 ' + (my + 3.6) + 'Q14.3 ' + (my + 4.2) + ' 15.4 ' + (my + 4.4) + 'M12 ' + (my + 7.4) + 'Q14.3 ' + (my + 7.2) + ' 15.2 ' + (my + 6.9) + '"/>'
      + '<path class="i-bome" d="M12 ' + my + 'V' + (my + 11) + '"/></g><circle class="i-mat" cx="12" cy="' + my + '" r="1"/></g>';
  }
  var COQUES = {
    cata: '<path d="M7.5 1.5C9 5 9.5 8.5 9.5 12.5V22h-4v-9.5C5.5 8.5 6 5 7.5 1.5zM16.5 1.5c1.5 3.5 2 7 2 11V22h-4v-9.5c0-4 .5-7.5 2-11z"/><path class="i-bateau__pont" d="M9.5 8h5v10h-5z"/>' + voiles(10, 4),
    mono: '<path d="M12 1.2c3.3 3.7 4.9 8.4 4.9 12.9 0 3.2-.6 5.9-1.6 8.5H8.7c-1-2.6-1.6-5.3-1.6-8.5 0-4.5 1.6-9.2 4.9-12.9z"/><path class="i-bateau__pont" d="M10 16.2h4v4.6h-4z"/>' + voiles(9.6, 3),
    moteur: '<path d="M12 1.5c3.5 3 5 7 5 11.5v9H7v-9c0-4.5 1.5-8.5 5-11.5z"/><path class="i-bateau__pont" d="M9.5 10h5v7h-5z"/><path class="i-bome" d="M9.8 10.6Q12 9.4 14.2 10.6"/>'
  };
  /* Les voiles à ce cap : du côté sous le vent de l'étape, choquées selon l'allure, faseyantes face au vent, affalées au moteur. */
  function angleAuVent(cap, e) { return ((e.vent.dir - cap + 540) % 360) - 180; }
  function border(cap, e) {
    var g = navire && navire.getElement().querySelector('[data-voiles]');
    if (!g) return;
    var moteur = !e || !e.vent || e.allure === 'moteur' || cap == null;
    g.classList.toggle('i-voiles--affalees', moteur);
    if (moteur) return;
    var rel = angleAuVent(cap, e), a = Math.abs(rel), angle = a < 35 ? 4 : a < 60 ? 12 : a < 100 ? 32 : a < 140 ? 55 : 78;
    var s = rel > 0 ? -1 : 1, r = rel > 0 ? angle : -angle;   // vent de tribord (à droite de l'étrave) : voiles à bâbord
    g.classList.toggle('i-voiles--faseye', a < 35);
    ['gv', 'foc'].forEach(function (n) {
      var el = g.querySelector('[data-' + n + ']'), o = el.getAttribute('data-pivot').split(' ');
      el.setAttribute('transform', 'translate(' + o[0] + ' ' + o[1] + ') rotate(' + Math.round(n === 'foc' ? r * 0.7 : r) + ') scale(' + s + ' 1) translate(' + -o[0] + ' ' + -o[1] + ')');
    });
  }
  function allureDe(cap, e) {
    if (!e || !e.vent || cap == null || !/^(cata|mono)$/.test(demande.bateau.type)) return '';
    var a = Math.abs(angleAuVent(cap, e));
    return T('Vent {secteur}', { secteur: de(secteur(e.vent.dir)) }) + ' · ' + (e.allure === 'moteur' ? T('au moteur') : a < 45 ? T('au près') : a < 100 ? T('au travers') : a < 145 ? T('au largue') : T('vent arrière'));
  }
  function lignes() {
    return { type: 'FeatureCollection', features: programme.jours.filter(function (f) { return f.etape; }).map(function (f) {
      return { type: 'Feature', properties: { j: programme.jours.indexOf(f), nuit: f.type === 'nuit_en_mer' ? 1 : 0 }, geometry: { type: 'LineString', coordinates:
        [[lieu(f.de).lo, lieu(f.de).la]].concat(f.etape.trace, [[lieu(f.vers).lo, lieu(f.vers).la]]) } };
    }) };
  }
  function cadrer(coordonnees, anime) {
    var b = coordonnees.reduce(function (r, c) { return [Math.min(r[0], c[0]), Math.min(r[1], c[1]), Math.max(r[2], c[0]), Math.max(r[3], c[1])]; }, [180, 90, -180, -90]);
    carte.fitBounds([[b[0], b[1]], [b[2], b[3]]], { padding: 56, maxZoom: 10.5, animate: !!anime, duration: 900 });
  }
  function poser() {
    var c = getComputedStyle(racine), large = c.getPropertyValue('--large').trim() || '#0b5cad', fond = c.getPropertyValue('--surface').trim() || '#fff';
    var lagon = c.getPropertyValue('--lagon').trim() || large;
    if (carte.getSource('trace')) {
      carte.getSource('trace').setData(lignes()); carte.setFilter('trace-jour', ['==', ['get', 'j'], -1]); carte.setFilter('trace-fait', ['<', ['get', 'j'], 0]);
    } else {   // le voyage entier en clair, les jours déjà faits en plein, l'étape du jour en lagon
      carte.addSource('trace', { type: 'geojson', data: lignes() });
      carte.addLayer({ id: 'trace-fond', type: 'line', source: 'trace', paint: { 'line-color': fond, 'line-width': 6, 'line-opacity': 0.9 }, layout: { 'line-cap': 'round', 'line-join': 'round' } });
      carte.addLayer({ id: 'trace', type: 'line', source: 'trace', paint: { 'line-color': large, 'line-width': 3, 'line-opacity': 0.5 }, layout: { 'line-cap': 'round', 'line-join': 'round' } });
      carte.addLayer({ id: 'trace-fait', type: 'line', source: 'trace', filter: ['<', ['get', 'j'], 0], paint: { 'line-color': large, 'line-width': 3 }, layout: { 'line-cap': 'round', 'line-join': 'round' } });
      carte.addLayer({ id: 'trace-jour', type: 'line', source: 'trace', filter: ['==', ['get', 'j'], -1], paint: { 'line-color': lagon, 'line-width': 5 }, layout: { 'line-cap': 'round', 'line-join': 'round' } });
    }
    // Le bateau de la demande, au port de départ : il suit le jour montré, et fait la route quand on déroule le voyage.
    if (navire) navire.remove();
    var coque = document.createElement('div'), genreBateau = demande.bateau.type;
    coque.className = 'i-bateau'; coque.setAttribute('aria-hidden', 'true');
    coque.innerHTML = '<svg viewBox="0 0 24 24" focusable="false">' + COQUES[genreBateau === 'cata' || genreBateau === 'mono' ? genreBateau : 'moteur'] + '</svg>';
    navire = new maplibregl.Marker({ element: coque, rotationAlignment: 'map' }).setLngLat([lieu(demande.depart).lo, lieu(demande.depart).la]).addTo(carte);
    reperes.forEach(function (m) { m.remove(); });
    reperes = [];
    // Chaque escale : son repère de carte (D112, couche `etapes`) et, en pastille à son coin, le numéro du premier jour qu'on y passe.
    var vues = {}, etapes = { type: 'FeatureCollection', features: [] };
    programme.jours.forEach(function (f, x) {
      var cle = f.nuit || (x === programme.jours.length - 1 ? f.vers : null);
      if (!cle) return;
      var l = lieu(cle);
      if (vues[cle]) { vues[cle].setAttribute('data-jours', vues[cle].getAttribute('data-jours') + ' ' + x); return; }
      var el = document.createElement('button');
      el.type = 'button'; el.className = 'i-repere'; el.textContent = x + 1; el.title = court(cle); el.setAttribute('data-voir', x); el.setAttribute('data-jours', x);
      vues[cle] = el;
      reperes.push(new maplibregl.Marker({ element: el, offset: [13, -13] }).setLngLat([l.lo, l.la]).addTo(carte));
      etapes.features.push({ type: 'Feature', id: etapes.features.length, geometry: { type: 'Point', coordinates: [l.lo, l.la] },
                             properties: { t: l.r || (l.t === 'm' ? 'ancre' : 'port'), j: x } });
    });
    poserReperes(etapes);
    cadrer(lignes().features.reduce(function (r, f) { return r.concat(f.geometry.coordinates); }, [[lieu(demande.depart).lo, lieu(demande.depart).la]]));
    if (!sansRelief()) relief();
    if (apresCarte) { var suite = apresCarte; apresCarte = null; suite(); }
  }
  /* Les repères de carte (D112) sous les numéros des étapes : les mêmes images que les cartes de zone (reperes.py, `D.reperes`),
     80 px à pixelRatio 2, grossissent avec le zoom, sans rose des vents sous le zoom 9.5. Un repère touché ouvre son jour,
     comme sa pastille. La légende (copiée du gabarit de la page) ne montre que les repères du programme. */
  function poserReperes(points) {
    var cles = {}, attente = 0;
    points.features.forEach(function (f) { cles[f.properties.t] = 1; cles[f.properties.t + '-s'] = 1; });
    function pret() {
      if (--attente > 0 || !carte) return;
      if (carte.getSource('etapes')) { carte.getSource('etapes').setData(points); return; }
      carte.addSource('etapes', { type: 'geojson', data: points });
      carte.addLayer({ id: 'etapes', type: 'symbol', source: 'etapes', layout: {
        'icon-image': ['step', ['zoom'], ['concat', ['get', 't'], '-s'], 9.5, ['get', 't']],
        'icon-size': ['interpolate', ['linear'], ['zoom'], 7, 0.7, 12, 1, 15, 1.2],
        'icon-allow-overlap': true, 'icon-ignore-placement': true } });
      carte.on('click', 'etapes', function (e) { var j = e.features[0].properties.j; if (cine) aller(j); else { arreter(); voir(j, true); } });
      carte.on('mouseenter', 'etapes', function () { carte.getCanvas().style.cursor = 'pointer'; });
      carte.on('mouseleave', 'etapes', function () { carte.getCanvas().style.cursor = ''; });
    }
    Object.keys(cles).forEach(function (cle) {
      if (carte.hasImage(cle) || !(D.reperes || {})[cle]) return;
      attente++;
      var image = new Image(80, 80);
      image.onload = function () { if (carte && !carte.hasImage(cle)) carte.addImage(cle, image, { pixelRatio: 2 }); pret(); };
      image.onerror = pret;
      image.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(D.reperes[cle]);
    });
    if (!attente) { attente = 1; pret(); }
    var cote = racine.querySelector('.i-cote'), gabarit = racine.querySelector('[data-legende]'), ancienne = cote && cote.querySelector('.i-legende');
    if (ancienne) ancienne.remove();
    if (!cote || !gabarit) return;
    var legende = gabarit.cloneNode(true);
    legende.hidden = false; legende.removeAttribute('data-legende');
    legende.querySelectorAll('li').forEach(function (li) {
      var u = li.querySelector('use'), c = u ? (u.getAttribute('href') || '').split('#')[1] || '' : '';
      li.hidden = !cles[c.replace(/-[rs]$/, '')];
    });
    cote.insertBefore(legende, cote.querySelector('.i-carte__mention'));
  }
  /* Relief (prototype, fondateur 27/11/2026 : « la mer est plate, il n'y a pas de dénivelé ») : tuiles d'altitude Terrarium
     (AWS Terrain Tiles, ouvertes) servies par la page sous `data-relief` ; sans cet attribut, rien ne change. La mer prend la
     couleur de sa profondeur (sous les terres du fond de carte), les pentes leur ombre ; en mode cinéma, le terrain se lève
     (tuiles « terre », fond ramené à 0 m pour que le bateau reste à flot) et le ciel paraît à l'horizon. */
  /* Relief de toute la zone : deux archives PMTiles servies par un protocole « relief:// », à part du « pmtiles:// » du fond. */
  var BORNES_RELIEF = null, reliefProtocole = false, reliefArchives = null, reliefBassins = null;
  /* MapLibre 5.24 : Terrain.getTerrainData remplace la texture d'altitude d'une tuile recousue (une voisine arrivée) sans rendre
     l'ancienne, ≈ 70 textures et 18 Mo de mémoire graphique perdus par voyage (jury du 03/12 ; sur téléphone, une perte du
     contexte au bout de quelques voyages). Elle retourne d'abord à la réserve du peintre. Une fois ; API internes vérifiées. */
  function sansFuite() {
    var T = carte.terrain && Object.getPrototypeOf(carte.terrain), g = T && T.getTerrainData;
    if (typeof g !== 'function' || g.portolea) return;
    T.getTerrainData = function (id) {
      var t = this.tileManager && typeof this.tileManager.getSourceTile === 'function' && this.tileManager.getSourceTile(id, true);
      if (t && t.dem && t.demTexture && t.needsTerrainPrepare && this.painter && typeof this.painter.saveTileTexture === 'function') {
        this.painter.saveTileTexture(t.demTexture); t.demTexture = null;
      }
      return g.apply(this, arguments);
    };
    T.getTerrainData.portolea = true;
  }
  // Le contexte de la carte est-il en WebGL2 ? window.WebGL2RenderingContext existe aussi dans un navigateur qui le refuse : la
  // couche color-relief échouait alors à chaque image (carte blanche, tracé absent). Le canevas rend son contexte, ou null.
  function webgl2() { return !!carte.getCanvas().getContext('webgl2'); }
  function relief() {
    var base = racine.getAttribute('data-relief'), bassin = bassin3d();
    if (!base || !webgl2()) return false;   // la couche color-relief de MapLibre demande WebGL2
    if (carte.getSource('relief-mer')) return true;
    if (!reliefProtocole) {
      reliefProtocole = true;
      reliefArchives = new pmtiles.Protocol(); reliefBassins = {};
      var archives = reliefArchives, zero = fetch(base + 'relief-zero.webp').then(function (r) { return r.arrayBuffer(); }), index = {};
      // Un jeu plus lourd qu'un fichier en ligne (25 Mio au plus) est en parties : la première archive liste les suivantes avec le
      // numéro PMTiles de leur première tuile (etl/relief.py) ; chaque tuile est demandée à la sienne.
      var partie = function (u) {
        var m = /^pmtiles:\/\/(.+\/)(relief-[a-z-]+)\.pmtiles\/(\d+)\/(\d+)\/(\d+)$/.exec(u);
        if (!m) return Promise.resolve(u);
        index[m[2]] = index[m[2]] || archives.get(m[1] + m[2] + '.pmtiles').getMetadata().then(function (d) { return d.parties || []; }, function () { return []; });
        return index[m[2]].then(function (l) {
          var id = pmtiles.zxyToTileId(+m[3], +m[4], +m[5]), nom = m[2] + '.pmtiles', i;
          for (i = 0; i < l.length && id >= l[i][0]; i++) nom = l[i][1];
          return 'pmtiles://' + m[1] + nom + '/' + m[3] + '/' + m[4] + '/' + m[5];
        });
      };
      // Une même tuile sert l'ombrage et le terrain (deux sources, une archive) : elle partait deux fois. Gardée (les 128 dernières),
      // copiée à chaque envoi (MapLibre transfère le tampon au fil de calcul) ; sans signal d'abandon, elle reste utile à l'autre.
      var recues = new Map();
      var tuileRecue = function (v, r) {
        var p = recues.get(v);
        if (p) recues.delete(v);
        else p = archives.tile(Object.assign({}, r, { url: v }), new AbortController()).catch(function (e) { recues.delete(v); throw e; });
        recues.set(v, p);
        if (recues.size > 128) recues.delete(recues.keys().next().value);
        return p.then(function (x) { return x && x.data && x.data.byteLength ? Object.assign({}, x, { data: x.data.slice(0) }) : x; });
      };
      maplibregl.addProtocol('relief', function (r, abort) {
        var u = r.url.replace('relief://', 'pmtiles://');
        // le TileJSON rendu par la bibliothèque pointe vers « pmtiles:// » (le fond) : sans réécriture, ces tuiles ne viennent jamais
        if (r.type === 'json') return archives.tile(Object.assign({}, r, { url: u }), abort).then(function (x) {
          x.data.tiles = x.data.tiles.map(function (t) { return t.replace('pmtiles://', 'relief://'); }); return x; });
        return partie(u).then(function (v) { return tuileRecue(v, r); }).then(function (x) {
          if (x && x.data && x.data.byteLength) return x;
          // le zoom 11 n'entoure que les escales : absente, la tuile laisse MapLibre reprendre sa mère du zoom 10 (une 404 se tait)
          if (/\/11\/\d+\/\d+$/.test(u)) throw Object.assign(new Error('relief absent'), { status: 404 });
          return zero.then(function (d) { return { data: d.slice(0) }; });   // hors des escales : 0 m
        });
      });
    }
    if (!reliefBassins[bassin]) {   // les archives du bassin (D116 : un jeu par bassin), enregistrées une fois
      reliefBassins[bassin] = true;
      ['mer', 'terre'].forEach(function (j) { reliefArchives.add(new pmtiles.PMTiles(location.origin + base + 'relief-' + j + '-' + bassin + '.pmtiles')); });
    }
    var dem = function (jeu, max) { return { type: 'raster-dem', url: 'relief://' + location.origin + base + 'relief-' + jeu + '-' + bassin + '.pmtiles', encoding: 'terrarium', tileSize: 256, maxzoom: max }; };
    // l'ombrage prépare une image par tuile : au zoom 11, ≈ 30 Mo de mémoire graphique de plus, de trop sur un téléphone
    var tactile = !!(window.matchMedia && window.matchMedia('(pointer: coarse)').matches);
    carte.addSource('relief-mer', dem('mer', 8)); carte.addSource('relief-ombre', dem('terre', tactile ? 10 : 11)); carte.addSource('relief-terre', dem('terre', 11));
    var ids = carte.getStyle().layers.map(function (l) { return l.id; }), sombre = getComputedStyle(racine).colorScheme === 'dark';
    var terre = ids.filter(function (id) { return id === 'earth'; })[0], eau = ids.filter(function (id) { return /^water/.test(id); })[0];
    // la parade bascule l'opacité (plus bas) : sans transition, sinon le relief garderait en texture une image intermédiaire
    carte.addLayer({ id: 'relief-mer', type: 'color-relief', source: 'relief-mer', paint: { 'color-relief-opacity': 1, 'color-relief-opacity-transition': { duration: 0, delay: 0 },
      'color-relief-color': ['interpolate', ['linear'], ['elevation'],
      -5000, sombre ? '#041a33' : '#0a3d73', -2000, sombre ? '#07294d' : '#11589a', -600, sombre ? '#0b3d63' : '#1f7cb8', -150, sombre ? '#0f5577' : '#36a3cc',
      -30, sombre ? '#167083' : '#5cc6d6', -6, sombre ? '#1b7f8b' : '#8adbd8', 0, sombre ? '#22909a' : '#a8e7e0'] } }, terre);
    // La végétation d'après l'altitude (lot 3 : les îles étaient couleur sable) : plage et mangrove sous 6 m (le sable du fond
    // reste), verts francs au-dessus, kaki puis roche vers les sommets ; dessinée par le relief, elle redessine aussi les îlots
    // plus finement que le fond (zoom 7). L'alpha laisse voir le sable du fond sur la frange littorale.
    carte.addLayer({ id: 'relief-vegetation', type: 'color-relief', source: 'relief-ombre', paint: { 'color-relief-opacity': 1,
      'color-relief-opacity-transition': { duration: 0, delay: 0 },
      'color-relief-color': ['interpolate', ['linear'], ['elevation'],
      0, 'rgba(158, 189, 120, 0)', 4, 'rgba(158, 189, 120, 0)', 14, sombre ? 'rgba(90, 120, 70, 0.75)' : 'rgba(164, 196, 122, 0.75)',
      60, sombre ? 'rgba(66, 100, 56, 0.85)' : 'rgba(124, 170, 95, 0.85)', 250, sombre ? 'rgba(48, 82, 46, 0.9)' : 'rgba(92, 143, 78, 0.9)',
      600, sombre ? 'rgba(44, 70, 42, 0.9)' : 'rgba(84, 124, 72, 0.9)', 1000, sombre ? 'rgba(64, 76, 52, 0.85)' : 'rgba(126, 138, 96, 0.85)',
      1600, sombre ? 'rgba(84, 86, 70, 0.8)' : 'rgba(160, 156, 134, 0.8)', 2600, sombre ? 'rgba(104, 102, 92, 0.75)' : 'rgba(196, 192, 180, 0.75)'] } }, eau);
    carte.addLayer({ id: 'relief-ombre', type: 'hillshade', source: 'relief-ombre', paint: { 'hillshade-exaggeration': 0.55, 'hillshade-illumination-direction': 300,
      'hillshade-shadow-color': sombre ? '#000000' : '#5b4630', 'hillshade-highlight-color': sombre ? '#3a3a3a' : '#fffaf0', 'hillshade-accent-color': sombre ? '#111111' : '#6b5a44' } }, eau);
    // la mer laisse voir son fond, sans transition : sous le relief, une transition resterait figée dans les textures drapées
    ids.filter(function (id) { return /^water/.test(id) && carte.getLayer(id).type === 'fill'; }).forEach(function (id) {
      carte.setPaintProperty(id, 'fill-opacity-transition', { duration: 0, delay: 0 }); carte.setPaintProperty(id, 'fill-opacity', 0.15); });
    // Les parcs et réserves du fond couvrent aussi la mer (Biscayne, Los Roques, Exuma) : opaques, le bateau y semble sur la terre
    if (carte.getLayer('landuse_park')) { carte.setPaintProperty('landuse_park', 'fill-opacity-transition', { duration: 0, delay: 0 }); carte.setPaintProperty('landuse_park', 'fill-opacity', 0.2); }
    // Parade d'un défaut de MapLibre : quand les tuiles de couleur de la mer arrivent après celles du terrain, les textures drapées ne
    // sont pas refaites (mer pâle par dalles) ; un changement de peinture les y oblige. Une seule bascule par rafale (1 → 0,999, puis
    // 0,999 → 1 à la rafale suivante : chaque bascule repeint toute la pile drapée), 700 ms après sa première tuile, quand la source
    // n'a plus de tuile en route (3 s d'attente au plus).
    var refaire = null, bascule = 1, essais = 0;
    function parade() {
      refaire = null;
      try {
        if (!carte.getSource('relief-mer')) return;   // style en rechargement (perte du contexte) : les prochaines tuiles relanceront
        if (!carte.isSourceLoaded('relief-mer') && ++essais < 12) { refaire = setTimeout(parade, 250); return; }
        essais = 0; bascule = bascule === 1 ? 0.999 : 1;
        carte.setPaintProperty('relief-mer', 'color-relief-opacity', bascule);
      } catch (x) { /* style en rechargement (perte du contexte) */ }
    }
    carte.on('sourcedata', function (e) {
      if (e.sourceId === 'relief-mer' && e.tile && !refaire) refaire = setTimeout(parade, 700);
    });
    return true;
  }
  /* Le fond de carte du bassin du départ (D116) : data-fond est celui des Antilles ; `bs` nomme un autre bassin, et son archive. */
  function fondDe(l) { var f = racine.getAttribute('data-fond'); return l && l.bs ? f.replace(/[^/]+\.pmtiles$/, l.bs + '.pmtiles') : f; }
  function bassin3d() { return lieu(demande.depart).bs || 'antilles'; }
  /* Les lumières à terre la nuit (lot 3) : chaque port ou mouillage du bassin dans le cadre du voyage devient un point de
     lumière (fort pour un port, faible pour un village de mouillage), en Mercator, avec une graine stable par lieu. */
  function lumieres3d() {
    if (!D || !programme) return null;
    var la0 = 90, la1 = -90, lo0 = 180, lo1 = -180, b = lieu(demande.depart).bs || null, t = [], i, l, w, g;
    programme.jours.forEach(function (f) {
      l = lieu(f.nuit || f.vers);
      if (!l || l.lo == null) return;
      la0 = Math.min(la0, l.la); la1 = Math.max(la1, l.la); lo0 = Math.min(lo0, l.lo); lo1 = Math.max(lo1, l.lo);
    });
    if (la1 < la0) return null;
    la0 -= 1.2; la1 += 1.2; lo0 -= 1.2; lo1 += 1.2;
    for (i = 0; i < D.lieux.length && t.length < 4 * 600; i++) {
      l = D.lieux[i];
      if (l.lo == null || (l.bs || null) !== b || l.la < la0 || l.la > la1 || l.lo < lo0 || l.lo > lo1) continue;
      w = l.t === 'p' ? 1 : 0.35;   // un port éclaire, un mouillage n'a qu'un hameau
      g = (Math.abs(Math.sin(l.lo * 12.9898 + l.la * 78.233)) * 43758.5453) % 1;   // graine stable, sans horloge
      t.push((l.lo + 180) / 360, 0.5 - Math.log(Math.tan(Math.PI / 4 + l.la * Math.PI / 360)) / (2 * Math.PI), w, g);
      if (l.t === 'p') for (var j = 0; j < 4; j++) {   // le bourg autour du port : quelques foyers décalés de 300 à 800 m
        var gj = (g * 97.31 + j * 0.337) % 1, r = 0.003 + 0.005 * ((g * 53.7 + j * 0.71) % 1), az = gj * 6.2832;
        t.push((l.lo + Math.cos(az) * r + 180) / 360,
          0.5 - Math.log(Math.tan(Math.PI / 4 + (l.la + Math.sin(az) * r * 0.7) * Math.PI / 360)) / (2 * Math.PI), 0.4, gj);
      }
    }
    return t.length ? new Float32Array(t) : null;
  }
  // Le cinéma 3D partout où le relief du bassin est publié (fondateur, 17/12/2026 : « go pour le monde entier ») ; sinon la 2D.
  function sansRelief() { return (' ' + (racine.getAttribute('data-relief-bassins') || '') + ' ').indexOf(' ' + bassin3d() + ' ') < 0; }
  function tracer() {
    var outils = window.portolea.carte, conteneur = document.getElementById('i-carte'), fondUrl = fondDe(lieu(demande.depart));
    if (!outils || !conteneur || !window.fetch || carte) return;   // une seule carte : afficher() la remet en place à chaque programme
    var police = outils.polices(racine.getAttribute('data-polices'));
    Promise.all([outils.bibliotheques(), outils.fond(fondUrl)]).then(function (r) {
      if (!document.body.contains(conteneur) || carte) return;   // un nouveau programme a remplacé celui-ci
      conteneur.innerHTML = '';   // la planche du voyage laisse la place
      resultat.querySelector('[data-carte]').hidden = true;
      resultat.querySelector('[data-lire]').hidden = false;
      outils.protocoles(r[1], police);
      carte = new maplibregl.Map({ container: conteneur, style: outils.style(racine), locale: outils.TEXTES, attributionControl: { compact: true },
        center: [lieu(demande.depart).lo, lieu(demande.depart).la], zoom: 7, minZoom: 4, maxZoom: 13, cooperativeGestures: true,
        dragRotate: false, pitchWithRotate: false, touchPitch: false });
      carte.portoleaFond = fondUrl;
      carte.addControl(new maplibregl.NavigationControl({ showCompass: false }));
      carte.on('load', poser);
    }).catch(function () {   // hors ligne, ou carte refusée par le navigateur : la planche du voyage reprend sa place
      var b = resultat.querySelector('[data-carte]'), derouleur = resultat.querySelector('[data-lire]');
      if (!carte && document.body.contains(conteneur)) {
        if (!conteneur.querySelector('[data-planche]')) { conteneur.innerHTML = '<div class="i-carte__apercu" data-planche="voyage"></div>'; voyage(conteneur.firstChild); }
        if (derouleur) derouleur.hidden = true;   // « Dérouler le voyage » se joue sur la carte
        apresCarte = null;
      }
      if (!b) return;
      if (b.disabled) dire(T('Carte indisponible pour l’instant : le programme reste complet.'));
      b.hidden = false; b.disabled = false; b.lastChild.textContent = T('Carte interactive');
    });
  }
  /* Le jour montré : frise, carte du jour, repère ; `defile` fait venir la journée à l'écran. */
  function voir(x, defile) {
    var f = programme.jours[x], bouton = resultat.querySelector('.i-frise__jour[data-voir="' + x + '"]');
    resultat.querySelectorAll('.i-frise__jour').forEach(function (b) {
      b.classList.toggle('i-frise__jour--actif', b === bouton);
      if (b === bouton) b.setAttribute('aria-current', 'true'); else b.removeAttribute('aria-current');
    });
    resultat.querySelectorAll('.i-jour').forEach(function (li) { li.classList.toggle('i-jour--actif', +li.getAttribute('data-jour') === x); });
    reperes.forEach(function (m) { var el = m.getElement(); el.classList.toggle('i-repere--actif', (' ' + (el.getAttribute('data-jours') || '') + ' ').indexOf(' ' + x + ' ') >= 0); });
    if (bouton && bouton.scrollIntoView) bouton.scrollIntoView({ block: 'nearest', inline: 'center' });
    if (carte && carte.getLayer('trace-jour')) {
      var d = f.nuit ? -1 : passage(x), montre = d >= 0 ? d : x, g = programme.jours[montre], b = lieu(f.vers);   // au large : la traversée entière reste montrée
      carte.setFilter('trace-jour', ['==', ['get', 'j'], montre]);
      carte.setFilter('trace-fait', ['<', ['get', 'j'], montre]);
      if (g.etape) cadrer(route(g), !calme());
      else carte.easeTo({ center: [b.lo, b.la], zoom: Math.max(carte.getZoom(), 9.5), duration: calme() ? 0 : 900 });
      if (!lecture) placer(x, 1);
    }
    if (defile) { guide = Date.now() + 1200; document.getElementById('i-jour-' + x).scrollIntoView({ behavior: calme() ? 'auto' : 'smooth', block: 'start' }); }
  }
  /* La carte et la frise suivent la lecture : la journée qui occupe le haut de l'écran devient le jour montré. La frise ne se
     montre, collée en haut de l'écran, que pendant la lecture des journées : au-dessus, « Le voyage en un coup d'œil » dit
     déjà les jours (fondateur, 29/12/2026). */
  var veilleFrise = null;
  function suivre() {
    if (veille) veille.disconnect();
    if (veilleFrise) veilleFrise.disconnect();
    if (!window.IntersectionObserver) return;
    var courant = -1, bande = resultat.querySelector('.i-frise');
    veilleFrise = new IntersectionObserver(function (entrees) {
      bande.classList.toggle('i-frise--vue', entrees[entrees.length - 1].isIntersecting);
    }, { rootMargin: '-160px 0px -55% 0px' });
    veilleFrise.observe(resultat.querySelector('.i-jours'));
    veille = new IntersectionObserver(function (entrees) {
      if (Date.now() < guide || lecture) return;
      entrees.forEach(function (en) {
        var x = +en.target.getAttribute('data-jour');
        if (en.isIntersecting && x !== courant) { courant = x; voir(x); }
      });
    }, { rootMargin: '-30% 0px -60% 0px' });
    resultat.querySelectorAll('.i-jour').forEach(function (li) { veille.observe(li); });
  }
  /* Ce que le bateau fait le jour x : sa route (ou le point où il reste), les parts de cette route au matin et au soir, les
     milles du jour. Une traversée de plusieurs jours se partage entre ses journées. */
  function trajet(x) {
    var f = programme.jours[x], d = passage(x), m = d >= 0 ? programme.jours[d] : null, l = lieu(f.nuit || f.vers);
    if (m) { var av = avancement(m, x), de_ = x === d ? 0 : av[0], a_ = f.apresNuitEnMer ? 1 : av[1]; return { c: route(m), de: de_, a: a_, nm: m.etape.nm * (a_ - de_) }; }
    return f.etape ? { c: route(f), de: 0, a: 1, nm: f.etape.nm } : { c: [[l.lo, l.la]], de: 0, a: 0, nm: 0 };
  }
  /* Le bateau à la part t (de 0 à 1) de sa journée x, l'étrave dans le sens de la route. */
  function placer(x, t) {
    if (!navire) return;
    var s = trajet(x), q = pointSur(s.c, s.de + (s.a - s.de) * t);
    navire.setLngLat([q[0], q[1]]);
    if (q[2] != null) navire.setRotation(q[2]);
    var d = passage(x);
    border(q[2], (d >= 0 ? programme.jours[d] : programme.jours[x]).etape);
  }
  /* ---- « Dérouler le voyage » en mode cinéma (fondateur, 27/11/2026 : « l'animation est très pauvre, propose plus gaming ») ----
     La carte prend tout l'écran ; la caméra suit le bateau, inclinée dans l'axe de sa route ; le sillage se dessine derrière
     lui ; un bandeau dit le jour, le but, les milles et l'heure ; à l'arrivée, l'escale s'allume et une étiquette la nomme ;
     chaque pays nouveau imprime son tampon. Pause, ×2, jour suivant, frise des jours ; à la fin, le voyage en chiffres. On
     quitte sur le jour atteint. Sans animation (réglage du système) : un jour toutes les deux secondes, caméra à plat. */
  var cine = null, apresCarte = null;
  function arreter() {
    if (cine) quitterCinema();
    var b = racine.querySelector('[data-lire]');
    if (b) { b.disabled = false; b.innerHTML = ico('play') + '<span>' + T('Dérouler le voyage') + '</span>'; }
  }
  function derouler() {
    if (cine || (carte && !carte.style)) return;   // contexte WebGL perdu : le voyage attend que la carte revienne
    if (carte && carte.getSource('trace')) { ouvrirCinema(); return; }
    var b = racine.querySelector('[data-lire]');   // sous 1 100 px, la carte se charge au geste : le voyage part dès qu'elle est posée
    b.disabled = true; b.lastChild.textContent = T('Chargement de la carte…');
    apresCarte = function () { b.disabled = false; b.lastChild.textContent = T('Dérouler le voyage'); ouvrirCinema(); };
    tracer();
  }
  /* Une part [de, a] d'une route (parts de 0 à 1 de sa longueur), pour le sillage. */
  function troncon(c, de, a) {
    var longs = [0], total = 0, i, pts = [pointSur(c, de)];
    for (i = 1; i < c.length; i++) { total += Math.hypot((c[i][0] - c[i - 1][0]) * Math.cos(c[i][1] * Math.PI / 180), c[i][1] - c[i - 1][1]); longs.push(total); }
    for (i = 1; i < c.length - 1; i++) if (longs[i] > de * total && longs[i] < a * total) pts.push(c[i]);
    pts.push(pointSur(c, a));
    return pts.map(function (p) { return [p[0], p[1]]; });
  }
  /* ---- Cinéma 3D (cine3d.js) : chargement, entrée, sortie ---- */
  var CIEL = { 'sky-color': '#5fb4e6', 'horizon-color': '#e4f4fb', 'fog-color': '#e4f4fb', 'sky-horizon-blend': 0.6,
    'horizon-fog-blend': 0.7, 'fog-ground-blend': 0.4, 'atmosphere-blend': 0 };   // celui que pose ouvrirCinema
  // Le pion garde une taille (fondateur, 28/11 : « il change de taille ») : 92 px au zoom 10,4, soit ≈ 5 km, la plus petite que
  // donnait la V1 près des côtes. Au-delà de 10,5, les côtes du fond tournent à l'escalier.
  var ZOOM3D = 10.4, PITCH3D = 66, TAILLE3D = 92, charge3d = null, large3d = null;
  // Thème sombre : la 3D éclaire la carte avec le ciel du moment ; terre, verts et relief y prennent leur palette claire (rétablie
  // en sortant). Les verts viennent du fond clair de basemaps, comme style() de carte.js.
  var CLAIR3D = [['earth', 'fill-color', '#f1e7c9'], ['relief-mer', 'color-relief-color', ['interpolate', ['linear'], ['elevation'], -5000, '#0a3d73', -2000, '#11589a', -600, '#1f7cb8',
    -150, '#36a3cc', -30, '#5cc6d6', -6, '#8adbd8', 0, '#a8e7e0']], ['relief-ombre', 'hillshade-shadow-color', '#5b4630'],
    ['relief-ombre', 'hillshade-highlight-color', '#fffaf0'], ['relief-ombre', 'hillshade-accent-color', '#6b5a44'],
    ['relief-vegetation', 'color-relief-color', ['interpolate', ['linear'], ['elevation'],
      0, 'rgba(158, 189, 120, 0)', 4, 'rgba(158, 189, 120, 0)', 14, 'rgba(164, 196, 122, 0.75)', 60, 'rgba(124, 170, 95, 0.85)',
      250, 'rgba(92, 143, 78, 0.9)', 600, 'rgba(84, 124, 72, 0.9)', 1000, 'rgba(126, 138, 96, 0.85)',
      1600, 'rgba(160, 156, 134, 0.8)', 2600, 'rgba(196, 192, 180, 0.75)']]];
  // En 3D, les tracés s'effacent : la route faite partirait de dessous le pion comme une amarre ; le bilan les remontre.
  var TRACES3D = [['trace-fond', 'line-opacity', 0], ['trace', 'line-opacity', 0], ['trace-fait', 'line-opacity', 0]];
  function retouches3d(liste, pose) {
    liste.forEach(function (r) {
      if (!carte.getLayer(r[0])) return;
      if (pose) { r[3] = carte.getPaintProperty(r[0], r[1]); carte.setPaintProperty(r[0], r[1], r[2]); }
      else if (r.length > 3) { carte.setPaintProperty(r[0], r[1], r[3]); r.length = 3; }
    });
  }
  /* Les points au large (large.py, itineraire-large.json) : le pion de 92 px fait ≈ 5 km au zoom 10,4 ; posé sur le nœud d'un
     port, il serait sur la terre. Chaque nœud trop près de la terre dessinée a son point d'eau dégagé de 5 km (ou le plus dégagé
     des environs), et chaque arête qui toucherait la terre ses points de passage. Clés : « lon,lat » du nœud, « a>b » d'une arête. */
  function larges(j) {
    var n = j.n, k = 0, i, p, q, m = {};
    if (j.v !== 1 || j.nn !== D.noeuds.length) return false;   // fait pour un autre graphe : pas de 3D
    for (i = 0; i < n.length; i += 4) { k += n[i]; p = D.noeuds[k]; m[p[0] + ',' + p[1]] = [p[0] + n[i + 1] / 1e4, p[1] + n[i + 2] / 1e4, n[i + 3] / 10]; }
    j.a.forEach(function (a) {
      var w = [], x, y;
      p = D.noeuds[a[0]]; q = D.noeuds[a[1]]; x = Math.round(p[0] * 1e4); y = Math.round(p[1] * 1e4);
      for (i = 2; i < a.length; i += 3) { x += a[i]; y += a[i + 1]; w.push([x / 1e4, y / 1e4, a[i + 2] / 10]); }
      m[p[0] + ',' + p[1] + '>' + q[0] + ',' + q[1]] = w; m[q[0] + ',' + q[1] + '>' + p[0] + ',' + p[1]] = w.slice().reverse();
    });
    large3d = m;
    return true;
  }
  function charger3d() {   // une fois ; faux sans relief, sans WebGL2, sans fichiers, ou si le système demande moins d'animations
    var src = racine.getAttribute('data-cine3d'), lg = racine.getAttribute('data-large');
    if (!src || !lg || !cine || !cine.relief || calme() || !webgl2()) return Promise.resolve(false);
    return charge3d || (charge3d = Promise.all([new Promise(function (ok) {
      var s = document.createElement('script');
      s.src = src; s.onload = function () { ok(!!(window.portolea.cine3d && window.portolea.cine3d.scene)); };
      s.onerror = function () { ok(false); };
      document.head.appendChild(s);
    }), large3d ? true : lire_(lg).then(larges, function () { return false; })]).then(function (r) {
      if (!(r[0] && r[1])) charge3d = null;   // hors ligne : la 2D reste, on réessaiera au prochain voyage
      return r[0] && r[1];
    }));
  }
  function entrer3d() {   // après setTerrain et setSky ; rappelée par aller() (« Revoir ») : sans effet tant que le fichier manque
    var c3 = window.portolea.cine3d, i;
    if (!cine || cine.scene || cine.sans3d || !cine.relief || !large3d || !(c3 && c3.scene)) return;
    carte.setMaxPitch(80);   // 85 coupe les sommets ; remis à 60 en sortant
    try { cine.scene = c3.scene.creer(carte, { dprMax: 2, taillePx: TAILLE3D, abandon: abandon3d }); } catch (e) { cine.scene = null; }
    if (!cine.scene) { carte.setMaxPitch(60); cine.sans3d = true; return; }   // pas de WebGL2, pas de relief coloré, bateau refusé : la 2D reste
    cine.cleCiel = null; cine.etiquette3d = null; cine.pitch3d = null; cine.image3d = 0; cine.haut3d = 0;
    cine.ferl3d = null; cine.chrono3d = 0; cine.temoin3d = -1e9; cine.nuit3d = null; cine.cleHorloge = '';
    i = cine.el.querySelector('.i-cine__hud');   // l'horloge du voyage, en 3D seulement : elle remplace l'heure des chiffres
    i.classList.add('i-cine__hud--3d'); i.insertAdjacentHTML('beforeend', '<p class="i-cine__horloge" role="timer"></p>');
    cine.horloge3d = i.lastChild;
    if (!cine.etat) {   // un seul objet, réutilisé à chaque image (48 triplets pour le sillage)
      cine.etat = { bateau: { lng: 0, lat: 0, cap: 0, type: /^moteur/.test(demande.bateau.type) ? 'moteur' : demande.bateau.type,
        longueur: 12.8, vitesse: 0, moteur: false, auPort: true, ferlage: null }, vent: { dir: 80, force: 15 }, heure: 12, jour: 1, sillage: [], sillageN: 0, taillePx: TAILLE3D,
        heureSuivie: true };
      for (i = 0; i < 48; i++) cine.etat.sillage.push([0, 0, 0]);
      cine.q3 = [0, 0, 0, 99]; cine.q3a = [0, 0, 0, 99]; cine.q3b = [0, 0, 0, 99];
    }
    cine.etat.lumieres = lumieres3d();   // les villes du bassin qui s'allument à la nuit (passe « lumieres » du ciel)
    if (navire) navire.getElement().style.visibility = 'hidden';   // le pion 3D remplace le marqueur
    carte.getSource('sillage').setData({ type: 'Feature', geometry: { type: 'LineString', coordinates: [] } });   // et le sillage 2D
    if (getComputedStyle(racine).colorScheme === 'dark') {
      if (!CLAIR3D.fond) {
        CLAIR3D.fond = true;
        basemaps.layers('protomaps', basemaps.namedFlavor('light'), { lang: LANGUE.slice(0, 2) }).forEach(function (l) {
          if (/^(landcover|landuse_park|landuse_urban_green)$/.test(l.id)) CLAIR3D.push([l.id, 'fill-color', l.paint['fill-color']]);
        });
      }
      retouches3d(CLAIR3D, true);
    }
    retouches3d(TRACES3D, true);   // la scène a mis la transition du style à zéro : ces retouches sont immédiates
    // Les repères : MapLibre les voile quand le relief les couvre, une décision qui change d'une image à l'autre (ils clignotaient) ;
    // en 3D, ils ne s'effacent que sous le pion (regler3d).
    cine.rep3d = reperes.map(function (m) { m.setOpacity('1', '1'); return { sous: false, quand: -1e9 }; });
    temoin3d();
    jour3d(cine.x);
  }
  /* Les noms de la carte (pays, îles) ne s'écrivent plus sur la voile : un symbole transparent posé sur le pion, au sommet de la pile,
     placé avant eux ; MapLibre écarte en fondu ceux qui le chevauchent à l'écran. 0,9 × 2 longueurs de pion, de sous la coque à la
     tête de mât, sur le pion et sur sa route des 0,5 s à venir. Sans argument : la couche ; sinon, sa place (7 fois par seconde). */
  function temoin3d(px, k) {
    var a = [], i, v;
    if (px === undefined) {
      if (!carte.hasImage('pion-temoin')) carte.addImage('pion-temoin', { width: 9, height: 20, data: new Uint8Array(9 * 20 * 4) });
      if (!carte.getSource('pion-temoin')) carte.addSource('pion-temoin', { type: 'geojson', data: { type: 'FeatureCollection', features: [] } });
      if (!carte.getLayer('pion-temoin')) carte.addLayer({ id: 'pion-temoin', type: 'symbol', source: 'pion-temoin', layout: { 'icon-image': 'pion-temoin',
        'icon-size': TAILLE3D / 10, 'icon-anchor': 'bottom', 'icon-offset': [0, 3], 'icon-allow-overlap': true, 'icon-ignore-placement': false,
        'icon-pitch-alignment': 'viewport', 'icon-rotation-alignment': 'viewport' } });
      return;
    }
    if (cine.chrono3d - cine.temoin3d < 140 || !carte.getSource('pion-temoin')) return;
    cine.temoin3d = cine.chrono3d;
    if (carte.getLayoutProperty('pion-temoin', 'icon-size') !== px / 10) carte.setLayoutProperty('pion-temoin', 'icon-size', px / 10);
    v = cine.ms && !cine.pause ? 250 * (cine.vite ? 2 : 1) / cine.ms : 0;   // part du jour faite en 0,25 s
    for (i = 0; i < (v ? 3 : 1); i++) {
      surRoute3d(i ? part3d(cine.t + i * v) : k, cine.q3a);
      a.push({ type: 'Feature', properties: {}, geometry: { type: 'Point', coordinates: [cine.q3a[0], cine.q3a[1]] } });
    }
    carte.getSource('pion-temoin').setData({ type: 'FeatureCollection', features: a });
  }
  // La scène s'est retirée seule (deuxième perte du contexte WebGL, bateau en panne) : pas de nouvel essai avant le prochain voyage.
  function abandon3d() { if (cine) cine.sans3d = true; sortir3d(cine); }
  function sortir3d(cine) {   // finCinema, quitterCinema (AVANT setTerrain(null), le voyage déjà fermé), et abandon3d
    if (!cine || !cine.scene) return;
    var b = cine.etat.bateau;
    retouches3d(CLAIR3D, false); retouches3d(TRACES3D, false);   // avant retirer : encore sans transition
    if (carte.getLayer('pion-temoin')) carte.removeLayer('pion-temoin');
    if (carte.getSource('pion-temoin')) carte.removeSource('pion-temoin');
    if (carte.hasImage('pion-temoin')) carte.removeImage('pion-temoin');
    reperes.forEach(function (m) { m.getElement().classList.remove('i-repere--sous-bateau'); m.setOpacity('1', '0.2'); });   // les valeurs de MapLibre
    if (cine.etiquette3d) cine.etiquette3d.setOffset([0, -22]).setOpacity('1', '0.2');
    if (cine.horloge3d) { cine.horloge3d.parentNode.classList.remove('i-cine__hud--3d'); cine.horloge3d.remove(); cine.horloge3d = null; }
    if (cine.nuit3d && cine.attente > 1300) cine.attente = cine.carton ? Math.max(1300, cine.duree - cine.nuit3d.t) : 1300;   // la nuit menait l'escale : la 2D reprend son minuteur (panneau ouvert : le temps de lire qui restait)
    cine.nuit3d = null;
    try { cine.scene.retirer(); } catch (e) { /* déjà retirée (abandon) */ }
    cine.scene = null;
    carte.setSky(CIEL); carte.setMaxPitch(60);
    if (navire) {   // le marqueur 2D revient là où était le pion 3D
      navire.setLngLat([b.lng, b.lat]); navire.setRotation(b.cap);
      navire.getElement().style.visibility = '';
    }
  }
  function point3d(p) { return large3d[p[0] + ',' + p[1]] || [p[0], p[1], 99]; }   // un nœud du graphe, au large (dégagement en km)
  /* Une fois par jour (debutJour) : la route du pion 3D. Celle de l'étape du jour, ou de la traversée dont le jour fait partie
     (passage), nœud par nœud au large, avec les détours des arêtes ; ses longueurs cumulées. Un jour sur place ou d'embarquement :
     au large de l'escale de la nuit, sans rien hériter du jour d'avant, l'étrave en travers de la direction de l'escale, du côté
     du vent (la caméra, derrière le pion, voit la côte de côté : vue de face, elle passerait derrière la coque). Et le jour de
     l'année, le décalage horaire de l'étape. */
  /* La route au large rendue navigable (le pion reculait, 28/11) : sans points doublés, sans allers-retours (un nœud porté au large
     au-delà du suivant lui faisait faire demi-tour), virages arrondis pour que l'étrave suive la route. Un raccourci n'est pris que
     si chacun de ses points tient dans le cercle d'eau (dégagement moins 1 km) de l'un des trois points, ou à 1 km au plus de la
     route qu'il remplace (18 px à l'écran). Calcul en km autour du premier point. */
  function lisser3d(c) {
    var kx = 111.32 * Math.cos(c[0][1] * Math.PI / 180), ky = 110.57, p = [], o, i, j, n, a, b, q, l1, l2, ux, uy, vx, vy, t, L, w;
    function ecart(x, y, a, b) {   // distance du point (x, y) au segment a-b
      var dx = b[0] - a[0], dy = b[1] - a[1], s = dx * dx + dy * dy ? Math.max(0, Math.min(1, ((x - a[0]) * dx + (y - a[1]) * dy) / (dx * dx + dy * dy))) : 0;
      return Math.hypot(x - a[0] - s * dx, y - a[1] - s * dy);
    }
    function enEau(a, b, q) {
      for (var i = 0, x, y; i <= 10; i++) {
        x = a[0] + (q[0] - a[0]) * i / 10; y = a[1] + (q[1] - a[1]) * i / 10;
        if (Math.min(ecart(x, y, a, b), ecart(x, y, b, q)) > 1 && !([a, b, q].some(function (r) { return Math.hypot(x - r[0], y - r[1]) < r[2] - 1; }))) return false;
      }
      return true;
    }
    for (i = 0; i < c.length; i++) {
      q = [c[i][0] * kx, c[i][1] * ky, c[i][2]]; a = p[p.length - 1];
      if (!a || Math.hypot(q[0] - a[0], q[1] - a[1]) >= 0.2) p.push(q);
      else if (i === c.length - 1 && p.length > 1) p[p.length - 1] = q;   // l'arrivée l'emporte sur un point doublé
    }
    for (i = 1; i < p.length - 1;) {   // un point où la route repart à plus de 100° est sauté
      a = p[i - 1]; b = p[i]; q = p[i + 1];
      ux = b[0] - a[0]; uy = b[1] - a[1]; vx = q[0] - b[0]; vy = q[1] - b[1];
      if (ux * vx + uy * vy < -0.17 * Math.hypot(ux, uy) * Math.hypot(vx, vy) && enEau(a, b, q)) { p.splice(i, 1); i = Math.max(1, i - 1); }
      else i++;
    }
    for (i = 1, o = [p[0]]; i < p.length - 1; i++) {   // chaque virage en arc (Bézier) de b − L·u à b + L·v, un point par 11°
      a = p[i - 1]; b = p[i]; q = p[i + 1];
      l1 = Math.hypot(b[0] - a[0], b[1] - a[1]); l2 = Math.hypot(q[0] - b[0], q[1] - b[1]);
      if (l1 < 1e-6 || l2 < 1e-6) { o.push(b); continue; }   // un raccourci revenu sur ses pas
      ux = (b[0] - a[0]) / l1; uy = (b[1] - a[1]) / l1; vx = (q[0] - b[0]) / l2; vy = (q[1] - b[1]) / l2;
      t = Math.acos(Math.max(-1, Math.min(1, ux * vx + uy * vy))); L = Math.min(0.45 * l1, 0.45 * l2, 3);
      if (t < 0.05) { o.push(b); continue; }
      for (j = 0, n = Math.ceil(t / 0.2) + 1; j <= n; j++) {
        w = j / n;
        o.push([(1 - w) * (1 - w) * (b[0] - L * ux) + 2 * w * (1 - w) * b[0] + w * w * (b[0] + L * vx),
          (1 - w) * (1 - w) * (b[1] - L * uy) + 2 * w * (1 - w) * b[1] + w * w * (b[1] + L * vy), b[2]]);
      }
    }
    if (p.length > 1) o.push(p[p.length - 1]);
    return o.map(function (r) { return [r[0] / kx, r[1] / ky, r[2]]; });
  }
  function km3d(a, b) { return Math.hypot((b[0] - a[0]) * 111.32 * Math.cos(a[1] * Math.PI / 180), (b[1] - a[1]) * 110.57); }
  function jour3d(x) {
    var f = programme.jours[x], s = trajet(x), d = passage(x), m = d >= 0 ? programme.jours[d] : f, t = m.etape && m.etape.trace, b = cine.etat.bateau, i, w, c, l, z, r;
    var ici = [b.lng, b.lat];   // un jour qui part à moins de 3 km du pion le suit (jour suivant) ; sinon, c'est un saut (frise, « Revoir »)
    if (s.nm && t && t.length > 1) {
      for (i = 1, c = [point3d(t[0])]; i < t.length; i++) {
        w = large3d[t[i - 1][0] + ',' + t[i - 1][1] + '>' + t[i][0] + ',' + t[i][1]];
        if (w) c.push.apply(c, w);
        c.push(point3d(t[i]));
      }
      c = lisser3d(c);
      // une étape en baie dont les deux bouts ont le même point au large (Le Marin → Sainte-Anne) : le pion fait quand même route,
      // 1,5 à 2,5 km vers l'escale (il restait immobile, voiles hautes)
      for (i = 1, w = 0; i < c.length; i++) w += km3d(c[i - 1], c[i]);
      if (w < 1.2) {
        l = lieu(m.de); r = lieu(m.vers); c = c[0];
        z = Math.atan2((r.lo - l.lo) * Math.cos(l.la * Math.PI / 180), r.la - l.la); i = Math.max(1.5, Math.min(2.5, m.etape.nm * 1.852));
        c = [c, [c[0] + i * Math.sin(z) / (111.32 * Math.cos(c[1] * Math.PI / 180)), c[1] + i * Math.cos(z) / 110.57, Math.max(0.5, c[2] - i)]];
      }
      if (!s.de && km3d(ici, c[0]) < 3) c = lisser3d([[ici[0], ici[1], cine.q3[3]]].concat(c));   // son dégagement, à la dernière image
      r = { c: c, cum: [0], de: s.de, a: s.a, t0: 0 };
      for (i = 1; i < c.length; i++) r.cum.push(r.cum[i - 1] + km3d(c[i - 1], c[i]));
      r.km = r.cum[c.length - 1];
      for (i = 1; i < c.length; i++) r.cum[i] /= r.km || 1;
    } else {
      l = lieu(f.nuit || f.vers || demande.depart); c = point3d(D.noeuds[l.nd]);
      if (km3d(ici, c) < 3) c = [ici[0], ici[1], c[2]];
      r = { c: [c, c], cum: [0, 1], de: 0, a: 0, t0: 0, km: 0 };
      i = Math.atan2((l.lo - c[0]) * Math.cos(c[1] * Math.PI / 180), l.la - c[1]) * 180 / Math.PI + 90;
      w = ((cine.etat.vent.dir - i) % 360 + 540) % 360 - 180;
      cine.cap3d = Math.abs(w) <= 90 ? i : i + 180;
    }
    cine.r3 = r;
    // le départ et l'arrivée en douceur (0,6 s) ; au départ d'une escale, l'étrave vire d'abord sur place (regler3d)
    r.douceur = cine.ms ? Math.min(0.25, 600 / cine.ms) : 0;
    cine.saut3d = km3d(ici, surRoute3d(part3d(cine.t), cine.q3a)) > 3;
    r.vire = r.km && !s.de && !cine.saut3d && cine.t < 0.05;
    i = f.date ? Date.parse(f.date + 'T12:00:00Z') : Date.now();
    cine.jour3d = Math.floor((i - Date.UTC(new Date(i).getUTCFullYear(), 0, 0)) / 864e5);
    cine.decal3d = m.etape && m.depart != null ? I.decalage(fuseau(lieu(m.de)), m.depart) * 60000 : 0;
    // L'heure du début du jour ; si elle ne suit pas celle de l'image (frise, « Revoir », jour suivant), elle se pose d'un coup (la
    // scène fondrait le saut par le plus court chemin, le soleil reculerait), sauf moins de 2 h en avant : elle y file (regler3d).
    cine.nuit3d = null; cine.h3d = debut3d(x);
    i = ((cine.h3d - cine.etat.heure) % 24 + 24) % 24;
    cine.pose3d = i > 2 && i < 23.75;
  }
  // L'heure locale du début du jour y : son départ (minuit pour un jour au large), 8 h un jour sans route, l'embarquement le jour 0.
  // La fin de la nuit qui commence à l'heure h du jour x : le départ du lendemain, d'après les instants réels de l'arrivée et du
  // départ, sinon les dates des deux jours (un jour sur place suivi d'une traversée de nuit dure 31 h), sinon au plus près.
  function finNuit3d(x, h) {
    var f = programme.jours[x], g = programme.jours[x + 1], d = passage(x), m = d >= 0 ? programme.jours[d] : f, a = m.etape ? m.arrivee : null;
    var e = passage(x + 1), n = e >= 0 ? programme.jours[e] : g, b = trajet(x + 1).nm && n.etape ? n.depart : null, fin = debut3d(x + 1);
    if (a != null && b != null && b > a) return h + (b - a) / 36e5;
    if (f.date && g.date) return fin + 24 * Math.round((Date.parse(g.date) - Date.parse(f.date)) / 864e5);
    while (fin < h + 6) fin += 24;
    return fin;
  }
  function debut3d(y) {
    var g = programme.jours[y], s = trajet(y), d = passage(y), m = d >= 0 ? programme.jours[d] : g, e = programme.embarquement;
    if (s.nm && m.etape && m.depart != null) return ((m.depart + (m.arrivee - m.depart) * s.de + I.decalage(fuseau(lieu(m.de)), m.depart) * 60000) % 864e5) / 36e5;
    return s.nm ? 10 : y || !(e && /^\d\d?:\d\d$/.test(e.heure)) ? 8 : +e.heure.split(':')[0] + e.heure.split(':')[1] / 60;
  }
  /* La nuit à l'escale : l'heure file (heures par seconde, à ×1) lentement quand le soleil est entre 5° et -8° (coucher, aube),
     12 fois plus vite en plein jour et en pleine nuit : ≈ 3 s de l'arrivée de 15 h au départ de 10 h. Hauteur du soleil comme
     ciel.js. */
  function filer3d(h, lat) {
    var p = lat * Math.PI / 180, dec = -0.4091 * Math.cos(2 * Math.PI * (cine.jour3d + 10) / 365), e, x;
    e = Math.asin(Math.sin(p) * Math.sin(dec) + Math.cos(p) * Math.cos(dec) * Math.cos((h - 12) * Math.PI / 12)) * 180 / Math.PI;
    x = Math.min(1, e > 5 ? (e - 5) / 8 : e < -8 ? (-8 - e) / 8 : 0);
    return 1.6 + 10.4 * x * x * (3 - 2 * x);
  }
  // La part de la route 3D au temps t du jour (cine.t) : rien tant que l'étrave vire (t0), puis départ et arrivée en douceur. Au
  // large (traversée, d'un jour à l'autre à minuit), ni l'un ni l'autre : le pion file, et la route d'avant le jour (u < 0) porte
  // le sillage.
  function part3d(t) {
    var r = cine.r3, a = r.de ? 0 : r.douceur, b = r.a < 1 ? 0 : r.douceur, u = Math.min(1, Math.max(r.de ? -1 : 0, (t - r.t0) / (1 - r.t0)));
    u = a && u < a ? u * u / (2 * a) : b && u > 1 - b ? 1 - a / 2 - b / 2 - (1 - u) * (1 - u) / (2 * b) : u - a / 2;
    return r.de + (r.a - r.de) * u / (1 - a / 2 - b / 2);
  }
  function surRoute3d(k, o) {   // o ← [lng, lat, cap, dégagement] à la part k de la route 3D, sans allocation
    var r = cine.r3, c = r.c, u = r.cum, lo = 0, hi = u.length - 1, m, f;
    k = Math.min(1, Math.max(0, k));
    while (hi - lo > 1) { m = (lo + hi) >> 1; if (u[m] <= k) lo = m; else hi = m; }
    f = u[hi] > u[lo] ? (k - u[lo]) / (u[hi] - u[lo]) : 0;
    o[0] = c[lo][0] + (c[hi][0] - c[lo][0]) * f; o[1] = c[lo][1] + (c[hi][1] - c[lo][1]) * f;
    if (c[hi][0] !== c[lo][0] || c[hi][1] !== c[lo][1]) o[2] = Math.atan2((c[hi][0] - c[lo][0]) * Math.cos(c[lo][1] * Math.PI / 180), c[hi][1] - c[lo][1]) * 180 / Math.PI;
    if (o.length > 3) o[3] = c[lo][2] + (c[hi][2] - c[lo][2]) * f;
    return o;
  }
  // L'étrave : la direction de la route entre les parts k1 et k2 (null si elles se confondent).
  function cap3d(k1, k2) {
    var a = surRoute3d(k1, cine.q3a), b = surRoute3d(k2, cine.q3b);
    return a[0] === b[0] && a[1] === b[1] ? null : Math.atan2((b[0] - a[0]) * Math.cos(a[1] * Math.PI / 180), b[1] - a[1]) * 180 / Math.PI;
  }

  /* ---- À chaque image (avancer), à la place du jumpTo de la 2D : l'état, la caméra, la scène, le ciel ---- */
  function regler3d(dt) {
    var e = cine.etat, b = e.bateau, s = cine.s, f = cine.f, d = passage(cine.x), m = d >= 0 ? programme.jours[d] : f, leg = m.etape;
    var r = cine.r3, i, j, n, v, w, z, pas, tt, p, o, h, px, x, y, k, q;
    cine.chrono3d += dt;
    // Au départ d'une escale, l'étrave vire d'abord sur place ; la route se fait dans le temps qui reste (le pion reculait en virant).
    w = r.km ? Math.min(0.5, 0.4 / r.km) : 0;   // 0,4 km de route
    if (r.vire) {
      x = cap3d(r.de, r.de + w);
      if (x != null && Math.abs(((x - b.cap) % 360 + 540) % 360 - 180) > 20 && cine.t < 0.4) r.t0 = cine.t; else r.vire = false;
    }
    k = part3d(cine.t); q = surRoute3d(k, cine.q3);
    // L'étrave suit la route d'où le pion était 0,3 s plus tôt à où il sera 0,3 s plus tard : elle entre dans les virages en avance,
    // même à 15 km/s ; au mouillage, son cap. 360°/s au plus (rien ne pivote d'un coup), posée d'un coup après un saut.
    v = cine.ms ? 300 * (cine.vite ? 2 : 1) / cine.ms : 0;
    x = !r.km ? cine.cap3d : cap3d(part3d(cine.t - v), part3d(cine.t + v));
    if (x == null && r.km) x = cap3d(Math.max(0, k - w), Math.min(1, k + w));
    if (x == null) x = b.cap;
    y = ((x - b.cap) % 360 + 540) % 360 - 180;
    b.lng = q[0]; b.lat = q[1]; b.cap = cine.image3d && !cine.saut3d ? (b.cap + Math.max(-0.36 * dt, Math.min(0.36 * dt, y)) + 360) % 360 : (x + 360) % 360;
    cine.saut3d = false;
    // au large à minuit, pas d'escale : le jour suivant part à l'image suivante (la 2D garde sa pause), feux de route allumés
    if (cine.attente > 0 && s.nm && s.a < 1) cine.attente = 1e-3;
    b.auPort = !s.nm || (cine.attente > 0 && s.a >= 1) || cine.fin;
    b.moteur = b.type === 'moteur' || !!(leg && leg.allure === 'moteur');
    // en pause, en virant et aux escales, le bateau s'arrête avec le décor : gîte, vague d'étrave et sillage s'éteignent en une seconde
    v = b.auPort || !leg || cine.pause || r.vire ? 0 : leg.nm / Math.max(leg.heures, 0.1);
    b.vitesse += Math.max(-8 * dt / 1000, Math.min(8 * dt / 1000, v - b.vitesse));
    // L'heure locale : en route, celle de l'horaire de l'étape (sans dates, de 10 h à 15 h) ; un jour sans route, son début (debut3d).
    // À l'escale du soir (pas au large, pas le dernier jour), la nuit se joue : l'heure file jusqu'au départ du lendemain, et c'est
    // elle qui clôt l'escale : la page la tient ouverte jusque-là. La scène ne fond aucun saut (heureSuivie) : la page mène l'heure.
    if (!s.nm) h = cine.h3d;
    else if (leg && m.depart != null) h = ((m.depart + (m.arrivee - m.depart) * k + cine.decal3d) % 864e5) / 36e5;
    else h = 10 + 5 * cine.t;
    // un saut en avant de moins de 12 h (une image lente, un jour qui commence un peu plus tard) : l'heure y file à 6 h par seconde
    y = ((h - e.heure) % 24 + 24) % 24; w = 6 * dt * (cine.vite ? 2 : 1) / 1000;
    if (!cine.pose3d && y > w && y < 12) h = e.heure + w;
    if (cine.attente > 0 && (!s.nm || s.a >= 1) && cine.x < programme.jours.length - 1) {
      n = cine.nuit3d;
      if (!n) {
        n = cine.nuit3d = { h: h, fin: finNuit3d(cine.x, h), titre: false, k: 1, t: 0, ms: 0 };
        if (cine.carton) {   // la nuit dure le temps de lire le panneau d'escale : son heure file d'autant moins vite (ms à ×1)
          for (x = h; x < n.fin; x += 0.05) n.ms += 50 / filer3d(x, b.lat);
          n.t = Math.max(0, cine.duree - cine.attente);   // le premier jour, la 2D a déjà compté le temps du chargement de la 3D
          if (n.ms) { n.k = Math.min(1, n.ms / (cine.duree - n.t)); n.ms = n.t + n.ms / n.k; }
        }
      }
      if (!cine.pause) { n.h = Math.min(n.fin, n.h + n.k * filer3d(n.h, b.lat) * dt * (cine.vite ? 2 : 1) / 1000); n.t += dt * (cine.vite ? 2 : 1); }
      h = n.h; cine.attente = n.h < n.fin ? 1e9 : 1e-3;
    }
    e.heure = h % 24; e.jour = cine.jour3d;
    // voiles : hautes en route ; ferlées en 0,8 s au moteur et à l'arrêt (jour sans navigation, nuit à l'escale, arrivée du dernier
    // jour) ; hissées au départ
    x = b.moteur || b.auPort ? 1 : 0;
    cine.ferl3d = cine.ferl3d == null ? x : cine.ferl3d + Math.max(-dt / 800, Math.min(dt / 800, x - cine.ferl3d));
    b.ferlage = cine.ferl3d;
    if (leg && leg.vent) { e.vent.dir = leg.vent.dir; e.vent.force = leg.vent.force || 15; }
    // Le sillage : 48 points sur 5 longueurs de pion à l'écran, 1,5 s au moins, au plus un point par 0,45 s (triplets réutilisés).
    z = 40075016.7 * Math.cos(b.lat * Math.PI / 180) / (512 * Math.pow(2, carte.getZoom()));   // m par px CSS
    n = 0;
    if (!b.auPort && cine.ms && r.km) {
      v = r.km * 1000 * (r.a - r.de) / (cine.ms / 1000 / (cine.vite ? 2 : 1));   // m/s dans le monde
      pas = Math.min(20, Math.max(1.5, 5 * e.taillePx * z / Math.max(v, 1))) / 47;
      w = 0.04 * e.taillePx * z / 1000;   // km : un point à moins de 4 % du pion du précédent est sauté
      for (i = 0; i < 48; i++) {
        tt = cine.t - i * pas * 1000 * (cine.vite ? 2 : 1) / cine.ms;
        if (tt < r.t0 && !r.de) break;
        // au départ (en douceur), les points s'entassaient au mouillage : le ruban repassait sur lui-même, une plaque d'écume y restait
        p = surRoute3d(part3d(tt), e.sillage[n]);
        if (n && km3d(e.sillage[n - 1], p) < w) continue;
        p[2] = i * pas; n++;
      }
    }
    e.sillageN = n;
    camera3d(dt);
    e.lisser = !cine.pose3d; cine.pose3d = false;   // un saut d'heure (jour3d) : posé d'un coup, sans fondu
    px = cine.scene.regler(e);   // la longueur du pion à cette image, en px CSS
    // Le ciel et le brouillard de MapLibre suivent la lumière : sans clé « -transition » (la scène met la transition du style à
    // zéro), et seulement quand le style est en place (pas pendant son rechargement après une perte du contexte WebGL).
    var so = cine.scene.soleil();
    if (so && so.carte && so.carteCle !== cine.cleCiel && cine.scene.pret()) {
      cine.cleCiel = so.carteCle;
      carte.setSky(Object.assign({}, CIEL, so.carte));
    }
    // L'horloge : l'heure de l'image aux 5 minutes, soleil levé ou lune (dix fois par seconde au plus : la nuit file vite).
    h = Math.floor(e.heure * 12) * 5; x = !!so && so.elevation < -0.8;
    // le soleil couché pendant l'escale, le bandeau le dit : la journée finit, la nuit commence
    if (x && cine.nuit3d && !cine.nuit3d.titre) {
      cine.nuit3d.titre = true; o = f.nuit || f.vers || demande.depart;
      cine.el.querySelector('.i-cine__titre').innerHTML = '<span class="i-cine__jour">' + T('Jour {n}', { n: cine.x + 1 }) + '</span> '
        + (lieu(o).t === 'm' ? T('Nuit au mouillage, {lieu}', { lieu: esc(court(o)) }) : T('Nuit au port, {lieu}', { lieu: esc(court(o)) }));
    }
    if (cine.horloge3d && h + '' + x !== cine.cleHorloge && cine.chrono3d - (cine.tHorloge || 0) > 90) {
      cine.cleHorloge = h + '' + x; cine.tHorloge = cine.chrono3d;
      cine.horloge3d.classList.toggle('i-cine__horloge--nuit', x);
      cine.horloge3d.innerHTML = ico(x ? 'moon' : 'sun') + '<span>' + Math.floor(h / 60) + ' h ' + ('0' + h % 60).slice(-2) + '</span>';
    }
    // Les repères HTML passent au-dessus du canevas : ceux que le pion recouvre à l'écran (coque et mât) s'effacent, une image
    // sur quatre, avec une marge plus large pour reparaître que pour s'effacer et 0,8 s au moins entre deux bascules (ils
    // clignotaient) ; l'étiquette d'arrivée se pose au-dessus du mât, à la hauteur qu'il a à cette inclinaison, sans couvrir le feu
    // de mouillage de sa tête.
    h = 1.5 * px * Math.sin(carte.getPitch() * Math.PI / 180) / Math.sin(PITCH3D * Math.PI / 180);
    if (!(cine.image3d++ & 3)) {
      p = carte.project([b.lng, b.lat]);
      for (i = 0; i < reperes.length && i < cine.rep3d.length; i++) {
        o = carte.project(reperes[i].getLngLat()); x = o.x - p.x; y = o.y - p.y; j = cine.rep3d[i]; w = j.sous ? 28 : 12;
        v = Math.abs(x) < 0.45 * px + w && y > -h - w && y < 0.3 * px + w;
        if (v !== j.sous && cine.chrono3d - j.quand > 800) { j.sous = v; j.quand = cine.chrono3d; reperes[i].getElement().classList.toggle('i-repere--sous-bateau', v); }
      }
    }
    if (cine.etiquette && (cine.etiquette3d !== cine.etiquette || Math.abs(h - cine.haut3d) > 2)) {
      if (cine.etiquette3d !== cine.etiquette) cine.etiquette.setOpacity('1', '1');   // pas de voile du relief (clignotement)
      cine.etiquette3d = cine.etiquette; cine.haut3d = h;
      cine.etiquette.setLngLat([b.lng, b.lat]).setOffset([0, -Math.round(h + 0.12 * px)]);
    }
    temoin3d(px, k);
  }
  // Caméra 3D : centrée sur le bateau, cap de la route moins 20° (trois quarts arrière), lissé, 25°/s au plus (plus vite pour un
  // grand écart : l'entrée en 3D pivote d'un demi-tour en 1,5 s) ; pitch 66 ; zoom 10,4 en route et sur une escale courte (rien ne
  // pompe sur une escale de 1,3 s), 11 pendant la nuit au mouillage : l'île grandit face au pion de taille fixe (lot 3, les
  // petites îles passaient sous la coque) et le relief du zoom 11 la dessine ; rejoint à 3 niveaux/s au plus.
  function camera3d(dt) {
    var b = cine.etat.bateau, s = dt / 1000, e = ((b.cap - 20 - cine.cap) % 360 + 540) % 360 - 180, l = (25 + 0.6 * Math.abs(e)) * s;
    cine.cap += Math.max(-l, Math.min(l, e * 0.06));
    cine.zoom += Math.max(-3 * s, Math.min(3 * s, ((cine.nuit3d ? 11 : ZOOM3D) - cine.zoom) * 0.08));
    cine.pitch3d = (cine.pitch3d || carte.getPitch()) + Math.max(-30 * s, Math.min(30 * s, PITCH3D - (cine.pitch3d || carte.getPitch())));
    cine.centre[0] = b.lng; cine.centre[1] = b.lat;
    carte.jumpTo({ center: cine.centre, zoom: cine.zoom, bearing: cine.cap, pitch: cine.pitch3d });
  }
  function ouvrirCinema() {
    var cote = racine.querySelector('.i-cote'), hote = document.getElementById('i-carte'), jours = programme.jours, cumul = [0];
    jours.forEach(function (f, x) { cumul.push(cumul[x] + trajet(x).nm); });
    var c = carte.getCenter();
    cine = lecture = { x: 0, t: 0, ms: 0, attente: 0, pause: false, vite: false, cumul: cumul, pays: [], inertes: [], dernier: null,
      centre: [c.lng, c.lat], zoom: carte.getZoom(), cap: carte.getBearing(), cible: null, etiquette: null, fin: false };
    if (!carte.getSource('sillage')) {
      carte.addSource('sillage', { type: 'geojson', data: { type: 'Feature', geometry: { type: 'LineString', coordinates: [] } } });
      var sous = carte.getLayer('etapes') ? 'etapes' : undefined;   // le sillage passe sous les repères des escales (D112)
      carte.addLayer({ id: 'sillage-ecume', type: 'line', source: 'sillage', paint: { 'line-color': '#ffffff', 'line-width': 12, 'line-blur': 6, 'line-opacity': 0.75 },
        layout: { 'line-cap': 'round', 'line-join': 'round' } }, sous);
      carte.addLayer({ id: 'sillage', type: 'line', source: 'sillage', paint: { 'line-color': getComputedStyle(racine).getPropertyValue('--lagon').trim() || '#0b8a9c', 'line-width': 5 },
        layout: { 'line-cap': 'round', 'line-join': 'round' } }, sous);
    }
    var el = cine.el = document.createElement('div');
    el.className = 'i-cine';
    el.innerHTML = '<div class="i-cine__haut"><ol class="i-cine__passeport" aria-label="' + esc(T('Pays visités')) + '"></ol><div class="i-cine__commandes">'
      + '<button type="button" class="i-cine__btn" data-cine="pause" aria-label="' + esc(T('Pause')) + '">' + ico('pause') + '</button>'
      + '<button type="button" class="i-cine__btn i-cine__btn--texte" data-cine="vite" aria-pressed="false" aria-label="' + esc(T('Deux fois plus vite')) + '">×2</button>'
      + '<button type="button" class="i-cine__btn" data-cine="suivant" aria-label="' + esc(T('Jour suivant')) + '">' + ico('chevron-right') + '</button>'
      + '<button type="button" class="i-cine__btn" data-cine="quitter" aria-label="' + esc(T('Quitter le voyage déroulé')) + '">' + ico('x') + '</button></div></div>'
      + '<div class="i-cine__bas"><div class="i-cine__hud"><p class="i-cine__titre" aria-live="polite"></p><p class="i-cine__chiffres"></p></div>'
      + '<ol class="i-cine__frise" aria-label="' + esc(T('Les jours du voyage')) + '">' + jours.map(function (f, x) {
        return '<li><button type="button" data-cine-jour="' + x + '" aria-label="' + esc(T('Jour {n}', { n: x + 1 })) + ', ' + esc(court(f.nuit || f.vers || demande.depart)) + '"></button></li>';
      }).join('') + '</ol></div>';
    hote.appendChild(el);
    el.addEventListener('click', clicCinema);
    document.addEventListener('keydown', toucheCinema);
    cote.classList.add('i-cote--cinema');
    cote.setAttribute('role', 'dialog'); cote.setAttribute('aria-modal', 'true'); cote.setAttribute('aria-label', T('Le voyage déroulé'));
    for (var n = cote; n && n.parentNode && n !== document.body; n = n.parentNode) Array.prototype.forEach.call(n.parentNode.children, function (s) {
      if (s !== n && !s.inert && !/^(SCRIPT|DIALOG)$/.test(s.tagName)) { s.inert = true; cine.inertes.push(s); }   // la fenêtre d'envoi reste utilisable
    });
    document.documentElement.classList.add('i-sans-defilement');
    if (navire && navire.setPitchAlignment) navire.setPitchAlignment('viewport');   // vu de dessus et face à la caméra : pas écrasé par l'inclinaison
    cine.relief = !sansRelief() && relief() && !calme();
    if (cine.relief) try {   // un relief qui ne se charge pas laisse le voyage à plat
      carte.setTerrain({ source: 'relief-terre', exaggeration: 1.8 });
      sansFuite();
      carte.setSky({ 'sky-color': '#5fb4e6', 'horizon-color': '#e4f4fb', 'fog-color': '#e4f4fb', 'sky-horizon-blend': 0.6, 'horizon-fog-blend': 0.7, 'fog-ground-blend': 0.4, 'atmosphere-blend': 0 });
    } catch (e) { cine.relief = false; }
    charger3d().then(function (ok) {   // la 2D tourne pendant le chargement ; la 3D entre quand les tuiles de la vue sont là (1 s au plus)
      var t0 = Date.now();
      (function attendre() {
        if (!ok || !cine || cine.el !== el) return;
        if (carte.areTilesLoaded() || Date.now() - t0 > 1000) { entrer3d(); placerCinema(); } else setTimeout(attendre, 50);
      })();
    });
    carte.resize();
    aller(0);
    el.querySelector('[data-cine="pause"]').focus();
    (function image(ts) {
      if (!cine || cine.el !== el) return;
      var dt = cine.dernier == null ? 16 : Math.min(100, ts - cine.dernier);
      cine.dernier = ts;
      try { avancer(dt); } catch (e) { /* filet : la boucle d'images ne doit pas mourir */ }
      cine.image = requestAnimationFrame(image);
    })(performance.now());
  }
  /* Le voyage repris au jour x : escales allumées, tampons et sillage des jours d'avant, sans animation. */
  function aller(x) {
    var jours = programme.jours;
    cine.fin = false; cine.x = x;
    var fin = cine.el.querySelector('.i-cine__fin');
    if (fin) { if (question && fin.contains(question)) fermerQuestion(); fin.parentNode.removeChild(fin); }
    cine.el.classList.remove('i-cine--fin');
    reperes.forEach(function (m) { m.getElement().classList.remove('i-repere--vu', 'i-repere--actif'); });
    cine.pays = []; cine.el.querySelector('.i-cine__passeport').innerHTML = '';
    for (var i = 0; i < x; i++) allumer(i, false);
    if (cine.relief) entrer3d();
    debutJour(x);
  }
  function debutJour(x) {
    var f = programme.jours[x], s = trajet(x), d = passage(x), montre = d >= 0 ? d : x;
    cine.x = x; cine.t = 0; cine.attente = 0; cine.s = s; cine.f = f;
    cine.ms = calme() || !s.nm ? 0 : Math.min(7000, Math.max(2500, s.nm * 90));
    if (cine.etiquette) { cine.etiquette.remove(); cine.etiquette = null; }
    retirerEscale();
    // La photo de l'escale du soir se charge pendant la route (mêmes tailles que vue()) : le panneau l'affiche dès l'arrivée.
    var soir = s.nm && (f.nuit || (x === programme.jours.length - 1 && f.vers)), ph = soir && photoDe(soir);
    if (ph) document.createElement('div').innerHTML = image(ph.photo, '(min-width: 1100px) 660px, 100vw', '', true);
    ['trace-fond', 'trace', 'trace-fait'].forEach(function (id) { carte.setFilter(id, ['<', ['get', 'j'], montre]); });   // la route à venir ne se voit pas
    carte.setFilter('trace-jour', ['==', ['get', 'j'], -1]);
    var vers = d >= 0 ? programme.jours[d].vers : f.vers, ici = f.nuit || f.vers || demande.depart;
    cine.el.querySelector('.i-cine__titre').innerHTML = '<span class="i-cine__jour">' + T('Jour {n}', { n: x + 1 }) + '</span> '
      + (s.nm ? (d >= 0 && !f.apresNuitEnMer ? T('En mer, cap sur {lieu}', { lieu: esc(court(vers)) }) : T('Cap sur {lieu}', { lieu: esc(court(vers)) })) : (x ? T('Journée sur place, {lieu}', { lieu: esc(court(ici)) }) : T('Embarquement, {lieu}', { lieu: esc(court(ici)) })));
    cine.el.querySelectorAll('[data-cine-jour]').forEach(function (b, i) {
      b.className = i < x ? 'i-cine__fait' : i === x ? 'i-cine__courant' : '';
      if (i === x) b.setAttribute('aria-current', 'true'); else b.removeAttribute('aria-current');
    });
    if (s.nm) {   // le cadrage de l'étape, gardé pendant qu'on la fait ; la caméra y glisse
      var b = s.c.reduce(function (r, p) { return [Math.min(r[0], p[0]), Math.min(r[1], p[1]), Math.max(r[2], p[0]), Math.max(r[3], p[1])]; }, [180, 90, -180, -90]);
      var cam = carte.cameraForBounds([[b[0], b[1]], [b[2], b[3]]], { padding: { top: 90, bottom: 170, left: 40, right: 40 } });
      cine.zoomCible = Math.min(11, Math.max(6.5, (cam ? cam.zoom : 9) - (calme() ? 0 : 0.5)));
    } else cine.zoomCible = 11;
    if (cine.scene) jour3d(x);
    placerCinema();
    if (!cine.ms) arriver();
  }
  /* Le bateau à la part t de sa journée ; la caméra le suit, un peu en avant vers le but, le cap en haut de l'écran. */
  function placerCinema() {
    var s = cine.s, k = s.de + (s.a - s.de) * cine.t, q = pointSur(s.c, k), but = pointSur(s.c, s.a), f = cine.f;
    var leg = (passage(cine.x) >= 0 ? programme.jours[passage(cine.x)] : f).etape;
    if (navire && !cine.scene) { navire.setLngLat([q[0], q[1]]); if (q[2] != null) navire.setRotation(q[2]); border(q[2], s.nm ? leg : null); }   // au port, voiles affalées
    if (s.nm && !cine.scene) carte.getSource('sillage').setData({ type: 'Feature', geometry: { type: 'LineString', coordinates: troncon(s.c, 0, k) } });
    cine.cible = s.nm ? [q[0] + (but[0] - q[0]) * 0.35, q[1] + (but[1] - q[1]) * 0.35, q[2]] : [q[0], q[1], null];
    var d = passage(cine.x), m = d >= 0 ? programme.jours[d] : f, faits = s.nm * cine.t, quand = '';
    if (s.nm && m.etape && m.depart != null && !cine.scene) quand = heure(heureLocale(m.depart + (m.arrivee - m.depart) * k, lieu(m.de)));   // en 3D, l'horloge du bandeau
    cine.el.querySelector('.i-cine__chiffres').innerHTML = (s.nm ? '<span>' + nombre(faits, faits < 10 ? 1 : 0) + ' / ' + milles(s.nm, 0) + '</span>' : '<span>' + (cine.x ? T('Nuit sur place') : T('Nuit à bord avant le départ')) + '</span>')
      + (quand ? '<span>' + quand + '</span>' : '') + (s.nm && allureDe(q[2], leg) ? '<span>' + allureDe(q[2], leg) + '</span>' : '') + (cine.cumul[cine.x] + faits ? '<span>' + T('{distance} depuis le départ', { distance: milles(cine.cumul[cine.x] + faits, 0) }) + '</span>' : '');
  }
  function arriver() {
    allumer(cine.x, true);
    cine.attente = calme() ? 2000 : cine.cible && cine.s.nm ? 1300 : 1500;
    // Le panneau d'escale se lit le temps de l'escale : la pause d'arrivée en 2D, la nuit en 3D, qui s'étire d'autant (regler3d).
    if (cine.carton) cine.attente = cine.duree;
  }
  /* L'escale du soir s'allume ; à l'arrivée, son étiquette (nom, île, pictos), son panneau et, au premier soir dans un pays, son tampon. */
  function allumer(x, anime) {
    var f = programme.jours[x], cle = f.nuit || (x === programme.jours.length - 1 ? f.vers : null);
    reperes.forEach(function (m) { var e = m.getElement(); if ((' ' + e.getAttribute('data-jours') + ' ').indexOf(' ' + x + ' ') >= 0) e.classList.add('i-repere--vu'); });
    if (!cle) return;
    var l = lieu(cle);
    if (cine.pays.indexOf(l.p) < 0) {
      cine.pays.push(l.p);
      cine.el.querySelector('.i-cine__passeport').insertAdjacentHTML('beforeend', '<li class="i-tampon' + (anime && x ? ' i-tampon--frappe' : '') + '">'
        + drapeau(l.p) + '<span>' + esc(pays(l.p)) + '</span></li>');
    }
    if (!anime || (!trajet(x).nm && x)) return;   // un jour sur place : l'escale est déjà nommée
    var pictos = [repereDe(l, 18)], e = document.createElement('div');
    if (f.avit && f.avit.ici) pictos.push(ico('shopping-basket'));
    if (entrees(x).some(function (fo) { return fo.type === 'entree'; })) pictos.push(ico('stamp'));
    e.className = 'i-cine__etiquette';
    e.innerHTML = '<div class="i-cine__carton"><span class="i-cine__nom"><strong>' + esc(court(cle)) + '</strong><span>' + esc(ile(l)) + '</span><span class="i-cine__pictos">' + pictos.join('') + '</span></span></div>';
    cine.etiquette = new maplibregl.Marker({ element: e, anchor: 'bottom', offset: [0, -22] }).setLngLat([l.lo, l.la]).addTo(carte);
    if (x < programme.jours.length - 1 || cle !== demande.depart) escale(x, cle);   // de retour à la base, le bilan suit : pas de panneau
  }
  /* Le panneau de l'escale (D144, fondateur, 29/12/2026) : à l'arrivée, tout ce que la page sait du lieu, dans l'ordre où on le regarde. Ses
     photos, son nom et son Portolea score, le rendez-vous de cette nuit-là, puis les blocs de la feuille du jour, tels quels (le
     mouillage ou le port et ses faits, à faire, à terre, avitaillement, vidéos) ; sans photo, les vidéos montent en tête. Le film
     repart seul à la fin de l'escale (la jauge du pied) ; un geste dans le panneau le met en pause, le temps de lire. */
  function escale(x, cle) {
    var f = programme.jours[x], l = lieu(cle), vues = photoDe(cle) ? vue(f, x, cle) : '', films = blocVideos(cle), ca = document.createElement('aside');
    if (vues.indexOf('<figure') !== 0) vues = '';   // sans photo, la feuille dessine une planche ; ici, la carte est déjà derrière
    ca.className = 'i-cine__escale'; ca.setAttribute('aria-label', court(cle));
    ca.innerHTML = '<div class="i-cine__escale-corps">' + vues
      + '<header class="i-cine__escale-tete"><div><h3 class="i-jour__titre">' + esc(court(cle)) + '</h3>'
      + '<p class="i-jour__lieu">' + drapeau(l.p) + '<span>' + esc(ile(l)) + (ile(l) !== pays(l.p) ? ', ' + esc(pays(l.p)) : '') + '</span></p></div>'
      + (l.note != null && f.nuit ? '<p class="i-cine__escale-note"><strong>' + nombre(l.note) + '<small>/10</small></strong><span>Portolea score</span></p>' : '') + '</header>'
      + (agendaJours[x] ? '<div class="i-cine__escale-agenda">' + agendaJours[x] + '</div>' : '') + (vues ? '' : films)
      + blocMouillage(cle, f.rouleuse) + blocFaire(cle, x).replace(' data-agenda="' + x + '"', '') + blocTerre(cle) + (f.nuit ? blocVivres(f, x) : '') + (vues ? films : '') + '</div>'
      + '<div class="i-cine__escale-pied"><span class="i-cine__escale-temps" aria-hidden="true"><i></i></span>'
      + '<button type="button" class="n-btn n-btn--discret" data-cine="replier">' + T('Fermer') + '</button>'
      + '<button type="button" class="n-btn n-btn--primaire" data-cine="suivant">' + T('Jour suivant') + ico('chevron-right') + '</button></div>';
    // Un geste dans le panneau (toucher, molette, clavier) : le film attend. La feuille du téléphone, elle, ne s'agrandit qu'une fois
    // le geste fini (clic, défilement, molette) : agrandie dès l'appui, elle glissait sous le doigt et le clic touchait autre chose.
    function geste(g) {
      if (cine.carton !== ca || g.target.closest('[data-cine]')) return;
      if (!cine.pause) { pauser(true); cine.tenu = true; }
      if (g.type !== 'pointerdown' && g.type !== 'focusin') ca.classList.add('i-cine__escale--tenue');
    }
    ['pointerdown', 'wheel', 'focusin', 'click'].forEach(function (ev) { ca.addEventListener(ev, geste, { passive: true }); });
    ca.querySelector('.i-cine__escale-corps').addEventListener('scroll', geste, { passive: true });
    cine.el.appendChild(ca); cine.el.classList.add('i-cine--escale');
    cine.carton = ca; cine.jauge = ca.querySelector('.i-cine__escale-temps i');
    cine.duree = Math.min(9000, 4000 + 8 * ca.textContent.length + (vues || films ? 2000 : 0));   // ms à ×1 : le temps d'un coup d'œil, plus court quand il y a peu à lire
  }
  /* Le panneau s'en va : au jour suivant, au bilan, ou fermé par le lecteur (l'escale reprend alors son pas d'avant). S'il tenait
     le film en pause, le film repart. */
  function retirerEscale(ferme) {
    var ca = cine.carton, b;
    if (!ca) return;
    cine.carton = null; b = ca.contains(document.activeElement);
    if (cine.tenu) pauser(false);   // une pause demandée au bouton, elle, reste
    ca.remove(); cine.el.classList.remove('i-cine--escale');
    if (b && (b = cine.el.querySelector('[data-cine="suivant"]'))) b.focus({ preventScroll: true });   // le clavier garde sa place, sur la commande du haut
    if (ferme && cine.nuit3d) cine.nuit3d.k = 1; else if (ferme) cine.attente = Math.min(cine.attente, 1300);
  }
  function pauser(oui) {
    var b = cine.el.querySelector('[data-cine="pause"]');
    cine.pause = oui; cine.tenu = false;   // tenu : c'est un geste dans le panneau d'escale qui retient le film (il le pose juste après)
    b.innerHTML = ico(oui ? 'play' : 'pause'); b.setAttribute('aria-label', oui ? T('Reprendre') : T('Pause'));
    if (!oui && cine.carton) cine.carton.classList.remove('i-cine__escale--tenue');
  }
  /* Une image : le temps passe (sauf en pause), la caméra rejoint sa cible en douceur. */
  function avancer(dt) {
    if (!carte.style || !carte.style._loaded) return;   // style en rechargement (perte du contexte) : le temps s'arrête
    if (!cine.fin && !cine.pause) {
      var v = cine.vite ? 2 : 1;
      if (cine.attente > 0) { cine.attente -= dt * v; if (cine.attente <= 0) suivant(); }
      else if (cine.ms) { cine.t = Math.min(1, cine.t + dt * v / cine.ms); placerCinema(); if (cine.t >= 1) { cine.ms = 0; arriver(); } }
      // la jauge du panneau d'escale : la part de l'escale écoulée (la nuit en 3D, la pause d'arrivée sinon)
      if (cine.carton) cine.jauge.style.transform = 'scaleX(' + Math.min(1, cine.nuit3d ? cine.nuit3d.t / cine.nuit3d.ms : 1 - cine.attente / cine.duree) + ')';
    }
    if (!cine || !cine.cible) return;
    if (cine.scene && !cine.fin) { regler3d(dt); return; }
    var lisse = calme() ? 1 : 0.08, c = cine.cible;
    if (c[2] != null && !calme()) { var ecart = ((c[2] - cine.cap + 540) % 360) - 180; cine.cap += ecart * 0.03; }
    cine.centre = [cine.centre[0] + (c[0] - cine.centre[0]) * lisse, cine.centre[1] + (c[1] - cine.centre[1]) * lisse];
    cine.zoom += ((cine.fin ? cine.zoom : cine.zoomCible) - cine.zoom) * lisse;
    if (!cine.fin) carte.jumpTo({ center: cine.centre, zoom: cine.zoom, bearing: calme() ? 0 : cine.cap, pitch: calme() ? 0 : cine.relief ? 60 : 45 });
  }
  function suivant() {
    if (cine.x + 1 < programme.jours.length) { debutJour(cine.x + 1); return; }
    finCinema();
  }
  /* Le voyage en chiffres, avec de quoi le garder ; la question d'avis s'y pose (une fois par session). */
  function finCinema() {
    sortir3d(cine);
    var p = programme, escales = [], iles = [];
    cine.fin = true;
    if (cine.etiquette) { cine.etiquette.remove(); cine.etiquette = null; }
    retirerEscale();
    p.jours.forEach(function (f) { if (f.nuit && escales.indexOf(f.nuit) < 0) { escales.push(f.nuit); if (iles.indexOf(lieu(f.nuit).z) < 0) iles.push(lieu(f.nuit).z); } });
    ['trace-fond', 'trace', 'trace-fait'].forEach(function (id) { carte.setFilter(id, null); });
    carte.getSource('sillage').setData({ type: 'Feature', geometry: { type: 'LineString', coordinates: [] } });
    var tout = lignes().features.reduce(function (r, f) { return r.concat(f.geometry.coordinates); }, [[lieu(demande.depart).lo, lieu(demande.depart).la]]);
    var b = tout.reduce(function (r, c) { return [Math.min(r[0], c[0]), Math.min(r[1], c[1]), Math.max(r[2], c[0]), Math.max(r[3], c[1])]; }, [180, 90, -180, -90]);
    var cote = cine.el.clientWidth >= 900;   // à l'ordinateur, le bilan se pose à gauche et le voyage se voit à droite
    carte.fitBounds([[b[0], b[1]], [b[2], b[3]]], { padding: cote ? { top: 48, bottom: 48, left: 600, right: 48 } : 48, maxZoom: 10, bearing: 0, pitch: 0, duration: calme() ? 0 : 1600 });
    cine.el.classList.add('i-cine--fin');
    var fin = document.createElement('section');
    fin.className = 'i-cine__fin'; fin.setAttribute('aria-labelledby', 'i-cine-fin-titre');
    fin.innerHTML = '<p class="i-surtitre">' + T('Croisière déroulée') + '</p><h2 class="i-cine__fin-titre" id="i-cine-fin-titre">' + esc(titreVoyage(p)) + '</h2>'
      + '<ul class="i-cine__totaux"><li><strong>' + nombre(p.total.nm, 0) + '</strong> ' + T('milles') + '</li><li><strong>' + duree(p.total.heures) + '</strong> ' + T('de mer') + '</li>'
      + '<li><strong>' + escales.length + '</strong> ' + forme(escales.length, T('escale'), T('escales')) + '</li><li><strong>' + iles.length + '</strong> ' + forme(iles.length, T('île'), T('îles ou côtes'))
      + '</li><li><strong>' + cine.pays.length + '</strong> ' + T('pays') + '</li></ul>'
      + '<div class="v-actions"><button class="n-btn n-btn--primaire" type="button" data-enregistrer>' + ico('send') + T('Enregistrer / Envoyer') + '</button>'
      + '<button class="n-btn n-btn--secondaire" type="button" data-cine="revoir">' + ico('refresh-cw') + T('Revoir') + '</button>'
      + '<button class="n-btn n-btn--discret" type="button" data-cine="quitter">' + T('Retour au programme') + '</button></div>';
    cine.el.appendChild(fin);
    fin.querySelector('[data-enregistrer]').focus();
    demanderAvis('fin', fin);
  }
  function quitterCinema() {
    var x = Math.min(cine.x, programme.jours.length - 1), cote = racine.querySelector('.i-cote--cinema');
    if (window.cancelAnimationFrame) cancelAnimationFrame(cine.image);
    if (question && cine.el.contains(question)) fermerQuestion();
    if (cine.etiquette) cine.etiquette.remove();
    if (cine.el.parentNode) cine.el.parentNode.removeChild(cine.el);
    cine.inertes.forEach(function (s) { s.inert = false; });
    document.removeEventListener('keydown', toucheCinema);
    document.documentElement.classList.remove('i-sans-defilement');
    reperes.forEach(function (m) { m.getElement().classList.remove('i-repere--vu'); });
    if (cote) { cote.classList.remove('i-cote--cinema'); cote.removeAttribute('role'); cote.removeAttribute('aria-modal'); cote.removeAttribute('aria-label'); }
    var c = cine;
    function rendreCarte() {   // la carte d'avant le voyage ; après une perte du contexte WebGL (style absent), quand il revient
      if (carte.getSource('sillage')) carte.getSource('sillage').setData({ type: 'Feature', geometry: { type: 'LineString', coordinates: [] } });
      ['trace-fond', 'trace', 'trace-fait'].forEach(function (id) { if (carte.getLayer(id)) carte.setFilter(id, id === 'trace-fait' ? ['<', ['get', 'j'], 0] : null); });
      sortir3d(c);
      if (carte.getTerrain && carte.getTerrain()) carte.setTerrain(null);
      carte.resize();
      carte.jumpTo({ bearing: 0, pitch: 0 });
      if (document.getElementById('i-jour-' + x)) voir(x, true);   // la page reprend au jour atteint
    }
    if (navire && navire.setPitchAlignment) navire.setPitchAlignment('map');
    cine = lecture = null;
    if (carte.style) rendreCarte(); else carte.once('style.load', rendreCarte);
    var b = racine.querySelector('[data-lire]');
    if (b) b.focus({ preventScroll: true });
  }
  function clicCinema(e) {
    var b = e.target.closest('[data-cine], [data-cine-jour]');
    if (!b || !cine) return;
    var quoi = b.getAttribute('data-cine');
    if (!carte.style && quoi !== 'quitter') return;   // contexte WebGL perdu : rien que la sortie, le temps que la carte revienne
    if (b.hasAttribute('data-cine-jour')) aller(+b.getAttribute('data-cine-jour'));
    else if (quoi === 'pause') pauser(!cine.pause);
    else if (quoi === 'replier') retirerEscale(true);
    else if (quoi === 'vite') { cine.vite = !cine.vite; b.setAttribute('aria-pressed', String(cine.vite)); }
    else if (quoi === 'suivant') { if (cine.pause && b.closest('.i-cine__escale')) pauser(false); if (!cine.fin) suivant(); }   // le bouton du panneau relance le film
    else if (quoi === 'revoir') aller(0);
    else if (quoi === 'quitter') arreter();
  }
  function toucheCinema(e) {
    if (!cine || document.querySelector('dialog[open]')) return;   // la fenêtre d'envoi garde ses touches
    if (e.key !== 'Escape' && e.target.closest && e.target.closest('.i-cine__escale-corps')) return;   // dans le panneau d'escale, les touches servent ce qu'on y lit (photos, dépliants)
    if (e.key === 'Escape') { e.preventDefault(); arreter(); }
    else if (e.key === 'ArrowRight' && !cine.fin && carte.style) { e.preventDefault(); suivant(); }
    else if (e.key === ' ' && !/^(BUTTON|INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName)) { e.preventDefault(); cine.el.querySelector('[data-cine="pause"]').click(); }
  }

  /* ---- avis du membre sur le programme affiché (D065) : note, raisons à choix fixes, jours signalés, un mot ; partent avec
     la demande, un résumé du programme et les gestes de la session. Lus par etl/retours_itineraires.py, jamais publiés.
     Codes des raisons : les mêmes que RAISONS du script (un code changé ici l'est là-bas). ---- */
  var RAISONS = [['etapes_longues', T('Étapes trop longues')], ['etapes_courtes', T('Étapes trop courtes')], ['escale_decevante', T('Une escale sans intérêt')],
    ['escale_manquante', T('Il manque une escale incontournable')], ['trop_sur_place', T('Trop de nuits au même endroit')],
    ['pas_assez_sur_place', T('Pas assez de temps sur place')], ['formalites', T('Formalités mal placées')], ['horaires', T('Heures de départ ou d’arrivée irréalistes')]];
  var NOTES_AVIS = ['', T('Pas adapté'), T('Peu adapté'), T('Correct'), T('Bon programme'), T('Je le ferais tel quel')];
  function pastille(nom, valeur, texte) {
    return '<label class="v-pastille v-pastille--case"><input type="checkbox" name="' + nom + '" value="' + valeur + '"><span>' + texte + '</span></label>';
  }
  function merciAvis() { return '<p class="v-merci">' + ico('check') + '<span>' + T('Merci : votre avis est envoyé. Il servira au prochain réglage des programmes.') + '</span></p>'; }
  function blocAvis() {
    var h = '<section class="i-avis" data-avis aria-labelledby="i-avis-titre"><h3 class="i-rubrique" id="i-avis-titre">' + T('Votre avis sur ce programme') + '</h3>';
    if (noteDonnee === programme) return h + merciAvis() + '</section>';
    if (!cfg.url) return h + '<p class="t-petit">' + T('Site de test : les avis sur les programmes ne s’envoient pas encore.') + '</p></section>';
    if (!session()) return h + '<p>' + T('Connectez-vous pour noter ce programme : vos retours servent à mieux composer les croisières.') + '</p>'
      + '<button class="n-btn n-btn--secondaire" type="button" data-avis-connexion>' + T('Se connecter pour donner mon avis') + '</button></section>';
    return h + formAvis('i-avis', false, false) + '</section>';
  }
  /* Le formulaire, en bas du programme comme dans la question posée au bon moment : `id` sépare les deux, `bref` laisse les
     jours et le mot au formulaire du bas, `ouvert` montre les raisons d'emblée (l'utilisateur vient de défaire le programme). */
  function formAvis(id, bref, ouvert) {
    var etoiles = [1, 2, 3, 4, 5].map(function (n) {
      return '<input type="radio" name="avis-note" value="' + n + '" id="' + id + '-note-' + n + '" aria-label="' + esc(n > 1 ? T('{n} étoiles de mer sur 5', { n: n }) : T('{n} étoile de mer sur 5', { n: n })) + '">'
        + '<label for="' + id + '-note-' + n + '"></label>';
    }).join('');
    var jours = programme.jours.map(function (f, x) { return pastille('avis-jour', x + 1, T('J{n}', { n: x + 1 }) + (f.nuit ? ' · ' + esc(court(f.nuit)) : '')); }).join('');
    return '<form class="v-form i-avis__form" data-avis-form novalidate>'
      + '<fieldset class="v-champ v-champ--note"><legend>' + T('Votre note') + '</legend><div class="v-note" role="radiogroup">' + etoiles + '</div>'
      + '<p class="v-note__libelle" data-avis-libelle aria-live="polite"></p></fieldset>'
      + '<div class="i-avis__suite" data-avis-suite' + (ouvert ? '' : ' hidden') + '>'
      + '<fieldset class="v-champ"><legend>' + T('Ce qui pourrait être mieux') + ' <span class="v-facultatif">' + T('facultatif') + '</span></legend><div class="v-pastilles" role="group">'
      + RAISONS.map(function (r) { return pastille('avis-raison', r[0], esc(r[1])); }).join('') + '</div></fieldset>'
      + (bref ? '' : '<details class="i-avis__jours"><summary>' + ico('chevron-down') + T('Quels jours&nbsp;?') + ' <span class="v-facultatif">' + T('facultatif') + '</span></summary><div class="v-pastilles" role="group">' + jours + '</div></details>'
      + '<div class="n-champ"><label class="n-champ__label" for="' + id + '-mot">' + T('Un mot de plus') + ' <span class="v-facultatif">' + T('facultatif, 500 caractères') + '</span></label>'
      + '<textarea class="n-champ__saisie i-avis__mot" id="' + id + '-mot" name="mot" maxlength="500" rows="3"></textarea></div>')
      + '<p class="t-petit i-avis__mention">' + T('Partent avec votre note : votre demande (dates, bateau, niveau), le programme affiché et les escales que vous avez changées. Rien n’est publié.') + '</p>'
      + '<p class="n-alerte n-alerte--danger k-erreur" role="alert" hidden></p>'
      + '<div class="v-actions"><button class="n-btn n-btn--primaire" type="submit">' + T('Envoyer mon avis') + '</button></div></div></form>';
  }
  /* La question posée au bon moment (fondateur, 27/11/2026 : « en bas, personne ne la verra ») : dans la confirmation de
     l'envoi, après le PDF ou le GPX, ou quand l'utilisateur défait le programme (« Modifier ma demande », deux escales changées).
     Une fois par session, jamais au défilement ; le bloc du bas reste. Elle porte sur le programme du moment où elle est posée. */
  var CLE_QUESTION = 'portolea.itineraire.question', question = null, questionPour = null;
  function demanderAvis(motif, hote) {
    if (!cfg.url || !session() || !programme || noteDonnee === programme || memo(CLE_QUESTION)) return;
    memo(CLE_QUESTION, '1');
    var defait = motif === 'modifie' || motif === 'change';
    fermerQuestion();
    questionPour = programme;
    question = document.createElement('section');
    question.className = 'i-question' + (hote ? '' : ' i-question--flottante');
    question.setAttribute('data-question', '');
    question.setAttribute('aria-labelledby', 'i-question-titre');
    question.innerHTML = '<div class="i-question__tete"><h2 class="i-question__titre" id="i-question-titre">'
      + (defait ? T('Qu’est-ce qui n’allait pas dans ce programme&nbsp;?') : T('Ce programme vous convient&nbsp;?')) + '</h2>'
      + '<button type="button" class="n-btn n-btn--discret i-question__fermer" data-question-fermer aria-label="' + esc(T('Plus tard')) + '">' + ico('x') + '</button></div>'
      + '<p class="t-petit">' + (defait ? T('Une note et une raison suffisent : elles servent à mieux composer les croisières.') : T('Une note suffit : elle sert à mieux composer les croisières.')) + '</p>'
      + formAvis('i-question', true, defait);
    // Ses propres écouteurs : dans la fenêtre de l'envoi, elle est hors de la page.
    question.addEventListener('change', function (e) { if (e.target.name === 'avis-note') noterAvis(e.target); });
    question.addEventListener('submit', function (e) { e.preventDefault(); envoyerAvis(e.target); });
    question.addEventListener('click', function (e) { if (e.target.closest('[data-question-fermer]')) { e.stopPropagation(); fermerQuestion(); } });
    var fenetre = hote && hote.closest('dialog');
    if (fenetre) fenetre.addEventListener('close', fermerQuestion, { once: true });
    (hote || racine).appendChild(question);
    if (!hote) annoncer(T('Une question sur ce programme s’affiche en bas de l’écran.'));
  }
  function fermerQuestion() { if (question && question.parentNode) question.parentNode.removeChild(question); question = null; }
  function noterAvis(choix) {
    var f = choix.form;
    f.querySelector('[data-avis-libelle]').textContent = NOTES_AVIS[+choix.value] || '';
    f.querySelector('[data-avis-suite]').hidden = false;
  }
  /* Ce que le script agrège : par jour, d'où à où, l'escale de la nuit, milles, heures et formalités ; la demande suit à part. */
  function resumeAvis(p) {
    var arrondi = function (h) { return h == null ? null : Math.round(h * 10) / 10; };
    return { v: 1, nuits: p.nuits, nm: p.total.nm, heures: arrondi(p.total.heures), rythme: p.rythme || null, jours: p.jours.map(function (f) {
      return { type: f.type, de: f.de || null, vers: f.vers || null, nuit: f.nuit || null, nm: f.etape ? f.etape.nm : null, heures: f.etape ? arrondi(f.etape.heures) : null,
        formalites: (f.formalites || []).map(function (fo) { return fo.type; }) };
    }) };
  }
  function gestesAvis() {
    return { changees: signaux.changees.slice(-20), variante: [principal].concat(principal.variantes || []).indexOf(programme),
      rythme: signaux.rythme && (demande.style || demande.rythme) !== signaux.rythme ? { de: signaux.rythme, a: demande.style || demande.rythme } : null, enregistre: signaux.enregistre };
  }
  function envoyerAvis(f) {
    var alerte = f.querySelector('.k-erreur'), bouton = f.querySelector('[type="submit"]'), choix = f.querySelector('input[name="avis-note"]:checked');
    var dire_ = function (t) { alerte.textContent = t; alerte.hidden = !t; };
    if (!choix) return dire_(T('Choisissez une note de 1 à 5 étoiles.'));
    var coches = function (nom) { return Array.prototype.map.call(f.querySelectorAll('input[name="' + nom + '"]:checked'), function (c) { return c.value; }); };
    var dansQuestion = !!f.closest('[data-question]'), note = dansQuestion ? questionPour : programme;
    var corps = { note: +choix.value, raisons: coches('avis-raison'), jours: coches('avis-jour').map(Number),
      commentaire: (f.mot && f.mot.value.trim().slice(0, 500)) || null, parametres: demande, programme: resumeAvis(note), signaux: gestesAvis() };
    dire_(''); bouton.disabled = true;
    rafraichir().then(function () { return api('/rest/v1/itineraire_retours', { method: 'POST', corps: corps }); }).then(function () {
      noteDonnee = note;
      var bloc = racine.querySelector('[data-avis]');
      if (bloc && programme === note && bloc.querySelector('[data-avis-form]')) bloc.querySelector('[data-avis-form]').outerHTML = merciAvis();
      if (question && questionPour === note) {   // la question se change en merci, puis s'efface ; celle de la fenêtre d'envoi reste
        question.querySelector('[data-avis-form]').outerHTML = merciAvis();
        if (!dansQuestion || question.classList.contains('i-question--flottante')) setTimeout(fermerQuestion, dansQuestion ? 2500 : 0);
      }
      annoncer(T('Merci : votre avis sur ce programme est envoyé.'));
    }, function (e) {
      bouton.disabled = false;
      dire_(e.message === 'anonyme' ? T('Session expirée : reconnectez-vous, votre programme vous attendra.')
        : /quota_atteint/.test(e.message) ? T('Vous avez déjà envoyé 20 avis aujourd’hui : merci, et à demain.')
        : T('Envoi impossible pour l’instant : réessayez dans un moment.'));
    });
  }
  function connexionAvis() {   // la saisie est gardée et le calcul relancé au retour, comme à la première connexion
    brouillon(); memo(CLE_LANCER, '1'); etat('connexion');
    racine.querySelector('[data-etat="connexion"]').scrollIntoView({ block: 'center' });
  }

  /* ---- autres escales, réglages, variantes, export ---- */
  function autres(bouton) {
    var j = +bouton.getAttribute('data-autres'), liste = bouton.parentNode.querySelector('[data-autres-liste]');
    if (!liste.hidden) { liste.hidden = true; return; }
    liste.innerHTML = '<li class="t-petit">' + T('Recherche des escales possibles…') + '</li>';   // chacune est essayée pour de bon : une seconde parfois
    liste.hidden = false;
    setTimeout(function () { montrerAutres(liste, j, moteur.alternatives(demande, programme, j, 4)); }, 30);
  }
  function montrerAutres(liste, j, choix) {
    liste.innerHTML = choix.length ? choix.map(function (a) {
      var l = lieu(a.lieu), e = a.journee.etape, p = photoDe(a.lieu);
      return '<li><button type="button" class="i-autre" data-choisir="' + esc(a.lieu) + '" data-nuit="' + j + '">'
        + (p && !p.de ? '<span class="i-autre__vue">' + image(p.photo, '96px', '') + '</span>' : '<span class="i-autre__vue i-autre__vue--sans">' + repereDe(l, 32) + '</span>')
        + '<span class="i-autre__texte"><strong>' + esc(court(a.lieu)) + '</strong>'
        + (l.note != null ? ' <span class="n-note"><span class="n-note__nombre">' + nombre(l.note) + '</span></span>' : '')
        + '<span class="t-petit">' + esc(ile(l)) + ' · ' + (e ? milles(e.nm) + ', ' + duree(e.heures) : T('rester sur place')) + '</span></span></button></li>';
    }).join('') : '<li class="t-petit">' + T('Pas d’autre escale possible ce jour-là.') + '</li>';
    liste.hidden = false;
  }
  /* Échange : l'escale choisie pour cette nuit, les nuits d'avant gardées, la suite recalculée. */
  function choisir(cle, j) {
    var imposes = {};
    programme.jours.forEach(function (f) { if (f.nuit && f.j < j) imposes[f.j] = f.nuit; });
    imposes[j] = cle;
    var essai = Object.assign({}, demande, { imposes: imposes }), p;
    try { p = moteur.programme(essai); } catch (e) { p = { erreur: 'calcul' }; }
    if (p.erreur) { dire(T('Avec cette escale, le retour ne tient plus dans les dates.')); return; }
    signaux.changees.push({ jour: programme.jours.map(function (f) { return f.j; }).indexOf(j) + 1, avant: (programme.jours.filter(function (f) { return f.j === j; })[0] || {}).nuit || null, apres: cle });
    demande = essai; principal = programme = p;
    afficher();
    annoncer(T('Escale changée : la suite du programme est recalculée, {distance} en tout.', { distance: milles(p.total.nm, 0) }));
    var x = programme.jours.map(function (f) { return f.j; }).indexOf(j);
    voir(x, true);
    rendreFocus('#i-jour-' + x + ' .i-jour__titre');
    if (signaux.changees.length === 2) demanderAvis('change');
  }
  /* La demande adaptée d'un geste pour atteindre une destination ou y rester (nuits, niveau, skipper, navigation de nuit) : la
     demande et le formulaire suivent, tout se recalcule ; si le calcul échoue, la demande d'avant revient (voir calculer). */
  function adapter(c) {
    var avant = demande, plus = { imposes: {} };
    if (c.nuits && demande.debut) form.fin.value = plus.fin = new Date(Date.parse(demande.debut) + c.nuits * 86400000).toISOString().slice(0, 10);
    else if (c.nuits) form.nuits.value = plus.nuits = c.nuits;
    if (c.nuit && demande.barre !== 'pro') { plus.barre = 'large'; nuitEnMer = true; }   // une nuit en mer acceptée : pour cette croisière, pas pour le profil gardé
    demande = Object.assign({}, demande, plus);
    brouillon();
    calculer(avant);
  }
  function recalculer(defaut) {
    var avant = demande;
    reglages = {};
    if (!defaut) racine.querySelectorAll('[data-reglage]').forEach(function (c) {
      var v = parseFloat(c.value);
      if (!isNaN(v)) reglages[c.getAttribute('data-reglage')] = c.getAttribute('data-reglage') === 'marge' ? v / 100 : v;
    });
    demande = Object.assign({}, demande, { reglages: reglages });
    brouillon();
    calculer(avant);
  }
  function gpx() {
    var points = [lieu(demande.depart)].concat(programme.jours.filter(function (f) { return f.etape; }).map(function (f) { return lieu(f.vers); }));
    var texte = '<?xml version="1.0" encoding="UTF-8"?>\n<gpx version="1.1" creator="Portolea" xmlns="http://www.topografix.com/GPX/1/1">\n'
      + '<metadata><name>' + esc(T('Croisière Portolea')) + '</name><desc>' + esc(T('Étapes d’un programme : des repères, pas une route de navigation.')) + '</desc></metadata>\n'
      + points.map(function (l) { return '<wpt lat="' + l.la + '" lon="' + l.lo + '"><name>' + esc(l.n) + '</name></wpt>'; }).join('\n') + '\n</gpx>\n';
    var a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([texte], { type: 'application/gpx+xml' }));
    a.download = 'croisiere-portolea.gpx'; a.click();
    setTimeout(function () { URL.revokeObjectURL(a.href); demanderAvis('gpx'); }, 1000);
  }
  /* Impression, par le bouton comme par le menu du navigateur : ce qui est replié s'ouvre (les commerces d'un port une seule
     fois, le calcul des étapes reste replié), les photos des journées se chargent, les journées en mer passent en clair ; tout
     revient après. Les vignettes des vidéos et les photos suivantes des galeries ne s'impriment pas : on ne les charge pas. */
  var replis = [], sombres = [];
  window.addEventListener('beforeprint', function () {
    var dits = {};
    replis = Array.prototype.filter.call(resultat.querySelectorAll('details'), function (d) {
      var port = d.getAttribute('data-services'), redite = !!port && dits[port];
      if (port && (d.open || !redite)) dits[port] = 1;   // un repli déjà ouvert à l'écran compte aussi
      return !d.open && !redite && !d.classList.contains('i-calcul');
    });
    replis.forEach(function (d) { d.open = true; });
    sombres = Array.prototype.slice.call(resultat.querySelectorAll('.i-jour[data-theme]'));
    sombres.forEach(function (li) { li.removeAttribute('data-theme'); });
    // Les photos visibles et les pavillons (Safari n'imprime pas une image restée « lazy » hors de l'écran).
    resultat.querySelectorAll('.i-couv img[loading="lazy"], .i-jour__vue .l-photo:first-child img[loading="lazy"], .i-jour__vue > img[loading="lazy"], img.i-drapeau[loading="lazy"]')
      .forEach(function (i) { i.loading = 'eager'; });
  });
  window.addEventListener('afterprint', function () {
    replis.forEach(function (d) { d.open = false; }); replis = [];
    sombres.forEach(function (li) { li.setAttribute('data-theme', 'dark'); }); sombres = [];
    if (programme && !resultat.hidden) setTimeout(function () { demanderAvis('imprime'); }, 600);
  });
  function imprimer() { window.print(); }

  /* ---- événements ---- */
  // Galerie d'une journée : les photos après la première se chargent au premier geste ; le compteur et les boutons suivent le défilement.
  function rangPhoto(d) { return Math.round(d.scrollLeft / d.clientWidth); }
  function montrerPhotos(el) { el.querySelectorAll('img[data-src]').forEach(function (i) { i.srcset = i.getAttribute('data-srcset'); i.src = i.getAttribute('data-src'); i.removeAttribute('data-src'); }); }
  ['pointerover', 'focusin'].forEach(function (ev) {
    resultat.addEventListener(ev, function (e) {
      var g = e.target.closest('.l-galerie');
      if (g) montrerPhotos(g);
    }, { passive: true });
  });
  resultat.addEventListener('scroll', function (e) {
    var d = e.target, g = d.classList && d.classList.contains('l-galerie__defile') ? d.parentNode : null;
    if (!g) return;
    var i = rangPhoto(d), n = d.children.length;
    g.querySelector('.l-galerie__compte').textContent = (i + 1) + ' / ' + n;
    g.querySelector('.l-galerie__prec').disabled = i === 0;
    g.querySelector('.l-galerie__suiv').disabled = i === n - 1;
  }, { capture: true, passive: true });
  var retaille = null;
  window.addEventListener('resize', function () {   // téléphone tourné : la planche du voyage reprend les dimensions de son cadre
    clearTimeout(retaille);
    retaille = setTimeout(function () { var el = programme && resultat.querySelector('[data-planche="voyage"]'); if (el) voyage(el); }, 200);
  });
  function horsLigne() { erreur(T('Données indisponibles hors ligne : réessayez une fois connecté à Internet.')); }
  /* Un envoi (formulaire, idée de croisière) qui attend les données : « Calcul du programme… » tout de suite, et un second
     envoi pendant l'attente est ignoré. */
  var enAttente = false;
  function quandPret(faire) {
    if (enAttente) return;
    enAttente = true;
    if (!moteur) etat('attente');
    demarrer().then(function () { enAttente = false; etat(''); faire(); }, function () { enAttente = false; etat(''); horsLigne(); });
  }
  var listeEscales = function () { return candidats.escales; }, portChoisi = function () { form.dispatchEvent(new Event('change', { bubbles: true })); };
  suggestions(form.depart, listeEscales, true, portChoisi);
  suggestions(form.retour, listeEscales, true, portChoisi);
  effacable(form.depart, T('Effacer le port de départ'));
  effacable(form.retour, T('Effacer le port de retour'));
  suggestions(racine.querySelector('#i-visiter'), function () { return candidats.destinations; }, false, ajouterVisite);
  // « Entrée » dans un champ : l'étape ouverte continue tant qu'une autre attend ; « Créer mon itinéraire » lance le calcul.
  form.addEventListener('submit', function (e) {
    e.preventDefault();
    if (racine.querySelector('[data-creer]').hidden) { demarrer().then(continuer, horsLigne); return; }
    quandPret(function () { ETAPES.forEach(function (n) { faites[n] = 1; }); garderProfil(); soumettre(); });
  });
  form.addEventListener('change', function (e) {
    saisis[e.target.name] = 1;
    bateauSaisi(e.target);
    if (e.target.name === 'coque' || e.target.name === 'allure') reglages = {};   // les vitesses réglées valent pour un type de bateau
    if (e.target.name === 'coque' || e.target.name === 'allure' || e.target.name === 'taille') bateauChoisi();
    if (e.target.name === 'barre') nuitEnMer = false;
    if (e.target.name === 'quand') basculerQuand();
    else if (e.target.name === 'debut') caleRetour();
    else if (e.target.name === 'loue' || e.target.name === 'depart' || e.target.name === 'retour' || e.target === form) heureParDefaut();   // form : port choisi dans la liste
    if (e.target.name === 'depart' || e.target === form) epurerVisites();
    else if (e.target.name === 'heureDepart') heureChoisie = true;
    else if (e.target.name === 'heureRetour') retourChoisi = true;
    if (moteur && e.target.id !== 'i-visiter') portee();
  });
  // Mon entreprise et ses bases (itineraire-envoi.js, D066). Arrivées après un calcul (rare) : le programme suit leurs heures,
  // ou montre au moins leur bloc.
  document.addEventListener('portolea:bases', function (e) {
    var avant = form.heureDepart.value + form.heureRetour.value;
    pro = e.detail;
    heureParDefaut();
    if (!programme || resultat.hidden) return;
    if (form.heureDepart.value + form.heureRetour.value !== avant) soumettre();
    else if (vitrine(demande.depart) || vitrine(demande.retour || demande.depart)) afficher();
  });
  document.addEventListener('portolea:flotte', function (e) { flotteArrive(e.detail); });
  racine.addEventListener('keydown', function (e) { if (e.key === 'Enter' && e.target.id === 'i-visiter') { e.preventDefault(); demarrer().then(ajouterVisite, horsLigne); } });
  racine.addEventListener('click', function (e) {
    var c = function (s) { return e.target.closest(s); }, b;
    if (c('[data-ajouter-visite]')) demarrer().then(ajouterVisite, horsLigne);
    else if ((b = c('[data-retirer-visite]'))) { visites.splice(+b.getAttribute('data-retirer-visite'), 1); dessinerVisites(); }
    else if ((b = c('[data-souhait]'))) { if (visites.length < 5) visites.push(b.getAttribute('data-souhait')); dessinerVisites(); }
    else if ((b = c('[data-adapter]'))) adapter(JSON.parse(b.getAttribute('data-adapter')));
    else if ((b = c('[data-idee]'))) quandPret(function () { idee(b); });
    else if ((b = c('[data-fournisseur]'))) {
      if (b.hasAttribute('data-bientot')) dire(T('{nom} arrive bientôt. Utilisez un autre compte en attendant.', { nom: NOMS[b.getAttribute('data-fournisseur')] }));
      else versFournisseur(b.getAttribute('data-fournisseur'));
    }
    else if ((b = c('[data-video]')) && window.HTMLDialogElement) { e.preventDefault(); video(b); }   // le lecteur ne se charge qu'au clic
    else if ((b = c('.l-galerie__prec, .l-galerie__suiv'))) {
      var defile = b.parentNode.parentNode.querySelector('.l-galerie__defile');
      defile.scrollTo({ left: (rangPhoto(defile) + (b.classList.contains('l-galerie__suiv') ? 1 : -1)) * defile.clientWidth, behavior: calme() ? 'auto' : 'smooth' });
    }
    else if ((b = c('[data-carte]'))) { b.disabled = true; b.lastChild.textContent = T('Chargement de la carte…'); tracer(); }
    else if ((b = c('[data-reglages-ouvrir]'))) ouvrirReglages(b.getAttribute('data-reglages-ouvrir'));
    else if (c('[data-reglages-fermer]')) fermerReglages();
    else if (c('[data-etape-suite]')) demarrer().then(continuer, horsLigne);
    else if ((b = c('[data-etape-tete]'))) rouvrir(b.parentNode.getAttribute('data-etape'));
    else if ((b = c('[data-style]'))) {
      fermerReglages();
      var avant = demande;
      demande = Object.assign({}, demande, { style: b.getAttribute('data-style'), imposes: {} });
      form.style.value = demande.style;
      brouillon(); calculer(avant);
    }
    else if ((b = c('[data-voir]'))) { if (cine) aller(+b.getAttribute('data-voir')); else { arreter(); voir(+b.getAttribute('data-voir'), true); } }
    else if (c('[data-lire]')) derouler();
    else if ((b = c('[data-autres]'))) autres(b);
    else if ((b = c('[data-choisir]'))) choisir(b.getAttribute('data-choisir'), +b.getAttribute('data-nuit'));
    else if ((b = c('[data-variante]'))) {
      var rang = b.getAttribute('data-variante'), haut = b.getBoundingClientRect().top;
      programme = [principal].concat(principal.variantes)[+rang];
      afficher();
      annoncer(T('{choix} : {distance}, {duree} de mer.', { choix: programme === principal ? T('Programme conseillé') : T('Variante'), distance: milles(programme.total.nm, 0), duree: duree(programme.total.heures) }));
      b = resultat.querySelector('[data-variante="' + rang + '"]');   // l'onglet reste sous le doigt : la couverture a pu changer de hauteur
      window.scrollBy(0, b.getBoundingClientRect().top - haut);
      b.focus({ preventScroll: true });
    }
    else if (c('[data-recalculer]')) { recalculer(false); fermerReglages(); }
    else if (c('[data-reglages-defaut]')) { recalculer(true); fermerReglages(); }
    else if (c('[data-modifier]')) modifier();
    else if (c('[data-acces-retour]')) {   // du bloc de connexion au formulaire : les réponses sont là, repliées
      memo(CLE_LANCER, null); etat('');
      (form.querySelector('[data-etape-ouvrir]:not([hidden])') || form.querySelector('[data-creer]')).focus();
    }
    else if (c('[data-gpx]')) gpx();
    else if (c('[data-enregistrer]') && window.portolea.envoyerItineraire) {  // D048 : itineraire-envoi.js
      window.portolea.envoyerItineraire({ demande: demande, programme: programme, titre: titreVoyage(programme), lieu: lieu, court: court, ile: ile, pays: pays,
        reserves: reservesDe(programme).map(function (q) { return q.titre + ' ' + q.texte; }), embarquement: rendezVous(true) });
    }
    else if (c('[data-imprimer]')) imprimer();
    else if (c('[data-avis-connexion]')) connexionAvis();
  });
  resultat.addEventListener('change', function (e) { if (e.target.name === 'avis-note') noterAvis(e.target); });
  resultat.addEventListener('submit', function (e) { if (e.target.hasAttribute('data-avis-form')) { e.preventDefault(); envoyerAvis(e.target); } });
  document.addEventListener('portolea:itineraire-enregistre', function () {   // itineraire-envoi.js
    signaux.enregistre = true;
    demanderAvis('enregistre', document.querySelector('[data-envoi-fait]'));   // dans la confirmation « Lien prêt »
  });

  /* ---- démarrage : les données (650 Ko) attendent le premier geste ou le temps mort qui suit le chargement de la page,
     sauf demande déjà en cours ; le profil préremplit alors le bateau, sans reprendre un champ déjà saisi ---- */
  function demarrer() {
    if (pret) return pret;
    pret = charger().then(function () {
      depuisAdresse();
      dessinerVisites(); basculerQuand(); heureParDefaut(); dessinerEtapes();
      if (memo(CLE_LANCER)) { memo(CLE_LANCER, null); soumettre(); return null; }   // sans session : le bloc de connexion revient
      if (!cfg.url || !session() || repris) return null;
      return membre().then(function (profil) {   // « Mes bateaux » (D120) préremplit l'étape du bateau, tant que l'appareil n'en garde pas un et sans reprendre un champ touché
        var b = profil.bateau || {};
        if (lireProfil() || bateauFlotte() || (!b.longueur_m && !b.type)) return;
        if (b.type && !saisis.coque) form.type.value = /cata/i.test(b.type) ? 'cata' : /moteur/i.test(b.type) ? 'moteur_semi' : 'mono';
        if (b.longueur_m && !saisis.taille) form.taille.value = tailleDe(b.longueur_m);
        bateauMontre();
        if (!saisis.tirant) form.tirant.value = b.tirant_eau_m || tirantEstime();
        dessinerEtapes();
      }, function () { /* profil illisible : le formulaire garde ses valeurs */ });
    });
    pret.catch(function () { pret = null; });   // hors ligne : le message vient à l'envoi, le geste suivant réessaie
    return pret;
  }
  if (!cfg.url) racine.querySelector('[data-demo]').hidden = false;
  // Le formulaire tel qu'on l'a laissé, tout de suite (il ne lit que sessionStorage) : une saisie commencée avant l'arrivée
  // des données n'est pas écrasée. « Pas encore de dates » part du mois en cours ; le brouillon et ?mois= passent après.
  form.mois.value = new Date().getMonth() + 1;
  lireRetour();
  var auRetour = !!memo(CLE_LANCER);   // retour du fournisseur, une demande attend : le calcul s'annonce à la place du
  if (auRetour) etat('attente');       // formulaire, sans attendre les données (sans session, le bloc de connexion revient)
  var profilMemo = lireProfil();
  if (profilMemo) { appliquerProfil(profilMemo); faites.bateau = faites.barre = faites.style = 1; }   // déjà venu : il reste le voyage à dire
  var repris = restaurer();
  bateauMontre();
  if (!form.debut.value && !form.fin.value) datesParDefaut();
  else if (form.debut.value && form.debut.value < aujourdhui()) { debutAvant = form.debut.value; form.debut.value = isoLocal(prochainSamedi()); }   // brouillon périmé : on repart du prochain samedi, caleRetour garde la durée
  caleRetour(); basculerQuand(); heureParDefaut();
  ouvrirEtape(prochaine());   // la première étape qui attend ; brouillon complet : toutes repliées, « Créer mon itinéraire »
  if (refus && !auRetour) { erreur(refus); refus = ''; }   // refus sans demande en attente (autre onglet) : dit dans le formulaire
  var enCours = !!(memo(CLE_LANCER) || memo(CLE_BROUILLON));
  if (enCours || /[?&](depart|arrivee|mois)=/.test(location.search)) demarrer().catch(function () { if (auRetour) { etat(''); horsLigne(); } });
  else {
    ['focusin', 'pointerdown', 'keydown'].forEach(function (ev) { racine.addEventListener(ev, demarrer, { passive: true }); });
    var apres = function () { setTimeout(demarrer, 2500); };   // les listes prêtes à la première frappe ; jamais en économie de données
    if (!(navigator.connection && navigator.connection.saveData)) {
      if (document.readyState === 'complete') apres(); else window.addEventListener('load', apres);
    }
  }
  // Sans session, le formulaire reste ouvert : le compte se demande à l'envoi (demanderCompte).
  if (cfg.url && session()) membre().catch(function (e) {   // session sans profil : l'inscription se termine ici ; session morte : un visiteur
    if (e.message === 'profil') bienvenue();
    else if (e.message === 'anonyme' || e.statut === 401) oublier();
  });
})();
