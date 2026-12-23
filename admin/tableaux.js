/* Admin Portolea : tableaux des îles et zones, des ports et marinas, des mouillages. Chargé après admin.js, dont il reprend
   l'état (E, zones, parCle, nb) et les outils (el, api, $, norm…). Les cellules simples se modifient sur place et
   s'enregistrent ensemble ; photos, vidéos et bref s'ouvrent dans une fenêtre et s'enregistrent aussitôt. */
'use strict';
let T = null;                  // /api/tableau : médias, texte automatique, bref
let tFrais = false;            // T vient d'arriver avec l'état : inutile de le redemander
let table = 'mouillage';
const brouillons = new Map();  // clé -> { genre, valeurs } : lignes modifiées, pas encore enregistrées
const COORD_COURT = { ok: 'Vérifiée', approx: 'À vérifier', nc: 'Sans position' };
const TABLES = { iles: 'Îles et zones', port_marina: 'Ports et marinas', mouillage: 'Mouillages' };
let carteVue = false;          // la carte, créée cachée, se recadre à sa première apparition

const medias = k => (T.lieux[k] || T.zones[k] || { photos: [], videos: [] });
const libelleActivite = c => (E.activites.find(a => a[0] === c) || [c, c])[1];
const lien = (texte, href) => el('a', { href, target: '_blank', rel: 'noopener' }, texte);

function basculer(vue) {
  $('vue-tableaux').hidden = vue !== 'tableaux';
  $('vue-carte').hidden = vue !== 'carte';
  $('vue-moderation').hidden = vue !== 'moderation';
  $('vue-avis').hidden = vue !== 'avis';
  $('vue-sources').hidden = vue !== 'sources';
  $('vue-membres').hidden = vue !== 'membres';
  $('vue-publications').hidden = vue !== 'publications';
  $('vue-campagnes').hidden = vue !== 'campagnes';
  $('vue-sorties').hidden = vue !== 'sorties';
  $('vue-annuaires').hidden = vue !== 'annuaires';
  $('vue-concurrents').hidden = vue !== 'concurrents';
  $('voir-tableaux').setAttribute('aria-pressed', String(vue === 'tableaux'));
  $('voir-carte').setAttribute('aria-pressed', String(vue === 'carte'));
  $('voir-moderation').setAttribute('aria-pressed', String(vue === 'moderation'));
  $('voir-avis').setAttribute('aria-pressed', String(vue === 'avis'));
  $('voir-sources').setAttribute('aria-pressed', String(vue === 'sources'));
  $('voir-membres').setAttribute('aria-pressed', String(vue === 'membres'));
  $('voir-publications').setAttribute('aria-pressed', String(vue === 'publications'));
  $('voir-campagnes').setAttribute('aria-pressed', String(vue === 'campagnes'));
  $('voir-sorties').setAttribute('aria-pressed', String(vue === 'sorties'));
  $('voir-annuaires').setAttribute('aria-pressed', String(vue === 'annuaires'));
  $('voir-concurrents').setAttribute('aria-pressed', String(vue === 'concurrents'));
  if (vue !== 'carte' || !carte) return;
  carte.resize();
  if (!carteVue) carte.fitBounds([[-85, 9], [-59, 27.5]], { duration: 0 });
  carteVue = true;
}

// ---- Valeurs d'une ligne : celles des données, ou le brouillon en cours ----

function origine(genre, k) {
  if (genre === 'zone') {
    const z = zones[k];
    return { k, nom: z.nom, parent: z.parent || '', texte: z.texte, activites: z.activites };
  }
  const x = parCle[k];
  return { k, nom: x.nom, sous_type: x.sous_type, zone_key: x.zone, note: x.note, lat: x.lat === null ? '' : String(x.lat),
           lon: x.lon === null ? '' : String(x.lon), coord_status: x.coord, statut_publication: x.pub,
           description: x.description, activites: x.activites };
}

const valeurs = (genre, k) => (brouillons.get(k) || { valeurs: origine(genre, k) }).valeurs;

function lire(tr) {
  const k = tr.dataset.k, v = { ...origine(tr.dataset.genre, k) };
  for (const n of tr.querySelectorAll('[data-c]')) v[n.dataset.c] = n.value;
  v.activites = [...tr.querySelectorAll('.a-t-act input:checked')].map(i => i.value);
  return v;
}

