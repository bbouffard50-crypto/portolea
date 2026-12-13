import { PGlite } from '@electric-sql/pglite';
import { readFileSync } from 'node:fs';
import assert from 'node:assert';
const db = new PGlite();
const q = (s, p) => db.query(s, p);
const uid1 = '11111111-1111-1111-1111-111111111111';
await db.exec(`
CREATE SCHEMA auth; CREATE TABLE auth.users (id uuid PRIMARY KEY, email text);
CREATE FUNCTION auth.uid() RETURNS uuid LANGUAGE sql STABLE AS $$ SELECT nullif(current_setting('app.uid', true), '')::uuid $$;
CREATE TABLE profils (id uuid PRIMARY KEY, role text NOT NULL DEFAULT 'membre');
INSERT INTO auth.users VALUES ('${uid1}', 'm@x.fr'); INSERT INTO profils VALUES ('${uid1}', 'membre');
CREATE FUNCTION est_moderateur() RETURNS boolean LANGUAGE sql STABLE AS $$ SELECT coalesce((SELECT role IN ('moderateur','admin') FROM profils WHERE id = auth.uid()), false) $$;
CREATE TABLE reglages (cle text PRIMARY KEY, valeur text NOT NULL); INSERT INTO reglages VALUES ('compte_recette', 'recette@x.fr');
CREATE FUNCTION reglage(p_cle text) RETURNS text LANGUAGE sql STABLE AS $$ SELECT valeur FROM reglages WHERE cle = p_cle $$;
CREATE TABLE envois (objet text, texte text, quand timestamptz DEFAULT now());
CREATE FUNCTION alerter_admin(p_objet text, p_texte text) RETURNS void LANGUAGE sql AS $$ INSERT INTO envois (objet, texte) VALUES (p_objet, p_texte) $$;
CREATE TABLE avis (id bigserial PRIMARY KEY, membre_id uuid, ext_key text, statut text DEFAULT 'en_relecture', modere_par uuid, cree_le timestamptz DEFAULT now());
CREATE TABLE photos (id bigserial PRIMARY KEY, membre_id uuid, avis_id bigint, ext_key text, statut text DEFAULT 'en_relecture', modere_par uuid, cree_le timestamptz DEFAULT now());
CREATE TABLE suggestions (id bigserial PRIMARY KEY, membre_id uuid, genre text, ext_key text, nom text, statut text DEFAULT 'en_relecture', modere_par uuid, cree_le timestamptz DEFAULT now());
CREATE TABLE signalements (
  id bigserial PRIMARY KEY,
  objet text NOT NULL CHECK (objet IN ('avis', 'photo', 'lieu', 'suggestion')), objet_id text NOT NULL,
  motif text NOT NULL CHECK (motif IN ('illegal', 'injurieux', 'publicite', 'donnees_personnelles', 'faux', 'droit_auteur', 'autre')),
  texte text CHECK (char_length(texte) <= 1000), membre_id uuid REFERENCES profils(id) ON DELETE SET NULL, email text,
  statut text NOT NULL DEFAULT 'a_traiter' CHECK (statut IN ('a_traiter', 'traite', 'rejete')), reponse text,
  modere_par uuid REFERENCES profils(id) ON DELETE SET NULL, modere_le timestamptz, cree_le timestamptz NOT NULL DEFAULT now(),
  CHECK (membre_id IS NOT NULL OR email ~ '^[^\\s@]+@[^\\s@]+\\.[^\\s@]+$'));
CREATE FUNCTION signalements_avant() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RETURN NEW; END $$;
CREATE TRIGGER signalements_avant BEFORE INSERT OR UPDATE ON signalements FOR EACH ROW EXECUTE FUNCTION signalements_avant();
CREATE TABLE alertes_etat (id boolean PRIMARY KEY DEFAULT true CHECK (id), dernier_envoi timestamptz, en_attente integer NOT NULL DEFAULT 0);
INSERT INTO alertes_etat DEFAULT VALUES;
CREATE FUNCTION alerter_moderation() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RETURN NEW; END $$;
CREATE TRIGGER signalements_alerte AFTER INSERT ON signalements FOR EACH ROW EXECUTE FUNCTION alerter_moderation();
CREATE TRIGGER avis_alerte AFTER INSERT ON avis FOR EACH ROW EXECUTE FUNCTION alerter_moderation();
`);
const sql = readFileSync('/Users/benoitbouffard/Downloads/nootic/db/migrations/024_signalements_quota_index.sql', 'utf8');
await db.exec(sql);
const anon = () => q(`SELECT set_config('app.uid', '', false)`);
const membre = () => q(`SELECT set_config('app.uid', '${uid1}', false)`);
const signaler = (email) => q(`INSERT INTO signalements (objet, objet_id, motif, texte, email) VALUES ('avis', '1', 'faux', ' x ', $1)`, [email]);
const refuse = async (f, code) => { let e = null; try { await f(); } catch (x) { e = x; } assert.ok(e, 'aurait dû être refusé : ' + code); assert.match(String(e.message), new RegExp(code)); };
const envois = async () => (await q('SELECT count(*)::int AS n FROM envois')).rows[0].n;

