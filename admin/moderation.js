/* Admin Portolea — file « À traiter » (D042, docs/AVIS.md §6) : avis, photos, suggestions et signalements en attente dans
   Supabase, servis par /api/moderation (clé de service côté serveur). Publier, refuser avec motif, corriger puis publier ;
   P / R au clavier, flèches entre les entrées. S'appuie sur admin.js ($, el, api, parCle, message). */
'use strict';
(function () {
  const GENRES = { avis: 'Avis', photo: 'Photo', suggestion: 'Proposition', signalement: 'Signalement' };
  const ROLES = { membre: 'membre', confiance: 'contributeur de confiance', moderateur: 'modérateur', editeur: 'éditeur', admin: 'admin' };
  const SUGGESTION = { ajout: 'Lieu proposé par un membre', modification: 'Correction proposée', erreur: 'Erreur signalée' };
  const STATUTS = { en_relecture: 'En attente', publie: 'Publié', refuse: 'Refusé', retire: 'Retiré' };
  const ETATS = { complete: 'complète la fiche', confirme: 'confirme', ecart: 'écart léger', conflit: 'conflit' };
  const TYPES_ECART = { securite: 'Sécurité', fait: 'Fait constaté', confort: 'Confort', etoiles: 'Étoiles' };
  const note10 = n => (n === null || n === undefined ? '—' : String(Math.round(n * 10) / 10).replace('.', ','));
  let F = null, charge = false, A = null;
  const zoneMsg = () => (!$('vue-avis').hidden ? 'av' : 'm');

  const quand = iso => new Date(iso).toLocaleString('fr-FR', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
  // admin en ligne (D096) sans /api/etat : les réponses donnent elles-mêmes nom et adresse complète des lieux cités
  const lieu = k => parCle[k] || (F && F.lieux || {})[k] || (A && A.lieux || {})[k] || null;
  const lienLieu = k => {
    const x = lieu(k);
    if (!x) return el('span', {}, k || '—');
    return x.url ? el('a', { href: `${E ? E.site : ''}${x.url}`, target: '_blank', rel: 'noopener' }, x.nom) : el('span', {}, x.nom);
  };
  const etoiles = n => el('span', { class: 'a-etoiles', 'aria-label': `${n} sur 5` }, '★'.repeat(n) + '☆'.repeat(5 - n));

  function auteur(x) {
    const h = x.historique || { publie: 0, refuse: 0 };
    return el('span', { class: 'a-carte__auteur' },
      `${x.pseudo}${x.role && x.role !== 'membre' ? ` · ${ROLES[x.role] || x.role}` : ''} · ${h.publie} publié${h.publie > 1 ? 's' : ''}, ${h.refuse} refusé${h.refuse > 1 ? 's' : ''} · ${quand(x.cree_le)}`);
  }

  function faits(x) {
    const L = F.libelles, lignes = [];
    const comp = (x.comparaison || {}).criteres || {};
    for (const [c, v] of Object.entries(x.criteres || {})) {
      const k = comp[c], actuel = x.fiche && x.fiche[c];
      lignes.push([L.criteres[c] || c, L.valeurs[`${c}:${v}`] || v, k
        ? `fiche : ${k.fiche || 'non renseigné'} · ${ETATS[k.etat] || k.etat}${k.avant !== k.apres ? ` · note ${note10(k.avant)} → ${note10(k.apres)}` : ''}`
        : actuel ? `fiche : ${L.valeurs[`${c}:${actuel}`] || actuel}` : 'fiche : non renseigné']);
    }
    if (comp.tenue && !(x.criteres || {}).tenue) {  // tirée de « L'ancre a-t-elle tenu ? »
      const k = comp.tenue;
      lignes.push(['Tenue (ancre)', (x.faits || {}).tenue_experience === 'derapages' ? 'Dérapages' : 'A tenu',
        `fiche : ${k.fiche || 'non renseigné'} · ${ETATS[k.etat] || k.etat}${k.avant !== k.apres ? ` · note ${note10(k.avant)} → ${note10(k.apres)}` : ''}`]);
    }
    for (const [c, v] of Object.entries(x.conditions || {})) lignes.push([`Conditions · ${c.replace('_', ' ')}`, String(v), '']);
    const FAITS_AVIS = { profondeur_m: 'Profondeur mouillée (m)', prix_montant: 'Prix payé', prix_unite: 'Unité du prix', tenue_experience: 'Tenue constatée' };
    for (const [c, v] of Object.entries(x.faits || {})) {
      const vals = Array.isArray(v) ? v : [v];
      lignes.push([FAITS_AVIS[c] || L.faits[c] || c, vals.map(w => L.faits_valeurs[`${c}:${w}`] || String(w)).join(', '), '']);
    }
    if (x.services && x.services.length) lignes.push(['Services vus', x.services.map(s => L.services[s] || s).join(', '), '']);
    if (x.bateau && (x.bateau.type || x.bateau.longueur_m)) lignes.push(['Bateau', [x.bateau.type, x.bateau.longueur_m && `${x.bateau.longueur_m} m`].filter(Boolean).join(', '), '']);
    if (!lignes.length) return null;
    return el('dl', { class: 'a-carte__faits' }, ...lignes.map(([t, v, f]) => el('div', {}, el('dt', {}, t), el('dd', {}, v, f ? el('span', { class: 'a-carte__fiche' }, ` — ${f}`) : null))));
  }

  // Photo d'un membre → galerie de la fiche : ajoutée à la fin, en photo principale, ou à la place des autres (publiée au passage).
  function versFiche(p) {
    if (p.sur_fiche) return el('span', { class: 'a-aide' }, 'Sur la fiche');
    const choix = el('select', { 'aria-label': 'Galerie de la fiche' },
      el('option', { value: '' }, 'Dans l’avis seulement'), el('option', { value: 'ajouter' }, 'Ajouter à la galerie de la fiche'),
      el('option', { value: 'principale' }, 'Photo principale de la fiche'), el('option', { value: 'remplacer' }, 'Remplacer toutes les photos de la fiche'));
    const ok = el('button', { type: 'button', class: 'a-bouton' }, 'Appliquer');
    ok.addEventListener('click', async () => {
      if (!choix.value) { message(zoneMsg(), 'Choisissez où va la photo.', true); choix.focus(); return; }
      if (choix.value === 'remplacer' && !confirm('Retirer les photos actuelles de la fiche et ne garder que celle-ci ?')) return;
      ok.disabled = choix.disabled = true;
      try {
        const r = await api('api/photo-fiche', { id: p.id, mode: choix.value });
        choix.replaceWith(el('span', { class: 'a-aide' }, 'Sur la fiche')); ok.remove();
        rappeler();
        message(zoneMsg(), r.message || 'Photo ajoutée à la fiche : « Mettre à jour le site d’essai » (Publier) pour la voir en ligne.');
      } catch (err) { ok.disabled = choix.disabled = false; message(zoneMsg(), err.message, true); }
    });
    return el('div', { class: 'a-carte__fiche-photo' }, choix, ok);
  }

  function actions(genre, x, carte) {
    const motif = el('select', { 'aria-label': 'Motif du refus' }, el('option', { value: '' }, 'Motif du refus…'),
      ...F.libelles.motifs.map(([v, t]) => el('option', { value: v }, t)));
    const precision = el('input', { type: 'text', placeholder: 'Précision pour le membre (facultatif)', maxlength: '300' });
    const decider = async (action, extra) => {
      const corps = { genre, id: x.id, action, ...extra };
      try {
        const r = await api('api/moderation', corps);
        carte.classList.add('a-carte--fait');
        carte.querySelectorAll('button, select, input, textarea').forEach(b => { b.disabled = true; });
        if (zoneMsg() === 'av') { A = null; setTimeout(() => chargerAvis(true), 1200); } else { F.total -= 1; resume(); }
        if (r.export) rappeler();
        const quoi = genre === 'suggestion' ? SUGGESTION[x.genre] || GENRES[genre] : GENRES[genre];
        message(zoneMsg(), `${quoi} : ${action === 'refuser' || action === 'rejeter' ? (genre === 'signalement' ? 'classé non retenu' : 'refusé') : action === 'retirer' ? 'retiré' : action === 'traiter' ? 'classé fait' : action === 'accepter' ? 'accepté' : 'publié'}.${r.export ? ' ' + r.export : ''}`);
        suivant(carte);
      } catch (err) { message(zoneMsg(), err.message, true); }
    };
    const refuser = () => {
      if (!motif.value) { message(zoneMsg(), 'Choisissez un motif de refus.', true); motif.focus(); return; }
      const libelle = motif.selectedOptions[0].textContent + (precision.value.trim() ? ` — ${precision.value.trim()}` : '');
      decider(genre === 'signalement' ? 'rejeter' : 'refuser', genre === 'signalement' ? { reponse: libelle } : { motif: libelle });
    };
    const b = (texte, f, principal) => el('button', { type: 'button', class: `a-bouton${principal ? ' a-bouton--principal' : ''}` }, texte);
    const zone = el('div', { class: 'a-carte__actions' });
    if (genre === 'avis' && x.statut !== 'en_relecture') {
      // Vue « Avis » : un avis publié se retire ou se refuse, un avis refusé ou retiré se publie.
      if (x.statut === 'publie') {
        const retirer = b('Retirer', null, true), ref = b('Refuser');
        retirer.addEventListener('click', () => decider('retirer', { motif: motif.value ? motif.selectedOptions[0].textContent : '' }));
        ref.addEventListener('click', refuser);
        zone.append(retirer, ref, motif, precision);
        carte.dataset.p = 'retirer';
      } else {
        const publier = b('Publier', null, true);
        publier.addEventListener('click', () => decider('publier', {}));
        zone.append(publier);
        carte.dataset.p = 'publier';
      }
    } else if (genre === 'avis') {
      const publier = b('Publier', null, true), corriger = b('Corriger puis publier'), ref = b('Refuser');
      publier.addEventListener('click', () => decider('publier', {}));
      corriger.addEventListener('click', () => {
        if (carte.querySelector('textarea')) return;
        const ta = el('textarea', { maxlength: '2000', 'aria-label': 'Texte corrigé' }, x.texte || '');
        const ok = b('Publier le texte corrigé', null, true);
        ok.addEventListener('click', () => decider('corriger', { texte: ta.value }));
        zone.before(ta, el('div', { class: 'a-carte__actions' }, ok));
        ta.focus();
      });
      ref.addEventListener('click', refuser);
      zone.append(publier, corriger, ref, motif, precision);
      carte.dataset.p = 'publier';
    } else if (genre === 'photo') {
      const publier = b('Publier', null, true), ref = b('Refuser');
      publier.addEventListener('click', () => decider('publier', {}));
      ref.addEventListener('click', refuser);
      zone.append(publier, ref, motif, precision);
      carte.dataset.p = 'publier';
    } else if (genre === 'suggestion') {
      const accepter = b(x.genre === 'ajout' ? 'Créer la fiche' : 'Accepter', null, true), ref = b('Refuser');
      accepter.addEventListener('click', async () => {
        if (x.genre !== 'ajout') { decider('accepter', {}); return; }
        const SOUS_TYPE = { mouillage: 'Point de mouillage publié', port_marina: 'Port / quai' };  // un quai arrive en port_marina (D077)
        const port = (x.contenu || {}).port || {};
        try {
          const proche = lePlusProche(x.lat, x.lon);
          const r = await api('api/lieu', { k: null, nom: x.nom, sous_type: SOUS_TYPE[x.type_lieu] || SOUS_TYPE.mouillage, zone_key: proche ? proche.zone : '',
            lat: String(x.lat), lon: String(x.lon), coord_status: 'ok', statut_publication: 'brouillon', nature_repere: '', zone: [],
            note: `Proposé par ${x.pseudo} (suggestion ${x.id})${port.telephone ? ' · tél. ' + port.telephone : ''}${(x.contenu || {}).autres_noms ? ' · aussi appelé ' + x.contenu.autres_noms : ''}${x.texte ? ' : ' + x.texte.slice(0, 300) : ''}` });
          const rep = await api('api/reporter', { k: r.k, contenu: x.contenu || {} });  // ce que le membre a saisi → En bref de la fiche
          charger(r.etat); rappeler();
          await decider('accepter', { place_ext_key: r.k });
          message(zoneMsg(), `Fiche créée en brouillon${rep.n ? ` avec ${rep.n} détail${rep.n > 1 ? 's' : ''} du membre` : ''}${rep.refuses.length ? ` (écartés : ${rep.refuses.join(', ')})` : ''}. Dans sa fiche, « Chercher sur le web » complète ce qui manque (sur le Mac).`);
        } catch (err) { message(zoneMsg(), err.message, true); }
      });
      ref.addEventListener('click', refuser);
      zone.append(accepter, ref, motif, precision);
      carte.dataset.p = 'accepter';
    } else {
      const traiter = b('Classer : fait', null, true), rejeter = b('Classer : non retenu');
      const reponse = el('input', { type: 'text', placeholder: 'Réponse à l’auteur (DSA)', maxlength: '500' });
      traiter.addEventListener('click', () => decider('traiter', { reponse: reponse.value }));
      rejeter.addEventListener('click', () => decider('rejeter', { reponse: reponse.value || 'Signalement non retenu.' }));
      zone.append(traiter, rejeter, reponse);
      carte.dataset.p = 'traiter';
    }
    carte.dataset.r = genre === 'signalement' ? 'rejeter' : 'refuser';
    carte.addEventListener('keydown', e => {
      if (e.target.matches('input, textarea, select') || e.altKey || e.ctrlKey || e.metaKey) return;
      if (e.key === 'p' || e.key === 'P') { e.preventDefault(); zone.querySelector('.a-bouton--principal').click(); }
      else if (e.key === 'r' || e.key === 'R') { e.preventDefault(); refuser(); }
      else if (e.key === 'ArrowDown') { e.preventDefault(); suivant(carte); }
      else if (e.key === 'ArrowUp') { e.preventDefault(); const p = carte.previousElementSibling; if (p) p.focus(); }
    });
    return zone;
  }

  function suivant(carte) {
    let n = carte.nextElementSibling;
    while (n && n.classList.contains('a-carte--fait')) n = n.nextElementSibling;
    if (n) n.focus();
  }

  function carteModeration(genre, x) { // pas « carte » : ce nom est la carte MapLibre d'admin.js
    const c = el('li', { class: 'a-carte', tabindex: '0' });
    const tete = el('div', { class: 'a-carte__tete' }, el('span', { class: 'a-carte__genre' }, genre === 'suggestion' ? SUGGESTION[x.genre] || GENRES[genre] : GENRES[genre]),
      el('strong', {}, lienLieu(x.ext_key || x.place_ext_key || (x.objet === 'lieu' ? x.objet_id : null))), auteur(x));
    c.append(tete);
    if (genre === 'avis') {
      const statut = el('span', { class: `a-badge ${x.statut === 'publie' ? 'a-badge--modifie' : x.statut === 'en_relecture' ? 'a-badge--brouillon' : 'a-badge--archive'}` }, STATUTS[x.statut] || x.statut);
      c.append(el('div', {}, etoiles(x.note), ` · séjour ${x.visite.slice(0, 7)} `, statut, x.langue !== 'fr' ? el('span', { class: 'a-badge a-badge--approx' }, x.langue) : null));
      if (x.motif_refus) c.append(el('p', { class: 'a-aide' }, `Motif : ${x.motif_refus}`));
      if (x.texte) c.append(el('p', { class: 'a-carte__texte', lang: x.langue }, x.texte));
      if (x.video) c.append(el('p', {}, 'Vidéo : ', el('a', { href: x.video, target: '_blank', rel: 'noopener noreferrer' }, x.video)));
      if (x.texte && x.langue !== 'fr') c.append(x.traduction_fr ? el('p', { class: 'a-carte__texte a-carte__trad' }, el('span', { class: 'a-aide' }, 'Traduction automatique : '), x.traduction_fr)
        : el('p', { class: 'a-aide' }, 'Pas encore de traduction française : lancer python3 etl/traduire_avis.py.'));
      const f = faits(x); if (f) c.append(f);
      if (x.comparaison) {
        const [avant, apres] = x.comparaison.score;
        c.append(el('p', { class: 'a-aide' }, avant === apres ? `Portolea score inchangé (${note10(avant)})`
          : `Portolea score ${note10(avant)} → ${note10(apres)} avec cet avis (après « Mettre à jour le site »)`));
      }
      if (x.photos && x.photos.length) c.append(el('ul', { class: 'a-carte__photos' }, ...x.photos.map(p => el('li', {},
        p.url ? el('a', { href: p.url, target: '_blank', rel: 'noopener' }, el('img', { src: p.url, alt: p.legende || '' })) : el('span', { class: 'a-aide' }, 'Image indisponible'),
        el('span', { class: 'a-aide' }, `${STATUTS[p.statut] || p.statut}${p.legende ? ` · « ${p.legende} »` : ''}`),
        p.statut === 'refuse' || p.statut === 'retire' ? null : versFiche(p)))));
    } else if (genre === 'photo') {
      c.append(x.url ? el('a', { href: x.url, target: '_blank', rel: 'noopener' }, el('img', { class: 'a-carte__photo', src: x.url, alt: '' }))
        : el('p', { class: 'a-aide' }, 'Image indisponible (adresse signée refusée).'));
      c.append(el('p', { class: 'a-aide' }, `${x.largeur} × ${x.hauteur}${x.legende ? ` · « ${x.legende} »` : ''}${x.avis_id ? ` · jointe à l’avis ${x.avis_id}` : ''}`));
      c.append(versFiche(x));
    } else if (genre === 'suggestion') {
      const port = (x.contenu || {}).port;
      const TYPES = { mouillage: 'mouillage', port_marina: port && port.genre === 'quai' ? 'quai ou ponton' : 'port ou marina' };
      if (x.genre === 'ajout') c.append(el('p', { class: 'a-carte__texte' }, `${x.nom} (${TYPES[x.type_lieu] || x.type_lieu}) · ${x.lat.toFixed(5)}, ${x.lon.toFixed(5)}${x.zone_ext_key ? ` · ${x.zone_ext_key}` : ''}`));
      if (x.texte) c.append(el('p', { class: 'a-carte__texte' }, x.texte));
      const contenu = x.contenu || {};
      const f = faits({ criteres: contenu.criteres, conditions: contenu.conditions, faits: contenu.faits, services: contenu.services });
      if (f) c.append(f);
      if (port) c.append(el('p', { class: 'a-aide' }, [['vhf', 'VHF'], ['telephone', 'tél.'], ['places', 'places visiteurs'], ['tirant_m', 'tirant d’eau (m)']]
        .filter(([k]) => port[k]).map(([k, t]) => `${t} ${port[k]}`).join(' · ')));
      if (contenu.autres_noms) c.append(el('p', { class: 'a-aide' }, `Aussi appelé : ${contenu.autres_noms}`));
      if (contenu.modification) c.append(el('pre', { class: 'a-carte__texte' }, JSON.stringify(contenu.modification, null, 1)));
      if (x.genre === 'ajout') {
        const voir = el('button', { type: 'button', class: 'a-lien' }, 'Voir sur la carte');
        voir.addEventListener('click', () => { basculer('carte'); if (carte) carte.flyTo({ center: [x.lon, x.lat], zoom: 14 }); });
        c.append(voir, el('p', { class: 'a-aide' }, '« Créer la fiche » ajoute un point en brouillon (note : proposé par le membre) et accepte la proposition ; '
          + 'un doublon se refuse avec le motif « Doublon ».'));
      } else c.append(el('p', { class: 'a-aide' }, 'Accepter enregistre la décision ; la fiche se corrige ensuite dans « Fiches ».'));
    } else {
      c.append(el('p', { class: 'a-carte__texte' }, `${x.objet} ${x.objet_id} · motif : ${x.motif}${x.email ? ` · ${x.email}` : ''}`));
      if (x.texte) c.append(el('p', { class: 'a-carte__texte' }, x.texte));
    }
    c.append(actions(genre, x, c));
    return c;
  }

  function resume() {
    const n = F ? F.total : 0;
    $('m-compte').textContent = String(n);
    $('m-compte').hidden = !n;
    const na = F ? F.avis.length : 0;
    $('av-compte').textContent = String(na);
    $('av-compte').hidden = !na;
    if (!F) return;
    $('m-resume').textContent = n ? `${F.avis.length} avis · ${F.photos.length} photos · ${F.suggestions.length} lieux ou corrections proposés · ${F.signalements.length} signalements`
      : 'Rien à traiter.';
  }

  async function charger() {
    message(zoneMsg(), 'Chargement…');
    try {
      F = await api('api/moderation');
    } catch (err) { F = null; message(zoneMsg(), err.message, true); resume(); return; }
    message(zoneMsg(), '');
    resume();
    const tout = [...F.signalements.map(x => ['signalement', x]), ...F.avis.map(x => ['avis', x]), ...F.photos.map(x => ['photo', x]),
      ...F.suggestions.map(x => ['suggestion', x])];
    $('m-liste').replaceChildren(...tout.map(([g, x]) => carteModeration(g, x)));
    charge = true;
    if (carte && carte.isStyleLoaded && carte.isStyleLoaded()) propositionsCarte(); else if (carte) carte.on('load', propositionsCarte);
    chargerEcarts();
  }

  // Lieux proposés en orange sur la carte (comme les tracés « À rattacher »), bulle au clic.
  function propositionsCarte() {
    if (!carte || !F) return;
    const features = F.suggestions.filter(x => x.genre === 'ajout' && x.lat !== null).map(x => ({ type: 'Feature',
      properties: { nom: `${x.nom} (proposé par ${x.pseudo})` }, geometry: { type: 'Point', coordinates: [x.lon, x.lat] } }));
    const source = carte.getSource('propositions');
    if (source) { source.setData({ type: 'FeatureCollection', features }); return; }
    carte.addSource('propositions', { type: 'geojson', data: { type: 'FeatureCollection', features } });
    carte.addLayer({ id: 'propositions', type: 'circle', source: 'propositions',
      paint: { 'circle-color': '#ffffff', 'circle-radius': 7, 'circle-stroke-color': '#e8590c', 'circle-stroke-width': 3 } });
    carte.on('click', 'propositions', e => { new maplibregl.Popup().setLngLat(e.lngLat).setText(e.features[0].properties.nom).addTo(carte); });
  }
  // Vue « Avis » : tous les avis ou ceux d'un statut, recherche sur le lieu, le pseudo et le texte, mêmes cartes et actions.
  async function chargerAvis(silencieux) {
    if (!silencieux) message('av', 'Chargement…');
    try {
      A = await api('api/avis?statut=' + encodeURIComponent($('av-statut').value));
    } catch (err) { A = null; message('av', err.message, true); $('av-liste').replaceChildren(); return; }
    message('av', '');
    const c = A.comptes;
    $('av-resume').textContent = `${c.en_relecture} en attente · ${c.publie} publié${c.publie > 1 ? 's' : ''} · ${c.refuse} refusé${c.refuse > 1 ? 's' : ''} · ${c.retire} retiré${c.retire > 1 ? 's' : ''}`;
    $('av-compte').textContent = String(c.en_relecture);
    $('av-compte').hidden = !c.en_relecture;
    afficherAvis();
  }
  // Avis qui contredisent une fiche (D072, « écarts ») : Garder la fiche (valeur du fondateur), Suivre les avis, Plus tard (attendre le prochain avis).
  async function chargerEcarts() {
    let e;
    try { e = (await api('api/ecarts')).ecarts; } catch (err) { $('av-ecarts').hidden = true; return; }
    $('av-ecarts').hidden = !e.length;
    $('av-ecarts-liste').replaceChildren(...e.map(x => {
      const c = el('li', { class: `a-carte a-ecart a-ecart--${x.type}` },
        el('div', { class: 'a-carte__tete' }, el('span', { class: 'a-carte__genre' }, TYPES_ECART[x.type] || x.type), el('strong', {}, lienLieu(x.k)),
          el('span', { class: 'a-carte__auteur' }, `${x.libelle} · ${x.n} avis`)),
        el('p', { class: 'a-carte__texte' }, x.type === 'etoiles' ? `Les avis donnent ${x.avis}, la fiche ${x.fiche}.`
          : `${x.n} avis ${x.n > 1 ? 'disent' : 'dit'} « ${x.avis} », la fiche dit « ${x.fiche} ».`));
      const zone = el('div', { class: 'a-carte__actions' });
      const choix = x.type === 'etoiles' ? [['attendre', 'Vu', true]]
        : [['garder', 'Garder la fiche', false], ['adopter', 'Suivre les avis', true], ['attendre', 'Plus tard', false]];
      for (const [decision, texte, principal] of choix) {
        const b = el('button', { type: 'button', class: `a-bouton${principal ? ' a-bouton--principal' : ''}` }, texte);
        b.addEventListener('click', async () => {
          zone.querySelectorAll('button').forEach(y => { y.disabled = true; });
          try {
            await api('api/ecart', { k: x.k, cle: x.cle, decision });
            c.classList.add('a-carte--fait');
            if (decision !== 'attendre') rappeler();
            message(zoneMsg(), decision === 'attendre' ? 'On attend le prochain avis.' : 'Fiche mise à jour : « Mettre à jour le site d’essai » (Publier) pour la mettre en ligne.');
          } catch (err) { zone.querySelectorAll('button').forEach(y => { y.disabled = false; }); message(zoneMsg(), err.message, true); }
        });
        zone.append(b);
      }
      c.append(zone);
      return c;
    }));
  }
  function afficherAvis() {
    if (!A) return;
    const q = norm($('av-q').value.trim());
    const liste = A.avis.filter(x => !q || norm(`${x.ext_key} ${(lieu(x.ext_key) || {}).nom || ''} ${x.pseudo} ${x.texte || ''}`).includes(q));
    const ancien = F; F = A;  // les cartes lisent les libellés dans F.libelles
    $('av-liste').replaceChildren(...(liste.length ? liste.map(x => carteModeration('avis', x)) : [el('li', { class: 'a-aide' }, 'Aucun avis.')]));
    F = ancien;
  }
  document.addEventListener('avis', () => chargerAvis(Boolean(A)));
  $('av-statut').addEventListener('change', () => chargerAvis());
  $('av-q').addEventListener('input', afficherAvis);
  document.addEventListener('moderation', charger);
  // Le badge au chargement de l'admin, sans bloquer le reste ; sans clé de service, il reste caché.
  document.addEventListener('etat', () => { if (!charge && !F) api('api/moderation').then(f => { F = f; resume(); }, () => {}); }, { once: true });
})();
