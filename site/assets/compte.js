/* Portolea — compte membre (D038) : connexion par un tiers, finalisation de l'inscription, espace membre.
   Parle à Supabase par son API REST (auth/v1, rest/v1) sans bibliothèque. Sans configuration : démo. */
(function () {
  'use strict';
  var P = window.portolea, T = P.T, sb = P.sb;
  var racine = document.querySelector('.k-compte');
  if (!racine) return;
  var cfg = {
    url: racine.getAttribute('data-supabase-url'), cle: racine.getAttribute('data-supabase-cle'),
    fournisseurs: (racine.getAttribute('data-fournisseurs') || '').split(',').filter(Boolean),
    cgu: racine.getAttribute('data-cgu-version'), etat: racine.getAttribute('data-compte')
  };
  var LANGUE = document.documentElement.lang || 'fr';
  var URL_ESPACE = '/' + LANGUE + '/compte/', URL_CONNEXION = URL_ESPACE + 'connexion/';
  var dire = (window.portolea && window.portolea.dire) || function (t) { window.alert(t); };
  var utilisateur = null, profil = null;

  function lireFragment() {
    // Retour du fournisseur : jetons dans le fragment, jamais envoyés à un serveur ; le jeton du fournisseur est ignoré.
    if (!location.hash || location.hash.length < 2) return null;
    // Après « Lier un compte », Supabase ajoute ses paramètres derrière l'ancre : « #connexions#access_token=… ».
    var morceaux = location.hash.slice(1).split('#'), jetons = morceaux.pop(), ancre = morceaux.length ? '#' + morceaux[0] : '';
    var p = new URLSearchParams(jetons);
    if (!p.get('error') && !p.get('access_token')) return null;
    if (p.get('error')) {
      history.replaceState(null, '', location.pathname + ancre);
      var texte = p.get('error_description') || p.get('error');
      try { texte = decodeURIComponent(texte); } catch (e) { /* déjà décodé */ }  // Supabase encode deux fois
      return { erreur: texte };
    }
    sb.garder({ access_token: p.get('access_token'), refresh_token: p.get('refresh_token'),
      expires_at: Math.floor(Date.now() / 1000) + (parseInt(p.get('expires_in'), 10) || 3600) });
    history.replaceState(null, '', location.pathname + ancre);
    window.portolea.enteteMembre();  // site.js est passé avant que la session soit gardée : l'en-tête affichait encore « Se connecter »
    window.portolea.suivre('login', {});  // D078 : retour du fournisseur (connexion_debut porte le fournisseur)
    return { ok: true };
  }

  function lier(fournisseur) {
    var p = new URLSearchParams({ provider: fournisseur, redirect_to: location.origin + URL_ESPACE + '#connexions',
      scopes: sb.SCOPES[fournisseur] || '', skip_http_redirect: 'true' });
    return sb.api('/auth/v1/user/identities/authorize?' + p.toString()).then(function (j) { location.href = j.url; });
  }

  function deconnecter(partout) {
    var fin = function () { sb.oublier(); location.href = URL_CONNEXION; };
    sb.api('/auth/v1/logout?scope=' + (partout ? 'global' : 'local'), { method: 'POST' }).then(fin, fin);
  }

  /* ---- affichage ---- */
  function montrer(etat) {
    racine.querySelectorAll('[data-etat]').forEach(function (el) { el.hidden = el.getAttribute('data-etat') !== etat; });
  }
  function erreur(texte, zone) {
    var el = (zone || racine).querySelector('.k-erreur');
    if (!el) { dire(texte); return; }
    el.textContent = texte;
    el.hidden = !texte;
  }
  function texte(sel, valeur) { racine.querySelectorAll(sel).forEach(function (el) { el.textContent = valeur; }); }
  function identitePrincipale() {
    var ids = (utilisateur && utilisateur.identities) || [];
    return ids[0] || { provider: 'email', identity_data: {} };
  }
  function nomRecu() {
    var d = identitePrincipale().identity_data || {};
    var nom = d.name || d.full_name || d.preferred_username || d.user_name || (utilisateur.email || '').split('@')[0] || '';
    return nom.replace(/[^\p{L}\p{N} _.-]/gu, '').trim().slice(0, 30);
  }
  function avatarRecu() { var d = identitePrincipale().identity_data || {}; return d.avatar_url || d.picture || null; }
  function pseudoValide(p) { return /^[\p{L}\p{N} _.-]{3,30}$/u.test(p); }

  /* ---- pages connexion / inscription ---- */
  function pageAcces() {
    if (!cfg.url) racine.querySelectorAll('.k-demo').forEach(function (el) { el.hidden = false; });
    if (location.hash === '#supprime') { erreur(T('Votre compte a été supprimé. À bientôt sur l’eau.')); history.replaceState(null, '', location.pathname); }
    else if (sb.session() && cfg.url) { location.replace(URL_ESPACE); return; }
    racine.addEventListener('click', function (e) {
      var b = e.target.closest('[data-fournisseur]');
      if (!b) return;
      var f = b.getAttribute('data-fournisseur');
      if (!cfg.url) { dire(T('La connexion n’est pas encore activée sur ce site de test.')); return; }
      if (b.hasAttribute('data-bientot')) { dire(T('{nom} arrive bientôt. Utilisez un autre compte en attendant.', { nom: sb.NOMS[f] })); return; }
      sb.connecter(f);
    });
  }

  /* ---- espace membre ---- */
  function charger() {
    return sb.rafraichir()
      .then(function () { return sb.api('/auth/v1/user'); })
      .then(function (u) {
        utilisateur = u;
        return sb.api('/rest/v1/profils?select=*&id=eq.' + u.id);
      })
      .then(function (rows) {
        profil = rows && rows[0] ? rows[0] : null;
        if (!profil || profil.cgu_version !== cfg.cgu) finaliser();
        else membre();
      });
  }

  function finaliser() {
    var zone = racine.querySelector('[data-etat="finaliser"]');
    var form = zone.querySelector('[data-form-finaliser]');
    zone.querySelector('[data-identite]').textContent = (sb.NOMS[identitePrincipale().provider] || identitePrincipale().provider) + ' (' + (utilisateur.email || T('sans e-mail')) + ')';
    if (profil) { // nouvelle version des CGU : pseudo et langue déjà connus
      form.pseudo.value = profil.pseudo; form.pseudo.readOnly = true;
      zone.querySelector('.t-lead').textContent = T('Nos conditions d’utilisation ont changé. Merci de les accepter pour continuer.');
    } else if (!form.pseudo.value) form.pseudo.value = nomRecu();
    montrer('finaliser');
    form.pseudo.focus();
  }

  function enregistrerInscription(form) {
    var pseudo = form.pseudo.value.trim();
    if (!pseudoValide(pseudo)) return erreur(T('Le pseudo fait 3 à 30 caractères : lettres, chiffres, espaces, points, tirets.'), form);
    if (!form.cgu.checked) return erreur(T('Il faut accepter les conditions et confirmer votre âge pour créer le compte.'), form);
    erreur('', form);
    // Inscription allégée (fondateur, 12/12/2026) : la langue est celle du site, l'alerte e-mail se règle dans « Mon profil »,
    // l'entreprise se crée au premier envoi d'un itinéraire ou dans « Mon entreprise ».
    var donnees = { pseudo: pseudo, langue: profil ? profil.langue : LANGUE, alertes_email: profil ? profil.alertes_email : false, cgu_version: cfg.cgu };
    var requete = profil
      ? sb.api('/rest/v1/profils?id=eq.' + utilisateur.id, { method: 'PATCH', corps: donnees, prefer: 'return=representation' })
      : sb.api('/rest/v1/profils', { method: 'POST', corps: Object.assign({ id: utilisateur.id }, donnees), prefer: 'return=representation' });
    requete.then(function (rows) {
      profil = rows[0];
      var consentements = [{ document: 'cgu', version: cfg.cgu }, { document: 'confidentialite', version: cfg.cgu }, { document: 'age', version: '15' }];
      return sb.api('/rest/v1/consentements', { method: 'POST', corps: consentements.map(function (c) { c.membre_id = utilisateur.id; return c; }) });
    }).then(function () {
        history.replaceState(null, '', location.pathname);
        window.portolea.suivre('sign_up', { pro: 'non' });
        dire(T('Bienvenue à bord, {pseudo} !', { pseudo: profil.pseudo }));
        membre();
      })
      .catch(function (e) { erreur(e.code === '23505' ? T('Ce pseudo est déjà pris, choisissez-en un autre.') : e.message, form); });
  }

  function annulerInscription() {
    // Le fournisseur a créé la connexion avant le consentement : on l'efface, rien n'est gardé.
    sb.api('/rest/v1/rpc/supprimer_mon_compte', { method: 'POST', corps: {} }).then(function () { sb.oublier(); location.href = URL_CONNEXION; },
      function (e) { erreur(e.message); });
  }

  function membre() {
    // Venu d'une fiche (avis.js) : une fois l'inscription complète, on y retourne (chemin du site seulement).
    var retour = sessionStorage.getItem('portolea.retour');
    if (retour && /^\/[^/\\]/.test(retour)) { sessionStorage.removeItem('portolea.retour'); location.replace(retour); return; }
    montrer('membre');
    texte('[data-pseudo]', profil.pseudo);
    texte('[data-role]', { membre: T('membre'), confiance: T('contributeur de confiance'), moderateur: T('modérateur'), editeur: T('éditeur'), admin: T('administrateur') }[profil.role] || profil.role);
    texte('[data-depuis]', P.date(profil.cree_le));
    remplirProfil();
    remplirConnexions();
    remplirDonnees();
    chargerListes();
    chargerContributions();
    chargerEntreprise().then(function () { chargerItineraires(); });
    chargerBateaux();
    chargerAnnonces();
    if (localStorage.getItem(CLE_INVITATION) && !location.hash) history.replaceState(null, '', location.pathname + '#entreprise');
    onglet();
  }

  // Mes avis et mes suggestions (D042) : statut de relecture, motif d'un refus, lien vers la fiche créée.
  function chargerContributions() {
    var STATUTS = { en_relecture: T('En relecture'), publie: T('Publié'), refuse: T('Refusé'), retire: T('Retiré') };
    var ligne = function (titre, statut, motif, detail) {
      var li = document.createElement('li');
      var t = document.createElement('strong'); t.textContent = titre;
      var s = document.createElement('span'); s.className = 'n-badge' + (statut === 'refuse' ? ' n-badge--danger' : statut === 'publie' ? ' n-badge--succes' : '');
      s.textContent = STATUTS[statut] || statut;
      li.appendChild(t); li.appendChild(document.createTextNode(' ')); li.appendChild(s);
      if (detail) { var d = document.createElement('span'); d.className = 't-petit'; d.textContent = ' ' + detail; li.appendChild(d); }
      if (motif) { var m = document.createElement('p'); m.className = 't-petit'; m.textContent = T('Motif : {motif}', { motif: motif }); li.appendChild(m); }
      return li;
    };
    var remplirListe = function (zone, lignes) {
      if (!zone || !lignes.length) return;
      var ul = document.createElement('ul'); ul.className = 'k-identites';
      lignes.forEach(function (l) { ul.appendChild(l); });
      zone.replaceChildren(ul);
    };
    sb.api('/rest/v1/avis?select=id,ext_key,lieux(nom),note,visite,statut,motif_refus&membre_id=eq.' + utilisateur.id + '&order=cree_le.desc&limit=50').then(function (rows) {
      texte('[data-compteur="avis"]', String(rows.length));
      remplirListe(racine.querySelector('[data-liste="avis"]'), rows.map(function (a) {
        return ligne(a.lieux ? a.lieux.nom : a.ext_key.split('/').pop(), a.statut, a.motif_refus, T('{note}/5 · séjour {mois}', { note: a.note, mois: a.visite ? P.mois(a.visite) : '' }));
      }));
    }, function () {});
    sb.api('/rest/v1/suggestions?select=id,genre,nom,ext_key,lieux(nom),statut,motif_refus,place_ext_key,cree_le&membre_id=eq.' + utilisateur.id + '&order=cree_le.desc&limit=50').then(function (rows) {
      var GENRES = { ajout: T('Lieu proposé'), modification: T('Modification'), erreur: T('Erreur signalée') };
      remplirListe(racine.querySelector('[data-liste="suggestions"]'), rows.map(function (s) {
        return ligne(T('{genre} : {nom}', { genre: GENRES[s.genre] || s.genre, nom: s.nom || (s.lieux ? s.lieux.nom : (s.ext_key || '').split('/').pop()) }), s.statut === 'publie' ? 'publie' : s.statut, s.motif_refus,
          s.statut === 'publie' ? (s.genre === 'ajout' ? T('fiche créée') : T('fiche corrigée')) : P.date(s.cree_le));
      }));
    }, function () {});
    sb.api('/rest/v1/photos?select=id&membre_id=eq.' + utilisateur.id + '&limit=200').then(function (rows) { texte('[data-compteur="photos"]', String(rows.length)); }, function () {});
  }

  function onglet() {
    var id = location.hash.replace('#', '') || 'apercu';
    if (!racine.querySelector('[data-panneau="' + id + '"]')) id = 'apercu';
    racine.querySelectorAll('[data-panneau]').forEach(function (p) { p.hidden = p.getAttribute('data-panneau') !== id; });
    racine.querySelectorAll('[data-onglet]').forEach(function (a) {
      if (a.getAttribute('data-onglet') === id) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current');
    });
  }

  function remplirProfil() {
    var f = racine.querySelector('[data-form-profil]'), u = profil.unites || {};   // le bateau se règle dans Mes bateaux (D120)
    f.pseudo.value = profil.pseudo; f.langue.value = profil.langue;
    f.unite_longueur.value = u.longueur || 'm';
    f.avatar.checked = !!profil.avatar_url; f.avatar.disabled = !avatarRecu();
    f.alertes.checked = !!profil.alertes_email;
    f.voyages.checked = profil.courriels_voyage !== false;
    f.messages_courriel.checked = profil.courriels_messages !== false;   // D120 lot 3 (030)
  }

  function enregistrerProfil(f) {
    var pseudo = f.pseudo.value.trim();
    if (!pseudoValide(pseudo)) return erreur(T('Le pseudo fait 3 à 30 caractères : lettres, chiffres, espaces, points, tirets.'), f);
    var corps = { pseudo: pseudo, langue: f.langue.value, unites: { longueur: f.unite_longueur.value, vitesse: 'nd' },
      avatar_url: f.avatar.checked ? avatarRecu() : null, alertes_email: f.alertes.checked, courriels_voyage: f.voyages.checked };
    if ('courriels_messages' in profil) corps.courriels_messages = f.messages_courriel.checked;   // colonne de 030
    var alertesChange = corps.alertes_email !== !!profil.alertes_email;
    sb.api('/rest/v1/profils?id=eq.' + utilisateur.id, { method: 'PATCH', corps: corps, prefer: 'return=representation' })
      .then(function (rows) {
        profil = rows[0];
        if (alertesChange) return sb.api('/rest/v1/consentements', { method: 'POST', corps: { membre_id: utilisateur.id, document: 'alertes_email', version: cfg.cgu, accepte: corps.alertes_email } });
      })
      .then(function () { erreur('', f); texte('[data-pseudo]', profil.pseudo); dire(T('Profil enregistré.')); })
      .catch(function (e) { erreur(e.code === '23505' ? T('Ce pseudo est déjà pris.') : e.message, f); });
  }

  function remplirConnexions() {
    var liste = racine.querySelector('[data-identites]'), lierZone = racine.querySelector('[data-lier]');
    var lies = (utilisateur.identities || []).map(function (i) { return i.provider; });
    liste.innerHTML = '';
    (utilisateur.identities || []).forEach(function (i) {
      var li = document.createElement('li');
      var nom = document.createElement('strong'); nom.textContent = sb.NOMS[i.provider] || i.provider;
      var detail = document.createElement('span'); detail.className = 't-petit';
      detail.textContent = T('{email} · lié le {date}', { email: (i.identity_data && i.identity_data.email) || '', date: P.date(i.created_at) });
      li.appendChild(nom); li.appendChild(detail); liste.appendChild(li);
    });
    lierZone.innerHTML = '';
    var restants = cfg.fournisseurs.filter(function (f) { return lies.indexOf(f) < 0; });
    if (!restants.length) { lierZone.textContent = T('Tous les fournisseurs disponibles sont déjà liés.'); return; }
    restants.forEach(function (f) {
      var b = document.createElement('button');
      b.type = 'button'; b.className = 'n-btn n-btn--secondaire'; b.textContent = T('Lier {nom}', { nom: sb.NOMS[f] });
      b.addEventListener('click', function () { lier(f).catch(function (e) { dire(e.message); }); });
      lierZone.appendChild(b);
    });
  }

  function remplirDonnees() {
    var zone = racine.querySelector('[data-consentements]');
    sb.api('/rest/v1/consentements?select=document,version,accepte,date&order=date.desc&limit=20').then(function (rows) {
      var noms = { cgu: T('Conditions d’utilisation'), confidentialite: T('Politique de confidentialité'), age: T('Âge (15 ans ou plus)'), alertes_email: T('E-mails sur mes avis') };
      zone.textContent = rows.length ? rows.map(function (c) { var v = { document: noms[c.document] || c.document, version: c.version, date: P.date(c.date) }; return c.accepte ? T('{document} v{version} acceptée le {date}', v) : T('{document} v{version} retirée le {date}', v); }).join(' ; ') : T('aucun enregistré.');
    }, function () { zone.textContent = T('indisponibles pour l’instant.'); });
  }

  // Lieux sauvegardés : une carte par lieu (photo, nom, zone, Portolea score, lien), retrouvée dans l'index de recherche par sa clé.
  function chargerListes() {
    var zone = racine.querySelector('[data-liste="lieux"]');
    var page = document.querySelector('[data-index]');
    var index = fetch(page ? page.getAttribute('data-index') : '/assets/recherche.json').then(function (r) { return r.ok ? r.json() : []; }, function () { return []; });
    Promise.all([sb.api('/rest/v1/listes?select=id,nom,lieux_sauvegardes(ext_key,lieu_id,ajoute_le,lieux(ext_key,nom))&order=cree_le'), index]).then(function (r) {
      var listes = r[0], parCle = {}, n = 0;
      r[1].forEach(function (x) { if (x.k && x.f) parCle[x.k] = x; });
      listes.forEach(function (l) { n += l.lieux_sauvegardes.length; });
      texte('[data-compteur="lieux"]', String(n));
      if (!n) return;
      if (!zone.hasAttribute('data-vide')) zone.setAttribute('data-vide', zone.innerHTML);
      zone.innerHTML = '';
      listes.forEach(function (l) {
        if (!l.lieux_sauvegardes.length) return;
        if (listes.length > 1) zone.appendChild(el('h2', 't-h3', l.nom + ' (' + l.lieux_sauvegardes.length + ')'));
        var ul = el('ul', 'k-lieux');
        l.lieux_sauvegardes.sort(function (a, b) { return a.ajoute_le < b.ajoute_le ? 1 : -1; }).forEach(function (s) {
          ul.appendChild(carteLieu(l, s, parCle[s.lieux ? s.lieux.ext_key : s.ext_key]));
        });
        zone.appendChild(ul);
      });
    }, function () {});
  }
  function carteLieu(liste, s, x) {
    var li = el('li', 'k-lieu');
    var a = el('a', 'k-lieu__lien'); a.href = x ? x.u : '#';
    if (x && x.p) { var img = el('img', 'k-lieu__photo'); img.src = '/assets/photos/' + x.p + '-480.webp'; img.alt = ''; img.loading = 'lazy'; a.appendChild(img); }
    else a.appendChild(el('span', 'k-lieu__photo k-lieu__photo--vide'));
    var corps = el('span', 'k-lieu__corps');
    corps.appendChild(el('strong', 'k-lieu__nom', x ? x.n : s.lieux ? s.lieux.nom : s.ext_key));
    if (x) corps.appendChild(el('span', 'k-lieu__zone', x.s));
    if (x && x.q) corps.appendChild(el('span', 'k-lieu__note', T('Portolea score') + ' ' + x.q.toLocaleString(P.LANGUE, { maximumFractionDigits: 1 }) + '/10'));
    a.appendChild(corps);
    li.appendChild(a);
    li.appendChild(bouton(T('Retirer'), function () {
      sb.api('/rest/v1/lieux_sauvegardes?liste_id=eq.' + liste.id + '&lieu_id=eq.' + encodeURIComponent(s.lieu_id), { method: 'DELETE' }).then(function () {
        dire(T('Lieu retiré de vos lieux sauvegardés.'));
        var zone = racine.querySelector('[data-liste="lieux"]');
        if (zone.hasAttribute('data-vide')) zone.innerHTML = zone.getAttribute('data-vide');
        texte('[data-compteur="lieux"]', '0');
        chargerListes();
      }, function (e) { dire(sb.erreur(e)); });
    }, 'secondaire'));
    return li;
  }

  function exporter() {
    sb.api('/rest/v1/rpc/mes_donnees', { method: 'POST', corps: {} }).then(function (d) {
      d = d || {};
      d.compte = { email: utilisateur.email, cree_le: utilisateur.created_at,
        connexions: (utilisateur.identities || []).map(function (i) { return { fournisseur: i.provider, lie_le: i.created_at }; }) };
      var blob = new Blob([JSON.stringify(d, null, 2)], { type: 'application/json' });
      var a = document.createElement('a');
      a.href = URL.createObjectURL(blob); a.download = 'portolea-mes-donnees.json'; a.click();
      setTimeout(function () { URL.revokeObjectURL(a.href); }, 1000);
    }, function (e) { dire(e.message); });
  }

  function supprimerCompte() {
    if (!window.confirm(T('Supprimer définitivement votre compte Portolea ? Cette action ne peut pas être annulée.'))) return;
    // Seul dans son entreprise, le propriétaire l'emporte avec son compte (migration 023) : son logo part d'abord, la base ne vide
    // pas le stockage. S'il reste un membre, l'entreprise et son logo restent.
    var logo = entreprise && monRole === 'proprietaire' && entreprise.logo_chemin;
    (logo ? rpc('mon_equipe').then(function (rows) { return rows.length === 1 ? stockage(logo, { method: 'DELETE' }) : null; }).catch(function () {})
          : Promise.resolve())
      .then(function () { return sb.api('/rest/v1/rpc/supprimer_mon_compte', { method: 'POST', corps: {} }); })
      .then(function () { sb.oublier(); location.href = URL_CONNEXION + '#supprime'; }, function (e) { dire(e.message); });
  }

  /* ---- Mon entreprise (D048, docs/COMPTE-ENTREPRISE.md) ---- */
  var entreprise = null, monRole = null, logoEnAttente = null, retirerLogo = false, logoPropose = null;
  var CLE_INVITATION = 'portolea.invitation', CHAMPS_MARQUE = ['nom', 'site_web', 'telephone', 'email_contact', 'ville', 'texte_accueil'];
  function rpc(nom, corps) { return sb.api('/rest/v1/rpc/' + nom, { method: 'POST', corps: corps || {} }); }
  function sel(s) { return racine.querySelector(s); }
  function bouton(libelle, action, genre) {
    var b = document.createElement('button');
    b.type = 'button'; b.className = 'n-btn n-btn--' + (genre || 'discret'); b.textContent = libelle;
    b.addEventListener('click', action);
    return b;
  }
  function copier(t) { (navigator.clipboard ? navigator.clipboard.writeText(t) : Promise.reject()).then(function () { dire(T('Lien copié.')); }, function () { window.prompt(T('Copiez le lien :'), t); }); }

  // Blanc lisible sur la couleur (contraste AA 4,5) : sinon elle est assombrie pas à pas. Même calcul sur la page de partage.
  function luminance(hex) {
    return [1, 3, 5].reduce(function (s, i, n) {
      var c = parseInt(hex.substr(i, 2), 16) / 255;
      return s + [0.2126, 0.7152, 0.0722][n] * (c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4));
    }, 0);
  }
  function lisible(hex) {
    if (!/^#[0-9a-f]{6}$/i.test(hex || '')) return null;
    hex = hex.toLowerCase();
    for (var n = 0; n < 60 && 1.05 / (luminance(hex) + 0.05) < 4.5; n++) {
      hex = '#' + [1, 3, 5].map(function (i) { return ('0' + Math.floor(parseInt(hex.substr(i, 2), 16) * 0.92).toString(16)).slice(-2); }).join('');
    }
    return hex;
  }
  function urlLogo(chemin) { return chemin ? cfg.url + '/storage/v1/object/public/logos/' + chemin : null; }

  /* ---- Parcours pro (D055) : nom commercial, site web, accord explicite pour lire le site ---- */
  function lirePro(f) {
    var nom = f.pro_nom.value.trim(), site = f.pro_site.value.trim(), accord = f.pro_analyse.checked;
    if (nom.length < 2) return { erreur: T('Indiquez le nom commercial de votre entreprise (2 caractères au moins).') };
    if (site && !/^https?:\/\//i.test(site)) site = 'https://' + site;
    if (site && !/^https?:\/\/[a-z0-9-]+(\.[a-z0-9-]+)+/i.test(site)) return { erreur: T('Adresse du site web non reconnue (exemple : https://www.exemple.com).') };
    if (accord && !site) return { erreur: T('Indiquez votre site web pour que nous puissions le lire, ou décochez la case.') };
    return { nom: nom, site: site || null, accord: accord };
  }
  function messageAnalyse() {
    return T('L’analyse de votre site est en cours.') + ' ' + (racine.hasAttribute('data-courriel')
      ? T('Vous recevrez un e-mail dès qu’elle sera terminée.') : T('Ce que nous aurons trouvé vous attendra dans « Mon entreprise ».'));
  }
  // Crée l'entreprise, enregistre le site et l'accord (preuve dans consentements), puis réveille le robot d'analyse.
  function creerPro(pro) {
    return rpc('creer_entreprise', { p_nom: pro.nom }).then(function (id) {
      if (!pro.site) return null;
      return sb.api('/rest/v1/entreprises?id=eq.' + id, { method: 'PATCH', corps: { site_web: pro.site, analyse_site: pro.accord } });
    }).then(function () {
      if (!pro.accord) return null;
      return sb.api('/rest/v1/consentements', { method: 'POST', corps: { membre_id: utilisateur.id, document: 'analyse_site', version: cfg.cgu, accepte: true } });
    }).then(function () {
      if (!pro.accord) return null;
      return sb.rafraichir().then(function (s) {   // la demande est déjà en file (base) : ceci lance le robot sans attendre la nuit
        return fetch('/api/flotte-analyse', { method: 'POST', headers: { Authorization: 'Bearer ' + s.access_token } });
      }).catch(function () {});
    });
  }

  function lireInvitation() {
    var m = /^#rejoindre=([0-9a-f]{36})$/.exec(location.hash);
    if (m) { localStorage.setItem(CLE_INVITATION, m[1]); history.replaceState(null, '', location.pathname + '#entreprise'); }
    return localStorage.getItem(CLE_INVITATION);
  }
  function etatEntreprise(etat) { racine.querySelectorAll('[data-ent]').forEach(function (el) { el.hidden = el.getAttribute('data-ent') !== etat; }); }

  function chargerEntreprise() {
    return sb.api('/rest/v1/entreprise_membres?select=role,entreprises(*)&membre_id=eq.' + utilisateur.id).then(function (rows) {
      entreprise = rows[0] ? rows[0].entreprises : null; monRole = rows[0] ? rows[0].role : null;
      var jeton = localStorage.getItem(CLE_INVITATION);
      if (entreprise) {
        if (jeton) { localStorage.removeItem(CLE_INVITATION); dire(T('Vous faites déjà partie de {nom} : quittez-la avant d’en rejoindre une autre.', { nom: entreprise.nom })); }
        return afficherEntreprise();
      }
      if (!jeton) return etatEntreprise('aucune');
      return rpc('invitation', { p_jeton: jeton }).then(function (nom) {
        if (!nom) { localStorage.removeItem(CLE_INVITATION); etatEntreprise('aucune'); dire(T('Ce lien d’invitation n’est plus valable : demandez-en un nouveau.')); return; }
        texte('[data-ent-invite]', nom);
        etatEntreprise('invitation');
      });
    }, function () { etatEntreprise('aucune'); });
  }

  function afficherEntreprise() {
    var proprio = monRole === 'proprietaire', e = entreprise;
    etatEntreprise('membre');
    texte('[data-ent-nom]', e.nom);
    texte('[data-ent-role]', proprio ? T('propriétaire') : T('membre'));
    sel('[data-ent-verifiee]').hidden = !e.verifiee_le;
    racine.querySelectorAll('[data-proprio]').forEach(function (el) { el.hidden = !proprio; });
    racine.querySelectorAll('[data-invitation]').forEach(function (el) { el.hidden = true; });
    sel('[data-ent-verif]').hidden = !proprio || !!e.verifiee_le;
    sel('[data-membre-seul]').hidden = proprio;
    if (proprio) remplirMarque();
    chargerEquipe();
    chargerFlotte();
    chargerBases();
  }

  function remplirMarque() {
    var f = sel('[data-form-marque]');
    CHAMPS_MARQUE.forEach(function (k) { f[k].value = entreprise[k] || ''; });
    f.couleur_principale.value = entreprise.couleur_principale || '#0b4f6c';
    f.couleur_accent.value = entreprise.couleur_accent || '#c2410c';
    f.logo.value = ''; logoEnAttente = null; retirerLogo = false; logoPropose = null;
    // Logo et couleurs relevés sur le site (D055) : ils préremplissent ce formulaire ; « Enregistrer la marque » les garde.
    var p = entreprise.marque_proposee;
    racine.querySelectorAll('[data-marque-proposee]').forEach(function (el) { el.hidden = !p; });
    if (p) {
      if (lisible(p.couleur_principale)) f.couleur_principale.value = lisible(p.couleur_principale);
      if (lisible(p.couleur_accent)) f.couleur_accent.value = lisible(p.couleur_accent);
      if (/^[0-9a-f-]{36}\/logo-[0-9]{1,15}\.(png|webp)$/.test(p.logo_chemin || '')) logoPropose = p.logo_chemin;
    }
    apercuMarque();
  }
  function apercuMarque() {
    var f = sel('[data-form-marque]'), zone = sel('[data-marque-apercu]'), img = zone.querySelector('img');
    var p = lisible(f.couleur_principale.value), a = lisible(f.couleur_accent.value);
    zone.style.setProperty('--marque', p);
    texte('[data-apercu-nom]', f.nom.value.trim() || T('Votre entreprise'));
    sel('[data-contraste]').textContent = p !== f.couleur_principale.value.toLowerCase() || a !== f.couleur_accent.value.toLowerCase()
      ? T('Couleur trop claire pour un texte blanc : elle sera assombrie ({principale}, {accent}) pour rester lisible.', { principale: p, accent: a })
      : T('Contraste vérifié : les textes restent lisibles sur vos couleurs.');
    var u = logoEnAttente ? URL.createObjectURL(logoEnAttente) : retirerLogo ? null : urlLogo(logoPropose || entreprise.logo_chemin);
    img.hidden = !u;
    if (u) img.src = u;
    sel('[data-retirer-logo]').hidden = !u;
  }

  // Le logo repasse par un canevas : recadré (600 × 240 au plus), réencodé en WebP (PNG si le navigateur ne sait pas), rien d'autre ne passe.
  function preparerLogo(fichier) {
    if (!/^image\/(png|webp)$/.test(fichier.type)) return Promise.reject(new Error(T('Logo en PNG ou WebP seulement.')));
    if (fichier.size > 8e6) return Promise.reject(new Error(T('Image trop lourde : 8 Mo au plus avant allègement.')));
    return createImageBitmap(fichier).then(function (img) {
      var k = Math.min(1, 600 / img.width, 240 / img.height), c = document.createElement('canvas');
      c.width = Math.max(1, Math.round(img.width * k)); c.height = Math.max(1, Math.round(img.height * k));
      c.getContext('2d').drawImage(img, 0, 0, c.width, c.height);
      return new Promise(function (ok) { c.toBlob(ok, 'image/webp', 0.9); });
    }).then(function (b) {
      if (!b || !/^image\/(png|webp)$/.test(b.type)) throw new Error(T('Image illisible.'));
      if (b.size > 1048576) throw new Error(T('Logo trop lourd même allégé : essayez une image plus simple.'));
      return b;
    });
  }
  function stockage(chemin, options) {
    return sb.rafraichir().then(function (s) {
      var h = { apikey: cfg.cle, Authorization: 'Bearer ' + s.access_token };
      if (options.corps) h['Content-Type'] = options.corps.type;
      return fetch(cfg.url + '/storage/v1/object/logos/' + chemin, { method: options.method, headers: h, body: options.corps });
    });
  }

  function enregistrerMarque(f) {
    var corps = {};
    CHAMPS_MARQUE.forEach(function (k) { corps[k] = f[k].value.trim() || null; });
    if (!corps.nom || corps.nom.length < 2) return erreur(T('Le nom commercial fait 2 caractères au moins.'), f);
    if (corps.site_web && !/^https?:\/\//i.test(corps.site_web)) corps.site_web = 'https://' + corps.site_web;
    corps.couleur_principale = lisible(f.couleur_principale.value);
    corps.couleur_accent = lisible(f.couleur_accent.value);
    var ancien = entreprise.logo_chemin, avant = entreprise.verifiee_le, envoi = Promise.resolve(retirerLogo ? null : logoPropose || ancien);
    var propose = entreprise.marque_proposee;
    if (propose) corps.marque_proposee = null;
    // Un logo téléversé par le pro s'affiche aussitôt sur ses liens ; la marque reprise de son site attend la vérification (migration 022).
    if (logoEnAttente) corps.marque_du_site = false; else if (propose) corps.marque_du_site = true;
    if (logoEnAttente) {
      var chemin = entreprise.id + '/logo-' + Date.now() + (logoEnAttente.type === 'image/png' ? '.png' : '.webp');
      envoi = stockage(chemin, { method: 'POST', corps: logoEnAttente }).then(function (r) {
        if (!r.ok) throw new Error(T('Le logo n’a pas pu être envoyé ({statut}).', { statut: r.status }));
        return chemin;
      });
    }
    envoi.then(function (logo) {
      corps.logo_chemin = logo;
      return sb.api('/rest/v1/entreprises?id=eq.' + entreprise.id, { method: 'PATCH', corps: corps, prefer: 'return=representation' });
    }).then(function (rows) {
      [ancien, propose && propose.logo_chemin].forEach(function (c) {   // logos qui ne servent plus : l'ancien, la proposition non retenue
        if (c && c !== corps.logo_chemin) stockage(c, { method: 'DELETE' }).catch(function () {});
      });
      var siteChange = entreprise.site_web !== rows[0].site_web;
      entreprise = rows[0];
      erreur('', f);
      afficherEntreprise();
      if (siteChange && entreprise.site_web && entreprise.analyse_site === true) relancerAnalyse(true);  // nouveau site : nouvelle analyse
      dire(avant && !entreprise.verifiee_le ? T('Marque enregistrée. Nom ou site web changé : vérifiez de nouveau votre adresse.') : T('Marque enregistrée.'));
    }).catch(function (e) {
      erreur(e.code === '23514' ? T('Une valeur n’est pas acceptée : vérifiez le site web (https://…), le téléphone et l’e-mail.') : e.message, f);
    });
  }

  function envoyerCode(f) {
    var zone = sel('[data-ent-verif]'), email = f.email.value.trim();
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) return erreur(T('Adresse e-mail invalide.'), zone);
    sb.rafraichir().then(function (s) {
      return fetch('/api/entreprise-verification', { method: 'POST', body: JSON.stringify({ email: email }),
        headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + s.access_token } });
    }).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (j) {
        if (r.status === 404 || r.status === 405 || r.status === 501) throw new Error(T('Envoi non configuré sur ce site : l’équipe Portolea peut valider votre entreprise à la main (page Contact).'));
        if (!r.ok) throw new Error(j.message || (T('Erreur') + ' ' + r.status));
        erreur('', zone);
        sel('[data-form-code-verifier]').hidden = false;
        sel('#v-code').focus();
        dire(T('Code envoyé à {email}.', { email: email }));
      });
    }).catch(function (e) { erreur(e.message, zone); });
  }
  function verifierCode(f) {
    var zone = sel('[data-ent-verif]'), code = f.code.value.replace(/\s/g, '');
    if (!/^[0-9]{6}$/.test(code)) return erreur(T('Le code a 6 chiffres.'), zone);
    rpc('verifier_code', { p_code: code }).then(function (ok) {
      if (!ok) return erreur(T('Code incorrect.'), zone);
      erreur('', zone);
      dire(T('Adresse vérifiée : votre marque s’affiche désormais sur les itinéraires envoyés.'));
      chargerEntreprise();
    }, function (e) { erreur(e.message, zone); });
  }

  function chargerEquipe() {
    var ul = sel('[data-equipe]'), proprio = monRole === 'proprietaire';
    rpc('mon_equipe').then(function (rows) {
      ul.innerHTML = '';
      rows.forEach(function (m) {
        var li = document.createElement('li'), nom = document.createElement('strong'), detail = document.createElement('span');
        nom.textContent = m.membre_id === utilisateur.id ? T('{pseudo} (vous)', { pseudo: m.pseudo }) : m.pseudo;
        detail.className = 't-petit';
        detail.textContent = m.role === 'proprietaire' ? T('propriétaire depuis le {date}', { date: P.date(m.ajoute_le) }) : T('membre depuis le {date}', { date: P.date(m.ajoute_le) });
        li.appendChild(nom); li.appendChild(detail);
        if (proprio && m.membre_id !== utilisateur.id) {
          var actions = document.createElement('span');
          actions.className = 'k-equipe-actions';
          var role = m.role === 'proprietaire' ? 'membre' : 'proprietaire';
          actions.appendChild(bouton(role === 'membre' ? T('Rendre membre') : T('Nommer propriétaire'), function () {
            sb.api('/rest/v1/entreprise_membres?entreprise_id=eq.' + entreprise.id + '&membre_id=eq.' + m.membre_id, { method: 'PATCH', corps: { role: role } })
              .then(chargerEquipe, function (e) { dire(e.message); });
          }));
          actions.appendChild(bouton(T('Retirer'), function () {
            if (!window.confirm(T('Retirer {pseudo} de l’équipe ? Ses itinéraires au nom de l’entreprise restent à l’entreprise.', { pseudo: m.pseudo }))) return;
            sb.api('/rest/v1/entreprise_membres?entreprise_id=eq.' + entreprise.id + '&membre_id=eq.' + m.membre_id, { method: 'DELETE' })
              .then(chargerEquipe, function (e) { dire(e.message); });
          }));
          li.appendChild(actions);
        }
        ul.appendChild(li);
      });
    }, function () {});
    if (proprio) {
      sb.api('/rest/v1/invitations?select=id&utilisee_le=is.null&expire_le=gt.' + encodeURIComponent(new Date().toISOString())).then(function (rows) {
        texte('[data-invitations-attente]', rows.length ? (rows.length > 1 ? T('{n} invitations en attente (7 jours).', { n: rows.length }) : T('1 invitation en attente (7 jours).')) : '');
      }, function () {});
    }
  }
  function inviter() {
    rpc('creer_invitation').then(function (jeton) {
      sel('[data-invitation-lien]').value = location.origin + URL_ESPACE + '#rejoindre=' + jeton;
      racine.querySelectorAll('[data-invitation]').forEach(function (el) { el.hidden = false; });
      chargerEquipe();
    }, function (e) { dire(e.message); });
  }
  function quitterEntreprise() {
    if (!window.confirm(T('Quitter {nom} ? Vos itinéraires au nom de l’entreprise lui restent.', { nom: entreprise.nom }))) return;
    sb.api('/rest/v1/entreprise_membres?membre_id=eq.' + utilisateur.id, { method: 'DELETE' })
      .then(function () { dire(T('Vous avez quitté l’entreprise.')); chargerEntreprise(); chargerItineraires(); }, function (e) { dire(e.message); });
  }
  function supprimerEntreprise() {
    if (!window.confirm(T('Supprimer {nom} ? Les liens envoyés en son nom cesseront de fonctionner.', { nom: entreprise.nom }))) return;
    var logo = entreprise.logo_chemin;
    (logo ? stockage(logo, { method: 'DELETE' }).catch(function () {}) : Promise.resolve())
      .then(function () { return sb.api('/rest/v1/entreprises?id=eq.' + entreprise.id, { method: 'DELETE' }); })
      .then(function () { dire(T('Entreprise supprimée.')); chargerEntreprise(); chargerItineraires(); }, function (e) { dire(e.message); });
  }

  /* ---- Ma flotte (D055) : bateaux trouvés sur le site ou ajoutés à la main, validés par le propriétaire ---- */
  var TYPES = { cata: T('Catamaran'), trimaran: T('Trimaran'), mono: T('Voilier monocoque'), moteur_lent: T('Moteur, trawler'), moteur_semi: T('Moteur, vedette'), moteur_rapide: T('Moteur rapide') };
  var modeles = null;
  function chiffre(x, unite) { return String(x).replace('.', ',') + (unite ? ' ' + unite : ''); }
  function resumeBateau(b) {
    var f = b.fiche || {}, o = [TYPES[b.type] || b.type];
    if (b.longueur_m) o.push(chiffre(b.longueur_m, 'm'));
    if (b.tirant_m) o.push(T('tirant d’eau {valeur}', { valeur: chiffre(b.tirant_m, 'm') }));
    if (f.cabines) o.push(T('{n} cabines', { n: f.cabines }));
    if (f.couchettes) o.push(T('{n} couchettes', { n: f.couchettes }));
    if (f.salles_eau) o.push(T('{n} salles d’eau', { n: f.salles_eau }));
    if (f.moteurs) o.push(f.moteurs);
    return o.join(' · ');
  }
  function chargerModeles() {
    if (modeles) return Promise.resolve(modeles);
    return fetch(sel('[data-flotte]').getAttribute('data-modeles')).then(function (r) { return r.ok ? r.json() : []; }, function () { return []; })
      .then(function (liste) {
        modeles = liste;
        var dl = sel('#modeles-bateaux');
        dl.innerHTML = '';
        liste.forEach(function (m) { var o = document.createElement('option'); o.value = m.nom; dl.appendChild(o); });
        return modeles;
      });
  }
  function modeleDe(nom) {
    var n = (nom || '').trim().toLowerCase();
    return (modeles || []).filter(function (m) { return m.nom.toLowerCase() === n || (m.alias || []).some(function (a) { return a.toLowerCase() === n; }); })[0] || null;
  }

  function chargerFlotte() {
    var zone = sel('[data-flotte]'), proprio = monRole === 'proprietaire';
    zone.querySelector('[name="analyse_site"]').checked = entreprise.analyse_site === true;
    sel('[data-relancer-analyse]').hidden = entreprise.analyse_site !== true || !entreprise.site_web;
    if (proprio) chargerModeles();
    sb.api('/rest/v1/flotte_analyses?select=demande_le,statut,fini_le,pages,trouves,message&order=demande_le.desc&limit=1').then(function (rows) {
      var a = rows[0], t = '';
      if (!entreprise.site_web) t = T('Indiquez le site web de l’entreprise pour y chercher votre flotte.');
      else if (entreprise.analyse_site !== true) t = T('Lecture de votre site non autorisée : cochez la case ci-dessus, ou ajoutez vos bateaux à la main.');
      else if (!a) t = T('Aucune analyse de votre site pour l’instant.');
      else if (a.statut === 'a_faire' || a.statut === 'en_cours') t = messageAnalyse();
      else if (a.statut === 'erreur') t = T('La dernière analyse n’a pas abouti ({raison}).', { raison: a.message || T('site injoignable') });
      else t = T('Dernière analyse le {date} : {pages} pages lues.', { date: P.date(a.fini_le || a.demande_le), pages: a.pages || 0 }) + ' ' + (a.message || '');
      texte('[data-analyse-etat]', t);
    }, function () { texte('[data-analyse-etat]', ''); });
    sb.api('/rest/v1/flotte?select=*&entreprise_id=not.is.null&order=statut,modele,annee').then(function (rows) {
      var ul = sel('[data-flotte-liste]');
      ul.innerHTML = '';
      var attente = rows.filter(function (b) { return b.statut !== 'valide'; }).length, tout = sel('[data-valider-flotte]');
      tout.hidden = !attente;
      tout.textContent = attente > 1 ? T('Valider les {n} bateaux', { n: attente }) : T('Valider ce bateau');
      sel('[data-flotte-aide]').hidden = !attente || !proprio;
      if (!rows.length) { ul.appendChild(el('li', 'k-vide', T('Aucun bateau pour l’instant.'))); return; }
      rows.forEach(function (b) { ul.appendChild(ligneBateau(b, proprio)); });
    }, function () {});
  }
  // Tout valider d'un coup (retour du fondateur, 26/11) : le pro retire ce qu'il ne propose pas, puis valide le reste.
  function validerFlotte() {
    sb.api('/rest/v1/flotte?entreprise_id=eq.' + entreprise.id + '&statut=eq.propose', { method: 'PATCH', corps: { statut: 'valide' } })
      .then(function () { dire(T('Votre flotte est validée : elle est prête dans le générateur d’itinéraire.')); chargerFlotte(); },
        function (e) { erreur(e.message, sel('[data-flotte]')); });
  }

  /* ---- Bases (D055) : ports trouvés sur le site parmi ceux de Portolea ; logo et couleurs proposés : voir remplirMarque ---- */
  function ignorerMarque() {
    var p = entreprise.marque_proposee;
    if (p.logo_chemin && p.logo_chemin !== entreprise.logo_chemin) stockage(p.logo_chemin, { method: 'DELETE' }).catch(function () {});
    sb.api('/rest/v1/entreprises?id=eq.' + entreprise.id, { method: 'PATCH', corps: { marque_proposee: null }, prefer: 'return=representation' })
      .then(function (rows) { entreprise = rows[0]; remplirMarque(); }, function (e) { dire(e.message); });
  }
  function chargerBases() {
    var zone = sel('[data-bases]'), proprio = monRole === 'proprietaire';
    if (proprio) chargerPorts();
    sb.api('/rest/v1/entreprise_bases?select=*&order=statut,nom').then(function (rows) {
      zone.hidden = !rows.length && !proprio;   // le propriétaire ajoute ses bases à la main (D066)
      sel('[data-bases-non-verifiee]').hidden = !rows.length || !!entreprise.verifiee_le;
      var ul = sel('[data-bases-liste]');
      ul.innerHTML = '';
      sel('[data-valider-bases]').hidden = !rows.some(function (b) { return b.statut !== 'valide'; });
      if (!rows.length) ul.appendChild(el('li', 'k-vide', T('Aucune base pour l’instant.')));
      rows.forEach(function (b) { ul.appendChild(ligneBase(b, proprio)); });
    }, function () { zone.hidden = true; });
  }
  function validerBases() {
    sb.api('/rest/v1/entreprise_bases?entreprise_id=eq.' + entreprise.id + '&statut=eq.propose', { method: 'PATCH', corps: { statut: 'valide' } })
      .then(function () { dire(T('Bases validées.')); chargerBases(); }, function (e) { dire(e.message); });
  }
  /* Embarquement à la base (D066) : où et comment, repris par le générateur, le lien envoyé et son PDF. */
  var PRISES = [30, 45, 60, 90, 120, 150, 180, 240], ports = null;
  function heureFr(t) { var p = String(t).split(':'); return +p[0] + ' h' + (p[1] && p[1] !== '00' ? ' ' + p[1] : ''); }
  function dureeFr(m) { return m < 60 ? m + ' min' : Math.floor(m / 60) + ' h' + (m % 60 ? ' ' + m % 60 : ''); }
  function resumeBase(b) {
    var o = [];
    if (b.ponton) o.push(b.ponton);
    if (b.accueil_heure) o.push(T('accueil à {heure}', { heure: heureFr(b.accueil_heure) }));
    if (b.prise_en_main_min) o.push(T('prise en main {duree}', { duree: dureeFr(b.prise_en_main_min) }));
    if (b.retour_heure) o.push(T('bateau rendu avant {heure}', { heure: heureFr(b.retour_heure) }));
    if (b.telephone) o.push(b.telephone);
    if (b.vhf) o.push('VHF ' + b.vhf);
    return o.join(' · ');
  }
  function ligneBase(b, proprio) {
    var li = el('li'), tete = el('div', 'k-itin__tete'), nom = el(/^\/[a-z]{2}\/[a-z0-9\/-]+$/.test(b.chemin || '') ? 'a' : 'strong', null, b.nom);
    if (nom.tagName === 'A') { nom.href = b.chemin; nom.target = '_blank'; nom.rel = 'noopener'; }
    tete.appendChild(nom);
    tete.appendChild(el('span', 'n-badge' + (b.statut === 'valide' ? ' n-badge--succes' : ''), b.statut === 'valide' ? T('validée') : T('à valider')));
    if (proprio) tete.appendChild(bouton(T('Retirer'), function () {   // une base validée demande confirmation, une proposition non
      if (b.statut === 'valide' && !window.confirm(T('Retirer {nom} de vos bases ?', { nom: b.nom }))) return;
      sb.api('/rest/v1/entreprise_bases?id=eq.' + b.id, { method: 'DELETE' }).then(chargerBases, function (e) { dire(e.message); });
    }));
    li.appendChild(tete);
    if (resumeBase(b)) li.appendChild(el('span', 't-petit', resumeBase(b)));
    if (b.consignes) li.appendChild(el('p', 't-petit', b.consignes)).style.whiteSpace = 'pre-line';   // compte.css reste sous 8 Ko
    if (!proprio) return li;
    var fiche = el('details', 'k-corriger'), grille = el('div', 'k-grille');
    fiche.appendChild(el('summary', null, resumeBase(b) || b.consignes ? T('Modifier l’embarquement') : T('Renseigner l’embarquement')));
    var ajouter = function (zone, nomChamp, libelle, saisie, valeur) {
      var lab = el('label', 'n-champ');
      lab.appendChild(el('span', 'n-champ__label', libelle));
      saisie.className = 'n-champ__saisie'; saisie.name = nomChamp; saisie.value = valeur == null ? '' : valeur;
      lab.appendChild(saisie); zone.appendChild(lab);
      return saisie;
    };
    var entree = function (type, max) { var i = document.createElement('input'); i.type = type; if (max) i.maxLength = max; return i; };
    ajouter(grille, 'ponton', T('Ponton ou quai'), entree('text', 80), b.ponton).placeholder = T('Ponton D, devant la capitainerie');
    ajouter(grille, 'accueil_heure', T('Accueil des équipages à'), entree('time'), (b.accueil_heure || '').slice(0, 5));
    var prise = document.createElement('select');
    [''].concat(PRISES.indexOf(b.prise_en_main_min) < 0 && b.prise_en_main_min ? [b.prise_en_main_min] : [], PRISES).forEach(function (m) {
      var o = document.createElement('option'); o.value = String(m); o.textContent = m ? dureeFr(m) : T('Non précisée'); prise.appendChild(o);
    });
    ajouter(grille, 'prise_en_main_min', T('Durée de la prise en main'), prise, b.prise_en_main_min ? String(b.prise_en_main_min) : '');
    ajouter(grille, 'retour_heure', T('Bateau rendu avant'), entree('time'), (b.retour_heure || '').slice(0, 5));
    ajouter(grille, 'telephone', T('Téléphone de la base'), entree('tel', 30), b.telephone);
    ajouter(grille, 'vhf', T('Canal VHF'), entree('text', 5), b.vhf).placeholder = '72';
    fiche.appendChild(grille);
    var consignes = document.createElement('textarea');
    consignes.maxLength = 500; consignes.rows = 3;
    ajouter(fiche, 'consignes', T('Consignes : parking, bureau, caution, avitaillement'), consignes, b.consignes).className += ' k-zone';
    fiche.appendChild(el('p', 't-petit k-legal', T('L’accueil plus la prise en main donnent l’heure de départ proposée par le générateur, l’heure de restitution celle du retour. 500 caractères au plus pour les consignes.')));
    fiche.appendChild(bouton(T('Enregistrer'), function () { enregistrerBase(b, fiche); }, 'secondaire'));
    li.appendChild(fiche);
    return li;
  }
  function enregistrerBase(b, fiche) {
    var zone = sel('[data-bases]'), v = function (n) { var x = fiche.querySelector('[name="' + n + '"]').value.trim(); return x === '' ? null : x; };
    var corps = { ponton: v('ponton'), accueil_heure: v('accueil_heure'), prise_en_main_min: v('prise_en_main_min') && +v('prise_en_main_min'),
      retour_heure: v('retour_heure'), telephone: v('telephone'), vhf: v('vhf') && v('vhf').toUpperCase(), consignes: v('consignes') };
    if (corps.telephone && !/^[0-9 +().-]+$/.test(corps.telephone)) return erreur(T('Téléphone : des chiffres, des espaces et + ( ) . - seulement.'), zone);
    if (corps.vhf && !/^[0-9]{1,4}[A-Z]?$/.test(corps.vhf)) return erreur(T('Canal VHF : un numéro, suivi au besoin d’une lettre (72, 78A).'), zone);
    sb.api('/rest/v1/entreprise_bases?id=eq.' + b.id, { method: 'PATCH', corps: corps }).then(function () {
      erreur('', zone); dire(T('Embarquement enregistré pour {nom}.', { nom: b.nom })); chargerBases();
    }, function (e) {
      erreur(e.code === 'PGRST204' || e.code === '42703' ? T('Cette fonction n’est pas encore activée sur Portolea : sa migration n’a pas été exécutée sur la base.') : e.message, zone);
    });
  }
  // Les ports de Portolea, pris dans l'index de recherche de la page (sa langue) : une base ajoutée est une escale du générateur.
  function chargerPorts() {
    if (ports) return Promise.resolve(ports);
    var page = document.querySelector('[data-index]');
    return fetch(page ? page.getAttribute('data-index') : '/assets/recherche.json').then(function (r) { return r.ok ? r.json() : []; }, function () { return []; })
      .then(function (index) {
        ports = index.filter(function (x) { return x.t === 'port' && x.f && x.k; }).map(function (x) {
          var ou = String(x.s).split(' · ').pop().split(', ').filter(function (v, i, t) { return t.indexOf(v) === i; });   // « Sainte-Lucie, Sainte-Lucie » : une fois
          return { k: x.k, n: x.n, u: x.u, libelle: x.n + ' (' + ou.join(', ') + ')' };
        });
        var dl = sel('#ports-portolea');
        dl.innerHTML = '';
        ports.forEach(function (p) { var o = document.createElement('option'); o.value = p.libelle; dl.appendChild(o); });
        return ports;
      });
  }
  function ajouterBase(f) {
    var zone = sel('[data-bases]'), saisie = f.port.value.trim().toLowerCase();
    chargerPorts().then(function (liste) {
      var memeNom = liste.filter(function (p) { return p.n.toLowerCase() === saisie; });
      var p = liste.filter(function (x) { return x.libelle.toLowerCase() === saisie; })[0] || (memeNom.length === 1 ? memeNom[0] : null);
      if (!p) return erreur(T('Choisissez le port ou la marina dans la liste.'), zone);
      var corps = { entreprise_id: entreprise.id, ext_key: p.k, nom: p.n.slice(0, 120), chemin: /^\/[a-z]{2}\/[a-z0-9\/-]{1,200}$/.test(p.u) ? p.u : null, statut: 'valide' };
      return sb.api('/rest/v1/entreprise_bases', { method: 'POST', corps: corps }).then(function () {
        f.reset(); erreur('', zone); dire(T('{nom} ajouté à vos bases : renseignez l’embarquement.', { nom: p.n })); chargerBases();
      }, function (e) { erreur(e.code === '23505' ? T('Ce port est déjà dans vos bases.') : e.message, zone); });
    });
  }
  function el(balise, classe, contenu) { var n = document.createElement(balise); if (classe) n.className = classe; if (contenu != null) n.textContent = contenu; return n; }
  function ligneBateau(b, proprio) {
    var li = el('li'), tete = el('div', 'k-itin__tete');
    tete.appendChild(el('strong', null, b.modele + (b.annee ? ' · ' + b.annee : '')));
    tete.appendChild(el('span', 'n-badge' + (b.statut === 'valide' ? ' n-badge--succes' : ''), b.statut === 'valide' ? T('validé') : T('à valider')));
    li.appendChild(tete);
    li.appendChild(el('span', 't-petit', resumeBateau(b)));
    if (b.source === 'site' && /^https?:\/\//.test(b.source_url || '')) {
      var a = el('a', 't-petit', T('Trouvé sur votre site'));
      a.href = b.source_url; a.target = '_blank'; a.rel = 'noopener noreferrer';
      li.appendChild(a);
    }
    if (!proprio) return li;
    var maj = function (corps, message) {
      sb.api('/rest/v1/flotte?id=eq.' + b.id, { method: 'PATCH', corps: corps }).then(function () { if (message) dire(message); chargerFlotte(); },
        function (e) { erreur(e.message, sel('[data-flotte]')); });
    };
    var actions = el('div', 'k-actions');
    var corriger = el('details', 'k-corriger'), resume = el('summary', null, T('Corriger'));
    corriger.appendChild(resume);
    var grille = el('div', 'k-grille'), f = b.fiche || {};
    [['annee', T('Année'), b.annee], ['longueur_m', T('Longueur (m)'), b.longueur_m], ['tirant_m', T('Tirant d’eau (m)'), b.tirant_m],
      ['cabines', T('Cabines'), f.cabines], ['couchettes', T('Couchettes'), f.couchettes], ['salles_eau', T('Salles d’eau'), f.salles_eau]].forEach(function (c) {
      var lab = el('label', 'n-champ'), s = el('span', 'n-champ__label', c[1]), i = document.createElement('input');
      i.className = 'n-champ__saisie'; i.type = 'number'; i.step = 'any'; i.name = c[0]; i.value = c[2] == null ? '' : c[2];
      lab.appendChild(s); lab.appendChild(i); grille.appendChild(lab);
    });
    corriger.appendChild(grille);
    corriger.appendChild(bouton(T('Enregistrer'), function () {
      var v = function (n) { var x = corriger.querySelector('[name="' + n + '"]').value; return x === '' ? null : parseFloat(x); };
      var fiche = Object.assign({}, b.fiche || {});
      ['cabines', 'couchettes', 'salles_eau'].forEach(function (k) { if (v(k) == null) delete fiche[k]; else fiche[k] = Math.round(v(k)); });
      maj({ annee: v('annee') && Math.round(v('annee')), longueur_m: v('longueur_m'), tirant_m: v('tirant_m'), fiche: fiche, statut: 'valide' }, T('Bateau corrigé et validé.'));
    }, 'secondaire'));
    actions.appendChild(corriger);
    actions.appendChild(bouton(T('Retirer'), function () {   // un bateau validé demande confirmation, une proposition non
      if (b.statut === 'valide' && !window.confirm(T('Retirer {modele} de votre flotte ?', { modele: b.modele }))) return;
      sb.api('/rest/v1/flotte?id=eq.' + b.id, { method: 'DELETE' }).then(chargerFlotte, function (e) { dire(e.message); });
    }));
    li.appendChild(actions);
    return li;
  }
  function ajouterBateau(f) {
    var zone = sel('[data-flotte]'), nom = f.modele.value.trim(), m = modeleDe(nom);
    var nombre = function (x) { return x === '' ? null : parseFloat(x); };
    if (nom.length < 2) return erreur(T('Indiquez le modèle du bateau.'), zone);
    var corps = { entreprise_id: entreprise.id, modele: m ? m.nom : nom, modele_cle: m ? m.cle : null, annee: f.annee.value ? parseInt(f.annee.value, 10) : null,
      type: f.type.value, longueur_m: nombre(f.longueur_m.value), tirant_m: nombre(f.tirant_m.value),
      fiche: m && m.largeur_m ? { largeur_m: m.largeur_m } : {}, statut: 'valide' };
    sb.api('/rest/v1/flotte', { method: 'POST', corps: corps }).then(function () {
      f.reset(); erreur('', zone); dire(T('{modele} ajouté à votre flotte.', { modele: corps.modele })); chargerFlotte();
    }, function (e) { erreur(e.code === '23505' ? T('Ce modèle et cette année sont déjà dans votre flotte.') : e.message, zone); });
  }
  // Met l'analyse en file et réveille le robot (fonction Cloudflare) ; sans fonction, la file seule : traitée la nuit.
  function relancerAnalyse(discret) {
    var zone = sel('[data-flotte]');
    return sb.rafraichir().then(function (s) {
      return fetch('/api/flotte-analyse', { method: 'POST', headers: { Authorization: 'Bearer ' + s.access_token } });
    }).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (j) {
        if ([404, 405, 501, 503].indexOf(r.status) >= 0) return rpc('demander_analyse_flotte').then(function () { return { lance: false }; });
        if (!r.ok) throw new Error(j.message || (T('Erreur') + ' ' + r.status));
        return j;
      });
    }).then(function (j) {
      erreur('', zone);
      if (!discret) dire(messageAnalyse());
      chargerFlotte();
    }).catch(function (e) { if (!discret) erreur(e.message, zone); });
  }

  /* ---- Mes bateaux (D120, bourse lot 1) : la flotte ouverte aux particuliers (028). Les papiers restent sur l'appareil (D099). ---- */
  var PAVILLONS = ['FR', 'GB', 'US', 'CA', 'DE', 'NL', 'BE', 'CH', 'IT', 'ES', 'PT', 'IE', 'SE', 'NO', 'DK', 'FI', 'PL', 'AT', 'AU', 'NZ',
    'ZA', 'BR', 'AR', 'VE', 'CO', 'PA', 'MX', 'BS', 'BM', 'KY', 'VG', 'AG', 'LC', 'VC', 'GD', 'DM', 'TT', 'BB', 'JM', 'MT', 'GR', 'HR'];
  var NUMS = ['cabines', 'couchettes', 'salles_eau', 'radeau_places'], CASES = ['balise', 'ais', 'vhf_asn', 'lignes_vie', 'dessalinisateur', 'annexe', 'solaire', 'eolienne', 'groupe', 'internet'];
  var USAGES = { prive: T('Plaisance privée'), location: T('Location'), commerce: T('Armé au commerce') };
  var mesBateaux = [];
  function nomPays(code) {
    try { return new Intl.DisplayNames([LANGUE], { type: 'region' }).of(code); } catch (e) { return code; }
  }
  function remplirPavillons() {
    var s = sel('[data-pavillons]');
    if (s.options.length > 1) return;
    PAVILLONS.map(function (c) { return [c, nomPays(c)]; }).sort(function (a, b) { return a[1].localeCompare(b[1], LANGUE); }).forEach(function (p) {
      var o = document.createElement('option'); o.value = p[0]; o.textContent = p[1]; s.appendChild(o);
    });
  }
  function resumeMonBateau(b, port) {
    var f = b.fiche || {}, o = [resumeBateau(b)];
    if (b.pavillon) o.push(T('pavillon {pays}', { pays: nomPays(b.pavillon) }));
    if (port) o.push(T('port d’attache {port}', { port: port.n }));
    if (b.usage) o.push(USAGES[b.usage]);
    if (f.categorie_ce) o.push(T('catégorie CE {c}', { c: f.categorie_ce }));
    if (f.radeau_places) o.push(T('radeau {n} places', { n: f.radeau_places }));
    var surs = { balise: T('balise'), ais: 'AIS', vhf_asn: T('VHF ASN'), lignes_vie: T('lignes de vie') };
    var s = Object.keys(surs).filter(function (k) { return f[k]; }).map(function (k) { return surs[k]; });
    if (s.length) o.push(s.join(', '));
    return o.join(' · ');
  }
  function portDe(cle) { return (ports || []).filter(function (p) { return p.k === cle; })[0] || null; }
  function chargerBateaux() {
    var zone = sel('[data-bateaux]');
    remplirPavillons();
    return Promise.all([chargerModeles(), chargerPorts()]).then(function () {
      return sb.api('/rest/v1/flotte?select=*&membre_id=eq.' + utilisateur.id + '&order=cree_le');
    }).then(function (rows) {
      mesBateaux = rows;
      var ul = sel('[data-bateaux-liste]');
      ul.innerHTML = '';
      if (!rows.length) ul.appendChild(el('li', 'k-vide', T('Aucun bateau pour l’instant. Ajoutez le vôtre : il servira à vos annonces d’équipiers.')));
      rows.forEach(function (b) { ul.appendChild(ligneMonBateau(b)); });
      sel('[data-form-mon-bateau]').hidden = rows.length >= +zone.getAttribute('data-max') && !sel('[data-form-mon-bateau]').getAttribute('data-id');
      if (!rows.length && profil.bateau && !sel('[data-form-mon-bateau]').getAttribute('data-id')) reprendreProfil();
    }, function (e) {
      erreur(e.code === 'PGRST204' || e.code === '42703' ? T('Cette fonction n’est pas encore activée sur Portolea : sa migration n’a pas été exécutée sur la base.') : e.message, zone);
    });
  }
  // Le bateau du profil (avant D120) pré-remplit le formulaire : le membre le complète et l'enregistre.
  function reprendreProfil() {
    var f = sel('[data-form-mon-bateau]'), b = profil.bateau;
    f.nom.value = b.nom || '';
    f.type.value = { catamaran: 'cata', voilier: 'mono', moteur: 'moteur_lent' }[b.type] || 'mono';
    f.longueur_m.value = b.longueur_m || ''; f.tirant_m.value = b.tirant_eau_m || '';
    sel('[data-bateau-profil]').hidden = false;
  }
  function ligneMonBateau(b) {
    var li = el('li'), tete = el('div', 'k-itin__tete');
    tete.appendChild(el('strong', null, (b.nom ? T('« {nom} »', { nom: b.nom }) + ' · ' : '') + b.modele + (b.annee ? ' · ' + b.annee : '')));
    if (b.par_defaut) tete.appendChild(el('span', 'n-badge n-badge--succes', T('par défaut')));
    li.appendChild(tete);
    li.appendChild(el('span', 't-petit', resumeMonBateau(b, portDe(b.ext_key))));
    var actions = el('div', 'k-actions');
    actions.appendChild(bouton(T('Modifier'), function () { formBateau(b); }, 'secondaire'));
    if (!b.par_defaut) actions.appendChild(bouton(T('Bateau par défaut'), function () {
      sb.api('/rest/v1/flotte?id=eq.' + b.id, { method: 'PATCH', corps: { par_defaut: true } }).then(chargerBateaux, function (e) { dire(e.message); });
    }));
    actions.appendChild(bouton(T('Retirer'), function () {
      if (!window.confirm(T('Retirer {modele} de vos bateaux ?', { modele: b.nom || b.modele }))) return;
      sb.api('/rest/v1/flotte?id=eq.' + b.id, { method: 'DELETE' }).then(function () { formBateau(null); }, function (e) { dire(e.message); });
    }));
    li.appendChild(actions);
    return li;
  }
  // Un seul formulaire : vide pour ajouter, rempli pour modifier (data-id).
  function formBateau(b) {
    var f = sel('[data-form-mon-bateau]'), x = b || {}, fi = x.fiche || {}, port = b && portDe(b.ext_key);
    f.reset(); erreur('', f);
    if (b) f.setAttribute('data-id', b.id); else f.removeAttribute('data-id');
    sel('[data-bateau-profil]').hidden = true;
    sel('[data-bateau-titre]').textContent = b ? T('Modifier {modele}', { modele: b.nom || b.modele }) : T('Ajouter un bateau');
    sel('[data-bateau-envoyer]').textContent = b ? T('Enregistrer') : T('Ajouter ce bateau');
    sel('[data-bateau-annuler]').hidden = !b;
    if (!b) { chargerBateaux(); return; }
    ['nom', 'modele', 'annee', 'type', 'longueur_m', 'tirant_m', 'pavillon', 'usage'].forEach(function (k) { f[k].value = x[k] == null ? '' : x[k]; });
    f.largeur_m.value = fi.largeur_m || ''; f.categorie_ce.value = fi.categorie_ce || '';
    NUMS.forEach(function (k) { f[k].value = fi[k] == null ? '' : fi[k]; });
    CASES.forEach(function (k) { f[k].checked = !!fi[k]; });
    f.port.value = port ? port.libelle : '';
    f.par_defaut.checked = !!x.par_defaut;
    f.hidden = false;
    f.scrollIntoView({ block: 'start' });
  }
  function enregistrerMonBateau(f) {
    var id = f.getAttribute('data-id'), nom = f.modele.value.trim(), m = modeleDe(nom), fiche = {}, faux = null;
    var nombre = function (k, min, max, entier) {
      var x = f[k].value === '' ? null : parseFloat(f[k].value);
      if (x != null && (isNaN(x) || x < min || x > max || (entier && x !== Math.round(x)))) faux = faux || f[k];
      return x;
    };
    if (nom.length < 2) return erreur(T('Indiquez le modèle du bateau.'), f);
    var corps = { nom: f.nom.value.trim() || null, modele: m ? m.nom : nom, modele_cle: m ? m.cle : null, annee: nombre('annee', 1970, 2100, true),
      type: f.type.value, longueur_m: nombre('longueur_m', 4, 60), tirant_m: nombre('tirant_m', 0.2, 6),
      pavillon: f.pavillon.value || null, usage: f.usage.value || null };
    if (nombre('largeur_m', 1, 20) != null) fiche.largeur_m = nombre('largeur_m', 1, 20);
    NUMS.forEach(function (k) { var x = nombre(k, 0, 30, true); if (x != null) fiche[k] = x; });
    if (f.categorie_ce.value) fiche.categorie_ce = f.categorie_ce.value;
    CASES.forEach(function (k) { if (f[k].checked) fiche[k] = true; });
    corps.fiche = fiche;
    if (faux) { faux.focus(); return erreur(T('Une valeur sort des limites : {champ}.', { champ: racine.querySelector('label[for="' + faux.id + '"]').textContent }), f); }
    if (f.par_defaut.checked) corps.par_defaut = true;   // jamais décoché ici : un autre bateau prend la place
    var saisie = f.port.value.trim().toLowerCase();
    var p = saisie && (ports || []).filter(function (x) { return x.libelle.toLowerCase() === saisie || x.n.toLowerCase() === saisie; })[0];
    if (saisie && !p) return erreur(T('Choisissez le port ou la marina dans la liste.'), f);
    corps.ext_key = p ? p.k : null;
    if (!id) corps.membre_id = utilisateur.id;
    sb.api('/rest/v1/flotte' + (id ? '?id=eq.' + id : ''), { method: id ? 'PATCH' : 'POST', corps: corps }).then(function () {
      dire(id ? T('Bateau enregistré.') : T('{modele} ajouté à vos bateaux.', { modele: corps.nom || corps.modele }));
      formBateau(null);
    }, function (e) {
      erreur(/quota_bateaux/.test(e.message) ? T('Cinq bateaux au plus par membre : retirez-en un d’abord.')
        : /lieu_inconnu/.test(e.message) ? T('Choisissez le port ou la marina dans la liste.')
        : e.code === 'PGRST204' || e.code === '42703' ? T('Cette fonction n’est pas encore activée sur Portolea : sa migration n’a pas été exécutée sur la base.')
        : e.message, f);
    });
  }

  /* ---- Mes itinéraires : liens privés, révocables ---- */
  function lienPartage(it, p) { return location.origin + '/' + it.langue + '/i/' + p.jeton + '/'; }
  var videItineraires = null;   // le message « aucun itinéraire » de la page, remis quand le dernier est supprimé
  function chargerItineraires() {
    var zone = sel('[data-liste="itineraires"]');
    if (videItineraires === null) videItineraires = zone.innerHTML;
    sb.api('/rest/v1/itineraires?select=id,titre,langue,auteur_id,entreprise_id,cree_le,entreprises(nom),partages(id,jeton,expire_le,revoque_le,vues)'
      + '&order=cree_le.desc&limit=100').then(function (rows) {
      texte('[data-compteur="itineraires"]', String(rows.length));
      if (!rows.length) { zone.innerHTML = videItineraires; return; }
      var ul = document.createElement('ul');
      ul.className = 'k-itin';
      rows.forEach(function (it) { ul.appendChild(ligneItineraire(it)); });
      zone.innerHTML = '';
      zone.appendChild(ul);
    }, function () {});
  }
  function ligneItineraire(it) {
    var li = document.createElement('li'), tete = document.createElement('div'), titre = document.createElement('strong'), info = document.createElement('span');
    tete.className = 'k-itin__tete';
    titre.textContent = it.titre;
    info.className = 't-petit';
    info.textContent = T('le {date}', { date: P.date(it.cree_le) }) + ' · ' + (it.entreprise_id ? T('au nom de {nom}', { nom: (it.entreprises && it.entreprises.nom) || T('l’entreprise') }) : T('en mon nom'))
      + (it.auteur_id && it.auteur_id !== utilisateur.id ? ' · ' + T('par un collègue') : '');
    tete.appendChild(titre); tete.appendChild(info); li.appendChild(tete);
    var maintenant = new Date().toISOString(), liens = document.createElement('ul');
    liens.className = 'k-itin__liens';
    (it.partages || []).filter(function (p) { return !p.revoque_le && (!p.expire_le || p.expire_le > maintenant); }).forEach(function (p) {
      var l = document.createElement('li'), code = document.createElement('code'), vues = document.createElement('span');
      code.textContent = lienPartage(it, p);
      vues.className = 't-petit';
      vues.textContent = (p.vues > 1 ? T('{n} vues', { n: p.vues }) : T('{n} vue', { n: p.vues })) + (p.expire_le ? T(', expire le {date}', { date: P.date(p.expire_le) }) : '');
      l.appendChild(code); l.appendChild(vues);
      l.appendChild(bouton(T('Copier'), function () { copier(lienPartage(it, p)); }, 'secondaire'));
      l.appendChild(bouton(T('Ouvrir'), function () { window.open(lienPartage(it, p), '_blank', 'noopener'); }));
      l.appendChild(bouton(T('Révoquer'), function () {
        if (!window.confirm(T('Révoquer ce lien ? Il cessera aussitôt de fonctionner.'))) return;
        sb.api('/rest/v1/partages?id=eq.' + p.id, { method: 'PATCH', corps: { revoque_le: new Date().toISOString() } }).then(chargerItineraires, function (e) { dire(e.message); });
      }));
      liens.appendChild(l);
    });
    li.appendChild(liens);
    var actions = document.createElement('div');
    actions.className = 'k-actions';
    actions.appendChild(bouton(T('Nouveau lien'), function () {
      sb.api('/rest/v1/partages', { method: 'POST', corps: { itineraire_id: it.id, cree_par: utilisateur.id }, prefer: 'return=representation' })
        .then(function (rows) { copier(lienPartage(it, rows[0])); chargerItineraires(); }, function (e) { dire(e.message); });
    }, 'secondaire'));
    if (it.auteur_id === utilisateur.id) {   // D120 : l'itinéraire devient une annonce de la bourse aux équipiers
      actions.appendChild(bouton(T('Chercher des équipiers'), function () { location.href = P.chemin('equipiers') + 'publier/?itineraire=' + it.id; }, 'secondaire'));
    }
    if (it.auteur_id === utilisateur.id || (it.entreprise_id && monRole === 'proprietaire')) {
      actions.appendChild(bouton(T('Supprimer'), function () {
        if (!window.confirm(T('Supprimer « {titre} » ? Ses liens cesseront de fonctionner.', { titre: it.titre }))) return;
        sb.api('/rest/v1/itineraires?id=eq.' + it.id, { method: 'DELETE' }).then(chargerItineraires, function (e) { dire(e.message); });
      }));
    }
    li.appendChild(actions);
    return li;
  }

  /* ---- Mes annonces (D120 lot 2) : ouvrir, modifier, marquer pourvue, rouvrir, retirer ---- */
  var videAnnonces = null;
  function chargerAnnonces() {
    var zone = sel('[data-liste="annonces"]');
    if (!zone) return;
    if (videAnnonces === null) videAnnonces = zone.innerHTML;
    sb.api('/rest/v1/annonces?select=id,sens,depart_cle,arrivee_cle,zone_depart,zone_arrivee,date_debut,date_fin,places,statut&membre_id=eq.' + utilisateur.id
      + '&statut=neq.retiree&order=date_debut.desc&limit=50').then(function (rows) {
      if (!rows.length) { zone.innerHTML = videAnnonces; return; }
      return fetch('/assets/recherche.json').then(function (r) { return r.json(); }, function () { return []; }).then(function (index) {
        var noms = {};
        (index.lieux || index || []).forEach(function (x) { if (x.k) noms[x.k] = x.n; });
        var ul = document.createElement('ul');
        ul.className = 'k-itin';
        rows.forEach(function (a) { ul.appendChild(ligneAnnonce(a, noms)); });
        zone.innerHTML = '';
        zone.appendChild(ul);
      });
    }, function () {});
  }
  function ligneAnnonce(a, noms) {
    var li = document.createElement('li'), tete = document.createElement('div'), titre = document.createElement('a'), info = document.createElement('span');
    var d = a.zone_depart ? a.zone_depart.n : noms[a.depart_cle] || a.depart_cle, r = a.zone_arrivee ? a.zone_arrivee.n : noms[a.arrivee_cle] || a.arrivee_cle || '';  // 035 : zone, arrivée facultative
    var lien = P.bourse && P.bourse.lien ? P.bourse.lien({ id: a.id, depart_nom: d, arrivee_nom: r }) : P.chemin('equipiers') + 'annonce/' + a.id + '/';
    tete.className = 'k-itin__tete';
    titre.href = lien; titre.textContent = !r ? T('Au départ de {depart}', { depart: d }) : a.depart_cle && a.depart_cle === a.arrivee_cle ? T('{depart}, en boucle', { depart: d }) : d + ' → ' + r;
    var etat = { publiee: T('ouverte'), pourvue: T('pourvue'), suspendue: T('suspendue par un modérateur') }[a.statut] || a.statut;
    info.className = 't-petit';
    info.textContent = T('du {debut} au {fin}', { debut: P.date(a.date_debut), fin: P.date(a.date_fin) }) + ' · ' + etat
      + (a.date_fin < new Date().toISOString().slice(0, 10) ? ' · ' + T('passée') : '');
    tete.appendChild(titre); tete.appendChild(info); li.appendChild(tete);
    var actions = document.createElement('div'), statut = function (s) {
      return function () { sb.api('/rest/v1/annonces?id=eq.' + a.id, { method: 'PATCH', corps: { statut: s } }).then(chargerAnnonces, function (e) { dire(e.message); }); };
    };
    actions.className = 'k-actions';
    if (a.statut !== 'suspendue') {
      actions.appendChild(bouton(T('Modifier'), function () { location.href = P.chemin('equipiers') + 'publier/?id=' + a.id; }, 'secondaire'));
      if (a.statut === 'publiee') actions.appendChild(bouton(T('Équipage complet'), statut('pourvue')));
      if (a.statut === 'pourvue') actions.appendChild(bouton(T('Rouvrir'), statut('publiee')));
    }
    actions.appendChild(bouton(T('Retirer'), function () {
      if (!window.confirm(T('Retirer cette annonce ? Elle disparaît de la bourse aux équipiers.'))) return;
      statut('retiree')();
    }));
    li.appendChild(actions);
    return li;
  }

  function pageEspace() {
    if (!cfg.url) { montrer('anonyme'); erreur(T('La connexion n’est pas encore activée sur ce site de test.')); return; }
    var invite = lireInvitation();
    var retour = lireFragment();
    if (retour && retour.erreur) { montrer('anonyme'); erreur(T('Connexion refusée : {erreur}', { erreur: retour.erreur })); return; }
    if (!sb.session()) { montrer('anonyme'); if (invite) dire(T('Connectez-vous (ou créez votre compte) pour rejoindre l’équipe qui vous invite.')); return; }
    charger().catch(function (e) {
      if (e.message === 'anonyme' || e.statut === 401) { sb.oublier(); montrer('anonyme'); } else { montrer('anonyme'); erreur(e.message); }
    });
    window.addEventListener('hashchange', function () { if (profil) onglet(); });
    racine.addEventListener('submit', function (e) {
      e.preventDefault();
      if (e.target.hasAttribute('data-form-finaliser')) enregistrerInscription(e.target);
      else if (e.target.hasAttribute('data-form-profil')) enregistrerProfil(e.target);
      else if (e.target.hasAttribute('data-form-marque')) enregistrerMarque(e.target);
      else if (e.target.hasAttribute('data-form-code-envoyer')) envoyerCode(e.target);
      else if (e.target.hasAttribute('data-form-code-verifier')) verifierCode(e.target);
      else if (e.target.hasAttribute('data-form-bateau')) ajouterBateau(e.target);
      else if (e.target.hasAttribute('data-form-mon-bateau')) enregistrerMonBateau(e.target);
      else if (e.target.hasAttribute('data-form-base')) ajouterBase(e.target);
      else if (e.target.hasAttribute('data-form-creer-entreprise')) {
        var f = e.target, pro = lirePro(f);
        if (pro.erreur) return erreur(pro.erreur, f);
        creerPro(pro).then(function () {
          dire(pro.accord ? T('Entreprise créée.') + ' ' + messageAnalyse() : T('Entreprise créée. Complétez la marque, puis vérifiez votre adresse professionnelle.'));
          chargerEntreprise();
        }, function (x) { erreur(x.message, f); });
      } else if (e.target.hasAttribute('data-form-rejoindre')) {
        var m = /([0-9a-f]{36})/.exec(e.target.lien.value);
        if (!m) return erreur(T('Lien d’invitation non reconnu.'), e.target);
        localStorage.setItem(CLE_INVITATION, m[1]); chargerEntreprise();
      }
    });
    racine.addEventListener('change', function (e) {
      if (e.target.name === 'confirmer') racine.querySelector('[data-supprimer-compte]').disabled = !e.target.checked;
      if (e.target.name === 'analyse_site') {
        var accord = e.target.checked;   // l'accord et son retrait sont gardés en preuve
        sb.api('/rest/v1/consentements', { method: 'POST', corps: { membre_id: utilisateur.id, document: 'analyse_site', version: cfg.cgu, accepte: accord } })
          .then(function () { return sb.api('/rest/v1/entreprises?id=eq.' + entreprise.id, { method: 'PATCH', corps: { analyse_site: accord }, prefer: 'return=representation' }); })
          .then(function (rows) { entreprise = rows[0]; if (entreprise.analyse_site) { relancerAnalyse(true); dire(messageAnalyse()); } chargerFlotte(); },
            function (x) { e.target.checked = !e.target.checked; erreur(x.message, sel('[data-flotte]')); });
      }
      if (e.target.name === 'modele' && e.target.form && (e.target.form.hasAttribute('data-form-bateau') || e.target.form.hasAttribute('data-form-mon-bateau'))) {
        var m = modeleDe(e.target.value), f = e.target.form;
        if (m) { f.type.value = m.type; f.longueur_m.value = m.longueur_m || ''; f.tirant_m.value = m.tirant_m || ''; if (f.largeur_m) f.largeur_m.value = m.largeur_m || ''; }
      }
      if (e.target.name === 'confirmer_entreprise') sel('[data-supprimer-entreprise]').disabled = !e.target.checked;
      if (e.target.name === 'logo' && e.target.files[0]) {
        preparerLogo(e.target.files[0]).then(function (b) { logoEnAttente = b; retirerLogo = false; erreur('', e.target.form); apercuMarque(); },
          function (x) { e.target.value = ''; erreur(x.message, e.target.form); });
      }
    });
    racine.addEventListener('input', function (e) { if (e.target.form && e.target.form.hasAttribute('data-form-marque') && e.target.name !== 'logo') apercuMarque(); });
    racine.addEventListener('click', function (e) {
      if (e.target.closest('[data-annuler-inscription]')) annulerInscription();
      else if (e.target.closest('[data-retirer-logo]')) { logoEnAttente = null; retirerLogo = true; sel('[data-form-marque]').logo.value = ''; apercuMarque(); }
      else if (e.target.closest('[data-inviter]')) inviter();
      else if (e.target.closest('[data-relancer-analyse]')) relancerAnalyse(false);
      else if (e.target.closest('[data-valider-flotte]')) validerFlotte();
      else if (e.target.closest('[data-ignorer-marque]')) ignorerMarque();
      else if (e.target.closest('[data-valider-bases]')) validerBases();
      else if (e.target.closest('[data-bateau-annuler]')) formBateau(null);
      else if (e.target.closest('[data-copier-invitation]')) copier(sel('[data-invitation-lien]').value);
      else if (e.target.closest('[data-accepter-invitation]')) {
        rpc('rejoindre_entreprise', { p_jeton: localStorage.getItem(CLE_INVITATION) }).then(function () {
          localStorage.removeItem(CLE_INVITATION); dire(T('Bienvenue dans l’équipe.')); chargerEntreprise(); chargerItineraires();
        }, function (x) { erreur(x.message, sel('[data-ent="invitation"]')); });
      } else if (e.target.closest('[data-ignorer-invitation]')) { localStorage.removeItem(CLE_INVITATION); etatEntreprise('aucune'); }
      else if (e.target.closest('[data-quitter-entreprise]')) quitterEntreprise();
      else if (e.target.closest('[data-supprimer-entreprise]')) supprimerEntreprise();
      else if (e.target.closest('[data-deconnexion-partout]')) deconnecter(true);
      else if (e.target.closest('[data-deconnexion]')) deconnecter(false);
      else if (e.target.closest('[data-exporter]')) exporter();
      else if (e.target.closest('[data-supprimer-compte]')) supprimerCompte();
    });
  }

  if (cfg.etat === 'espace') pageEspace(); else pageAcces();
  window.portolea = window.portolea || {};
  window.portolea.compte = { session: sb.session, pseudoValide: pseudoValide, lisible: lisible };
})();
