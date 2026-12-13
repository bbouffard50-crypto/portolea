// /api/contact : Turnstile vérifié auprès de siteverify (audit D100) ; le champ piège et l'anti-doublon restent (node --test site/tests/).
import assert from 'node:assert';
import { test } from 'node:test';
import { lire, onRequestPost, turnstile } from '../../functions/api/contact.js';

const kv = () => { const m = new Map(); return { m, get: async (k) => m.get(k) ?? null, put: async (k, v) => { m.set(k, v); } }; };
const formulaire = (sup = {}) => {
  const f = new FormData();
  for (const [k, v] of Object.entries({ email: 'a@b.fr', sujet: 'question', message: 'Bonjour, une question sur Tyrrel Bay.', 'cf-turnstile-response': 'jeton', ...sup })) f.set(k, v);
  return new Request('https://portolea.com/api/contact', { method: 'POST', body: f });
};
const siteverify = (succes) => async (url, o) => {
  assert.equal(url, 'https://challenges.cloudflare.com/turnstile/v0/siteverify');
  assert.deepEqual(JSON.parse(o.body), { secret: 's', response: 'jeton' });
  return new Response(JSON.stringify({ success: succes }), { status: 200 });
};

test('siteverify : succès, échec, réseau en panne', async () => {
  assert.equal(await turnstile('jeton', 's', siteverify(true)), true);
  assert.equal(await turnstile('jeton', 's', siteverify(false)), false);
  assert.equal(await turnstile('jeton', 's', async () => { throw new TypeError('fetch failed'); }), false);
  assert.equal(await turnstile('', 's', siteverify(true)), false);
});

test('message gardé quand Turnstile confirme', async () => {
  const vrai = globalThis.fetch;
  globalThis.fetch = siteverify(true);
  try {
    const env = { TURNSTILE_SECRET: 's', CONTACTS: kv() };
    const r = await onRequestPost({ env, request: formulaire() });
    assert.equal(r.status, 303);
    assert.match(r.headers.get('Location'), /#envoye$/);
    assert.equal([...env.CONTACTS.m.keys()].filter((k) => !k.startsWith('doublon:')).length, 1);
    // même message dans les 10 minutes : déjà parti, rien de plus
    assert.match((await onRequestPost({ env, request: formulaire() })).headers.get('Location'), /#envoye$/);
    assert.equal([...env.CONTACTS.m.keys()].filter((k) => !k.startsWith('doublon:')).length, 1);
  } finally { globalThis.fetch = vrai; }
});

test('refusé quand Turnstile dit non, champ piège rempli ou jeton absent', async () => {
  const vrai = globalThis.fetch;
  globalThis.fetch = siteverify(false);
  try {
    const env = { TURNSTILE_SECRET: 's', CONTACTS: kv() };
    assert.match((await onRequestPost({ env, request: formulaire() })).headers.get('Location'), /#erreur$/);
    globalThis.fetch = siteverify(true);
    assert.match((await onRequestPost({ env, request: formulaire({ site: 'http://spam' }) })).headers.get('Location'), /#erreur$/);
    assert.match((await onRequestPost({ env, request: formulaire({ 'cf-turnstile-response': '' }) })).headers.get('Location'), /#erreur$/);
    assert.equal(env.CONTACTS.m.size, 0);
    assert.equal(lire(new URLSearchParams({ email: 'x', message: 'court' })), null);
  } finally { globalThis.fetch = vrai; }
});

test('variable absente : 503 explicite, rien n’est gardé', async () => {
  const env = { CONTACTS: kv() };
  const r = await onRequestPost({ env, request: formulaire() });
  assert.equal(r.status, 503);
  assert.match(await r.text(), /TURNSTILE_SECRET/);
  assert.equal(env.CONTACTS.m.size, 0);
});
