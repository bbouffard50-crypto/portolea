// /api/recherche-vide : la clé KV expire au bout d'un an (registre RGPD #2), rien d'autre que le texte normalisé (node --test site/tests/).
import assert from 'node:assert';
import { test } from 'node:test';
import { onRequestPost, nettoyer } from '../../functions/api/recherche-vide.js';

test('compte la recherche avec une durée de vie d’un an', async () => {
  const ecrits = [];
  const env = { RECHERCHES: { get: async () => '2', put: async (k, v, o) => { ecrits.push([k, v, o]); } } };
  const r = await onRequestPost({ env, request: new Request('https://portolea.com/api/recherche-vide', { method: 'POST', body: JSON.stringify({ q: 'Marigot Bay', l: 'en' }) }) });
  assert.equal(r.status, 204);
  assert.deepEqual(ecrits.map(([k, v]) => [k, v]), [['en:marigot bay', '3']]);
  assert.equal(ecrits[0][2].expirationTtl, 365 * 24 * 3600);
});

test('normalise sans garder d’accent ni de ponctuation', () => {
  assert.equal(nettoyer('  Anse à l’Âne, Martinique !! '), 'anse a l ane martinique');
});
