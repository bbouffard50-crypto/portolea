/* Vue « Sources » : chaque collecte (scraping, API, agents web), son dernier passage, son bilan, les pages qu'elle nourrit et
   son prochain passage planifié (admin/sources.py, /api/sources). Chargé après admin.js (el, api, $). */
'use strict';
(() => {
  let charge = false;

  const quand = iso => new Date(iso).toLocaleString('fr-FR', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' });
  const ilYa = iso => {
    const h = (Date.now() - new Date(iso)) / 36e5;
    return h < 1 ? `il y a ${Math.max(1, Math.round(h * 60))} min` : h < 48 ? `il y a ${Math.round(h)} h` : `il y a ${Math.round(h / 24)} j`;
  };
  const taille = o => o > 1e6 ? `${(o / 1e6).toFixed(1).replace('.', ',')} Mo` : `${Math.max(1, Math.round(o / 1e3))} Ko`;
  const aide = t => el('p', { class: 'a-aide' }, t);
  const liste = (titre, elements) => !elements.length ? null :
    el('details', {}, el('summary', {}, titre), el('ul', {}, ...elements.map(x => el('li', {}, x))));
  const page = u => el('a', { href: E.site + u, target: '_blank', rel: 'noopener' }, u);  // E.site : aperçu local ou Codespaces (D081)

  function ligne(s) {
    const source = el('td', {}, el('strong', {}, s.nom), aide(`${s.fournisseur} · ${s.licence}`),
      aide(s.scripts.length ? s.scripts.map(x => `etl/${x}`).join(', ') : 'sans script (collecte à la main ou par agents)'),
      aide(`Nourrit : ${s.pages}`));

    const dernier = el('td', {});
    if (!s.dernier) dernier.append('Jamais');
    else {
      const vieux = (Date.now() - new Date(s.dernier)) / 864e5 > 7;
      dernier.append(quand(s.dernier), ' ', el('span', { class: `a-badge ${vieux ? 'a-badge--approx' : 'a-badge--modifie'}` }, ilYa(s.dernier)));
    }
    for (const e of s.executions) {
      dernier.append(aide(`${quand(e.debut)} · ${e.script} ${e.args.join(' ')} · ${e.duree_s} s · ` +
        (e.code === 0 ? `${e.fichiers} fichiers écrits` : `échec (code ${e.code})`)));
    }
    if (s.dernier && !s.executions.length) dernier.append(aide('Date des fichiers (script lancé hors etl/lancer.py)'));
    dernier.append(liste(`${s.dernier_lot.fichiers} fichier${s.dernier_lot.fichiers > 1 ? 's' : ''} du dernier passage`, s.dernier_lot.exemples) || '');

    const b = s.bilan;
    const bilan = el('td', {}, b.fichiers ? `${b.fichiers} fichier${b.fichiers > 1 ? 's' : ''}, ${taille(b.octets)}` : 'Rien en local');
    if (b.lignes_csv) bilan.append(aide(`${b.lignes_csv} lignes de CSV`));

    const impact = el('td', {});
    if (!s.impact) impact.append(aide(s.pages));
    else {
      impact.append(`${s.impact.pages} pages`);
      if (s.impact.sans_page) impact.append(aide(`${s.impact.sans_page} lieu${s.impact.sans_page > 1 ? 'x' : ''} sans page publiée`));
      if (s.impact.dernier_lot) {
        impact.append(aide(`${s.impact.dernier_lot.length} au dernier passage`));
        impact.append(liste('Voir celles du dernier passage', s.impact.dernier_lot.map(page)) || '');
      }
      impact.append(liste('Voir toutes les pages', s.impact.liste.map(page)) || '');
    }

    const prochain = el('td', {});
    const p = s.planif;
    if (!p) prochain.append(aide('À la demande (pas de planification)'));
    else if (p.actif) prochain.append(p.prochain ? quand(p.prochain) : p.quand, aide(`${p.quand} · ${p.par}`));
    else {
      prochain.append(el('span', { class: 'a-badge a-badge--approx' }, 'Non actif'), aide(`Prévu ${p.quand} · ${p.par}`));
      if (p.raison) prochain.append(aide(p.raison));
    }
    return el('tr', {}, source, dernier, bilan, impact, prochain);
  }

  async function charger() {
    $('s-message').textContent = 'Lecture des sorties…';
    try {
      const r = await api('api/sources');
      charge = true;
      $('s-corps').replaceChildren(...r.sources.map(ligne));
      const actives = r.sources.filter(s => s.planif && s.planif.actif).length;
      $('s-resume').textContent = `${r.sources.length} sources · ${actives} planifiée${actives > 1 ? 's' : ''} et active${actives > 1 ? 's' : ''}` +
        (r.depot_git ? '' : ' · aucun dépôt GitHub relié') + ` · calculé en ${r.duree_ms} ms`;
      $('s-message').textContent = '';
    } catch (err) {
      $('s-message').textContent = err.message;
    }
  }

  document.addEventListener('sources', () => { if (!charge) charger(); });
  $('s-rafraichir').addEventListener('click', charger);
})();
