/* Vue « Publications » (D095) : ce que portent ce poste, dev.portolea.com et portolea.com, les constructions GitHub en
   cours, et le bouton « Mettre en production », allumé seulement quand la recette de la version de dev est verte
   (admin/publications.py, /api/publications, /api/promouvoir). Chargé après admin.js (el, api, $, E). */
'use strict';
(() => {
  let etat = null, minuteur = null;

  const quand = iso => new Date(iso).toLocaleString('fr-FR', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' });
  const duree = (debut, fin) => {
    const s = Math.max(0, Math.round(((fin ? new Date(fin) : Date.now()) - new Date(debut)) / 1000));
    return s < 60 ? `${s} s` : `${Math.floor(s / 60)} min ${String(s % 60).padStart(2, '0')}`;
  };
  const pluriel = (n, mot) => `${n} ${mot}${n > 1 ? 's' : ''}`;
  const aide = (...t) => el('p', { class: 'a-aide' }, ...t);
  const COULEUR = { 'réussi': 'modifie', 'en cours': 'brouillon', 'en file': 'brouillon', 'échec': 'archive', 'trop long': 'archive' };
  const badge = (texte, couleur) => el('span', { class: `a-badge a-badge--${couleur || COULEUR[texte] || 'approx'}` }, texte);
  const version = c => c ? [el('strong', {}, c.court), ` ${c.titre}`] : ['Inconnue'];
  const actif = x => x.etat === 'en cours' || x.etat === 'en file';
  const liste = (titre, commits) => !commits.length ? null :
    el('details', {}, el('summary', {}, titre), el('ul', {}, ...commits.map(c => el('li', {}, ...version(c)))));

  function poste(titre, p, lignes, cible) {
    const enCours = cible && (etat.executions || []).find(x => actif(x) && x.cible.includes(cible));
    return el('section', { class: 'a-poste' },
      el('h2', {}, titre, enCours ? badge(`${enCours.nom} : ${enCours.etat}`, 'brouillon') : null),
      el('p', {}, ...version(p.commit)),
      ...lignes,
      el('p', {}, el('a', { href: p.adresse, target: '_blank', rel: 'noopener' }, p.adresse.replace(/^https?:\/\//, ''))));
  }

  function postes() {
    const { local, dev, prod } = etat;
    const l = [];
    if (local.modifies) l.push(aide(`${pluriel(local.modifies, 'fichier')} modifié${local.modifies > 1 ? 's' : ''}, pas encore enregistré${local.modifies > 1 ? 's' : ''} dans Git`));
    if (local.a_pousser) l.push(aide(`${pluriel(local.a_pousser, 'version')} à envoyer à GitHub`));
    if (local.en_retard) l.push(aide(`${pluriel(local.en_retard, 'version')} de retard sur GitHub`));
    if (!local.en_ligne) l.push(aide(local.construit_le ? `Site construit ici le ${quand(local.construit_le)}` : 'Site pas encore construit ici'));
    const d = [aide(dev.publie_le ? `Publié le ${quand(dev.publie_le)}` : 'Jamais publié')];
    d.push(dev.en_attente.length ? liste(`${pluriel(dev.en_attente.length, 'version')} plus récente${dev.en_attente.length > 1 ? 's' : ''} pas encore sur dev`, dev.en_attente)
      : el('p', {}, badge('à jour', 'modifie')));
    const p = [aide(prod.publie_le ? `Dernière publication le ${quand(prod.publie_le)}` : 'Jamais publié')];
    p.push(prod.en_attente.length ? liste(`${pluriel(prod.en_attente.length, 'version')} sur dev pas encore en production`, prod.en_attente)
      : el('p', {}, badge('identique à dev', 'modifie')));
    $('p-postes').replaceChildren(poste(E.site.includes('localhost') ? 'Ce poste (localhost)' : 'Admin en ligne', local, l),
      poste('Dev', dev, d, 'dev'), poste('Production', prod, p, 'prod'));
  }

  function promotion() {
    const { dev, prod, recette, blocages } = etat, bloc = [];
    if (dev.commit) bloc.push(el('p', {}, 'Version qui partirait : ', ...version(dev.commit)));
    if (prod.en_attente.length) bloc.push(liste(`Ce qu'elle apporte (${pluriel(prod.en_attente.length, 'changement')})`, prod.en_attente));
    bloc.push(el('p', {}, 'Recette : ', recette ? badge(recette.verdict === 'VERT' ? 'verte' : 'rouge', recette.verdict === 'VERT' ? 'modifie' : 'archive') : badge('pas faite'),
      recette ? ` ${recette.fichier}` : ''));
    if (recette && recette.resume) bloc.push(aide(recette.resume));
    const derniere = (etat.executions || []).find(x => x.nom === 'Promouvoir en production');
    if (derniere && derniere.etapes) {
      bloc.push(el('p', {}, `Dernière mise en production (${quand(derniere.debut)}${derniere.commit ? `, version ${derniere.commit}` : ''}) : `, badge(derniere.etat), ' ',
        el('a', { href: derniere.lien, target: '_blank', rel: 'noopener' }, 'détail')));
      bloc.push(aide(derniere.etapes.map(x => `${x.nom} : ${x.etat}`).join(' · ')));
    }
    if (blocages.length) bloc.push(el('ul', {}, ...blocages.map(b => el('li', {}, b))));
    else bloc.push(aide('Prêt. Le robot de recette revérifie tout avant de publier (15 à 20 min) ; s’il trouve un défaut, rien n’est publié.'));
    $('p-promotion').replaceChildren(...bloc.filter(Boolean));
    $('p-promouvoir').disabled = blocages.length > 0;
  }

  function ligne(x) {
    return el('tr', {}, el('td', {}, el('a', { href: x.lien, target: '_blank', rel: 'noopener' }, x.nom),
      x.etapes && actif(x) ? aide(x.etapes.map(e => `${e.nom} : ${e.etat}`).join(' · ')) : null),
      el('td', {}, x.cible), el('td', {}, badge(x.etat)), el('td', {}, quand(x.debut)), el('td', {}, duree(x.debut, x.fin)),
      el('td', {}, x.commit || '—'), el('td', {}, x.par));
  }

  async function charger(force) {
    clearTimeout(minuteur);
    if (!etat) $('p-message').textContent = 'Lecture de GitHub…';
    try {
      etat = await api('api/publications' + (force ? '?force=1' : ''));
      const runs = etat.executions || [], enCours = runs.filter(actif).length;
      postes();
      promotion();
      $('p-corps').replaceChildren(...runs.map(ligne));
      $('p-resume').textContent = (enCours ? `${pluriel(enCours, 'construction')} en cours, page relue toutes les 20 s` : 'Aucune construction en cours') +
        ` · lu à ${new Date().toLocaleTimeString('fr-FR')}`;
      $('p-compte').hidden = !enCours;
      $('p-compte').textContent = enCours;
      $('p-message').className = 'a-message' + (etat.a_jour && etat.executions ? '' : ' a-message--erreur');
      $('p-message').textContent = !etat.a_jour ? 'GitHub ne répond pas : état de la dernière lecture.' :
        etat.executions ? '' : 'Constructions illisibles (commande gh absente ou non connectée) : le reste vient de Git.';
      if (enCours && !$('vue-publications').hidden) minuteur = setTimeout(charger, 20000);
    } catch (err) {
      $('p-message').className = 'a-message a-message--erreur';
      $('p-message').textContent = err.message;
    }
  }

  async function promouvoir() {
    const c = etat.dev.commit;
    if (!confirm(`Mettre en production la version ${c.court} (« ${c.titre} ») sur portolea.com ?\n\n` +
      'Le robot de recette la revérifie d’abord ; s’il trouve un défaut, rien n’est publié.')) return;
    $('p-promouvoir').disabled = true;
    try {
      await api('api/promouvoir', { sha: c.sha });
      $('p-message').className = 'a-message a-message--ok';
      $('p-message').textContent = `Mise en production de ${c.court} lancée : elle apparaît dans la liste d’ici une minute.`;
      minuteur = setTimeout(() => charger(true), 20000);
    } catch (err) {
      $('p-message').className = 'a-message a-message--erreur';
      $('p-message').textContent = err.message;
      $('p-promouvoir').disabled = false;
    }
  }

  document.addEventListener('publications', () => charger());
  $('p-rafraichir').addEventListener('click', () => charger(true));
  $('p-promouvoir').addEventListener('click', promouvoir);
})();
