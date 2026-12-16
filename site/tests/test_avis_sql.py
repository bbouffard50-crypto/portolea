"""Migration 004 (avis, photos, suggestions, signalements, D042) et seed des valeurs permises : contrôles hors base.

Pas de PostgreSQL sur la machine : on vérifie la structure du SQL (une transaction, RLS et droits sur chaque table, colonnes de
modération hors de portée des membres), la fraîcheur du seed par rapport à site/referentiel.py et le rapport de verifier_supabase.
"""
import re
import sys
import unittest
from pathlib import Path

ICI = Path(__file__).resolve().parent
RACINE = ICI.parent.parent
sys.path.insert(0, str(ICI.parent))
sys.path.insert(0, str(RACINE / "db"))
import generer_valeurs  # noqa: E402
import referentiel  # noqa: E402
import verifier_supabase  # noqa: E402

MIGRATION = (RACINE / "db/migrations/004_avis.sql").read_text(encoding="utf-8")
SEED = RACINE / "db/seeds/valeurs_permises.sql"
TABLES = ("valeurs_permises", "mots_signales", "avis", "avis_traductions", "photos", "suggestions", "signalements")


class Migration(unittest.TestCase):
    def test_une_transaction_et_blocs_fermes(self):
        self.assertTrue(MIGRATION.lstrip("-\n ").startswith("004") or MIGRATION.startswith("--"))
        self.assertEqual(MIGRATION.count("\nBEGIN;"), 1)
        self.assertTrue(MIGRATION.rstrip().endswith("COMMIT;"))
        self.assertEqual(MIGRATION.count("$$") % 2, 0, "un corps de fonction $$…$$ n'est pas fermé")
        self.assertEqual(MIGRATION.count("("), MIGRATION.count(")"))
        self.assertNotIn("D041", MIGRATION)

    def test_chaque_table_a_rls_et_droits(self):
        tables = re.findall(r"CREATE TABLE (\w+)", MIGRATION)
        self.assertEqual(tuple(tables), TABLES)
        for t in tables:
            self.assertIn(f"ALTER TABLE {t} ENABLE ROW LEVEL SECURITY;", MIGRATION, t)
            self.assertRegex(MIGRATION, rf"CREATE POLICY \w+ ON {t} ", t)
        # Tout ce que les membres n'écrivent pas est revu : les colonnes de modération ne sont jamais dans un GRANT INSERT.
        for grant in re.findall(r"GRANT INSERT \(([^)]*)\)", MIGRATION):
            for colonne in ("membre_id", "statut", "motif_refus", "modere_par", "modere_le", "credit", "place_ext_key"):
                self.assertNotIn(colonne, grant)
        self.assertIn("REVOKE ALL ON avis, avis_traductions, photos, suggestions, signalements, mots_signales FROM anon, authenticated;", MIGRATION)
        self.assertNotRegex(MIGRATION, r"GRANT (INSERT|UPDATE|DELETE)[^;]*ON avis_traductions",
                            "les traductions ne s'écrivent qu'avec la clé de service")

    def test_regles_de_la_proposition(self):
        """Ce que docs/AVIS.md §2 et §3 fixent : un avis par membre et par lieu, quotas, membre supprimé, bucket privé."""
        self.assertIn("UNIQUE (membre_id, ext_key)", MIGRATION)
        self.assertIn("quota_atteint('avis', 10)", MIGRATION)
        self.assertIn("quota_atteint('photos', 20)", MIGRATION)
        self.assertIn("quota_atteint('suggestions', 10)", MIGRATION)
        self.assertEqual(MIGRATION.count("REFERENCES profils(id) ON DELETE SET NULL"), 8)
        self.assertIn("VALUES ('photos', 'photos', false", MIGRATION)
        self.assertIn("security_invoker = true", MIGRATION)
        self.assertIn("CHECK (note BETWEEN 1 AND 5)", MIGRATION)
        for bloc in ("conditions", "criteres", "faits"):
            self.assertIn(f"verifier_valeurs('{bloc}', NEW.{bloc})", MIGRATION)


class PhotosSansCredit(unittest.TestCase):
    """009 (D061) : la colonne credit disparaît ; le déclencheur des photos est remplacé avant, sans elle."""

    def test_migration_009(self):
        m = (RACINE / "db/migrations/009_photos_sans_credit.sql").read_text(encoding="utf-8")
        self.assertEqual(m.count("\nBEGIN;"), 1)
        self.assertTrue(m.rstrip().endswith("COMMIT;"))
        self.assertEqual(m.count("$$") % 2, 0)
        self.assertLess(m.index("CREATE OR REPLACE FUNCTION photos_avant()"), m.index("DROP COLUMN IF EXISTS credit"))
        corps = m[m.index("$$"):m.rindex("$$")]
        self.assertNotIn("credit", corps)
        ancien = MIGRATION[MIGRATION.index("CREATE FUNCTION photos_avant()"):]
        ancien = ancien[ancien.index("$$"):ancien.index("END $$;")]
        for regle in ("quota_atteint('photos', 20)", "chemin_invalide", "colonne_reservee", "avis_inconnu", "NEW.statut := 'en_relecture'"):
            self.assertIn(regle, ancien)
            self.assertIn(regle, corps)  # les règles de 004 restent