function noter(tr) {
  const genre = tr.dataset.genre, k = tr.dataset.k, v = lire(tr);
  if (JSON.stringify(v) === JSON.stringify(origine(genre, k))) brouillons.delete(k);
  else brouillons.set(k, { genre, valeurs: v });
  tr.classList.toggle('a-sale', brouillons.has(k));
  compterBrouillons();
}

function compterBrouillons() {
  const n = brouillons.size;
  $('t-enregistrer').disabled = !n;
  $('t-enregistrer').textContent = n ? `Enregistrer ${n} ligne${n > 1 ? 's' : ''}` : 'Enregistrer les modifications';
}

// ---- Cellules ----

function champ(tag, c, valeur, attrs = {}) {
  const n = el(tag, { 'data-c': c, ...attrs }, tag === 'textarea' ? valeur : null);
  if (tag !== 'textarea') n.value = valeur;
  return n;
}

function liste(c, options, valeur, attrs) {
  const s = el('select', { 'data-c': c, ...attrs }, ...options.map(([v, t]) => el('option', { value: v }, t)));
  s.value = valeur;
  return s;
}

function celluleMedias(k, nom) {
  const m = medias(k);
  const photos = el('button', { type: 'button', class: 'a-t-media', 'data-medias': k, 'aria-label': `Photos de ${nom}` },
    ...m.photos.slice(0, 3).map(p => el('img', { src: `vignette/${p.id}.webp`, alt: '', loading: 'lazy' })),
    el('span', {}, m.photos.length ? `${m.photos.length} photo${m.photos.length > 1 ? 's' : ''}` : 'Ajouter'));
  const videos = el('button', { type: 'button', class: 'a-t-media', 'data-medias': k, 'aria-label': `Vidéos de ${nom}` },
    ...m.videos.map(v => el('img', { src: `https://i.ytimg.com/vi/${v.id}/default.jpg`, alt: '', loading: 'lazy' })),
    el('span', {}, m.videos.length ? `${m.videos.length} vidéo${m.videos.length > 1 ? 's' : ''}` : 'Ajouter'));
  return [el('td', {}, photos), el('td', {}, videos)];
}

function celluleActivites(choisies) {
  const puces = () => (choisies.length ? choisies.map(c => el('span', { class: 'a-puce' }, libelleActivite(c)))
    : [el('span', { class: 'a-aide' }, 'Aucune')]);
  const resume = el('summary', {}, ...puces());
  const cases = E.activites.map(([c, libelle]) => el('label', {},
    el('input', { type: 'checkbox', value: c, checked: choisies.includes(c) ? '' : null }), libelle));
  const details = el('details', { class: 'a-t-act' }, resume, el('div', { class: 'a-t-act__liste' }, ...cases));
  details.addEventListener('change', () => {
    choisies = cases.map(l => l.firstChild).filter(i => i.checked).map(i => i.value);
    resume.replaceChildren(...puces());
  });
  return el('td', {}, details);
}

function ligneLieu(x) {
  const v = valeurs('lieu', x.k), t = T.lieux[x.k];
  const statut = [x.url ? lien('Fiche ↗', E.site + x.url) : el('span', { class: 'a-aide' }, 'sans fiche'),
    el('button', { type: 'button', class: 'a-lien', 'data-carte': x.k }, 'Carte')];
  const bref = t.bref.length ? el('ul', { class: 'a-t-bref' }, ...t.bref.map(b => el('li', {}, b))) : el('span', { class: 'a-aide' }, 'Rien encore');
  return el('tr', { 'data-k': x.k, 'data-genre': 'lieu', class: brouillons.has(x.k) ? 'a-sale' : null },
    el('td', {}, champ('input', 'nom', v.nom, { 'aria-label': 'Nom' }), el('span', { class: 'a-liste__sous' }, ou(x)),
      el('span', { class: 'a-t-liens' }, ...statut)),
    el('td', {}, el('div', { class: 'a-t-gps' }, champ('input', 'lat', v.lat, { 'aria-label': 'Latitude', inputmode: 'decimal' }),
      champ('input', 'lon', v.lon, { 'aria-label': 'Longitude', inputmode: 'decimal' }),
      liste('coord_status', Object.entries(COORD_COURT), v.coord_status, { 'aria-label': 'Statut de la position' }))),
    ...celluleMedias(x.k, x.nom),
    el('td', {}, champ('textarea', 'description', v.description, { rows: 4, maxlength: 1500, placeholder: t.description_auto,
      'aria-label': 'Description' }), el('span', { class: 'a-aide' }, v.description ? 'Votre texte' : 'Vide : texte tiré des guides')),
    celluleActivites(v.activites),
    el('td', {}, bref, t.relu ? el('span', { class: 'a-badge a-badge--modifie' }, 'relu') : null,
      t.bref_editable ? el('button', { type: 'button', class: 'a-lien', 'data-bref': x.k }, 'Modifier') : null,
      E.agent !== false && ['mouillage', 'port_marina'].includes(x.type) && v.lat ? el('button', { type: 'button', class: 'a-lien', 'data-completer': x.k,
        title: 'etl/completer_ia.py sur cette fiche, même en brouillon' }, 'Compléter avec l’agent') : null),
    el('td', {}, liste('statut_publication', [['publie', 'Publié'], ['brouillon', 'Brouillon'], ['archive', 'Archivé']], v.statut_publication,
      { 'aria-label': 'Publication' })));
}

