/* Portolea — noyau commun à toutes les pages (D102), repris par les autres scripts et par l'app mobile : textes dans la
   langue de la page (catalogue <script type="application/json" id="textes">), échappement, création d'éléments, dates,
   fenêtres modales, client Supabase (session unique « portolea.session », délai de 15 s). Puis les gestes de la page :
   message bref, aperçu, copier, partager. Sans dépendance. Chargé le premier ; s'installe même sans page (tests). */
(function () {
  'use strict';
  var LANGUE = ((document.documentElement && document.documentElement.lang) || 'fr').slice(0, 2);
  var CLE_SESSION = 'portolea.session';

  /* ---- textes : le catalogue de la page (français → langue de la page) ; sans entrée, le texte source reste ---- */
  var catalogue = {};
  var bloc = document.getElementById && document.getElementById('textes');
  if (bloc) { try { catalogue = JSON.parse(bloc.textContent) || {}; } catch (e) { catalogue = {}; } }
  function T(source, valeurs) {
    var t = Object.prototype.hasOwnProperty.call(catalogue, source) ? catalogue[source] : source;
    return valeurs ? t.replace(/\{(\w+)\}/g, function (m, k) { return k in valeurs ? valeurs[k] : m; }) : t;
  }
  T.charger = function (c) { catalogue = c || {}; };  // app mobile : catalogue lu d'un fichier assets/textes.{lg}.json

  /* ---- HTML et dates ---- */
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; });
  }
  function creer(balise, classe, texte) {
    var el = document.createElement(balise);
    if (classe) el.className = classe;
    if (texte) el.textContent = texte;
    return el;
  }
  /* date(iso, options) : une date dans la langue de la page ; une date sans heure (« 2026-12-13 », « 2026-12 ») se lit en UTC
     pour ne pas glisser d'un jour aux Antilles. Vide si la date est invalide. */
  function date(iso, options) {
    var d = new Date(iso);
    if (isNaN(d)) return '';
    options = options || { day: 'numeric', month: 'long', year: 'numeric' };
    if (/^\d{4}-\d{2}(-\d{2})?$/.test(String(iso)) && !options.timeZone) {
      var o = {}; for (var k in options) o[k] = options[k]; o.timeZone = 'UTC'; options = o;
    }
    return new Intl.DateTimeFormat(LANGUE, options).format(d);
  }
  function mois(iso) { return date(String(iso).slice(0, 7), { month: 'long', year: 'numeric' }) || String(iso).slice(0, 7); }

  /* ---- modale(dialog, options) : ouverture avec mémoire du déclencheur, fermeture (fond, [data-fermer], Échap), retour du
     focus. options.fermeture : sélecteur des boutons de fermeture ; options.fermee : rappel à la fermeture. ---- */
  function modale(dialog, options) {
    options = options || {};
    var fermeture = options.fermeture || '[data-fermer]', ouvreur = null;
    function fermer() { if (dialog.open) dialog.close(); }
    function ouvrir(declencheur) {
      ouvreur = declencheur || document.activeElement || null;
      if (dialog.open) return;
      if (dialog.showModal) dialog.showModal(); else dialog.setAttribute('open', '');
      var cible = dialog.querySelector('[autofocus]') || dialog.querySelector('input:not([type=hidden]), select, textarea, button, [href]') || dialog;
      if (cible.focus) cible.focus();
    }
    dialog.addEventListener('click', function (e) { if (e.target === dialog || e.target.closest(fermeture)) fermer(); });
    dialog.addEventListener('close', function () {
      if (ouvreur && ouvreur.focus) ouvreur.focus();
      ouvreur = null;
      if (options.fermee) options.fermee();
    });
    return { ouvrir: ouvrir, fermer: fermer };
  }

  /* ---- client Supabase (API REST auth/v1, rest/v1, storage/v1, sans bibliothèque) ; la configuration vient du premier
     élément [data-supabase-url] de la page, ou de sb.configurer({url, cle}) (app mobile) ---- */
  var SCOPES = { google: 'openid email profile', facebook: 'public_profile email', azure: 'openid email profile', linkedin_oidc: 'openid profile email' };
  var NOMS = { google: 'Google', facebook: 'Facebook', azure: 'Microsoft', linkedin_oidc: 'LinkedIn', email: 'e-mail' };
  var cfg = null;
  function configurer(c) { cfg = c; }
  function config() {
    if (!cfg) {
      var el = document.querySelector && document.querySelector('[data-supabase-url]');
      cfg = { url: (el && el.getAttribute('data-supabase-url')) || '', cle: (el && el.getAttribute('data-supabase-cle')) || '' };
    }
    return cfg;
  }
  function session() { try { return JSON.parse(localStorage.getItem(CLE_SESSION)); } catch (e) { return null; } }
  function garder(s) { try { localStorage.setItem(CLE_SESSION, JSON.stringify(s)); } catch (e) { /* stockage refusé */ } }
  function oublier() { try { localStorage.removeItem(CLE_SESSION); } catch (e) { /* stockage refusé */ } }
  function sujet(jeton) {
    try { return JSON.parse(atob(jeton.split('.')[1].replace(/-/g, '+').replace(/_/g, '/'))).sub || null; } catch (e) { return null; }
  }
  function delai() {  // 15 s sans réponse : l'appel échoue (TimeoutError) au lieu de tourner sans fin ; anciens navigateurs : pas de délai
    return (typeof AbortSignal !== 'undefined' && AbortSignal.timeout) ? AbortSignal.timeout(15000) : undefined;
  }
  /* api(chemin, {method, corps, prefer, anonyme}) : JSON (ou Blob) envoyé avec la clé publique et le jeton de la session
     (sauf anonyme), réponse JSON ou null (204). Erreur : message de Supabase, e.code, e.statut. */
  function api(chemin, options) {
    options = options || {};
    var c = config(), s = options.anonyme ? null : session();
    var blob = typeof Blob !== 'undefined' && options.corps instanceof Blob;
    var entetes = { apikey: c.cle, 'Content-Type': blob ? options.corps.type : 'application/json' };
    if (s) entetes.Authorization = 'Bearer ' + s.access_token;
    if (options.prefer) entetes.Prefer = options.prefer;
    var corps = options.corps === undefined ? undefined : (blob ? options.corps : JSON.stringify(options.corps));
    return fetch(c.url + chemin, { method: options.method || 'GET', headers: entetes, body: corps, signal: delai() }).then(function (r) {
      if (r.status === 204) return null;
      return r.text().then(function (t) {
        var json = null;
        try { json = t ? JSON.parse(t) : null; } catch (e) { json = null; }
        if (!r.ok) {
          var absent = json && (json.code === 'PGRST202' || json.code === 'PGRST205');  // table ou fonction pas encore créée (migration à exécuter)
          var e = new Error(absent ? T('Cette fonction n’est pas encore activée sur Portolea : sa migration n’a pas été exécutée sur la base.')
            : (json && (json.message || json.msg || json.error_description || json.error)) || (T('Erreur') + ' ' + r.status));
          e.code = json && json.code; e.statut = r.status; throw e;
        }
        return json;
      });
    });
  }
  /* La session, rafraîchie si elle expire dans la minute ; rejet « anonyme » (et session oubliée) sinon. */
  function rafraichir() {
    var s = session();
    if (!s) return Promise.reject(new Error('anonyme'));
    if (s.expires_at - Date.now() / 1000 > 60) return Promise.resolve(s);
    return api('/auth/v1/token?grant_type=refresh_token', { method: 'POST', corps: { refresh_token: s.refresh_token }, anonyme: true })
      .then(function (j) {
        garder({ access_token: j.access_token, refresh_token: j.refresh_token, expires_at: Math.floor(Date.now() / 1000) + j.expires_in });
        return session();
      }, function () { oublier(); throw new Error('anonyme'); });
  }
  /* Vers le fournisseur d'identité ; retour sur l'espace membre de la langue, sauf adresse donnée. */
  function connecter(fournisseur, retour) {
    var p = new URLSearchParams({ provider: fournisseur, redirect_to: retour || (location.origin + '/' + LANGUE + '/compte/'), scopes: SCOPES[fournisseur] || '' });
    location.href = config().url + '/auth/v1/authorize?' + p.toString();
  }
  /* Le message à montrer pour une erreur d'appel. */
  function erreur(e) {
    if (e && e.name === 'TimeoutError') return T('Le serveur ne répond pas : vérifiez votre connexion et réessayez dans un instant.');
    if (e && e.statut === 401) return T('Votre session a expiré : reconnectez-vous.');
    return (e && e.message) || T('Une erreur est survenue : réessayez.');
  }
  var sb = { session: session, garder: garder, oublier: oublier, rafraichir: rafraichir, api: api, connecter: connecter, erreur: erreur,
    sujet: sujet, configurer: configurer, SCOPES: SCOPES, NOMS: NOMS };

  /* ---- la page ---- */
  var page = document.querySelector && document.querySelector('.s-page');
  var apercu = !!page && page.hasAttribute('data-apercu');
  var message = page && page.querySelector('.s-message');
  var minuterie;

  function dire(texte) {
    if (!message) { window.alert(texte); return; }
    message.textContent = texte;
    message.hidden = false;
    clearTimeout(minuterie);
    minuterie = setTimeout(function () { message.hidden = true; }, 4500);
  }
  function expliquer(url) {
    if (url.indexOf('/go/') === 0) return T('Lien affilié : le programme partenaire reste à choisir.');
    return T('Cette page reste à construire : {url}', { url: url });
  }
  function aller(url) {
    if (apercu) dire(expliquer(url));
    else window.location.href = url;
  }
  function copier(texte, reussite) {
    var echec = function () { dire(T('Copie impossible : sélectionnez le texte à la main.')); };
    if (!navigator.clipboard || !navigator.clipboard.writeText) { echec(); return; }
    navigator.clipboard.writeText(texte).then(function () { dire(reussite); }, echec);
  }

  // Membre connecté (D038, compte.js garde la session) : l'en-tête mène à l'espace plutôt qu'à la connexion. Le lien « Mon
  // espace » est dans la page (caché), donc traduit avec elle (D043).
  // Rappelé par la page itinéraire au retour du fournisseur : la session y arrive après ce premier passage (D097).
  var entete = page && page.querySelector('.s-entete__actions');
  function enteteMembre() {
    if (!entete || !session()) return;
    var connexion = entete.querySelector('a[href$="/compte/connexion/"]'), inscription = entete.querySelector('a[href$="/compte/inscription/"]');
    var espace = entete.querySelector('a[data-membre]');
    if (connexion && espace) { connexion.remove(); espace.hidden = false; }
    if (inscription) inscription.remove();
  }

  // chemin('equipiers' | 'regates' | 'missions') : la base de la bourse dans la langue de la page (D120 lot 8 : segments
  // traduits) ; la balise portolea-chemins du gabarit est réécrite par i18n comme tout lien /fr/.
  var BASES = ['equipiers', 'regates', 'missions'];
  function chemin(cle) {
    var m = document.querySelector('meta[name="portolea-chemins"]'), c = m ? m.getAttribute('content').split(' ') : [];
    return c[BASES.indexOf(cle)] || '/' + LANGUE + '/' + { equipiers: 'equipiers', regates: 'regates', missions: 'emplois-en-mer' }[cle] + '/';
  }

  // suivre(nom, params) : un événement de mesure d’audience (D078), remplacé par mesure.js ; sans lui, rien ne part.
  window.portolea = { chemin: chemin, LANGUE: LANGUE, T: T, esc: esc, creer: creer, date: date, mois: mois, modale: modale, sb: sb,
    apercu: apercu, dire: dire, aller: aller, enteteMembre: enteteMembre, suivre: function () {} };
  // D135 : service worker (/sw.js) : fichiers statiques et page hors ligne ; garde pour les harnais Node et les aperçus file:.
  if (typeof navigator !== 'undefined' && 'serviceWorker' in navigator && typeof location !== 'undefined' &&
      /^https?:$/.test(location.protocol) && window.addEventListener) {
    window.addEventListener('load', function () { navigator.serviceWorker.register('/sw.js').catch(function () {}); });
  }
  if (!page) return;
  page.classList.add('js');
  enteteMembre();

  page.addEventListener('click', function (e) {
    // Aperçu : les pages liées n'existent pas encore (celles qui ont un aperçu y mènent par un lien relatif).
    var lien = apercu && e.target.closest('a[href^="/"]');
    if (lien) { e.preventDefault(); dire(expliquer(lien.getAttribute('href'))); return; }

    // Mises en relation (D119) : clic vers une clearance ou une réservation de place, compté sans cookie, pour tous les visiteurs.
    var sortie = !apercu && navigator.sendBeacon && e.target.closest('a[data-sortie]');
    if (sortie) {
      var fr = document.querySelector('link[rel="alternate"][hreflang="fr"]');  // l'adresse française, la même dans toutes les langues
      var chemin = (fr ? new URL(fr.href).pathname : location.pathname).split('/').filter(Boolean);
      navigator.sendBeacon('/api/sortie', new Blob([JSON.stringify({ t: sortie.getAttribute('data-sortie'), u: sortie.href,
        l: chemin.slice(1).join('/') })], { type: 'application/json' }));  // sans /fr/ : 47 fiches finissent par « mouillage »
    }

    var bouton = e.target.closest('[data-copier]');
    if (bouton) { copier(bouton.getAttribute('data-copier'), T('Copié : {texte}', { texte: bouton.getAttribute('data-copier') })); return; }

    if (e.target.closest('[data-partager]')) {
      // Menu de partage natif sur écran tactile seulement : sur ordinateur (Safari Mac), il n'offre pas « Copier le lien ».
      if (navigator.share && matchMedia('(pointer: coarse)').matches) {
        navigator.share({ title: document.title, url: location.href }).catch(function () {});
      } else {
        copier(location.href, T('Lien de la page copié.'));
      }
    }
  });

  // Formulaire envoyé une seule fois : sans ce verrou, chaque clic pendant le chargement envoyait un message de plus (03/12).
  page.querySelectorAll('form[data-une-fois]').forEach(function (f) {
    f.addEventListener('submit', function (e) {
      if (f.dataset.envoi) { e.preventDefault(); return; }
      f.dataset.envoi = '1';
      f.querySelectorAll('[type=submit]').forEach(function (b) { b.disabled = true; b.setAttribute('aria-busy', 'true'); });
    });
  });

  // Lien collé avec le mot suivant (Facebook, 14/12 : « …/igy-rodney-bay-marina/Amounts ») : nos pages finissent toutes
  // par « / », donc une adresse introuvable sans « / » final renvoie vers la page parente si elle existe.
  var canon = (document.querySelector && document.querySelector('link[rel="canonical"]') || {}).href || '';
  if (/\/404$/.test(canon) && window.fetch) {
    var parente = location.pathname.replace(/\/[^/]+$/, '/');
    if (parente !== location.pathname && parente.split('/').length > 3) {
      fetch(parente, { method: 'HEAD' }).then(function (r) {
        if (r.ok) location.replace(parente + location.search + location.hash);
      }).catch(function () {});
    }
  }
})();
