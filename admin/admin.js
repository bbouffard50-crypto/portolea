/* Admin Portolea (admin/serveur.py) : carte des lieux, fiche d'un lieu et services de son port, îles et zones. */
'use strict';
const COULEURS = { mouillage: '#0a7872', port_marina: '#0a5b7c', reparation: '#a86c00', poi: '#647c8a' };
const PUB = { publie: 'Publié', brouillon: 'Brouillon', archive: 'Archivé' };
const NIVEAU = { pays: 'Pays', region: 'Région', archipel: 'Archipel', ile: 'Île' };
const RANG = { pays: 0, region: 1, archipel: 2, ile: 3 };
const VALEURS = { oui: 'Oui', non: 'Non', '?': 'À confirmer' };
const $ = id => document.getElementById(id);

let E = null;                       // état servi par /api/etat
let zones = {}, parCle = {}, nb = {}; // zone par clé, lieu par clé, nombre de lieux par zone (sous-zones comprises)
let carte = null, repere = null;
let polygones = [], polygone = [], dessin = false; // zone de mouillage (D026) : polygones tracés, puis celui en cours (sommets [lon, lat])
let ouvert = null;                  // { genre: 'lieu' | 'zone', x } en cours de modification
let sale = false, ajout = false, ongletActif = 'lieux';
let fiab = {};                      // fiabilité par clé de lieu (/api/fiabilite, D142) : { note, raisons, verifiee_le, … }
const verifieesIci = {};            // clé → date cochée dans cette session, appliquée sur l'état reçu (en ligne : celui de la nuit)

function el(tag, attrs = {}, ...enfants) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === 'class') n.className = v; else if (v !== null && v !== undefined) n.setAttribute(k, v);
  }
  n.append(...enfants.filter(x => x !== null && x !== undefined));
  return n;
}

// sans accents ni ponctuation : « trois rivieres sainte luce », le chemin de la fiche ou son URL trouvent « Trois-Rivières, Sainte-Luce »
const norm = s => s.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/^\w+:\/\/[^/]+/, '').replace(/[^a-z0-9]+/g, ' ').trim();
const nombre = v => { const n = parseFloat(String(v).replace(',', '.')); return Number.isFinite(n) ? n : null; };
const dateFr = iso => iso.split('-').reverse().join('/');
const parNom = (a, b) => a.localeCompare(b, 'fr');

async function api(chemin, corps) {
  const options = corps === undefined ? {} :
    { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corps) };
  let r;
  try { r = await fetch(chemin, options); } catch {
    throw new Error('Le serveur ne répond pas : relancer « Administrer Portolea.command ».');
  }
  if (r.status === 401) location.reload(); // session expirée : la page de connexion
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.erreur || `Erreur ${r.status}`);
  return j;
}

function cheminZone(k) { // « Les Saintes › Terre-de-Haut », sans le pays
  const noms = [];
  for (let z = zones[k]; z && z.niveau !== 'pays'; z = zones[z.parent]) noms.unshift(z.nom);
  return noms.join(' › ');
}
const nomPays = k => zones[zones[k].pays].nom;
const ou = x => [cheminZone(x.zone), nomPays(x.zone)].filter(Boolean).join(', ');
function dansZone(x, k) { for (let z = x.zone; z; z = zones[z].parent) if (z === k) return true; return false; }
const lesPays = () => E.zones.filter(z => z.niveau === 'pays').sort((a, b) => parNom(a.nom, b.nom));
const sousZones = p => E.zones.filter(z => z.pays === p && z.niveau !== 'pays').map(z => [z, cheminZone(z.k)])
  .sort((a, b) => parNom(a[1], b[1]));

function remplir(select, options) {
  const v = select.value;
  select.replaceChildren(...options.map(([val, txt]) => el('option', { value: val }, txt)));
  select.value = options.some(([val]) => val === v) ? v : options[0][0];
}

function charger(etat) {
  E = etat;
  zones = Object.fromEntries(E.zones.map(z => [z.k, z]));
  parCle = Object.fromEntries(E.lieux.map(x => [x.k, x]));
  nb = {};
  for (const x of E.lieux) for (let k = x.zone; k; k = zones[k].parent) nb[k] = (nb[k] || 0) + 1;
  remplir($('f-pays'), [['', 'Tous les pays'], ...lesPays().map(z => [z.k, z.nom])]);
  remplir($('f-type'), [['', 'Tous les types'], ...Object.entries(E.libelles)]);
  $('l-zone').replaceChildren(...lesPays().map(p => el('optgroup', { label: p.nom },
    el('option', { value: p.k }, `${p.nom} (sans île précise)`),
    ...sousZones(p.k).map(([z, c]) => el('option', { value: z.k }, `${c} (${NIVEAU[z.niveau].toLowerCase()})`)))));
  const n = f => E.lieux.filter(f).length;
  $('compte').textContent = `${E.lieux.length} lieux · ${n(x => x.coord !== 'ok')} positions à vérifier ou absentes · `
    + `${n(x => x.pub !== 'publie')} hors du site`;
  afficherLieux();
  afficherZones();
  if (ongletActif === 'zones') majCarte(E.lieux);
  document.dispatchEvent(new Event('etat')); // tableaux.js
  if (!Object.keys(fiab).length) chargerFiabilite();
}

async function chargerFiabilite() {
  try {
    const r = await api('api/fiabilite');
    fiab = Object.fromEntries(r.fiches.map(f => [f.k, f]));
    for (const [k, jour] of Object.entries(verifieesIci)) verifieeIci(fiab[k], jour, r.indicateurs);
    document.dispatchEvent(new CustomEvent('fiabilite', { detail: r })); // sources.js
    afficherLieux();
    if (ouvert && ouvert.genre === 'lieu') ligneFiabilite(ouvert.x);
  } catch { /* sans fiabilité : la liste s'affiche sans note */ }
}

