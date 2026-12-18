// Essai de db/migrations/034_missions_emplois.sql sur PGlite (mémoire « migrations-pglite-harness ») :
// copier dans un dossier où @electric-sql/pglite@0.3 est installé, puis RACINE=<projet>/ node 034_pglite.mjs
// 007, 028 à 033 sont joués tels quels, puis 034 ; net.http_post est remplacé par une table ; l'envoi d'e-mails est remplacé par une table. Les écritures des membres passent par le rôle authenticated (RLS et droits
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
CREATE TABLE reglages (cle text PRIMARY KEY, valeur text); INSERT INTO reglages VALUES ('site_url', 'https://dev.portolea.com');
CREATE FUNCTION reglage(c text) RETURNS text LANGUAGE sql STABLE AS $$ SELECT valeur FROM reglages WHERE cle = c $$;
CREATE SCHEMA net; CREATE TABLE net.appels (url text, body jsonb);
CREATE FUNCTION net.http_post(url text, body jsonb, headers jsonb DEFAULT NULL, timeout_milliseconds int DEFAULT NULL) RETURNS bigint LANGUAGE sql AS $$ INSERT INTO net.appels VALUES (url, body) RETURNING 1::bigint $$;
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
await db.exec(lire('032_canal_telegram.sql'));
await db.exec(lire('033_annonces_regates.sql'));
await db.exec(lire('034_missions_emplois.sql'));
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
const mission = async (uid, champs) => {
  await comme(uid);
  const c = Object.assign({ membre_id: uid, genre: 'convoyage', poste: 'skipper', titre: 'Convoyage Le Marin → Bequia', depart_cle: LM, arrivee_cle: BQ,
    date_debut: jour(30), date_fin: jour(33), remuneration_min: 200, remuneration_max: 250, valide_jusqu: jour(20), diplomes: ['permis_hauturier'],
    texte: 'Catamaran de 45 pieds, retour en avion payé.' }, champs);
  const cles = Object.keys(c);
  return (await q(`INSERT INTO missions (${cles.join(', ')}) VALUES (${cles.map((_, i) => '$' + (i + 1)).join(', ')}) RETURNING id`, cles.map(k => c[k]))).rows[0].id;
};
const papiers = async (uid, p) => { await admin(); await q(`INSERT INTO equipiers (membre_id, papiers) VALUES ($1, $2) ON CONFLICT (membre_id) DO UPDATE SET papiers = $2`, [uid, JSON.stringify(p)]); };
const postuler = async (uid, mid, message = 'Dix ans de convoyages aux Antilles.') => { await comme(uid); return (await q('INSERT INTO candidatures (mission_id, membre_id, message) VALUES ($1, $2, $3) RETURNING id', [mid, uid, message])).rows[0].id; };

