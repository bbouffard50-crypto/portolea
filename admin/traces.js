/* Admin Portolea : tracés de Google Earth sans lieu (D026), en orange sur la carte et dans l'onglet « À rattacher ». Chacun se
   rattache à un lieu proche, devient un nouveau mouillage (en brouillon) ou est écarté. Chargé après admin.js et tableaux.js. */
'use strict';
const traces = () => (E && E.a_rattacher) || [];

function sommetsTrace(t) {
  return t.geometrie.type === 'Polygon' ? t.geometrie.coordinates : [t.geometrie.coordinates];
}

function centreTrace(t) {
  const s = sommetsTrace(t);
  return [s.reduce((a, p) => a + p[0], 0) / s.length, s.reduce((a, p) => a + p[1], 0) / s.length];
}

function milles([lon1, lat1], [lon2, lat2]) {
  const c = Math.cos(lat1 * Math.PI / 180);
  return 60 * Math.hypot(lat2 - lat1, (lon2 - lon1) * c);
}

function prochesDe(t, combien = 12) { // les lieux placés les plus proches, mouillages et ports d'abord
  const centre = centreTrace(t);
  return E.lieux.filter(x => x.lat !== null).map(x => [x, milles(centre, [x.lon, x.lat])])
    .sort((a, b) => (a[0].type === 'poi') - (b[0].type === 'poi') || a[1] - b[1]).slice(0, combien);
}

function bouton(texte, action, classe = 'a-bouton') {
  const b = el('button', { type: 'button', class: classe }, texte);
  b.addEventListener('click', action);
  return b;
}

function voirTrace(t) {
  basculer('carte');
  onglet('traces');
  if (!carte) return;
  const b = new maplibregl.LngLatBounds();
  sommetsTrace(t).forEach(p => b.extend(p));
  carte.fitBounds(b, { padding: 80, maxZoom: 15 });
}

function ligneTrace(t) {
  const message = el('p', { class: 'a-message', 'aria-live': 'polite' });
  const lieu = el('select', { 'aria-label': 'Lieu auquel rattacher le tracé' },
    ...prochesDe(t).map(([x, d]) => el('option', { value: x.k }, `${x.nom} · ${E.libelles[x.type]} · ${d.toFixed(1)} M`)));
  const nom = el('input', { 'aria-label': 'Nom du nouveau mouillage', placeholder: 'Nom du nouveau mouillage' });
  nom.value = /sans titre|untitled/i.test(t.nom) ? '' : t.nom;
  const agir = async corps => {
    message.className = 'a-message';
    message.textContent = 'Enregistrement…';
    try {
      const r = await api('api/trace', { id: t.id, ...corps });
      T = r.tableau;
      tFrais = true;
      charger(r.etat);
      rappeler();
    } catch (err) {
      message.className = 'a-message a-message--erreur';
      message.textContent = err.message;
    }
  };
  return el('li', { class: 'a-trace' },
    el('strong', {}, `${t.geometrie.type === 'Polygon' ? 'Zone' : 'Repère'} · ${t.nom || 'sans nom'}`),
    el('span', { class: 'a-aide' }, [t.raison, t.fichier].filter(Boolean).join(' · ')),
    bouton('Voir sur la carte', () => voirTrace(t), 'a-lien'),
    el('div', { class: 'a-trace__ligne' }, lieu, bouton('Rattacher', () => agir({ action: 'rattacher', cle: lieu.value }))),
    el('div', { class: 'a-trace__ligne' }, nom, bouton('Créer un mouillage', () => agir({ action: 'creer', nom: nom.value }))),
    deuxTemps('Écarter ce tracé', () => agir({ action: 'ignorer' })), message);
}

function majTracesCarte() {
  const source = carte && carte.getSource('traces');
  if (!source) return;
  source.setData({ type: 'FeatureCollection', features: traces().map(t => ({ type: 'Feature', properties: { nom: t.nom || 'sans nom' },
    geometry: t.geometrie.type === 'Polygon' ? { type: 'Polygon', coordinates: [[...t.geometrie.coordinates, t.geometrie.coordinates[0]]] }
      : t.geometrie })) });
}

function afficherTraces() {
  const n = traces().length;
  $('onglet-traces').hidden = !n && ongletActif !== 'traces';
  $('onglet-traces').textContent = `À rattacher (${n})`;
  $('t-traces').hidden = !n;
  $('t-traces').textContent = `${n} tracé${n > 1 ? 's' : ''} Google Earth à rattacher`;
  $('liste-traces').replaceChildren(...(n ? traces().map(ligneTrace) : [el('li', { class: 'a-aide' }, 'Aucun tracé en attente.')]));
  majTracesCarte();
}

function coucheTraces() {
  carte.addSource('traces', { type: 'geojson', data: { type: 'FeatureCollection', features: [] } });
  const polygone = ['==', ['geometry-type'], 'Polygon'];
  carte.addLayer({ id: 'traces-aplat', type: 'fill', source: 'traces', filter: polygone, paint: { 'fill-color': '#e8590c', 'fill-opacity': 0.25 } });
  carte.addLayer({ id: 'traces-trait', type: 'line', source: 'traces', filter: polygone,
    paint: { 'line-color': '#e8590c', 'line-width': 2, 'line-dasharray': [2, 1] } });
  carte.addLayer({ id: 'traces-point', type: 'circle', source: 'traces', filter: ['==', ['geometry-type'], 'Point'],
    paint: { 'circle-color': '#e8590c', 'circle-radius': 6, 'circle-stroke-color': '#ffffff', 'circle-stroke-width': 2 } });
  majTracesCarte();
}

if (carte) {
  if (carte.isStyleLoaded()) coucheTraces();
  else carte.on('load', coucheTraces);
}
document.addEventListener('etat', afficherTraces);
$('onglet-traces').addEventListener('click', () => onglet('traces'));
$('t-traces').addEventListener('click', () => { basculer('carte'); onglet('traces'); });
