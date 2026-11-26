/* Portolea — accueil (D060) : recherche à suggestions dans le héros (recherche.js), puis champ de l'en-tête dès que le héros
   est passé, comme sur les autres pages. site.js et recherche.js d'abord. */
(function () {
  'use strict';
  var page = document.querySelector('.s-page');
  if (!page || !window.portolea || !window.portolea.recherche) return;

  var R = window.portolea.recherche;
  var q = document.getElementById('q');
  var formulaire = page.querySelector('.h-hero .h-recherche');
  if (q && formulaire) R.relier(formulaire, q);

  // L'en-tête collant reçoit le champ de recherche une fois le héros (et sa pilule) sorti de l'écran.
  var hero = page.querySelector('.h-hero');
  if (hero && 'IntersectionObserver' in window) {
    new IntersectionObserver(function (entrees) {
      page.classList.toggle('s-entete--recherche', !entrees[0].isIntersecting);
    }, { rootMargin: '-72px 0px 0px 0px' }).observe(hero);
  }
})();