function ligneZone(z) {
  const v = valeurs('zone', z.k), pays = z.niveau === 'pays';
  const parents = pays ? [['', '—']] : E.zones.filter(p => p.pays === z.pays && RANG[p.niveau] < RANG[z.niveau])
    .map(p => [p.k, p.niveau === 'pays' ? p.nom : cheminZone(p.k)]);
  return el('tr', { 'data-k': z.k, 'data-genre': 'zone', class: brouillons.has(z.k) ? 'a-sale' : null },
    el('td', {}, champ('input', 'nom', v.nom, { 'aria-label': 'Nom', disabled: pays ? '' : null }),
      el('span', { class: 'a-liste__sous' }, pays ? 'Pays' : `${NIVEAU[z.niveau]} · ${nomPays(z.k)}`),
      el('span', { class: 'a-t-liens' }, lien('Page ↗', E.site + z.url),
        el('button', { type: 'button', class: 'a-lien', 'data-carte-zone': z.k }, 'Carte'))),
    el('td', {}, liste('parent', parents, v.parent, { 'aria-label': 'Rattachée à', disabled: pays ? '' : null })),
    el('td', {}, `${nb[z.k] || 0}`),
    ...celluleMedias(z.k, z.nom),
    el('td', {}, champ('textarea', 'texte', v.texte, { rows: 4, maxlength: 1500, 'aria-label': 'Description',
      placeholder: 'Vide : la page ne montre que la liste des escales.' })),
    celluleActivites(v.activites));
}

const ENTETES = {
  iles: ['Nom', 'Rattachée à', 'Lieux', 'Photos', 'Vidéos', 'Description', 'Activités'],
  lieux: ['Nom', 'Point GPS', 'Photos', 'Vidéos', 'Description', 'Activités', 'En bref', 'Publication'],
};

function lignesTableau() { // les fiches du tableau ouvert, filtres compris, dans l'ordre affiché
  const q = norm($('t-q').value), pays = $('t-pays').value;
  if (table === 'iles') {
    const niveau = $('t-niveau').value;
    return E.zones.filter(z => (!niveau || z.niveau === niveau) && (!pays || z.pays === pays)
      && (!q || norm(`${z.nom} ${cheminZone(z.k)}`).includes(q)))
      .sort((a, b) => parNom(nomPays(a.k), nomPays(b.k)) || parNom(cheminZone(a.k), cheminZone(b.k)));
  }
  return E.lieux.filter(x => x.type === table && (!pays || zones[x.zone].pays === pays) && (!q || norm(`${x.nom} ${ou(x)} ${x.url || ''}`).includes(q)))
    .sort((a, b) => parNom(nomPays(a.zone), nomPays(b.zone)) || parNom(cheminZone(a.zone), cheminZone(b.zone)) || parNom(a.nom, b.nom));
}

function afficherTableau() {
  if (!E || !T) return;
  for (const b of $('t-onglets').children) {
    b.setAttribute('aria-selected', String(b.dataset.table === table));
    const n = b.dataset.table === 'iles' ? E.zones.filter(z => z.niveau === 'ile').length : E.lieux.filter(x => x.type === b.dataset.table).length;
    b.textContent = `${TABLES[b.dataset.table]} (${n})`;
  }
  $('t-niveau').hidden = table !== 'iles';
  const lignes = lignesTableau().map(table === 'iles' ? ligneZone : ligneLieu);
  $('t-tete').replaceChildren(el('tr', {}, ...ENTETES[table === 'iles' ? 'iles' : 'lieux'].map(t => el('th', { scope: 'col' }, t))));
  $('t-corps').replaceChildren(...lignes);
  compterBrouillons();
  majExport();
}

