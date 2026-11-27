// D069 : la fonction functions/assets/carte/[nom].js découpe la plage demandée d'un fond de carte (node --test site/tests/).
import assert from 'node:assert';
import { test } from 'node:test';
import { onRequestGet } from '../../functions/assets/carte/[nom].js';

const octets = new Uint8Array(1000).map((_, i) => i % 256);
const env = { ASSETS: { fetch: async () => new Response(octets, { status: 200 }) } };
const appel = (plage) => onRequestGet({ request: new Request('https://x/assets/carte/a.pmtiles', plage ? { headers: { Range: plage } } : {}), env });

test('une plage reçoit 206 et ses seuls octets', async () => {
  const res = await appel('bytes=10-19');
  assert.equal(res.status, 206);
  assert.equal(res.headers.get('Content-Range'), 'bytes 10-19/1000');
  assert.deepEqual([...new Uint8Array(await res.arrayBuffer())], [10, 11, 12, 13, 14, 15, 16, 17, 18, 19]);
});

test('plage ouverte ou débordante : jusqu’à la fin du fichier', async () => {
  assert.equal((await (await appel('bytes=990-')).arrayBuffer()).byteLength, 10);
  assert.equal((await appel('bytes=995-5000')).headers.get('Content-Range'), 'bytes 995-999/1000');
});

test('plage hors du fichier : 416 ; sans plage : le fichier entier', async () => {
  assert.equal((await appel('bytes=2000-2001')).status, 416);
  const res = await appel();
  assert.equal(res.status, 200);
  assert.equal((await res.arrayBuffer()).byteLength, 1000);
});
