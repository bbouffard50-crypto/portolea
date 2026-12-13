"""python3 -m unittest tests.test_partage_apercu  (depuis site/)

Lien d'itinéraire partagé (D089) : aperçu sans compte, verrou dans la base (migration 019), invitation en tête et fenêtre
d'inscription qui ramène au lien, e-mail unique à l'expéditeur. Pas de PostgreSQL sur la machine : les scénarios (auteur non
compté, aperçu réduit, membre invité complet, un seul e-mail, lien révoqué) ont été joués sur PGlite avant l'exécution sur Supabase.
"""
import re
import sys
import unittest
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent))
import page_partage  # noqa: E402

RACINE, ASSETS = ICI.parent.parent, ICI.parent / "assets"
M019 = (RACINE / "db/migrations/019_partage_apercu.sql").read_text(encoding="utf-8")
JS = (ASSETS / "partage.js").read_text(encoding="utf-8")


class Migration(unittest.TestCase):
    def test_une_transaction(self):
        self.assertEqual(M019.count("\nBEGIN;"), 1)
        self.assertTrue(M019.rstrip().endswith("COMMIT;"))
        self.assertEqual(M019.count("("), M019.count(")"))
        self.assertNotIn("GRANT", M019)  # CREATE OR REPLACE garde les droits de 006

    def test_apercu_decide_par_la_base(self):
        self.assertIn("'apercu', lecteur IS NULL", M019)
        self.assertIn("THEN j - 'trace'", M019)                           # jour 1 entier, sans tracé
        self.assertIn("v - 'la' - 'lo'", M019)                            # ni carte ni GPX sans compte
        reduit = re.search(r"ELSE jsonb_build_object\((.*?)\) END ORDER BY n", M019, re.S).group(1)
        self.assertEqual(set(re.findall(r"'([a-zA-Z]+)', j", reduit)), {"date", "type", "de", "vers", "nuit", "nuitsEnMer"})

    def test_alerte_une_fois_hors_equipe(self):
        self.assertIn("lecteur = i.auteur_id OR lecteur = p.cree_par", M019)
        self.assertIn("entreprise_membres em WHERE em.entreprise_id = i.entreprise_id", M019)
        self.assertIn("SET alerte_le = now() WHERE id = p.id AND alerte_le IS NULL", M019)
        self.assertEqual(M019.count("PERFORM envoyer_courriel("), 1)
        self.assertIn("coalesce(p.cree_par, i.auteur_id)", M019)


class Page(unittest.TestCase):
    def test_invitation_en_tete_et_fenetre(self):
        h = page_partage.contenu({"url": "https://x.supabase.co", "cle": "cle"})
        self.assertLess(h.index("data-apercu"), h.index("data-bateau"))    # avant le bateau et les jours
        self.assertEqual(h.count('class="p-compte"'), 1)                   # plus d'encart en bas de page
        self.assertIn('<dialog class="l-invite p-invite"', h)
        self.assertIn('href="/fr/compte/inscription/" data-invite-compte>Créer mon compte gratuit', h)
        self.assertIn('href="/fr/compte/connexion/" data-invite-compte>Se connecter', h)
        self.assertIn("lock", page_partage.SYMBOLES)

    def test_script(self):
        self.assertIn("sessionStorage.setItem('portolea.retour', location.pathname)", JS)  # compte.js ramène au lien
        self.assertIn("anonyme: !jeton", JS)  # D102 : le client Supabase du noyau ; sans jeton, l'aperçu
        self.assertIn("if (e.statut === 401 && jeton) return lire(null);", JS)
        self.assertIn("it.apercu && e.target.closest('[data-voir-tout], [data-imprimer], [data-gpx], [data-carte]')", JS)
        self.assertNotIn("innerHTML", JS)


if __name__ == "__main__":
    unittest.main()
