// Essai de db/migrations/028_mes_bateaux.sql sur PGlite (mémoire « migrations-pglite-harness ») :
// copier dans un dossier où @electric-sql/pglite@0.3 est installé, puis RACINE=<projet>/ node 028_pglite.mjs
// 007 (flotte des entreprises) est joué tel quel sur des entreprises factices, puis 028. Les écritures des membres passent par le
// rôle authenticated, donc par les règles RLS et les droits par colonne, comme sur Supabase.
import { PGlite } from '@electric-sql/pglite';
import { readFileSync } from 'node:fs';
import assert from 'node:assert';
const RACINE = process.env.RACINE || new URL('../../', import.meta.url).pathname;
const db = new PGlite();
const q = (s, p) => db.query(s, p);
const refuse = async (f, code) => { let e = null; try { await f(); } catch (x) { e = x; } assert.ok(e, 'aurait dû être refusé : ' + code); assert.match(String(e.message), new RegExp(code)); };
const lire = f => readFileSync(RACINE + 'db/migrations/' + f, 'utf8');
const extrait = (texte, debut, fin) => { const i = texte.indexOf(debut); assert.ok(i >= 0, debut); return texte.slice(i, texte.indexOf(fin, i)); };
const A = '00000000-0000-5000-8000-00000000000a', B = '00000000-0000-5000-8000-00000000000b', O = '00000000-0000-5000-8000-00000000000c';
const E = '00000000-0000-5000-8000-0000000000e1';
await db.exec(`
CREATE ROLE anon; CREATE ROLE authenticated; CREATE ROLE service_role;
CREATE SCHEMA auth; GRANT USAGE ON SCHEMA auth TO authenticated;
CREATE TABLE auth.users (id uuid PRIMARY KEY);
CREATE FUNCTION auth.uid() RETURNS uuid LANGUAGE sql STABLE AS $$ SELECT nullif(current_setting('app.uid', true), '')::uuid $$;
CREATE TABLE profils (id uuid PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE, pseudo text, bateau jsonb);
INSERT INTO auth.users VALUES ('${A}'), ('${B}'), ('${O}');
INSERT INTO profils (id, pseudo, bateau) VALUES ('${A}', 'a', '{"nom": "Ancien", "type": "voilier"}'), ('${B}', 'b', NULL), ('${O}', 'o', NULL);
CREATE TABLE entreprises (id uuid PRIMARY KEY, nom text, site_web text);
CREATE TABLE entreprise_membres (entreprise_id uuid, membre_id uuid, role text, ajoute_le timestamptz DEFAULT now());
INSERT INTO entreprises VALUES ('${E}', 'Loueur', NULL);
INSERT INTO entreprise_membres VALUES ('${E}', '${O}', 'proprietaire');
${extrait(lire('006_entreprises.sql'), 'CREATE FUNCTION mon_entreprise', 'ALTER TABLE entreprises ENABLE')}
CREATE FUNCTION toucher_modifie_le() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN NEW.modifie_le := now(); RETURN NEW; END $$;
CREATE TABLE lieux (id uuid PRIMARY KEY, ext_key text UNIQUE, nom text);
INSERT INTO lieux VALUES ('00000000-0000-5000-8000-0000000000f1', 'martinique/le-marin', 'Le Marin');
${extrait(lire('025_lieux.sql'), 'CREATE FUNCTION rattacher_lieu', 'REVOKE EXECUTE ON FUNCTION rattacher_lieu')}
CREATE TABLE consentements (membre_id uuid); CREATE TABLE listes (id bigint, nom text, membre_id uuid);
CREATE TABLE lieux_sauvegardes (liste_id bigint); CREATE TABLE avis (membre_id uuid); CREATE TABLE photos (membre_id uuid);
CREATE TABLE suggestions (membre_id uuid); CREATE TABLE signalements (membre_id uuid);
CREATE TABLE itineraires (titre text, langue text, message text, parametres jsonb, cree_le timestamptz, entreprise_id uuid, auteur_id uuid);
CREATE TABLE itineraire_retours (membre_id uuid);
GRANT USAGE ON SCHEMA public TO authenticated;
`);
await db.exec(lire('007_flotte.sql'));
await db.exec(lire('028_mes_bateaux.sql'));
await db.exec(`GRANT SELECT ON consentements, listes, lieux_sauvegardes, avis, photos, suggestions, signalements, itineraires,
  itineraire_retours, profils, entreprises, entreprise_membres TO authenticated; GRANT EXECUTE ON FUNCTION mes_donnees() TO authenticated;`);