function verifieeIci(f, jour, ind) { // la fiche cochée le `jour` : ce que noter() (etl/fiabilite.py) dirait, sans attendre le recalcul
  if (!f || (f.verifiee_le || '') >= jour) return;
  if (!f.verifiee) ind.verifiees += 1;
  if (!f.verifiee_le) { f.enjeu -= 1; if (!f.relue) ind.jamais_verifiees -= 1; }
  f.verifiee_le = jour; f.verifiee = true;
  f.raisons = f.raisons.filter(r => !/^(jamais vérifiée|vérifiée le )/.test(r));
  if (f.note === 'B' && !f.attente_site) { ind.notes.B -= 1; ind.notes.A += 1; f.note = 'A'; }
}

function ligneFiabilite(x) {
  const f = fiab[x.k];
  $('l-fiabilite').textContent = !x.k ? 'Nouvelle fiche : à vérifier contre ses sources.' : f
    ? `Note ${f.note}${f.raisons.length ? ` · ${f.raisons.join(' · ')}` : ' · rien à signaler'}` +
      (x.verifiee_le ? ` · vérifiée le ${dateFr(x.verifiee_le)}` : f.relue ? ' · fiche relue' : '')
    : x.verifiee_le ? `Vérifiée le ${dateFr(x.verifiee_le)}` : 'Jamais vérifiée.';
  etatSection('l-sec-fiabilite', !x.k ? '' : f ? `note ${f.note}${x.verifiee_le || f.relue ? ', vérifiée' : ', jamais vérifiée'}`
    : x.verifiee_le ? 'vérifiée' : 'jamais vérifiée');
}

function filtres() {
  const q = norm($('q').value), pays = $('f-pays').value, type = $('f-type').value, coord = $('f-coord').value, pub = $('f-pub').value;
  const note = $('f-note').value;
  const fiable = x => !note || (note === 'jamais' ? fiab[x.k] && !fiab[x.k].verifiee_le && !fiab[x.k].relue : (fiab[x.k] || {}).note === note);
  return E.lieux.filter(x => (!q || norm(`${x.nom} ${x.url || ''}`).includes(q)) && (!pays || zones[x.zone].pays === pays)
    && (!type || x.type === type) && (!coord || x.coord === coord) && (!pub || x.pub === pub) && fiable(x));
}

function badges(x) {
  const b = [];
  if (x.coord !== 'ok') b.push([x.coord, x.coord === 'nc' ? 'sans position' : 'à vérifier']);
  if (x.pub !== 'publie') b.push([x.pub, PUB[x.pub].toLowerCase()]);
  if (x.modifie_le) b.push(['modifie', 'modifié']);
  const out = b.map(([c, t]) => el('span', { class: `a-badge a-badge--${c}` }, t));
  const f = fiab[x.k];
  if (f && f.note !== 'A') out.push(el('span', { class: `a-badge a-badge--${f.note}`, title: f.raisons.join(' · ') }, f.note));
  return out;
}

function afficherLieux() {
  const liste = filtres().sort((a, b) => parNom(nomPays(a.zone), nomPays(b.zone)) || parNom(a.nom, b.nom));
  $('n-lieux').textContent = `${liste.length} lieu${liste.length > 1 ? 'x' : ''}`;
  $('liste-lieux').replaceChildren(...liste.map(x => el('li', {}, el('button', { type: 'button', 'data-k': x.k },
    el('span', { class: 'a-liste__nom' }, x.nom, ...badges(x)),
    el('span', { class: 'a-liste__sous' }, `${E.libelles[x.type]} · ${ou(x)}`)))));
  if (ongletActif === 'lieux') majCarte(liste);
}

function majCarte(liste) {
  const source = carte && carte.getSource('lieux');
  if (!source) return;
  source.setData({ type: 'FeatureCollection', features: liste.filter(x => x.lat !== null).map(x => ({ type: 'Feature',
    geometry: { type: 'Point', coordinates: [x.lon, x.lat] }, properties: { k: x.k, nom: x.nom, type: x.type, coord: x.coord, pub: x.pub } })) });
}

function boutonZone(z) {
  const n = nb[z.k] || 0, modifie = z.modifie_le ? el('span', { class: 'a-badge a-badge--modifie' }, 'modifiée') : null;
  return el('li', {}, el('button', { type: 'button', 'data-z': z.k, style: `padding-left: ${8 + 18 * RANG[z.niveau]}px` },
    el('span', { class: z.niveau === 'pays' ? 'a-liste__nom a-liste__pays' : 'a-liste__nom' }, z.nom, modifie),
    el('span', { class: 'a-liste__sous' }, `${NIVEAU[z.niveau]} · ${n} lieu${n > 1 ? 'x' : ''}`)));
}

function afficherZones() {
  const q = norm($('q-zones').value), items = [];
  for (const p of lesPays()) {
    const sous = sousZones(p.k).filter(([, c]) => !q || norm(c).includes(q));
    if (q && !sous.length && !norm(p.nom).includes(q)) continue;
    items.push(boutonZone(p), ...sous.map(([z]) => boutonZone(z)));
  }
  $('liste-zones').replaceChildren(...items);
}

function montrer(vue) {
  if (vue !== 'liste' && $('section-fiches').classList.contains('a-fiches--carte')) $('fiches-liste').click(); // téléphone : la fiche s'ouvre dans la liste
  $('vues').hidden = vue !== 'liste';
  $('form-lieu').hidden = vue !== 'lieu';
  $('form-zone').hidden = vue !== 'zone';
  $('l-message').textContent = $('z-message').textContent = '';
}

function abandonner() { return !sale || confirm('Abandonner les modifications non enregistrées ?'); }

function message(f, texte, erreur) {
  const m = $(`${f}-message`);
  m.textContent = texte;
  m.className = `a-message a-message--${erreur ? 'erreur' : 'ok'}`;
}

function rappeler() { // des changements attendent le site d'essai : bouton et entrée « Publier » marqués
  $('construire').classList.add('a-bouton--rappel');
  $('voir-publier').classList.add('a-menu__rappel');
}

// ---- Sections dépliables d'une fiche (lieu ou zone) : titre, état court en gris, Identité ouverte par défaut ----

