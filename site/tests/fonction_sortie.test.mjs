// /api/sortie (D119) : un compteur par jour, démarche, domaine et fiche ; rien d'autre (node --test site/tests/).
import assert from 'node:assert';
import { test } from 'node:test';
import { onRequestPost, cle } from '../../functions/api/sortie.js';

const env = (depart, ecrits) => ({ SORTIES: { get: async () => depart, put: async (k, v, o) => { ecrits.push([k, v, o]); } } });
const requete = (corps, origine = 'https://portolea.com') => new Request('https://portolea.com/api/sortie',
  { method: 'POST', headers: { Origin: origine }, body: JSON.stringify(corps) });

test('compte le clic par jour, démarche, domaine et fiche', async () => {
  const ecrits = [];
  const r = await onRequestPost({ env: env('4', ecrits), request: requete({ t: 'clearance', u: 'https://www.sailclear.com/fr/', l: 'sainte-lucie/marigot-bay' }) });
  assert.equal(r.status, 204);
  assert.equal(ecrits.length, 1);
  assert.match(ecrits[0][0], /^\d{4}-\d{2}-\d{2}\|clearance\|sailclear\.com\|sainte-lucie\/marigot-bay$/);
  assert.equal(ecrits[0][1], '5');
  assert.deepEqual(ecrits[0][2], { metadata: { n: 5 } });
});

test('ignore un clic venu d’un autre site', async () => {
  const ecrits = [];
  await onRequestPost({ env: env(null, ecrits), request: requete({ t: 'reservation', u: 'https://marina.com', l: 'x' }, 'https://ailleurs.com') });
  assert.equal(ecrits.length, 0);
});

test('refuse une démarche, une adresse ou une fiche inconnues', () => {
  const d = new Date('2026-12-16T12:00:00Z');
  assert.equal(cle({ t: 'reservation', u: 'https://marina.com/book', l: 'sainte-lucie/rodney-bay-marina' }, d), '2026-12-16|reservation|marina.com|sainte-lucie/rodney-bay-marina');
  assert.equal(cle({ t: 'pub', u: 'https://a.com', l: 'x' }, d), null);
  assert.equal(cle({ t: 'clearance', u: 'javascript:alert(1)', l: 'x' }, d), null);
  assert.equal(cle({ t: 'clearance', u: 'https://a.com', l: '../admin' }, d), null);
  assert.equal(cle({ t: 'clearance', u: 'https://a.com', l: 'a//b' }, d), null);
  assert.equal(cle({ t: 'clearance', u: 'https://a.com', l: '/a' }, d), null);
});
