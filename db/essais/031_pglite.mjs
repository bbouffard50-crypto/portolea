// Essai de db/migrations/031_alertes_trajets.sql sur PGlite (mémoire « migrations-pglite-harness ») :
// copier dans un dossier où @electric-sql/pglite@0.3 est installé, puis RACINE=<projet>/ node 031_pglite.mjs
// 007, 028, 029 et 030 sont joués tels quels, puis 031 ; l'envoi d'e-mails est remplacé par une table. Les écritures des membres passent par le rôle authenticated (RLS et droits
// par colonne), la lecture publique par le rôle anon, comme sur Supabase.
import { PGlite } from '@electric-sql/pglite';
import { readFileSync } from 'node:fs';
import assert from 'node:assert';
const RACINE = process.env.RACINE || new URL('../../', import.meta.url).pathname;
const db = new PGlite();
const q = (s, p) => db.query(s, p);
const refuse = async (f, code) => { let e = null; try { await f(); } catch (x) { e = x; } assert.ok(e, 'aurait dû être refusé : ' + code); assert.match(String(e.message), new RegExp(code)); };
const lire = f => readFileSync(RACINE + 'db/migrations/' + f, 'utf8');
const extrait = (texte, debut, fin) => { const i = texte.indexOf(debut); assert.ok(i >= 0, debut); return texte.slice(i, texte.indexOf(fin, i)); };
const A = '00000000-0000-5000-8000-00000000000a', B = '00000000-0000-5000-8000-00000000000b', M = '00000000-0000-5000-8000-00000000000d', C = '00000000-0000-5000-8000-00000000000c';
const LM = 'martinique/le-marin', BQ = 'grenadines/bequia', RB = 'sainte-lucie/rodney-bay';
await db.exec(`
CREATE ROLE anon; CREATE ROLE authenticated; CREATE ROLE service_role;
CREATE SCHEMA auth; GRANT USAGE ON SCHEMA auth TO authenticated, anon;
CREATE TABLE auth.users (id uuid PRIMARY KEY, email text);
CREATE FUNCTION auth.uid() RETURNS uuid LANGUAGE sql STABLE AS $$ SELECT nullif(current_setting('app.uid', true), '')::uuid $$;
CREATE TABLE profils (id uuid PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE, pseudo text, bateau jsonb, role text DEFAULT 'membre',
  cree_le timestamptz NOT NULL DEFAULT now());
CREATE FUNCTION mon_role() RETURNS text LANGUAGE sql STABLE SECURITY DEFINER AS $$ SELECT role FROM profils WHERE id = auth.uid() $$;
${extrait(lire('004_avis.sql'), 'CREATE FUNCTION est_moderateur', '-- Vrai si un texte')}
INSERT INTO auth.users VALUES ('${A}', 'a@x'), ('${B}', 'b@x'), ('${M}', 'm@x'), ('${C}', 'c@x');
INSERT INTO profils (id, pseudo, role) VALUES ('${A}', 'marc', 'membre'), ('${B}', 'elodie', 'membre'), ('${M}', 'modo', 'moderateur'), ('${C}', 'paul', 'membre');
ALTER TABLE profils ADD COLUMN langue char(2) NOT NULL DEFAULT 'fr';
CREATE VIEW membres_publics AS SELECT id, pseudo, role FROM profils; GRANT SELECT ON membres_publics TO anon, authenticated;
CREATE TABLE envois (a text, objet text, texte text);
CREATE FUNCTION envoyer_courriel(p_a text, p_objet text, p_texte text) RETURNS void LANGUAGE sql SECURITY DEFINER AS $$ INSERT INTO envois VALUES (p_a, p_objet, p_texte) $$;
CREATE FUNCTION reglage(c text) RETURNS text LANGUAGE sql STABLE AS $$ SELECT 'https://dev.portolea.com' $$;
CREATE FUNCTION pied_courriel(p_en boolean, p_raison text) RETURNS text LANGUAGE sql STABLE AS $$ SELECT E'\n--\n' || p_raison $$;
CREATE TABLE entreprises (id uuid PRIMARY KEY, nom text, site_web text);
CREATE TABLE entreprise_membres (entreprise_id uuid, membre_id uuid, role text, ajoute_le timestamptz DEFAULT now());
${extrait(lire('006_entreprises.sql'), 'CREATE FUNCTION mon_entreprise', 'ALTER TABLE entreprises ENABLE')}
CREATE FUNCTION toucher_modifie_le() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN NEW.modifie_le := now(); RETURN NEW; END $$;
CREATE TABLE lieux (id uuid PRIMARY KEY, ext_key text UNIQUE, nom text, pays text, lat double precision, lon double precision);
INSERT INTO lieux VALUES ('00000000-0000-5000-8000-0000000000f1', '${LM}', 'Le Marin', 'MQ', 14.47, -60.87),
  ('00000000-0000-5000-8000-0000000000f2', '${BQ}', 'Admiralty Bay', 'VC', 13.0, -61.24),
  ('00000000-0000-5000-8000-0000000000f3', '${RB}', 'Rodney Bay', 'LC', 14.08, -60.95);
GRANT SELECT ON lieux TO anon, authenticated;
${extrait(lire('025_lieux.sql'), 'CREATE FUNCTION rattacher_lieu', 'REVOKE EXECUTE ON FUNCTION rattacher_lieu')}
CREATE TABLE consentements (membre_id uuid); CREATE TABLE listes (id bigint, nom text, membre_id uuid);
CREATE TABLE lieux_sauvegardes (liste_id bigint); CREATE TABLE avis (membre_id uuid); CREATE TABLE photos (membre_id uuid);
CREATE TABLE suggestions (membre_id uuid);
CREATE TABLE signalements (id bigserial PRIMARY KEY, objet text NOT NULL CHECK (objet IN ('avis', 'photo', 'lieu', 'suggestion')),
  objet_id text NOT NULL, membre_id uuid);
CREATE TABLE itineraires (id uuid PRIMARY KEY DEFAULT gen_random_uuid(), titre text, langue text, message text, parametres jsonb,
  cree_le timestamptz, entreprise_id uuid, auteur_id uuid);
CREATE TABLE itineraire_retours (membre_id uuid);
GRANT USAGE ON SCHEMA public TO authenticated, anon;
`);
await db.exec(lire('007_flotte.sql'));
await db.exec(lire('028_mes_bateaux.sql'));
await db.exec(lire('029_annonces.sql'));
await db.exec(lire('030_equipiers_profils_messages.sql'));
await db.exec(lire('031_alertes_trajets.sql'));
await db.exec(`GRANT SELECT ON consentements, listes, lieux_sauvegardes, avis, photos, suggestions, signalements, itineraires,
  itineraire_retours, profils, entreprises, entreprise_membres TO authenticated; GRANT EXECUTE ON FUNCTION mes_donnees() TO authenticated;
  GRANT INSERT (objet, objet_id, membre_id) ON signalements TO authenticated; ALTER TABLE signalements ENABLE ROW LEVEL SECURITY;
  CREATE POLICY s_lire ON signalements FOR SELECT TO authenticated USING (membre_id = auth.uid() OR est_moderateur()); CREATE POLICY s_ajouter ON signalements FOR INSERT TO authenticated WITH CHECK (true); GRANT USAGE ON SEQUENCE signalements_id_seq TO authenticated;`);