async function enregistrerLignes() {
  const corps = { lieux: [], zones: [] };
  for (const { genre, valeurs: v } of brouillons.values()) corps[genre === 'zone' ? 'zones' : 'lieux'].push(v);
  $('t-enregistrer').disabled = true;
  $('t-etat').textContent = 'Enregistrement…';
  try {
    const r = await api('api/lignes', corps);
    brouillons.clear();
    T = r.tableau;
    tFrais = true;
    charger(r.etat);
    rappeler();
    $('t-etat').className = 'a-message a-message--ok';
    $('t-etat').textContent = `${r.n} ligne${r.n > 1 ? 's' : ''} enregistrée${r.n > 1 ? 's' : ''}. « Mettre à jour le site » les publiera.`;
  } catch (err) {
    $('t-etat').className = 'a-message a-message--erreur';
    $('t-etat').textContent = err.message;
    compterBrouillons();
  }
}

// ---- Photos et vidéos ----

let mediasDe = null;

function deuxTemps(texte, action) { // un premier clic demande confirmation, le second agit
  const b = el('button', { type: 'button', class: 'a-lien a-lien--danger' }, texte);
  b.addEventListener('click', () => { if (b.dataset.arme) action(); else { b.dataset.arme = '1'; b.textContent = 'Confirmer'; } });
  return b;
}

function afficherMedias() {
  const k = mediasDe, m = medias(k);
  $('dm-photos').replaceChildren(...(m.photos.length ? m.photos.map((p, i) => el('li', {},
    el('img', { src: `vignette/${p.id}.webp`, alt: '' }),
    el('span', { class: 'a-aide' }, `${p.auteur} · ${p.licence === 'Portolea' ? 'votre photo' : p.licence}`),
    i ? el('button', { type: 'button', class: 'a-lien', 'data-premiere': p.id }, 'Mettre en premier') : el('span', { class: 'a-badge' }, 'en tête'),
    deuxTemps('Retirer', () => agir({ action: 'retirer_photo', id: p.id })))) : [el('li', { class: 'a-aide' }, 'Aucune photo.')]));
  $('dm-videos').replaceChildren(...(m.videos.length ? m.videos.map(v => el('li', {},
    el('img', { src: `https://i.ytimg.com/vi/${v.id}/mqdefault.jpg`, alt: '' }),
    el('span', {}, lien(v.titre, `https://www.youtube.com/watch?v=${v.id}`), el('span', { class: 'a-aide' }, ` · ${v.chaine}`)),
    deuxTemps('Retirer', () => agir({ action: 'retirer_video', id: v.id })))) : [el('li', { class: 'a-aide' }, 'Aucune vidéo.')]));
}

function ouvrirMedias(k) {
  mediasDe = k;
  const x = parCle[k] || zones[k];
  $('dm-titre').textContent = `Photos et vidéos : ${x.nom}`;
  $('dm-message').textContent = '';
  try { $('dm-auteur').value = localStorage.getItem('portolea-auteur') || $('dm-auteur').value; } catch { /* stockage indisponible */ }
  afficherMedias();
  $('d-medias').showModal();
  if (E.agent === false) { // admin en ligne (D096) : les galeries du moment, photos préparées depuis le déploiement comprises
    api('api/media', { k, action: 'lire' }).then(r => {
      if (mediasDe !== k) return;
      (T.lieux[k] ? T.lieux : T.zones)[k] = { ...medias(k), ...r };
      afficherMedias();
    }).catch(() => { /* la fenêtre garde l'instantané */ });
  }
}

async function agir(corps, attente) {
  const m = $('dm-message');
  m.className = 'a-message';
  m.textContent = attente || 'Enregistrement…';
  try {
    const r = await api('api/media', { k: mediasDe, ...corps });
    (T.lieux[mediasDe] ? T.lieux : T.zones)[mediasDe] = { ...medias(mediasDe), ...r };
    afficherMedias();
    afficherTableau();
    rappeler();
    m.className = 'a-message a-message--ok';
    m.textContent = r.message || 'Enregistré.';
    return true;
  } catch (err) {
    m.className = 'a-message a-message--erreur';
    m.textContent = err.message;
    return false;
  }
}

