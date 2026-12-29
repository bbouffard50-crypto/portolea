/* Vue « Concurrents » : les concurrents et outils que les plaisanciers citent (groupes Facebook, messages, avis), lus et écrits
   dans data/campagne/concurrents.json (admin/concurrents.py en local ; en ligne cloudflare/concurrents.js, un commit par geste).
   Une mention : date, source, auteur en prénom + initiale, citation de 15 mots au plus, lien du fil (D028, RGPD).
   Chargé après admin.js (el, api, $). */
'use strict';
(() => {
  let R = null, courant = null; // la liste triée (les plus cités d'abord) ; l'identifiant du concurrent ouvert
  const TYPES = ['guide collaboratif', 'app de navigation', 'outil officiel', 'météo', 'autre'];
  const MODELES = ['', 'gratuit', 'gratuit avec option payante', 'payant', 'abonnement'];
  const MOTS_MAX = 15;
  const aide = t => el('p', { class: 'a-aide' }, t);
  const lien = (texte, href) => href ? el('a', { href, target: '_blank', rel: 'noopener' }, texte) : texte;
  const date = d => d ? d.split('-').reverse().join('/') : '';
  const s = n => n > 1 ? 's' : '';
  const option = (v, t) => el('option', { value: v }, t);
  const lignes = t => t.split('\n').map(x => x.trim()).filter(Boolean);
  const mots = t => t.trim().split(/\s+/).filter(Boolean).length;
  const slug = t => t.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 40);
  const site = u => u.replace(/^https?:\/\/(www\.)?/, '').replace(/\/$/, '');
  const F = id => $(`k-f-${id}`), M = id => $(`k-m-${id}`);

  function ligne(c) {
    const derniere = c.mentions[0];
    const b = el('button', { type: 'button', class: 'a-lien' }, c.nom);
    b.addEventListener('click', () => ouvrir(c.id));
    return el('tr', { class: c.id === courant ? 'a-ouvert' : '' },
      el('td', {}, el('strong', {}, b), c.url ? aide(lien(site(c.url), c.url)) : null),
      el('td', {}, c.type), el('td', {}, c.couverture.join(', ') || '—'), el('td', {}, c.modele || '—'),
      el('td', {}, String(c.mentions.length)), el('td', {}, derniere ? `${date(derniere.date)} · ${derniere.source}` : '—'),
      el('td', {}, date(c.date_maj)));
  }

  function afficher() {
    const t = $('k-type').value, z = $('k-zone').value;
    const l = R.filter(c => (!t || c.type === t) && (!z || c.couverture.includes(z)));
    $('k-corps').replaceChildren(...(l.length ? l.map(ligne) : [el('tr', {}, el('td', { colspan: '7' }, 'Aucun concurrent pour ces filtres.'))]));
    const n = R.reduce((a, c) => a + c.mentions.length, 0);
    $('k-resume').textContent = `${l.length} concurrent${s(l.length)} affiché${s(l.length)} sur ${R.length} · ${n} mention${s(n)} en tout`;
  }

  function filtres() {
    const garder = (sel, valeurs, tous) => {
      const v = sel.value;
      sel.replaceChildren(option('', tous), ...valeurs.map(x => option(x, x)));
      sel.value = valeurs.includes(v) ? v : '';
    };
    garder($('k-type'), TYPES.filter(t => R.some(c => c.type === t)), 'Tous les types');
    garder($('k-zone'), [...new Set(R.flatMap(c => c.couverture))].sort((a, b) => a.localeCompare(b, 'fr')), 'Toutes les zones');
  }

  const bloc = (t, v) => el('div', {}, el('dt', {}, t), el('dd', {}, v));
  const puces = (t, xs) => el('div', {}, el('h3', {}, t), xs.length ? el('ul', {}, ...xs.map(x => el('li', {}, x))) : aide('Rien de relevé.'));

  function mention(c, m, i) {
    const b = el('button', { type: 'button', class: 'a-lien' }, 'Modifier');
    b.addEventListener('click', () => formMention(c, i));
    return el('tr', {}, el('td', {}, m.source), el('td', {}, date(m.date)), el('td', {}, m.auteur || '—'), el('td', {}, `« ${m.citation} »`),
      el('td', {}, m.url ? lien('ouvrir le fil', m.url) : '—'), el('td', {}, b));
  }

  function ouvrir(id) {
    courant = id;
    afficher();
    const c = R.find(x => x.id === id);
    $('k-detail').hidden = !c;
    if (!c) return;
    $('k-titre').replaceChildren(c.nom, c.url ? ' · ' : '', c.url ? lien(site(c.url), c.url) : '');
    $('k-fiche').replaceChildren(
      el('dl', { class: 'a-carte__faits' }, bloc('Type', c.type), bloc('Modèle', c.modele || 'non renseigné'),
        bloc('Couverture', c.couverture.join(', ') || '—'), bloc('Mis à jour', date(c.date_maj))),
      el('div', { class: 'a-concurrent__listes' }, puces('Forces citées', c.forces), puces('Faiblesses citées', c.faiblesses)),
      el('p', {}, el('strong', {}, 'Ce que Portolea fait autrement : '), c.position_portolea || '—'));
    $('k-mentions').replaceChildren(...(c.mentions.length ? c.mentions.map((m, i) => mention(c, m, i))
      : [el('tr', {}, el('td', { colspan: '6' }, 'Aucune mention relevée pour l’instant.'))]));
    $('k-detail').scrollIntoView({ block: 'nearest' });
  }

  function recevoir(r) {
    R = r.concurrents;
    filtres();
    if (courant && R.some(c => c.id === courant)) ouvrir(courant);
    else { courant = null; afficher(); $('k-detail').hidden = true; }
  }

  async function charger() {
    $('k-message').textContent = 'Lecture de data/campagne/concurrents.json…';
    $('k-message').className = 'a-message';
    try {
      recevoir(await api('api/concurrents'));
      $('k-message').textContent = '';
    } catch (err) {
      $('k-message').textContent = err.message;
      $('k-message').className = 'a-message a-message--erreur';
    }
  }

  async function envoyer(corps, m, dialogue, id) {
    m.textContent = 'Enregistrement…';
    m.className = 'a-message';
    try {
      const r = await api('api/concurrent', corps);
      courant = id;
      recevoir(r);
      dialogue.close();
      $('k-message').textContent = 'Enregistré.';
      $('k-message').className = 'a-message a-message--ok';
    } catch (err) {
      m.textContent = err.message;
      m.className = 'a-message a-message--erreur';
    }
  }

  function formConcurrent(c) {
    $('dk-titre').textContent = c ? `Modifier ${c.nom}` : 'Nouveau concurrent';
    F('nom').value = c ? c.nom : '';
    F('id').value = c ? c.id : '';
    F('id').readOnly = !!c;
    F('url').value = c ? c.url : '';
    F('type').value = c ? c.type : TYPES[0];
    F('modele').value = c ? c.modele : '';
    F('couverture').value = c ? c.couverture.join('\n') : '';
    F('forces').value = c ? c.forces.join('\n') : '';
    F('faiblesses').value = c ? c.faiblesses.join('\n') : '';
    F('position').value = c ? c.position_portolea : '';
    F('message').textContent = '';
    $('d-concurrent').showModal();
  }

  function compter() {
    const n = mots(M('citation').value);
    M('mots').textContent = `${n} mot${s(n)} sur ${MOTS_MAX} au plus`;
    M('mots').className = n > MOTS_MAX ? 'a-aide a-message--erreur' : 'a-aide';
  }

  function formMention(c, i) {
    const m = i === undefined ? null : c.mentions[i];
    $('dkm-titre').textContent = `${m ? 'Modifier une mention' : 'Nouvelle mention'} · ${c.nom}`;
    M('date').value = m ? m.date : new Date().toISOString().slice(0, 10);
    M('source').value = m ? m.source : '';
    M('auteur').value = m ? m.auteur : '';
    M('citation').value = m ? m.citation : '';
    M('url').value = m ? m.url : '';
    M('message').textContent = '';
    compter();
    $('f-mention').dataset.id = c.id;
    $('f-mention').dataset.index = m ? String(i) : '';
    $('d-mention').showModal();
  }

  F('type').replaceChildren(...TYPES.map(t => option(t, t)));
  F('modele').replaceChildren(...MODELES.map(m => option(m, m || 'non renseigné')));
  F('nom').addEventListener('input', () => { if (!F('id').readOnly) F('id').value = slug(F('nom').value); });
  $('f-concurrent').addEventListener('submit', e => {
    e.preventDefault();
    const concurrent = { id: F('id').value.trim(), nom: F('nom').value, url: F('url').value, type: F('type').value, modele: F('modele').value,
      couverture: lignes(F('couverture').value), forces: lignes(F('forces').value), faiblesses: lignes(F('faiblesses').value),
      position_portolea: F('position').value };
    envoyer({ action: 'enregistrer', concurrent }, F('message'), $('d-concurrent'), concurrent.id);
  });
  M('citation').addEventListener('input', compter);
  $('f-mention').addEventListener('submit', e => {
    e.preventDefault();
    const f = $('f-mention');
    const mention = { date: M('date').value, source: M('source').value, auteur: M('auteur').value, citation: M('citation').value, url: M('url').value };
    envoyer({ action: 'mention', id: f.dataset.id, index: f.dataset.index === '' ? null : Number(f.dataset.index), mention },
      M('message'), $('d-mention'), f.dataset.id);
  });
  $('k-ajouter').addEventListener('click', () => formConcurrent(null));
  $('k-modifier').addEventListener('click', () => formConcurrent(R.find(c => c.id === courant)));
  $('k-mention').addEventListener('click', () => formMention(R.find(c => c.id === courant)));
  for (const id of ['k-type', 'k-zone']) $(id).addEventListener('change', () => R && afficher());
  $('k-rafraichir').addEventListener('click', charger);
  document.addEventListener('concurrents', () => { if (!R) charger(); });
})();
