// Essais de Envoi.gs sans Google (Gmail, propriétés et horloge simulés) : node outils/campagne/gmail/test_envoi.js
const assert = require('node:assert');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const SOURCE = fs.readFileSync(path.join(__dirname, 'Envoi.gs'), 'utf8');
const t = iso => Date.parse(iso);

function monde(plan) {
  const proprietes = new Map(), envoyes = [], boite = [], requetes = [];
  const w = { horloge: 0, proprietes, envoyes, boite, requetes, declencheurs: [] };
  const ctx = {
    PLAN: plan, console: { log() {} }, JSON,
    Date: class extends Date { static now() { return w.horloge; } },
    LockService: { getScriptLock: () => ({ tryLock: () => true, releaseLock() {} }) },
    ScriptApp: { getProjectTriggers: () => w.declencheurs },
    ContentService: { MimeType: { JSON: 'json' }, createTextOutput: t => ({ setMimeType: () => t }) },
    PropertiesService: { getScriptProperties: () => ({
      getProperty: k => (proprietes.has(k) ? proprietes.get(k) : null),
      setProperty: (k, v) => proprietes.set(k, v) }) },
    Utilities: { Charset: { UTF_8: 'utf8' },
      base64Encode: s => Buffer.from(s, 'utf8').toString('base64'),
      base64EncodeWebSafe: s => Buffer.from(s, 'utf8').toString('base64url') },
    Gmail: { Users: { Messages: {
      send(corps) {
        const id = 'm' + (envoyes.length + 1);
        envoyes.push({ id, threadId: corps.threadId || 't' + id, raw: Buffer.from(corps.raw, 'base64url').toString('utf8') });
        return { id, threadId: envoyes[envoyes.length - 1].threadId };
      },
      get(moi, id) {
        const recu = boite.find(x => x.id === id);
        return { payload: { headers: recu ? recu.entetes : [{ name: 'Message-Id', value: '<' + id + '@mail.gmail.com>' }] } };
      },
      list(moi, o) {
        requetes.push(o.q);
        const [, de, apres] = o.q.match(/^from:(\S+) after:(\d+)$/);
        const trouves = boite.filter(x => x.de.includes(de) && x.le / 1000 > Number(apres));
        return trouves.length ? { messages: trouves.map(x => ({ id: x.id })) } : {};
      } } } },
  };
  vm.createContext(ctx);
  vm.runInContext(SOURCE, ctx);
  w.envoyer = () => ctx.envoyer();
  w.doGet = e => JSON.parse(ctx.doGet(e));
  w.statut = id => JSON.parse(proprietes.get(id) || '{}').statut;
  return w;
}

function partie(raw, type) {
  const m = raw.match(new RegExp('Content-Type: ' + type + '; charset=UTF-8\\r\\nContent-Transfer-Encoding: base64\\r\\n\\r\\n([^-]+)'));
  return Buffer.from(m[1].replace(/\s/g, ''), 'base64').toString('utf8');
}
const entete = (raw, nom) => (raw.match(new RegExp('^' + nom + ': (.*)$', 'm')) || [])[1];
const objet = raw => {
  const v = entete(raw, 'Subject'), b = v.match(/^=\?UTF-8\?B\?(.*)\?=$/);
  return b ? Buffer.from(b[1], 'base64').toString('utf8') : v;
};

const HTML = '<p>Bonjour, <a href="https://portolea.com/fr/martinique/?utm_source=punch&amp;utm_medium=email">la Martinique</a> é</p>';
const message = (id, rang, quand, a) => ({ id, fil: id.replace(/\d+$/, '1'), rang, quand, a, org: id,
  objet: (rang > 1 ? 'Re: ' : '') + 'Où aller en 7 nuits depuis Le Marin ?', html: HTML, texte: 'Bonjour é' });
const PLAN = [
  message('l/1/1', 1, '2026-12-15T13:08:00+01:00', 'contact@punch-croisieres.com'),
  message('l/2/1', 1, '2026-12-15T13:32:00+01:00', 'info@mermerlocation.com'),
  message('l/3/1', 1, '2026-12-15T13:52:00+01:00', 'skipper@gmail.com'),
  message('l/1/2', 2, '2027-01-05T13:08:00+01:00', 'contact@punch-croisieres.com'),
  message('l/2/2', 2, '2027-01-05T13:32:00+01:00', 'info@mermerlocation.com'),
  message('l/3/2', 2, '2027-01-05T13:52:00+01:00', 'skipper@gmail.com'),
];

// Avant l'heure : rien ne part.
const w = monde(PLAN);
w.horloge = t('2026-12-15T13:00:00+01:00');
w.envoyer();
assert.strictEqual(w.envoyes.length, 0);

