// /api/flotte-analyse : GitHub en panne n'empêche pas la mise en file (la demande est traitée la nuit) (node --test site/tests/).
import assert from 'node:assert';
import { test } from 'node:test';
import { onRequestPost } from '../../functions/api/flotte-analyse.js';

test('demande en file même quand GitHub ne répond pas', async () => {
  const vrai = globalThis.fetch;
  globalThis.fetch = async (url) => {
    if (String(url).includes('api.github.com')) throw new TypeError('fetch failed');
    return new Response('42', { status: 200 });
  };
  try {
    const env = { SUPABASE_URL: 'https://x.supabase.co', SUPABASE_SERVICE: 's', GITHUB_JETON: 'j', GITHUB_DEPOT: 'a/b' };
    const r = await onRequestPost({ env, request: new Request('https://portolea.com/api/flotte-analyse', { method: 'POST', headers: { Authorization: 'Bearer t' } }) });
    assert.equal(r.status, 200);
    assert.deepEqual(await r.json(), { ok: true, id: 42, lance: false });
  } finally { globalThis.fetch = vrai; }
});
