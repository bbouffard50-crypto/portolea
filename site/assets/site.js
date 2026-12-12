/* Portolea — commun à toutes les pages : message bref, aperçu, copier, partager. Sans dépendance. */
(function () {
  'use strict';
  var page = document.querySelector('.s-page');
  if (!page) return;
  page.classList.add('js');

  var apercu = page.hasAttribute('data-apercu');
  var message = page.querySelector('.s-message');
  var minuterie;

  function dire(texte) {
    message.textContent = texte;
    message.hidden = false;
    clearTimeout(minuterie);
    minuterie = setTimeout(function () { message.hidden = true; }, 4500);
  }
  function expliquer(url) {
    if (url.indexOf('/go/') === 0) return 'Lien affilié : le programme partenaire reste à choisir.';
    return 'Cette page reste à construire : ' + url;
  }
  function aller(url) {
    if (apercu) dire(expliquer(url));
    else window.location.href = url;
  }
  function copier(texte, reussite) {
    var echec = function () { dire('Copie impossible : sélectionnez le texte à la main.'); };
    if (!navigator.clipboard || !navigator.clipboard.writeText) { echec(); return; }
    navigator.clipboard.writeText(texte).then(function () { dire(reussite); }, echec);
  }

  page.addEventListener('click', function (e) {
    // Aperçu : les pages liées n'existent pas encore (celles qui ont un aperçu y mènent par un lien relatif).
    var lien = apercu && e.target.closest('a[href^="/"]');
    if (lien) { e.preventDefault(); dire(expliquer(lien.getAttribute('href'))); return; }

    var bouton = e.target.closest('[data-copier]');
    if (bouton) { copier(bouton.getAttribute('data-copier'), 'Copié : ' + bouton.getAttribute('data-copier')); return; }

    if (e.target.closest('[data-partager]')) {
      if (navigator.share) {
        navigator.share({ title: document.title, url: location.href }).catch(function () {});
      } else {
        copier(location.href, 'Lien de la page copié.');
      }
    }
  });

  // Membre connecté (D038, compte.js garde la session) : l'en-tête mène à l'espace plutôt qu'à la connexion. Le lien « Mon
  // espace » est dans la page (caché), donc traduit avec elle (D043).
  // Rappelé par la page itinéraire au retour du fournisseur : la session y arrive après ce premier passage (D097).
  var entete = page.querySelector('.s-entete__actions');
  function enteteMembre() {
    var connecte = false;
    try { connecte = !!localStorage.getItem('portolea.session'); } catch (e) { /* stockage refusé */ }
    if (!entete || !connecte) return;
    var connexion = entete.querySelector('a[href$="/compte/connexion/"]'), inscription = entete.querySelector('a[href$="/compte/inscription/"]');
    var espace = entete.querySelector('a[data-membre]');
    if (connexion && espace) { connexion.remove(); espace.hidden = false; }
    if (inscription) inscription.remove();
  }
  enteteMembre();

  // Formulaire envoyé une seule fois : sans ce verrou, chaque clic pendant le chargement envoyait un message de plus (03/12).
  page.querySelectorAll('form[data-une-fois]').forEach(function (f) {
    f.addEventListener('submit', function (e) {
      if (f.dataset.envoi) { e.preventDefault(); return; }
      f.dataset.envoi = '1';
      f.querySelectorAll('[type=submit]').forEach(function (b) { b.disabled = true; b.setAttribute('aria-busy', 'true'); });
    });
  });

  // suivre(nom, params) : un événement de mesure d’audience (D078), remplacé par mesure.js ; sans lui, rien ne part.
  window.portolea = { apercu: apercu, dire: dire, aller: aller, enteteMembre: enteteMembre, suivre: function () {} };
})();
