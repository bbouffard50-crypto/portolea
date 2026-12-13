/* Portolea — enregistrer un itinéraire et l'envoyer par un lien privé (D048, docs/COMPTE-ENTREPRISE.md).
   Le bouton « Enregistrer / Envoyer » du générateur (itineraire-page.js) passe le programme affiché. On garde la demande
   (pour recalculer) et une copie publique du programme : noms et positions des escales, étapes, heures, formalités.
   Puis on crée le lien /{lg}/i/{jeton}/, en mon nom ou au nom de mon entreprise. */
(function () {
  'use strict';
  var page = document.querySelector('.i-page');
  if (!page) return;
  var URL_SB = page.getAttribute('data-supabase-url'), CLE = page.getAttribute('data-supabase-cle'), CGU = page.getAttribute('data-cgu-version');
  var LANGUE = document.documentElement.lang || 'fr', CLE_SESSION = 'portolea.session';
  var LANGUES = { fr: 'Français', en: 'English', de: 'Deutsch', es: 'Español', pl: 'Polski' };
  var dire = (window.portolea && window.portolea.dire) || function (t) { window.alert(t); };
  var dialogue = null, courant = null, entreprise = null, membreId = null, flotte = [], bateauChoisi = null, modeles = [];
  var TYPES = { cata: 'Catamaran', mono: 'Voilier monocoque', moteur_lent: 'Moteur, trawler', moteur_semi: 'Moteur, vedette', moteur_rapide: 'Moteur rapide' };

  function session() { try { return JSON.parse(localStorage.getItem(CLE_SESSION)); } catch (e) { return null; } }
  function rafraichir() {
    var s = session();
    if (!s) return Promise.reject(new Error('anonyme'));
    if (s.expires_at - Date.now() / 1000 > 60) return Promise.resolve(s);
    return api('/auth/v1/token?grant_type=refresh_token', { method: 'POST', corps: { refresh_token: s.refresh_token } }, true).then(function (j) {
      s = { access_token: j.access_token, refresh_token: j.refresh_token, expires_at: Math.floor(Date.now() / 1000) + j.expires_in };
      localStorage.setItem(CLE_SESSION, JSON.stringify(s));
      return s;
    });
  }
  function delai() {  // 15 s sans réponse : l'appel échoue au lieu de tourner sans fin (anciens navigateurs : pas de délai)
    return (typeof AbortSignal !== 'undefined' && AbortSignal.timeout) ? AbortSignal.timeout(15000) : undefined;
  }
  function api(chemin, options, sansJeton) {
    options = options || {};
    var appel = function (s) {
      var h = { apikey: CLE, 'Content-Type': 'application/json' };
      if (s) h.Authorization = 'Bearer ' + s.access_token;
      if (options.prefer) h.Prefer = options.prefer;
      return fetch(URL_SB + chemin, { method: options.method || 'GET', headers: h, signal: delai(), body: options.corps === undefined ? undefined : JSON.stringify(options.corps) })
        .then(function (r) {
          return r.text().then(function (t) {
            var j = t ? JSON.parse(t) : null;
            if (!r.ok) throw new Error((j && (j.message || j.msg)) || ('Erreur ' + r.status));
            return j;
          });
        });
    };
    return sansJeton ? appel(null) : rafraichir().then(appel);
  }
  function sujet(s) { try { return JSON.parse(atob(s.access_token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/'))).sub; } catch (e) { return null; } }

  // Ce que voit le client, et rien d'autre : la page de partage ne lit que cette copie (jamais la demande).
  function copiePublique(x) {
    var p = x.programme, lieux = {}, b = x.demande.bateau || {};
    var garder = function (cle) {
      if (!cle || lieux[cle]) return;
      var l = x.lieu(cle) || {};
      lieux[cle] = { n: x.court(cle), la: l.la, lo: l.lo, u: /^\/[a-z]{2}\/[^\s"'<>]*$/.test(l.u || '') ? l.u : null, i: x.ile(l), p: x.pays(l.p) };
    };
    var jours = p.jours.map(function (f, x) {
      // Les formalités du jour où elles se font (en traversée, l'entrée a lieu à l'atterrissage : `jour` du moteur).
      var formalites = (p.formalites || []).filter(function (fo) { return fo.jour === x; });
      [f.de, f.vers, f.nuit].forEach(garder);
      formalites.forEach(function (fo) { garder(fo.lieu); });
      return { date: p.datesSupposees ? null : f.date, type: f.type, de: f.de, vers: f.vers, nuit: f.nuit || null, nuitsEnMer: f.nuitsEnMer || null,
        nm: f.etape ? f.etape.nm : null, heures: f.etape ? f.etape.heures : null, depart: f.departLocal || null, arrivee: f.arriveeLocal || null,
        trace: f.etape && f.etape.trace ? f.etape.trace.map(function (c) { return [Math.round(c[0] * 1e3) / 1e3, Math.round(c[1] * 1e3) / 1e3]; }) : null,
        formalites: formalites.map(function (fo) { return { type: fo.type, lieu: fo.lieu, bureau: fo.bureau || null }; }) };
    });
    garder(x.demande.depart);
    return { v: 1, nuits: p.nuits, nm: p.total.nm, heures: p.total.heures, mois: p.meteo ? p.meteo.mois : null, datesSupposees: !!p.datesSupposees,
      depart: x.demande.depart, retour: x.demande.retour || x.demande.depart, bateau: { type: b.type || null, longueur: b.longueur || null },
      jours: jours, lieux: lieux, bateau: ficheBateau(bateauChoisi),
      // Rendez-vous à la base (D066) : heures gelées ici ; ponton, contact et consignes, lus à jour par itineraire_partage (013).
      embarquement: x.embarquement || null,
      // Zone déconseillée, traversées sans escale : le client lit les mêmes réserves que l'auteur (textes de itineraire-page.js).
      reserves: (x.reserves || []).slice(0, 8).map(function (t) { return String(t).slice(0, 600); }) };
  }

  // La fiche du bateau envoyée au client (D055) : faits seulement, champs choisis un par un.
  function ficheBateau(b) {
    if (!b) return null;
    var f = b.fiche || {}, garde = {};
    ['largeur_m', 'cabines', 'couchettes', 'salles_eau', 'moteurs', 'eau_l', 'gasoil_l'].forEach(function (k) { if (f[k] != null) garde[k] = f[k]; });
    return { modele: b.modele, annee: b.annee || null, type: b.type, longueur_m: b.longueur_m || null, tirant_m: b.tirant_m || null, fiche: garde };
  }
  function libelleBateau(b) { return b.modele + (b.annee ? ' (' + b.annee + ')' : '') + ' · ' + (TYPES[b.type] || b.type); }

  /* ---- Bateau de ma flotte (D055) : dans le formulaire du générateur, pour les membres d'une entreprise ---- */
  function chargerFlotte() {
    if (!URL_SB || !session()) return;
    api('/rest/v1/entreprises?select=id,nom,verifiee_le,site_web,analyse_site').then(function (rows) {
      entreprise = rows && rows[0] ? rows[0] : null;
      if (!entreprise) return null;
      chargerBases();
      return api('/rest/v1/flotte?statut=eq.valide&select=id,modele,annee,type,longueur_m,tirant_m,fiche&order=modele,annee');
    }).then(function (rows) {
      if (!entreprise) return;
      flotte = rows || [];
      choixFlotte();
    }).catch(function () {});
  }
  // Bases validées de mon entreprise (D066) : le générateur (itineraire-page.js) en tire les heures et le bloc d'embarquement.
  function chargerBases() {
    api('/rest/v1/entreprise_bases?statut=eq.valide&select=ext_key,ponton,accueil_heure,prise_en_main_min,retour_heure,telephone,vhf,consignes').then(function (rows) {
      var bases = {};
      (rows || []).forEach(function (b) { bases[b.ext_key] = b; });
      document.dispatchEvent(new CustomEvent('portolea:bases', { detail: { nom: entreprise.nom, verifiee: !!entreprise.verifiee_le, bases: bases } }));
    }).catch(function () {});   // migration 013 pas encore exécutée : le générateur garde ses heures habituelles
  }
  function choixFlotte() {
    var form = page.querySelector('form[data-form]'), avant = form && form.querySelector('details.i-plus');
    if (!form || !avant || form.querySelector('[data-flotte-choix]')) return;
    var bloc = document.createElement('div');
    bloc.className = 'n-champ k-flotte-choix';
    bloc.setAttribute('data-flotte-choix', '');
    bloc.innerHTML = '<label class="n-champ__label" for="i-flotte"></label>'
      + '<select class="n-champ__saisie" id="i-flotte"><option value="" disabled selected>Sélectionner le bateau</option></select>'
      + '<p class="t-petit">Mes bateaux n’y sont pas ? <button class="n-btn n-btn--discret" type="button" data-flotte-relancer>Relancer l’analyse de mon site</button> '
      + '<a href="/' + LANGUE + '/compte/#entreprise">Gérer ma flotte</a></p>';
    bloc.querySelector('label').textContent = 'Bateau de la flotte de ' + entreprise.nom;   // nom saisi par le pro : en texte
    var select = bloc.querySelector('select');
    flotte.forEach(function (b, x) { var o = document.createElement('option'); o.value = String(x); o.textContent = libelleBateau(b); select.appendChild(o); });
    // En dernier, pour un bateau absent de la liste (fondateur, 27/11/2026) : le formulaire garde alors son type et sa longueur.
    var autre = document.createElement('option'); autre.value = 'autre'; autre.textContent = 'Autre bateau'; select.appendChild(autre);
    select.addEventListener('change', function () {
      bateauChoisi = /^\d+$/.test(select.value) ? flotte[+select.value] : null;
      if (!bateauChoisi) return;
      form.type.value = bateauChoisi.type;  // le générateur lit ces champs au calcul
      if (bateauChoisi.longueur_m) form.longueur.value = bateauChoisi.longueur_m;
      if (bateauChoisi.tirant_m) form.tirant.value = bateauChoisi.tirant_m;
      ['type', 'longueur', 'tirant'].forEach(function (n) { var c = form.querySelector('[name="' + n + '"]'); if (c) c.dispatchEvent(new Event('change', { bubbles: true })); });
    });
    bloc.querySelector('[data-flotte-relancer]').addEventListener('click', relancer);
    avant.parentNode.insertBefore(bloc, avant);
  }
  function relancer() {
    rafraichir().then(function (s) {
      return fetch('/api/flotte-analyse', { method: 'POST', headers: { Authorization: 'Bearer ' + s.access_token } });
    }).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (j) {
        if ([404, 405, 501, 503].indexOf(r.status) >= 0) return api('/rest/v1/rpc/demander_analyse_flotte', { method: 'POST', corps: {} }).then(function () { return { lance: false }; });
        if (!r.ok) throw new Error(j.message || ('Erreur ' + r.status));
        return j;
      });
    }).then(function (j) {
      dire(j.lance ? 'Analyse lancée : vos bateaux à valider apparaîtront dans « Ma flotte » dans quelques minutes.'
        : 'Analyse demandée : elle sera faite dans la nuit. Vous pouvez aussi ajouter vos bateaux à la main dans « Ma flotte ».');
    }).catch(function (e) { dire(e.message === 'anonyme' ? 'Session expirée : reconnectez-vous.' : e.message); });
  }

  function creer() {
    dialogue = document.createElement('dialog');
    dialogue.className = 'k-dialogue';
    dialogue.setAttribute('aria-labelledby', 'envoi-titre');
    var langues = Object.keys(LANGUES).map(function (lg) { return '<option value="' + lg + '" translate="no">' + LANGUES[lg] + '</option>'; }).join('');
    dialogue.innerHTML = '<form class="k-form" data-envoi novalidate>'
      + '<h2 class="t-h2" id="envoi-titre">Enregistrer et envoyer</h2>'
      + '<div class="n-champ"><label class="n-champ__label" for="envoi-nom">Titre</label><input class="n-champ__saisie" id="envoi-nom" name="titre" type="text" maxlength="120" required></div>'
      + '<fieldset class="k-groupe" data-envoi-nom hidden><legend class="t-h3">Envoyé</legend>'
      + '<label class="k-case"><input type="radio" name="au_nom" value="moi" checked> <span>En mon nom</span></label>'
      + '<label class="k-case"><input type="radio" name="au_nom" value="entreprise"> <span data-envoi-entreprise></span></label>'
      + '<p class="t-petit k-legal" data-envoi-non-verifiee hidden>Logo et couleurs repris de votre site web : ils s’afficheront sur le lien '
      + 'une fois votre adresse professionnelle vérifiée, dans « Mon entreprise ».</p></fieldset>'
      // Première personnalisation, ici et non à l'inscription (fondateur, 12/12/2026) : à la main, ou depuis le site web.
      + '<div class="k-groupe" data-envoi-marque hidden>'
      + '<label class="k-case"><input type="checkbox" name="marque"> <span>Personnaliser cet itinéraire : mon nom, mon logo et mon bateau en tête</span></label>'
      + '<div class="k-form" data-marque-champs hidden>'
      + '<div class="n-champ"><label class="n-champ__label" for="envoi-societe">Nom commercial</label><input class="n-champ__saisie" id="envoi-societe" name="pro_nom" type="text" maxlength="80"></div>'
      + '<div class="n-champ"><label class="n-champ__label" for="envoi-logo">Logo <span class="t-petit">(facultatif)</span></label>'
      + '<input class="k-fichier" id="envoi-logo" name="logo" type="file" accept="image/png,image/webp"><p class="t-petit k-legal">PNG ou WebP, allégé dans votre navigateur.</p></div>'
      + '<div class="n-champ"><label class="n-champ__label" for="envoi-modele">Bateau <span class="t-petit">(facultatif)</span></label>'
      + '<input class="n-champ__saisie" id="envoi-modele" name="modele" type="text" maxlength="80" list="envoi-modeles" autocomplete="off"><datalist id="envoi-modeles"></datalist>'
      + '<p class="t-petit k-legal">Un modèle de la liste apporte sa fiche technique en tête du dossier.</p></div>'
      + '<div class="n-champ"><label class="n-champ__label" for="envoi-site">Site web <span class="t-petit">(facultatif)</span></label>'
      + '<input class="n-champ__saisie" id="envoi-site" name="pro_site" type="url" maxlength="200" placeholder="https://www.exemple.com" inputmode="url">'
      + '<p class="t-petit k-legal">Plus rapide : Portolea peut y relever votre logo, vos couleurs et vos bateaux à votre place.</p></div>'
      + '<label class="k-case" data-marque-accord hidden><input type="checkbox" name="pro_analyse"> <span>J’autorise Portolea à lire les pages publiques de mon site web. '
      + 'Ce qu’il y relève m’attendra dans « Mon entreprise » : rien ne s’affiche sans ma validation ni avant la vérification de mon adresse professionnelle.</span></label>'
      + '</div></div>'
      + '<div class="n-champ" data-envoi-bateau hidden><label class="n-champ__label" for="envoi-bateau">Bateau du dossier</label>'
      + '<select class="n-champ__saisie" id="envoi-bateau" name="bateau"></select>'
      + '<p class="t-petit k-legal">Sa fiche (modèle, année, dimensions, cabines) s’affiche en tête du dossier envoyé.</p></div>'
      + '<div class="k-grille"><div class="n-champ"><label class="n-champ__label" for="envoi-langue">Langue du client</label>'
      + '<select class="n-champ__saisie" id="envoi-langue" name="langue">' + langues + '</select></div>'
      + '<div class="n-champ"><label class="n-champ__label" for="envoi-expire">Le lien expire</label><select class="n-champ__saisie" id="envoi-expire" name="expire">'
      + '<option value="30">dans 30 jours</option><option value="90" selected>dans 3 mois</option><option value="365">dans un an</option><option value="0">jamais</option></select></div></div>'
      + '<div class="n-champ"><label class="n-champ__label" for="envoi-message">Mot au client <span class="t-petit">(facultatif)</span></label>'
      + '<textarea class="n-champ__saisie k-zone" id="envoi-message" name="message" maxlength="1000" rows="3"></textarea></div>'
      + '<p class="n-alerte n-alerte--danger k-erreur" role="alert" hidden></p>'
      + '<div class="k-actions"><button class="n-btn n-btn--primaire" type="submit">Enregistrer et créer le lien</button>'
      + '<button class="n-btn n-btn--discret" type="button" data-fermer>Annuler</button></div></form>'
      + '<div class="k-form" data-envoi-fait hidden><h2 class="t-h2">Lien prêt</h2>'
      + '<p>Votre client l’ouvre sans compte et lit le premier jour en entier ; un compte gratuit lui ouvre la suite, le PDF et le GPX. « Révoquer », dans Mes itinéraires, le coupe aussitôt.</p>'
      + '<div class="k-ligne"><input class="n-champ__saisie" type="text" readonly aria-label="Lien de l’itinéraire" data-envoi-lien>'
      + '<button class="n-btn n-btn--secondaire" type="button" data-copier>Copier</button></div>'
      + '<div class="k-actions"><a class="n-btn n-btn--secondaire" data-envoi-ouvrir target="_blank" rel="noopener">Ouvrir</a>'
      + '<a class="n-btn n-btn--secondaire" data-envoi-courriel>Envoyer par e-mail</a>'
      + '<a class="n-btn n-btn--discret" href="/' + LANGUE + '/compte/#itineraires">Mes itinéraires</a>'
      + '<button class="n-btn n-btn--discret" type="button" data-fermer>Fermer</button></div></div>';
    page.appendChild(dialogue);   // dans la page : la fenêtre garde la police du site
    dialogue.addEventListener('click', function (e) {
      if (e.target.closest('[data-fermer]')) dialogue.close();
      else if (e.target.closest('[data-copier]')) {
        var lien = dialogue.querySelector('[data-envoi-lien]').value;
        (navigator.clipboard ? navigator.clipboard.writeText(lien) : Promise.reject()).then(function () { dire('Lien copié.'); }, function () { window.prompt('Copiez le lien :', lien); });
      }
    });
    dialogue.querySelector('form').addEventListener('submit', function (e) { e.preventDefault(); enregistrer(e.target); });
    dialogue.addEventListener('change', function (e) { if (e.target.name === 'marque') choisirMarque(e.target.checked); });
    dialogue.addEventListener('input', function (e) { if (e.target.name === 'pro_site') dialogue.querySelector('[data-marque-accord]').hidden = !e.target.value.trim(); });
  }

  function erreur(t) { var el = dialogue.querySelector('.k-erreur'); el.textContent = t || ''; el.hidden = !t; }

  function ouvrir(x) {
    if (!URL_SB) { dire('Site de test : l’enregistrement des itinéraires n’est pas encore activé.'); return; }
    var s = session();
    if (!s) { sessionStorage.setItem('portolea.retour', location.pathname); dire('Connectez-vous pour enregistrer et envoyer cet itinéraire.'); return; }
    courant = x;
    if (!dialogue) creer();
    var f = dialogue.querySelector('form');
    f.hidden = false; dialogue.querySelector('[data-envoi-fait]').hidden = true; erreur('');
    f.titre.value = x.titre || 'Ma croisière';
    f.langue.value = LANGUE;
    membreId = sujet(s);
    f.marque.checked = false; choisirMarque(false);
    api('/rest/v1/entreprises?select=*').then(function (rows) {
      entreprise = rows && rows[0] ? rows[0] : null;
      dialogue.querySelector('[data-envoi-nom]').hidden = !entreprise;
      dialogue.querySelector('[data-envoi-marque]').hidden = !!entreprise;
      if (entreprise) {
        dialogue.querySelector('[data-envoi-entreprise]').textContent = 'Au nom de ' + entreprise.nom;
        // Ce que le pro a saisi s'affiche aussitôt ; ce qui vient de son site attend la vérification (migration 022).
        dialogue.querySelector('[data-envoi-non-verifiee]').hidden = !!entreprise.verifiee_le || entreprise.marque_du_site === false;
        f.au_nom.value = 'entreprise';
      }
      var zone = dialogue.querySelector('[data-envoi-bateau]'), choix = f.bateau;
      zone.hidden = !flotte.length;
      choix.innerHTML = '<option value="">Sans fiche de bateau</option>' + flotte.map(function (b, x) {
        return '<option value="' + x + '"' + (b === bateauChoisi ? ' selected' : '') + '></option>';
      }).join('');
      flotte.forEach(function (b, x) { choix.options[x + 1].textContent = libelleBateau(b); });
    }, function () { entreprise = null; });
    dialogue.showModal();
  }

  /* ---- première personnalisation, dans la fenêtre d'envoi (fondateur, 12/12/2026) ---- */
  function choisirMarque(v) {
    dialogue.querySelector('[data-marque-champs]').hidden = !v;
    if (!v || modeles.length) return;
    fetch(page.getAttribute('data-modeles')).then(function (r) { return r.ok ? r.json() : []; }).then(function (liste) {   // catalogue de « Ma flotte »
      modeles = liste;
      var dl = dialogue.querySelector('#envoi-modeles');
      liste.forEach(function (m) { var o = document.createElement('option'); o.value = m.nom; dl.appendChild(o); });
    }).catch(function () {});
  }
  function modeleDe(nom) {
    var n = nom.toLowerCase();
    return modeles.filter(function (m) { return m.nom.toLowerCase() === n || (m.alias || []).some(function (a) { return a.toLowerCase() === n; }); })[0] || null;
  }
  // Même allègement que « Mon entreprise » (compte.js) : 600 × 240 au plus, WebP, 1 Mo.
  function preparerLogo(fichier) {
    if (!/^image\/(png|webp)$/.test(fichier.type)) return Promise.reject(new Error('Logo en PNG ou WebP seulement.'));
    if (fichier.size > 8e6) return Promise.reject(new Error('Image trop lourde : 8 Mo au plus avant allègement.'));
    return createImageBitmap(fichier).then(function (img) {
      var k = Math.min(1, 600 / img.width, 240 / img.height), c = document.createElement('canvas');
      c.width = Math.max(1, Math.round(img.width * k)); c.height = Math.max(1, Math.round(img.height * k));
      c.getContext('2d').drawImage(img, 0, 0, c.width, c.height);
      return new Promise(function (ok) { c.toBlob(ok, 'image/webp', 0.9); });
    }).then(function (b) {
      if (!b || !/^image\/(png|webp)$/.test(b.type)) throw new Error('Image illisible.');
      if (b.size > 1048576) throw new Error('Logo trop lourd même allégé : essayez une image plus simple.');
      return b;
    });
  }
  /* Crée l'entreprise, puis le logo et le bateau saisis ; si un site est indiqué : adresse, accord (preuve dans consentements) et
     réveil du robot d'analyse. Chaque pas ne se fait qu'une fois : un envoi relancé après une erreur reprend où il s'est arrêté. */
  function creerMarque(f) {
    var nom = f.pro_nom.value.trim(), site = f.pro_site.value.trim(), modele = f.modele.value.trim();
    if (!entreprise && nom.length < 2) return Promise.reject(new Error('Indiquez le nom commercial de votre entreprise (2 caractères au moins).'));
    if (site) {
      if (!/^https?:\/\//i.test(site)) site = 'https://' + site;
      if (!/^https?:\/\/[a-z0-9-]+(\.[a-z0-9-]+)+/i.test(site)) return Promise.reject(new Error('Adresse du site web non reconnue (exemple : https://www.exemple.com).'));
      if (!f.pro_analyse.checked) return Promise.reject(new Error('Cochez l’autorisation de lire votre site, ou videz le champ « Site web ».'));
    }
    var fichier = f.logo.files[0];
    return (fichier ? preparerLogo(fichier) : Promise.resolve(null)).then(function (image) {
      return (entreprise ? Promise.resolve() : api('/rest/v1/rpc/creer_entreprise', { method: 'POST', corps: { p_nom: nom } }).then(function (id) {
        entreprise = { id: id, nom: nom, verifiee_le: null };
      })).then(function () {
        if (!image || entreprise.logo_chemin) return null;
        var chemin = entreprise.id + '/logo-' + Date.now() + '.webp';
        return rafraichir().then(function (s) {
          return fetch(URL_SB + '/storage/v1/object/logos/' + chemin, { method: 'POST', body: image,
            headers: { apikey: CLE, Authorization: 'Bearer ' + s.access_token, 'Content-Type': image.type } });
        }).then(function (r) {
          if (!r.ok) throw new Error('Le logo n’a pas pu être envoyé (' + r.status + ').');
          return api('/rest/v1/entreprises?id=eq.' + entreprise.id, { method: 'PATCH', corps: { logo_chemin: chemin } });
        }).then(function () { entreprise.logo_chemin = chemin; });
      });
    }).then(function () {
      if (!site || entreprise.site_web) return null;
      return api('/rest/v1/entreprises?id=eq.' + entreprise.id, { method: 'PATCH', corps: { site_web: site, analyse_site: true } }).then(function () {
        entreprise.site_web = site;
        return api('/rest/v1/consentements', { method: 'POST', corps: { membre_id: membreId, document: 'analyse_site', version: CGU, accepte: true } });
      }).then(function () {   // la demande est en file (base) : ceci lance le robot sans attendre la nuit
        return rafraichir().then(function (s) { return fetch('/api/flotte-analyse', { method: 'POST', headers: { Authorization: 'Bearer ' + s.access_token } }); }).catch(function () {});
      });
    }).then(function () {
      if (!modele || bateauChoisi) return null;
      var m = modeleDe(modele), b = courant.demande.bateau || {};
      return api('/rest/v1/flotte', { method: 'POST', prefer: 'return=representation', corps: { entreprise_id: entreprise.id, modele: m ? m.nom : modele,
        modele_cle: m ? m.cle : null, type: m ? m.type : b.type, longueur_m: (m ? m.longueur_m : b.longueur) || null, tirant_m: (m ? m.tirant_m : b.tirant) || null,
        fiche: m && m.largeur_m ? { largeur_m: m.largeur_m } : {}, statut: 'valide' } }).then(function (rows) { bateauChoisi = rows[0]; flotte.push(bateauChoisi); });
    });
  }

  function enregistrer(f) {
    var titre = f.titre.value.trim();
    if (!titre) return erreur('Donnez un titre à l’itinéraire.');
    var choix = f.marque.checked, jours = parseInt(f.expire.value, 10), corps;
    if (f.bateau && !choix) bateauChoisi = f.bateau.value === '' ? null : flotte[+f.bateau.value];
    erreur('');
    (choix ? creerMarque(f) : Promise.resolve()).then(function () {
      var auNom = entreprise && (choix || f.au_nom.value === 'entreprise');
      corps = { auteur_id: membreId, entreprise_id: auNom ? entreprise.id : null, titre: titre, langue: f.langue.value,
        message: f.message.value.trim() || null, parametres: courant.demande, resultat: copiePublique(courant) };
      return api('/rest/v1/itineraires', { method: 'POST', corps: corps, prefer: 'return=representation' });
    }).then(function (rows) {
      return api('/rest/v1/partages', { method: 'POST', prefer: 'return=representation', corps: { itineraire_id: rows[0].id, cree_par: membreId,
        expire_le: jours ? new Date(Date.now() + jours * 864e5).toISOString() : null } });
    }).then(function (rows) {
      if (choix && f.pro_site.value.trim()) dire('Analyse de votre site lancée : logo, couleurs et bateaux à valider vous attendront dans « Mon entreprise ».');
      var lien = location.origin + '/' + corps.langue + '/i/' + rows[0].jeton + '/';
      document.dispatchEvent(new CustomEvent('portolea:itineraire-enregistre'));   // signal joint à l'avis sur le programme (D065)
      f.hidden = true;
      var fait = dialogue.querySelector('[data-envoi-fait]');
      fait.hidden = false;
      fait.querySelector('[data-envoi-lien]').value = lien;
      fait.querySelector('[data-envoi-ouvrir]').href = lien;
      fait.querySelector('[data-envoi-courriel]').href = 'mailto:?subject=' + encodeURIComponent(titre) + '&body=' + encodeURIComponent('Voici votre itinéraire : ' + lien);
    }).catch(function (e) { erreur(e.message === 'anonyme' ? 'Session expirée : reconnectez-vous.' : e.message); });
  }

  window.portolea = window.portolea || {};
  window.portolea.envoyerItineraire = ouvrir;
  chargerFlotte();
})();
