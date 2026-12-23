/* Vue « Publier » (D095) : portolea.com et le site d'essai (dev.portolea.com) en deux cartes, le bloc « Publier » — bouton allumé
   seulement quand la vérification automatique de la version du site d'essai est verte — et l'historique des constructions GitHub.
   Les mots du serveur (recette, production, commit) sont traduits ici en mots du quotidien (choix du fondateur du 23/12).
   admin/publications.py, /api/publications, /api/promouvoir. Chargé après admin.js (el, api, $, E). */
'use strict';
(() => {
  let etat = null, minuteur = null;

  const deux = n => String(n).padStart(2, '0');
  const quand = (iso, lien = ', ') => { const d = new Date(iso); return `${deux(d.getDate())}/${deux(d.getMonth() + 1)}${lien}${d.getHours()} h ${deux(d.getMinutes())}`; };
  const versionDu = iso => iso ? `Version du ${quand(iso, ' à ')}` : 'Version inconnue';
  const duree = (debut, fin) => {
    const s = Math.max(0, Math.round(((fin ? new Date(fin) : Date.now()) - new Date(debut)) / 1000));
    return s < 60 ? `${s} s` : `${Math.floor(s / 60)} min ${String(s % 60).padStart(2, '0')}`;
  };
  const pluriel = (n, mot) => `${n} ${mot}${n > 1 ? 's' : ''}`;
  const aide = (...t) => el('p', { class: 'a-aide' }, ...t);
  const lien = (href, texte) => el('a', { href, target: '_blank', rel: 'noopener' }, texte);
  const COULEUR = { 'réussi': 'modifie', 'en cours': 'brouillon', 'en file': 'brouillon', 'échec': 'archive', 'trop long': 'archive' };
  const badge = (texte, couleur) => el('span', { class: `a-badge a-badge--${couleur || COULEUR[texte] || 'approx'}` }, texte);
  const actif = x => x.etat === 'en cours' || x.etat === 'en file';
  const titre = c => c && c.titre ? `« ${c.titre} »` : '';
  const local = () => E.site.includes('localhost'); // la carte « Ce poste » n'a de sens que sur le Mac
  const verification = r => !r ? badge('pas faite') : r.verdict === 'VERT' ? badge('verte', 'modifie') : badge('rouge', 'archive');
  const dateVerif = r => { const m = r && /^(\d{4})-(\d{2})-(\d{2})/.exec(r.fichier.split('/').pop()); return m ? ` (${m[3]}/${m[2]})` : ''; };

  // Les constructions GitHub et les textes du serveur, dans les mots du quotidien.
  const NOM = { 'Déployer dev': 'Mise à jour du site d’essai', 'Promouvoir en production': 'Publication sur portolea.com',
    'Publier le contenu': 'Publication du contenu sur portolea.com', 'Site de nuit': 'Construction de nuit' };
  const CIBLE = { dev: 'site d’essai', prod: 'portolea.com', 'dev et prod': 'site d’essai et portolea.com' };
  const nom = x => NOM[x.nom] || x.nom;
  const MOTS = [...Object.entries(NOM).map(([a, b]) => [new RegExp(`« ${a} »`, 'g'), `« ${b} »`]),
    [/La recette/g, 'La vérification automatique'], [/ \(aucun procès-verbal\)/g, ''], [/ \([\w.-]+\.md\)/g, ''],
    [/[Ll]a production/g, 'portolea.com'], [/mettre en production/g, 'publier'], [/dev\.portolea\.com/g, 'le site d’essai'],
    [/montre dev\b/g, 'montre le site d’essai'], [/ de dev\b/g, ' du site d’essai']];
  const mots = t => MOTS.reduce((s, [de, vers]) => s.replace(de, vers), t);

  function carte(nomCarte, p, lignes, cible) {
    const enCours = (etat.executions || []).find(x => actif(x) && x.cible.includes(cible));
    const quoi = enCours && (cible === 'prod' ? 'publication' : 'mise à jour');
    return el('section', { class: 'a-poste' },
      el('h2', {}, nomCarte, enCours ? badge(enCours.etat === 'en file' ? `${quoi} en file d’attente` : `${quoi} en cours depuis ${duree(enCours.debut)}`, 'brouillon') : null),
      ...lignes,
      el('p', {}, lien(p.adresse, p.adresse.replace(/^https?:\/\//, ''))));
  }

  function cartes() {
    const { dev, prod, recette } = etat, n = prod.en_attente.length;
    const d = [el('p', {}, versionDu(dev.publie_le), ' · ', ...(n ? [el('strong', {}, pluriel(n, 'changement')), ' en attente'] : [badge('identique à portolea.com', 'modifie')]))];
    if (dev.en_attente.length) d.push(aide(`${pluriel(dev.en_attente.length, 'version')} pas encore sur le site d’essai`));
    d.push(aide('Vérification automatique : ', verification(recette), dateVerif(recette)));
    $('p-postes').replaceChildren(
      carte('portolea.com', prod, [el('p', {}, versionDu(prod.publie_le)), aide(titre(prod.commit))], 'prod'),
      carte('Site d’essai (dev)', dev, d, 'dev'));
  }

  // Où en est la publication, en une phrase : en cours, refusée (et pourquoi), à jour, ou prête / en attente.
  function phrase(derniere) {
    const { prod, blocages } = etat, n = prod.en_attente.length;
    if (derniere && actif(derniere)) {
      const etape = (derniere.etapes || []).find(actif);
      return [el('p', {}, badge(derniere.etat), ` Publication sur portolea.com en cours depuis ${duree(derniere.debut)}`,
        etape ? ` — étape : ${etape.nom}` : '', '. Elle dure 15 à 25 min ; cette page se relit seule.')];
    }
    if (!n) return [el('p', {}, badge('à jour', 'modifie'), ' Tout ce qui est sur le site d’essai est sur portolea.com.')];
    const ok = !blocages.length;
    const r = [el('p', {}, n > 1 ? `Les ${n} changements du site d’essai ${ok ? 'peuvent' : 'attendent de'} partir sur portolea.com.`
      : `Le changement du site d’essai ${ok ? 'peut' : 'attend de'} partir sur portolea.com.`)];
    if (derniere && derniere.etat === 'échec' && prod.commit && derniere.commit !== prod.commit.court) {
      r.push(el('p', {}, badge('refusée', 'archive'), ` La dernière publication (${quand(derniere.debut)}) a été arrêtée par la vérification automatique : rien n’a été publié.`));
      if ((derniere.raisons || []).length) r.push(el('ul', {}, ...derniere.raisons.map(x => el('li', {}, mots(x)))));
      else r.push(aide('Raison : voir le lien de cette publication dans l’historique.'));
    }
    return r;
  }

  function attente(commits) { // les changements en attente, du plus récent au plus ancien, avec le verdict de leur vérification
    const sur = etat.dev.commit && etat.dev.commit.court;
    const v = { VERT: () => badge('vérification verte', 'modifie'), ROUGE: () => badge('vérification rouge', 'archive') }; // un badge neuf par ligne
    return el('details', {}, el('summary', {}, `Changements en attente (${commits.length})`),
      el('ul', {}, ...commits.map(c => el('li', {}, titre(c) || c.court, ...(c.court === sur ? [' ', badge('sur le site d’essai', 'brouillon')] : []),
        ...(c.recette !== undefined ? [' ', (v[c.recette] || (() => badge('vérification pas faite')))()] : [])))));
  }

  function publier() {
    const { prod, recette, blocages } = etat, bloc = [];
    const derniere = (etat.executions || []).find(x => x.nom === 'Promouvoir en production');
    bloc.push(...phrase(derniere));
    if (prod.en_attente.length) bloc.push(attente(prod.en_attente));
    if (prod.en_attente.length && recette && recette.resume) bloc.push(aide(mots(recette.resume)));
    if (blocages.length) bloc.push(el('ul', {}, ...blocages.map(b => el('li', {}, mots(b)))));
    else bloc.push(aide('Prêt. Le robot de vérification revérifie tout avant de publier (15 à 20 min) ; s’il trouve un défaut, rien n’est publié.'));
    $('p-promotion').replaceChildren(...bloc);
    $('p-promouvoir').disabled = blocages.length > 0;
  }

  function ligne(x) {
    return el('tr', {},
      el('td', {}, lien(x.lien, nom(x)), aide(`vers ${CIBLE[x.cible] || x.cible} · lancé ${x.par === 'à la main' ? '' : 'par '}${x.par}`, x.commit ? ` · version ${x.commit}` : '')),
      el('td', {}, badge(x.etat), x.etapes && actif(x) ? aide(x.etapes.map(e => `${e.nom} : ${e.etat}`).join(' · ')) : null),
      el('td', {}, `${quand(x.debut)} · ${duree(x.debut, x.fin)}`));
  }

  function technique() {
    const { local: l, dev, prod, recette } = etat, code = c => c ? c.court : '?', t = [];
    t.push(el('p', {}, `Codes de version : portolea.com ${code(prod.commit)} · site d’essai ${code(dev.commit)}${local() ? ` · ce poste ${code(l.commit)}` : ''}`));
    if (recette) t.push(el('p', {}, `Fichier de vérification : ${recette.fichier}`));
    if (local()) {
      if (l.modifies) t.push(aide(`${pluriel(l.modifies, 'fichier')} modifié${l.modifies > 1 ? 's' : ''} sur ce poste, pas encore enregistré${l.modifies > 1 ? 's' : ''} dans Git`));
      if (l.a_pousser) t.push(aide(`${pluriel(l.a_pousser, 'version')} de ce poste à envoyer à GitHub`));
      if (l.en_retard) t.push(aide(`Ce poste a ${pluriel(l.en_retard, 'version')} de retard sur GitHub`));
      t.push(aide(l.en_ligne ? 'Site construit ici et servi en local' : l.construit_le ? `Site construit ici le ${quand(l.construit_le)}` : 'Site pas encore construit ici',
        ...(l.adresse ? [' · ', lien(l.adresse, l.adresse.replace(/^https?:\/\//, ''))] : [])));
    }
    $('p-technique').replaceChildren(...t);
  }

  async function charger(force) {
    clearTimeout(minuteur);
    if (!etat) $('p-message').textContent = 'Lecture de GitHub…';
    try {
      etat = await api('api/publications' + (force ? '?force=1' : ''));
      const runs = etat.executions || [], enCours = runs.filter(actif).length, pastille = etat.prod.en_attente.length || enCours;
      cartes();
      publier();
      technique();
      $('p-corps').replaceChildren(...runs.map(ligne));
      $('p-resume').textContent = (enCours ? `${pluriel(enCours, 'construction')} en cours, page relue toutes les 20 s` : 'Aucune construction en cours') +
        ` · lu à ${new Date().toLocaleTimeString('fr-FR')}`;
      $('p-compte').hidden = !pastille;
      $('p-compte').textContent = pastille;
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
    if (!confirm(`Publier sur portolea.com la ${versionDu(etat.dev.publie_le).toLowerCase()} (« ${c.titre} ») ?\n\n` +
      'Le robot de vérification la revérifie d’abord ; s’il trouve un défaut, rien n’est publié.')) return;
    $('p-promouvoir').disabled = true;
    try {
      await api('api/promouvoir', { sha: c.sha });
      $('p-message').className = 'a-message a-message--ok';
      $('p-message').textContent = 'Publication lancée : elle apparaît dans l’historique d’ici une minute.';
      minuteur = setTimeout(() => charger(true), 20000);
    } catch (err) {
      $('p-message').className = 'a-message a-message--erreur';
      $('p-message').textContent = err.message;
      $('p-promouvoir').disabled = false;
    }
  }

  document.addEventListener('publications', () => charger());
  $('p-promouvoir').addEventListener('click', promouvoir);
})();
