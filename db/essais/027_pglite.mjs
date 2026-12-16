// Essai de db/migrations/027_suppression_compte_contributions.sql sur PGlite (mémoire « migrations-pglite-harness ») :
// copier dans un dossier où @electric-sql/pglite@0.3 est installé, puis RACINE=<projet>/ node 027_pglite.mjs
// Les déclencheurs sont ceux de la base (avis 026, photos 009, suggestions 015, signalements 024), les clés vers profils
// celles de 004 (ON DELETE SET NULL). Avant 027 : un membre avec un avis ne peut pas supprimer son compte (recette B3) ;
// après : il le peut, ses contributions restent « membre supprimé », et un membre ne peut toujours pas se désigner auteur.
import { PGlite } from '@electric-sql/pglite';
import { readFileSync } from 'node:fs';
import assert from 'node:assert';
const RACINE = process.env.RACINE || new URL('../../', import.meta.url).pathname;
const db = new PGlite();
const q = (s, p) => db.query(s, p);
const refuse = async (f, code) => { let e = null; try { await f(); } catch (x) { e = x; } assert.ok(e, 'aurait dû être refusé : ' + code); assert.match(String(e.message), new RegExp(code)); };
const lire = f => readFileSync(RACINE + 'db/migrations/' + f, 'utf8');
const extrait = (texte, debut, fin) => { const i = texte.indexOf(debut); assert.ok(i >= 0, debut); return texte.slice(i, texte.indexOf(fin, i)); };
const M004 = lire('004_avis.sql');
const fonction = (f, nom) => extrait(lire(f), nom, '$$;') + '$$;';
const A = '00000000-0000-5000-8000-00000000000a', B = '00000000-0000-5000-8000-00000000000b', M = '00000000-0000-5000-8000-00000000000d';
await db.exec(`
CREATE SCHEMA auth;
CREATE TABLE auth.users (id uuid PRIMARY KEY);
CREATE FUNCTION auth.uid() RETURNS uuid LANGUAGE sql STABLE AS $$ SELECT nullif(current_setting('app.uid', true), '')::uuid $$;
CREATE TABLE profils (id uuid PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE, pseudo text, langue char(2) DEFAULT 'fr',
  bateau jsonb, role text DEFAULT 'membre');
INSERT INTO auth.users VALUES ('${A}'), ('${B}'), ('${M}');
INSERT INTO profils (id, pseudo, role) VALUES ('${A}', 'a', 'membre'), ('${B}', 'b', 'membre'), ('${M}', 'm', 'moderateur');
CREATE FUNCTION est_moderateur() RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER AS
  $$ SELECT EXISTS (SELECT 1 FROM profils WHERE id = auth.uid() AND role IN ('moderateur', 'editeur', 'admin')) $$;
CREATE TABLE valeurs_permises (bloc text, champ text, valeur text, PRIMARY KEY (bloc, champ, valeur));
CREATE TABLE mots_signales (mot text PRIMARY KEY);
CREATE TYPE contribution_statut AS ENUM ('en_relecture', 'publie', 'refuse', 'retire');
CREATE TYPE suggestion_genre AS ENUM ('ajout', 'modification', 'erreur');
CREATE TABLE avis (id bigserial PRIMARY KEY, membre_id uuid REFERENCES profils(id) ON DELETE SET NULL, ext_key text NOT NULL,
  note smallint NOT NULL, texte text, video text, langue char(2), visite date NOT NULL, conditions jsonb NOT NULL DEFAULT '{}',
  criteres jsonb NOT NULL DEFAULT '{}', faits jsonb NOT NULL DEFAULT '{}', services text[] NOT NULL DEFAULT '{}', bateau jsonb,
  statut contribution_statut NOT NULL DEFAULT 'en_relecture', motif_refus text,
  modere_par uuid REFERENCES profils(id) ON DELETE SET NULL, modere_le timestamptz, cree_le timestamptz NOT NULL DEFAULT now(),
  modifie_le timestamptz);
${extrait(M004, 'CREATE TABLE photos', 'CREATE INDEX photos_lieu_idx')}
ALTER TABLE photos DROP COLUMN credit;
${extrait(M004, 'CREATE TABLE suggestions', 'CREATE INDEX suggestions_statut_idx')}
${extrait(M004, 'CREATE TABLE signalements', 'CREATE INDEX signalements_statut_idx')}
${extrait(M004, 'CREATE FUNCTION filtre_automatique', 'REVOKE ALL ON FUNCTION filtre_automatique')}
${extrait(M004, 'CREATE FUNCTION verifier_valeurs', 'CREATE FUNCTION verifier_services')}
${extrait(M004, 'CREATE FUNCTION verifier_services', '-- Un membre a-t-il')}
${extrait(M004, 'CREATE FUNCTION quota_atteint', '-- Avis : le membre')}
${fonction('026_avis_video.sql', 'CREATE OR REPLACE FUNCTION avis_avant')}
${fonction('009_photos_sans_credit.sql', 'CREATE OR REPLACE FUNCTION photos_avant')}
${fonction('015_proposer_autres_noms.sql', 'CREATE OR REPLACE FUNCTION suggestions_avant')}
${fonction('024_signalements_quota_index.sql', 'CREATE OR REPLACE FUNCTION signalements_avant')}
CREATE TRIGGER avis_avant BEFORE INSERT OR UPDATE ON avis FOR EACH ROW EXECUTE FUNCTION avis_avant();
CREATE TRIGGER photos_avant BEFORE INSERT OR UPDATE ON photos FOR EACH ROW EXECUTE FUNCTION photos_avant();
CREATE TRIGGER suggestions_avant BEFORE INSERT OR UPDATE ON suggestions FOR EACH ROW EXECUTE FUNCTION suggestions_avant();
CREATE TRIGGER signalements_avant BEFORE INSERT OR UPDATE ON signalements FOR EACH ROW EXECUTE FUNCTION signalements_avant();
${extrait(lire('002_comptes.sql'), 'CREATE FUNCTION supprimer_mon_compte', 'REVOKE ALL ON FUNCTION supprimer_mon_compte')}
`);
const membre = uid => db.exec(`SELECT set_config('app.uid', '${uid}', false)`);
const contribuer = async uid => {
  await membre(uid);
  const a = (await q(`INSERT INTO avis (ext_key, note, visite, texte) VALUES ('lieu/1', 4, '2026-11-01', 'Bien') RETURNING id`)).rows[0].id;
  await q(`INSERT INTO photos (ext_key, avis_id, chemin, largeur, hauteur) VALUES ('lieu/1', $1, $2, 800, 600)`, [a, uid + '/p.webp']);
  await q(`INSERT INTO suggestions (genre, ext_key, texte) VALUES ('erreur', 'lieu/1', 'Profondeur fausse')`);
  await q(`INSERT INTO signalements (objet, objet_id, motif) VALUES ('avis', '1', 'faux')`);
  return a;
};
const compte = async uid => (await q(`SELECT
  (SELECT count(*) FROM avis WHERE membre_id = $1) + (SELECT count(*) FROM photos WHERE membre_id = $1)
  + (SELECT count(*) FROM suggestions WHERE membre_id = $1) + (SELECT count(*) FROM signalements WHERE membre_id = $1) AS n`, [uid])).rows[0].n;

