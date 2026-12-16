// Essai de db/migrations/030_equipiers_profils_messages.sql sur PGlite (mémoire « migrations-pglite-harness ») :
// copier dans un dossier où @electric-sql/pglite@0.3 est installé, puis RACINE=<projet>/ node 030_pglite.mjs
// 007, 028 et 029 sont joués tels quels, puis 030 ; l'envoi d'e-mails est remplacé par une table. Les écritures des membres passent par le rôle authenticated (RLS et droits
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
const json = o => JSON.stringify(o);
const auj = jour(0), moisPlus = n => jour(n * 31).slice(0, 7);
const profil = async (uid, champs) => {
  await comme(uid);
  const c = Object.assign({ membre_id: uid, visible: true, presentation: 'Navigue depuis dix ans, aime les quarts de nuit.' }, champs);
  const cles = Object.keys(c);
  return q(`INSERT INTO equipiers (${cles.join(', ')}) VALUES (${cles.map((_, i) => '$' + (i + 1)).join(', ')})
    ON CONFLICT (membre_id) DO UPDATE SET ${cles.filter(k => k !== 'membre_id').map(k => k + ' = EXCLUDED.' + k).join(', ')} RETURNING *`,
    cles.map(k => k === 'papiers' ? json(c[k]) : c[k]));
};

// 1. Papiers lus : la date est celle du serveur, jamais celle du navigateur ; un papier inchangé garde la sienne.
let e = (await profil(A, { papiers: { identite: { lu_le: '2020-01-01', fin: moisPlus(24) } }, langues: ['fr', 'en'], competences: ['cuisine'] })).rows[0];
assert.equal(e.papiers.identite.lu_le, auj); assert.equal(e.papiers.identite.fin, moisPlus(24)); ok();
await admin(); await db.exec('ALTER TABLE equipiers DISABLE TRIGGER equipier_avant');  // une lecture faite le 02/01
await q(`UPDATE equipiers SET papiers = jsonb_set(papiers, '{identite,lu_le}', '"2026-01-02"') WHERE membre_id = $1`, [A]);
await db.exec('ALTER TABLE equipiers ENABLE TRIGGER equipier_avant');
await comme(A);
await q(`UPDATE equipiers SET presentation = 'Autre texte', papiers = papiers || '{"permis_cotier": {"lu_le": "1999-01-01"}}' WHERE membre_id = $1`, [A]);
e = (await q('SELECT papiers FROM equipiers WHERE membre_id = $1', [A])).rows[0];
assert.equal(e.papiers.identite.lu_le, '2026-01-02'); assert.equal(e.papiers.permis_cotier.lu_le, auj); ok();
// Ni numéro, ni nom, ni type inconnu : seulement le type, la date et le mois de fin.
await refuse(() => q(`UPDATE equipiers SET papiers = '{"identite": {"lu_le": "2026-01-01", "numero": "12AB34567"}}' WHERE membre_id = $1`, [A]), 'papiers_lus_valides|check');
await refuse(() => q(`UPDATE equipiers SET papiers = '{"passeport": {"lu_le": "2026-01-01"}}' WHERE membre_id = $1`, [A]), 'check');
await refuse(() => q(`UPDATE equipiers SET papiers = '{"identite": {"lu_le": "2026-01-01", "fin": "2030-13"}}' WHERE membre_id = $1`, [A]), 'check');
await refuse(() => q(`UPDATE equipiers SET presentation = 'Appelez-moi au 06 12 34 56 78' WHERE membre_id = $1`, [A]), 'annonce_refusee_numero');
await refuse(() => q(`UPDATE equipiers SET competences = '{astrologie}' WHERE membre_id = $1`, [A]), 'check'); ok();
// Un autre membre ne lit ni n'écrit le profil de A ; le visiteur passe par la vue.
await comme(B);
assert.equal((await q('SELECT * FROM equipiers WHERE membre_id = $1', [A])).rows.length, 0);
assert.equal((await q(`UPDATE equipiers SET presentation = 'x' WHERE membre_id = $1`, [A])).affectedRows, 0);
await refuse(() => q(`INSERT INTO equipiers (membre_id) VALUES ($1)`, [A]), 'row-level security'); ok();
await profil(B, { visible: false });
await visiteur();
await refuse(() => q('SELECT * FROM equipiers'), 'permission denied');
r = (await q('SELECT * FROM equipiers_publics')).rows;
assert.deepEqual(r.map(x => x.pseudo), ['marc']); assert.equal(r[0].verifie, true); assert.equal(r[0].papiers.identite.lu_le, '2026-01-02'); ok();
// Pièce expirée : le profil n'est plus vérifié.
await admin(); await q(`INSERT INTO equipiers (membre_id, papiers) VALUES ($1, '{"identite": {"lu_le": "2020-01-01", "fin": "2021-01"}}')`, [C]);
assert.equal((await q('SELECT membre_verifie($1) v', [C])).rows[0].v, false);
assert.equal((await q('SELECT membre_verifie($1) v', [B])).rows[0].v, false);
assert.equal((await q('SELECT membre_verifie($1) v', [A])).rows[0].v, true); ok();