const comme = async uid => { await db.exec(`RESET ROLE; SELECT set_config('app.uid', '${uid}', false); SET ROLE authenticated`); };
const visiteur = async () => { await db.exec(`RESET ROLE; SELECT set_config('app.uid', '', false); SET ROLE anon`); };
const admin = () => db.exec('RESET ROLE');
const jour = n => new Date(Date.now() + n * 864e5).toISOString().slice(0, 10);
const caisse = { devise: 'EUR', postes: [{ l: 'Nourriture et eau', m: 12 }, { l: 'Gasoil', m: 6 }] };
const annonce = async (uid, champs) => {
  await comme(uid);
  const c = Object.assign({ membre_id: uid, sens: 'equipiers', depart_cle: LM, arrivee_cle: BQ, date_debut: jour(20), date_fin: jour(27),
    places: 2, caisse, escales: [{ k: RB, n: 'Rodney Bay', d: jour(21) }], texte: 'Croisière tranquille, quarts de nuit partagés.' }, champs);
  const cles = Object.keys(c);
  const r = await q(`INSERT INTO annonces (${cles.join(', ')}) VALUES (${cles.map((_, i) => '$' + (i + 1)).join(', ')}) RETURNING id`,
    cles.map(k => typeof c[k] === 'object' && c[k] !== null && !Array.isArray(c[k]) || k === 'escales' ? JSON.stringify(c[k]) : c[k]));
  return r.rows[0].id;
};
let n = 0, r; const ok = () => n++;
const alerte = async (uid, champs) => {
  await comme(uid);
  const c = Object.assign({ membre_id: uid, depart_nom: 'Le Marin', depart_lat: 14.47, depart_lon: -60.87, rayon_nm: 25 }, champs);
  const cles = Object.keys(c);
  return (await q(`INSERT INTO alertes_trajets (${cles.join(', ')}) VALUES (${cles.map((_, i) => '$' + (i + 1)).join(', ')}) RETURNING id`, cles.map(k => c[k]))).rows[0].id;
};
const envois = async () => { await admin(); return (await q('SELECT a, objet, texte FROM envois ORDER BY objet')).rows; };
const vider = async () => { await admin(); await q('DELETE FROM envois'); };