// Avant 027 : le compte de A (avis, photo, suggestion, signalement) ne se supprime pas (recette B3).
const avisA = await contribuer(A);
await contribuer(B);
await membre(A);
await refuse(() => q('SELECT supprimer_mon_compte()'), 'inscription_non_finalisee');
// Le modérateur publie l'avis de B : son compte porte un modere_par ; il ne pourra pas partir non plus.
await membre(M);
const avisB = (await q(`SELECT id FROM avis WHERE membre_id = $1`, [B])).rows[0].id;
await q(`UPDATE avis SET statut = 'publie' WHERE id = $1`, [avisB]);
assert.equal((await q(`SELECT modere_par FROM avis WHERE id = $1`, [avisB])).rows[0].modere_par, M);
await refuse(() => q('SELECT supprimer_mon_compte()'), 'inscription_non_finalisee|reserve_aux_moderateurs');

await db.exec(lire('027_suppression_compte_contributions.sql'));

// Après 027 : A supprime son compte ; ses contributions restent, sans auteur, statut inchangé.
await membre(A);
await q('SELECT supprimer_mon_compte()');
assert.equal((await q(`SELECT count(*) AS n FROM profils WHERE id = $1`, [A])).rows[0].n, 0);
const restant = (await q(`SELECT membre_id, statut, texte FROM avis WHERE id = $1`, [avisA])).rows[0];
assert.deepEqual([restant.membre_id, restant.statut, restant.texte], [null, 'en_relecture', 'Bien']);
assert.equal((await q(`SELECT count(*) AS n FROM photos WHERE membre_id IS NULL`)).rows[0].n, 1);
assert.equal((await q(`SELECT count(*) AS n FROM signalements WHERE membre_id IS NULL`)).rows[0].n, 1);
// Le modérateur aussi : l'avis de B reste publié, sans modere_par.
await membre(M);
await q('SELECT supprimer_mon_compte()');
const pub = (await q(`SELECT membre_id, statut, modere_par FROM avis WHERE id = $1`, [avisB])).rows[0];
assert.deepEqual([pub.membre_id, pub.statut, pub.modere_par], [B, 'publie', null]);

// Les contrôles des membres tiennent toujours : B ne se retire pas de son avis, ne touche pas au statut ; modifier son
// texte repasse par le déclencheur (relecture) ; un visiteur ne modifie pas un signalement.
await membre(B);
await refuse(() => q(`UPDATE avis SET membre_id = NULL WHERE id = $1`, [avisB]), 'colonne_reservee');
await refuse(() => q(`UPDATE avis SET statut = 'refuse' WHERE id = $1`, [avisB]), 'colonne_reservee');
await refuse(() => q(`UPDATE photos SET membre_id = NULL WHERE membre_id = $1`, [B]), 'colonne_reservee');
await refuse(() => q(`UPDATE suggestions SET membre_id = NULL WHERE membre_id = $1`, [B]), 'colonne_reservee');
await refuse(() => q(`UPDATE signalements SET membre_id = NULL WHERE membre_id = $1`, [B]), 'reserve_aux_moderateurs');
await q(`UPDATE avis SET texte = 'Très bien' WHERE id = $1`, [avisB]);
const modifie = (await q(`SELECT statut, modifie_le FROM avis WHERE id = $1`, [avisB])).rows[0];
assert.equal(modifie.statut, 'en_relecture'); assert.ok(modifie.modifie_le);
// Un membre supprimé (profil absent) ne revient pas écrire : son jeton ne passe plus les déclencheurs d'insertion.
await membre(A);
await refuse(() => q(`INSERT INTO avis (ext_key, note, visite) VALUES ('lieu/1', 3, '2026-11-01')`), 'inscription_non_finalisee');
assert.equal(await compte(B) > 0, true);
console.log('027 : 13 vérifications vertes');
