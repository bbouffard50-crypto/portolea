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
  assert.deepEqual(await r.json(), { ok: true, gardees: 1, ecartees: 1, acceptees: 0, refusees: 0, lance: true });
  assert.match(appels[0][0], /compte\/depot\/actions\/workflows\/videos-jour\.yml\/dispatches$/);
  const lu = await (await appel(env, 'GET', '&quoi=decision')).json();
  assert.deepEqual(lu.decision.ecartees, [1]);
  assert.match(await (await appel(env, 'GET')).text(), /est enregistré/);
  await appel(env, 'PUT', '', { attente: { lot: 'def', videos: [] }, applique: 'abc' });
  assert.equal((await (await appel(env, 'GET', '&quoi=decision')).json()).decision, null);
  assert.match(await (await appel(env, 'GET')).text(), /Rien à valider/);
});

test('les mises à jour de fiche (D093) s’affichent et leurs refus sont gardés', async () => {
  globalThis.fetch = async () => new Response(null, { status: 204 });
  const env = { VIDEOS_JETON: 'secret', CONTACTS: kv() };
  const maj = [{ type: 'mouillage', lieu: 'k/a', fiche: 'a', nom: 'Anse A', champ: 'fond', titre: 'Nature du fond', valeur: 'sable',
    texte: 'sable', url: 'https://www.youtube.com/watch?v=a1&t=30s', justification: 'On voit <du sable>' },
  { type: 'port', lieu: 'k/b', fiche: 'b', nom: 'Baie B', champ: 'carburant', titre: 'Carburant', valeur: 'oui', texte: 'oui',
    url: 'javascript:alert(1)', justification: 'J' }];
  await appel(env, 'PUT', '', { attente: { ...attente, videos: [], maj }, applique: null });
  const html = await (await appel(env, 'GET')).text();
  assert.match(html, /Nature du fond : sable/);
  assert.match(html, /On voit &lt;du sable&gt;/);
  assert.match(html, /data-maj value="1" checked/);
  assert.doesNotMatch(html, /javascript:alert/);
  assert.match(html, /2 mises à jour de fiche/);
  const r = await appel(env, 'POST', '', { lot: 'abc', ecartees: [], refusees: [1, 9] });
  assert.deepEqual(await r.json(), { ok: true, gardees: 0, ecartees: 0, acceptees: 1, refusees: 1, lance: false });
  assert.deepEqual((await (await appel(env, 'GET', '&quoi=decision')).json()).decision.refusees, [1]);
});