// 2. Messagerie. B publie une annonce ; A (vérifié) lui écrit ; B (non vérifié) reçoit le message mais ne peut pas répondre.
const ab = await annonce(B, { texte: 'Transat retour, cherche deux équipiers.' });
await comme(A);
const conv = (await q('SELECT ecrire_a($1, NULL, $2) id', [ab, 'Bonjour, je suis libre ces dates.'])).rows[0].id;
assert.ok(conv); ok();
await admin();
r = (await q('SELECT * FROM envois')).rows;
assert.equal(r.length, 1); assert.equal(r[0].a, 'b@x'); assert.match(r[0].objet, /marc vous a écrit/); assert.ok(!r[0].texte.includes('libre ces dates')); ok();
// Deuxième message non lu : pas de deuxième e-mail ; même conversation rendue.
await comme(A);
assert.equal((await q('SELECT ecrire_a($1, NULL, $2) id', [ab, 'Et je cuisine.'])).rows[0].id, conv);
await admin(); assert.equal((await q('SELECT count(*)::int n FROM envois')).rows[0].n, 1); ok();
await comme(B);
r = (await q('SELECT * FROM mes_conversations')).rows;
assert.equal(r.length, 1); assert.equal(r[0].autre, 'marc'); assert.equal(r[0].autre_verifie, true); assert.equal(Number(r[0].non_lus), 2);
assert.equal(r[0].dernier, 'Et je cuisine.'); ok();
await refuse(() => q('INSERT INTO messages (conversation_id, auteur_id, texte) VALUES ($1, $2, $3)', [conv, B, 'Avec plaisir']), 'profil_non_verifie');
await refuse(() => q('SELECT ecrire_a($1, NULL, $2)', [ab, 'moi']), 'soi_meme|profil_non_verifie'); ok();
// B lit (lu_le), fait lire sa pièce, répond ; A est prévenu une fois.
assert.equal((await q('UPDATE messages SET lu_le = now() WHERE conversation_id = $1', [conv])).affectedRows, 2);
await profil(B, { visible: false, papiers: { identite: { lu_le: '2026-01-01', fin: moisPlus(12) } } });
await q('INSERT INTO messages (conversation_id, auteur_id, texte) VALUES ($1, $2, $3)', [conv, B, 'Avec plaisir, appelons-nous.']);
await admin(); r = (await q(`SELECT * FROM envois WHERE a = 'a@x'`)).rows; assert.equal(r.length, 1); ok();
// L'auteur ne marque pas ses propres messages lus ; il ne se fait pas passer pour l'autre.
await comme(A);
assert.equal((await q('UPDATE messages SET lu_le = now() WHERE auteur_id = $1', [A])).affectedRows, 0);
await refuse(() => q('INSERT INTO messages (conversation_id, auteur_id, texte) VALUES ($1, $2, $3)', [conv, B, 'faux']), 'row-level security');
await refuse(() => q('UPDATE messages SET texte = $1 WHERE conversation_id = $2', ['modifié', conv]), 'permission denied'); ok();
// Un tiers ne voit rien et n'écrit pas dans la conversation.
await admin(); await q(`UPDATE equipiers SET papiers = '{"identite": {"lu_le": "2026-01-01"}}' WHERE membre_id = $1`, [C]);
await comme(C);
assert.equal((await q('SELECT * FROM messages')).rows.length, 0);
assert.equal((await q('SELECT * FROM conversations')).rows.length, 0);
assert.equal((await q('SELECT * FROM mes_conversations')).rows.length, 0);
await refuse(() => q('INSERT INTO messages (conversation_id, auteur_id, texte) VALUES ($1, $2, $3)', [conv, C, 'coucou']), 'row-level security|conversation_inconnue'); ok();
// Profil invisible : on ne l'aborde pas hors annonce ; une annonce pourvue ne reçoit plus de premier message.
await refuse(() => q('SELECT ecrire_a(NULL, $1, $2)', [B, 'Bonjour']), 'membre_inconnu');
assert.ok((await q('SELECT ecrire_a(NULL, $1, $2) id', [A, 'Bonjour Marc'])).rows[0].id);
await comme(B); await q(`UPDATE annonces SET statut = 'pourvue' WHERE id = $1`, [ab]);
await comme(C); await refuse(() => q('SELECT ecrire_a($1, NULL, $2)', [ab, 'Encore une place ?']), 'annonce_fermee');
await visiteur(); await refuse(() => q('SELECT ecrire_a($1, NULL, $2)', [ab, 'x']), 'permission denied'); ok();
// Le modérateur ne lit une conversation que signalée par l'un de ses membres (pas par un tiers).
await comme(M); assert.equal((await q('SELECT count(*)::int n FROM messages WHERE conversation_id = $1', [conv])).rows[0].n, 0);
await comme(C); await q(`INSERT INTO signalements (objet, objet_id, membre_id) VALUES ('message', $1, $2)`, [String(conv), C]);
await comme(M); assert.equal((await q('SELECT count(*)::int n FROM messages WHERE conversation_id = $1', [conv])).rows[0].n, 0);
await comme(B); await q(`INSERT INTO signalements (objet, objet_id, membre_id) VALUES ('message', $1, $2)`, [String(conv), B]);
await comme(M); assert.equal((await q('SELECT count(*)::int n FROM messages WHERE conversation_id = $1', [conv])).rows[0].n, 3); ok();

