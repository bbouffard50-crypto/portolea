// Essai de db/migrations/036_retours_recus.sql sur PGlite : copier dans un dossier où @electric-sql/pglite@0.3 est installé,
// puis RACINE=<projet>/ node 036_pglite.mjs. La clé de service lit et écrit ; visiteur et membre n'ont rien.
import { PGlite } from '@electric-sql/pglite';
import { readFileSync } from 'node:fs';
import assert from 'node:assert';
const RACINE = process.env.RACINE || new URL('../../', import.meta.url).pathname;
const db = new PGlite();
const q = (s, p) => db.query(s, p);
const refuse = async (f, code) => { let e = null; try { await f(); } catch (x) { e = x; } assert.ok(e, 'aurait dû être refusé : ' + code); assert.match(String(e.message), new RegExp(code)); };
await db.exec('CREATE ROLE anon; CREATE ROLE authenticated; CREATE ROLE service_role BYPASSRLS; GRANT USAGE ON SCHEMA public TO anon, authenticated, service_role;');
await db.exec(readFileSync(RACINE + 'db/migrations/036_retours_recus.sql', 'utf8'));
const comme = role => db.exec(`RESET ROLE; SET ROLE ${role}`);
let n = 0; const ok = () => n++;

// 1. La clé de service ajoute un retour : à répondre, à traiter, sans date de réponse.
await comme('service_role');
const id = (await q(`INSERT INTO retours_recus (canal, origine, auteur, texte, nature) VALUES ('facebook', 'Groupe', 'Jane', '401 anchorages?', 'critique') RETURNING id`)).rows[0].id;
let r = (await q('SELECT reponse, suite, repondu_le, recu_le = current_date AS auj FROM retours_recus WHERE id = $1', [id])).rows[0];
assert.deepEqual([r.reponse, r.suite, r.repondu_le, r.auj], ['a_repondre', 'a_traiter', null, true]); ok();

// 2. « Répondu » pose la date du jour ; une date donnée est gardée ; revenir à « à répondre » l'efface.
r = (await q(`UPDATE retours_recus SET reponse = 'repondu', reponse_texte = 'Merci' WHERE id = $1 RETURNING repondu_le = current_date AS auj, modifie_le >= cree_le AS touche`, [id])).rows[0];
assert.deepEqual([r.auj, r.touche], [true, true]); ok();
r = (await q(`UPDATE retours_recus SET repondu_le = '2026-12-24' WHERE id = $1 RETURNING repondu_le::text AS j`, [id])).rows[0];
assert.equal(r.j, '2026-12-24'); ok();
r = (await q(`UPDATE retours_recus SET reponse = 'sans_reponse' WHERE id = $1 RETURNING repondu_le`, [id])).rows[0];
assert.equal(r.repondu_le, null); ok();

// 3. Valeurs hors liste, texte vide, lien qui n'est pas en https : refusés.
const ajouter = (col, val) => q(`INSERT INTO retours_recus (canal, texte, nature, ${col}) VALUES ('mail', 'x', 'question', $1)`, [val]);
await refuse(() => q(`INSERT INTO retours_recus (canal, texte, nature) VALUES ('minitel', 'x', 'question')`), 'canal_check'); ok();
await refuse(() => q(`INSERT INTO retours_recus (canal, texte, nature) VALUES ('mail', '', 'question')`), 'texte_check'); ok();
await refuse(() => q(`INSERT INTO retours_recus (canal, texte, nature) VALUES ('mail', 'x', 'insulte')`), 'nature_check'); ok();
await refuse(() => ajouter('lien', 'javascript:alert(1)'), 'lien_check'); ok();
await refuse(() => ajouter('suite', 'fini'), 'suite_check'); ok();
await refuse(() => ajouter('reponse', 'oui'), 'reponse_check'); ok();

// 4. Visiteur et membre : ni lecture ni écriture.
for (const role of ['anon', 'authenticated']) {
  await comme(role);
  await refuse(() => q('SELECT 1 FROM retours_recus'), 'permission denied');
  await refuse(() => q(`INSERT INTO retours_recus (canal, texte, nature) VALUES ('mail', 'x', 'question')`), 'permission denied'); ok();
}

// 5. La clé de service supprime (demande de l'auteur).
await comme('service_role');
assert.equal((await q('DELETE FROM retours_recus WHERE id = $1', [id])).affectedRows, 1); ok();
console.log(`036 : ${n} vérifications passées`);