const lireFichier = f => new Promise((ok, ko) => {
  const r = new FileReader();
  r.onload = () => ok(r.result);
  r.onerror = () => ko(new Error(`Lecture impossible : ${f.name}`));
  r.readAsDataURL(f);
});

// Admin en ligne (D096) : la photo part réduite (1920 px au plus, JPEG redressé), WebP faits sur GitHub ; un HEIC que le
// navigateur ne sait pas lire part tel quel.
async function reduire(f) {
  try {
    const img = await createImageBitmap(f, { imageOrientation: 'from-image' });
    const r = Math.min(1, 1920 / Math.max(img.width, img.height));
    const c = Object.assign(document.createElement('canvas'), { width: Math.round(img.width * r), height: Math.round(img.height * r) });
    c.getContext('2d').drawImage(img, 0, 0, c.width, c.height);
    return await lireFichier(await new Promise(ok => c.toBlob(ok, 'image/jpeg', 0.92)));
  } catch {
    return lireFichier(f);
  }
}

async function envoyerPhotos() {
  const fichiers = [...$('dm-fichiers').files], auteur = $('dm-auteur').value.trim();
  if (!fichiers.length) return;
  try { localStorage.setItem('portolea-auteur', auteur); } catch { /* stockage indisponible */ }
  for (const [i, f] of fichiers.entries()) {
    const ok = await agir({ action: 'ajouter_photo', contenu: await (E.agent === false ? reduire(f) : lireFichier(f)), auteur },
      `Envoi de ${f.name} (${i + 1} sur ${fichiers.length})…`);
    if (!ok) return;
  }
  $('dm-fichiers').value = '';
}

// ---- En bref : formulaire du mouillage (etl/attributs_mouillages.py) ou du port (etl/attributs_ports.py, D052) ----

let brefDe = null;

async function ouvrirBref(k) {
  brefDe = k;
  const x = parCle[k], corps = $('db-corps');
  $('db-titre').textContent = `${x.type === 'mouillage' ? 'Le mouillage en bref' : 'Le port en bref'} : ${x.nom}`;
  $('db-message').textContent = '';
  $('db-completer').hidden = E.agent === false; // admin sur Cloudflare : l'agent tourne sur le Mac (D096)
  corps.replaceChildren(el('p', { class: 'a-aide' }, 'Chargement…'));
  $('d-bref').showModal();
  try {
    const r = await api(`api/bref?lieu=${encodeURIComponent(k)}`);
    corps.innerHTML = r.html; // HTML de notre propre serveur (mouillage D016, port D052)
    if (r.valeurs) poserBref(corps, r.valeurs);
  } catch (err) {
    corps.replaceChildren(el('p', { class: 'a-message a-message--erreur' }, err.message));
  }
}

// Admin sur Cloudflare (D096) : le formulaire vient de l'instantané du déploiement ; `v` donne ce que chaque champ montre maintenant.
function poserBref(c, v) {
  for (const x of c.querySelectorAll('[data-c]')) {
    if (!(x.dataset.c in v)) continue;
    if (x.type === 'checkbox') x.checked = v[x.dataset.c] === 'oui'; else x.value = v[x.dataset.c];
  }
  for (const x of c.querySelectorAll('[data-m]')) if (x.dataset.m in v) x.checked = v[x.dataset.m].split(';').includes(x.value);
  if ('amarrage' in v) {
    const l = v.amarrage.split(';');
    for (const x of c.querySelectorAll('[data-mode]')) x.value = l.includes(x.dataset.mode) ? 'oui' : l.includes(`${x.dataset.mode}?`) ? '?' : '';
  }
  c.querySelector('article')?.classList.toggle('relu', v.relu === 'oui');
}

function valeursBref(c) { // même lecture que le formulaire de etl/attributs_mouillages.py
  const v = {};
  for (const x of c.querySelectorAll('[data-c]')) v[x.dataset.c] = x.type === 'checkbox' ? (x.checked ? 'oui' : '') : x.value;
  const modes = [...c.querySelectorAll('[data-mode]')];
  v.amarrage = [...modes.filter(m => m.value === 'oui').map(m => m.dataset.mode),
    ...modes.filter(m => m.value === '?').map(m => `${m.dataset.mode}?`)].join(';');
  for (const m of new Set([...c.querySelectorAll('[data-m]')].map(x => x.dataset.m))) v[m] = [...c.querySelectorAll(`[data-m=${m}]:checked`)].map(x => x.value).join(';');
  return v;
}

