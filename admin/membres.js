/* Vue « Membres » (D075) : comptes créés, dernière connexion, contributions, plus gros contributeurs, blocage et suppression
   (admin/membres.py, /api/membres). Chargé après admin.js (el, api, $, norm). */
'use strict';
(() => {
  let R = null;  // dernière réponse de /api/membres

  const jour = iso => new Date(iso).toLocaleDateString('fr-FR', { day: '2-digit', month: '2-digit', year: 'numeric' });
  const jours = iso => (Date.now() - new Date(iso)) / 864e5;
  const ilYa = iso => { const j = jours(iso); return j < 1 ? "aujourd'hui" : j < 2 ? 'hier' : `il y a ${Math.round(j)} j`; };
  const aide = t => el('p', { class: 'a-aide' }, t);
  const nom = m => m.pseudo || m.email || 'compte sans profil';
  const GENRES = [['avis', 'avis'], ['photos', 'photo{s}'], ['suggestions', 'suggestion{s}'], ['signalements', 'signalement{s} fait{s}'],
    ['itineraires', 'itinéraire{s}'], ['retours', 'retour{s} d’itinéraire']];
  const FILTRES = {
    actifs: m => m.derniere_connexion && jours(m.derniere_connexion) <= 30,
    dormants: m => !m.derniere_connexion || jours(m.derniere_connexion) > 90,
    contributeurs: m => m.publiees > 0,
    signales: m => m.signale > 0,
    bloques: m => m.bloque,
    sans_profil: m => !m.pseudo,
  };

  function contributions(m) {
    const td = el('td', {});
    const faits = GENRES.filter(([g]) => m.contributions[g].total);
    if (!faits.length) td.append(aide('Aucune'));
    for (const [g, libelle] of faits) {
      const c = m.contributions[g];
      td.append(el('div', {}, `${c.total} ${libelle.replace(/\{s\}/g, c.total > 1 ? 's' : '')}` + (['avis', 'photos', 'suggestions'].includes(g) ? ` (${c.publie} publié${g === 'avis' ? '' : 'e'}${c.publie > 1 ? 's' : ''})` : '')));
    }
    if (m.signale) td.append(el('span', { class: 'a-badge a-badge--archive' }, `signalé ${m.signale} fois`));
    return td;
  }

  async function agir(m, action) {
    const corps = { id: m.id, action };
    if (action === 'bloquer' && !confirm(`Bloquer ${nom(m)} ? Il ne pourra plus se connecter ; ses contributions restent en ligne.`)) return;
    if (action === 'supprimer') {
      const attendu = m.pseudo || m.email;
      corps.confirmation = prompt(`Supprimer définitivement le compte de ${nom(m)} ? Profil, listes et retours sont effacés ; ` +
        `avis, photos et suggestions restent signés « membre supprimé ». Irréversible.\n\nRetapez « ${attendu} » pour confirmer :`);
      if (corps.confirmation === null) return;
    }
    $('u-message').textContent = '…';
    try {
      await api('api/membre', corps);
      $('u-message').textContent = { bloquer: `${nom(m)} est bloqué.`, debloquer: `${nom(m)} est débloqué.`, supprimer: `Compte de ${nom(m)} supprimé.` }[action];
      await charger(true);
    } catch (err) {
      $('u-message').textContent = err.message;
    }
  }

  function ligne(m) {
    const membre = el('td', {}, el('strong', {}, nom(m)), m.pseudo ? aide(m.email) : '',
      aide([m.role, m.fournisseur, m.langue].filter(Boolean).join(' · ')));
    if (m.bloque) membre.append(el('span', { class: 'a-badge a-badge--archive' }, 'Bloqué'));
    const connexion = el('td', {}, m.derniere_connexion ? jour(m.derniere_connexion) : 'Jamais',
      m.derniere_connexion ? aide(ilYa(m.derniere_connexion)) : '');
    const equipe = ['moderateur', 'editeur', 'admin'].includes(m.role);
    const actions = el('td', {});
    if (m.bloque) actions.append(el('button', { type: 'button', class: 'a-bouton' }, 'Débloquer'));
    else if (!equipe) actions.append(el('button', { type: 'button', class: 'a-bouton' }, 'Bloquer'));
    if (!equipe) actions.append(' ', el('button', { type: 'button', class: 'a-bouton' }, 'Supprimer'));
    else actions.append(aide('Compte de l’équipe'));
    for (const b of actions.querySelectorAll('button')) {
      b.addEventListener('click', () => agir(m, { Bloquer: 'bloquer', Débloquer: 'debloquer', Supprimer: 'supprimer' }[b.textContent]));
    }
    return el('tr', { class: m.bloque ? 'a-bloque' : '' }, membre, el('td', {}, m.cree_le ? jour(m.cree_le) : ''), connexion, contributions(m), actions);
  }

  function afficher() {
    const q = norm($('u-q').value), f = FILTRES[$('u-filtre').value], tri = $('u-tri').value;
    let liste = R.membres.filter(m => (!f || f(m)) && (!q || norm(`${m.pseudo} ${m.email}`).includes(q)));
    liste = liste.slice().sort((a, b) => tri === 'publiees' ? b.publiees - a.publiees : String(b[tri] || '').localeCompare(String(a[tri] || '')));
    $('u-corps').replaceChildren(...liste.map(ligne));
    $('u-resume').textContent = `${liste.length} membre${liste.length > 1 ? 's' : ''} affiché${liste.length > 1 ? 's' : ''}`;
  }

  async function charger(garderMessage) {
    if (!garderMessage) $('u-message').textContent = 'Lecture des comptes…';
    try {
      R = await api('api/membres');
      const c = R.chiffres;
      $('u-chiffres').replaceChildren(...[[c.total, 'compte{s}'], [c.crees_7j, 'créé{s} en 7 jours'], [c.crees_30j, 'créé{s} en 30 jours'],
        [c.actifs_30j, 'connecté{s} en 30 jours'], [c.contributeurs, 'contributeur{s}'], [c.bloques, 'bloqué{s}'], [c.sans_profil, 'sans profil']]
        .map(([n, t]) => el('li', {}, el('strong', {}, String(n)), t.replace(/\{s\}/g, n > 1 ? 's' : ''))));
      const top = R.membres.filter(m => m.publiees).sort((a, b) => b.publiees - a.publiees).slice(0, 10);
      $('u-top').replaceChildren(...(top.length ? top.map(m => el('li', {}, el('strong', {}, nom(m)), ` · ${m.publiees}` +
        ` (${m.contributions.avis.publie} avis, ${m.contributions.photos.publie} photos, ${m.contributions.suggestions.publie} suggestions)`))
        : [aide('Aucune contribution publiée pour l’instant.')]));
      const max = Math.max(1, ...R.par_mois.map(x => x[1]));
      $('u-mois').replaceChildren(...R.par_mois.map(([mois, n]) => el('li', {}, el('span', {}, mois.split('-').reverse().join('/')),
        el('span', { style: `width:${Math.max(2, 100 * n / max)}%` }), el('span', {}, String(n)))));
      if (!garderMessage) $('u-message').textContent = R.manques.length ? `Non lus (droit manquant) : ${R.manques.join(', ')}.` : '';
      afficher();
    } catch (err) {
      $('u-message').textContent = err.message;
    }
  }

  document.addEventListener('membres', () => { if (!R) charger(); });
  $('u-rafraichir').addEventListener('click', () => charger());
  for (const id of ['u-filtre', 'u-tri']) $(id).addEventListener('change', () => R && afficher());
  $('u-q').addEventListener('input', () => R && afficher());
})();
