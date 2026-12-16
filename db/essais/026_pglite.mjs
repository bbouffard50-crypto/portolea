// Essai de db/migrations/026_avis_video.sql sur PGlite (mémoire « migrations-pglite-harness ») :
// copier dans un dossier où @electric-sql/pglite@0.3 est installé, puis RACINE=<projet>/ node 026_pglite.mjs
// Les fonctions de contrôle viennent telles quelles de 004 et les valeurs du vrai seed : un avis de port détaillé est refusé
// sans le seed (incident du 16/12) et accepté avec ; le lien vidéo suit sa règle et envoie l'avis en relecture.
import { PGlite } from '@electric-sql/pglite';
import { readFileSync } from 'node:fs';
import assert from 'node:assert';
const RACINE = process.env.RACINE || new URL('../../', import.meta.url).pathname;
const db = new PGlite();
const q = (s, p) => db.query(s, p);
const refuse = async (f, code) => { let e = null; try { await f(); } catch (x) { e = x; } assert.ok(e, 'aurait dû être refusé : ' + code); assert.match(String(e.message), new RegExp(code)); };
const M004 = readFileSync(RACINE + 'db/migrations/004_avis.sql', 'utf8');
const extrait = (debut, fin) => M004.slice(M004.indexOf(debut), M004.indexOf(fin, M004.indexOf(debut)));
const A = '00000000-0000-5000-8000-00000000000a', C = '00000000-0000-5000-8000-00000000000c';
await db.exec(`
CREATE ROLE anon; CREATE ROLE authenticated; CREATE ROLE service_role;
CREATE SCHEMA auth;
CREATE FUNCTION auth.uid() RETURNS uuid LANGUAGE sql STABLE AS $$ SELECT nullif(current_setting('app.uid', true), '')::uuid $$;
CREATE TABLE profils (id uuid PRIMARY KEY, langue char(2) DEFAULT 'fr', bateau jsonb, role text DEFAULT 'membre');
INSERT INTO profils (id, role) VALUES ('${A}', 'membre'), ('${C}', 'confiance');
CREATE FUNCTION est_moderateur() RETURNS boolean LANGUAGE sql STABLE AS $$ SELECT false $$;
CREATE TABLE valeurs_permises (bloc text, champ text, valeur text, PRIMARY KEY (bloc, champ, valeur));
CREATE TABLE mots_signales (mot text PRIMARY KEY);
CREATE TABLE avis (id bigserial PRIMARY KEY, membre_id uuid, ext_key text NOT NULL, note smallint NOT NULL, texte text, langue char(2),
  visite date NOT NULL, conditions jsonb NOT NULL DEFAULT '{}', criteres jsonb NOT NULL DEFAULT '{}', faits jsonb NOT NULL DEFAULT '{}',
  services text[] NOT NULL DEFAULT '{}', bateau jsonb, statut text NOT NULL DEFAULT 'en_relecture', motif_refus text,
  modere_par uuid, modere_le timestamptz, cree_le timestamptz NOT NULL DEFAULT now(), modifie_le timestamptz);
CREATE TYPE contribution_statut AS ENUM ('en_relecture', 'publie', 'refuse', 'retire');
${extrait('CREATE FUNCTION filtre_automatique', 'REVOKE ALL ON FUNCTION filtre_automatique')}
${extrait('CREATE FUNCTION verifier_valeurs', 'CREATE FUNCTION verifier_services')}
${extrait('CREATE FUNCTION verifier_services', '-- Un membre a-t-il')}
${extrait('CREATE FUNCTION quota_atteint', '-- Avis : le membre')}
${extrait('CREATE FUNCTION avis_avant', 'CREATE TRIGGER avis_avant')}
CREATE TRIGGER avis_avant BEFORE INSERT OR UPDATE ON avis FOR EACH ROW EXECUTE FUNCTION avis_avant();
`);
const membre = uid => db.exec(`SELECT set_config('app.uid', '${uid}', false)`);
const ecrire = (cle, champs) => q(`INSERT INTO avis (ext_key, note, visite, ${Object.keys(champs).join(', ')}) VALUES ($1, 4, '2026-11-01', ${Object.keys(champs).map((_, i) => '$' + (i + 2)).join(', ')}) RETURNING *`, [cle, ...Object.values(champs)]);
const PORT = { criteres: JSON.stringify({ accueil: 'bon', sanitaires: 'corrects' }), faits: JSON.stringify({ poste: 'catway', tension: '220' }), services: ['wifi'] };

// Avant 026, base telle que le 16/12 : seed d'avant les ports (ici vide de valeurs de port) → refus, message qui nomme le champ.
await db.exec(`INSERT INTO valeurs_permises VALUES ('criteres', 'roulis', 'calme')`);
await membre(A);
await refuse(() => ecrire('port/1', { criteres: PORT.criteres }), 'champ_inconnu: criteres.accueil');

// 026 + vrai seed (exécuté ensuite, comme sur Supabase).
await db.exec(readFileSync(RACINE + 'db/migrations/026_avis_video.sql', 'utf8'));
await db.exec(readFileSync(RACINE + 'db/seeds/valeurs_permises.sql', 'utf8'));
await refuse(() => ecrire('port/1', { services: ['inexistant'] }), 'service_inconnu: inexistant');   // le service refusé est nommé
assert.equal((await ecrire('port/1', PORT)).rows[0].statut, 'en_relecture', 'avis de port détaillé accepté');

// Vidéo : hébergeurs connus en https, sinon refus ; vide → NULL ; avec vidéo, relecture même pour un contributeur de confiance.
await membre(C);
assert.equal((await ecrire('port/2', { texte: 'Très bien', video: '  ' })).rows[0].video, null);
assert.equal((await ecrire('port/3', { texte: 'Très bien' })).rows[0].statut, 'publie');
const r = (await ecrire('port/4', { texte: 'Très bien', video: 'https://youtu.be/abc123' })).rows[0];
assert.deepEqual([r.statut, r.video], ['en_relecture', 'https://youtu.be/abc123']);
for (const ok of ['https://www.youtube.com/watch?v=abc', 'https://vimeo.com/123', 'https://m.facebook.com/x/videos/1', 'https://www.instagram.com/reel/x/', 'https://vm.tiktok.com/ZM/', 'https://fb.watch/x/'])
  await ecrire('ok/' + ok, { video: ok });
for (const non of ['http://youtu.be/abc', 'https://evil.com/youtube.com/x', 'https://youtube.com.evil.com/x', 'javascript:alert(1)', 'https://youtu.be/a b', 'https://youtu.be/' + 'a'.repeat(300)])
  await refuse(() => ecrire('non/' + non.slice(0, 40), { video: non }), 'avis_video_check');
// Un avis publié auquel on ajoute une vidéo repasse en relecture.
await q(`UPDATE avis SET video = 'https://youtu.be/xyz' WHERE ext_key = 'port/3'`);
assert.equal((await q(`SELECT statut FROM avis WHERE ext_key = 'port/3'`)).rows[0].statut, 'en_relecture');
console.log('026 : tous les scénarios passent');
