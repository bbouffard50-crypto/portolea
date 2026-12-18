// Essai de db/migrations/029_annonces.sql sur PGlite (mémoire « migrations-pglite-harness ») :
// copier dans un dossier où @electric-sql/pglite@0.3 est installé, puis RACINE=<projet>/ node 029_pglite.mjs
// 007 puis 028 sont joués tels quels, puis 029. Les écritures des membres passent par le rôle authenticated (RLS et droits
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
const A = '00000000-0000-5000-8000-00000000000a', B = '00000000-0000-5000-8000-00000000000b', M = '00000000-0000-5000-8000-00000000000d';
const LM = 'martinique/le-marin', BQ = 'grenadines/bequia', RB = 'sainte-lucie/rodney-bay';
await db.exec(`
CREATE ROLE anon; CREATE ROLE authenticated; CREATE ROLE service_role;
CREATE SCHEMA auth; GRANT USAGE ON SCHEMA auth TO authenticated, anon;
CREATE TABLE auth.users (id uuid PRIMARY KEY);
CREATE FUNCTION auth.uid() RETURNS uuid LANGUAGE sql STABLE AS $$ SELECT nullif(current_setting('app.uid', true), '')::uuid $$;
CREATE TABLE profils (id uuid PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE, pseudo text, bateau jsonb, role text DEFAULT 'membre',
  cree_le timestamptz NOT NULL DEFAULT now());
CREATE FUNCTION mon_role() RETURNS text LANGUAGE sql STABLE SECURITY DEFINER AS $$ SELECT role FROM profils WHERE id = auth.uid() $$;
${extrait(lire('004_avis.sql'), 'CREATE FUNCTION est_moderateur', '-- Vrai si un texte')}
INSERT INTO auth.users VALUES ('${A}'), ('${B}'), ('${M}');
INSERT INTO profils (id, pseudo, role) VALUES ('${A}', 'marc', 'membre'), ('${B}', 'elodie', 'membre'), ('${M}', 'modo', 'moderateur');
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
await db.exec(`GRANT SELECT ON consentements, listes, lieux_sauvegardes, avis, photos, suggestions, signalements, itineraires,
  itineraire_retours, profils, entreprises, entreprise_membres TO authenticated; GRANT EXECUTE ON FUNCTION mes_donnees() TO authenticated;`);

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
let n = 0; const ok = () => n++;

// 1. Une annonce publiée : lieux rattachés, statut forcé, lisible par un visiteur dans la vue, avec le pseudo et le bateau.
await comme(A);
const bateau = (await q(`INSERT INTO flotte (membre_id, modele, type, longueur_m, nom, fiche) VALUES ($1, 'Lagoon 42', 'cata', 12.8, 'Alizé',
  '{"cabines": 4, "balise": true}') RETURNING id`, [A])).rows[0].id;
const a1 = await annonce(A, { bateau_id: bateau, langues: ['fr', 'en'] });
await visiteur();
let r = (await q('SELECT * FROM annonces_publiques WHERE id = $1', [a1])).rows[0];
assert.equal(r.auteur, 'marc'); assert.equal(r.depart_nom, 'Le Marin'); assert.equal(r.arrivee_lat, 13.0); ok();
assert.equal(r.bateau.nom, 'Alizé'); assert.equal(r.bateau.fiche.cabines, 4); assert.equal(r.statut, 'publiee'); ok();
assert.ok(!('depart_id' in r) && !('itineraire_id' in r)); ok();
// Le visiteur ne lit pas la table elle-même.
await refuse(() => q('SELECT * FROM annonces'), 'permission denied'); ok();

// 2. Règles de publication : chaque critère interdit est refusé et nommé ; les phrases voisines passent.
const refusees = [
  ['numero', 'Appelez-moi au +596 696 12 34 56'], ['numero', 'Écrivez à marc@example.com'], ['numero', 'Infos sur WhatsApp'],
  ['acompte', 'Un acompte de 200 € est demandé'], ['acompte', 'Deposit required to book'], ['acompte', 'Virement à l’avance svp'.replace('’', "'")],
  ['age', 'Équipiers de 25 à 40 ans'], ['age', 'Crew under 35 years'], ['age', 'moins de 30 ans'], ['age', 'Âge maximum 50'],
  ['genre', 'Cherche une équipière sympa'], ['genre', 'Women only'], ['genre', 'Nur Frauen'], ['genre', 'Busco una chica'],
  ['genre', 'Szukam kobiety do załogi'], ['genre', 'Female crew wanted']];
for (const [regle, texte] of refusees) await refuse(() => annonce(B, { texte }), 'annonce_refusee_' + regle);
ok();
const acceptees = ['Marc et sa femme vous accueillent à bord', '15 ans de navigation, 2 transatlantiques',
  'Plus de 20 ans d’expérience au large', 'Over 30 years of sailing', 'Vents de plus de 25 nœuds possibles', 'Départ le 8, retour le 15 janvier'];
for (const texte of acceptees) { const id = await annonce(B, { texte }); await comme(B); await q('DELETE FROM annonces WHERE id = $1', [id]); }
ok();
// Un poste de caisse porte aussi les règles (numéro caché dans un libellé).
await refuse(() => annonce(B, { caisse: { devise: 'EUR', postes: [{ l: 'Appeler 0696123456', m: 5 }] } }), 'annonce_refusee_numero'); ok();

// 3. Formes refusées : lieu inconnu, dates, caisse, escales, langues, bateau d'un autre.
await refuse(() => annonce(B, { arrivee_cle: 'nulle/part' }), 'lieu_inconnu'); ok();
await refuse(() => annonce(B, { date_debut: jour(-2), date_fin: jour(3) }), 'annonce_passee'); ok();
await refuse(() => annonce(B, { date_fin: jour(10) }), 'check constraint'); ok();
await refuse(() => annonce(B, { caisse: { devise: 'EUR', postes: [{ l: 'Tout', m: 900 }] } }), 'check constraint'); ok();
await refuse(() => annonce(B, { caisse: { devise: 'BTC', postes: [{ l: 'Tout', m: 9 }] } }), 'check constraint'); ok();
await refuse(() => annonce(B, { escales: [{ k: RB, n: 'x', telephone: '1' }] }), 'check constraint'); ok();
await refuse(() => annonce(B, { langues: ['francais'] }), 'check constraint'); ok();
await refuse(() => annonce(B, { arrivee_cle: LM, escales: [] }), 'check constraint'); ok();
await refuse(() => annonce(B, { bateau_id: bateau }), 'bateau_inconnu'); ok();
await refuse(() => annonce(B, { membre_id: A }), 'row-level security'); ok();

// 4. RLS : B ne voit ni ne modifie ni ne retire l'annonce de A.
await comme(B);
assert.equal((await q('SELECT count(*)::int AS n FROM annonces WHERE membre_id = $1', [A])).rows[0].n, 0); ok();
assert.equal((await q(`UPDATE annonces SET texte = 'Volée' WHERE id = $1`, [a1])).affectedRows, 0); ok();
assert.equal((await q('DELETE FROM annonces WHERE id = $1', [a1])).affectedRows, 0); ok();

// 5. A marque son annonce pourvue (encore visible), puis retirée (plus visible) ; un modérateur la suspend, A ne la rouvre pas.
await comme(A);
await q(`UPDATE annonces SET statut = 'pourvue' WHERE id = $1`, [a1]);
await visiteur();
assert.equal((await q('SELECT statut FROM annonces_publiques WHERE id = $1', [a1])).rows[0].statut, 'pourvue'); ok();
await comme(A);
await refuse(() => q(`UPDATE annonces SET statut = 'suspendue' WHERE id = $1`, [a1]), 'reserve_aux_moderateurs'); ok();
await comme(M);
await q(`UPDATE annonces SET statut = 'suspendue' WHERE id = $1`, [a1]);
await comme(A);
await refuse(() => q(`UPDATE annonces SET statut = 'publiee' WHERE id = $1`, [a1]), 'reserve_aux_moderateurs'); ok();
await visiteur();
assert.equal((await q('SELECT count(*)::int AS n FROM annonces_publiques WHERE id = $1', [a1])).rows[0].n, 0); ok();
// Colonnes réservées : ni le titulaire ni la date de création.
await comme(A);
await refuse(() => q('UPDATE annonces SET membre_id = $1 WHERE id = $2', [B, a1]), 'permission denied'); ok();

// 6. Quotas : cinq annonces par jour, puis refus.
for (let i = 0; i < 4; i++) await annonce(A, { texte: 'Annonce ' + i });
await refuse(() => annonce(A, { texte: 'Sixième' }), 'quota_annonces_jour'); ok();

// 7. Retirer le bateau : l'annonce reste, sans bateau. Export RGPD ; signalement d'une annonce ; compte supprimé.
await comme(A);
await q('DELETE FROM flotte WHERE id = $1', [bateau]);
await admin();
assert.equal((await q('SELECT bateau_id FROM annonces WHERE id = $1', [a1])).rows[0].bateau_id, null); ok();
await comme(A);
const d = (await q('SELECT mes_donnees() AS d')).rows[0].d;
assert.equal(d.annonces.length, 5); assert.ok(!('membre_id' in d.annonces[0])); assert.ok(Array.isArray(d.bateaux)); ok();
await admin();
await q(`INSERT INTO signalements (objet, objet_id, membre_id) VALUES ('annonce', $1, $2)`, [String(a1), B]); ok();
await q('DELETE FROM auth.users WHERE id = $1', [A]);
assert.equal((await q('SELECT count(*)::int AS n FROM annonces WHERE membre_id = $1', [A])).rows[0].n, 0); ok();
console.log(`029 : ${n} vérifications vertes`);