function etatSection(id, texte) { $(id).querySelector('summary small').textContent = texte; }

function deplier(form, section) { // Identité dépliée, les autres repliées, sauf celle demandée (ou la liste à garder après un enregistrement)
  const ouvertes = Array.isArray(section) ? section : ['identite', section];
  for (const d of $(form).querySelectorAll('.a-fiche__section')) d.open = ouvertes.includes(d.dataset.section);
  if (typeof section === 'string') $(form).querySelector(`[data-section="${section}"]`).scrollIntoView({ block: 'start' });
}

const sectionsOuvertes = form => [...$(form).querySelectorAll('.a-fiche__section[open]')].map(d => d.dataset.section);

function casesActivites(conteneur, choisies) {
  conteneur.replaceChildren(...E.activites.map(([c, libelle]) => el('label', {},
    el('input', { type: 'checkbox', value: c, checked: choisies.includes(c) ? '' : null }), libelle)));
}
const activitesCochees = conteneur => [...conteneur.querySelectorAll('input:checked')].map(i => i.value);

// ---- Lieu ----

const typeChoisi = () => $('l-type').selectedOptions[0]?.dataset.type;

function aidePosition() {
  $('l-aide-position').textContent = $('l-coord').value === 'nc' ? 'Cliquez sur la carte pour placer ce lieu.'
    : 'Glissez le repère magenta sur la carte, ou saisissez des degrés décimaux (ex. 14.4711 et -60.8702).';
  etatSection('l-sec-position', { ok: 'position vérifiée', approx: 'à vérifier', nc: 'inconnue' }[$('l-coord').value]);
}

function placerRepere(centrer) {
  if (!carte) return;
  const lat = nombre($('l-lat').value), lon = nombre($('l-lon').value);
  if ($('l-coord').value === 'nc' || lat === null || lon === null) {
    if (repere) repere.remove();
    repere = null;
    return;
  }
  if (!repere) {
    repere = new maplibregl.Marker({ color: '#9e2168', draggable: true }).setLngLat([lon, lat]).addTo(carte);
    repere.on('dragend', () => poser(repere.getLngLat()));
  } else repere.setLngLat([lon, lat]);
  if (centrer) carte.flyTo({ center: [lon, lat], zoom: Math.max(carte.getZoom(), 14) });
}

function majPolygone() {
  const source = carte && carte.getSource('polygone');
  if (!source) return;
  const anneaux = [...polygones, ...(polygone.length >= 3 ? [polygone] : [])].map(a => [[...a, a[0]]]);
  source.setData({ type: 'FeatureCollection', features: [
    ...anneaux.map(a => ({ type: 'Feature', geometry: { type: 'Polygon', coordinates: a }, properties: {} })),
    ...polygone.map(p => ({ type: 'Feature', geometry: { type: 'Point', coordinates: p }, properties: {} })),
  ] });
  const faits = polygones.length ? `${polygones.length} polygone(s) tracé(s). ` : '';
  $('l-aide-polygone').textContent = dessin ? `${faits}Tracé en cours : ${polygone.length} sommet(s). Cliquez sur la carte pour ajouter un sommet, puis « Terminer ».`
    : polygone.length ? `${faits}Polygone en attente : ${polygone.length} sommets.`
    : polygones.length ? `${faits}Le point d’un mouillage délimité devient le centre de sa zone à l’enregistrement ; « Tracer » ajoute un polygone (de l’autre côté d’un îlet).`
    : 'Pas de zone : la fiche n’a que son point.';
  $('l-polygone-dessiner').textContent = dessin ? 'Terminer le tracé' : polygone.length ? 'Reprendre le tracé'
    : polygones.length ? 'Tracer un autre polygone' : 'Tracer la zone de mouillage';
  $('l-polygone-dessiner').setAttribute('aria-pressed', String(dessin));
}

function poser(p) { // position choisie à la souris : vérifiée par le fondateur
  $('l-lat').value = p.lat.toFixed(6);
  $('l-lon').value = p.lng.toFixed(6);
  $('l-coord').value = 'ok';
  sale = true;
  aidePosition();
  placerRepere(false);
}

function choix(id, options, valeur, etiquette) {
  const s = el('select', { id, 'aria-label': etiquette }, ...options.map(([v, t]) => el('option', { value: v }, t)));
  s.value = valeur;
  return s;
}

async function servicesPort(x) {
  $('l-services').hidden = typeChoisi() !== 'port_marina' || !E.services.length;
  $('l-services-lignes').replaceChildren();
  if (!E.services.length) return;
  let s = { auto: {}, fondateur: {} };
  if (x.k) {
    try { s = await api(`api/services?lieu=${encodeURIComponent(x.k)}`); } catch (err) { message('l', err.message, true); }
  }
  if (ouvert?.x !== x) return; // un autre lieu a été ouvert entre-temps
  for (const [cle, libelle, avecTarif] of E.services) {
    const [valeur, tarif] = s.auto[cle] || ['', ''];
    $('l-services-lignes').append(el('span', {}, libelle),
      choix(`s-${cle}`, [['', `Auto : ${(VALEURS[valeur] || 'inconnu').toLowerCase()}`], ...Object.entries(VALEURS)],
        s.fondateur[cle] || '', libelle));
    if (avecTarif) {
      $('l-services-lignes').append(choix(`s-${cle}_tarif`, [['', `Tarif auto : ${tarif || 'inconnu'}`], ['gratuit', 'Gratuit'],
        ['payant', 'Payant']], s.fondateur[`${cle}_tarif`] || '', `${libelle} : tarif`));
    }
  }
}

// Sources de la fiche (D106, D107) : la sienne, puis celles de ses zones et de son pays (data/review/sources-reference.csv)
const GENRES_SOURCE = { port: 'Port, marina', tourisme: 'Tourisme', evenements: 'Événements', administration: 'Administration',
  commune: 'Commune', parc: 'Parc, réserve', plongee: 'Plongée', mer: 'Affaires maritimes', meteo: 'Météo', douane: 'Douane',
  document: 'Document officiel', zmel: 'ZMEL, mouillages', sante: 'Santé, baignade', prefecture: 'Préfecture', ile: 'Île', web: 'Site' };
