-- 036 — Retours reçus hors du site (D143) : commentaires des groupes Facebook, réponses à nos mails, forums, YouTube.
-- La vue « Retours » de l'admin les range ici pour suivre deux choses : a-t-on répondu, et qu'a-t-on fait de l'information.
-- Table privée : le nom de l'auteur et son texte ne sortent pas de l'admin (jamais dans le dépôt, qui est public, ni sur le
-- site). Aucune règle RLS : seule la clé de service de l'admin lit et écrit. Rien n'est purgé (c'est l'historique) ; une
-- ligne se supprime à la main, à la demande de son auteur. Tester avec db/essais/036_pglite.mjs. Tout ou rien.
-- (029 à 035 : bourse aux équipiers, D120, sur la branche bourse.)
BEGIN;

CREATE TABLE retours_recus (
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  recu_le       date NOT NULL DEFAULT current_date,
  canal         text NOT NULL CHECK (canal IN ('facebook', 'mail', 'forum', 'youtube', 'site', 'autre')),
  origine       text NOT NULL DEFAULT '' CHECK (char_length(origine) <= 120),      -- groupe, page, forum, chaîne
  sujet         text NOT NULL DEFAULT '' CHECK (char_length(sujet) <= 200),        -- notre post ou notre message visé
  lien          text CHECK (lien ~ '^https://' AND char_length(lien) <= 500),
  auteur        text NOT NULL DEFAULT '' CHECK (char_length(auteur) <= 80),
  texte         text NOT NULL CHECK (char_length(texte) BETWEEN 1 AND 4000),       -- ce qui a été dit, tel quel
  nature        text NOT NULL CHECK (nature IN ('information', 'critique', 'question', 'encouragement', 'autre')),
  reponse       text NOT NULL DEFAULT 'a_repondre' CHECK (reponse IN ('a_repondre', 'repondu', 'sans_reponse')),
  reponse_texte text NOT NULL DEFAULT '' CHECK (char_length(reponse_texte) <= 4000),
  repondu_le    date,
  suite         text NOT NULL DEFAULT 'a_traiter' CHECK (suite IN ('a_traiter', 'en_cours', 'utilise', 'sans_suite')),
  suite_note    text NOT NULL DEFAULT '' CHECK (char_length(suite_note) <= 2000),  -- fiche corrigée, décision, raison de l'abandon
  cree_le       timestamptz NOT NULL DEFAULT now(),
  modifie_le    timestamptz NOT NULL DEFAULT now()
);

-- La date de réponse suit l'état : posée au jour où l'on passe à « répondu » si personne ne l'a donnée, effacée sinon.
CREATE FUNCTION retours_recus_avant() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  NEW.modifie_le := now();
  NEW.repondu_le := CASE WHEN NEW.reponse = 'repondu' THEN COALESCE(NEW.repondu_le, current_date) END;
  RETURN NEW;
END $$;
CREATE TRIGGER retours_recus_avant BEFORE INSERT OR UPDATE ON retours_recus FOR EACH ROW EXECUTE FUNCTION retours_recus_avant();

ALTER TABLE retours_recus ENABLE ROW LEVEL SECURITY;  -- sans règle : ni visiteur ni membre ne lit ni n'écrit
REVOKE ALL ON retours_recus FROM anon, authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON retours_recus TO service_role;  -- 010 : plus de droits d'office sur les nouvelles tables

COMMIT;
