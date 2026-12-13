/* Vue « Campagnes » (D098) : ce que le programme d'envoi de Gmail a envoyé et va envoyer, relances comprises, et qui a
   répondu (admin/campagnes.py, /api/campagnes). Chargé après admin.js (el, api, $). */
'use strict';
(() => {
  let charge = false;

  const date = iso => new Date(iso).toLocaleString('fr-FR', { weekday: 'short', day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' });
  const aide = t => el('p', { class: 'a-aide' }, t);
  const s = n => n > 1 ? 's' : '';
  const nb = (n, mot) => `${n} ${mot}${s(n)}`;
  const etape = r => r === 1 ? 'Premier message' : `Relance ${r - 1}`;
  const ETATS = { envoye: ['Envoyé', 'modifie'], prevu: ['Prévu', 'brouillon'], en_cours: ['En cours d’envoi', 'approx'],
    annule: ['Annulé', 'archive'], manque: ['Non envoyé', 'approx'] };
  const badge = e => el('span', { class: `a-badge a-badge--${ETATS[e][1]}` }, ETATS[e][0]);

  function cellule(x) {
    if (!x) return el('td', {}, aide('—'));
    const td = el('td', {}, badge(x.etat), el('div', {}, date(x.le || x.quand)));
    if (x.etat === 'annule') td.append(aide(x.raison === 'premier message non envoyé' ? 'Le premier message n’est pas parti'
      : 'Le contact a écrit : pas de relance'));
    if (x.etat === 'manque') td.append(aide('Plus de 12 h de retard : le programme ne l’a pas envoyé'));
    return td;
  }

  function ligne(c, etapes) {
    const qui = el('td', {}, el('strong', {}, c.org), aide(c.a), aide(`« ${c.messages[0].objet} »`));
    if (c.repondu) qui.append(el('span', { class: 'a-badge a-badge--modifie' }, 'A répondu'));
    return el('tr', {}, qui, ...etapes.map(r => cellule(c.messages.find(x => x.rang === r))));
  }

  async function charger() {
    $('c-message').textContent = 'Lecture du programme d’envoi, dans votre Gmail…';
    try {
      const r = await api('api/campagnes');
      charge = true;
      const etapes = [...new Set(r.contacts.flatMap(c => c.messages.map(x => x.rang)))].sort((a, b) => a - b);
      $('c-tete').replaceChildren(el('tr', {}, el('th', {}, 'Contact'), ...etapes.map(n => el('th', {}, etape(n)))));
      $('c-corps').replaceChildren(...r.contacts.map(c => ligne(c, etapes)));
      $('c-prochains').replaceChildren(...(r.prochains.length ? r.prochains.map(x =>
        el('li', {}, `${date(x.quand)} · ${x.org} · ${etape(x.rang)}`)) : [el('li', {}, 'Rien de prévu.')]));
      const k = r.compte;
      $('c-resume').textContent = [r.actif ? 'Envoi automatique actif' : 'Envoi automatique arrêté',
        `${nb(k.envoyes, 'envoyé')}`, `${k.a_venir} à venir, dont ${nb(k.relances_a_venir, 'relance')}`,
        nb(k.repondu, 'réponse'), ...(k.annules ? [`${k.annules} relance${s(k.annules)} annulée${s(k.annules)}`] : []),
        ...(k.manques ? [`${k.manques} non envoyé${s(k.manques)}`] : [])].join(' · ');
      $('c-message').textContent = '';
    } catch (err) {
      $('c-message').textContent = err.message;
    }
  }

  document.addEventListener('campagnes', () => { if (!charge) charger(); });
  $('c-rafraichir').addEventListener('click', charger);
})();