const comme = async uid => { await db.exec(`RESET ROLE; SELECT set_config('app.uid', '${uid}', false); SET ROLE authenticated`); };
const admin = () => db.exec('RESET ROLE');
const bateau = async (uid, champs) => {
  await comme(uid);
  const c = Object.assign({ membre_id: uid, modele: 'Lagoon 42', type: 'cata' }, champs), cles = Object.keys(c);
  const r = await q(`INSERT INTO flotte (${cles.join(', ')}) VALUES (${cles.map((_, i) => '$' + (i + 1)).join(', ')}) RETURNING id`,
    cles.map(k => typeof c[k] === 'object' && c[k] !== null ? JSON.stringify(c[k]) : c[k]));
  return r.rows[0].id;
};
const profilBateau = async uid => { await admin(); return (await q('SELECT bateau FROM profils WHERE id = $1', [uid])).rows[0].bateau; };
let n = 0; const ok = () => n++;

// 1. Premier bateau d'un membre : validé d'office, bateau par défaut, recopié dans profils.bateau (type du profil).
const a1 = await bateau(A, { nom: 'Alizé', modele: 'Oceanis 40', type: 'mono', longueur_m: 12.1, tirant_m: 1.9, statut: 'propose' });
await admin();
let r = (await q('SELECT statut, par_defaut FROM flotte WHERE id = $1', [a1])).rows[0];
assert.deepEqual([r.statut, r.par_defaut], ['valide', true]); ok();
assert.deepEqual(await profilBateau(A), { nom: 'Alizé', type: 'voilier', longueur_m: 12.1, tirant_eau_m: 1.9 }); ok();

// 2. Un second bateau marqué par défaut remplace le premier, partout.
const a2 = await bateau(A, { modele: 'Lagoon 42', type: 'cata', longueur_m: 12.8, par_defaut: true,
  fiche: { cabines: 4, couchettes: 10, radeau_places: 8, balise: true, categorie_ce: 'A', largeur_m: 7.7 } });
await admin();
assert.deepEqual((await q('SELECT id FROM flotte WHERE membre_id = $1 AND par_defaut', [A])).rows.map(x => x.id), [a2]); ok();
assert.deepEqual(await profilBateau(A), { type: 'catamaran', longueur_m: 12.8 }); ok();
// Revenir au premier par un UPDATE de par_defaut.
await comme(A);
await q('UPDATE flotte SET par_defaut = true WHERE id = $1', [a1]);
assert.equal((await profilBateau(A)).nom, 'Alizé'); ok();

// 3. RLS : B ne voit, ne modifie ni ne retire les bateaux de A, et n'en crée pas à son nom.
await comme(B);
assert.equal((await q('SELECT count(*)::int AS n FROM flotte')).rows[0].n, 0); ok();
assert.equal((await q(`UPDATE flotte SET nom = 'Volé' WHERE id = $1`, [a1])).affectedRows, 0); ok();
assert.equal((await q('DELETE FROM flotte WHERE id = $1', [a1])).affectedRows, 0); ok();
await refuse(() => bateau(B, { membre_id: A }), 'row-level security'); ok();
// Ni ligne à double titulaire, ni bateau glissé dans la flotte d'une entreprise.
await refuse(() => bateau(B, { entreprise_id: E }), 'row-level security|flotte_un_titulaire'); ok();
// Colonnes réservées : un membre ne change pas le titulaire ni le statut d'un bateau.
await comme(A);
await refuse(() => q('UPDATE flotte SET membre_id = $1 WHERE id = $2', [B, a1]), 'permission denied'); ok();

