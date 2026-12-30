/* Vue « Retours » (D143) : ce qu'on nous dit hors du site (groupes Facebook, réponses à nos mails, forums, YouTube), a-t-on
   répondu, et qu'a-t-on fait de l'information (admin/retours.py, /api/retours et /api/retour). Chargé après admin.js
   (el, api, $, norm, dateFr). */
'use strict';
(() => {
  let R = null, courant = null;

  const CANAUX = { facebook: 'Facebook', mail: 'Mail', forum: 'Forum', youtube: 'YouTube', site: 'Site', autre: 'Autre' };
  const NATURES = { information: ['Information', 'modifie'], critique: ['Critique', 'archive'], question: ['Question', 'brouillon'],
    encouragement: ['Encouragement', '0'], autre: ['Autre', '0'], a_classer: ['À classer', 'approx'] };
  const REPONSES = { a_repondre: ['À répondre', 'approx'], repondu: ['Répondu', 'modifie'], sans_reponse: ['Pas de réponse', '0'] };
  const SUITES = { a_traiter: ['À traiter', 'approx'], en_cours: ['En cours', 'brouillon'], utilise: ['Utilisé', 'modifie'],
    sans_suite: ['Sans suite', '0'] };
  const CHAMPS = { recu_le: 'r-recu', canal: 'r-canal', nature: 'r-nature', origine: 'r-origine', auteur: 'r-auteur', sujet: 'r-sujet',
    lien: 'r-lien', texte: 'r-texte', reponse: 'r-reponse', repondu_le: 'r-repondu', reponse_texte: 'r-reponse-texte', suite: 'r-suite',
    suite_note: 'r-suite-note' };
  const FILTRES = { ouverts: r => aRepondre(r) || aTraiter(r), a_repondre: r => aRepondre(r), a_traiter: r => aTraiter(r), tous: () => true };
  const EXTRAIT = 320;

  const aRepondre = r => r.reponse === 'a_repondre';
  const aTraiter = r => r.suite === 'a_traiter' || r.suite === 'en_cours';
  const aide = t => el('p', { class: 'a-aide' }, t);
  const badge = ([texte, genre]) => el('span', { class: `a-badge a-badge--${genre}` }, texte);
  const s = n => n > 1 ? 's' : '';
  const extrait = t => t.length > EXTRAIT ? `${t.slice(0, EXTRAIT)}…` : t;
  const aujourdhui = () => new Date().toLocaleDateString('sv'); // AAAA-MM-JJ, à l'heure du poste
  const options = (id, table) => $(id).replaceChildren(...Object.entries(table).map(([v, t]) => el('option', { value: v }, Array.isArray(t) ? t[0] : t)));

  function ligne(r) {
    const ou = el('td', {}, el('strong', {}, dateFr(r.recu_le)), aide([CANAUX[r.canal], r.origine].filter(Boolean).join(' · ')));
    if (r.sujet) ou.append(aide(`« ${r.sujet} »`));
    if (r.cle_source) ou.append(aide('Relevé sur Facebook')); // D146 : lu dans la page du post, pas saisi à la main
    if (/^https:\/\//.test(r.lien || '')) ou.append(el('a', { class: 'a-lien', href: r.lien, target: '_blank', rel: 'noopener' }, 'ouvrir'));
    const quoi = el('td', {}, badge(NATURES[r.nature]), el('strong', {}, r.auteur || 'Auteur inconnu'), el('div', {}, extrait(r.texte)));
    const reponse = el('td', {}, badge(REPONSES[r.reponse]), r.repondu_le ? `le ${dateFr(r.repondu_le)}` : null,
      r.reponse_texte ? el('div', {}, extrait(r.reponse_texte)) : null);
    const suite = el('td', {}, badge(SUITES[r.suite]), r.suite_note ? el('div', {}, extrait(r.suite_note)) : null);
    const modifier = el('button', { type: 'button', class: 'a-bouton' }, 'Modifier');
    modifier.addEventListener('click', () => ouvrir(r));
    return el('tr', {}, ou, quoi, reponse, suite, el('td', {}, modifier));
  }

  function afficher() {
    const q = norm($('r-q').value), f = FILTRES[$('r-filtre').value];
    const liste = R.filter(r => f(r) && (!q || norm(`${r.auteur} ${r.origine} ${r.sujet} ${r.texte} ${r.suite_note}`).includes(q)));
    $('r-corps').replaceChildren(...liste.map(ligne));
    const n = R.filter(aRepondre).length, t = R.filter(aTraiter).length;
    $('r-resume').textContent = `${R.length} retour${s(R.length)} · ${n} à répondre · ${t} à traiter · ${liste.length} affiché${s(liste.length)}`;
    $('r-origines').replaceChildren(...[...new Set(R.map(r => r.origine).filter(Boolean))].sort().map(o => el('option', { value: o })));
  }

  function ouvrir(r) {
    courant = r;
    const v = r || { recu_le: aujourdhui(), canal: 'facebook', nature: 'information', reponse: 'a_repondre', suite: 'a_traiter' };
    for (const [c, id] of Object.entries(CHAMPS)) $(id).value = v[c] || '';
    $('r-titre').textContent = r ? `Retour de ${r.auteur || 'auteur inconnu'}` : 'Nouveau retour';
    $('r-supprimer').hidden = !r;
    $('r-form').hidden = false;
    $('r-form').scrollIntoView({ block: 'start' });
    $(r ? 'r-reponse' : 'r-texte').focus();
  }

  const fermer = () => { $('r-form').hidden = true; courant = null; };

  async function envoyer(corps, fait) {
    $('r-message').className = 'a-message';
    $('r-message').textContent = 'Enregistrement…';
    try {
      const rep = await api('api/retour', corps);
      R = R.filter(r => r.id !== corps.id);
      if (rep.retour) R.push(rep.retour);
      R.sort((a, b) => (b.recu_le + b.cree_le).localeCompare(a.recu_le + a.cree_le));
      fermer();
      afficher();
      $('r-message').className = 'a-message a-message--ok';
      $('r-message').textContent = fait;
    } catch (err) {
      $('r-message').className = 'a-message a-message--erreur';
      $('r-message').textContent = err.message;
    }
  }

  async function charger() {
    $('r-message').className = 'a-message';
    $('r-message').textContent = 'Lecture des retours…';
    try {
      R = (await api('api/retours')).retours;
      afficher();
      $('r-message').textContent = '';
    } catch (err) {
      $('r-message').textContent = err.message;
    }
  }

  options('r-canal', CANAUX);
  options('r-nature', NATURES);
  options('r-reponse', REPONSES);
  options('r-suite', SUITES);
  document.addEventListener('retours', () => { if (!R || $('r-form').hidden) charger(); }); // pas pendant une saisie
  $('r-filtre').addEventListener('change', () => R && afficher());
  $('r-q').addEventListener('input', () => R && afficher());
  $('r-ajouter').addEventListener('click', () => R && ouvrir(null));
  $('r-annuler').addEventListener('click', fermer);
  $('r-form').addEventListener('submit', ev => {
    ev.preventDefault();
    const corps = Object.fromEntries(Object.entries(CHAMPS).map(([c, id]) => [c, $(id).value]));
    if (courant) corps.id = courant.id;
    envoyer(corps, 'Retour enregistré.');
  });
  $('r-supprimer').addEventListener('click', () => {
    if (confirm('Supprimer ce retour ? Il disparaît de l’historique.')) envoyer({ id: courant.id, supprimer: true }, 'Retour supprimé.');
  });
})();
