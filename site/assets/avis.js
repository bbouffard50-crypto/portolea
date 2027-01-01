/* Portolea — panneau « Donnez votre avis » des fiches (D042, docs/AVIS.md §2). HTML construit par site/panneau_avis.py.
   Connexion à la demande (le brouillon reste dans sessionStorage, compte.js ramène ici après l'inscription), envoi à
   Supabase par son API REST avec le jeton du membre (règles et quotas vérifiés par la base), photos réduites en WebP
   dans le navigateur, sans métadonnées. Sans configuration : démo. */
(function () {
  'use strict';
  var P = window.portolea, T = P.T, esc = P.esc, sb = P.sb;
  /* ---- constructeurs du formulaire, depuis /assets/avis.json ; partagés avec proposer.js (window.portolea.avisFormulaire) ---- */
  function pastilles(nom, valeurs, multiple, decochable) {
    var genre = multiple ? 'checkbox' : 'radio';
    return '<div class="v-pastilles" role="group"' + (decochable !== false && !multiple ? ' data-decochable' : '') + '>' + valeurs.map(function (v) {
      return '<label class="v-pastille"><input type="' + genre + '" name="' + nom + '" value="' + esc(v[0]) + '"><span>' + esc(v[1]) + '</span></label>';
    }).join('') + '</div>';
  }
  function critere(c, manque) {
    return '<fieldset class="v-critere' + (manque ? ' v-critere--manque' : '') + '"><legend>' + esc(c.libelle)
      + (manque ? '<span class="n-badge">' + T('Personne ne l’a encore dit') + '</span>' : '') + '</legend>' + pastilles('crit_' + c.cle, c.valeurs) + '</fieldset>';
  }
  // Vent de : la valeur reste le secteur français (N … SO, O, NO, referentiel.SECTEURS, celui de la base) ; le libellé suit la
  // rose de la langue (i18n.ROSE, comme meteo.js) : « O » est l'ouest en français et en espagnol, l'est (Ost) en allemand.
  function secteurAffiche(s) {
    if (P.LANGUE === 'de') return s.replace(/[EO]/g, function (x) { return x === 'E' ? 'O' : 'W'; });
    return P.LANGUE === 'en' || P.LANGUE === 'pl' ? s.replace(/O/g, 'W') : s;
  }
  function bloc(titre, contenu, classe) {
    return '<fieldset class="v-bloc' + (classe ? ' ' + classe : '') + '"><legend class="t-h3">' + esc(titre) + '</legend>' + contenu + '</fieldset>';
  }
  // La grille du genre (D052) : critères, groupes, faits et services d'un mouillage ou d'un port.
  function grille(ref, genre) {
    var port = genre === 'port' || genre === 'port_marina';
    return { criteres: port ? ref.criteres_port || [] : ref.criteres, groupes: port ? ref.groupes_port || [] : ref.groupes,
      autour: port ? ref.autour_port || [] : ref.autour, faitsLibelles: port ? ref.faits_libelles_port || {} : ref.faits_libelles || {} };
  }
  // Le champ que la base a refusé (« valeur_invalide: criteres.accueil », « service_inconnu: wifi »), dit avec le libellé du
  // formulaire ; la clé brute si le référentiel ne la connaît pas, '' si le message ne nomme rien.
  function champRefuse(m, ref, genre) {
    var x = /(valeur_invalide|champ_inconnu|service_inconnu): (?:(\w+)\.)?(\w+)/.exec(m || '');
    if (!x) return '';
    if (!ref) return x[3];
    var g = grille(ref, genre), cle = x[3], trouve = '';
    if (x[1] === 'service_inconnu') g.autour.forEach(function (a) { a[1].forEach(function (v) { if (v[0] === cle) trouve = v[1]; }); });
    else if (x[2] === 'criteres') g.criteres.forEach(function (c) { if (c.cle === cle) trouve = c.libelle; });
    else if (x[2] === 'conditions') ref.conditions.forEach(function (c) { if (c[0] === cle) trouve = c[1]; });
    else trouve = g.faitsLibelles[cle] || '';
    return trouve || cle;
  }
  // Lien vers une vidéo : https, chez un hébergeur connu, 300 caractères au plus (même règle que la base, migration 026).
  var VIDEO = /^https:\/\/([a-z0-9-]+\.)*(youtube\.com|youtu\.be|vimeo\.com|facebook\.com|fb\.watch|instagram\.com|tiktok\.com)\/[^\s<>"]+$/i;
  function videoValide(u) { return !u || (u.length <= 300 && VIDEO.test(u)); }
  // Le niveau 2 d'un avis ou d'un lieu proposé : conditions, critères (ceux de `manque` en tête), faits, services (port : sa grille, D052).
  function niveau2Html(ref, genre, manque) {
    manque = manque || [];
    var g = grille(ref, genre);
    var options = function (liste) { return liste.map(function (v) { return '<option value="' + esc(v[0]) + '">' + esc(v[1]) + '</option>'; }).join(''); };
    var prix = '<fieldset class="v-critere"><legend>' + T('Prix payé') + '</legend><div class="v-prix">'
      + '<label class="v-pastille v-pastille--case"><input type="checkbox" name="gratuit"><span>' + T('Gratuit') + '</span></label>'
      + '<input class="n-champ__saisie" type="number" name="fait_prix_montant" min="0" step="0.01" inputmode="decimal" aria-label="' + esc(T('Montant')) + '" placeholder="' + esc(T('Montant')) + '">'
      + '<select class="n-champ__saisie" name="fait_prix_devise" aria-label="' + esc(T('Devise')) + '">' + options(ref.faits.prix_devise) + '</select>'
      + '<select class="n-champ__saisie" name="fait_prix_unite" aria-label="' + esc(T('Unité')) + '">' + options(ref.unites) + '</select></div></fieldset>';
    if (genre !== 'mouillage' && !g.criteres.length) return prix;
    var o = [bloc(T('Conditions pendant votre séjour'), ref.conditions.map(function (c) {
      var valeurs = c[0] === 'vent_de' ? c[2].map(function (v) { return [v[0], secteurAffiche(v[1])]; }) : c[2];
      return '<fieldset class="v-critere"><legend>' + esc(c[1]) + '</legend>' + pastilles('cond_' + c[0], valeurs) + '</fieldset>';
    }).join(''))];
    var manquants = g.criteres.filter(function (c) { return manque.indexOf(c.cle) >= 0; });
    if (manquants.length) o.push(bloc(T('Ce qui manque sur cette fiche'), manquants.map(function (c) { return critere(c, true); }).join(''), 'v-bloc--manque'));
    g.groupes.forEach(function (gr) {
      var du = g.criteres.filter(function (c) { return c.groupe === gr[0] && manque.indexOf(c.cle) < 0; });
      if (du.length) o.push(bloc(gr[1], du.map(function (c) { return critere(c, false); }).join('')));
    });
    if (genre !== 'mouillage') {
      o.push(bloc(T('Ce que vous avez constaté'),
        '<fieldset class="v-critere"><legend>' + T('Poste occupé') + '</legend>' + pastilles('fait_poste', ref.faits_port.poste) + '</fieldset>'
        + '<fieldset class="v-critere"><legend>' + T('Électricité au quai') + '</legend>' + pastilles('fait_tension', ref.faits_port.tension, true) + '</fieldset>'
        + prix));
      o.push('<details class="v-plus"><summary>' + T('Services vus au ponton et autour') + '</summary>' + g.autour.map(function (a) {
        return '<fieldset class="v-critere"><legend>' + esc(a[0]) + '</legend>' + pastilles('services', a[1], true) + '</fieldset>';
      }).join('') + '</details>');
      return o.join('');
    }
    o.push(bloc(T('Ce que vous avez constaté'),
      '<fieldset class="v-critere"><legend>' + T('Amarrage utilisé') + '</legend>' + pastilles('fait_amarrage', ref.faits.amarrage) + '</fieldset>'
      + '<fieldset class="v-critere"><legend>' + T('Fond trouvé') + '</legend>' + pastilles('fait_fond', ref.faits.fond, true) + '</fieldset>'
      + '<fieldset class="v-critere"><legend>' + T('Profondeur où vous avez mouillé') + '</legend><div class="v-prix">'
      + '<input class="n-champ__saisie" type="number" name="fait_profondeur_m" min="0" max="60" step="0.1" inputmode="decimal" aria-label="' + esc(T('Profondeur en mètres')) + '" placeholder="m"></div></fieldset>'
      + '<fieldset class="v-critere"><legend>' + T('L’ancre a-t-elle tenu ?') + '</legend>' + pastilles('fait_tenue_experience', ref.faits.tenue_experience) + '</fieldset>'
      + prix
      + '<fieldset class="v-critere"><legend>' + T('Trajet en annexe') + '</legend>' + pastilles('fait_trajet_annexe', ref.faits.trajet_annexe) + '</fieldset>'));
    o.push('<details class="v-plus"><summary>' + T('Services vus à terre') + '</summary>' + ref.autour.map(function (a) {
      return '<fieldset class="v-critere"><legend>' + esc(a[0]) + '</legend>' + pastilles('services', a[1], true) + '</fieldset>';
    }).join('') + '</details>');
    return o.join('');
  }
  function fournisseursHtml(ref) {
    return ref.fournisseurs.map(function (f) {  // logos : SVG du build (page_compte.FOURNISSEURS), pas une saisie
      return '<li><button class="n-btn n-btn--secondaire n-btn--large k-tiers" type="button" data-fournisseur="' + esc(f[0]) + '"' + (f[3] ? '' : ' data-bientot="1"') + '>'
        + '<svg class="k-tiers__logo" viewBox="0 0 24 24" aria-hidden="true" focusable="false">' + f[2] + '</svg><span>' + T('Continuer avec {nom}', { nom: esc(f[1]) }) + '</span>'
        + (f[3] ? '' : ' <span class="n-badge k-bientot">' + T('bientôt') + '</span>') + '</button></li>';
    }).join('');
  }
  // Ce que le formulaire dit, bloc par bloc : {conditions, criteres, faits, services} depuis les champs cond_/crit_/fait_/services.
  function lireBlocs(form) {
    var d = { conditions: {}, criteres: {}, faits: {}, services: [] };
    Array.prototype.forEach.call(form.elements, function (el) {
      if (!el.name || el.type === 'file') return;
      var m = /^(cond|crit|fait)_(.+)$/.exec(el.name);
      if (el.name === 'services') { if (el.checked) d.services.push(el.value); return; }
      if (!m) return;
      var b = { cond: 'conditions', crit: 'criteres', fait: 'faits' }[m[1]], cle = m[2];
      if (el.type === 'radio') { if (el.checked) d[b][cle] = el.value; }
      else if (el.type === 'checkbox') { if (el.checked) (d[b][cle] = d[b][cle] || []).push(el.value); }
      else if (el.type === 'number') { if (el.value !== '') d[b][cle] = parseFloat(el.value); }
      else if (el.tagName === 'SELECT') { d[b][cle] = el.value; }
    });
    if (form.elements.gratuit && form.elements.gratuit.checked) d.faits.prix_montant = 0;
    if (d.faits.prix_montant === undefined) { delete d.faits.prix_devise; delete d.faits.prix_unite; }
    return d;
  }
  window.portolea = window.portolea || {};
  window.portolea.avisFormulaire = { niveau2: niveau2Html, fournisseurs: fournisseursHtml, lireBlocs: lireBlocs, champRefuse: champRefuse };

  var racine = document.querySelector('.v-avis');
  if (!racine) return;
  var page = document.querySelector('.s-page');
  var cfg = { url: racine.getAttribute('data-supabase-url'), cle: racine.getAttribute('data-supabase-cle'),
    lieu: racine.getAttribute('data-lieu'), id: racine.getAttribute('data-lieu-id'), genre: racine.getAttribute('data-genre'), photosMax: parseInt(racine.getAttribute('data-photos-max'), 10) || 5,
    manque: (racine.getAttribute('data-manque') || '').split(',').filter(Boolean) };
  var LANGUE = P.LANGUE;
  var URL_ESPACE = '/' + LANGUE + '/compte/';
  var MODIFIER = T('Modifier mon avis');
  var CLE_BROUILLON = 'portolea.avis.' + cfg.lieu, CLE_OUVRIR = 'portolea.avis.ouvrir';
  var LIBELLES_NOTE = ['', T('À éviter'), T('Décevant'), T('Correct'), T('Très bien'), T('Exceptionnel')];
  var dire = (window.portolea && window.portolea.dire) || function (t) { window.alert(t); };
  var form = racine.querySelector('form'), volet = racine.querySelector('.v-avis__volet');
  page.appendChild(racine);  // hors des colonnes de la fiche (la colonne « En bref », collante, a son propre empilement) : le volet passe au-dessus de tout
  var refCharge = null, uid = null, profil = null, existant = null, photos = [], ouvreur = null, envoiEnCours = false, referentielPromesse = null;

  /* ---- panneau ---- */
  function montrer(etat) {
    racine.querySelectorAll('[data-etat]').forEach(function (el) { el.hidden = el.getAttribute('data-etat') !== etat; });
  }
  function erreur(texte) {
    var el = form.querySelector('[data-erreur]');
    el.textContent = texte || ''; el.hidden = !texte;
    if (texte) el.scrollIntoView({ block: 'nearest' });
  }
  function ouvrir(mode, declencheur) {
    window.portolea.suivre('avis_ouverture', { mode: mode || 'avis', etape: !cfg.url ? 'demo' : sb.session() ? 'formulaire' : 'connexion' });  // D078
    ouvreur = declencheur || null;
    racine.hidden = false;
    document.body.classList.add('v-avis-ouvert');
    volet.scrollTop = 0;
    if (!cfg.url) { montrer('demo'); volet.focus(); return; }
    if (!sb.session()) { montrer('connexion'); sessionStorage.setItem(CLE_OUVRIR, mode || 'avis'); connexionPrete(); volet.focus(); return; }
    montrer('attente');
    Promise.all([charger(), referentiel()]).then(function (r) {
      construireNiveau2(r[1]); formulaire(mode);
    }, function (e) {
      if (e.message === 'anonyme' || e.statut === 401) { sb.oublier(); montrer('connexion'); sessionStorage.setItem(CLE_OUVRIR, mode || 'avis'); }
      else if (e.message === 'profil') { sessionStorage.setItem('portolea.retour', location.pathname); sessionStorage.setItem(CLE_OUVRIR, mode || 'avis'); location.href = URL_ESPACE; }
      else if (e.message === 'referentiel') { montrer('demo'); racine.querySelector('[data-etat="demo"] p').textContent = T('Le formulaire est indisponible hors ligne : réessayez une fois connecté à Internet.'); }
      else { montrer('formulaire'); erreur(traduire(e)); }
    });
  }
  function connexionPrete() {
    referentiel().then(construireFournisseurs, function () {
      racine.querySelector('[data-fournisseurs-liste]').innerHTML = '<li class="t-petit">' + T('Connexion indisponible hors ligne.') + '</li>';
    });
  }
  function fermer() {
    racine.hidden = true;
    document.body.classList.remove('v-avis-ouvert');
    if (ouvreur && ouvreur.focus) ouvreur.focus();
  }
  function versFournisseur(fournisseur) {
    sessionStorage.setItem('portolea.retour', location.pathname);
    sb.connecter(fournisseur);
  }

  /* ---- données du membre ---- */
  function charger() {
    return sb.rafraichir().then(function (s) {
      uid = sb.sujet(s.access_token);
      if (!uid) throw new Error('anonyme');
      return sb.api('/rest/v1/profils?select=pseudo,langue,bateau,role&id=eq.' + uid);
    }).then(function (rows) {
      profil = rows && rows[0];
      if (!profil) throw new Error('profil');
      return sb.api('/rest/v1/avis?select=*&lieu_id=eq.' + encodeURIComponent(cfg.id) + '&membre_id=eq.' + uid);
    }).then(function (rows) { existant = rows && rows[0] ? rows[0] : null; });
  }
  function bateauTexte(b) {
    if (!b || (!b.type && !b.longueur_m)) return '';
    var o = [];
    if (b.type) o.push(b.type);
    if (b.longueur_m) o.push(b.longueur_m + ' m');
    if (b.tirant_eau_m) o.push(T('tirant d’eau {m} m', { m: b.tirant_eau_m }));
    return o.join(', ');
  }

  /* ---- niveau 2 et boutons de connexion, construits depuis /assets/avis.json (un fichier pour toutes les fiches) ---- */
  function referentiel() {
    if (!referentielPromesse) {
      referentielPromesse = fetch('/assets/avis.json').then(function (r) { if (!r.ok) throw new Error('referentiel'); return r.json(); })
        .then(function (j) { refCharge = j; return j; })
        .catch(function () { referentielPromesse = null; throw new Error('referentiel'); });
    }
    return referentielPromesse;
  }
  function construireNiveau2(ref) {
    var zone = racine.querySelector('[data-niveau2-contenu]');
    if (!zone.childElementCount) zone.innerHTML = niveau2Html(ref, cfg.genre, cfg.manque);
  }
  function construireFournisseurs(ref) {
    var ul = racine.querySelector('[data-fournisseurs-liste]');
    if (!ul.childElementCount) ul.innerHTML = fournisseursHtml(ref);
  }

  /* ---- formulaire ---- */
  function moisCourant() { var d = new Date(); return d.getFullYear() + '-' + ('0' + (d.getMonth() + 1)).slice(-2); }
  function formulaire(mode) {
    var visite = form.elements.visite;
    visite.max = moisCourant();
    var texteBateau = bateauTexte(profil.bateau);
    racine.querySelector('[data-bateau]').hidden = !texteBateau;
    racine.querySelector('[data-bateau-texte]').textContent = texteBateau;
    racine.querySelector('[data-titre]').textContent = existant ? T('Modifier mon avis') : T('Votre avis');
    racine.querySelector('[data-envoyer-texte]').textContent = existant ? T('Mettre à jour mon avis') : T('Publier mon avis');
    racine.querySelector('[data-supprimer]').hidden = !existant;
    form.reset(); photos = []; rendrePhotos(); erreur('');
    if (existant) ecrire(depuisBase(existant));
    else {
      var brouillon = null;
      try { brouillon = JSON.parse(sessionStorage.getItem(CLE_BROUILLON)); } catch (e) { brouillon = null; }
      if (brouillon) ecrire(brouillon); else visite.value = moisCourant();
    }
    noteLibelle(); compteur();
    var niveau2 = racine.querySelector('[data-niveau2]');
    if (mode === 'completer') niveau2.open = true;
    montrer('formulaire');
    if (mode === 'photo') form.elements.photos.click();
    else if (mode === 'completer') niveau2.scrollIntoView({ block: 'start' });
    else volet.focus();
  }
  function depuisBase(a) {
    return { note: String(a.note), visite: (a.visite || '').slice(0, 7), texte: a.texte || '', video: a.video || '', conditions: a.conditions || {},
      criteres: a.criteres || {}, faits: a.faits || {}, services: a.services || [] };
  }
  function lire() {
    var d = lireBlocs(form);
    d.note = form.elements.note.value || ''; d.visite = form.elements.visite.value; d.texte = form.elements.texte.value.trim();
    d.video = form.elements.video.value.trim();
    return d;
  }
  function ecrire(d) {
    if (d.note) form.elements.note.value = d.note;
    form.elements.visite.value = d.visite || moisCourant();
    form.elements.texte.value = d.texte || '';
    form.elements.video.value = d.video || '';
    var blocs = { cond: d.conditions || {}, crit: d.criteres || {}, fait: d.faits || {} };
    Array.prototype.forEach.call(form.elements, function (el) {
      var m = /^(cond|crit|fait)_(.+)$/.exec(el.name || '');
      if (el.name === 'services') { el.checked = (d.services || []).indexOf(el.value) >= 0; return; }
      if (!m) return;
      var v = blocs[m[1]][m[2]];
      if (v === undefined) return;
      if (el.type === 'radio' || el.type === 'checkbox') el.checked = Array.isArray(v) ? v.indexOf(el.value) >= 0 : String(v) === el.value;
      else el.value = v;
    });
    if (form.elements.gratuit) form.elements.gratuit.checked = (d.faits || {}).prix_montant === 0;
  }
  function brouillon() { if (!existant) try { sessionStorage.setItem(CLE_BROUILLON, JSON.stringify(lire())); } catch (e) { /* plein */ } }
  function noteLibelle() { racine.querySelector('[data-note-libelle]').textContent = LIBELLES_NOTE[parseInt(form.elements.note.value, 10) || 0]; }
  function compteur() { racine.querySelector('[data-compteur]').textContent = String(form.elements.texte.value.length); }

  /* ---- signaler (table signalements, DSA notice & action) : un avis, une photo, ou une information erronée de la fiche.
     Sans compte, une adresse e-mail pour la réponse ; la base vérifie quotas et adresse (migrations 004 et 024). ---- */
  var MOTIFS = [['illegal', T('Contenu illégal')], ['injurieux', T('Propos injurieux ou haineux')], ['publicite', T('Publicité ou spam')],
    ['donnees_personnelles', T('Données personnelles exposées')], ['faux', T('Information fausse ou trompeuse')],
    ['droit_auteur', T('Atteinte au droit d’auteur')], ['autre', T('Autre motif')]];
  var RUBRIQUES = [['position', T('Position')], ['profondeur', T('Profondeur')], ['fond', T('Fond')], ['abri', T('Abri')],
    ['equipements', T('Équipements')], ['services', T('Services')], ['tarifs', T('Tarifs')], ['contacts', T('Contacts et horaires')],
    ['texte', T('Texte de la fiche')], ['photo', T('Photo')], ['autre', T('Autre')]];
  var EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;  // même règle que la base (signalements, 004)
  // Ce que la base reçoit, ou {erreur}. d : {objet, id, motif, rubriques: [[cle, valeur]], texte, email} ; membre : la base prend
  // alors son compte et ignore l'e-mail. Fiche : motif « faux », une ligne par rubrique cochée (« profondeur : 3 m »), puis le commentaire.
  function corpsSignalement(d, membre) {
    var lieu = d.objet === 'lieu', texte = (d.texte || '').trim(), email = (d.email || '').trim();
    if (lieu && !d.rubriques.length) return { erreur: T('Cochez au moins une information qui ne va pas.') };
    if (!lieu && !d.motif) return { erreur: T('Choisissez le motif du signalement.') };
    if (!lieu && (d.motif === 'illegal' || d.motif === 'droit_auteur') && texte.length < 10) return { erreur: T('Expliquez en quelques mots ce qui rend ce contenu illicite.') };
    if (lieu) texte = d.rubriques.map(function (r) { var v = (r[1] || '').trim(); return r[0] + (v ? ' : ' + v : ''); }).join('\n') + (texte ? '\n\n' + texte : '');
    if (texte.length > 1000) return { erreur: T('Mille caractères au plus.') };
    if (!membre && (email.length > 120 || !EMAIL.test(email))) return { erreur: T('Indiquez une adresse e-mail valide : elle sert à vous répondre.') };
    return { corps: { objet: d.objet, objet_id: String(d.id), motif: lieu ? 'faux' : d.motif, texte: texte || null, email: membre ? null : email } };
  }
  function erreurSignalement(e) {
    var m = (e && e.message) || '';
    if (/quota_signalements/.test(m)) return T('Trop de signalements envoyés depuis une heure : réessayez plus tard, ou écrivez-nous depuis la page Contact.');
    if (/signalements_check\b|signalements_email_longueur/.test(m)) return T('Cette adresse e-mail n’est pas acceptée : vérifiez-la.');
    if (/signalements_texte_check/.test(m)) return T('Mille caractères au plus.');
    if (/membre_id_fkey/.test(m)) return T('Finalisez d’abord votre inscription dans votre espace membre.');
    return sb.erreur(e);
  }
  function formSignalementHtml(objet, membre) {
    var lieu = objet === 'lieu';
    var choix = lieu
      ? '<fieldset class="v-champ"><legend>' + T('Ce qui ne va pas sur la fiche') + '</legend>' + pastilles('rubrique', RUBRIQUES, true) + '</fieldset>'
        + RUBRIQUES.map(function (r) {
          return '<div class="n-champ" data-valeur-de="' + r[0] + '" hidden><label class="n-champ__label" for="v-sig-' + r[0] + '">' + T('{rubrique} : la bonne valeur', { rubrique: esc(r[1]) })
            + ' <span class="v-facultatif">' + T('si vous la connaissez') + '</span></label><input class="n-champ__saisie" id="v-sig-' + r[0] + '" name="valeur_' + r[0] + '" type="text" maxlength="80"></div>';
        }).join('')
      : '<fieldset class="v-champ"><legend>' + T('Motif') + '</legend>' + pastilles('motif', MOTIFS, false, false) + '</fieldset>';
    return '<form class="v-form" novalidate data-form-signalement>' + choix
      + '<div class="n-champ"><label class="n-champ__label" for="v-sig-texte">' + (lieu ? T('Commentaire') : T('Précisions')) + ' <span class="v-facultatif">' + T('facultatif') + '</span></label>'
      + '<textarea class="n-champ__saisie v-texte" id="v-sig-texte" name="texte" maxlength="1000" rows="4" placeholder="'
      + esc(lieu ? T('Ce que vous avez constaté sur place, et quand.') : T('Ce qui pose problème dans ce contenu.')) + '"></textarea></div>'
      + '<div class="n-champ" data-email' + (membre ? ' hidden' : '') + '><label class="n-champ__label" for="v-sig-email">' + T('Votre adresse e-mail') + '</label>'
      + '<input class="n-champ__saisie" id="v-sig-email" name="email" type="email" maxlength="120" autocomplete="email">'
      + '<p class="n-champ__aide t-petit">' + T('Pour vous répondre, rien d’autre.') + '</p></div>'
      + '<p class="k-erreur n-alerte n-alerte--danger" data-erreur-signalement hidden role="alert"></p>'
      + '<div class="v-actions"><button class="n-btn n-btn--primaire" type="submit">' + T('Envoyer le signalement') + '</button></div>'
      + '<p class="t-petit v-legal">' + T('En l’envoyant, vous déclarez de bonne foi que ces informations sont exactes et complètes. Le signalement est effacé un an après son traitement.') + '</p></form>';
  }
  var zoneSig = null, accuse = null, sig = null;
  function ouvrirSignalement(objet, id, declencheur) {
    window.portolea.suivre('signalement_ouverture', { objet: objet });
    ouvreur = declencheur || null;
    racine.hidden = false;
    document.body.classList.add('v-avis-ouvert');
    volet.scrollTop = 0;
    racine.querySelector('[data-titre]').textContent = objet === 'lieu' ? T('Signaler une information erronée') : objet === 'photo' ? T('Signaler cette photo') : T('Signaler cet avis');
    if (!cfg.url) { montrer('demo'); volet.focus(); return; }
    if (!zoneSig) {
      var corps = racine.querySelector('.v-avis__corps');
      zoneSig = document.createElement('div'); zoneSig.setAttribute('data-etat', 'signalement');
      accuse = document.createElement('div'); accuse.className = 'v-etat'; accuse.setAttribute('data-etat', 'signale');
      accuse.innerHTML = '<p class="v-merci" role="status" data-accuse></p><p data-accuse-suite></p><button class="n-btn n-btn--secondaire" type="button" data-fermer>' + T('Fermer') + '</button>';
      corps.appendChild(zoneSig); corps.appendChild(accuse);
      zoneSig.addEventListener('change', function (e) {
        if (e.target.name === 'rubrique') zoneSig.querySelector('[data-valeur-de="' + e.target.value + '"]').hidden = !e.target.checked;
      });
      zoneSig.addEventListener('submit', function (e) { e.preventDefault(); envoyerSignalement(e.target); });
    }
    sig = { objet: objet, id: id };
    zoneSig.innerHTML = formSignalementHtml(objet, !!sb.session());
    montrer('signalement');
    volet.focus();
  }
  function envoyerSignalement(f) {
    if (envoiEnCours) return;
    var champEmail = f.querySelector('[data-email]'), membre = champEmail.hidden && !!sb.session();
    var err = f.querySelector('[data-erreur-signalement]');
    var dit = function (t) { err.textContent = t || ''; err.hidden = !t; if (t) err.scrollIntoView({ block: 'nearest' }); };
    var rubriques = Array.prototype.map.call(f.querySelectorAll('input[name="rubrique"]:checked'), function (c) { return [c.value, f.elements['valeur_' + c.value].value]; });
    var motif = f.querySelector('input[name="motif"]:checked');
    var r = corpsSignalement({ objet: sig.objet, id: sig.id, motif: motif && motif.value, rubriques: rubriques, texte: f.elements.texte.value, email: f.elements.email.value }, membre);
    if (r.erreur) return dit(r.erreur);
    dit('');
    var bouton = f.querySelector('button[type="submit"]');
    envoiEnCours = true; bouton.disabled = true;
    (membre ? sb.rafraichir() : Promise.resolve()).then(function () {
      return sb.api('/rest/v1/signalements', { method: 'POST', corps: r.corps, prefer: 'return=minimal', anonyme: !membre });
    }).then(function () {
      accuse.querySelector('[data-accuse]').textContent = T('Merci, votre signalement est bien reçu ({date}).',
        { date: P.date(new Date().toISOString(), { day: 'numeric', month: 'long', year: 'numeric', hour: '2-digit', minute: '2-digit' }) });
      accuse.querySelector('[data-accuse-suite]').textContent = membre ? T('Un modérateur l’examine et vous répondra à l’adresse e-mail de votre compte.')
        : T('Un modérateur l’examine et vous répondra à {email}.', { email: r.corps.email });
      window.portolea.suivre('signalement_envoye', { objet: sig.objet });
      montrer('signale');
      accuse.querySelector('[data-fermer]').focus();
    }, function (e) {
      // Session expirée : le membre continue comme visiteur, avec son adresse e-mail.
      if (membre && (e.message === 'anonyme' || e.statut === 401)) {
        sb.oublier(); champEmail.hidden = false; f.elements.email.focus();
        dit(T('Votre session a expiré : indiquez votre adresse e-mail pour envoyer le signalement.')); return;
      }
      dit(erreurSignalement(e));
    }).then(function () { envoiEnCours = false; bouton.disabled = false; });
  }

  /* ---- photos : réduites en WebP dans le navigateur, sans métadonnées ---- */
  function ajouterPhotos(fichiers) {
    var place = cfg.photosMax - photos.length;
    if (fichiers.length > place) dire(place <= 0 ? T('Cinq photos au plus par avis.') : T('Seules les {n} premières photos sont gardées (cinq au plus).', { n: place }));
    Array.prototype.slice.call(fichiers, 0, Math.max(place, 0)).forEach(function (f) {
      reduire(f).then(function (p) { photos.push(p); rendrePhotos(); }, function () { dire(T('Photo illisible : {nom}', { nom: f.name })); });
    });
  }
  function reduire(fichier) {
    return new Promise(function (resoudre, rejeter) {
      var url = URL.createObjectURL(fichier), img = new Image();
      img.onload = function () {
        URL.revokeObjectURL(url);
        var k = Math.min(1, 2000 / Math.max(img.naturalWidth, img.naturalHeight));
        var l = Math.round(img.naturalWidth * k), h = Math.round(img.naturalHeight * k);
        if (l < 400 || h < 400) { rejeter(new Error('petite')); return; }
        var c = document.createElement('canvas'); c.width = l; c.height = h;
        c.getContext('2d').drawImage(img, 0, 0, l, h);
        c.toBlob(function (blob) {
          if (!blob) { rejeter(new Error('webp')); return; }
          resoudre({ blob: blob, largeur: l, hauteur: h, apercu: URL.createObjectURL(blob), legende: '' });
        }, 'image/webp', 0.85);
      };
      img.onerror = function () { URL.revokeObjectURL(url); rejeter(new Error('format')); };
      img.src = url;
    });
  }
  function rendrePhotos() {
    var ul = racine.querySelector('[data-photos]');
    ul.innerHTML = '';
    photos.forEach(function (p, i) {
      var li = document.createElement('li');
      var img = document.createElement('img'); img.src = p.apercu; img.alt = ''; img.width = 96; img.height = 72;
      var legende = document.createElement('input'); legende.type = 'text'; legende.className = 'n-champ__saisie'; legende.maxLength = 200;
      legende.placeholder = T('Légende (facultatif)'); legende.value = p.legende; legende.setAttribute('aria-label', T('Légende de la photo {n}', { n: i + 1 }));
      legende.addEventListener('input', function () { p.legende = legende.value; });
      var retirer = document.createElement('button'); retirer.type = 'button'; retirer.className = 'n-btn n-btn--discret'; retirer.textContent = T('Retirer');
      retirer.addEventListener('click', function () { URL.revokeObjectURL(p.apercu); photos.splice(i, 1); rendrePhotos(); });
      li.appendChild(img); li.appendChild(legende); li.appendChild(retirer); ul.appendChild(li);
    });
    racine.querySelector('.v-ajouter-photo').hidden = photos.length >= cfg.photosMax;
  }

  /* ---- envoi ---- */
  function traduire(e) {
    var m = e.message || '';
    if (/schema cache|Could not find the table/i.test(m)) return T('La base n’est pas encore prête pour les avis (migration 004 à exécuter, docs/SUPABASE.md §3).');
    if (/quota_atteint/.test(m)) return T('Vous avez atteint la limite du jour (10 avis, 20 photos, 10 suggestions). Revenez demain.');
    if (/inscription_non_finalisee/.test(m)) return T('Finalisez d’abord votre inscription dans votre espace membre.');
    if (/lieu_inconnu/.test(m)) return T('Cette fiche a changé depuis l’ouverture de la page : rechargez-la, puis réessayez.');
    if (/date_de_visite_invalide/.test(m)) return T('Le mois du séjour doit être passé ou en cours.');
    if (/video_invalide|avis_video_check/.test(m)) return T('Le lien vidéo doit commencer par https:// et venir de YouTube, Vimeo, Facebook, Instagram ou TikTok.');
    if (/valeur_invalide|champ_inconnu|service_inconnu|valeurs_invalides/.test(m)) {
      var champ = champRefuse(m, refCharge, cfg.genre);
      return champ ? T('La réponse donnée à « {champ} » n’est pas acceptée : effacez-la (cliquez de nouveau dessus) puis publiez. Nous sommes prévenus.', { champ: champ })
        : T('Une réponse du formulaire n’est pas acceptée ({detail}) : effacez les réponses facultatives puis publiez.', { detail: m.slice(0, 80) });
    }
    if (/chemin_invalide|avis_inconnu/.test(m)) return T('L’envoi de la photo a été refusé.');
    if (e.statut === 403) return T('La base a refusé l’envoi : {raison}.', { raison: m || T('droits insuffisants') });
    if (e.statut === 413 || /too large|exceeded/i.test(m)) return T('Une photo est trop lourde après réduction : essayez une autre.');
    return sb.erreur(e);
  }
  function envoyer() {
    if (envoiEnCours) return;
    var d = lire();
    if (!d.note) return erreur(T('Choisissez une note, de une à cinq étoiles de mer.'));
    if (!/^\d{4}-\d{2}$/.test(d.visite) || d.visite > moisCourant()) return erreur(T('Indiquez le mois de votre séjour (passé ou en cours).'));
    if (d.texte.length > 2000) return erreur(T('Votre avis dépasse 2 000 caractères.'));
    if (!videoValide(d.video)) return erreur(T('Le lien vidéo doit commencer par https:// et venir de YouTube, Vimeo, Facebook, Instagram ou TikTok.'));
    erreur('');
    var corps = { ext_key: cfg.lieu, note: parseInt(d.note, 10), texte: d.texte || null, video: d.video || null, visite: d.visite + '-01',
      conditions: d.conditions, criteres: d.criteres, faits: d.faits, services: d.services, langue: profil.langue || LANGUE };
    var bouton = form.querySelector('[data-envoyer]');
    envoiEnCours = true; bouton.disabled = true;
    var requete = existant
      ? sb.api('/rest/v1/avis?id=eq.' + existant.id, { method: 'PATCH', corps: corps, prefer: 'return=representation' })
      : sb.api('/rest/v1/avis', { method: 'POST', corps: corps, prefer: 'return=representation' });
    var avis = null, ratees = 0;
    requete.then(function (rows) {
      avis = rows[0]; existant = avis;
      return photos.reduce(function (suite, p) {
        return suite.then(function () { return envoyerPhoto(p, avis.id).catch(function () { ratees += 1; }); });
      }, Promise.resolve());
    }).then(function () {
      sessionStorage.removeItem(CLE_BROUILLON);
      photos.forEach(function (p) { URL.revokeObjectURL(p.apercu); }); photos = [];
      var texte = avis.statut === 'publie' ? T('Merci ! Votre avis est publié.') : T('Merci ! Votre avis est en relecture, il paraîtra sous 48 h.');
      if (ratees) texte += ' ' + (ratees > 1 ? T('{n} photos n’ont pas pu être envoyées.', { n: ratees }) : T('1 photo n’a pas pu être envoyée.'));
      racine.querySelector('[data-merci-texte]').textContent = texte;
      window.portolea.suivre('avis_envoye', { note: parseInt(d.note, 10), statut: avis.statut, photos_ratees: ratees });
      montrer('merci');
      marquerOuvreurs();
    }).catch(function (e) {
      if (e.statut === 401) { sb.oublier(); montrer('connexion'); return; }
      erreur(traduire(e));
    }).then(function () { envoiEnCours = false; bouton.disabled = false; });
  }
  function envoyerPhoto(p, avisId) {
    var chemin = uid + '/' + Date.now().toString(36) + Math.random().toString(36).slice(2, 8) + '.webp';
    return sb.api('/storage/v1/object/photos/' + chemin, { method: 'POST', corps: p.blob }).then(function () {
      return sb.api('/rest/v1/photos', { method: 'POST', corps: { ext_key: cfg.lieu, avis_id: avisId, chemin: chemin,
        largeur: p.largeur, hauteur: p.hauteur, legende: p.legende.trim() || null } });
    });
  }
  function supprimer() {
    if (!existant || !window.confirm(T('Supprimer votre avis sur ce lieu et les photos envoyées avec lui ?'))) return;
    var id = existant.id, f = '&avis_id=eq.' + id + '&membre_id=eq.' + uid;
    // Recette B6 (14/12) : les photos de l'avis partent avec lui (fichiers, puis lignes), sinon elles restaient en base et dans l'export.
    // Recette 22/12 : un seul DELETE du bucket avec la liste des chemins (corps JSON) ; le DELETE par fichier, envoyé avec un
    // en-tête JSON sans corps, était refusé (400) et l'erreur avalée : les fichiers restaient dans le bucket.
    sb.api('/rest/v1/photos?select=id,chemin' + f).then(function (rows) {
      if (!rows.length) return null;
      return sb.api('/storage/v1/object/photos', { method: 'DELETE', corps: { prefixes: rows.map(function (p) { return p.chemin; }) } })
        .then(function () { return sb.api('/rest/v1/photos?' + f.slice(1), { method: 'DELETE' }); });
    }).then(function () { return sb.api('/rest/v1/avis?id=eq.' + id, { method: 'DELETE' }); }).then(function () {
      existant = null; dire(T('Avis supprimé.')); fermer(); marquerOuvreurs();
    }, function (e) { erreur(traduire(e)); });
  }
  function marquerOuvreurs() {
    page.querySelectorAll('.l-score__avis').forEach(function (a) {
      var t = a.lastChild;
      if (!t || t.nodeType !== 3) return;
      if (a.libelle === undefined) a.libelle = t.textContent;  // « Donnez votre avis », déjà dans la langue de la page
      t.textContent = existant ? MODIFIER : a.libelle;
    });
  }

  /* ---- branchement ---- */
  // Boutons de la fiche qui menaient à la connexion : « Donnez votre avis », « Compléter », « Ajouter une photo », ceux du bloc Avis des ports.
  page.addEventListener('click', function (e) {
    var a = e.target.closest('a[href$="/compte/connexion/"]');
    if (!a) return;
    var mode = a.classList.contains('l-score__avis') || a.closest('#avis') && /avis/i.test(a.textContent) ? 'avis'
      : a.closest('.l-score__manque') ? 'completer' : a.closest('.l-media__envoi') || a.closest('#avis') ? 'photo' : null;
    if (!mode) return;
    e.preventDefault();
    ouvrir(mode, a);
  });
  // « Signaler » : sous un avis, dans la visionneuse d'une photo, au pied de la fiche (« Signaler une information erronée »).
  document.addEventListener('click', function (e) {
    var b = e.target.closest('[data-signaler]');
    if (!b) return;
    e.preventDefault();
    var objet = b.getAttribute('data-signaler');
    if (objet === 'photo') { fenetre.fermer(); ouvrirSignalement('photo', visionneuse.querySelector('img').getAttribute('data-photo-id'), enCours[rang].closest('button')); return; }
    ouvrirSignalement(objet, objet === 'lieu' ? cfg.lieu : b.getAttribute('data-id'), b);
  });
  racine.addEventListener('click', function (e) {
    if (e.target.closest('[data-fermer]')) { fermer(); return; }
    var f = e.target.closest('[data-fournisseur]');
    if (f) {
      if (f.hasAttribute('data-bientot')) { dire(T('{nom} arrive bientôt. Utilisez un autre compte en attendant.', { nom: sb.NOMS[f.getAttribute('data-fournisseur')] })); return; }
      versFournisseur(f.getAttribute('data-fournisseur')); return;
    }
    if (e.target.closest('[data-supprimer]')) { supprimer(); return; }
    // Pastille déjà cochée : un second clic l'efface (« Je ne sais pas »)
    var radio = e.target.matches('input[type="radio"]') && e.target.closest('[data-decochable]') ? e.target : null;
    if (radio) {
      var etait = radio.getAttribute('data-etait') === '1';
      racine.querySelectorAll('input[type="radio"][name="' + radio.name + '"]').forEach(function (r) { r.removeAttribute('data-etait'); });
      if (etait) setTimeout(function () { radio.checked = false; brouillon(); }, 0);
    }
  });
  racine.addEventListener('pointerdown', function (e) {
    var label = e.target.closest('.v-pastille');
    var radio = label && label.querySelector('input[type="radio"]');
    if (radio && radio.checked) radio.setAttribute('data-etait', '1');
  });
  form.addEventListener('submit', function (e) { e.preventDefault(); envoyer(); });
  form.addEventListener('input', function (e) {
    if (e.target.name === 'texte') compteur();
    brouillon();
  });
  form.addEventListener('change', function (e) {
    if (e.target.name === 'note') noteLibelle();
    if (e.target.name === 'photos') { ajouterPhotos(e.target.files); e.target.value = ''; return; }
    if (e.target.name === 'gratuit' && e.target.checked) form.elements.fait_prix_montant.value = '';
    brouillon();
  });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && !racine.hidden) fermer(); });

  /* ---- avis publiés : lus en direct par tout le monde (RLS : statut publié), photos du bucket privé via la clé publique ---- */
  function etoilesHtml(note5) {
    return '<span class="n-etoiles" role="img" aria-label="' + T('{n} étoiles de mer sur 5', { n: note5 }) + '"><span style="--n:' + Math.round(note5 * 20) + '%"></span></span>';
  }
  function chargerImage(img, chemin) {
    fetch(cfg.url + '/storage/v1/object/authenticated/photos/' + chemin, { headers: { apikey: cfg.cle, Authorization: 'Bearer ' + cfg.cle } })
      .then(function (r) { if (!r.ok) throw new Error('photo'); return r.blob(); })
      .then(function (b) { img.src = URL.createObjectURL(b); }, function () { var li = img.closest('li'); if (li) li.remove(); });
  }
  function photosHtml(liste) {
    if (!liste.length) return '';
    return '<ul class="l-avis-item__photos">' + liste.map(function (p) {
      return '<li><button type="button" class="l-avis-item__agrandir" data-agrandir aria-label="' + esc(T('Agrandir la photo')) + '">'
        + '<img width="160" height="120" alt="' + esc(p.legende || T('Photo d’un membre')) + '" loading="lazy" data-chemin="' + esc(p.chemin) + '" data-photo-id="' + esc(p.id) + '"></button>'
        + (p.legende ? '<span>' + esc(p.legende) + '</span>' : '') + '</li>';
    }).join('') + '</ul>';
  }
  function rendreAvis(section, liste, membres, photos, ref, trad) {
    trad = trad || {};
    var pseudo = {}, role = {};
    membres.forEach(function (m) { pseudo[m.id] = m.pseudo; role[m.id] = m.role; });
    var html = liste.map(function (a) {
      var qui = a.membre_id && pseudo[a.membre_id] ? pseudo[a.membre_id] : T('membre supprimé');
      var badge = a.membre_id && role[a.membre_id] && role[a.membre_id] !== 'membre' ? ' <span class="n-badge">' + T('contributeur de confiance') + '</span>' : '';
      var bateau = bateauTexte(a.bateau);
      var crits = [];
      if (ref) Object.keys(a.criteres || {}).forEach(function (c) {
        var def = grille(ref, cfg.genre).criteres.filter(function (x) { return x.cle === c; })[0];
        var val = def && def.valeurs.filter(function (v) { return v[0] === a.criteres[c]; })[0];
        if (def && val) crits.push('<li><span>' + esc(def.libelle) + '</span> ' + esc(val[1]) + '</li>');
      });
      return '<li class="l-avis-item"><p class="l-avis-item__tete"><strong>' + esc(qui) + '</strong>' + badge
        + ' <span>· ' + T('séjour {mois}', { mois: esc(P.mois(a.visite)) }) + (bateau ? ' · ' + esc(bateau) : '') + '</span></p>'
        + etoilesHtml(a.note) + texteAvis(a, trad[a.id])
        + (a.video && videoValide(a.video) ? '<p class="l-avis-item__video"><a href="' + esc(a.video) + '" target="_blank" rel="nofollow ugc noopener">' + T('Voir la vidéo') + '</a></p>' : '')
        + (crits.length ? '<ul class="l-avis-item__crits">' + crits.join('') + '</ul>' : '')
        + photosHtml(photos.filter(function (p) { return p.avis_id === a.id; }))
        + '<p class="l-avis-item__pied"><button type="button" class="l-signaler" data-signaler="avis" data-id="' + esc(a.id) + '">' + T('Signaler') + '</button></p></li>';
    }).join('');
    var seules = photos.filter(function (p) { return !liste.some(function (a) { return a.id === p.avis_id; }); });
    section.querySelector('[data-avis-liste]').innerHTML = '<ul class="l-avis-liste">' + html + '</ul>'
      + (seules.length ? '<p class="l-avis-item__tete"><strong>' + T('Photos des marins') + '</strong></p>' + photosHtml(seules) : '');
    var total = liste.reduce(function (s, a) { return s + a.note; }, 0);
    var resume = section.querySelector('[data-avis-resume]');
    if (resume && liste.length) {
      var moy = Math.round(total / liste.length * 10) / 10;
      resume.className = 'l-avis l-avis--resume';
      resume.querySelector('span').innerHTML = '<strong>' + T('{n} avis', { n: liste.length }) + '</strong> ' + T('de marins, note moyenne {note} sur 5', { note: String(moy).replace('.', ',') }) + ' ' + etoilesHtml(moy);
    }
    section.querySelectorAll('img[data-chemin]').forEach(function (img) { chargerImage(img, img.getAttribute('data-chemin')); });
  }
  // Avis dans une autre langue : sa traduction (etl/traduire_avis.py) d'abord, l'original d'un clic ; sans traduction, l'original seul.
  function texteAvis(a, traduction) {
    if (!a.texte) return '';
    var original = '<p class="l-avis-item__texte" lang="' + esc(a.langue) + '"' + (traduction ? ' hidden' : '') + '>' + esc(a.texte) + '</p>';
    if (!traduction) return original;
    return '<p class="l-avis-item__texte" lang="' + esc(LANGUE) + '">' + esc(traduction) + '</p>' + original
      + '<p class="l-avis-item__trad"><button type="button" class="n-btn n-btn--discret" data-original aria-pressed="false">' + T('Traduit automatiquement · voir l’original') + '</button></p>';
  }
  function afficherAvisPublies() {
    var section = document.getElementById('avis');
    if (!section || !cfg.url || !section.querySelector('[data-avis-liste]')) return;
    var lieu = encodeURIComponent(cfg.id);
    sb.api('/rest/v1/avis?select=id,membre_id,note,texte,video,langue,visite,criteres,bateau,cree_le&lieu_id=eq.' + lieu + '&statut=eq.publie&order=cree_le.desc&limit=20')
      .then(function (liste) {
        liste = liste || [];
        var ids = liste.map(function (a) { return a.membre_id; }).filter(function (m, i, l) { return m && l.indexOf(m) === i; });
        var avecCriteres = liste.some(function (a) { return a.criteres && Object.keys(a.criteres).length; });
        var autres = liste.filter(function (a) { return a.texte && a.langue !== LANGUE; }).map(function (a) { return a.id; });
        return Promise.all([
          ids.length ? sb.api('/rest/v1/membres_publics?select=id,pseudo,role&id=in.(' + ids.join(',') + ')') : [],
          sb.api('/rest/v1/photos?select=id,avis_id,chemin,legende&lieu_id=eq.' + lieu + '&statut=eq.publie&order=cree_le.desc&limit=30'),
          avecCriteres ? referentiel().catch(function () { return null; }) : null,
          autres.length ? sb.api('/rest/v1/avis_traductions?select=avis_id,texte&langue=eq.' + LANGUE + '&avis_id=in.(' + autres.join(',') + ')').catch(function () { return []; }) : []
        ]).then(function (r) {
          var trad = {};
          (r[3] || []).forEach(function (t) { trad[t.avis_id] = t.texte; });
          if (liste.length || (r[1] && r[1].length)) rendreAvis(section, liste, r[0] || [], r[1] || [], r[2], trad);
        });
      }).catch(function () { /* hors ligne : la page garde son résumé du dernier export */ });
  }
  afficherAvisPublies();

  // Photo d'un avis cliquée : en grand dans une fenêtre (plein écran sur téléphone), flèches entre les photos du même avis.
  var visionneuse = null, fenetre = null, enCours = [], rang = 0;
  function montrerPhoto(i) {
    rang = i;
    var img = enCours[i], fig = visionneuse.querySelector('img');
    fig.src = img.src; fig.alt = img.alt; fig.setAttribute('data-photo-id', img.getAttribute('data-photo-id'));
    var legende = img.closest('li').querySelector('span');
    visionneuse.querySelector('.l-lecteur__titre').textContent = legende ? legende.textContent : (enCours.length > 1 ? (i + 1) + ' / ' + enCours.length : '');
    visionneuse.querySelector('[data-prec]').hidden = visionneuse.querySelector('[data-suiv]').hidden = enCours.length < 2;
  }
  function agrandir(img) {
    if (!visionneuse) {
      visionneuse = document.createElement('dialog');
      visionneuse.className = 'l-lecteur l-visionneuse';
      visionneuse.setAttribute('aria-label', T('Photo d’un membre'));
      visionneuse.innerHTML = '<div class="l-lecteur__tete"><p class="l-lecteur__titre"></p>'
        + '<button class="l-signaler l-signaler--photo" type="button" data-signaler="photo">' + T('Signaler') + '</button>'
        + '<button class="l-lecteur__fermer" type="button" data-fermer aria-label="' + esc(T('Fermer la photo')) + '">×</button></div>'
        + '<div class="l-lecteur__cadre"><button type="button" class="l-visionneuse__nav" data-prec aria-label="' + esc(T('Photo précédente')) + '">‹</button>'
        + '<img alt=""><button type="button" class="l-visionneuse__nav" data-suiv aria-label="' + esc(T('Photo suivante')) + '">›</button></div>';
      document.body.appendChild(visionneuse);
      fenetre = P.modale(visionneuse, { fermeture: '[data-fermer]', fermee: function () { document.documentElement.classList.remove('s-sans-defilement'); } });
      visionneuse.addEventListener('click', function (e) {
        if (e.target.closest('[data-prec]')) montrerPhoto((rang + enCours.length - 1) % enCours.length);
        else if (e.target.closest('[data-suiv]')) montrerPhoto((rang + 1) % enCours.length);
      });
      visionneuse.addEventListener('keydown', function (e) {
        if (enCours.length < 2) return;
        if (e.key === 'ArrowLeft') montrerPhoto((rang + enCours.length - 1) % enCours.length);
        else if (e.key === 'ArrowRight') montrerPhoto((rang + 1) % enCours.length);
      });
    }
    enCours = Array.prototype.filter.call(img.closest('ul').querySelectorAll('img'), function (x) { return x.src; });
    montrerPhoto(Math.max(0, enCours.indexOf(img)));
    fenetre.ouvrir(img.closest('button'));
    document.documentElement.classList.add('s-sans-defilement');
  }
  document.addEventListener('click', function (e) {
    var b = e.target.closest('[data-agrandir]');
    if (!b) return;
    var img = b.querySelector('img');
    if (img && img.src) agrandir(img);
  });

  document.addEventListener('click', function (e) {
    var b = e.target.closest('[data-original]');
    if (!b) return;
    var item = b.closest('.l-avis-item'), textes = item.querySelectorAll('.l-avis-item__texte');
    var original = b.getAttribute('aria-pressed') !== 'true';
    textes[0].hidden = original; textes[1].hidden = !original;
    b.setAttribute('aria-pressed', String(original));
    b.textContent = original ? T('Texte original · voir la traduction') : T('Traduit automatiquement · voir l’original');
  });

  // Retour de la connexion (compte.js nous a ramenés ici) : on rouvre le panneau là où le membre en était.
  var reprise = sessionStorage.getItem(CLE_OUVRIR);
  if (reprise && cfg.url && sb.session()) { sessionStorage.removeItem(CLE_OUVRIR); ouvrir(reprise, page.querySelector('.l-score__avis')); }
  else if (cfg.url && sb.session()) {
    // Membre connecté : « Modifier mon avis » si un avis existe déjà, sans ouvrir le panneau.
    charger().then(marquerOuvreurs, function () { /* anonyme ou profil incomplet : rien à changer */ });
  }
})();

