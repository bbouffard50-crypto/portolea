// Essai de db/migrations/037_retours_cle_source.sql sur PGlite : copier dans un dossier où @electric-sql/pglite@0.3 est installé,
// puis RACINE=<projet>/ node 037_pglite.mjs. Un commentaire relevé deux fois ne fait qu'une ligne ; les retours saisis à la
// main restent sans clé, sauf celui qu'un relevé reconnaît.
import { PGlite } from '@electric-sql/pglite';
import { readFileSync } from 'node:fs';
import assert from 'node:assert';
const RACINE = process.env.RACINE || new URL('../../', import.meta.url).pathname;
const db = new PGlite();
const q = (s, p) => db.query(s, p);
const refuse = async (f, code) => { let e = null; try { await f(); } catch (x) { e = x; } assert.ok(e, 'aurait dû être refusé : ' + code); assert.match(String(e.message), new RegExp(code)); };
await db.exec('CREATE ROLE anon; CREATE ROLE authenticated; CREATE ROLE service_role BYPASSRLS; GRANT USAGE ON SCHEMA public TO anon, authenticated, service_role;');
await db.exec(readFileSync(RACINE + 'db/migrations/036_retours_recus.sql', 'utf8'));
await db.exec(`INSERT INTO retours_recus (canal, auteur, texte, nature) VALUES ('facebook', 'Jane', 'Saisi à la main avant la migration', 'critique')`);
await db.exec(readFileSync(RACINE + 'db/migrations/037_retours_cle_source.sql', 'utf8'));
await db.exec('RESET ROLE; SET ROLE service_role');
let n = 0; const ok = () => n++;
const total = async () => Number((await q('SELECT count(*) AS n FROM retours_recus')).rows[0].n);

// 1. Les retours déjà là n'ont pas de clé ; on en saisit d'autres à la main sans clé, autant qu'on veut.
assert.equal((await q('SELECT cle_source FROM retours_recus')).rows[0].cle_source, null); ok();
await q(`INSERT INTO retours_recus (canal, texte, nature) VALUES ('mail', 'Encore un, à la main', 'question')`);
assert.equal(await total(), 2); ok();

// 2. Un commentaire relevé : une ligne, à répondre, à traiter, à classer. Le second passage n'en crée pas de deuxième.
const releve = `INSERT INTO retours_recus (cle_source, canal, origine, auteur, texte, nature) VALUES ('facebook:10000000000000001', 'facebook', 'Groupe', 'John', 'Relevé', 'a_classer')
  ON CONFLICT (cle_source) DO NOTHING RETURNING reponse, suite, nature`;
let r = (await q(releve)).rows;
assert.deepEqual(r, [{ reponse: 'a_repondre', suite: 'a_traiter', nature: 'a_classer' }]); ok();
r = (await q(releve)).rows;
assert.deepEqual(r, []); ok();
assert.equal(await total(), 3); ok();

// 3. Sans la clause ON CONFLICT, la base refuse la même clé ; une clé mal formée ou une nature hors liste aussi.
const ajouter = (cle, nature = 'a_classer') => q(`INSERT INTO retours_recus (cle_source, canal, texte, nature) VALUES ($1, 'facebook', 'x', $2)`, [cle, nature]);
await refuse(() => ajouter('facebook:10000000000000001'), 'cle_source_key'); ok();
await refuse(() => ajouter('https://www.facebook.com/x'), 'cle_source_check'); ok();
await refuse(() => ajouter('facebook:'), 'cle_source_check'); ok();
await refuse(() => ajouter('facebook:1', 'insulte'), 'nature_check'); ok();

// 4. Le fondateur classe le retour relevé : la clé reste.
r = (await q(`UPDATE retours_recus SET nature = 'question' WHERE cle_source = 'facebook:10000000000000001' RETURNING cle_source`)).rows[0];
assert.equal(r.cle_source, 'facebook:10000000000000001'); ok();

// 5. Une saisie à la main reconnue dans un relevé reçoit la clé : ce commentaire ne s'ajoutera plus.
await q(`UPDATE retours_recus SET cle_source = 'facebook:10000000000000002' WHERE auteur = 'Jane' AND cle_source IS NULL`);
r = (await q(`INSERT INTO retours_recus (cle_source, canal, texte, nature) VALUES ('facebook:10000000000000002', 'facebook', 'Le même, relevé', 'a_classer')
  ON CONFLICT (cle_source) DO NOTHING RETURNING id`)).rows;
assert.deepEqual(r, []); ok();
assert.equal(await total(), 3); ok();

// 6. Visiteur et membre : toujours rien.
for (const role of ['anon', 'authenticated']) {
  await db.exec(`RESET ROLE; SET ROLE ${role}`);
  await refuse(() => q('SELECT cle_source FROM retours_recus'), 'permission denied'); ok();
}
console.log(`037 : ${n} vérifications passées`);
