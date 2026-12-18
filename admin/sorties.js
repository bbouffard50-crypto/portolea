/* Vue « Clics » (D119) : les clics des visiteurs sur « Réserver une place » et « Remplir » (clearance), par lieu et par jour,
   lus dans l'espace KV SORTIES par l'admin en ligne (cloudflare/sorties.js, /api/sorties). Chargé après admin.js (el, api, $). */
'use strict';
(() => {
  let lignes = null;
  const TYPES = { reservation: 'Réservation de place', clearance: 'Clearance' };
  const jourFr = j => new Date(`${j}T12:00:00Z`).toLocaleDateString('fr-FR', { weekday: 'short', day: '2-digit', month: '2-digit', year: 'numeric' });
  const nb = n => `${n} clic${n > 1 ? 's' : ''}`;

  function afficher() {
    const jours = Number($('o-periode').value), type = $('o-type').value;
    const depuis = jours ? new Date(Date.now() - (jours - 1) * 864e5).toISOString().slice(0, 10) : '';
    const vues = lignes.filter(l => l.jour >= depuis && (!type || l.type === type));
    const lieux = new Map(), parJour = new Map();
    for (const l of vues) {
      const k = `${l.fiche}|${l.type}|${l.domaine}`;
      const x = lieux.get(k) || lieux.set(k, { ...l, n: 0, dernier: l.jour }).get(k);
      x.n += l.n;
      if (l.jour > x.dernier) x.dernier = l.jour;
      const j = parJour.get(l.jour) || parJour.set(l.jour, { reservation: 0, clearance: 0 }).get(l.jour);
      j[l.type] = (j[l.type] || 0) + l.n;
    }
    $('o-lieux').replaceChildren(...(lieux.size ? [...lieux.values()].sort((a, b) => b.n - a.n || b.dernier.localeCompare(a.dernier)).map(x =>
      el('tr', {}, el('td', {}, x.url ? el('a', { href: `https://portolea.com${x.url}`, target: '_blank', rel: 'noopener' }, x.nom) : x.nom),
        el('td', {}, TYPES[x.type] || x.type), el('td', {}, x.domaine), el('td', {}, String(x.n)), el('td', {}, jourFr(x.dernier))))
      : [el('tr', {}, el('td', { colspan: '5' }, 'Aucun clic sur cette période.'))]));
    $('o-jours').replaceChildren(...[...parJour.entries()].sort((a, b) => b[0].localeCompare(a[0])).map(([j, t]) =>
      el('tr', {}, el('td', {}, jourFr(j)), el('td', {}, String(t.reservation)), el('td', {}, String(t.clearance)),
        el('td', {}, String(t.reservation + t.clearance)))));
    const total = t => vues.filter(l => l.type === t).reduce((s, l) => s + l.n, 0);
    $('o-resume').textContent = `${nb(total('reservation') + total('clearance'))} : ${total('reservation')} vers une réservation, `
      + `${total('clearance')} vers une clearance, sur ${lieux.size} lieu${lieux.size > 1 ? 'x' : ''}. Sans cookie : tous les visiteurs sont comptés.`;
  }

  async function charger() {
    $('o-message').textContent = 'Lecture des clics…';
    try {
      lignes = (await api('api/sorties')).lignes;
      $('o-message').textContent = '';
      afficher();
    } catch (err) {
      $('o-message').textContent = err.message;
    }
  }

  document.addEventListener('sorties', () => { if (!lignes) charger(); });
  $('o-rafraichir').addEventListener('click', charger);
  for (const id of ['o-periode', 'o-type']) $(id).addEventListener('change', () => { if (lignes) afficher(); });
})();