/* Portolea — « Enregistrer » des fiches : ajoute le lieu à la liste « Mes lieux » du membre (créée au premier enregistrement),
   puis le bouton devient « Lieu sauvegardé » ; un clic l'en retire. Sans session : connexion, puis retour sur la fiche qui
   termine l'enregistrement (portolea.retour, compte.js). Les lieux se retrouvent dans l'espace membre, onglet Lieux sauvegardés. */
(function () {
  'use strict';
  var P = window.portolea, T = P.T, sb = P.sb;
  var boutons = document.querySelectorAll('[data-enregistrer]');
  if (!boutons.length || !document.querySelector('[data-supabase-url]')) return;
  var cle = boutons[0].getAttribute('data-enregistrer'), idLieu = boutons[0].getAttribute('data-lieu-id'), CLE_ATTENTE = 'portolea.enregistrer';
  var dire = P.dire || function (t) { window.alert(t); };
  var liste = null, enregistre = false, occupe = false;
  var LIBELLE = boutons[0].lastChild.textContent;

  function afficher() {
    Array.prototype.forEach.call(boutons, function (b) {
      b.lastChild.textContent = enregistre ? T('Lieu sauvegardé') : LIBELLE;
      b.classList.toggle('n-btn--primaire', enregistre);
      b.classList.toggle('n-btn--secondaire', !enregistre);
      b.setAttribute('aria-pressed', enregistre ? 'true' : 'false');
      b.title = enregistre ? T('Retirer de mes lieux sauvegardés') : '';
    });
  }
  function maListe() {
    if (liste) return Promise.resolve(liste);
    return sb.api('/rest/v1/listes?select=id&order=cree_le&limit=1').then(function (rows) {
      if (rows.length) return (liste = rows[0].id);
      var uid = sb.sujet(sb.session().access_token);
      return sb.api('/rest/v1/listes', { method: 'POST', corps: { membre_id: uid, nom: T('Mes lieux') }, prefer: 'return=representation' })
        .then(function (r) { return (liste = r[0].id); });
    });
  }
  function enregistrer() {
    return maListe().then(function (id) {
      return sb.api('/rest/v1/lieux_sauvegardes', { method: 'POST', corps: { liste_id: id, ext_key: cle }, prefer: 'return=minimal,resolution=ignore-duplicates' });
    }).then(function () {
      enregistre = true; afficher();
      dire(T('Lieu sauvegardé : retrouvez-le dans votre espace membre, onglet Lieux sauvegardés.'));
      if (P.suivre) P.suivre('lieu_sauvegarde', { action: 'ajout' });
    });
  }
  function retirer() {
    return sb.api('/rest/v1/lieux_sauvegardes?lieu_id=eq.' + encodeURIComponent(idLieu), { method: 'DELETE' }).then(function () {
      enregistre = false; afficher();
      dire(T('Lieu retiré de vos lieux sauvegardés.'));
      if (P.suivre) P.suivre('lieu_sauvegarde', { action: 'retrait' });
    });
  }
  function versConnexion() {
    try { sessionStorage.setItem('portolea.retour', location.pathname); sessionStorage.setItem(CLE_ATTENTE, cle); } catch (x) { /* stockage refusé */ }
    location.href = '/' + P.LANGUE + '/compte/connexion/';
  }

  Array.prototype.forEach.call(boutons, function (b) {
    b.addEventListener('click', function (e) {
      e.preventDefault();
      if (occupe) return;
      if (!sb.session()) { versConnexion(); return; }
      occupe = true;
      (enregistre ? retirer() : enregistrer()).catch(function (x) {
        if (x.statut === 401 || x.message === 'anonyme') { sb.oublier(); versConnexion(); return; }
        dire(sb.erreur(x));
      }).then(function () { occupe = false; });
    });
  });

  if (!sb.session()) return;
  // État du bouton ; retour de la connexion : on termine l'enregistrement demandé.
  sb.api('/rest/v1/lieux_sauvegardes?select=liste_id&lieu_id=eq.' + encodeURIComponent(idLieu)).then(function (rows) {
    enregistre = rows.length > 0; afficher();
    var attente = null;
    try { attente = sessionStorage.getItem(CLE_ATTENTE); sessionStorage.removeItem(CLE_ATTENTE); } catch (x) { /* stockage refusé */ }
    if (attente === cle && !enregistre) enregistrer().catch(function (x) { dire(sb.erreur(x)); });
  }, function () { /* session expirée : le bouton reste « Enregistrer » */ });
})();