def moderation_tables():
    """Tables que l'admin modifie par PATCH (`TABLES` de admin/moderation.py)."""
    code = (RACINE / "admin/moderation.py").read_text(encoding="utf-8")
    return re.findall(r'": "([a-z_]+)"', re.search(r"TABLES = \{[^}]*\}", code).group(0))


class DroitsService(unittest.TestCase):
    """010 : chaque table que les outils à clé de service appellent est accordée à service_role (sans quoi « permission denied »)."""

    def test_tables_appelees_accordees(self):
        migrations = "\n".join(p.read_text(encoding="utf-8") for p in sorted((RACINE / "db/migrations").glob("*.sql")))
        accordees = {t.strip() for liste in re.findall(r"GRANT [A-Z, ()a-z_]+ ON ([a-z_, ]+) TO service_role", migrations)
                     for t in liste.split(",")}
        for outil in ("admin/moderation.py", "etl/traduire_avis.py", "etl/avis_membres.py"):
            code = (RACINE / outil).read_text(encoding="utf-8")
            for table in set(re.findall(r"/rest/v1/([a-z_]+)", code)) | (set(moderation_tables()) if "TABLES[" in code else set()):
                self.assertIn(table, accordees, f"{outil} → {table}")
            for table in re.findall(r"select=[^&\"]*?([a-z_]+)!", code):  # tables jointes (embed)
                self.assertIn(table, accordees, f"{outil} → {table}")


class LecturePublique(unittest.TestCase):
    """011 : mon_role(), appelée par les règles de lecture d'avis et de photos, lit profils pour anon sans lui en donner l'accès."""

    def test_mon_role_definer(self):
        m = (RACINE / "db/migrations/011_lecture_publique_avis.sql").read_text(encoding="utf-8")
        self.assertEqual(m.count("\nBEGIN;"), 1)
        self.assertTrue(m.rstrip().endswith("COMMIT;"))
        self.assertRegex(m, r"CREATE OR REPLACE FUNCTION mon_role\(\) RETURNS text LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public")
        self.assertIn("WHERE id = auth.uid()", m)  # le rôle de la personne connectée, jamais celui d'un autre
        self.assertNotRegex(m, r"GRANT [^;]* ON profils")


class Seed(unittest.TestCase):
    def test_seed_a_jour(self):
        self.assertTrue(SEED.exists(), "python3 db/generer_valeurs.py")
        self.assertEqual(SEED.read_text(encoding="utf-8"), generer_valeurs.sql(), "python3 db/generer_valeurs.py")

    def test_couvre_le_referentiel(self):
        lignes = generer_valeurs.lignes()
        criteres = {c for b, c, _ in lignes if b == "criteres"}
        self.assertEqual(criteres, set(referentiel.SAISIS) | {"debarquement"} | set(referentiel.SAISIS_PORT))  # les deux grilles (D052)
        for c in criteres:
            self.assertEqual({v for b, cc, v in lignes if b == "criteres" and cc == c}, {v for v, _, _ in generer_valeurs.PAR_CLE[c][4]})
        self.assertEqual({v for b, _, v in lignes if b == "services"}, set(referentiel.SERVICES) | set(referentiel.SERVICES_PORT))
        self.assertEqual(len(lignes), len(set(lignes)), "une valeur permise n'apparaît qu'une fois")
        self.assertEqual({v for b, c, v in lignes if (b, c) == ("conditions", "vent_de")}, set(referentiel.SECTEURS))
        self.assertIn(("faits", "profondeur_m", "*"), lignes)
        self.assertEqual(len(lignes), len(set(lignes)), "doublon dans la clé primaire")
        self.assertTrue(all(re.fullmatch(r"[A-Za-z0-9_*]+", v) for _, _, v in lignes), "une valeur casserait la chaîne SQL")


class Rapport(unittest.TestCase):
    def test_verifier_supabase_004(self):
        config = {"url": "https://x.supabase.co", "cle": "k", "fournisseurs": ["google"]}
        reglages = {"external": {"google": True}}
        lignes, ok = verifier_supabase.analyser(config, reglages, 200)  # 004 non contrôlée : rapport de 002 inchangé
        self.assertTrue(ok)
        lignes, ok = verifier_supabase.analyser(config, reglages, 200, 404, None)
        self.assertFalse(ok)
        self.assertTrue(any("004_avis.sql" in l for l in lignes))
        lignes, ok = verifier_supabase.analyser(config, reglages, 200, 200, [])
        self.assertFalse(ok)
        self.assertTrue(any("valeurs_permises.sql" in l for l in lignes))
        seed = [{"bloc": b, "champ": c, "valeur": v} for b, c, v in verifier_supabase.valeurs_du_seed()]
        lignes, ok = verifier_supabase.analyser(config, reglages, 200, 200, seed)
        self.assertTrue(ok)
        self.assertIn(f"✓ Valeurs des critères chargées ({len(seed)})", lignes)


if __name__ == "__main__":
    unittest.main()