async function enregistrerBref() {
  const corps = $('db-corps'), m = $('db-message');
  m.className = 'a-message';
  m.textContent = 'Enregistrement…';
  try {
    await api('api/bref', { k: brefDe, valeurs: valeursBref(corps.querySelector('article')) });
    T = await api('api/tableau');
    afficherTableau();
    rappeler();
    m.className = 'a-message a-message--ok';
    m.textContent = 'Enregistré.';
  } catch (err) {
    m.className = 'a-message a-message--erreur';
    m.textContent = err.message;
  }
}

// Agent de complétion d'une fiche, publiée ou en brouillon (admin/proposition.py, D077) : il remplit ce qui manque, la fiche le
// montre « à confirmer ». `dire(texte, etat)` : etat = '' (en cours), 'ok' ou 'erreur'.
async function completer(k, dire) {
  try {
    let r = await api('api/completer', { k, action: 'lancer' });
    dire('Agent lancé : il cherche sur le web (quelques minutes).', '');
    while (r.etat === 'en_cours') {
      await new Promise(f => setTimeout(f, 5000));
      r = await api('api/completer', { k, action: 'etat' });
    }
    if (r.code === 0) dire('Agent terminé : ses propositions sont dans « En bref » (« à confirmer » sur la fiche).', 'ok');
    else dire(`L’agent s’est arrêté (code ${r.code}) : ${(r.fin || '').trim().split('\n').slice(-3).join(' ')}`, 'erreur');
  } catch (err) {
    dire(err.message, 'erreur');
  }
}

function completerBref() {
  const m = $('db-message'), k = brefDe;
  completer(k, (texte, etat) => { if (brefDe !== k) return; m.className = `a-message${etat ? ` a-message--${etat}` : ''}`; m.textContent = texte; });
}

function completerLigne(b) {
  b.disabled = true;
  completer(b.dataset.completer, (texte, etat) => { b.title = texte; b.textContent = { '': 'Agent en cours…', ok: 'Agent terminé', erreur: 'Agent en échec' }[etat]; });
}

// ---- Branchements ----

document.addEventListener('etat', async () => {
  remplir($('t-pays'), [['', 'Tous les pays'], ...lesPays().map(z => [z.k, z.nom])]);
  if (!tFrais) T = await api('api/tableau');
  tFrais = false;
  afficherTableau();
});
$('voir-tableaux').addEventListener('click', () => basculer('tableaux'));
$('voir-carte').addEventListener('click', () => basculer('carte'));
$('voir-moderation').addEventListener('click', () => { basculer('moderation'); document.dispatchEvent(new Event('moderation')); });
$('voir-avis').addEventListener('click', () => { basculer('avis'); document.dispatchEvent(new Event('avis')); });
$('voir-sources').addEventListener('click', () => { basculer('sources'); document.dispatchEvent(new Event('sources')); });
$('voir-membres').addEventListener('click', () => { basculer('membres'); document.dispatchEvent(new Event('membres')); });
$('voir-publications').addEventListener('click', () => { basculer('publications'); document.dispatchEvent(new Event('publications')); });
$('voir-campagnes').addEventListener('click', () => { basculer('campagnes'); document.dispatchEvent(new Event('campagnes')); });
$('voir-sorties').addEventListener('click', () => { basculer('sorties'); document.dispatchEvent(new Event('sorties')); });
$('voir-annuaires').addEventListener('click', () => { basculer('annuaires'); document.dispatchEvent(new Event('annuaires')); });
$('voir-concurrents').addEventListener('click', () => { basculer('concurrents'); document.dispatchEvent(new Event('concurrents')); });
$('ajouter').addEventListener('click', () => basculer('carte'));
$('t-onglets').addEventListener('click', e => { const b = e.target.closest('[data-table]'); if (b) { table = b.dataset.table; afficherTableau(); } });
for (const id of ['t-q', 't-pays', 't-niveau']) $(id).addEventListener('input', afficherTableau);
$('t-corps').addEventListener('input', e => noter(e.target.closest('tr')));
$('t-corps').addEventListener('change', e => noter(e.target.closest('tr')));
$('t-corps').addEventListener('click', e => {
  const b = e.target.closest('button');
  if (!b) return;
  if (b.dataset.medias) ouvrirMedias(b.dataset.medias);
  else if (b.dataset.bref) ouvrirBref(b.dataset.bref);
  else if (b.dataset.completer) completerLigne(b);
  else if (b.dataset.carte) { basculer('carte'); ouvrirLieu(parCle[b.dataset.carte], true); }
  else if (b.dataset.carteZone) { basculer('carte'); onglet('zones'); ouvrirZone(zones[b.dataset.carteZone]); }
});
$('t-enregistrer').addEventListener('click', enregistrerLignes);
$('dm-photos').addEventListener('click', e => { const b = e.target.closest('[data-premiere]'); if (b) agir({ action: 'premiere_photo', id: b.dataset.premiere }); });
$('dm-envoyer').addEventListener('click', envoyerPhotos);
$('dm-video').addEventListener('click', async () => { if (await agir({ action: 'ajouter_video', lien: $('dm-lien').value })) $('dm-lien').value = ''; });
$('db-enregistrer').addEventListener('click', enregistrerBref);
$('db-completer').addEventListener('click', completerBref);
// ---- Export de la liste affichée (le lien « tout exporter » sert GET /api/export) ----

