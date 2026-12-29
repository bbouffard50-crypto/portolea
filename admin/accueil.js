/* Page « Aujourd'hui » (D141) : ce qui attend une décision, l'état du site, ce qui est à surveiller. Une ligne = un chiffre,
   un titre, un détail en gris, un bouton ; à zéro, la ligne est grise et sans bouton. Chaque groupe se lit sur sa propre API
   et s'affiche dès qu'elle répond : une API en erreur ne cache que sa ligne (« indisponible »).
   Chargé après admin.js (el, api, $, parCle, zones, basculer). */
'use strict';
(() => {
  const s = n => n > 1 ? 's' : '';
  const JOUR = 864e5, MAX = 3; // au plus trois exemples par détail
  const majuscule = t => t.charAt(0).toUpperCase() + t.slice(1);
  const jourMois = d => d.toLocaleDateString('fr-FR', { day: '2-digit', month: '2-digit' });
  const quand = iso => { const d = new Date(iso); return `le ${jourMois(d)} à ${d.getHours()} h ${String(d.getMinutes()).padStart(2, '0')}`; };
  const minuit = d => { const x = new Date(d); x.setHours(0, 0, 0, 0); return x.getTime(); };
  const nbJours = iso => Math.round((minuit(Date.now()) - minuit(new Date(iso))) / JOUR);
  const ilYa = iso => { const j = nbJours(iso); return j <= 0 ? 'aujourd’hui' : j === 1 ? 'hier' : j < 14 ? `il y a ${j} jours` : `il y a ${Math.floor(j / 7)} semaines`; };
  const depuis = iso => { const j = nbJours(iso); return j < 14 ? `${j} jour${s(j)}` : `${Math.floor(j / 7)} semaines`; };
  const exemples = (liste, texte, sep = ' ; ') => liste.slice(0, MAX).map(texte).join(sep) + (liste.length > MAX ? `${sep}et ${liste.length - MAX} autre${s(liste.length - MAX)}` : '');

  let lieuxApi = {}, gen = 0;
  const nomLieu = k => (lieuxApi[k] || parCle[k] || {}).nom || k || '—';
  const nomZone = k => (zones[k] || {}).nom || k;
  const cleDe = x => x.ext_key || x.place_ext_key || (x.objet === 'lieu' ? x.objet_id : null);

  // ---- Une ligne, un groupe ----
  // n = null : l'API n'a pas répondu, le détail dit pourquoi. n = 0 : gris, « Rien à traiter » (ou le détail donné), sans bouton.
  function ligne(n, titre, detail, bouton, action, principal) {
    const vide = !n;
    const li = el('li', { class: `a-jour__ligne${vide ? ' a-jour__ligne--zero' : ''}` },
      el('span', { class: 'a-jour__n' }, n === null ? '–' : String(n)),
      el('span', { class: 'a-jour__l' }, el('b', {}, titre), el('small', {}, n === null ? `Indisponible : ${detail}` : detail || (vide ? 'Rien à traiter' : ''))));
    if (!vide && bouton) {
      const b = el('button', { type: 'button', class: `a-bouton${principal ? ' a-bouton--principal' : ''}` }, bouton);
      b.addEventListener('click', action);
      li.append(b);
    }
    return li;
  }
  const attente = titre => el('li', { class: 'a-jour__ligne a-jour__ligne--zero' }, el('span', { class: 'a-jour__n' }, '…'),
    el('span', { class: 'a-jour__l' }, el('b', {}, titre), el('small', {}, 'Lecture…')));
  const groupe = (titre, ...contenu) => [el('h2', { class: 'a-jour__titre' }, titre), ...contenu];

  let slots = {};
  const poser = (nom, li) => { slots[nom].replaceWith(li); slots[nom] = li; };

  const versModeration = () => basculer('moderation');
  const versEcarts = () => { basculer('moderation'); $('av-ecarts').scrollIntoView({ behavior: 'smooth' }); };

  // ---- À décider : la file de modération (avis, photos, lieux proposés, signalements) et les écarts ----
  function moderation(F) {
    lieuxApi = F.lieux || {};
    const avis = F.avis || [], photos = F.photos || [], sug = F.suggestions || [], sig = F.signalements || []; // du plus ancien au plus récent
    const lieux = [...new Set(avis.map(x => nomLieu(x.ext_key)))];
    poser('avis', ligne(avis.length, 'Avis à relire',
      avis.length ? `${exemples(lieux, x => x, ', ')} · le plus ancien : ${ilYa(avis[0].cree_le)}` : '', 'Relire', versModeration, true));
    poser('photos', ligne(photos.length, `Photo${s(photos.length)} de membre${s(photos.length)} à valider`,
      exemples(photos, x => `${nomLieu(cleDe(x))} · envoyée par ${x.pseudo}`), 'Valider', versModeration, true));
    const ajouts = sug.filter(x => x.genre === 'ajout').length, n = sug.length, qui = n > 1 ? 'des membres' : 'un membre';
    poser('suggestions', ligne(n, ajouts && ajouts < n ? 'Lieux proposés et corrections de membres'
      : ajouts ? `Lieu${s(n) ? 'x' : ''} proposé${s(n)} par ${qui}` : `Correction${s(n)} proposée${s(n)} par ${qui}`,
      exemples(sug, x => `${x.genre === 'ajout' ? `${x.nom}${x.zone_ext_key ? ` (${nomZone(x.zone_ext_key)})` : ''}` : nomLieu(cleDe(x))} · par ${x.pseudo}`),
      'Voir', versModeration, true));
    poser('signalements', ligne(sig.length, `Signalement${s(sig.length)}`,
      exemples(sig, x => `${nomLieu(cleDe(x))} · par ${x.pseudo}`), 'Traiter', versModeration, true));
  }
  const indisponibles = (noms, titres, err) => noms.forEach((nom, i) => poser(nom, ligne(null, titres[i], err.message)));

  function ecarts(liste) {
    const n = liste.length;
    poser('ecarts', ligne(n, `Avis qui contredi${n > 1 ? 'sent' : 't'} une fiche`,
      exemples(liste, x => `${nomLieu(x.k)} : ${x.type === 'etoiles' ? `les avis donnent ${x.avis}, la fiche ${x.fiche}`
        : `${x.n} avis ${x.n > 1 ? 'disent' : 'dit'} « ${x.avis} », la fiche dit « ${x.fiche} »`}`), 'Arbitrer', versEcarts));
  }

  // ---- Le site : ce qui attend portolea.com, la dernière recette, et le bouton quand rien ne bloque ----
  function publier() { // « Publier sur portolea.com » de l'écran Publier, dès qu'il a relu GitHub (il demande confirmation)
    basculer('publications');
    const fin = Date.now() + 60000;
    (function cliquer() { const b = $('p-promouvoir'); if (!b.disabled) b.click(); else if (Date.now() < fin) setTimeout(cliquer, 300); })();
  }
  function site(p) {
    const n = p.prod.en_attente.length, r = p.recette, c = p.prod.commit;
    const dateRecette = r && (r.fichier.match(/(\d{4})-(\d{2})-(\d{2})/) || []);
    const texte = el('div', {}, el('p', {}, ...(n ? [el('b', {}, `${n} changement${s(n)}`), ` ${n > 1 ? 'sont' : 'est'} sur le site d’essai et pas encore sur portolea.com.`]
      : ['Tout ce qui est sur le site d’essai est sur portolea.com.'])));
    const etat = el('p', { class: 'a-aide' }, 'Vérification automatique' + (dateRecette && dateRecette[0] ? ` du ${dateRecette[3]}/${dateRecette[2]}` : '') + ' : ');
    etat.append(r ? el('span', { class: r.verdict === 'VERT' ? 'a-jour__ok' : 'a-jour__ko' }, r.verdict === 'VERT' ? 'verte' : 'rouge') : 'pas faite');
    etat.append(`. portolea.com est à la version ${c ? `du ${quand(c.date).slice(3)}` : p.prod.publie_le ? `publiée ${quand(p.prod.publie_le)}` : 'inconnue'}.`);
    texte.append(etat);
    if (n && p.blocages.length) texte.append(...p.blocages.map(b => el('p', { class: 'a-aide a-jour__ko' }, b)));
    const voir = el('button', { type: 'button', class: 'a-bouton' }, 'Voir');
    voir.addEventListener('click', () => basculer('publications'));
    const actions = el('div', { class: 'a-jour__actions' }, voir);
    if (n && !p.blocages.length) {
      const b = el('button', { type: 'button', class: 'a-bouton a-bouton--principal' }, 'Publier sur portolea.com');
      b.addEventListener('click', publier);
      actions.append(b);
    }
    return el('div', { class: 'a-jour__site' }, texte, actions);
  }
  const siteIndisponible = err => el('div', { class: 'a-jour__site a-jour__site--zero' }, el('p', { class: 'a-aide' }, `État du site indisponible : ${err.message}`));

  // ---- À surveiller : sources en retard, annuaires à faire, campagne du jour ----
  function sources(liste) {
    const retard = x => x.planif && x.planif.actif && (!x.dernier || nbJours(x.dernier) > 7);
    const echec = x => x.executions.length && x.executions[0].code !== 0;
    const mal = liste.filter(x => retard(x) || echec(x)), n = mal.length;
    poser('sources', ligne(n, `Site${s(n)} source${s(n)} en retard ou en erreur`,
      exemples(mal, x => `${x.nom} — ${echec(x) ? 'dernier passage en échec' : x.dernier ? `pas relu depuis ${depuis(x.dernier)}` : 'jamais relu'}`),
      'Voir', () => basculer('sources')));
  }
  function annuaires(g) {
    const toi = (g.a_faire || []).filter(x => x.qui === 'toi'), n = toi.length;
    poser('annuaires', ligne(n, `Annuaire${s(n)} à faire de ton côté`,
      exemples(toi, x => x.prochaine_action ? `${x.annuaire} (${x.prochaine_action})` : x.annuaire), 'Voir', () => basculer('annuaires')));
  }
  function campagne(r) {
    const jour = (r.prochains || []).filter(x => nbJours(x.quand) === 0), n = jour.length;
    const premiers = jour.filter(x => x.rang === 1).length, relances = n - premiers;
    const repondu = (r.contacts || []).filter(x => x.repondu), rep = repondu.length;
    const reponses = `${rep} réponse${s(rep)} reçue${s(rep)}${rep ? ` (${exemples(repondu, x => x.org)})` : ''}`;
    poser('campagne', ligne(n, `Envoi${s(n)} de la campagne aujourd’hui`,
      n ? `${premiers} premier${s(premiers)} message${s(premiers)}, ${relances} relance${s(relances)} · ${reponses}` : `Aucun envoi prévu aujourd’hui · ${reponses}`,
      'Voir', () => basculer('campagnes')));
  }

  // Photos que tu as envoyées, en cours de publication : pas d'API en lecture (le Worker ne fait que déposer dans
  // data/admin/photos-attente/) ; la ligne attend un compteur côté serveur.
  // Concurrents (D140) : les mentions des 30 derniers jours, par outil cité
  function concurrents(l) {
    const recents = l.map(c => ({ nom: c.nom, n: c.mentions.filter(m => nbJours(m.date) <= 30).length })).filter(c => c.n);
    const n = recents.reduce((a, c) => a + c.n, 0);
    poser('concurrents', ligne(n, `Mention${s(n)} de concurrents ces 30 derniers jours`,
      n ? exemples(recents, c => `${c.nom} (${c.n})`, ', ') : `Aucune mention récente · ${l.length} outil${s(l.length)} suivi${s(l.length)}`,
      'Voir', () => basculer('concurrents')));
  }

  // Retours reçus hors du site (D143) : ceux qui attendent une réponse ou une suite
  function retours(l) {
    const ouverts = l.filter(r => r.reponse === 'a_repondre' || r.suite === 'a_traiter' || r.suite === 'en_cours'), n = ouverts.length;
    const rep = ouverts.filter(r => r.reponse === 'a_repondre').length;
    poser('retours', ligne(n, `Retour${s(n)} reçu${s(n)} à répondre ou à traiter`,
      n ? `${rep} à répondre · ${exemples(ouverts, r => [r.auteur, r.origine].filter(Boolean).join(', ') || 'auteur inconnu')}`
        : `Rien en attente · ${l.length} retour${s(l.length)} dans l’historique`, 'Voir', () => basculer('retours')));
  }

  function charger() {
    const g = ++gen, garde = f => r => { if (g === gen) f(r); };
    $('ac-message').textContent = '';
    slots = {};
    const TITRES = { avis: 'Avis à relire', photos: 'Photos de membres à valider', suggestions: 'Lieux proposés et corrections de membres',
      signalements: 'Signalements', ecarts: 'Avis qui contredisent une fiche', sources: 'Sites sources en retard ou en erreur',
      annuaires: 'Annuaires à faire de ton côté', campagne: 'Envois de la campagne aujourd’hui',
      concurrents: 'Mentions de concurrents ces 30 derniers jours', retours: 'Retours reçus à répondre ou à traiter' };
    for (const nom of Object.keys(TITRES)) slots[nom] = attente(TITRES[nom]);
    const etatSite = el('div', { class: 'a-jour__site a-jour__site--zero' }, el('p', { class: 'a-aide' }, 'Lecture de GitHub…'));
    $('ac-corps').replaceChildren(
      el('p', { class: 'a-jour__date' }, majuscule(new Date().toLocaleDateString('fr-FR', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' }))),
      ...groupe('À décider', el('ul', { class: 'a-jour__lignes' }, slots.avis, slots.photos, slots.suggestions, slots.signalements, slots.ecarts)),
      ...groupe('Le site', etatSite),
      ...groupe('À surveiller', el('ul', { class: 'a-jour__lignes' }, slots.sources, slots.annuaires, slots.campagne, slots.retours, slots.concurrents)));

    const MOD = ['avis', 'photos', 'suggestions', 'signalements'];
    api('api/moderation').then(garde(moderation), garde(err => indisponibles(MOD, MOD.map(k => TITRES[k]), err)));
    api('api/ecarts').then(garde(r => ecarts(r.ecarts)), garde(err => indisponibles(['ecarts'], [TITRES.ecarts], err)));
    api('api/publications').then(garde(p => etatSite.replaceWith(site(p))), garde(err => etatSite.replaceWith(siteIndisponible(err))));
    api('api/sources').then(garde(r => sources(r.sources)), garde(err => indisponibles(['sources'], [TITRES.sources], err)));
    api('api/annuaires').then(garde(r => annuaires(r.groupes)), garde(err => indisponibles(['annuaires'], [TITRES.annuaires], err)));
    api('api/campagnes').then(garde(campagne), garde(err => indisponibles(['campagne'], [TITRES.campagne], err)));
    api('api/retours').then(garde(r => retours(r.retours)), garde(err => indisponibles(['retours'], [TITRES.retours], err)));
    api('api/concurrents').then(garde(r => concurrents(r.concurrents)), garde(err => indisponibles(['concurrents'], [TITRES.concurrents], err)));
  }

  document.addEventListener('accueil', charger);
  charger(); // le basculer('accueil') d'admin.js part avant que ce script ne soit chargé
})();