// 1. Publier ; la vue publique montre l'employeur (le pseudo), le visiteur la lit ; le texte est contrôlé.
const m1 = await mission(A, {});
await visiteur();
r = (await q('SELECT employeur, entreprise, depart_nom, arrivee_nom, diplomes FROM missions_publiques WHERE id = $1', [m1])).rows[0];
assert.equal(r.employeur, 'marc'); assert.equal(r.entreprise, false); assert.deepEqual(r.diplomes, ['permis_hauturier']); ok();
await refuse(() => q('SELECT * FROM missions'), 'permission denied');
await refuse(() => mission(A, { texte: 'Appelez le 06 12 34 56 78' }), 'annonce_refusee_numero');
await refuse(() => mission(A, { texte: 'Skipper de 25 à 35 ans' }), 'annonce_refusee_');
await refuse(() => mission(A, { depart_cle: 'nulle/part' }), 'lieu_inconnu');
await refuse(() => mission(A, { arrivee_cle: null }), 'check');                  // un convoyage a une arrivée
await refuse(() => mission(A, { valide_jusqu: jour(40) }), 'check');             // pas de candidature après le départ
await refuse(() => mission(A, { pour_entreprise: true }), 'sans_entreprise'); ok();
const m2 = await mission(A, { genre: 'emploi', poste: 'hotesse', titre: 'Hôtesse pour la saison', arrivee_cle: null, date_fin: null, diplomes: [], contrat: 'saison', unite: 'mois' });
// 2. Postuler : profil vérifié, diplômes demandés lus et pas expirés ; jamais à sa propre mission.
await refuse(() => postuler(B, m1), 'profil_non_verifie');
await papiers(B, { identite: { lu_le: '2026-01-01', fin: '2030-01' } });
await refuse(() => postuler(B, m1), 'diplome_manquant_permis_hauturier');
await papiers(B, { identite: { lu_le: '2026-01-01', fin: '2030-01' }, permis_hauturier: { lu_le: '2026-01-01', fin: '2020-01' } });
await refuse(() => postuler(B, m1), 'diplome_manquant_permis_hauturier');
await papiers(B, { identite: { lu_le: '2026-01-01', fin: '2030-01' }, permis_hauturier: { lu_le: '2026-01-01' } });
await admin(); await q('DELETE FROM envois');
const c1 = await postuler(B, m1);
await refuse(() => postuler(B, m1), 'duplicate|unique');
await papiers(A, { identite: { lu_le: '2026-01-01', fin: '2030-01' } });
await refuse(() => postuler(A, m2), 'soi_meme');
await refuse(() => postuler(B, m2, 'écrivez-moi : b@mail.fr'), 'annonce_refusee_numero'); ok();
// 3. L'auteur est prévenu sans le texte ; il lit la candidature et le profil ; un tiers non.
r = (await (async () => { await admin(); return q('SELECT a, objet, texte FROM envois'); })()).rows;
assert.equal(r.length, 1); assert.equal(r[0].a, 'a@x'); assert.ok(!r[0].texte.includes('Dix ans')); ok();
await comme(A);
r = (await q('SELECT pseudo, message, papiers FROM candidatures_recues')).rows;
assert.equal(r.length, 1); assert.equal(r[0].message, 'Dix ans de convoyages aux Antilles.'); assert.deepEqual(r[0].papiers, ['identite', 'permis_hauturier']); ok();
await comme(C);
assert.equal((await q('SELECT * FROM candidatures')).rows.length, 0);
assert.equal((await q('SELECT * FROM candidatures_recues')).rows.length, 0);
assert.equal((await q(`UPDATE candidatures SET statut = 'retenue'`)).affectedRows, 0); ok();
// 4. L'auteur retient ; il ne peut changer le message ; le candidat ne peut se retenir lui-même, il peut retirer.
await comme(A); await q(`UPDATE candidatures SET statut = 'retenue' WHERE id = $1`, [c1]);
await refuse(() => q(`UPDATE candidatures SET message = 'x' WHERE id = $1`, [c1]), 'permission denied');
await comme(B);
assert.equal((await q(`UPDATE candidatures SET statut = 'retenue' WHERE id = $1`, [c1])).affectedRows, 0);
assert.equal((await q('SELECT statut FROM candidatures WHERE id = $1', [c1])).rows[0].statut, 'retenue');
await admin(); r = (await q("SELECT a, objet FROM envois WHERE objet LIKE 'Candidature retenue%'")).rows;
assert.equal(r.length, 1); assert.equal(r[0].a, 'b@x');
await comme(A); const conv = (await q('SELECT ecrire_a(NULL, $1, $2) c', [B, 'Bonjour, quand pouvez-vous embarquer ?'])).rows[0].c;
await comme(C); await refuse(() => q('SELECT ecrire_a(NULL, $1, $2)', [B, 'Bonjour']), 'membre_inconnu');
await comme(B); assert.equal((await q('SELECT count(*)::int c FROM messages WHERE conversation_id = $1', [conv])).rows[0].c, 1);
assert.equal((await q('DELETE FROM candidatures WHERE id = $1', [c1])).affectedRows, 1); ok();
// 5. Mission pourvue : plus de candidature ; suspendue par la modération seulement.
await comme(A); await q(`UPDATE missions SET statut = 'pourvue' WHERE id = $1`, [m1]);
await refuse(() => postuler(B, m1), 'annonce_fermee');
await comme(A); await refuse(() => q(`UPDATE missions SET statut = 'suspendue' WHERE id = $1`, [m2]), 'statut_reserve'); ok();
// 6. Export.
await comme(A); r = (await q('SELECT mes_donnees() d')).rows[0].d;
assert.equal(r.missions.length, 2); assert.ok(!('membre_id' in r.missions[0])); ok();

console.log(`034 : ${n} vérifications vertes`);