const STATUTS_SOURCE = { verifie: ['Vérifiée', 'modifie'], valide: ['Ajoutée ou validée par vous', 'modifie'], actif: ['En ligne', ''],
  a_verifier: ['À vérifier : ne cite pas le lieu', 'approx'], bloque: ['Bloquée : refuse les robots', 'approx'],
  mort: ['Morte : ne répond plus', 'archive'], ecarte: ['Plus suivie', 'brouillon'] };

function clesSources(x) { // la fiche, puis ses zones de la plus petite au pays
  const cles = [[x.k, 'Cette fiche']];
  for (let z = zones[x.zone]; z; z = zones[z.parent]) cles.push([z.k, `${NIVEAU[z.niveau] || 'Zone'} : ${z.nom}`]);
  return cles;
}

function ligneSource(s) {
  const [statut, classe] = STATUTS_SOURCE[s.statut] || [s.statut, ''];
  const suivi = s.statut === 'ecarte' ? 'Plus relue par la surveillance.'
    : ['mort', 'bloque'].includes(s.statut) && !s.vu ? 'Pas relue par la surveillance.'
      : s.vu ? `Relue le ${dateFr(s.vu)}${s.code && s.code !== 200 ? ` (réponse ${s.code === 999 ? 'refusée par robots.txt' : s.code})` : ''}`
        + (s.prochain ? `, prochaine fois le ${dateFr(s.prochain)}.` : '.') : 'Pas encore relue : elle le sera au prochain passage (chaque matin).';
  const change = s.changement ? `Changement repéré le ${dateFr(s.changement.date)} : « ${s.changement.extrait} »`
    : s.change ? `Dernier changement repéré le ${dateFr(s.change)}.` : s.vu ? 'Aucun changement repéré.' : '';
  const actions = el('div', { class: 'a-sources-lieu__actions' });
  const bouton = (action, texte) => el('button', { type: 'button', class: 'a-bouton', 'data-action': action, 'data-cle': s.cle, 'data-url': s.url }, texte);
  if (s.statut === 'ecarte') actions.append(bouton('suivre', 'Suivre de nouveau'));
  else actions.append(bouton('ne_plus_suivre', 'Ne plus suivre'));
  if (s.origine === 'recherche') actions.append(bouton('retirer', 'Retirer'));
  return el('div', { class: 'a-sources-lieu__ligne' },
    el('span', { class: 'a-liste__sous' }, GENRES_SOURCE[s.genre] || s.genre, el('span', { class: `a-badge${classe ? ` a-badge--${classe}` : ''}` }, statut)),
    el('a', { href: s.url, target: '_blank', rel: 'noopener noreferrer' }, s.url.replace(/^https?:\/\/(www\.)?/, '')),
    el('span', { class: 'a-aide' }, suivi), change ? el('span', { class: 'a-aide' }, change) : null, actions);
}

function afficherSources(x, sources) {
  const cles = clesSources(x), liste = $('l-sources-liste'), ecartees = $('l-sources-ecartees');
  liste.replaceChildren();
  ecartees.lastElementChild.replaceChildren();
  for (const [k, titre] of cles) {
    const siennes = sources.filter(s => s.cle === k && s.statut !== 'ecarte');
    liste.append(el('h3', { class: 'a-sources-lieu__titre' }, `${titre} (${siennes.length})`), ...siennes.map(ligneSource));
  }
  const plus = sources.filter(s => s.statut === 'ecarte'), n = sources.length - plus.length;
  etatSection('l-sec-sources', `${n} site${n > 1 ? 's' : ''} suivi${n > 1 ? 's' : ''}`);
  ecartees.hidden = !plus.length;
  ecartees.firstElementChild.textContent = `Plus suivies (${plus.length})`;
  ecartees.lastElementChild.append(...plus.map(ligneSource));
}

async function sourcesLieu(x) {
  $('l-sources').hidden = $('l-sec-sources').hidden = !x.k;
  etatSection('l-sec-sources', '');
  $('l-sources-liste').replaceChildren();
  $('l-sources-ecartees').hidden = true;
  $('l-sources-message').textContent = '';
  if (!x.k) return;
  const cles = clesSources(x);
  remplir($('l-source-pour'), cles);
  if (!$('l-source-genre').options.length) remplir($('l-source-genre'), Object.entries(GENRES_SOURCE));
  try {
    const r = await api(`api/sources-lieu?${cles.map(([k]) => `cle=${encodeURIComponent(k)}`).join('&')}`);
    if (ouvert?.x === x) afficherSources(x, r.sources);
  } catch (err) { if (ouvert?.x === x) message('l-sources', err.message, true); }
}

async function agirSource(corps) {
  const x = ouvert.x;
  corps.cles = clesSources(x).map(([k]) => k);
  message('l-sources', 'Enregistrement…');
  try {
    const r = await api('api/source-lieu', corps);
    if (ouvert?.x !== x) return;
    afficherSources(x, r.sources);
    message('l-sources', { ajouter: 'Adresse ajoutée : la surveillance la relira à son prochain passage.', retirer: 'Adresse retirée.',
      ne_plus_suivre: 'Adresse plus suivie.', suivre: 'Adresse de nouveau suivie.' }[corps.action]);
    if (corps.action === 'ajouter') $('l-source-url').value = '';
  } catch (err) { message('l-sources', err.message, true); }
}

