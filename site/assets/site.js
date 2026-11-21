/* Nootic — commun à toutes les pages : message bref, aperçu, copier, partager. Sans dépendance. */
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

  window.nootic = { apercu: apercu, dire: dire, aller: aller };
})();
