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

  // Les mieux notés du monde : chaque jour, un autre mouillage du vivier de chaque bassin, du mieux noté au moins bien.
  var liste = page.querySelector('#mieux-notes .h-cartes');
  if (liste) {
    var cartes = [].slice.call(liste.children), jour = Math.floor(Date.now() / 864e5), groupes = {}, choix = [];
    cartes.forEach(function (c) { (groupes[c.dataset.b] = groupes[c.dataset.b] || []).push(c); });
    Object.keys(groupes).forEach(function (b) { var g = groupes[b]; choix.push(g[(jour + Number(b)) % g.length]); });
    choix = choix.sort(function (x, y) { return y.dataset.n - x.dataset.n; }).slice(0, 5);
    cartes.forEach(function (c) { c.hidden = choix.indexOf(c) < 0; });
    choix.forEach(function (c, i) { liste.appendChild(c); c.querySelector('.h-score__rang').textContent = i + 1; });
  }
})();