async function ouvrirLieu(x, centrer, section) { // section : celle à déplier en plus d'Identité ('medias', 'pratique'…)
  if (!abandonner()) return;
  arreterAjout();
  ouvert = { genre: 'lieu', x };
  sale = false;
  montrer('lieu');
  $('l-titre').textContent = x.k ? x.nom : 'Nouveau point';
  $('l-cle').textContent = x.k ? [E.libelles[x.type], ou(x), x.modifie_le ? `dernière modification le ${dateFr(x.modifie_le)}` : null, `clé ${x.k}`]
    .filter(Boolean).join(' · ') : 'Créé en brouillon : il n’apparaît sur le site qu’une fois publié.';
  $('l-sec-medias').hidden = !x.k;
  $('l-nom').value = x.nom;
  const types = E.types.map(([libelle, type]) => [libelle, type, `${libelle} — ${E.libelles[type]}`]);
  if (!E.types.some(([libelle]) => libelle === x.sous_type)) {
    types.unshift([x.sous_type, x.type, `${E.libelles[x.type]} (d’origine${x.sous_type ? `, OSM ${x.sous_type}` : ''})`]);
  }
  $('l-type').replaceChildren(...types.map(([v, t, txt]) => el('option', { value: v, 'data-type': t }, txt)));
  $('l-type').value = x.sous_type;
  $('l-zone').value = x.zone;
  $('l-lat').value = x.lat ?? '';
  $('l-lon').value = x.lon ?? '';
  $('l-coord').value = x.coord;
  $('l-nature').value = x.nature || '';
  polygones = (x.polygone || []).map(a => a.map(p => p.slice()));
  polygone = [];
  dessin = false;
  majPolygone();
  $('l-pub').value = x.pub;
  $('l-note').value = x.note;
  $('l-description').value = x.description || '';
  casesActivites($('l-activites'), x.activites || []);
  etatSection('l-sec-texte', x.description ? 'votre texte' : 'texte tiré des guides');
  $('l-verifiee').checked = false;
  ligneFiabilite(x);
  $('l-voir').hidden = !x.url;
  if (x.url) $('l-voir').href = E.site + x.url;
  aidePosition();
  placerRepere(centrer);
  deplier('form-lieu', section);
  await Promise.all([servicesPort(x), sourcesLieu(x), garnirFiche(x, 'lieu')]);
}

function lePlusProche(lat, lon) {
  const c = Math.cos(lat * Math.PI / 180);
  let meilleur = null, d = Infinity;
  for (const x of E.lieux) {
    if (x.lat === null) continue;
    const e = (x.lat - lat) ** 2 + ((x.lon - lon) * c) ** 2;
    if (e < d) { d = e; meilleur = x; }
  }
  return meilleur;
}

async function nouveauPoint(p) {
  const proche = lePlusProche(p.lat, p.lng);
  await ouvrirLieu({ k: null, nom: '', type: 'mouillage', sous_type: 'Point de mouillage publié', zone: proche.zone,
    lat: +p.lat.toFixed(6), lon: +p.lng.toFixed(6), coord: 'ok', note: '', pub: 'brouillon', url: null, modifie_le: null }, false);
  $('l-nom').focus();
}

function demarrerAjout() {
  if (!abandonner()) return;
  sale = false;
  basculer('carte');
  fermer();
  ajout = true;
  $('ajouter').setAttribute('aria-pressed', 'true');
  $('bandeau-ajout').hidden = false;
  $('carte').classList.add('a-carte--ajout');
}

function arreterAjout() {
  ajout = false;
  $('ajouter').setAttribute('aria-pressed', 'false');
  $('bandeau-ajout').hidden = true;
  $('carte').classList.remove('a-carte--ajout');
}

async function enregistrerLieu(e) {
  e.preventDefault();
  const avant = ouvert.x, ouvertes = sectionsOuvertes('form-lieu');
  const corps = { k: ouvert.x.k, nom: $('l-nom').value, sous_type: $('l-type').value, zone_key: $('l-zone').value,
    lat: $('l-lat').value.replace(',', '.'), lon: $('l-lon').value.replace(',', '.'), coord_status: $('l-coord').value,
    statut_publication: $('l-pub').value, note: $('l-note').value, nature_repere: $('l-nature').value,
    zone: [...polygones, ...(polygone.length >= 3 ? [polygone] : [])],
    verifiee_le: $('l-verifiee').checked ? new Date().toISOString().slice(0, 10) : ouvert.x.verifiee_le || null };
  const texte = { description: $('l-description').value, activites: activitesCochees($('l-activites')) }; // api/lignes, après api/lieu
  dessin = false;
  if (!$('l-services').hidden) {
    corps.services = Object.fromEntries([...$('l-services-lignes').querySelectorAll('select')].map(s => [s.id.slice(2), s.value]));
  }
  const bouton = e.submitter;
  bouton.disabled = true;
  try {
    const r = await api('api/lieu', corps);
    if ($('l-verifiee').checked) verifieesIci[r.k] = corps.verifiee_le;
    sale = false;
    charger(r.etat);
    rappeler();
    chargerFiabilite(); // la note de la fiche enregistrée (en ligne : l'état de la nuit, la case cochée appliquée par-dessus)
    // description et activités passent par api/lignes (le tableau d'édition en série), avec les valeurs que la fiche vient d'écrire
    if (texte.description !== (avant.description || '') || JSON.stringify(texte.activites) !== JSON.stringify(avant.activites || [])) {
      const r2 = await api('api/lignes', { lieux: [{ ...origine('lieu', r.k), ...texte }], zones: [] });
      T = r2.tableau;
      tFrais = true;
      charger(r2.etat);
    }
    await ouvrirLieu(parCle[r.k], false, ouvertes);
    message('l', 'Enregistré. « Mettre à jour le site d’essai » (Publier) le fera apparaître sur le site.');
  } catch (err) {
    message('l', err.message, true);
  }
  bouton.disabled = false;
}

// ---- Zone ----

function cadrer(k) { // k vide : tous les lieux, dans tous les bassins (D114)
  const pts = E.lieux.filter(x => x.lat !== null && (!k || dansZone(x, k)));
  if (!carte || !pts.length) return;
  const b = new maplibregl.LngLatBounds();
  pts.forEach(x => b.extend([x.lon, x.lat]));
  carte.fitBounds(b, { padding: 60, maxZoom: 13 });
}

