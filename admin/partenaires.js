/* Vue « Concurrents et partenaires » (D145) : une ligne par acteur, ce qu'il apporte, la dernière action et la prochaine
   (admin/partenaires.py, /api/partenaires ; data/campagne/concurrents-partenaires.csv). Chargé après admin.js (el, api, $, norm, dateFr). */
'use strict';
(() => {
  let A = null;

  const TYPES = { partenaire: ['Partenaire', 'modifie'], partenaire_potentiel: ['Partenaire potentiel', 'brouillon'], concurrent: ['Concurrent', 'archive'] };
  const STATUTS = { a_faire: ['À faire', 'approx'], en_attente: ['En attente', 'brouillon'], en_cours: ['En cours', 'brouillon'],
    observe: ['Observé', '0'], clos: ['Clos', '0'] };
  const aide = t => el('p', { class: 'a-aide' }, t);
  const badge = ([texte, genre]) => el('span', { class: `a-badge a-badge--${genre}` }, texte);
  const s = n => n > 1 ? 's' : '';
  const aujourdhui = () => new Date().toLocaleDateString('sv');

  function ligne(a) {
    const qui = el('td', {}, el('strong', {}, a.nom), badge(TYPES[a.type]));
    if (a.site) qui.append(el('div', {}, el('a', { class: 'a-lien', href: a.site, target: '_blank', rel: 'noopener' }, a.site.replace(/^https:\/\/(www\.)?/, ''))));
    const derniere = el('td', {}, a.derniere_date ? el('strong', {}, dateFr(a.derniere_date)) : null, el('div', {}, a.derniere_action || '—'));
    const echue = a.prochaine_date && a.prochaine_date <= aujourdhui();
    const prochaine = el('td', {}, a.prochaine_date ? el('strong', {}, `${echue ? 'Échue : ' : ''}${dateFr(a.prochaine_date)}`) : null,
      el('div', {}, a.prochaine_action || '—'));
    return el('tr', {}, qui, el('td', {}, a.apport), derniere, prochaine, el('td', {}, badge(STATUTS[a.statut])));
  }

  function afficher() {
    const q = norm($('cp-q').value), t = $('cp-type').value;
    const liste = A.filter(a => (t === 'tous' || (t === 'partenaires' ? a.type !== 'concurrent' : a.type === 'concurrent'))
      && (!q || norm(Object.values(a).join(' ')).includes(q)));
    $('cp-corps').replaceChildren(...liste.map(ligne));
    const p = A.filter(a => a.type !== 'concurrent').length, e = A.filter(a => a.statut === 'en_attente' || a.statut === 'a_faire').length;
    $('cp-resume').textContent = `${p} partenaire${s(p)} · ${A.length - p} concurrent${s(A.length - p)} · ${e} à suivre · ${liste.length} affiché${s(liste.length)}`;
  }

  async function charger() {
    $('cp-message').className = 'a-message';
    $('cp-message').textContent = 'Lecture…';
    try {
      A = (await api('api/partenaires')).acteurs;
      afficher();
      $('cp-message').textContent = '';
    } catch (err) {
      $('cp-message').className = 'a-message a-message--erreur';
      $('cp-message').textContent = err.message;
    }
  }

  document.addEventListener('partenaires', charger);
  $('cp-type').addEventListener('change', () => A && afficher());
  $('cp-q').addEventListener('input', () => A && afficher());
})();
