"""python3 -m unittest tests.test_bourse_partage  (depuis site/)

Bourse aux équipiers, lot 5 (D120) : partage dans les groupes du bassin fait par le membre (Portolea ne publie rien sur
Facebook), canal Telegram de Portolea (migration 032, profils vérifiés seulement). Base : db/essais/032_pglite.mjs.
"""
import json
import re
import sys
import unittest
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent))
import page_equipiers  # noqa: E402

RACINE = ICI.parent.parent
M032 = (RACINE / "db/migrations/032_canal_telegram.sql").read_text(encoding="utf-8")
JS = (ICI.parent / "assets/equipiers.js").read_text(encoding="utf-8")


class Telegram(unittest.TestCase):
    def test_migration(self):
        self.assertTrue(M032.startswith("-- 032") and M032.rstrip().endswith("COMMIT;"))
        self.assertTrue((RACINE / "db/essais/032_pglite.mjs").exists())
        corps = M032[M032.index("FUNCTION annonce_telegram"):M032.index("CREATE TRIGGER")]
        self.assertNotIn("NEW.texte", corps)
        self.assertNotIn("pseudo", corps)
        self.assertIn("NOT membre_verifie(NEW.membre_id)", corps)
        self.assertIn("reglage('telegram_jeton')", corps)
        self.assertNotRegex(M032, r"INSERT INTO reglages")  # le jeton n'est jamais dans le dépôt


class Groupes(unittest.TestCase):
    def test_canaux(self):
        canaux = json.loads(page_equipiers.canaux())
        self.assertGreater(len(canaux), 20)
        for c in canaux:
            self.assertTrue(c["u"].startswith("https://"), c)
            self.assertIn(c["b"], ("Antilles", "Atlantique", "Méditerranée", "Pacifique", "Océan Indien", "International"))
        self.assertTrue(any(c["b"] == "Antilles" for c in canaux))

    def test_lecture_seule(self):
        """Le membre copie et colle lui-même : aucun appel à Facebook ni à Telegram depuis le navigateur."""
        self.assertNotRegex(JS, r"fetch\([^)]*(facebook|telegram)")
        self.assertIn("window.open(c.u, '_blank', 'noopener')", JS)
        config = {"url": "u", "cle": "c"}
        for html in (page_equipiers.publier(config), page_equipiers.annonce(config)):
            self.assertIn("data-partage-groupes", html)
            self.assertIn("Portolea ne publie rien sur Facebook", html)


if __name__ == "__main__":
    unittest.main()