function ouvrirZone(z, section) {
  if (!abandonner()) return;
  arreterAjout();
  ouvert = { genre: 'zone', x: z };
  sale = false;
  if (repere) repere.remove();
  repere = null;
  montrer('zone');
  const pays = z.niveau === 'pays';
  $('z-titre').textContent = `${NIVEAU[z.niveau]} : ${z.nom}`;
  $('z-info').textContent = `${nb[z.k] || 0} lieux · clé : ${z.k}${z.modifie_le ? ` · modifiée le ${dateFr(z.modifie_le)}` : ''}`
    + (pays ? '. Le nom et le rattachement d’un pays ne se modifient pas.' : '');
  $('z-nom').value = z.nom;
  $('z-nom').disabled = pays;
  const parents = pays ? [['', 'Antilles']] : E.zones.filter(p => p.pays === z.pays && RANG[p.niveau] < RANG[z.niveau])
    .map(p => [p.k, p.niveau === 'pays' ? `${p.nom} (pays)` : `${cheminZone(p.k)} (${NIVEAU[p.niveau].toLowerCase()})`]);
  $('z-parent').replaceChildren(...parents.map(([v, t]) => el('option', { value: v }, t)));
  $('z-parent').value = z.parent || '';
  $('z-parent').disabled = pays;
  $('z-texte').value = z.texte;
  casesActivites($('z-activites'), z.activites || []);
  etatSection('z-sec-texte', z.texte ? 'votre texte' : 'vide');
  $('z-voir').href = E.site + z.url;
  deplier('form-zone', section);
  garnirFiche(z, 'zone');
  cadrer(z.k);
}

async function enregistrerZone(e) {
  e.preventDefault();
  const avant = ouvert.x, ouvertes = sectionsOuvertes('form-zone');
  const bouton = e.submitter;
  bouton.disabled = true;
  try {
    const activites = activitesCochees($('z-activites'));
    const r = await api('api/zone', { k: ouvert.x.k, nom: $('z-nom').value, parent: $('z-parent').value, texte: $('z-texte').value });
    sale = false;
    charger(r.etat);
    rappeler();
    if (JSON.stringify(activites) !== JSON.stringify(avant.activites || [])) { // les activités passent par api/lignes
      const r2 = await api('api/lignes', { lieux: [], zones: [{ ...origine('zone', r.k), activites }] });
      T = r2.tableau;
      tFrais = true;
      charger(r2.etat);
    }
    ouvrirZone(zones[r.k], ouvertes);
    message('z', 'Enregistré. « Mettre à jour le site d’essai » (Publier) le fera apparaître sur le site.');
  } catch (err) {
    message('z', err.message, true);
  }
  bouton.disabled = false;
}

// ---- Coquille (D141) : six entrées de menu, des sections à onglets, les écrans d'expert derrière « Outils » ----
// Chaque écran garde son identifiant « vue-<nom> » et son bouton « voir-<nom> » ; un écran se recharge quand on y revient.

const SECTIONS = { accueil: ['accueil'], fiches: ['carte'], communaute: ['moderation', 'avis', 'membres'], publier: ['publications'],
  campagne: ['campagnes', 'retours', 'annuaires', 'concurrents', 'partenaires', 'sorties'], outils: ['tableaux', 'sources', 'veracite'] };
const sectionDe = vue => Object.keys(SECTIONS).find(s => SECTIONS[s].includes(vue));
const derniereVue = {}; // par section, l'onglet ouvert la dernière fois
let vueActive = 'accueil', carteVue = false; // la carte, créée cachée, se recadre à sa première apparition

function basculer(vue) {
  const section = sectionDe(vue);
  if (!section) return;
  vueActive = vue;
  derniereVue[section] = vue;
  for (const s of Object.keys(SECTIONS)) {
    $(`section-${s}`).hidden = s !== section;
    for (const v of SECTIONS[s]) $(`vue-${v}`).hidden = v !== vue;
  }
  for (const b of document.querySelectorAll('#menu [data-vue], #menu [data-section]')) {
    b.setAttribute('aria-pressed', String(b.dataset.section ? b.dataset.section === section : sectionDe(b.dataset.vue) === section));
  }
  $('outils').classList.toggle('a-outils--actif', section === 'outils');
  if (section === 'outils') $('outils-titre').textContent = $(`voir-${vue}`).textContent;
  for (const b of document.querySelectorAll('.a-onglets--section [data-vue]')) b.setAttribute('aria-selected', String(b.dataset.vue === vue));
  $('outils').open = false;
  $('menu').classList.remove('a-menu--ouvert');
  $('menu-plus').setAttribute('aria-expanded', 'false');
  window.scrollTo(0, 0);
  document.dispatchEvent(new Event(vue)); // l'écran se recharge (plus de bouton « Rafraîchir »)
  if (vue !== 'carte' || !carte) return;
  carte.resize();
  if (!carteVue) carte.fitBounds([[-85, 9], [-59, 27.5]], { duration: 0 });
  carteVue = true;
}

// Sur téléphone, les tableaux deviennent des cartes : chaque cellule porte l'intitulé de sa colonne.
function etiqueterTableaux() {
  for (const t of document.querySelectorAll('.a-table--cartes')) {
    const tetes = t.tHead && t.tHead.rows[0] ? [...t.tHead.rows[0].cells].map(c => c.textContent.trim()) : [];
    for (const tr of (t.tBodies[0] || { rows: [] }).rows) {
      if (tr.cells.length < 2) continue;
      [...tr.cells].forEach((td, i) => { if (tetes[i] && td.dataset.etiquette !== tetes[i]) td.dataset.etiquette = tetes[i]; });
    }
  }
}

// ---- Page ----

function fermer() {
  ouvert = null;
  if (repere) repere.remove();
  repere = null;
  montrer('liste');
}

function onglet(nom) {
  ongletActif = nom;
  for (const n of ['lieux', 'zones', 'traces']) {
    $(`onglet-${n}`).setAttribute('aria-selected', String(n === nom));
    $(`vue-${n}`).hidden = n !== nom;
  }
  majCarte(nom === 'lieux' ? filtres() : E.lieux); // les filtres des lieux ne valent pas pour les îles
}

