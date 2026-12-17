/* Portolea — bourse aux équipiers dans l'espace membre (D120 lot 3). HTML : site/page_bourse_compte.py ; base : migration 030.
   « Mon profil d'équipier » : présentation, et papiers lus ICI (papiers.js : bande MRZ, texte d'un diplôme) puis oubliés ; la
   base ne reçoit que le type de document et le mois de fin de validité, elle pose la date de lecture. Le nom lu sur la pièce
   d'identité reste sur cet appareil (localStorage), pour reconnaître le titulaire d'un diplôme. « Messages » : conversations,
   fil, réponse, avis croisés en double aveugle. Après site.js, compte.js et papiers.js. */
(function () {
  'use strict';
  var T = (typeof window !== 'undefined' && window.portolea && window.portolea.T) || function (s, v) { return String(s).replace(/\{(\w+)\}/g, function (m, k) { return v && k in v ? v[k] : m; }); };

  /* ---- règles de lecture, sans page (testées sous Node) ---- */
  function normaliser(t) { return ' ' + String(t || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toUpperCase().replace(/[^A-Z0-9]+/g, ' ').trim() + ' '; }
  // Ce que le texte d'un diplôme doit contenir, par type (030 : papiers_lus_valides).
  var MOTS = {
    permis_cotier: [/ PERMIS /, / COTIER| COTIERE /],
    permis_hauturier: [/ HAUTURI/],
    crr: [/ CERTIFICAT RESTREINT| RADIOTELEPHONISTE| SHORT RANGE CERTIFICATE| SRC | CRR | ROC | RADIO OPERATOR/],
    stcw: [/ STCW/],
    yachtmaster: [/ YACHTMASTER/],
    premiers_secours: [/ PSC ?1 | PREMIERS SECOURS| FIRST AID| SST | PSE ?1 /],
    plongee: [/ PADI | SSI | CMAS | FFESSM | PLONGEUR| OPEN WATER| DIVER /]
  };
  /* diplome(type, texte lu, nom de la pièce d'identité) → {ok} ou {ok: false, manque: 'type' | 'nom'} : le document est du
     bon type et porte le nom de famille lu sur la pièce d'identité (chaque mot de trois lettres ou plus). */
  function diplome(type, texte, nom) {
    var t = normaliser(texte);
    if (!MOTS[type] || !MOTS[type].every(function (re) { return re.test(t); })) return { ok: false, manque: 'type' };
    var mots = normaliser(nom).trim().split(' ').filter(function (m) { return m.length >= 3; });
    if (!mots.length || !mots.every(function (m) { return t.indexOf(' ' + m + ' ') >= 0; })) return { ok: false, manque: 'nom' };
    return { ok: true };
  }
  /* identite(résultat de lireMrz, 'AAAA-MM-JJ') → {ok, fin: 'AAAA-MM', nom} ou {ok: false, raison: 'illisible' | 'doutes' | 'expiree'} :
     les trois clés de contrôle justes, et une date de fin pas encore passée. */
  function identite(lu, jour) {
    if (!lu || lu.erreur || !lu.personne) return { ok: false, raison: 'illisible' };
    if (lu.doutes && lu.doutes.length) return { ok: false, raison: 'doutes' };
    var fin = lu.personne.expiration || '';
    if (!/^\d{4}-\d{2}-\d{2}$/.test(fin) || fin < jour) return { ok: false, raison: 'expiree' };
    return { ok: true, fin: fin.slice(0, 7), nom: lu.personne.nom || '' };
  }
  var REGLES = { diplome: diplome, identite: identite, normaliser: normaliser };
  if (typeof module !== 'undefined' && module.exports) { module.exports = REGLES; return; }

  var P = window.portolea;
  if (!P || !document.querySelector('[data-panneau="equipier"]')) return;
  var esc = P.esc, sb = P.sb, dire = P.dire || function (x) { window.alert(x); };
  var CLE_NOM = 'portolea.bourse.identite';   // le nom lu sur la pièce, sur cet appareil seulement
  var NOMS_PAPIERS = { identite: T('Pièce d’identité'), permis_cotier: T('Permis côtier'), permis_hauturier: T('Permis hauturier'), crr: T('Certificat radio'),
    stcw: T('STCW'), yachtmaster: T('Yachtmaster'), premiers_secours: T('Premiers secours'), plongee: T('Plongée') };
  var REFUS = {
    profil_non_verifie: T('Pour écrire, faites d’abord lire votre pièce d’identité dans Mon profil d’équipier.'),
    annonce_refusee_numero: T('Pas de numéro, d’e-mail ni de lien dans le profil ou l’avis : les membres s’écrivent par Portolea.'),
    annonce_refusee_age: T('Votre avis pose un critère d’âge : retirez-le.'),
    annonce_refusee_genre: T('Votre avis pose un critère de genre : retirez-le.'),
    annonce_refusee_acompte: T('Votre avis parle d’acompte : retirez cette phrase, ou signalez la conversation.'),
    pas_de_voyage_commun: T('Un avis suit un voyage : vous vous êtes écrit au sujet de cette annonce, et chacun a répondu.'),
    voyage_pas_commence: T('L’avis s’ouvre le jour du départ.'),
    avis_trop_tard: T('L’avis se donne dans les 30 jours après la fin du voyage.'),
    quota_messages: T('Deux cents messages en un jour : reprenez demain.'),
    quota_conversations: T('Vingt nouvelles conversations en un jour : reprenez demain.'),
    duplicate: T('Vous avez déjà donné votre avis sur ce voyage.')
  };
  function traduire(e) { var m = String((e && e.message) || ''); for (var k in REFUS) if (m.indexOf(k) >= 0) return REFUS[k]; return sb.erreur(e); }
  function aujourdhui() { var d = new Date(); return new Date(d.getTime() - d.getTimezoneOffset() * 6e4).toISOString().slice(0, 10); }
  function sel(s) { return document.querySelector(s); }
  var moi = null, fiche = null;

  /* ================= Mon profil d'équipier ================= */
  var form = sel('[data-form-equipier]'), retour = sel('[data-lecture-retour]');
  function dit(texte, genre) { retour.hidden = !texte; retour.className = 'n-alerte b-retour' + (genre ? ' n-alerte--' + genre : ''); retour.textContent = texte || ''; }
  function afficherPapiers() {
    var ul = sel('[data-papiers-liste]'), p = (fiche && fiche.papiers) || {};
    ul.innerHTML = '';
    var cles = Object.keys(NOMS_PAPIERS).filter(function (k) { return p[k]; });
    if (!cles.length) { ul.innerHTML = '<li class="t-petit">' + esc(T('Aucun papier lu pour l’instant.')) + '</li>'; return; }
    cles.forEach(function (k) {
      var li = P.creer('li', 'b-papier');
      var expire = p[k].fin && p[k].fin < aujourdhui().slice(0, 7);
      li.innerHTML = '<strong>' + esc(NOMS_PAPIERS[k]) + '</strong> <span class="t-petit">' + esc(T('lu sur l’appareil le {date}', { date: P.date(p[k].lu_le) }))
        + (p[k].fin ? ' · ' + esc(expire ? T('expiré en {mois}', { mois: P.mois(p[k].fin) }) : T('valable jusqu’en {mois}', { mois: P.mois(p[k].fin) })) : '') + '</span>'
        + ' <button class="b-lien" type="button" data-papier-retirer="' + esc(k) + '">' + esc(T('Retirer')) + '</button>';
      ul.appendChild(li);
    });
  }
  function remplir() {
    var f = form.elements, x = fiche || {};
    f.visible.checked = !!x.visible; f.presentation.value = x.presentation || ''; f.experience.value = x.experience || 'aucune';
    f.milles.value = x.milles == null ? '' : x.milles; f.zones.value = x.zones || ''; f.disponible.value = x.disponible || '';
    Array.prototype.forEach.call(f, function (el) {
      if (/^langue_/.test(el.name)) el.checked = (x.langues || []).indexOf(el.name.slice(7)) >= 0;
      if (/^competence_/.test(el.name)) el.checked = (x.competences || []).indexOf(el.name.slice(11)) >= 0;
    });
    var lien = sel('[data-voir-profil]');
    lien.hidden = !x.visible; lien.href = P.chemin('equipiers') + 'membre/' + moi + '/';
    afficherPapiers();
    var nv = sel('[data-non-verifie]');
    if (nv) nv.hidden = verifie();
  }
  function verifie() { var i = fiche && fiche.papiers && fiche.papiers.identite; return !!(i && (!i.fin || i.fin >= aujourdhui().slice(0, 7))); }
  function enregistrer(champs) {
    var corps = Object.assign({ membre_id: moi }, champs);
    return sb.api('/rest/v1/equipiers?on_conflict=membre_id', { method: 'POST', corps: corps, prefer: 'resolution=merge-duplicates,return=representation' })
      .then(function (rows) { fiche = rows[0]; remplir(); return fiche; });
  }
  function charger() {
    return sb.api('/rest/v1/equipiers?select=*&membre_id=eq.' + moi).then(function (rows) { fiche = rows[0] || null; remplir(); });
  }
  form.addEventListener('submit', function (e) {
    e.preventDefault();
    var f = form.elements, err = form.querySelector('.k-erreur');
    var champs = { visible: f.visible.checked, presentation: f.presentation.value.trim(), experience: f.experience.value,
      milles: f.milles.value === '' ? null : Math.max(0, Math.round(+f.milles.value)), zones: f.zones.value.trim(), disponible: f.disponible.value.trim(),
      langues: [], competences: [] };
    Array.prototype.forEach.call(f, function (el) {
      if (/^langue_/.test(el.name) && el.checked) champs.langues.push(el.name.slice(7));
      if (/^competence_/.test(el.name) && el.checked) champs.competences.push(el.name.slice(11));
    });
    err.hidden = true;
    enregistrer(champs).then(function () { dire(T('Profil d’équipier enregistré.')); }, function (x) { err.textContent = traduire(x); err.hidden = false; });
  });
  function papiers(modif) {
    var p = Object.assign({}, (fiche && fiche.papiers) || {});
    modif(p);
    return enregistrer({ papiers: p });
  }
  function photo(input, lire) {
    input.addEventListener('change', function () {
      var f = input.files[0]; input.value = '';
      if (!f) return;
      if (!P.lecture) { dit(T('La lecture des photos n’est pas disponible sur cette page.'), 'danger'); return; }
      lire(f);
    });
  }
  photo(sel('[data-lire-identite]'), function (f) {
    P.lecture.mrz(f, dit).then(function (r) {
      var res = identite(r.meilleur && r.meilleur.lu, aujourdhui());
      if (!res.ok) {
        dit({ illisible: T('Bande introuvable sur la photo. Reprenez-la à plat, sans reflet, les lignes du bas bien nettes.'),
          doutes: T('Bande lue, mais une clé de contrôle ne tombe pas juste : reprenez la photo plus nette.'),
          expiree: T('Cette pièce est expirée : faites lire une pièce en cours de validité.') }[res.raison], 'attention');
        return;
      }
      try { localStorage.setItem(CLE_NOM, JSON.stringify({ nom: res.nom })); } catch (e) { /* stockage refusé */ }
      return papiers(function (p) { p.identite = { lu_le: aujourdhui(), fin: res.fin }; })
        .then(function () { dit(T('Pièce d’identité lue sur cet appareil. Votre profil est vérifié : la messagerie est ouverte.'), 'succes'); });
    }).catch(function (x) { dit(x && x.message === 'format' ? P.lecture.illisible(f) : traduire(x), 'danger'); });
  });
  photo(sel('[data-lire-diplome]'), function (f) {
    var type = sel('#b-diplome').value, nom = '';
    try { nom = (JSON.parse(localStorage.getItem(CLE_NOM)) || {}).nom || ''; } catch (e) { /* rien */ }
    if (!nom) { dit(T('Faites d’abord lire votre pièce d’identité sur cet appareil : le nom du diplôme est comparé au sien.'), 'attention'); return; }
    P.lecture.texte(f, dit).then(function (texte) {
      var r = diplome(type, texte, nom);
      if (!r.ok) {
        dit(r.manque === 'type' ? T('Ce document ne ressemble pas à « {type} ». Reprenez la photo bien à plat, tout le document visible.', { type: NOMS_PAPIERS[type] })
          : T('Le nom de votre pièce d’identité n’apparaît pas sur ce document.'), 'attention');
        return;
      }
      return papiers(function (p) { p[type] = { lu_le: aujourdhui() }; })
        .then(function () { dit(T('{type} : lu sur cet appareil et ajouté à votre profil.', { type: NOMS_PAPIERS[type] }), 'succes'); });
    }).catch(function (x) { dit(x && x.message === 'format' ? P.lecture.illisible(f) : traduire(x), 'danger'); });
  });
  sel('[data-papiers-liste]').addEventListener('click', function (e) {
    var b = e.target.closest('[data-papier-retirer]');
    if (!b || !window.confirm(T('Retirer ce papier de votre profil ?'))) return;
    var k = b.getAttribute('data-papier-retirer');
    papiers(function (p) { delete p[k]; }).catch(function (x) { dire(traduire(x)); });
  });

  /* ================= Messages ================= */
  var liste = sel('[data-conversations]'), fil = sel('[data-fil]'), ouverte = null, annonces = {};
  function chargerConversations() {
    return sb.api('/rest/v1/mes_conversations?select=*&order=dernier_le.desc&limit=100').then(function (rows) {
      sel('[data-vide-messages]').hidden = rows.length > 0;
      liste.innerHTML = '';
      var nonLus = 0;
      rows.forEach(function (c) {
        nonLus += +c.non_lus;
        var li = P.creer('li', 'b-conversation' + (+c.non_lus ? ' b-conversation--non-lue' : ''));
        li.innerHTML = '<button type="button" data-conversation="' + c.id + '"><strong>' + esc(c.autre || T('Membre supprimé')) + '</strong>'
          + (c.autre_verifie ? ' <span class="n-badge n-badge--succes">' + esc(T('vérifié')) + '</span>' : '')
          + (+c.non_lus ? ' <span class="n-badge">' + esc(String(c.non_lus)) + '</span>' : '')
          + '<span class="t-petit">' + esc(String(c.dernier || '').slice(0, 90)) + '</span></button>';
        li.querySelector('button').addEventListener('click', function () { ouvrir(c); });
        liste.appendChild(li);
      });
      var lien = document.querySelector('[data-onglet="messages"] span');
      if (lien) lien.textContent = nonLus ? T('Messages ({n})', { n: nonLus }) : T('Messages');
      return rows;
    });
  }
  function ouvrir(c) {
    ouverte = c;
    fil.hidden = false; liste.hidden = true;
    sel('[data-fil-titre]').textContent = c.autre || T('Membre supprimé');
    var ol = sel('[data-messages]');
    ol.innerHTML = '';
    sb.api('/rest/v1/messages?select=id,auteur_id,texte,cree_le&conversation_id=eq.' + c.id + '&order=cree_le&limit=500').then(function (rows) {
      rows.forEach(function (m) {
        var li = P.creer('li', 'b-message' + (m.auteur_id === moi ? ' b-message--moi' : ''));
        li.innerHTML = '<p>' + esc(m.texte) + '</p><span class="t-petit">' + esc(P.date(m.cree_le, { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })) + '</span>';
        ol.appendChild(li);
      });
      ol.scrollTop = ol.scrollHeight;
      if (+c.non_lus) {
        sb.api('/rest/v1/messages?conversation_id=eq.' + c.id + '&auteur_id=neq.' + moi + '&lu_le=is.null', { method: 'PATCH', corps: { lu_le: new Date().toISOString() } })
          .then(chargerConversations, function () {});
      }
    }, function (x) { dire(traduire(x)); });
    avisPossible(c).then(function (ok) { sel('[data-donner-avis]').hidden = !ok; });
  }
  // Un avis s'ouvre le jour du départ et jusqu'à 30 jours après la fin, si je n'en ai pas déjà donné un.
  function avisPossible(c) {
    if (!c.annonce_id || !c.autre_id) return Promise.resolve(false);
    var a = annonces[c.annonce_id] || (annonces[c.annonce_id] = sb.api('/rest/v1/' + (/(^|\.)portolea\.com$/.test(location.hostname) && !/^dev\./.test(location.hostname) ? 'annonces_publiques' : 'annonces_essais') + '?select=id,date_debut,date_fin&id=eq.' + c.annonce_id)
      .then(function (r) { return r[0] || null; }, function () { return null; }));
    return a.then(function (x) {
      if (!x) return false;
      var j = aujourdhui(), limite = new Date(Date.parse(x.date_fin) + 30 * 864e5).toISOString().slice(0, 10);
      if (j < x.date_debut || j > limite) return false;
      return sb.api('/rest/v1/avis_equipage?select=id&annonce_id=eq.' + c.annonce_id + '&cible_id=eq.' + c.autre_id)
        .then(function (r) { return !r.length; }, function () { return false; });
    });
  }
  sel('[data-fil-fermer]').addEventListener('click', function () { fil.hidden = true; liste.hidden = false; ouverte = null; });
  sel('[data-form-message]').addEventListener('submit', function (e) {
    e.preventDefault();
    var t = e.target.elements.texte, texte = t.value.trim();
    if (!texte || !ouverte) return;
    sb.api('/rest/v1/messages', { method: 'POST', corps: { conversation_id: ouverte.id, auteur_id: moi, texte: texte } })
      .then(function () { t.value = ''; ouvrir(ouverte); chargerConversations(); }, function (x) { dire(traduire(x)); });
  });
  sel('[data-signaler-message]').addEventListener('click', function () {
    if (!ouverte) return;
    var precision = window.prompt(T('Ce qui ne va pas dans cette conversation (un modérateur la lira) :'));
    if (precision === null) return;
    sb.api('/rest/v1/signalements', { method: 'POST', corps: { objet: 'message', objet_id: String(ouverte.id), motif: 'autre', texte: precision.trim() || null } })
      .then(function () { dire(T('Merci : un modérateur lit votre signalement.')); }, function (x) { dire(traduire(x)); });
  });
  var dialogue = sel('[data-dialogue-avis]'), fenetre = dialogue && P.modale ? P.modale(dialogue) : null, formAvis = sel('[data-form-avis-equipage]');
  sel('[data-donner-avis]').addEventListener('click', function (e) {
    if (!ouverte || !fenetre) return;
    sel('[data-avis-qui]').textContent = ouverte.autre || '';
    formAvis.reset(); formAvis.querySelector('.k-erreur').hidden = true;
    fenetre.ouvrir(e.currentTarget);
  });
  formAvis.addEventListener('submit', function (e) {
    e.preventDefault();
    var f = formAvis.elements, criteres = {};
    ['fiabilite', 'ambiance', 'competence', 'securite', 'partage'].forEach(function (k) { if (f[k].value) criteres[k] = +f[k].value; });
    sb.api('/rest/v1/avis_equipage', { method: 'POST', corps: { annonce_id: ouverte.annonce_id, auteur_id: moi, cible_id: ouverte.autre_id, note: +f.note.value,
      criteres: criteres, texte: f.texte.value.trim(), milles: f.milles.value === '' ? null : Math.round(+f.milles.value) } }).then(function () {
      fenetre.fermer(); sel('[data-donner-avis]').hidden = true;
      dire(T('Merci : votre avis paraîtra quand {qui} aura donné le sien, ou dans 14 jours.', { qui: ouverte.autre || '' }));
    }, function (x) { var err = formAvis.querySelector('.k-erreur'); err.textContent = traduire(x); err.hidden = false; });
  });

  /* ================= Mes alertes de trajet (031), dans l'onglet Mes annonces ================= */
  function chargerAlertes() {
    var bloc = sel('[data-alertes]'), ul = sel('[data-alertes-liste]');
    if (!bloc) return Promise.resolve();
    return sb.api('/rest/v1/alertes_trajets?select=*&order=cree_le.desc').then(function (rows) {
      bloc.hidden = !rows.length;
      ul.innerHTML = '';
      rows.forEach(function (a) {
        var li = P.creer('li'), quand = a.du || a.au ? ' · ' + [a.du ? P.date(a.du) : '…', a.au ? P.date(a.au) : '…'].join(' → ') : '';
        li.innerHTML = '<div class="k-itin__tete"><strong>' + esc(a.depart_nom + (a.arrivee_nom ? ' → ' + a.arrivee_nom : '')) + '</strong><span class="t-petit">'
          + esc(T('à {n} M près', { n: a.rayon_nm }) + quand + (a.sens === 'equipiers' ? ' · ' + T('bateaux') : a.sens === 'embarquement' ? ' · ' + T('équipiers') : '')) + '</span></div>';
        var b = P.creer('button', 'n-btn n-btn--discret', T('Supprimer'));
        b.type = 'button';
        b.addEventListener('click', function () {
          sb.api('/rest/v1/alertes_trajets?id=eq.' + a.id, { method: 'DELETE' }).then(chargerAlertes, function (x) { dire(traduire(x)); });
        });
        var actions = P.creer('div', 'k-actions'); actions.appendChild(b); li.appendChild(actions);
        ul.appendChild(li);
      });
    }, function () { bloc.hidden = true; });
  }

  /* ================= Mes missions et mes candidatures (034), dans l'onglet Mes annonces ================= */
  var STATUTS_CANDIDATURE = { envoyee: T('Envoyée'), retenue: T('Retenue'), refusee: T('Non retenue') };
  function lienMission(m) { return P.chemin('missions') + 'mission/' + m.id + '/'; }
  function bouton(texte, classe, action) {
    var b = P.creer('button', 'n-btn ' + classe, texte); b.type = 'button'; b.addEventListener('click', action); return b;
  }
  function chargerMissions() {
    var bloc = sel('[data-mes-missions]'), ul = sel('[data-missions-liste]'), bloc2 = sel('[data-mes-candidatures]'), ul2 = sel('[data-candidatures-liste]');
    if (!bloc) return Promise.resolve();
    var uid = sb.sujet(sb.session().access_token);
    return Promise.all([sb.api('/rest/v1/missions?select=id,titre,statut,valide_jusqu&membre_id=eq.' + uid + '&order=cree_le.desc'),
      sb.api('/rest/v1/candidatures_recues?select=*&order=cree_le.desc'),
      sb.api('/rest/v1/candidatures?select=id,mission_id,statut,cree_le&membre_id=eq.' + uid + '&order=cree_le.desc'),
      sb.api('/rest/v1/missions_publiques?select=id,titre,employeur')]).then(function (r) {
      var missions = r[0], recues = r[1], miennes = r[2], publiques = {};
      r[3].forEach(function (m) { publiques[m.id] = m; });
      bloc.hidden = !missions.length; ul.innerHTML = '';
      missions.forEach(function (m) {
        var li = P.creer('li'), cands = recues.filter(function (c) { return c.mission_id === m.id; });
        li.innerHTML = '<div class="k-itin__tete"><strong><a href="' + esc(lienMission(m)) + '">' + esc(m.titre) + '</a></strong><span class="t-petit">'
          + esc((cands.length > 1 ? T('{n} candidatures', { n: cands.length }) : cands.length ? T('1 candidature') : T('Aucune candidature')) + ' · '
          + (m.statut === 'ouverte' ? T('jusqu’au {date}', { date: P.date(m.valide_jusqu) }) : m.statut === 'pourvue' ? T('pourvue') : T('fermée'))) + '</span></div>';
        var actions = P.creer('div', 'k-actions');
        actions.appendChild(Object.assign(P.creer('a', 'n-btn n-btn--discret', T('Modifier')), { href: P.chemin('missions') + 'publier/?id=' + m.id }));
        if (m.statut === 'ouverte') actions.appendChild(bouton(T('Mission pourvue'), 'n-btn--discret', function () {
          sb.api('/rest/v1/missions?id=eq.' + m.id, { method: 'PATCH', corps: { statut: 'pourvue' } }).then(chargerMissions, function (x) { dire(traduire(x)); });
        }));
        li.appendChild(actions);
        var ol = P.creer('ol', 'q-candidatures');
        cands.forEach(function (c) {
          var lc = P.creer('li', 'q-candidature');
          lc.innerHTML = '<p><strong>' + esc(c.pseudo) + '</strong> <span class="t-petit">' + esc(STATUTS_CANDIDATURE[c.statut] + ' · '
            + (c.papiers || []).map(function (k) { return NOMS_PAPIERS[k] || k; }).join(', ')) + '</span></p><p class="q-texte">' + esc(c.message) + '</p>'
            + '<p class="t-petit"><a href="' + P.chemin('equipiers') + 'membre/' + esc(c.membre_id) + '/">' + esc(T('Voir son profil d’équipier')) + '</a></p>';
          var a2 = P.creer('div', 'k-actions');
          var decider = function (statut) { return function () { sb.api('/rest/v1/candidatures?id=eq.' + c.id, { method: 'PATCH', corps: { statut: statut } }).then(chargerMissions, function (x) { dire(traduire(x)); }); }; };
          if (c.statut !== 'retenue') a2.appendChild(bouton(T('Retenir'), 'n-btn--secondaire', decider('retenue')));
          if (c.statut === 'envoyee') a2.appendChild(bouton(T('Ne pas retenir'), 'n-btn--discret', decider('refusee')));
          a2.appendChild(bouton(T('Écrire'), 'n-btn--discret', function () {
            var texte = window.prompt(T('Votre message à {pseudo} :', { pseudo: c.pseudo }));
            if (!texte || !texte.trim()) return;
            sb.api('/rest/v1/rpc/ecrire_a', { method: 'POST', corps: { p_annonce: null, p_membre: c.membre_id, p_texte: texte.trim() } })
              .then(function (cid) { location.hash = 'messages-' + cid; }, function (x) { dire(traduire(x)); });
          }));
          lc.appendChild(a2); ol.appendChild(lc);
        });
        if (cands.length) li.appendChild(ol);
        ul.appendChild(li);
      });
      bloc2.hidden = !miennes.length; ul2.innerHTML = '';
      miennes.forEach(function (c) {
        var m = publiques[c.mission_id], li = P.creer('li');
        li.innerHTML = '<div class="k-itin__tete"><strong>' + (m ? '<a href="' + esc(lienMission(m)) + '">' + esc(m.titre) + '</a>' : esc(T('Mission fermée'))) + '</strong>'
          + '<span class="t-petit">' + esc((m ? m.employeur + ' · ' : '') + STATUTS_CANDIDATURE[c.statut] + ' · ' + P.date(c.cree_le)) + '</span></div>';
        if (c.statut === 'envoyee') {
          var actions = P.creer('div', 'k-actions');
          actions.appendChild(bouton(T('Retirer ma candidature'), 'n-btn--discret', function () {
            sb.api('/rest/v1/candidatures?id=eq.' + c.id, { method: 'DELETE' }).then(chargerMissions, function (x) { dire(traduire(x)); });
          }));
          li.appendChild(actions);
        }
        ul2.appendChild(li);
      });
    }, function () { bloc.hidden = true; bloc2.hidden = true; });
  }

  /* ---- démarrage : quand compte.js a ouvert l'espace (session valide) ---- */
  function demarrer() {
    var s = sb.session();
    if (!s) return;
    sb.rafraichir().then(function (s2) {
      moi = sb.sujet(s2.access_token);
      return Promise.all([charger(), chargerConversations(), chargerAlertes(), chargerMissions()]);
    }).then(function () {
      var m = /^#messages-(\d+)$/.exec(location.hash);
      if (m) { location.hash = '#messages'; sb.api('/rest/v1/mes_conversations?select=*&id=eq.' + m[1]).then(function (r) { if (r[0]) ouvrir(r[0]); }); }
    }).catch(function () { /* table absente avant la migration 030 : les onglets restent vides */ });
  }
  window.addEventListener('hashchange', function () { if (moi && location.hash === '#messages') chargerConversations(); });
  demarrer();
})();
