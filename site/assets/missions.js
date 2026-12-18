/* Portolea — missions et emplois en mer (D120 lot 7). HTML : site/page_missions.py ; base : migration 034 (missions,
   missions_publiques, candidatures). Après site.js et equipiers.js, qui prête ses outils (P.bourse.outils). Trois vues :
   « missions » (la liste), « mission » (une mission, /{lg}/emplois-en-mer/mission/{id}-{titre}/, balisage JobPosting),
   « publier-mission » (le formulaire). jobPosting() est pur et se teste sous Node. */
(function () {
  'use strict';
  var UNITE_SCHEMA = { jour: 'DAY', semaine: 'WEEK', mois: 'MONTH' };
  var CONTRAT_SCHEMA = { mission: 'CONTRACTOR', saison: 'TEMPORARY', cdd: 'TEMPORARY', cdi: 'FULL_TIME' };

  // Le JobPosting d'une mission (Google pour l'emploi) : retiré dès que la mission n'est plus ouverte ou que la date limite passe.
  function jobPosting(m, url, jour) {
    if (m.statut !== 'ouverte' || m.valide_jusqu < jour) return null;
    var o = { '@context': 'https://schema.org', '@type': 'JobPosting', title: m.titre, description: m.texte || m.titre, url: url,
      datePosted: String(m.cree_le).slice(0, 10), validThrough: m.valide_jusqu + 'T23:59:59', employmentType: CONTRAT_SCHEMA[m.contrat] || 'OTHER',
      hiringOrganization: { '@type': 'Organization', name: m.employeur }, directApply: true,
      jobLocation: { '@type': 'Place', name: m.depart_nom, address: { '@type': 'PostalAddress', addressLocality: m.depart_nom, addressCountry: m.depart_pays },
        geo: { '@type': 'GeoCoordinates', latitude: m.depart_lat, longitude: m.depart_lon } } };
    if (m.employeur_site) o.hiringOrganization.sameAs = m.employeur_site;
    if (m.remuneration_min != null || m.remuneration_max != null) {
      var v = { '@type': 'QuantitativeValue' };
      if (m.remuneration_min != null) v.minValue = +m.remuneration_min;
      if (m.remuneration_max != null) v.maxValue = +m.remuneration_max;
      if (UNITE_SCHEMA[m.unite]) v.unitText = UNITE_SCHEMA[m.unite];
      o.baseSalary = { '@type': 'MonetaryAmount', currency: m.devise, value: v };
    }
    return o;
  }
  if (typeof module !== 'undefined' && module.exports) { module.exports = { jobPosting: jobPosting }; return; }

  var racine = document.querySelector('.q-missions');
  if (!racine || !window.portolea || !window.portolea.bourse) return;
  var P = window.portolea, T = P.T, esc = P.esc, sb = P.sb, O = P.bourse.outils;
  var dire = P.dire || function (t) { window.alert(t); };
  var LG = P.LANGUE, BASE = P.chemin('missions'), URL_SB = racine.getAttribute('data-supabase-url'), vue = racine.getAttribute('data-vue');
  var GENRES = { convoyage: T('Convoyage'), skipper: T('Skipper pour une croisière'), emploi: T('Emploi à bord') };
  var POSTES = { skipper: T('Skipper'), capitaine: T('Capitaine'), second: T('Second'), matelot: T('Matelot'), hotesse: T('Hôtesse ou steward'),
    cuisinier: T('Cuisinier'), mecanicien: T('Mécanicien'), moniteur: T('Moniteur'), convoyeur: T('Convoyeur') };
  var CONTRATS = { mission: T('Mission'), saison: T('Saison'), cdd: T('Contrat à durée déterminée'), cdi: T('Contrat à durée indéterminée') };
  var UNITES = { jour: T('par jour'), semaine: T('par semaine'), mois: T('par mois'), mission: T('pour la mission') };
  var DIPLOMES = { permis_cotier: T('Permis côtier'), permis_hauturier: T('Permis hauturier'), crr: T('CRR (radio)'), stcw: T('STCW'),
    yachtmaster: T('Yachtmaster'), premiers_secours: T('Premiers secours'), plongee: T('Niveau de plongée') };
  var REFUS = {
    annonce_refusee_numero: T('Pas de numéro, d’e-mail ni de lien dans le texte : les marins vous écrivent par Portolea.'),
    annonce_refusee_acompte: T('Pas de demande d’argent d’avance : Portolea l’interdit.'),
    annonce_refusee_age: T('Pas de critère d’âge : retirez-le.'), annonce_refusee_genre: T('Pas de critère de genre : retirez-le.'),
    lieu_inconnu: T('Choisissez le port dans la liste proposée.'), sans_entreprise: T('Vous n’êtes membre d’aucune entreprise.'),
    annonce_passee: T('Les dates sont passées.'), quota_missions: T('Vingt missions ouvertes au plus : fermez-en une.'),
    quota_annonces_jour: T('Trop de publications aujourd’hui : réessayez demain.'), annonce_fermee: T('Cette mission ne prend plus de candidatures.'),
    soi_meme: T('C’est votre mission.'), profil_non_verifie: T('Faites d’abord lire votre pièce d’identité dans Mon profil d’équipier.'),
    quota_candidatures: T('Vingt candidatures par jour au plus : réessayez demain.'), annonce_suspendue: T('Cette mission est suspendue par la modération.')
  };
  function sel(s) { return racine.querySelector(s); }
  function traduire(x) {
    var m = String((x && x.message) || ''), d = /diplome_manquant_(\w+)/.exec(m);
    if (d) return T('Il vous manque un diplôme demandé, lu sur votre appareil et valable : {diplome}.', { diplome: DIPLOMES[d[1]] || d[1] });
    if (/duplicate|unique/.test(m)) return T('Vous avez déjà postulé à cette mission.');
    for (var k in REFUS) if (m.indexOf(k) >= 0) return REFUS[k];
    if (x && (x.code === '23514' || /check constraint/.test(m))) return T('Une valeur sort des limites : vérifiez les dates (candidatures jusqu’au début, quatre mois au plus) et la rémunération.');
    return sb.erreur(x);
  }
  function lien(m) { return BASE + 'mission/' + m.id + '-' + O.slug(m.titre) + '/'; }
  function remuneration(m) {
    var a = m.remuneration_min, b = m.remuneration_max;
    if (a == null && b == null) return '';
    var t = a != null && b != null && +a !== +b ? T('{min} à {max}', { min: O.montant(+a, m.devise), max: O.montant(+b, m.devise) }) : O.montant(+(a != null ? a : b), m.devise);
    return t + ' ' + UNITES[m.unite];
  }
  function ou(m) { return m.arrivee_nom ? m.depart_nom + ' → ' + m.arrivee_nom : m.depart_nom; }
  function quand(m) { return m.date_fin ? T('Du {debut} au {fin}', { debut: P.date(m.date_debut), fin: P.date(m.date_fin) }) : T('À partir du {date}', { date: P.date(m.date_debut) }); }

  /* ---- la liste ---- */
  function vueMissions() {
    var ol = sel('[data-missions]'), toutes = [];
    function afficher() {
      var g = sel('[data-filtres]').elements.genre.value, liste = toutes.filter(function (m) { return !g || m.genre === g; });
      ol.innerHTML = '';
      liste.forEach(function (m) {
        var li = P.creer('li', 'q-annonce-ligne');
        li.innerHTML = '<p class="q-annonce-ligne__tete"><span class="n-badge">' + esc(GENRES[m.genre]) + '</span><span class="t-petit">' + esc(quand(m)) + '</span></p>'
          + '<h2 class="t-h3"><a href="' + esc(lien(m)) + '">' + esc(m.titre) + '</a></h2>'
          + '<p class="t-petit">' + esc([POSTES[m.poste], ou(m), remuneration(m)].filter(Boolean).join(' · ')) + '</p>'
          + '<p class="t-petit q-annonce-ligne__auteur">' + esc(m.employeur) + '</p>';
        ol.appendChild(li);
      });
      sel('[data-compte]').textContent = liste.length ? (liste.length > 1 ? T('{n} missions ouvertes', { n: liste.length }) : T('1 mission ouverte'))
        : T('Aucune mission ouverte pour l’instant.');
    }
    sel('[data-filtres]').addEventListener('change', afficher);
    if (!URL_SB) { afficher(); return; }
    sb.api('/rest/v1/missions_publiques?select=*&statut=eq.ouverte&valide_jusqu=gte.' + O.aujourdhui() + '&order=date_debut&limit=200', { anonyme: true })
      .then(function (r) { toutes = r || []; afficher(); }, afficher);
  }

  /* ---- une mission ---- */
  function vueMission() {
    var id = /\/mission\/(\d+)/.exec(location.pathname);
    if (!id || !URL_SB) { O.montrer('introuvable'); return; }
    sb.api('/rest/v1/missions_publiques?select=*&id=eq.' + id[1], { anonyme: true }).then(function (r) {
      var m = r && r[0];
      if (!m) { O.montrer('introuvable'); return; }
      document.title = m.titre + ' | Portolea';
      sel('[data-genre]').textContent = GENRES[m.genre] + ' · ' + POSTES[m.poste];
      sel('[data-titre]').textContent = m.titre;
      sel('[data-resume]').textContent = [ou(m), quand(m)].join(' · ');
      var ferme = m.statut !== 'ouverte' || m.valide_jusqu < O.aujourdhui();
      sel('[data-pourvue]').hidden = !ferme;
      sel('[data-pourvue]').textContent = m.statut === 'pourvue' ? T('Mission pourvue.') : T('Les candidatures sont closes.');
      var dl = sel('[data-fiche]');
      [[T('Rémunération'), remuneration(m) || T('À discuter')], [T('Contrat'), CONTRATS[m.contrat]],
        [T('Candidatures jusqu’au'), P.date(m.valide_jusqu)], [T('Diplômes demandés'), (m.diplomes || []).map(function (d) { return DIPLOMES[d]; }).join(', ') || T('Aucun')]]
        .forEach(function (x) { dl.insertAdjacentHTML('beforeend', '<dt>' + esc(x[0]) + '</dt><dd>' + esc(x[1]) + '</dd>'); });
      if (m.texte) { sel('[data-texte]').textContent = m.texte; sel('[data-bloc-texte]').hidden = false; }
      sel('[data-employeur]').textContent = T('Publiée par {qui}', { qui: m.employeur });
      sel('[data-postuler]').hidden = ferme;
      var ld = jobPosting(m, location.origin + lien(m), O.aujourdhui());
      if (ld) { var s = document.createElement('script'); s.type = 'application/ld+json'; s.textContent = JSON.stringify(ld).replace(/</g, '\\u003c'); document.head.appendChild(s); }
      O.montrer('mission');
      O.signaler('mission', String(m.id));
      postuler(m);
    }, function () { O.montrer('introuvable'); });
  }
  function postuler(m) {
    var dialog = sel('[data-dialogue-postuler]'), form = sel('[data-form-postuler]'), modale = P.modale(dialog);
    function etat(e) { dialog.querySelectorAll('[data-postuler-etat]').forEach(function (el) { el.hidden = el.getAttribute('data-postuler-etat') !== e; }); }
    sel('[data-postuler]').addEventListener('click', function (ev) {
      var declencheur = ev.currentTarget;
      if (!sb.session()) { etat('connexion'); modale.ouvrir(declencheur); return; }
      sb.rafraichir().then(function (s) {
        return sb.api('/rest/v1/rpc/membre_verifie', { method: 'POST', corps: { p_membre: sb.sujet(s.access_token) } });
      }).then(function (ok) { etat(ok ? 'formulaire' : 'verifier'); modale.ouvrir(declencheur); }, function () { etat('connexion'); modale.ouvrir(declencheur); });
    });
    dialog.querySelector('[data-fermer]').addEventListener('click', function () { modale.fermer(); });
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      var err = form.querySelector('.k-erreur'), texte = form.elements.message.value.trim();
      if (!texte) return;
      sb.rafraichir().then(function (s) {
        return sb.api('/rest/v1/candidatures', { method: 'POST', corps: { mission_id: m.id, membre_id: sb.sujet(s.access_token), message: texte } });
      }).then(function () { etat('envoye'); P.suivre('candidature_envoyee', { genre: m.genre }); },
        function (x) { err.textContent = traduire(x); err.hidden = false; });
    });
  }

  /* ---- publier ---- */
  function vuePublier() {
    var form = sel('[data-form-mission]'), I = null, uid = null, edition = null, params = new URLSearchParams(location.search);
    function erreur(t) { var el = form.querySelector('.k-erreur'); el.textContent = t || ''; el.hidden = !t; }
    function lieu(v) {
      v = String(v || '').trim().toLowerCase();
      if (!v) return null;
      return I.parLibelle[v] && I.parLibelle[v].k ? I.parLibelle[v] : I.lieux.filter(function (x) { return x.n.toLowerCase() === v; })[0] || { inconnu: true };
    }
    function lire() {
      var f = form.elements, d = lieu(f.depart.value), a = lieu(f.arrivee.value), nombre = function (x) { return x.value === '' ? null : +x.value; };
      if (!d || d.inconnu || (a && a.inconnu)) return { erreur: REFUS.lieu_inconnu };
      if (f.genre.value === 'convoyage' && !a) return { erreur: T('Un convoyage a un port d’arrivée.') };
      if (f.titre.value.trim().length < 5) return { erreur: T('Donnez un titre à la mission.') };
      if (!f.date_debut.value || !f.valide_jusqu.value) return { erreur: T('Indiquez le début et la date limite des candidatures.') };
      return { corps: { genre: f.genre.value, poste: f.poste.value, titre: f.titre.value.trim(), pour_entreprise: !!(f.pour_entreprise && f.pour_entreprise.checked),
        depart_cle: d.k, arrivee_cle: a ? a.k : null, date_debut: f.date_debut.value, date_fin: f.date_fin.value || null, valide_jusqu: f.valide_jusqu.value,
        remuneration_min: nombre(f.remuneration_min), remuneration_max: nombre(f.remuneration_max), devise: f.devise.value, unite: f.unite.value,
        contrat: f.contrat.value, diplomes: Object.keys(DIPLOMES).filter(function (k) { return f['diplome_' + k].checked; }),
        texte: f.texte.value.trim(), langue: LG } };
    }
    function remplir(m) {
      var f = form.elements;
      ['genre', 'poste', 'titre', 'date_debut', 'date_fin', 'valide_jusqu', 'remuneration_min', 'remuneration_max', 'devise', 'unite', 'contrat', 'texte']
        .forEach(function (k) { if (m[k] != null) f[k].value = m[k]; });
      if (I.parCle[m.depart_cle]) f.depart.value = I.parCle[m.depart_cle].libelle;
      if (m.arrivee_cle && I.parCle[m.arrivee_cle]) f.arrivee.value = I.parCle[m.arrivee_cle].libelle;
      (m.diplomes || []).forEach(function (k) { if (f['diplome_' + k]) f['diplome_' + k].checked = true; });
      if (f.pour_entreprise) f.pour_entreprise.checked = m.pour_entreprise;
      sel('[data-titre-page]').textContent = T('Modifier la mission');
      sel('[data-publier]').textContent = T('Enregistrer');
    }
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      var x = lire();
      if (x.erreur) { erreur(x.erreur); return; }
      erreur('');
      var bouton = sel('[data-publier]'); bouton.disabled = true;
      sb.rafraichir().then(function () {
        return edition ? sb.api('/rest/v1/missions?id=eq.' + edition.id, { method: 'PATCH', corps: x.corps, prefer: 'return=representation' })
          : sb.api('/rest/v1/missions', { method: 'POST', corps: Object.assign({ membre_id: uid }, x.corps), prefer: 'return=representation' });
      }).then(function (rows) {
        sel('[data-voir]').href = lien(rows[0]);
        O.montrer('publiee');
        window.scrollTo(0, 0);
        P.suivre('mission_publiee', { genre: x.corps.genre });
      }, function (er) { erreur(traduire(er)); }).then(function () { bouton.disabled = false; });
    });
    if (!URL_SB) { O.montrer('demo'); return; }
    if (!sb.session()) {
      try { sessionStorage.setItem('portolea.retour', location.pathname + location.search); } catch (e) { /* stockage refusé */ }
      O.montrer('connexion');
      fetch('/assets/avis.json').then(function (r) { return r.json(); }).then(function (ref) {   // boutons de connexion d'avis.js, comme la bourse
        sel('[data-fournisseurs-liste]').innerHTML = P.avisFormulaire ? P.avisFormulaire.fournisseurs(ref) : '';
      }, function () { sel('[data-fournisseurs-liste]').innerHTML = '<li class="t-petit">' + esc(T('Connexion indisponible hors ligne.')) + '</li>'; });
      return;
    }
    O.montrer('attente');
    sb.rafraichir().then(function (s) {
      uid = sb.sujet(s.access_token);
      return Promise.all([O.index(), sb.api('/rest/v1/entreprise_membres?select=entreprise_id&membre_id=eq.' + uid).catch(function () { return []; }),
        params.get('id') ? sb.api('/rest/v1/missions?select=*&id=eq.' + (+params.get('id'))) : Promise.resolve(null)]);
    }).then(function (r) {
      I = r[0];
      O.remplirListe(I.lieux);
      sel('[data-entreprise]').hidden = !(r[1] && r[1].length);
      if (r[2]) { if (r[2][0]) { edition = r[2][0]; remplir(edition); } else erreur(T('Cette mission n’est pas à vous, ou elle a été supprimée.')); }
      O.montrer('formulaire');
    }, function () { O.montrer('demo'); });
  }

  if (vue === 'missions') vueMissions();
  else if (vue === 'mission') vueMission();
  else if (vue === 'publier-mission') vuePublier();
  P.missions = { jobPosting: jobPosting, lien: lien, GENRES: GENRES, POSTES: POSTES, traduire: traduire };
})();