async function construire(e) {
  const bouton = e.currentTarget, etat = $('etat-site');
  bouton.disabled = true;
  etat.textContent = 'Mise à jour du site d’essai… (une dizaine de secondes)';
  try {
    const r = await api('api/construire', {});
    if (r.en_ligne) {
      bouton.classList.remove('a-bouton--rappel');
      $('voir-publier').classList.remove('a-menu__rappel');
      etat.replaceChildren('Mise en ligne lancée : dev.portolea.com sera à jour dans 5 à 10 minutes. ',
        el('a', { href: 'https://dev.portolea.com/fr/', target: '_blank', rel: 'noopener' }, 'Ouvrir dev ↗'));
    } else if (r.ok) {
      bouton.classList.remove('a-bouton--rappel');
      $('voir-publier').classList.remove('a-menu__rappel');
      etat.replaceChildren(`Site d’essai à jour (${r.duree} s). `,
        el('a', { href: `${E.site}/fr/`, target: '_blank', rel: 'noopener' }, 'Ouvrir le site ↗'),
        ' — il doit être lancé par « Ouvrir Portolea.command ».');
    } else {
      etat.replaceChildren('La mise à jour a échoué. ', el('details', {}, el('summary', {}, 'Détails'), el('pre', {}, r.sortie)));
    }
  } catch (err) {
    etat.textContent = err.message;
  }
  bouton.disabled = false;
}

// En ligne (codespace), OpenStreetMap refuse ses tuiles à l'admin (règle d'usage de ses serveurs bénévoles) : fond vectoriel
// d'OpenFreeMap, gratuit et sans clé, posé sous les couches de l'admin. En local, les tuiles d'OSM restent (D069).
const EN_LIGNE = !['localhost', '127.0.0.1'].includes(location.hostname);

function fondEnLigne() {
  fetch('https://tiles.openfreemap.org/styles/liberty').then(r => r.json()).then(s => {
    carte.setGlyphs(s.glyphs);
    carte.setSprite(s.sprite);
    for (const [id, source] of Object.entries(s.sources)) carte.addSource(id, source);
    for (const couche of s.layers) carte.addLayer(couche, 'osm');
  }).catch(() => carte.setLayoutProperty('osm', 'visibility', 'visible'));
}

function initCarte() {
  carte = new maplibregl.Map({
    container: 'carte', bounds: [[-85, 9], [-59, 27.5]], maxZoom: 18,
    style: {
      version: 8,
      sources: {
        osm: { type: 'raster', tiles: ['https://tile.openstreetmap.org/{z}/{x}/{y}.png'], tileSize: 256, maxzoom: 19,
               attribution: '© <a href="https://www.openstreetmap.org/copyright">contributeurs d’OpenStreetMap</a>' },
        balisage: { type: 'raster', tiles: ['https://tiles.openseamap.org/seamark/{z}/{x}/{y}.png'], tileSize: 256, maxzoom: 18,
                    attribution: 'balisage <a href="https://www.openseamap.org">OpenSeaMap</a>' },
        lieux: { type: 'geojson', data: { type: 'FeatureCollection', features: [] } },
        polygone: { type: 'geojson', data: { type: 'FeatureCollection', features: [] } },
      },
      layers: [
        { id: 'osm', type: 'raster', source: 'osm', layout: { visibility: EN_LIGNE ? 'none' : 'visible' } },
        { id: 'balisage', type: 'raster', source: 'balisage', minzoom: 10 },
        { id: 'polygone-aplat', type: 'fill', source: 'polygone', filter: ['==', ['geometry-type'], 'Polygon'],
          paint: { 'fill-color': '#9e2168', 'fill-opacity': 0.18 } },
        { id: 'polygone-trait', type: 'line', source: 'polygone', filter: ['==', ['geometry-type'], 'Polygon'],
          paint: { 'line-color': '#9e2168', 'line-width': 2 } },
        { id: 'polygone-sommets', type: 'circle', source: 'polygone', filter: ['==', ['geometry-type'], 'Point'],
          paint: { 'circle-color': '#ffffff', 'circle-radius': 4, 'circle-stroke-color': '#9e2168', 'circle-stroke-width': 2 } },
        { id: 'lieux', type: 'circle', source: 'lieux', paint: {
          'circle-color': ['match', ['get', 'type'], 'mouillage', COULEURS.mouillage, 'port_marina', COULEURS.port_marina,
            'reparation', COULEURS.reparation, COULEURS.poi],
          'circle-radius': ['interpolate', ['linear'], ['zoom'], 4, 4, 10, 6, 15, 8],
          'circle-stroke-color': ['match', ['get', 'coord'], 'approx', '#e8590c', '#ffffff'],
          'circle-stroke-width': ['match', ['get', 'coord'], 'approx', 2.5, 1.2],
          'circle-opacity': ['match', ['get', 'pub'], 'publie', 1, 'brouillon', 0.65, 0.3],
        } },
      ],
    },
  });
  carte.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'top-right');
  carte.addControl(new maplibregl.ScaleControl({ unit: 'nautical' }), 'bottom-left');
  carte.on('load', () => { if (E) majCarte(ongletActif === 'lieux' ? filtres() : E.lieux); });
  if (EN_LIGNE) carte.on('load', fondEnLigne);
  const bulle = new maplibregl.Popup({ closeButton: false, closeOnClick: false, offset: 8 });
  carte.on('mousemove', 'lieux', e => {
    carte.getCanvas().style.cursor = 'pointer';
    bulle.setLngLat(e.features[0].geometry.coordinates).setText(e.features[0].properties.nom).addTo(carte);
  });
  carte.on('mouseleave', 'lieux', () => { carte.getCanvas().style.cursor = ''; bulle.remove(); });
  carte.on('click', e => {
    if (ajout) return nouveauPoint(e.lngLat);
    if (dessin && ouvert?.genre === 'lieu') {
      polygone.push([+e.lngLat.lng.toFixed(6), +e.lngLat.lat.toFixed(6)]);
      sale = true;
      return majPolygone();
    }
    const p = e.point, f = carte.queryRenderedFeatures([[p.x - 6, p.y - 6], [p.x + 6, p.y + 6]], { layers: ['lieux'] })[0];
    if (f) {
      if (ouvert?.x.k !== f.properties.k) ouvrirLieu(parCle[f.properties.k], false);
    } else if (ouvert?.genre === 'lieu' && $('l-coord').value === 'nc') {
      poser(e.lngLat);
    }
  });
}

