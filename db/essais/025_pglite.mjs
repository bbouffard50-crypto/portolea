// Essai de db/migrations/025_lieux.sql sur PGlite (mémoire « migrations-pglite-harness ») :
// copier dans un dossier où @electric-sql/pglite@0.3 est installé, puis RACINE=<projet>/ node 025_pglite.mjs
// Tables réduites aux colonnes utiles, déclencheurs des membres simulés (ils refusent toute écriture sans membre, comme
// avis_avant : le rattachement de l'existant doit les couper), rôles Supabase créés pour les GRANT.
import { PGlite } from '@electric-sql/pglite';
import { readFileSync } from 'node:fs';
import assert from 'node:assert';
const RACINE = process.env.RACINE || new URL('../../', import.meta.url).pathname;   // copie lancée ailleurs : RACINE=…
const db = new PGlite();
const q = (s, p) => db.query(s, p);
const refuse = async (f, code) => { let e = null; try { await f(); } catch (x) { e = x; } assert.ok(e, 'aurait dû être refusé : ' + code); assert.match(String(e.message), new RegExp(code)); };
const A = '00000000-0000-5000-8000-00000000000a', B = '00000000-0000-5000-8000-00000000000b';
await db.exec(`
CREATE ROLE anon; CREATE ROLE authenticated; CREATE ROLE service_role;
CREATE TABLE avis (id bigserial PRIMARY KEY, membre_id uuid, ext_key text NOT NULL, statut text DEFAULT 'publie', cree_le timestamptz DEFAULT now(), UNIQUE (membre_id, ext_key));
CREATE TABLE photos (id bigserial PRIMARY KEY, membre_id uuid, ext_key text NOT NULL, statut text DEFAULT 'publie');
CREATE TABLE suggestions (id bigserial PRIMARY KEY, membre_id uuid, genre text, ext_key text, nom text);
CREATE TABLE listes (id bigserial PRIMARY KEY, membre_id uuid);
CREATE TABLE lieux_sauvegardes (liste_id bigint REFERENCES listes(id), ext_key text NOT NULL, ajoute_le timestamptz DEFAULT now(), PRIMARY KEY (liste_id, ext_key));
CREATE TABLE entreprise_bases (id bigserial PRIMARY KEY, entreprise_id bigint, ext_key text NOT NULL);
CREATE FUNCTION membre_requis() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN IF current_setting('app.membre', true) IS DISTINCT FROM 'oui' THEN RAISE EXCEPTION 'inscription_non_finalisee'; END IF; RETURN NEW; END $$;
CREATE TRIGGER avis_avant BEFORE INSERT OR UPDATE ON avis FOR EACH ROW EXECUTE FUNCTION membre_requis();
CREATE TRIGGER photos_avant BEFORE INSERT OR UPDATE ON photos FOR EACH ROW EXECUTE FUNCTION membre_requis();
CREATE TRIGGER suggestions_avant BEFORE INSERT OR UPDATE ON suggestions FOR EACH ROW EXECUTE FUNCTION membre_requis();
SELECT set_config('app.membre', 'oui', false);
INSERT INTO avis (membre_id, ext_key) VALUES ('${A}', 'g/1/Anse'), ('${A}', 'osm/n1'), ('${B}', 'disparu/x');
INSERT INTO photos (membre_id, ext_key) VALUES ('${A}', 'g/1/Anse');
INSERT INTO suggestions (membre_id, genre, ext_key, nom) VALUES ('${A}', 'erreur', 'osm/n1', NULL), ('${A}', 'ajout', NULL, 'Nouvelle anse');
INSERT INTO listes (membre_id) VALUES ('${A}');
INSERT INTO lieux_sauvegardes (liste_id, ext_key) VALUES (1, 'g/1/Anse');
INSERT INTO entreprise_bases (entreprise_id, ext_key) VALUES (1, 'osm/n1');
SELECT set_config('app.membre', '', false);
`);
const L1 = '11111111-1111-5111-8111-111111111111', L2 = '22222222-2222-5222-8222-222222222222', L3 = '33333333-3333-5333-8333-333333333333';
const donnees = `INSERT INTO lieux (id, ext_key, nom, type, pays, lat, lon, actif) VALUES
('${L1}', 'g/1/Anse', 'L''Anse', 'mouillage', 'MQ', 14.5, -61.1, true),
('${L2}', 'osm/n1', 'Marina', 'port_marina', 'GD', 12.4, -61.5, true),
('${L3}', 'g/2/Vieux', 'Vieux port', 'port_marina', 'GP', NULL, NULL, false);`;
const migration = readFileSync(RACINE + 'db/migrations/025_lieux.sql', 'utf8');
assert.equal(migration.split('\n-- DONNÉES\n').length, 2, 'un seul emplacement de données');
await db.exec(migration.replace('\n-- DONNÉES\n', '\n' + donnees + '\n'));   // l'existant est rattaché sans membre : les déclencheurs sont coupés
const lieuDe = async (t, w) => (await q(`SELECT lieu_id FROM ${t} WHERE ${w}`)).rows.map(r => r.lieu_id);