// 1. B veut aller du Marin à Bequia en anglais ; C ne regarde que Rodney Bay (10 M) ; A a sa propre alerte au Marin.
await alerte(B, { arrivee_nom: 'Bequia', arrivee_lat: 13.0, arrivee_lon: -61.24, du: jour(10), au: jour(40), langue: 'en' });
await alerte(C, { depart_nom: 'Rodney Bay', depart_lat: 14.08, depart_lon: -60.95, rayon_nm: 10 });
await alerte(A, {});
const a1 = await annonce(A, {});
r = await envois();
assert.equal(r.length, 1); assert.equal(r[0].a, 'b@x'); assert.match(r[0].objet, /^New listing on your route: Le Marin → Admiralty Bay/);
assert.ok(r[0].texte.includes(`/en/equipiers/annonce/${a1}/`)); assert.ok(!r[0].texte.includes('Croisière tranquille')); ok();
// 2. Arrivée hors du rayon : rien ; même annonce jamais signalée deux fois.
await vider();
await annonce(A, { arrivee_cle: RB, escales: [] });
assert.equal((await envois()).length, 0); ok();
await admin(); await q(`UPDATE annonces SET texte = 'modifiée' WHERE id = $1`, [a1]);
assert.equal((await envois()).length, 0); ok();
// 3. Dates : hors de la fenêtre, sauf dates souples à sept jours près ; type d'annonce filtré.
await vider();
await admin(); await q('DELETE FROM alertes_trajets'); await alerte(B, { au: jour(15), sens: 'equipiers' });
await annonce(C, {});                       // départ à J+20, alerte jusqu'à J+15 : non
assert.equal((await envois()).length, 0);
await annonce(C, { dates_souples: true });  // à sept jours près : oui
assert.equal((await envois()).length, 1);
await annonce(C, { sens: 'embarquement' });  // l'alerte ne veut que des bateaux
assert.equal((await envois()).length, 1); ok();
// 4. Dix alertes au plus ; chacun les siennes ; le visiteur rien ; les envois ne se lisent pas.
await admin(); await q('DELETE FROM alertes_trajets');
for (let i = 0; i < 10; i++) await alerte(B, { depart_nom: 'Le Marin ' + i });
await refuse(() => alerte(B, {}), 'quota_alertes'); ok();
await comme(C);
assert.equal((await q('SELECT * FROM alertes_trajets')).rows.length, 0);
assert.equal((await q('DELETE FROM alertes_trajets')).affectedRows, 0);
await refuse(() => q('SELECT * FROM alertes_envois'), 'permission denied');
await refuse(() => q(`INSERT INTO alertes_trajets (membre_id, depart_nom, depart_lat, depart_lon) VALUES ($1, 'x', 1, 1)`, [A]), 'row-level security');
await visiteur(); await refuse(() => q('SELECT * FROM alertes_trajets'), 'permission denied'); ok();
await comme(B);
assert.equal((await q('DELETE FROM alertes_trajets WHERE depart_nom = $1', ['Le Marin 0'])).affectedRows, 1);
await refuse(() => q(`INSERT INTO alertes_trajets (membre_id, depart_nom, depart_lat, depart_lon, arrivee_nom) VALUES ($1, 'x', 1, 1, 'y')`, [B]), 'check');
await refuse(() => q(`INSERT INTO alertes_trajets (membre_id, depart_nom, depart_lat, depart_lon, rayon_nm) VALUES ($1, 'x', 1, 1, 2)`, [B]), 'check'); ok();
// 5. Dix e-mails d'alerte par jour au plus.
await vider(); await admin(); await q('DELETE FROM alertes_envois');
await q(`UPDATE annonces SET cree_le = now() - interval '2 days'`);  // quota de cinq annonces par jour
for (const u of [A, C, M]) for (let i = 0; i < 4; i++) await annonce(u, { date_debut: jour(30 + i), date_fin: jour(35 + i) });
assert.equal((await envois()).length, 10); ok();
// 6. Export ; distance.
await comme(B);
r = (await q('SELECT mes_donnees() d')).rows[0].d;
assert.equal(r.alertes.length, 9); assert.ok(!('membre_id' in r.alertes[0])); ok();
r = (await q('SELECT round(milles_entre(14.47, -60.87, 13.0, -61.24)::numeric) m')).rows[0].m;
assert.equal(Number(r), 91); ok();

console.log(`031 : ${n} vérifications vertes`);