if (window.maplibregl) initCarte();
else $('carte').append(el('p', { class: 'a-aide' }, 'Carte indisponible (pas de connexion ?) : les formulaires restent utilisables.'));

for (const id of ['q', 'f-pays', 'f-type', 'f-coord', 'f-pub', 'f-note']) $(id).addEventListener('input', afficherLieux);
$('q-zones').addEventListener('input', afficherZones);
$('onglet-lieux').addEventListener('click', () => onglet('lieux'));
$('onglet-zones').addEventListener('click', () => onglet('zones'));
$('deconnexion').addEventListener('click', () => { if (abandonner()) api('api/deconnexion', {}).finally(() => location.reload()); });
$('liste-lieux').addEventListener('click', e => { const b = e.target.closest('[data-k]'); if (b) ouvrirLieu(parCle[b.dataset.k], true); });
$('liste-zones').addEventListener('click', e => { const b = e.target.closest('[data-z]'); if (b) ouvrirZone(zones[b.dataset.z]); });
for (const b of document.querySelectorAll('[data-retour]')) {
  b.addEventListener('click', () => { if (abandonner()) { sale = false; fermer(); } });
}
$('l-sources').addEventListener('input', e => e.stopPropagation()); // une source s'enregistre seule, pas avec la fiche
$('l-sources').addEventListener('click', e => {
  const b = e.target.closest('[data-action]');
  if (!b) return;
  if (b.dataset.action === 'retirer' && !confirm(`Retirer ${b.dataset.url} de la liste ?`)) return;
  agirSource({ action: b.dataset.action, cle: b.dataset.cle, url: b.dataset.url });
});
$('l-source-ajouter').addEventListener('click', () => agirSource({ action: 'ajouter', cle: $('l-source-pour').value,
  url: $('l-source-url').value, genre: $('l-source-genre').value }));
$('l-source-url').addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); $('l-source-ajouter').click(); } });
for (const f of ['form-lieu', 'form-zone']) $(f).addEventListener('input', () => { sale = true; });
for (const id of ['bloc-medias', 'l-pratique']) $(id).addEventListener('input', e => e.stopPropagation()); // s'enregistrent seuls (tableaux.js)
for (const f of ['form-lieu', 'form-zone']) $(f).addEventListener('keydown', e => { // Entrée dans ces champs ne soumet pas la fiche
  if (e.key !== 'Enter' || !e.target.matches('input') || !e.target.closest('#bloc-medias, #l-pratique')) return;
  e.preventDefault();
  if (e.target.id === 'dm-lien') $('dm-video').click();
});
$('form-lieu').addEventListener('submit', enregistrerLieu);
$('form-zone').addEventListener('submit', enregistrerZone);
$('l-type').addEventListener('change', () => { $('l-services').hidden = typeChoisi() !== 'port_marina' || !E.services.length; });
$('l-coord').addEventListener('change', () => { aidePosition(); placerRepere(true); });
$('l-polygone-dessiner').addEventListener('click', () => {
  dessin = !dessin;
  if (!dessin && polygone.length >= 3) { polygones.push(polygone); polygone = []; } // « Terminer » range le polygone
  majPolygone();
});
$('l-polygone-effacer').addEventListener('click', () => { polygones = []; polygone = []; dessin = false; sale = true; majPolygone(); });
for (const id of ['l-lat', 'l-lon']) $(id).addEventListener('change', () => placerRepere(true));
$('ajouter').addEventListener('click', () => (ajout ? arreterAjout() : demarrerAjout()));
$('construire').addEventListener('click', construire);
$('menu').addEventListener('click', e => {
  const b = e.target.closest('button[data-vue], button[data-section]');
  if (b) basculer(b.dataset.vue || derniereVue[b.dataset.section] || SECTIONS[b.dataset.section][0]);
});
for (const o of document.querySelectorAll('.a-onglets--section')) {
  o.addEventListener('click', e => { const b = e.target.closest('[data-vue]'); if (b) basculer(b.dataset.vue); });
}
$('menu-plus').addEventListener('click', () => {
  const ouvert = $('menu').classList.toggle('a-menu--ouvert');
  $('menu-plus').setAttribute('aria-expanded', String(ouvert));
  $('outils').open = ouvert;  // sur téléphone, la feuille montre la liste Outils à plat (son résumé est caché)
});
document.addEventListener('click', e => { if (!e.target.closest('#outils, #menu-plus')) $('outils').open = false; });
for (const [id, surCarte] of [['fiches-liste', false], ['fiches-carte', true]]) {
  $(id).addEventListener('click', () => { // téléphone : la liste ou la carte, pas les deux
    $('section-fiches').classList.toggle('a-fiches--carte', surCarte);
    $('fiches-liste').setAttribute('aria-pressed', String(!surCarte));
    $('fiches-carte').setAttribute('aria-pressed', String(surCarte));
    if (surCarte && carte) carte.resize();
  });
}
new MutationObserver(() => { clearTimeout(etiqueterTableaux.minuteur); etiqueterTableaux.minuteur = setTimeout(etiqueterTableaux, 50); })
  .observe(document.body, { childList: true, subtree: true });
document.addEventListener('keydown', e => { if (e.key === 'Escape' && ajout) arreterAjout(); });
window.addEventListener('beforeunload', e => { if (sale) e.preventDefault(); });

api('api/etat').then(etat => { charger(etat); cadrer(''); }).catch(err => { $('compte').textContent = err.message; });
basculer('accueil');