// 4. Fiche publique : clés connues seulement, nombres entiers bornés, cases oui/non.
await refuse(() => bateau(B, { fiche: { immatriculation: 'FR123' } }), 'flotte_fiche_membre'); ok();
await refuse(() => bateau(B, { fiche: { couchettes: 3.5 } }), 'flotte_fiche_membre'); ok();
await refuse(() => bateau(B, { fiche: { balise: 'oui' } }), 'flotte_fiche_membre'); ok();
await refuse(() => bateau(B, { fiche: { categorie_ce: 'E' } }), 'flotte_fiche_membre'); ok();
await refuse(() => bateau(B, { pavillon: 'fr' }), 'flotte_pavillon_check|check constraint'); ok();
await refuse(() => bateau(B, { usage: 'vente' }), 'check constraint'); ok();

// 5. Port d'attache : une fiche Portolea ou rien.
await refuse(() => bateau(B, { ext_key: 'nulle/part' }), 'lieu_inconnu'); ok();
const b1 = await bateau(B, { ext_key: 'martinique/le-marin', pavillon: 'FR', usage: 'prive', nom: 'Bleu' });
await admin();
assert.equal((await q('SELECT lieu_id FROM flotte WHERE id = $1', [b1])).rows[0].lieu_id, '00000000-0000-5000-8000-0000000000f1'); ok();

// 6. Cinq bateaux au plus par membre.
for (let i = 0; i < 4; i++) await bateau(B, { modele: 'Bateau ' + i, type: 'mono' });
await refuse(() => bateau(B, { modele: 'Sixième', type: 'mono' }), 'quota_bateaux'); ok();

// 7. Retirer le bateau par défaut : le plus récent le remplace ; retirer le dernier vide profils.bateau.
await comme(A);
await q('DELETE FROM flotte WHERE id = $1', [a1]);
await admin();
assert.equal((await q('SELECT id FROM flotte WHERE membre_id = $1 AND par_defaut', [A])).rows[0].id, a2); ok();
assert.equal((await profilBateau(A)).type, 'catamaran'); ok();
await comme(A);
await q('DELETE FROM flotte WHERE id = $1', [a2]);
assert.equal(await profilBateau(A), null); ok();

// 8. Ma flotte (D055) inchangée : le propriétaire ajoute un bateau « proposé » à son entreprise, sans défaut ni copie de profil.
await comme(O);
const o1 = (await q(`INSERT INTO flotte (entreprise_id, modele, type, statut) VALUES ($1, 'Bali 4.2', 'cata', 'propose') RETURNING id`, [E])).rows[0].id;
await admin();
r = (await q('SELECT statut, par_defaut, membre_id FROM flotte WHERE id = $1', [o1])).rows[0];
assert.deepEqual([r.statut, r.par_defaut, r.membre_id], ['propose', false, null]); ok();
assert.equal(await profilBateau(O), null); ok();
await comme(B);
assert.equal((await q('SELECT count(*)::int AS n FROM flotte WHERE entreprise_id IS NOT NULL')).rows[0].n, 0); ok();
await comme(O);
await refuse(() => q(`INSERT INTO flotte (entreprise_id, modele, type, par_defaut) VALUES ($1, 'X', 'cata', true)`, [E]), 'flotte_defaut_membre'); ok();

// 9. Export RGPD : les bateaux du membre, sans identifiants internes ; supprimer le compte efface ses bateaux.
await comme(B);
const d = (await q('SELECT mes_donnees() AS d')).rows[0].d;
assert.equal(d.bateaux.length, 5); assert.ok(!('membre_id' in d.bateaux[0])); ok();
await admin();
await q('DELETE FROM auth.users WHERE id = $1', [B]);
assert.equal((await q('SELECT count(*)::int AS n FROM flotte WHERE membre_id = $1', [B])).rows[0].n, 0); ok();
console.log(`028 : ${n} vérifications vertes`);