function selection() { // ce que la vue ouverte affiche : { cles, nom du fichier }
  const pays = !$('vue-tableaux').hidden ? $('t-pays').value : ongletActif === 'lieux' ? $('f-pays').value : '';
  let fiches, quoi;
  if (!$('vue-tableaux').hidden) {
    fiches = lignesTableau();
    quoi = { iles: 'iles', port_marina: 'ports', mouillage: 'mouillages' }[table];
  } else if (ongletActif === 'lieux') {
    fiches = filtres();
    quoi = 'lieux';
  } else {
    const q = norm($('q-zones').value);
    fiches = E.zones.filter(z => !q || norm(`${z.nom} ${cheminZone(z.k)}`).includes(q));
    quoi = 'zones';
  }
  const nom = [quoi, pays && norm(zones[pays].nom).replace(/[^a-z0-9]+/g, '-'), new Date().toISOString().slice(0, 10)].filter(Boolean);
  return { cles: fiches.map(x => x.k), nom: `portolea-${nom.join('-')}.json` };
}

function majExport() {
  if (!E) return;
  const n = selection().cles.length;
  $('exporter').textContent = `Exporter ${n} fiche${n > 1 ? 's' : ''}`;
  $('exporter').disabled = !n;
}

async function fichierExport(cles) { // le codespace rend le fichier entier ; l'admin en ligne, des parties à assembler (cles null : tout)
  let r = await api('api/export', { cles, partie: 0 });
  if (r.format) return r;
  const res = { format: 'portolea-fiches', version: 1, exporte_le: new Date().toLocaleString('sv-SE').slice(0, 16), aide: null, zones: [], lieux: [] };
  for (;;) {
    res.zones.push(...r.zones);
    res.lieux.push(...r.lieux);
    if (r.aide) res.aide = r.aide;
    if (r.a_rattacher) res.a_rattacher = r.a_rattacher;
    if (r.suivante === null) return res;
    r = await api('api/export', { cles, partie: r.suivante });
  }
}

async function exporterListe(evenement) {
  const tout = evenement && evenement.currentTarget === $('tout-exporter');
  if (tout) {
    if (E.agent !== false) return; // codespace : le lien sert GET /api/export
    evenement.preventDefault();
  }
  const { cles, nom } = tout ? { cles: null, nom: `portolea-fiches-${new Date().toISOString().slice(0, 10)}.json` } : selection();
  const bouton = $('exporter');
  bouton.disabled = true;
  $('t-etat').className = 'a-message';
  $('t-etat').textContent = 'Export en cours…';
  try {
    const contenu = JSON.stringify(await fichierExport(cles), null, 1);
    $('t-etat').textContent = '';
    const url = URL.createObjectURL(new Blob([contenu], { type: 'application/json' }));
    const lienFichier = el('a', { href: url, download: nom });
    document.body.append(lienFichier);
    lienFichier.click();
    lienFichier.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  } catch (err) {
    $('t-etat').className = 'a-message a-message--erreur';
    $('t-etat').textContent = err.message;
  }
  bouton.disabled = false;
}

$('exporter').addEventListener('click', exporterListe);
$('tout-exporter').addEventListener('click', exporterListe);
for (const id of ['q', 'f-pays', 'f-type', 'f-coord', 'f-pub', 'q-zones']) $(id).addEventListener('input', majExport);
for (const id of ['onglet-lieux', 'onglet-zones', 'voir-tableaux', 'voir-carte']) $(id).addEventListener('click', majExport);

