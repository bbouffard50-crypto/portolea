/* Vue « Sources » : chaque collecte (scraping, API, agents web), son dernier passage, son bilan, les pages qu'elle nourrit et
   son prochain passage planifié (admin/sources.py, /api/sources) ; en tête, la fiabilité des fiches (etl/fiabilite.py,
   /api/fiabilite, D142) : indicateurs et fiches à vérifier d'abord. Chargé après admin.js (el, api, $, dateFr, fiab). */
'use strict';
(() => {
  let fiabilite = null, montrees = 0;  // réponse de /api/fiabilite (reçue par admin.js), lignes « à vérifier » affichées
  const PAGE = 50, NOTES = ['A', 'B', 'C', 'D'];
  const pct = (n, total) => total ? ` (${Math.round(100 * n / total)} %)` : '';
  const chiffre = (n, texte, classe) => el('li', classe ? { class: classe } : {}, el('strong', {}, String(n)), texte);

  function chiffres(i) {
    const s = i.surveillance;
    const items = [
      ...NOTES.map(n => chiffre(i.notes[n], `fiches en ${n}${pct(i.notes[n], i.fiches)}`)),
      chiffre(i.completes, `fiches avec leurs 3 sources${pct(i.completes, i.fiches)}`),
      chiffre(i.ports_site, `ports avec leur propre site sur ${i.ports}${pct(i.ports_site, i.ports)}`),
      chiffre(i.liens.confirmes, `liens confirmés (la page cite le lieu) sur ${i.liens.total} · ${i.liens.actifs} seulement actifs`),
      chiffre(i.liens.morts + i.liens.bloques, `liens morts ou bloqués à remplacer · ${i.liens.a_verifier} à vérifier`),
      chiffre(i.verifiees, `fiches vérifiées (12 mois)${pct(i.verifiees, i.fiches)}`),
      chiffre(i.jamais_verifiees, `fiches jamais vérifiées`),
      chiffre(i.attente_site, `propositions des sites en attente (mail du lundi)`),
      chiffre(i.attente_faits, `faits d’agents à relire · ${i.faits_acceptes} acceptés, ${i.faits_refuses} refusés`),
      s ? chiffre(s.pages, `pages surveillées · passage du ${dateFr(s.date)} · ${s.changements_7j} changement${s.changements_7j > 1 ? 's' : ''} sur 7 jours` +
        (s.en_retard ? ` · ${s.en_retard} en retard` : '') + (s.en_echec ? ` · ${s.en_echec} en échec` : ''))
        : chiffre('—', 'surveillance : état absent'),
    ];
    $('s-chiffres').replaceChildren(...items);
  }

  const aVerifier = fiches => fiches.filter(f => f.note !== 'A').sort((a, b) =>
    NOTES.indexOf(b.note) - NOTES.indexOf(a.note) || b.enjeu - a.enjeu || (a.verifiee_le || '').localeCompare(b.verifiee_le || '') || a.nom.localeCompare(b.nom, 'fr'));

  function ligneFiche(f) {
    const fiche = el('td', {}, el('button', { type: 'button', class: 'a-lien', 'data-k': f.k }, f.nom),
      aide(`${E.libelles[f.type] || f.type} · ${f.pays_nom}${f.publie ? '' : ' · hors du site'}`));
    const note = el('td', {}, el('span', { class: `a-badge a-badge--${f.note}` }, f.note));
    const pourquoi = el('td', {}, f.raisons.join(' · '));
    const quand = el('td', {}, f.verifiee_le ? dateFr(f.verifiee_le) : f.relue ? 'fiche relue' : 'jamais');
    const faits = el('td', {}, f.attente ? `${f.attente}${f.attente_site ? ` dont ${f.attente_site} du site` : ''}` : '');
    return el('tr', {}, fiche, note, pourquoi, quand, faits);
  }

  function afficherFiabilite() {
    if (!fiabilite) return;
    chiffres(fiabilite.indicateurs);
    const liste = aVerifier(fiabilite.fiches);
    montrees = Math.min(liste.length, Math.max(montrees, PAGE));
    $('s-verifier').replaceChildren(...liste.slice(0, montrees).map(ligneFiche));
    $('s-verifier-aide').textContent = `${liste.length} fiche${liste.length > 1 ? 's' : ''} hors A, les ports publiés et jamais vérifiés d’abord · ` +
      `état du ${dateFr(fiabilite.date)}`;
    $('s-verifier-plus').hidden = montrees >= liste.length;
  }

  document.addEventListener('fiabilite', e => { fiabilite = e.detail; afficherFiabilite(); });
  $('s-verifier-plus').addEventListener('click', () => { montrees += PAGE; afficherFiabilite(); });
  $('s-verifier').addEventListener('click', e => {  // ouvrir la fiche dans la vue carte (admin.js, tableaux.js)
    const b = e.target.closest('[data-k]');
    if (b && parCle[b.dataset.k]) { basculer('carte'); ouvrirLieu(parCle[b.dataset.k], true); }
  });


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

    const impact = bilan; // pages touchées, sous le bilan (un seul style de tableau : quatre colonnes)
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
    return el('tr', {}, source, dernier, bilan, prochain);
  }

  async function charger() {
    $('s-message').textContent = 'Lecture des sorties…';
    try {
      const r = await api('api/sources');
      $('s-corps').replaceChildren(...r.sources.map(ligne));
      const actives = r.sources.filter(s => s.planif && s.planif.actif).length;
      $('s-resume').textContent = `${r.sources.length} sources · ${actives} planifiée${actives > 1 ? 's' : ''} et active${actives > 1 ? 's' : ''}` +
        (r.depot_git ? '' : ' · aucun dépôt GitHub relié') + ` · calculé en ${r.duree_ms} ms`;
      $('s-message').textContent = '';
    } catch (err) {
      $('s-message').textContent = err.message;
    }
  }

  document.addEventListener('sources', charger);
})();
