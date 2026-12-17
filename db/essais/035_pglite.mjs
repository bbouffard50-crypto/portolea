// Essai de db/migrations/035_bourse_retours.sql sur PGlite (mémoire « migrations-pglite-harness ») :
// copier dans un dossier où @electric-sql/pglite@0.3 est installé, puis RACINE=<projet>/ node 035_pglite.mjs
// 007, 028 à 034 sont joués tels quels, puis 035 (stockage simulé : storage.buckets, storage.objects, storage.foldername) ; net.http_post est remplacé par une table ; l'envoi d'e-mails est remplacé par une table. Les écritures des membres passent par le rôle authenticated (RLS et droits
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
await db.exec(`CREATE SCHEMA storage; CREATE TABLE storage.buckets (id text PRIMARY KEY, name text, public boolean, file_size_limit bigint, allowed_mime_types text[]);
  CREATE TABLE storage.objects (id bigserial PRIMARY KEY, bucket_id text, name text); ALTER TABLE storage.objects ENABLE ROW LEVEL SECURITY;
  CREATE FUNCTION storage.foldername(name text) RETURNS text[] LANGUAGE sql IMMUTABLE AS $$ SELECT (string_to_array(name, '/'))[1:array_length(string_to_array(name, '/'), 1) - 1] $$;
  GRANT USAGE ON SCHEMA storage TO authenticated, anon; GRANT SELECT, INSERT, DELETE ON storage.objects TO authenticated; GRANT USAGE ON SEQUENCE storage.objects_id_seq TO authenticated;`);
await db.exec(lire('035_bourse_retours.sql'));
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
const MQ = { k: 'MQ', n: 'Martinique', la: 14.64, lo: -61.02 };
const zone = z => JSON.stringify(z);
const essai = async (uid, champs) => {   // l'insertion des annonces d'essai : par l'éditeur SQL (rôle propriétaire), jamais par un membre
  await admin();
  const c = Object.assign({ membre_id: uid, sens: 'equipiers', depart_cle: LM, arrivee_cle: BQ, date_debut: jour(20), date_fin: jour(27), places: 2, essai: true }, champs);
  const cles = Object.keys(c);
  return (await q(`INSERT INTO annonces (${cles.join(', ')}) VALUES (${cles.map((_, i) => '$' + (i + 1)).join(', ')}) RETURNING id`, cles.map(k => c[k]))).rows[0].id;
};
await admin(); await q(`INSERT INTO reglages VALUES ('telegram_jeton', '123:ABC'), ('telegram_canal', '@portolea_equipiers')`);
await q(`INSERT INTO equipiers (membre_id, papiers) VALUES ($1, $2), ($3, $2)`, [A, JSON.stringify({ identite: { lu_le: '2026-01-01', fin: '2030-01' } }), B]);
await comme(C); await q(`INSERT INTO alertes_trajets (membre_id, depart_nom, depart_lat, depart_lon, rayon_nm) VALUES ($1, 'Le Marin', 14.47, -60.87, 40)`, [C]);

// 1. Annonces d'essai : ni dans la vue publique, ni alerte, ni Telegram ; visibles dans annonces_essais ; sans quota ; un membre ne peut pas en créer.
await admin(); await q('DELETE FROM envois'); await q('DELETE FROM net.appels');
const essais = [];
for (let i = 0; i < 12; i++) essais.push(await essai(A, { date_debut: jour(20 + i), date_fin: jour(27 + i) }));
await visiteur();
assert.equal((await q('SELECT count(*)::int c FROM annonces_publiques WHERE id = ANY($1)', [essais])).rows[0].c, 0);
assert.equal((await q('SELECT count(*)::int c FROM annonces_essais WHERE id = ANY($1) AND essai', [essais])).rows[0].c, 12);
await admin();
assert.equal((await q('SELECT count(*)::int c FROM envois')).rows[0].c, 0);
assert.equal((await q('SELECT count(*)::int c FROM net.appels')).rows[0].c, 0);
await refuse(() => annonce(B, { essai: true }), 'permission denied');
await comme(A); await refuse(() => q('UPDATE annonces SET essai = false WHERE id = $1', [essais[0]]), 'permission denied'); ok();
// L'effacement en une commande.
await admin(); assert.equal((await q('DELETE FROM annonces WHERE essai')).affectedRows, 12); ok();

// 2. L'équipier embarque d'une zone, sans arrivée, sur un mois : alerte (zone à 40 milles du Marin) et Telegram avec le nom de la zone.
await admin(); await q('DELETE FROM envois'); await q('DELETE FROM net.appels');
const z1 = await annonce(B, { sens: 'embarquement', depart_cle: null, arrivee_cle: null, zone_depart: zone(MQ), escales: [], caisse: {}, periode: 'mois',
  date_debut: jour(1), date_fin: jour(29), texte: 'Équipière motivée, quarts de nuit.' });