// ---- Import d'un fichier exporté ----

let importCorps = null; // { contenu } pour un JSON exporté, { kml, fichier } pour un fichier de Google Earth

function afficherApercu(r) {
  const n = r.changements.length, creations = r.changements.filter(c => c.action === 'creer').length;
  const erreurs = r.erreurs.length ? [el('p', { class: 'a-message a-message--erreur' },
    r.erreurs.length > 1 ? `${r.erreurs.length} fiches refusées : rien ne sera importé tant qu’elles restent fausses.`
    : '1 fiche refusée : rien ne sera importé tant qu’elle reste fausse.'),
  el('ul', {}, ...r.erreurs.map(t => el('li', {}, t)))] : [];
  $('di-apercu').replaceChildren(...erreurs,
    el('p', {}, n ? `${n - creations} fiche${n - creations > 1 ? 's' : ''} modifiée${n - creations > 1 ? 's' : ''}, ${creations} création${creations > 1 ? 's' : ''}.`
      : 'Aucun changement par rapport aux fiches actuelles.'),
    el('ul', {}, ...r.changements.map(c => el('li', {},
      el('strong', {}, `${c.action === 'creer' ? 'Nouveau' : c.genre === 'zone' ? 'Zone' : 'Lieu'} · ${c.nom}`),
      el('ul', {}, ...c.details.map(d => el('li', {}, d)))))));
  const sans = r.a_rattacher || [];
  if (sans.length) {
    $('di-apercu').append(el('p', {}, `${sans.length} tracé${sans.length > 1 ? 's' : ''} sans lieu : ${sans.length > 1 ? 'ils iront' : 'il ira'} `
      + 'dans « À rattacher » (carte), pour les rattacher, en faire des mouillages ou les écarter.'),
    el('ul', {}, ...sans.map(t => el('li', {}, `${t.genre === 'Polygon' ? 'Zone' : 'Repère'} « ${t.nom} » : ${t.raison}`))));
  }
  const total = n + sans.length;
  $('di-appliquer').disabled = !total || r.erreurs.length > 0;
  $('di-appliquer').textContent = total ? `Appliquer ${total} changement${total > 1 ? 's' : ''}` : 'Appliquer';
}

function messageImport(texte, genre = '') {
  $('di-message').className = `a-message${genre ? ` a-message--${genre}` : ''}`;
  $('di-message').textContent = texte;
}

$('importer').addEventListener('click', () => {
  importCorps = null;
  $('di-fichier').value = '';
  $('di-apercu').replaceChildren();
  $('di-appliquer').disabled = true;
  messageImport('');
  $('d-import').showModal();
});
$('di-fichier').addEventListener('change', async () => {
  const f = $('di-fichier').files[0];
  if (!f) return;
  $('di-appliquer').disabled = true;
  $('di-apercu').replaceChildren();
  messageImport('Lecture et vérification (les vidéos ajoutées sont vérifiées auprès de YouTube)…');
  try {
    importCorps = /\.km[lz]$/i.test(f.name) ? { kml: await lireFichier(f), fichier: f.name } : { contenu: await f.text() };
    afficherApercu(await api('api/import', { ...importCorps, appliquer: false }));
    messageImport('');
  } catch (err) {
    messageImport(err.message, 'erreur');
  }
});
$('di-appliquer').addEventListener('click', async () => {
  $('di-appliquer').disabled = true;
  messageImport('Import en cours…');
  try {
    const r = await api('api/import', { ...importCorps, appliquer: true });
    T = r.tableau;
    tFrais = true;
    charger(r.etat);
    rappeler();
    const sans = (r.a_rattacher || []).length;
    messageImport(`${r.changements.length} changement${r.changements.length > 1 ? 's' : ''} appliqué${r.changements.length > 1 ? 's' : ''}`
      + (sans ? `, ${sans} tracé${sans > 1 ? 's' : ''} à rattacher (carte, onglet « À rattacher »)` : '') + '. « Mettre à jour le site » les publiera.', 'ok');
  } catch (err) {
    messageImport(err.message, 'erreur');
    $('di-appliquer').disabled = false;
  }
});

for (const b of document.querySelectorAll('dialog [data-fermer]')) b.addEventListener('click', () => b.closest('dialog').close());
window.addEventListener('beforeunload', e => { if (brouillons.size) e.preventDefault(); });