// À 14 h, trois messages sont dus : un seul part par passage, dans l'ordre.
w.horloge = t('2026-12-15T14:00:00+01:00');
w.envoyer();
assert.strictEqual(w.envoyes.length, 1);
w.envoyer(); w.envoyer(); w.envoyer();
assert.strictEqual(w.envoyes.length, 3);
assert.deepStrictEqual(['l/1/1', 'l/2/1', 'l/3/1'].map(w.statut), ['envoyé', 'envoyé', 'envoyé']);

// Le premier message : expéditeur, objet accentué, HTML intact (le lien n'est pas réécrit), texte brut.
const premier = w.envoyes[0].raw;
assert.strictEqual(entete(premier, 'From'), 'Benoit Bouffard <benoit@portolea.com>');
assert.strictEqual(entete(premier, 'To'), 'contact@punch-croisieres.com');
assert.strictEqual(objet(premier), 'Où aller en 7 nuits depuis Le Marin ?');
assert.strictEqual(partie(premier, 'text/html'), HTML);
assert.strictEqual(partie(premier, 'text/plain'), 'Bonjour é');
assert.strictEqual(entete(premier, 'In-Reply-To'), undefined);

// Pendant les fêtes : une réponse automatique de Punch, une vraie réponse de Mermer (autre adresse du même domaine).
w.boite.push({ id: 'r1', de: 'Punch <contact@punch-croisieres.com>', le: t('2026-12-20T10:00:00+01:00'),
  entetes: [{ name: 'Subject', value: 'Réponse automatique : absent' }, { name: 'Auto-Submitted', value: 'auto-replied' }] });
w.boite.push({ id: 'r2', de: 'Jean <jean@mermerlocation.com>', le: t('2026-12-21T10:00:00+01:00'),
  entetes: [{ name: 'Subject', value: 'Re: Où aller en 7 nuits depuis Le Marin ?' }] });

w.horloge = t('2027-01-05T14:00:00+01:00');
w.envoyer(); w.envoyer(); w.envoyer(); w.envoyer();
// Punch : la réponse automatique ne compte pas, la relance part dans le fil du premier message.
assert.strictEqual(w.statut('l/1/2'), 'envoyé');
const relance = w.envoyes[3];
assert.strictEqual(relance.threadId, w.envoyes[0].threadId);
assert.strictEqual(entete(relance.raw, 'In-Reply-To'), '<m1@mail.gmail.com>');
assert.strictEqual(objet(relance.raw), 'Re: Où aller en 7 nuits depuis Le Marin ?');
// Mermer a répondu : plus de relance. Le skipper en gmail.com est cherché par son adresse, pas par gmail.com.
assert.strictEqual(w.statut('l/2/2'), 'arrêté : le contact a écrit');
assert.strictEqual(w.statut('l/3/2'), 'envoyé');
assert.strictEqual(w.envoyes.length, 5);
assert.ok(w.requetes.includes('from:skipper@gmail.com after:' + Math.floor(t('2026-12-15T14:00:00+01:00') / 1000)));
assert.ok(w.requetes.some(q => q.startsWith('from:mermerlocation.com ')));

// Vue « Campagnes » de l'admin : refusée sans la clé ; sinon le plan sans les corps, les états et qui a répondu.
assert.deepStrictEqual(w.doGet({ parameter: { cle: 'k' } }), { erreur: 'clé refusée' });
w.proprietes.set('CLE_ADMIN', 'k');
assert.deepStrictEqual(w.doGet({ parameter: { cle: 'autre' } }), { erreur: 'clé refusée' });
w.declencheurs = [{}];
const vue = w.doGet({ parameter: { cle: 'k' } });
assert.strictEqual(vue.actif, true);
assert.strictEqual(vue.messages.length, 6);
assert.ok(vue.messages.every(m => !('html' in m) && !('texte' in m)));
const parId = Object.fromEntries(vue.messages.map(m => [m.id, m]));
assert.strictEqual(parId['l/1/1'].statut, 'envoyé');
assert.strictEqual(parId['l/1/1'].le, t('2026-12-15T14:00:00+01:00'));
assert.strictEqual(parId['l/2/2'].statut, 'arrêté : le contact a écrit');
assert.deepStrictEqual(vue.messages.filter(m => m.repondu).map(m => m.id), ['l/2/1', 'l/2/2']);

// Script arrêté trop longtemps : un message en retard de plus de 12 h ne part pas, sa relance non plus.
const w2 = monde(PLAN.filter(m => m.id.startsWith('l/1/')));
w2.horloge = t('2026-12-16T09:00:00+01:00');
w2.envoyer();
assert.strictEqual(w2.statut('l/1/1'), 'manqué');
w2.horloge = t('2027-01-05T13:10:00+01:00');
w2.envoyer();
assert.strictEqual(w2.statut('l/1/2'), 'premier message non envoyé');
assert.strictEqual(w2.envoyes.length, 0);

console.log('Envoi.gs : tous les essais passent');
