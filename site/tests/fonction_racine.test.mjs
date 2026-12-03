// La racine mène à l'accueil de la langue du navigateur ; un robot sans langue garde la page x-default (node --test site/tests/).
import assert from 'node:assert';
import { test } from 'node:test';
import { langue, onRequestGet } from '../../functions/index.js';

const env = { ASSETS: { fetch: async () => new Response('choix de langue', { status: 200 }) } };
const appel = (entete) => onRequestGet({ request: new Request('https://portolea.com/?utm_source=x', entete ? { headers: { 'Accept-Language': entete } } : {}), env });

test('la langue préférée publiée gagne, le français sinon', () => {
  assert.equal(langue('en-US,en;q=0.9,fr;q=0.8'), 'en');
  assert.equal(langue('nl-NL,de;q=0.7,fr;q=0.5'), 'de');
  assert.equal(langue('pl'), 'pl');
  assert.equal(langue('ja-JP,ja;q=0.9'), 'fr');
  assert.equal(langue('fr;q=0.2,es;q=0.9'), 'es');
  assert.equal(langue(''), null);
});

test('un visiteur est redirigé, requête conservée ; un robot sans langue garde la page', async () => {
  const r = await appel('es-ES,es;q=0.9');
  assert.equal(r.status, 302);
  assert.equal(r.headers.get('Location'), '/es/?utm_source=x');
  assert.equal(r.headers.get('Vary'), 'Accept-Language');
  assert.equal(await (await appel()).text(), 'choix de langue');
});
