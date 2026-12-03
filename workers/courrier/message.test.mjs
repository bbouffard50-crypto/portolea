// node --test workers/courrier/message.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { composer, objet } from './message.js';
import { onRequestPost } from '../../functions/api/contact.js';

const m = { nom: 'Éric', email: 'eric@exemple.fr', sujet: 'fiche', message: 'La bouée jaune de l’anse a disparu.', date: '2026-11-25T10:00:00Z' };
const enTetes = (brut) => Object.fromEntries(brut.split('\r\n\r\n')[0].split('\r\n').map((l) => [l.split(': ')[0], l.slice(l.indexOf(': ') + 2)]));
const decode = (s) => new TextDecoder().decode(Uint8Array.from(atob(s), (c) => c.charCodeAt(0)));

test('en-têtes requis, réponse au visiteur', () => {
  const h = enTetes(composer(m, 'formulaire@portolea.com', 'moi@gmail.com', 'abc'));
  assert.equal(h.From, 'Portolea <formulaire@portolea.com>');
  assert.equal(h.To, '<moi@gmail.com>');
  assert.match(h['Reply-To'], /<eric@exemple\.fr>$/);
  assert.equal(h['Message-ID'], '<abc@portolea.com>');
  assert.ok(h.Date);
  assert.equal(decode(h.Subject.slice(10, -2)), objet(m));
});

test('le corps porte le message, en UTF-8', () => {
  const brut = composer(m, 'formulaire@portolea.com', 'moi@gmail.com');
  const corps = decode(brut.split('\r\n\r\n')[1].replace(/\r\n/g, ''));
  assert.match(corps, /La bouée jaune de l’anse a disparu\./);
  assert.match(corps, /Corriger ou ajouter un lieu/);
});

test('un nom sur plusieurs lignes n’ajoute pas d’en-tête', () => {
  const brut = composer({ ...m, nom: 'X\r\nBcc: victime@exemple.fr' }, 'formulaire@portolea.com', 'moi@gmail.com');
  assert.ok(!/^Bcc:/m.test(brut.split('\r\n\r\n')[0]));
});

const requete = () => { const f = new FormData(); for (const [k, v] of Object.entries(m)) if (k !== 'date') f.set(k, v);
  return new Request('https://portolea.com/api/contact', { method: 'POST', body: f }); };
const kv = { async put() {} };
const courrier = (ok) => ({ async fetch() { return new Response(null, { status: ok ? 204 : 502 }); } });
const ancre = async (env) => (await onRequestPost({ request: requete(), env })).headers.get('location').split('#')[1];

test('envoyé si gardé ou envoyé, erreur sinon', async () => {
  assert.equal(await ancre({ CONTACTS: kv, COURRIER: courrier(true) }), 'envoye');
  assert.equal(await ancre({ COURRIER: courrier(true) }), 'envoye');
  assert.equal(await ancre({ CONTACTS: kv, COURRIER: courrier(false) }), 'envoye');
  assert.equal(await ancre({ COURRIER: courrier(false) }), 'erreur');
  assert.equal(await ancre({}), 'erreur');
});

test('le même message renvoyé aussitôt (clics répétés) ne part qu’une fois', async () => {
  const cles = new Map();
  const memoire = { async get(k) { return cles.get(k) ?? null; }, async put(k, v) { cles.set(k, v); } };
  let envois = 0;
  const compteur = { async fetch() { envois += 1; return new Response(null, { status: 204 }); } };
  for (let i = 0; i < 3; i++) assert.equal(await ancre({ CONTACTS: memoire, COURRIER: compteur }), 'envoye');
  assert.equal(envois, 1);
});
