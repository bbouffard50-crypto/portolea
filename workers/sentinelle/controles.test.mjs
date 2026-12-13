// node --test workers/sentinelle/controles.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { courriel, decider, verifier } from './controles.js';

const env = { SITE: 'https://dev.portolea.com/', METEO: 'https://portolea-meteo.pages.dev', SUPABASE_URL: 'https://x.supabase.co/', SUPABASE_CLE: 'anon',
  CF_ACCESS_CLIENT_ID: 'id', CF_ACCESS_CLIENT_SECRET: 's' };
const faux = (statuts, produite) => async (url, o = {}) => {
  if (url.startsWith(env.METEO)) return { json: async () => ({ produite }) };
  if (url.startsWith(env.SUPABASE_URL)) { assert.equal(o.headers.apikey, 'anon'); return { status: statuts[url] ?? 200 }; }
  assert.equal(o.headers['CF-Access-Client-Id'], 'id');
  return { status: statuts[new URL(url).pathname] ?? 200 };
};
const recent = new Date(Date.now() - 3 * 3600e3).toISOString().slice(0, 16) + 'Z';

test('tout va bien', async () => {
  assert.deepEqual(await verifier(env, faux({ '/assets/carte/carriacou.pmtiles': 206, '/api/recherche-vide': 204 }, recent)), []);
});

test('page en panne et météo vieille', async () => {
  const vieux = new Date(Date.now() - 30 * 3600e3).toISOString();
  const e = await verifier(env, faux({ '/assets/carte/carriacou.pmtiles': 206, '/api/recherche-vide': 204, '/fr/': 502 }, vieux));
  assert.deepEqual(e, ['Accueil : réponse 502', 'Météo vieille de 30 h']);
});

test('authentification Supabase en panne (audit D100)', async () => {
  const e = await verifier(env, faux({ '/assets/carte/carriacou.pmtiles': 206, '/api/recherche-vide': 204, 'https://x.supabase.co/auth/v1/health': 503 }, recent));
  assert.deepEqual(e, ['Authentification Supabase : réponse 503']);
  assert.deepEqual(await verifier({ ...env, SUPABASE_URL: undefined }, faux({ '/assets/carte/carriacou.pmtiles': 206, '/api/recherche-vide': 204 }, recent)), []);
});

test('alerte au 2e échec, une seule fois, puis rétablissement', () => {
  let s = { echecs: 0, alerte: false };
  let r = decider(s, ['x'], 't1'); assert.equal(r.message, null); s = r.etat;
  r = decider(s, ['x'], 't2'); assert.equal(r.message.titre, 'Portolea : problème détecté'); s = r.etat;
  r = decider(s, ['x'], 't3'); assert.equal(r.message, null); s = r.etat;
  r = decider(s, [], 't4'); assert.match(r.message.texte, /depuis t1/); assert.deepEqual(r.etat, { echecs: 0, alerte: false });
  assert.deepEqual(decider(r.etat, [], 't5'), { etat: { echecs: 0, alerte: false }, message: null });  // rien à écrire
});

test('courriel lisible', () => {
  const brut = courriel('sentinelle@portolea.com', 'moi@gmail.com', 'Portolea : rétabli', 'Météo : ok', 'abc', 'Thu, 03 Dec 2026 10:00:00 GMT');
  assert.match(brut, /^From: Portolea <sentinelle@portolea\.com>\r\nTo: <moi@gmail\.com>/);
  assert.equal(new TextDecoder().decode(Uint8Array.from(atob(brut.split('\r\n\r\n')[1]), (c) => c.charCodeAt(0))), 'Météo : ok');
});
