/* Portolea — mesure d'audience (D078, docs/MESURE.md) : Google Analytics 4, chargé seulement après « Accepter » (CNIL).
   Rien ne se charge ni ne s'envoie sans identifiant GA4, dans l'aperçu, ni sur une machine locale sans `?mesure=test`
   (`?mesure=fin` l'arrête ; ces visites portent traffic_type « internal », à filtrer dans GA4).
   Les scripts des pages appellent portolea.suivre(nom, params) (site.js : sans effet tant que ce script n'est pas là) ;
   ici s'ajoutent le contexte de page, les clics, les formulaires (début, envoi, abandon), les sections vues, les erreurs et
   les 404. Jamais une valeur saisie, un identifiant de membre, le fragment de l'URL (jetons de connexion) ni l'identifiant
   d'un itinéraire partagé (masqué en « :id »). Le choix est gardé six mois ; le lien « Cookies » du pied le rouvre. */
(function () {
  'use strict';
  var ID = 'G-VE75T0NLWV';  // flux web « Portolea web » de la propriété GA4 de Portolea (docs/MESURE.md §1)
  var page = document.querySelector('.s-page');
  if (!page || !window.portolea) return;

  var LANGUE = (document.documentElement.lang || 'fr').slice(0, 2);
  var T = {
    fr: { titre: 'Mesure d’audience', texte: 'Portolea aimerait mesurer la fréquentation du site avec Google Analytics, pour voir ce qui aide les marins et ce qui les gêne. Cela dépose des cookies. Vous pouvez refuser : le site marche pareil.', plus: 'En savoir plus', oui: 'Accepter', non: 'Refuser', lien: 'Cookies' },
    en: { titre: 'Audience measurement', texte: 'Portolea would like to measure site traffic with Google Analytics, to see what helps sailors and what gets in their way. This sets cookies. You can decline: the site works just the same.', plus: 'Learn more', oui: 'Accept', non: 'Decline', lien: 'Cookies' },
    de: { titre: 'Reichweitenmessung', texte: 'Portolea möchte die Nutzung der Website mit Google Analytics messen, um zu sehen, was Seglern hilft und was sie stört. Dabei werden Cookies gesetzt. Sie können ablehnen: Die Website funktioniert genauso.', plus: 'Mehr erfahren', oui: 'Akzeptieren', non: 'Ablehnen', lien: 'Cookies' },
    es: { titre: 'Medición de audiencia', texte: 'Portolea quiere medir el uso del sitio con Google Analytics, para ver qué ayuda a los navegantes y qué les estorba. Esto instala cookies. Puede rechazarlo: el sitio funciona igual.', plus: 'Más información', oui: 'Aceptar', non: 'Rechazar', lien: 'Cookies' },
    pl: { titre: 'Pomiar ruchu', texte: 'Portolea chciałaby mierzyć ruch na stronie za pomocą Google Analytics, aby sprawdzić, co pomaga żeglarzom, a co im przeszkadza. Wiąże się to z zapisaniem plików cookie. Możesz odmówić: strona działa tak samo.', plus: 'Więcej informacji', oui: 'Akceptuję', non: 'Odmawiam', lien: 'Pliki cookie' }
  }[LANGUE] || null;
  if (!T) return;

  function lire(cle) { try { return localStorage.getItem(cle); } catch (e) { return null; } }
  function ecrire(cle, v) { try { if (v == null) localStorage.removeItem(cle); else localStorage.setItem(cle, v); } catch (e) { /* stockage refusé */ } }
  if (/[?&]mesure=test\b/.test(location.search)) ecrire('portolea.mesure.test', '1');
  if (/[?&]mesure=fin\b/.test(location.search)) ecrire('portolea.mesure.test', null);
  var test = lire('portolea.mesure.test') === '1';
  var local = /^$|^localhost$|^127\.|^\[::1\]$|\.localhost$|\.local$|\.test$|^dev\.|\.pages\.dev$/.test(location.hostname);  // D082 : ni dev ni aperçus Pages
  if (!ID || portolea.apercu || (local && !test)) return;

  var CLE = 'portolea.mesure', SIX_MOIS = 182 * 864e5;
  function choix() {
    try { var c = JSON.parse(lire(CLE)); return c && Date.now() - c.t < SIX_MOIS ? c.c : null; } catch (e) { return null; }
  }

  // ---------- Contexte de page : envoyé avec chaque événement ----------
  function masquer(chemin) { return chemin.replace(/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/gi, ':id'); }
  var segments = location.pathname.split('/').filter(Boolean);
  var canonique = (document.querySelector('link[rel="canonical"]') || {}).href || '';
  var avis = page.querySelector('.v-avis[data-genre]');
  function typePage() {
    if (/\/404$/.test(canonique)) return '404';
    if (avis) return 'fiche_' + avis.getAttribute('data-genre');
    var conteneurs = [['.p-partage', 'itineraire_partage'], ['.i-page', 'itineraire'], ['.m-page', 'carte'], ['.k-compte', 'compte'], ['.w-proposer', 'proposer']];
    for (var i = 0; i < conteneurs.length; i++) if (page.querySelector(conteneurs[i][0])) return conteneurs[i][1];
    if (segments.length <= 1) return 'accueil';
    return page.querySelector('.l-fil') ? 'zone' : segments[1];  // pages fixes : contact, preparer-sa-croisiere…
  }
  var TYPE = typePage();
  var contexte = { langue: LANGUE, type_page: TYPE, connecte: lire('portolea.session') ? 'oui' : 'non' };
  if (TYPE === 'zone' || avis) contexte.zone = segments.slice(1, 3).join('/');
  if (avis) contexte.lieu = segments[segments.length - 1];  // le slug de la fiche, pas sa clé interne (nom du guide source)
  if (test) contexte.traffic_type = 'internal';
  var q = new URLSearchParams(location.search).get('q');
  var origine = document.referrer ? new URL(document.referrer) : null;

  // ---------- GA4 ----------
  window.dataLayer = window.dataLayer || [];
  function gtag() { window.dataLayer.push(arguments); }
  var file = [], charge = false;
  function charger() {
    if (charge) return;
    charge = true;
    gtag('consent', 'default', { analytics_storage: 'denied', ad_storage: 'denied', ad_user_data: 'denied', ad_personalization: 'denied' });
    gtag('consent', 'update', { analytics_storage: 'granted' });  // charger() n'est appelé qu'après le « oui » du visiteur
    gtag('js', new Date());
    gtag('set', contexte);
    var reglages = {
      page_location: location.origin + masquer(location.pathname) + (q ? '?q=' + encodeURIComponent(q.slice(0, 60)) : ''),
      page_referrer: !origine ? '' : origine.origin === location.origin ? location.origin + masquer(origine.pathname) : origine.origin + '/',
      page_title: TYPE === 'itineraire_partage' ? 'Itinéraire partagé' : document.title,
      cookie_expires: 13 * 30 * 86400, allow_google_signals: false, allow_ad_personalization_signals: false
    };
    if (test) reglages.debug_mode = true;
    gtag('config', ID, reglages);
    var s = document.createElement('script');
    s.async = true;
    s.src = 'https://www.googletagmanager.com/gtag/js?id=' + ID;
    document.head.appendChild(s);
    file.forEach(function (x) { gtag('event', x[0], x[1]); });
    file = [];
  }
  function effacerCookies() {
    var parties = location.hostname.split('.');
    document.cookie.split(';').forEach(function (c) {
      var nom = c.split('=')[0].trim();
      if (!/^_ga/.test(nom)) return;
      for (var i = 0; i < parties.length - 1; i++) {
        document.cookie = nom + '=; Max-Age=0; path=/; domain=.' + parties.slice(i).join('.');
      }
      document.cookie = nom + '=; Max-Age=0; path=/';
    });
  }
  // Avant le choix, les événements attendent (50 au plus) ; « Accepter » les envoie, « Refuser » les jette.
  function suivre(nom, params) {
    var c = choix();
    if (c === 'non') return;
    if (c === 'oui' && charge) gtag('event', nom, params || {});
    else if (file.length < 50) file.push([nom, params || {}]);
  }
  portolea.suivre = suivre;

  // ---------- Bandeau et lien « Cookies » du pied ----------
  var confidentialite = page.querySelector('.s-pied a[href$="/confidentialite/"]');
  var style = document.createElement('style');
  style.textContent = '.n-scope .s-cookies{position:fixed;z-index:45;left:16px;right:16px;bottom:calc(16px + env(safe-area-inset-bottom,0px));'
    + 'max-width:560px;margin:0 auto;padding:16px;border:1px solid var(--trait);border-radius:var(--rayon-m);background:var(--surface);'
    + 'color:var(--encre);box-shadow:var(--ombre-1)}.n-scope .s-cookies p{margin:0 0 12px}.n-scope .s-cookies__choix{display:flex;gap:8px}'
    + '.n-scope .s-cookies__choix .n-btn{flex:1}.n-scope .s-cookies-lien{font:inherit;color:inherit;background:none;border:0;padding:0;'
    + 'text-decoration:underline;cursor:pointer}';
  document.head.appendChild(style);
  function bandeau() {
    if (page.querySelector('.s-cookies')) return;
    var b = document.createElement('section');
    b.className = 's-cookies';
    b.setAttribute('aria-label', T.titre);
    b.innerHTML = '<p>' + T.texte + (confidentialite ? ' <a href="' + confidentialite.getAttribute('href') + '#mesure">' + T.plus + '</a>' : '') + '</p>'
      + '<div class="s-cookies__choix"><button type="button" class="n-btn n-btn--secondaire" data-cookies="non">' + T.non + '</button>'
      + '<button type="button" class="n-btn n-btn--secondaire" data-cookies="oui">' + T.oui + '</button></div>';
    page.appendChild(b);
  }
  if (confidentialite) {
    var li = document.createElement('li');
    li.innerHTML = '<button type="button" class="s-cookies-lien" data-cookies="gerer">' + T.lien + '</button>';
    confidentialite.parentNode.parentNode.insertBefore(li, confidentialite.parentNode.nextSibling);
  }
  function decider(c) {
    var b = page.querySelector('.s-cookies');
    if (b) b.parentNode.removeChild(b);
    if (c === 'gerer') { bandeau(); return; }
    ecrire(CLE, JSON.stringify({ c: c, t: Date.now() }));
    if (c === 'oui') { charger(); return; }
    file = [];
    if (charge) gtag('consent', 'update', { analytics_storage: 'denied' });
    effacerCookies();
  }

  // ---------- Clics (capture : avant que les scripts de la page ne retirent ou ne changent l'élément) ----------
  function libelle(el) {
    return (el.getAttribute('aria-label') || el.getAttribute('title') || el.textContent || '').replace(/\s+/g, ' ').trim().slice(0, 60);
  }
  function emplacement(el) {
    if (el.closest('.maplibregl-map')) return 'carte';
    if (el.closest('.s-menu')) return 'menu';
    if (el.closest('.s-entete')) return 'entete';
    if (el.closest('.s-pied')) return 'pied';
    var parent = el.parentNode && el.parentNode.closest && el.parentNode.closest('main [id]');
    return parent ? parent.id : 'contenu';
  }
  document.addEventListener('click', function (e) {
    var t = e.target, el;
    if (!t || !t.closest) return;
    if ((el = t.closest('[data-cookies]'))) { decider(el.getAttribute('data-cookies')); return; }
    if ((el = t.closest('[data-video]'))) { suivre('video_lecture', { video: el.getAttribute('data-video'), format: el.closest('.l-video--court') ? 'court' : 'long' }); return; }
    if ((el = t.closest('[data-partager]'))) { suivre('partage', { emplacement: emplacement(el) }); return; }
    if ((el = t.closest('[data-copier]'))) { suivre('copie', { quoi: /\d\s*°/.test(el.getAttribute('data-copier')) ? 'coordonnees' : 'texte' }); return; }
    if ((el = t.closest('[data-filtre]'))) { suivre('carte_filtre', { filtre: el.getAttribute('data-filtre'), actif: el.getAttribute('aria-pressed') === 'true' ? 'non' : 'oui' }); return; }
    if ((el = t.closest('[data-fournisseur]'))) { suivre('connexion_debut', { method: el.getAttribute('data-fournisseur') }); return; }
    if ((el = t.closest('.maplibregl-marker'))) { suivre('carte_repere_clic', { repere: libelle(el) }); return; }
    if ((el = t.closest('.s-langues a[hreflang]'))) { suivre('langue_changement', { vers: el.getAttribute('hreflang') }); return; }
    if ((el = t.closest('a[href]'))) {
      var u = new URL(el.href, location.href);
      if (u.origin !== location.origin) suivre('lien_sortant', { domaine: u.hostname, emplacement: emplacement(el) });
      else suivre('lien_clic', { vers: u.pathname === location.pathname && u.hash ? u.hash : masquer(u.pathname), emplacement: emplacement(el), libelle: libelle(el) });
      return;
    }
    if ((el = t.closest('summary'))) { if (!el.parentNode.open) suivre('depliage', { libelle: libelle(el), emplacement: emplacement(el) }); return; }
    if ((el = t.closest('button, [role="button"]'))) suivre('bouton_clic', { libelle: libelle(el), emplacement: emplacement(el) });
  }, true);

  // ---------- Formulaires : début, envoi, abandon (le nom des champs, jamais leur valeur) ----------
  var FORMULAIRES = [['[action="/api/contact"]', 'contact'], ['.i-page', 'itineraire'], ['.w-proposer', 'proposer'], ['.v-avis', 'avis'], ['.k-compte', 'compte']];
  var suivis = [];
  function etatDe(form) {
    if (form.getAttribute('role') === 'search') return null;
    for (var i = 0; i < suivis.length; i++) if (suivis[i].form === form) return suivis[i];
    var nom = 'autre', bloc = null;
    for (var j = 0; j < FORMULAIRES.length && !bloc; j++) if ((bloc = form.closest(FORMULAIRES[j][0]))) nom = FORMULAIRES[j][1];
    // Plusieurs formulaires dans le même bloc (avis et suggestion) : le premier attribut data-* les distingue.
    var marque = bloc && bloc.querySelectorAll('form').length > 1 && [].filter.call(form.attributes, function (a) { return /^data-/.test(a.name); })[0];
    var x = { form: form, nom: marque ? nom + '/' + marque.name.slice(5) : nom, debut: false, envoye: false, dernier: '' };
    suivis.push(x);
    return x;
  }
  function champ(e) {
    var el = e.target, form = el && (el.form || (el.closest && el.closest('form')));
    var x = form && etatDe(form);
    if (!x) return;
    if (!x.debut) { x.debut = true; suivre('formulaire_debut', { formulaire: x.nom }); }
    x.dernier = el.name || el.id || el.getAttribute('data-reglage') || el.type || '';
  }
  document.addEventListener('focusin', champ, true);
  document.addEventListener('change', champ, true);
  document.addEventListener('submit', function (e) {
    var x = etatDe(e.target);
    if (!x) return;
    x.envoye = true;
    suivre('formulaire_envoi', { formulaire: x.nom });
  }, true);
  window.addEventListener('pagehide', function () {
    suivis.forEach(function (x) {
      if (x.debut && !x.envoye) suivre('formulaire_abandon', { formulaire: x.nom, dernier_champ: x.dernier.slice(0, 40) });
    });
    suivis = [];
  });

  // ---------- Sections vues, erreurs, 404, retour du formulaire de contact ----------
  if ('IntersectionObserver' in window) {
    var guetteur = new IntersectionObserver(function (entrees) {
      entrees.forEach(function (x) {
        if (!x.isIntersecting) return;
        guetteur.unobserve(x.target);
        suivre('section_vue', { section: x.target.id });
      });
    }, { rootMargin: '0px 0px -40% 0px' });
    [].forEach.call(page.querySelectorAll('main section[id], main .s-section[id]'), function (s) { guetteur.observe(s); });
  }
  var erreurs = 0;
  function erreur(message, fichier, ligne) {
    if (erreurs++ < 5) suivre('erreur_js', { message: String(message).slice(0, 100), fichier: fichier, ligne: ligne || 0 });
  }
  window.addEventListener('error', function (e) {
    if (e.message) erreur(e.message, (e.filename || '').split('/').pop().split('?')[0], e.lineno);
  });
  window.addEventListener('unhandledrejection', function (e) {
    erreur((e.reason && e.reason.message) || e.reason, 'promesse');
  });
  if (TYPE === '404') suivre('page_404', { page_demandee: masquer(location.pathname), origine: origine ? (origine.origin === location.origin ? masquer(origine.pathname) : origine.hostname) : '' });
  if (segments[1] === 'contact' && /^#(envoye|erreur)$/.test(location.hash)) suivre(location.hash === '#envoye' ? 'contact_envoye' : 'contact_erreur', {});

  var c = choix();
  if (c === 'oui') charger();
  else if (c === null) bandeau();
})();
