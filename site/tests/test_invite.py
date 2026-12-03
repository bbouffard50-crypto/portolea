"""python3 -m unittest discover -s site/tests -p "test_invite.py"

Invitation à créer un compte (D088) : la fenêtre de la fiche mène à l'inscription et se traduit entièrement dans chaque langue
(un bloc neuf non traduit, multiplié par toutes les fiches, les ferait retomber en français).
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import i18n  # noqa: E402
import page_lieu  # noqa: E402


class Invite(unittest.TestCase):
    def test_fenetre(self):
        h = page_lieu.bloc_invite()
        self.assertTrue(h.startswith('<dialog class="l-invite"'))
        self.assertIn('href="/fr/compte/inscription/" data-invite-inscription', h)
        self.assertEqual(h.count("data-invite-fermer"), 2)

    def test_traduite_dans_chaque_langue(self):
        for lg in ("en", "de", "es", "pl"):
            t = i18n.Traducteur(lg)
            t.page = "invite"
            self.assertIsNotNone(t.html(f"<main>{page_lieu.bloc_invite()}</main>"), lg)
            self.assertEqual(t.manquants, {}, lg)


if __name__ == "__main__":
    unittest.main()
