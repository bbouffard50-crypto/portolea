// Page privée des vidéos à valider (D092) : jeton exigé, liste posée par le workflow, choix gardé et workflow lancé (node --test site/tests/).
import assert from 'node:assert';
import { test } from 'node:test';
import { onRequest } from '../../functions/api/videos.js';

const kv = () => { const m = new Map(); return { m, get: async (k) => m.get(k) ?? null, put: async (k, v) => { m.set(k, v); },
  delete: async (k) => { m.delete(k); } }; };
const attente = { lot: 'abc', date: '2026-12-07', videos: [
  { cle: 'k/a', fiche: 'a', nom: 'Anse <A>', video: { id: 'a1', titre: 'Titre "1"', chaine: 'C', date: '2025-01-01', duree: 75 } },
  { cle: 'k/b', fiche: 'b', nom: 'Baie B', video: { id: 'b1', titre: 'T2', chaine: 'C', date: '2025-01-02', duree: 30 } }] };
const appel = (env, methode, requete = '', corps) => onRequest({ env, request: new Request(`https://portolea.com/api/videos?t=secret${requete}`,
  { method: methode, body: corps === undefined ? undefined : JSON.stringify(corps) }) });

test('sans le bon jeton, la page n’existe pas', async () => {
  const env = { VIDEOS_JETON: 'secret', CONTACTS: kv() };
  const r = await onRequest({ env, request: new Request('https://portolea.com/api/videos?t=secreT') });
  assert.equal(r.status, 404);
  assert.equal((await onRequest({ env: { CONTACTS: kv() }, request: new Request('https://portolea.com/api/videos?t=') })).status, 404);
});

test('la liste du workflow s’affiche, échappée, sans fuite du jeton', async () => {
  const env = { VIDEOS_JETON: 'secret', CONTACTS: kv() };
  assert.equal((await appel(env, 'PUT', '', { attente, applique: null })).status, 200);
  const r = await appel(env, 'GET');
  const html = await r.text();
  assert.equal(r.headers.get('Referrer-Policy'), 'no-referrer');
  assert.match(html, /<h2>Anse &lt;A&gt;<\/h2>/);
  assert.match(html, /Titre &quot;1&quot;/);
  assert.match(html, /value="1" checked/);
  assert.match(html, /1:15/);
});

test('le choix est gardé, le workflow lancé, puis effacé quand il est appliqué', async () => {
  const appels = [];
  globalThis.fetch = async (url, o) => { appels.push([url, o]); return new Response(null, { status: 204 }); };
  const env = { VIDEOS_JETON: 'secret', CONTACTS: kv(), GITHUB_JETON: 'g', GITHUB_DEPOT: 'compte/depot' };
  await appel(env, 'PUT', '', { attente, applique: null });
  assert.equal((await appel(env, 'POST', '', { lot: 'vieux', ecartees: [] })).status, 409);
  const r = await appel(env, 'POST', '', { lot: 'abc', ecartees: [1, 1, 7, 'x'] });
  assert.deepEqual(await r.json(), { ok: true, gardees: 1, ecartees: 1, lance: true });
  assert.match(appels[0][0], /compte\/depot\/actions\/workflows\/videos-jour\.yml\/dispatches$/);
  const lu = await (await appel(env, 'GET', '&quoi=decision')).json();
  assert.deepEqual(lu.decision.ecartees, [1]);
  assert.match(await (await appel(env, 'GET')).text(), /est enregistré/);
  await appel(env, 'PUT', '', { attente: { lot: 'def', videos: [] }, applique: 'abc' });
  assert.equal((await (await appel(env, 'GET', '&quoi=decision')).json()).decision, null);
  assert.match(await (await appel(env, 'GET')).text(), /Aucune vidéo à valider/);
});