// 1. anonyme : 3 par e-mail et par heure
await anon();
for (let i = 0; i < 3; i++) await signaler('A@X.fr');
await refuse(() => signaler('a@x.fr'), 'quota_signalements');
assert.equal((await q(`SELECT count(*)::int AS n FROM signalements WHERE email = 'a@x.fr'`)).rows[0].n, 3, 'email normalisé en minuscules');
// 2. anonymes : 20 par heure en tout
for (let i = 0; i < 17; i++) await signaler(`v${i}@x.fr`);
await refuse(() => signaler('nouveau@x.fr'), 'quota_signalements');
// 3. membre : 10 par heure, l'e-mail saisi ignoré
await membre();
for (let i = 0; i < 10; i++) await signaler('ignore@x.fr');
await refuse(() => signaler('ignore@x.fr'), 'quota_signalements');
assert.equal((await q(`SELECT count(*)::int AS n FROM signalements WHERE membre_id = '${uid1}' AND email IS NULL`)).rows[0].n, 10);
// 4. alertes : un seul e-mail urgent pour tous ces signalements (moins de 15 min), puis un récapitulatif « +N »
assert.equal(await envois(), 1, 'un seul e-mail urgent');
assert.equal((await q('SELECT urgents_en_attente FROM alertes_etat')).rows[0].urgents_en_attente, 29);
await q(`UPDATE alertes_etat SET dernier_urgent = now() - interval '16 minutes', urgents_en_attente = 5`);
await q(`DELETE FROM signalements`); await anon(); await signaler('b@x.fr');
assert.equal(await envois(), 2);
const dernier = (await q('SELECT objet, texte FROM envois ORDER BY quand DESC, objet LIMIT 1')).rows[0];
assert.match(dernier.objet, /\(\+5\)/); assert.match(dernier.texte, /5 autres signalements/);
assert.equal((await q('SELECT urgents_en_attente FROM alertes_etat')).rows[0].urgents_en_attente, 0);
// 5. un avis suit toujours l'anti-rafale d'une heure, indépendamment des signalements
await membre(); await q(`INSERT INTO avis (membre_id, ext_key) VALUES ('${uid1}', 'k/1')`); await q(`INSERT INTO avis (membre_id, ext_key) VALUES ('${uid1}', 'k/2')`);
assert.equal(await envois(), 3); assert.equal((await q('SELECT en_attente FROM alertes_etat')).rows[0].en_attente, 1);
// 6. robot de recette : pas d'alerte, mais le quota s'applique
await anon(); await q(`UPDATE alertes_etat SET dernier_urgent = NULL`); await signaler('recette@x.fr'); assert.equal(await envois(), 3);
// 7. index
const idx = (await q(`SELECT indexname FROM pg_indexes WHERE schemaname = 'public'`)).rows.map(r => r.indexname);
for (const i of ['photos_membre_idx', 'photos_avis_idx', 'suggestions_membre_idx', 'signalements_membre_idx', 'signalements_email_idx', 'signalements_objet_idx', 'avis_modere_par_idx', 'signalements_modere_par_idx']) assert.ok(idx.includes(i), i);
// 8. e-mail trop long refusé par la contrainte : visiteur (l'adresse saisie par un membre est ignorée), quotas remis à zéro,
//    121 caractères refusés, 120 acceptés
await q('DELETE FROM signalements'); await anon();
await refuse(() => signaler('x'.repeat(116) + '@x.fr'), 'signalements_email_longueur');
await signaler('x'.repeat(115) + '@x.fr');
console.log('024 : 8 scénarios verts');