// 3. Avis croisés en double aveugle. Avant le départ : refusé.
await comme(A);
const avis = (auteur, cible, note, texte) => q(`INSERT INTO avis_equipage (annonce_id, auteur_id, cible_id, note, criteres, texte, milles)
  VALUES ($1, $2, $3, $4, '{"fiabilite": 5, "ambiance": 4}', $5, 320)`, [ab, auteur, cible, note, texte]);
await refuse(() => avis(A, B, 5, 'Super skipper'), 'voyage_pas_commence');
await admin(); await q(`UPDATE annonces SET date_debut = $1, date_fin = $2 WHERE id = $3`, [jour(-10), jour(-2), ab]);
// Sans conversation à double sens sur cette annonce : refusé (C a écrit à A hors annonce).
await comme(C); await refuse(() => q(`INSERT INTO avis_equipage (annonce_id, auteur_id, cible_id, note) VALUES ($1, $2, $3, 5)`, [ab, C, B]), 'pas_de_voyage_commun');
await comme(A);
await refuse(() => avis(A, A, 5, ''), 'row-level security|pas_de_voyage_commun');
await refuse(() => q(`INSERT INTO avis_equipage (annonce_id, auteur_id, cible_id, note, criteres) VALUES ($1, $2, $3, 5, '{"physique": 5}')`, [ab, A, B]), 'check');
await refuse(() => avis(A, B, 5, 'Écrivez-moi : marc@exemple.fr'), 'annonce_refusee_numero');
await avis(A, B, 5, 'Skipper prudent, bateau bien tenu.');
r = (await q('SELECT role FROM avis_equipage WHERE auteur_id = $1', [A])).rows[0];
assert.equal(r.role, 'skipper'); ok();  // B a publié une annonce « equipiers » : B est le skipper
await refuse(() => avis(A, B, 4, 'Deuxième'), 'duplicate key|unique'); ok();
// Double aveugle : ni le visiteur ni B ne voient l'avis de A tant que B n'a pas écrit le sien.
await visiteur(); assert.equal((await q('SELECT * FROM avis_equipage_publics')).rows.length, 0);
await comme(B); assert.equal((await q('SELECT * FROM avis_equipage')).rows.length, 0); ok();
await avis(B, A, 4, 'Équipier fiable, bonne humeur.');
await visiteur();
r = (await q('SELECT * FROM avis_equipage_publics ORDER BY note')).rows;
assert.deepEqual(r.map(x => [x.auteur, x.role, x.note]), [['elodie', 'equipier', 4], ['marc', 'skipper', 5]]);
assert.equal(r[0].depart_nom, 'Le Marin'); assert.ok(!('auteur_id' in r[0])); ok();
r = (await q('SELECT * FROM equipiers_publics WHERE pseudo = $1', ['marc'])).rows[0];
assert.equal(Number(r.avis), 1); assert.equal(Number(r.note), 4); assert.equal(Number(r.milles_confirmes), 320); ok();
r = (await q('SELECT auteur_bourse($1) a', [B])).rows[0].a;
assert.equal(r.verifie, true); assert.equal(r.profil, false); assert.equal(r.avis, 1); assert.equal(r.papiers.identite, auj); ok();
// Seul : visible au bout de 14 jours.
await admin(); await q(`DELETE FROM avis_equipage WHERE auteur_id = $1`, [B]);
await visiteur(); assert.equal((await q('SELECT * FROM avis_equipage_publics')).rows.length, 0);
await admin(); await q(`UPDATE avis_equipage SET cree_le = now() - interval '15 days'`);
await visiteur(); assert.equal((await q('SELECT * FROM avis_equipage_publics')).rows.length, 1); ok();
// Trop tard : 30 jours après la fin du voyage.
await admin(); await q(`UPDATE annonces SET date_debut = $1, date_fin = $2 WHERE id = $3`, [jour(-60), jour(-40), ab]);
await comme(B); await refuse(() => avis(B, A, 4, ''), 'avis_trop_tard'); ok();

// 4. Export et suppression de compte.
await comme(A);
r = (await q('SELECT mes_donnees() d')).rows[0].d;
assert.equal(r.equipier.presentation, 'Autre texte'); assert.ok(!('membre_id' in r.equipier));
assert.equal(r.messages.length, 2); assert.equal(r.avis_equipage.length, 1); assert.ok(!('cible_id' in r.avis_equipage[0])); ok();
await admin(); await q('DELETE FROM auth.users WHERE id = $1', [A]);
await visiteur(); assert.equal((await q('SELECT * FROM avis_equipage_publics')).rows[0].auteur, 'membre supprimé');
assert.equal((await q('SELECT * FROM equipiers_publics')).rows.length, 0); ok();
await admin(); assert.equal((await q('SELECT count(*)::int n FROM conversations')).rows[0].n, 0); ok();

console.log(`030 : ${n} vérifications vertes`);