// 1. existant rattaché, orphelin laissé à NULL, ajout sans lieu
assert.deepEqual(await lieuDe('avis', `ext_key = 'g/1/Anse'`), [L1]);
assert.deepEqual(await lieuDe('avis', `ext_key = 'disparu/x'`), [null], 'clé inconnue de l’existant : NULL, pas d’erreur');
assert.deepEqual(await lieuDe('photos', 'true'), [L1]);
assert.deepEqual(await lieuDe('suggestions', 'true ORDER BY id'), [L2, null]);
assert.deepEqual(await lieuDe('lieux_sauvegardes', 'true'), [L1]);
assert.deepEqual(await lieuDe('entreprise_bases', 'true'), [L2]);
// 2. les déclencheurs des membres sont de nouveau actifs
await refuse(() => q(`INSERT INTO avis (membre_id, ext_key) VALUES ('${B}', 'g/1/Anse')`), 'inscription_non_finalisee');
await q(`SELECT set_config('app.membre', 'oui', false)`);
// 3. écriture : lieu_id déduit de la clé, valeur envoyée ignorée, clé inconnue refusée
await q(`INSERT INTO avis (membre_id, ext_key, lieu_id) VALUES ('${B}', 'osm/n1', '${L1}')`);
assert.deepEqual(await lieuDe('avis', `membre_id = '${B}' AND ext_key = 'osm/n1'`), [L2]);
await refuse(() => q(`INSERT INTO avis (membre_id, ext_key) VALUES ('${B}', 'n-existe/pas')`), 'lieu_inconnu');
await refuse(() => q(`INSERT INTO lieux_sauvegardes (liste_id, ext_key) VALUES (1, 'n-existe/pas')`), 'lieu_inconnu');
await refuse(() => q(`INSERT INTO entreprise_bases (entreprise_id, ext_key) VALUES (2, 'n-existe/pas')`), 'lieu_inconnu');
await q(`INSERT INTO suggestions (membre_id, genre, ext_key, nom) VALUES ('${B}', 'ajout', NULL, 'Autre anse')`);
// 4. lieu_id ne se modifie pas directement
await q(`UPDATE avis SET lieu_id = '${L3}', statut = 'en_relecture' WHERE ext_key = 'g/1/Anse'`);
assert.deepEqual(await lieuDe('avis', `ext_key = 'g/1/Anse'`), [L1]);
// 5. la clé du lieu change (alias) : la contribution suit par lieu_id, un nouvel avis sur la nouvelle clé aussi,
//    et un même membre ne peut pas avoir deux avis sur le même lieu ; un lieu une fois par liste
await q(`UPDATE lieux SET ext_key = 'osm/n9' WHERE id = '${L1}'`);
assert.equal((await q(`SELECT count(*)::int AS n FROM avis WHERE lieu_id = '${L1}'`)).rows[0].n, 1);
await refuse(() => q(`INSERT INTO avis (membre_id, ext_key) VALUES ('${A}', 'osm/n9')`), 'avis_membre_lieu_uniq');
await refuse(() => q(`INSERT INTO lieux_sauvegardes (liste_id, ext_key) VALUES (1, 'osm/n9')`), 'lieux_sauvegardes_liste_lieu_uniq');
await q(`UPDATE photos SET statut = 'publie' WHERE ext_key = 'g/1/Anse'`);   // ligne restée sur l'ancienne clé : modifiable
assert.deepEqual(await lieuDe('photos', 'true'), [L1]);
// 6. une suggestion qui change de lieu suit sa nouvelle clé
await q(`UPDATE suggestions SET ext_key = 'osm/n9' WHERE genre = 'erreur'`);
assert.deepEqual(await lieuDe('suggestions', `genre = 'erreur'`), [L1]);
// 7. contraintes de la table et horodatage
await refuse(() => q(`INSERT INTO lieux (id, ext_key, nom, type, pays) VALUES (gen_random_uuid(), 'x/y', 'N', 'mouillage', 'mq')`), 'lieux_pays_check');
await refuse(() => q(`INSERT INTO lieux (id, ext_key, nom, type, pays) VALUES (gen_random_uuid(), 'osm/n1', 'N', 'mouillage', 'GD')`), 'lieux_ext_key_key');
const avant = (await q(`SELECT maj FROM lieux WHERE id = '${L2}'`)).rows[0].maj;
await new Promise(r => setTimeout(r, 5));
await q(`UPDATE lieux SET actif = false WHERE id = '${L2}'`);
assert.ok((await q(`SELECT maj FROM lieux WHERE id = '${L2}'`)).rows[0].maj > avant);
// 8. droits : lecture publique de la table et de lieu_id des avis, écriture réservée à service_role
const droits = (await q(`SELECT has_table_privilege('anon', 'lieux', 'SELECT') AS a, has_table_privilege('anon', 'lieux', 'INSERT') AS b,
  has_table_privilege('service_role', 'lieux', 'UPDATE') AS c, has_table_privilege('service_role', 'lieux', 'DELETE') AS d,
  has_column_privilege('anon', 'avis', 'lieu_id', 'SELECT') AS e, has_column_privilege('anon', 'photos', 'lieu_id', 'SELECT') AS f`)).rows[0];
assert.deepEqual(droits, { a: true, b: false, c: true, d: false, e: true, f: true });
console.log('025 : 8 scénarios verts');