await visiteur();
r = (await q('SELECT depart_cle, depart_nom, zone_depart, arrivee_cle, periode, pro, essai FROM annonces_publiques WHERE id = $1', [z1])).rows[0];
assert.equal(r.depart_cle, null); assert.equal(r.depart_nom, null); assert.equal(r.zone_depart.n, 'Martinique'); assert.equal(r.arrivee_cle, null);
assert.equal(r.periode, 'mois'); assert.equal(r.pro, false); assert.equal(r.essai, false); ok();
await admin();
r = (await q('SELECT a, objet FROM envois')).rows;
assert.equal(r.length, 1); assert.equal(r[0].a, 'c@x'); assert.equal(r[0].objet, 'Nouvelle annonce sur votre trajet : Martinique');
r = (await q('SELECT body FROM net.appels')).rows;
assert.equal(r.length, 1); assert.match(r[0].body.text, /^⛵ Martinique\n/); assert.match(r[0].body.text, /\(±\)/); ok();
// Une zone d'arrivée ; un marin pro.
await annonce(B, { sens: 'embarquement', depart_cle: LM, arrivee_cle: null, zone_arrivee: zone({ k: 'VC', n: 'Saint-Vincent-et-les-Grenadines', la: 13.0, lo: -61.2 }),
  escales: [], caisse: {}, pro: true, periode: 'saison', date_debut: jour(2), date_fin: jour(120) }); ok();

// 3. Ce qui reste refusé.
await refuse(() => annonce(A, { depart_cle: null, zone_depart: zone(MQ) }), 'annonces_trajet_bateau');          // le bateau part d'un port
await refuse(() => annonce(A, { periode: 'mois' }), 'annonces_trajet_bateau');                                   // et dit ses dates
await refuse(() => annonce(A, { pro: true }), 'annonces_pro_equipier');
await refuse(() => annonce(B, { sens: 'embarquement', zone_depart: zone(MQ) }), 'annonces_un_depart');          // un port ou une zone, pas les deux
await refuse(() => annonce(B, { sens: 'embarquement', depart_cle: null }), 'annonces_un_depart');
await refuse(() => annonce(B, { sens: 'embarquement', arrivee_cle: BQ, zone_arrivee: zone(MQ) }), 'annonces_une_arrivee');
await refuse(() => annonce(B, { sens: 'embarquement', depart_cle: null, zone_depart: zone({ k: 'MQ', n: 'Martinique', la: 14 }) }), 'zone_depart_check');
await refuse(() => annonce(B, { sens: 'embarquement', depart_cle: null, zone_depart: zone({ ...MQ, x: 1 }) }), 'zone_depart_check');
await refuse(() => annonce(B, { sens: 'embarquement', periode: 'annee' }), 'periode_check'); ok();

// 4. Le bateau saisi dans l'annonce : trimaran, photos dans son dossier, cinq au plus ; la vue publique montre les photos.
await comme(A);
const p = i => `${A}/photo${i}abc.webp`;
const t1 = (await q(`INSERT INTO flotte (membre_id, modele, type, longueur_m, annee, fiche, photos) VALUES ($1, 'Neel 47', 'trimaran', 14.3, 2019, '{"cabines": 4}', $2) RETURNING id`,
  [A, [p(1), p(2)]])).rows[0].id;
await refuse(() => q(`INSERT INTO flotte (membre_id, modele, type, photos) VALUES ($1, 'Lagoon 42', 'cata', $2)`, [A, [`${B}/photo1abc.webp`]]), 'flotte_photos_valides');
await refuse(() => q(`INSERT INTO flotte (membre_id, modele, type, photos) VALUES ($1, 'Lagoon 42', 'cata', $2)`, [A, [1, 2, 3, 4, 5, 6].map(p)]), 'flotte_photos_valides');
await refuse(() => q(`INSERT INTO flotte (membre_id, modele, type, photos) VALUES ($1, 'Lagoon 42', 'cata', $2)`, [A, [`${A}/../x.webp`]]), 'flotte_photos_valides');
await refuse(() => q(`INSERT INTO flotte (membre_id, modele, type) VALUES ($1, 'Optimist', 'deriveur')`, [A]), 'flotte_type_check');
r = (await q('SELECT bateau FROM profils WHERE id = $1', [A])).rows[0].bateau;
assert.equal(r.type, 'catamaran'); ok();
const a1 = await annonce(A, { bateau_id: t1 });
await visiteur();
r = (await q('SELECT bateau FROM annonces_publiques WHERE id = $1', [a1])).rows[0].bateau;
assert.deepEqual(r.photos, [p(1), p(2)]); assert.equal(r.type, 'trimaran'); assert.equal(r.fiche.cabines, 4); ok();
// Le stockage : son dossier seulement.
await comme(A); await q(`INSERT INTO storage.objects (bucket_id, name) VALUES ('bateaux', $1)`, [p(3)]);
await refuse(() => q(`INSERT INTO storage.objects (bucket_id, name) VALUES ('bateaux', $1)`, [`${B}/photo1abc.webp`]), 'row-level security');
await admin(); assert.equal((await q(`SELECT public FROM storage.buckets WHERE id = 'bateaux'`)).rows[0].public, true); ok();

// 5. Avis croisés : la vue tient avec une annonce partie d'une zone.
await visiteur(); await q('SELECT * FROM avis_equipage_publics'); ok();

console.log(`035 : ${n} vérifications vertes`);
