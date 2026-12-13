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

  // Où en est la file de mise en production, en une phrase : en cours, refusée (et pourquoi), à jour, ou en attente.
  function file(derniere) {
    const { dev, prod } = etat, n = prod.en_attente.length;
    if (derniere && actif(derniere)) {
      const etape = (derniere.etapes || []).find(actif);
      return [el('p', {}, badge(derniere.etat), ` Mise en production${derniere.commit ? ` de ${derniere.commit}` : ''} depuis ${duree(derniere.debut)}`,
        etape ? ` — étape : ${etape.nom}` : '', '. Elle dure 15 à 25 min ; cette page se relit seule.')];
    }
    if (!n) return [el('p', {}, badge('à jour', 'modifie'), ' Tout ce qui est sur dev est en production.')];
    const r = [el('p', {}, el('strong', {}, pluriel(n, 'changement')), ` attend${n > 1 ? 'ent' : ''} la production (en ligne : ${prod.commit ? prod.commit.court : '?'}, dev : ${dev.commit ? dev.commit.court : '?'}).`)];
    if (derniere && derniere.etat === 'échec' && prod.commit && derniere.commit !== prod.commit.court) {
      r.push(el('p', {}, badge('refusée', 'archive'), ` La dernière mise en production (${derniere.commit || '?'}, ${quand(derniere.debut)}) a été arrêtée par la recette : rien n'a été publié.`));
      if ((derniere.raisons || []).length) r.push(el('ul', {}, ...derniere.raisons.map(x => el('li', {}, x))));
      else r.push(aide('Raison : voir le lien « détail » ci-dessous.'));
    }
    return r;
  }

  function attente(commits) { // la file : version par version, celle qui est sur dev et le verdict de sa recette
    const sur = etat.dev.commit && etat.dev.commit.court;
    const v = { VERT: () => badge('recette verte', 'modifie'), ROUGE: () => badge('recette rouge', 'archive') }; // un badge neuf par ligne
    return el('details', { open: commits.length <= 25 ? '' : null }, el('summary', {}, `Versions en attente, de la plus récente à la plus ancienne (${commits.length})`),
      el('ul', {}, ...commits.map(c => el('li', {}, ...version(c), ...(c.court === sur ? [' ', badge('sur dev', 'brouillon')] : []),
        ...(c.recette !== undefined ? [' ', (v[c.recette] || (() => badge('recette pas faite')))()] : [])))));
  }

  function promotion() {
    const { dev, prod, recette, blocages } = etat, bloc = [];
    const derniere = (etat.executions || []).find(x => x.nom === 'Promouvoir en production');
    bloc.push(...file(derniere));
    const rien = prod.commit && !prod.en_attente.length; // tout ce que montre dev est déjà en production
    if (dev.commit && !rien) bloc.push(el('p', {}, 'Version qui partirait : ', ...version(dev.commit)));
    if (prod.en_attente.length) bloc.push(attente(prod.en_attente));
    if (!rien) bloc.push(el('p', {}, 'Recette : ', recette ? badge(recette.verdict === 'VERT' ? 'verte' : 'rouge', recette.verdict === 'VERT' ? 'modifie' : 'archive') : badge('pas faite'),
      recette ? ` ${recette.fichier}` : ''));
    if (recette && recette.resume) bloc.push(aide(recette.resume));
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
