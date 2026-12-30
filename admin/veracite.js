/* Vue « Véracité » (D148) : le grade de chaque fait affiché, d'après la table des sources (site/veracite.py, /api/veracite) ;
   les fiches avec des contradictions (X), des faits de décision sans source ou des valeurs venues de sources interdites d'abord.
   Chargé après admin.js (el, api, $, parCle, basculer, ouvrirLieu). */
'use strict';
(() => {
  let charge = false, res = null, montrees = 0;
  const PAGE = 50, GRADES = ['A', 'B', 'C', 'X', '0'];
  const pct = (n, total) => total ? ` (${Math.round(100 * n / total)} %)` : '';
  const chiffre = (n, texte) => el('li', {}, el('strong', {}, String(n)), texte);
  const aide = t => el('p', { class: 'a-aide' }, t);
  const badge = g => el('span', { class: `a-badge a-badge--${g}` }, g);

  const perimetre = () => $('v-perimetre').value === 'antilles' ? res.antilles : res.indicateurs;
  const fiches = () => res.fiches.filter(f => $('v-perimetre').value !== 'antilles' || f.antilles);

  function chiffres(i) {
    $('v-chiffres').replaceChildren(
      chiffre(i.fiches, 'fiches'), chiffre(i.faits, 'faits affichés'),
      ...GRADES.map(g => chiffre(i.grades[g], `faits en ${g}${pct(i.grades[g], i.faits)}`)),
      ...GRADES.map(g => chiffre(i.decision[g], `faits de décision en ${g}`)),
      chiffre(i.x, 'contradictions à arbitrer'),
      chiffre(i.interdites, 'valeurs venues de sources interdites'));
    $('v-resume').textContent = `État du ${dateFr(res.date)} · ${i.faits} faits sur ${i.fiches} fiches · ` +
      `${Math.round(100 * (i.grades.A + i.grades.B) / (i.faits || 1))} % en A ou B · ${i.decision['0']} faits de décision sans source`;
  }

  const aArbitrer = liste => liste.filter(f => f.x.length || f.zero_decision.length || f.interdites.length).sort((a, b) =>
    b.x.length - a.x.length || b.interdites.length - a.interdites.length || b.zero_decision.length - a.zero_decision.length ||
    (b.type === 'port_marina') - (a.type === 'port_marina') || a.nom.localeCompare(b.nom, 'fr'));

  function source(s) {
    const texte = `${s.type} · ${s.valeur}${s.date ? ` · ${s.date}` : ''}`;
    return el('li', {}, s.url ? el('a', { href: s.url, target: '_blank', rel: 'noopener' }, texte) : texte);
  }

  function detail(f) {
    const td = el('td', { colspan: '10' });
    if (f.x.length) {
      td.append(el('strong', {}, 'Contradictions'));
      td.append(el('ul', {}, ...f.x.map(x => el('li', {}, `${x.champ} : la fiche dit « ${x.valeur} »` +
        (x.officiel ? `, une source officielle ou l’exploitant dit « ${x.officiel} »` : ''), el('ul', {}, ...x.sources.map(source))))));
    }
    if (f.zero_decision.length) {
      td.append(el('strong', {}, 'Faits de décision sans source'), aide(f.zero_decision.join(', ')));
    }
    if (f.interdites.length) {
      td.append(el('strong', {}, 'Valeurs venues de sources interdites (à remplacer ou effacer)'));
      td.append(el('ul', {}, ...f.interdites.map(i => el('li', {}, `${i.champ} = ${i.valeur} · ${i.domaine}`))));
    }
    return el('tr', { class: 'a-veracite-detail', hidden: '' }, td);
  }

  function ligne(f) {
    const fiche = el('td', {}, el('button', { type: 'button', class: 'a-lien', 'data-k': f.k }, f.nom),
      aide(`${E.libelles[f.type] || f.type} · ${f.pays_nom}${f.publie ? '' : ' · hors du site'}`));
    const n = g => el('td', {}, f.grades[g] ? String(f.grades[g]) : '');
    const voir = el('button', { type: 'button', class: 'a-lien', 'data-detail': f.k }, 'détail');
    const tr = el('tr', {}, fiche, el('td', {}, String(f.faits)), ...GRADES.map(n),
      el('td', {}, f.zero_decision.length ? `${f.zero_decision.length} · ${f.zero_decision.slice(0, 4).join(', ')}${f.zero_decision.length > 4 ? '…' : ''}` : ''),
      el('td', {}, f.interdites.length ? String(f.interdites.length) : ''), el('td', {}, voir));
    tr.querySelectorAll('td')[5].replaceChildren(f.x.length ? badge('X') : '', f.x.length ? ` ${f.x.length}` : '');
    return [tr, detail(f)];
  }

  function afficher() {
    if (!res) return;
    chiffres(perimetre());
    const liste = aArbitrer(fiches());
    montrees = Math.min(liste.length, Math.max(montrees, PAGE));
    $('v-liste').replaceChildren(...liste.slice(0, montrees).flatMap(ligne));
    $('v-liste-aide').textContent = `${liste.length} fiche${liste.length > 1 ? 's' : ''} avec une contradiction, un fait de décision sans source ou une valeur interdite · ` +
      `les contradictions d’abord`;
    $('v-liste-plus').hidden = montrees >= liste.length;
  }

  async function charger() {
    $('v-message').textContent = 'Calcul des grades (une vingtaine de secondes)…';
    try {
      res = await api('api/veracite');
      charge = true;
      $('v-message').textContent = '';
      afficher();
    } catch (err) {
      $('v-message').textContent = /Erreur 404/.test(err.message)
        ? 'Cette vue se calcule dans l’admin local (python3 admin/serveur.py) ; l’admin en ligne ne la sert pas encore.'
        : err.message;
    }
  }

  document.addEventListener('veracite', () => { if (!charge) charger(); });
  $('v-rafraichir').addEventListener('click', charger);
  $('v-perimetre').addEventListener('change', () => { montrees = 0; afficher(); });
  $('v-liste-plus').addEventListener('click', () => { montrees += PAGE; afficher(); });
  $('v-liste').addEventListener('click', e => {
    const d = e.target.closest('[data-detail]');
    if (d) { const tr = d.closest('tr').nextElementSibling; tr.hidden = !tr.hidden; return; }
    const b = e.target.closest('[data-k]');
    if (b && parCle[b.dataset.k]) { basculer('carte'); ouvrirLieu(parCle[b.dataset.k], true); }
  });
})();
