"""E-mails envoyés par la base (D083) : migrations 005 (alertes admin) et 016 (membres), contrôles hors base.

Pas de PostgreSQL sur la machine : on vérifie la forme du SQL (une transaction, fonctions SECURITY DEFINER fermées au public,
aucune clé dans le dépôt, tâches planifiées) et la case de désinscription de l'espace membre. Les scénarios (anti-rafale,
opt-in, relance unique par voyage) ont été joués sur un PostgreSQL jetable avant l'exécution sur Supabase.
"""
import re
import sys
import unittest
from pathlib import Path

ICI = Path(__file__).resolve().parent
RACINE = ICI.parent.parent
sys.path.insert(0, str(ICI.parent))
import page_compte  # noqa: E402

M005 = (RACINE / "db/migrations/005_alertes.sql").read_text(encoding="utf-8")
M016 = (RACINE / "db/migrations/016_courriels_membres.sql").read_text(encoding="utf-8")


class Migrations(unittest.TestCase):
    def test_une_transaction_et_blocs_fermes(self):
        for m in (M005, M016):
            self.assertEqual(m.count("\nBEGIN;"), 1)
            self.assertTrue(m.rstrip().endswith("COMMIT;"))
            self.assertEqual(m.count("$$") % 2, 0)
            self.assertEqual(m.count("("), m.count(")"))

    def test_fonctions_fermees_au_public(self):
        for m in (M005, M016):
            for nom, args in re.findall(r"CREATE FUNCTION (\w+)\(([^)]*)\)", m):
                if nom in ("alerter_moderation", "prevenir_auteur_avis"):   # fonctions de déclencheur
                    continue
                self.assertRegex(m, rf"REVOKE ALL ON FUNCTION {nom}\(", nom)
            self.assertEqual(m.count("CREATE FUNCTION"), m.count("SECURITY DEFINER"))

    def test_aucune_cle_dans_le_depot(self):
        self.assertIn("'REMPLACER-PAR-LA-CLE-RESEND'", M005)
        self.assertNotRegex(M005 + M016, r"re_[A-Za-z0-9]{8,}")
        self.assertIn("LIKE 'REMPLACER%'", M005)    # sans clé, rien ne part
        self.assertIn("LIKE 'REMPLACER%'", M016)    # et aucun voyage n'est marqué relancé

    def test_tables_fermees(self):
        for t in ("reglages", "alertes_etat"):
            self.assertIn(f"ALTER TABLE {t} ENABLE ROW LEVEL SECURITY;", M005)
            self.assertIn(f"REVOKE ALL ON {t} FROM anon, authenticated;", M005)
        self.assertIn("ALTER TABLE itineraires_relances ENABLE ROW LEVEL SECURITY;", M016)

    def test_taches_et_declencheurs(self):
        self.assertIn("cron.schedule('portolea-recapitulatif-moderation', '0 12 * * *'", M005)
        self.assertIn("cron.schedule('portolea-relance-voyages', '0 13 * * *'", M016)
        self.assertIn("p.alertes_email", M016)
        self.assertIn("p.courriels_voyage", M016)
        self.assertIn("i.entreprise_id IS NULL", M016)
        self.assertIn("NEW.statut IN ('publie', 'refuse')", M016)
        self.assertNotIn("moderation-alerte", M005)


class EspaceMembre(unittest.TestCase):
    def test_cases_de_courriels(self):
        html = page_compte.espace()
        self.assertIn('<input type="checkbox" name="voyages">', html)
        self.assertIn("quand mon avis est publié ou refusé", html)
        js = (RACINE / "site/assets/compte.js").read_text(encoding="utf-8")
        self.assertIn("courriels_voyage: f.voyages.checked", js)
        self.assertIn("f.voyages.checked = profil.courriels_voyage !== false", js)


if __name__ == "__main__":
    unittest.main()
