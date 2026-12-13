"""Parcours de création de compte (D097) : compte à l'entrée de la page itinéraire, inscription à une case, première
personnalisation dans la fenêtre d'envoi, marque saisie affichée sans vérification (migration 022). Contrôles hors base."""
import sys
import unittest
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent))
import page_compte  # noqa: E402
import page_itineraire  # noqa: E402

RACINE, ASSETS = ICI.parent.parent, ICI.parent / "assets"
PAGE = (ASSETS / "itineraire-page.js").read_text(encoding="utf-8")
ENVOI = (ASSETS / "itineraire-envoi.js").read_text(encoding="utf-8")
COMPTE = (ASSETS / "compte.js").read_text(encoding="utf-8")
M022 = (RACINE / "db/migrations/022_marque_saisie.sql").read_text(encoding="utf-8")
PY = (ICI.parent / "page_itineraire.py").read_text(encoding="utf-8")


class ParcoursCompte(unittest.TestCase):
    def test_compte_a_l_entree(self):
        # Le bloc de connexion précède le formulaire ; le fournisseur ramène sur la page, plus par l'espace membre.
        self.assertIn("{acces}{formulaire()}", PY)
        self.assertIn("sb.connecter(f, location.origin + location.pathname)", PAGE)  # D102 : le fournisseur ramène sur cette page
        self.assertNotIn("portolea.retour", PAGE)
        self.assertIn("if (cfg.url && !session()) porte();", PAGE)
        self.assertIn("window.portolea.enteteMembre();", PAGE)  # l'en-tête passe à « Mon espace » dès le retour

    def test_inscription_a_une_case(self):
        f = page_compte.finalisation()
        self.assertEqual(f.count('type="checkbox"'), 1)
        self.assertIn("J’ai 15 ans ou plus et j’accepte", f)
        for absent in ('name="pro"', 'name="langue"', 'name="alertes"', 'name="age"'):
            self.assertNotIn(absent, f)
        # Sur la page itinéraire comme dans l'espace membre, les trois preuves de D038 restent enregistrées.
        self.assertIn("[['cgu', cfg.cgu], ['confidentialite', cfg.cgu], ['age', '15']]", PAGE)
        # La fenêtre de bienvenue est dans la page (traduite avec elle), avec les champs de l'espace membre ; le script ne l'écrit pas.
        b = page_itineraire.bienvenue()
        self.assertEqual(b.count('type="checkbox"'), 1)
        self.assertIn(page_compte.champs_inscription("bienvenue-pseudo"), b)
        self.assertNotIn("bienvenue-titre", PAGE)
        self.assertIn("{ document: 'cgu', version: cfg.cgu }, { document: 'confidentialite', version: cfg.cgu }, { document: 'age', version: '15' }", COMPTE)

    def test_personnalisation_a_l_envoi(self):
        # Un seul choix, personnaliser ou non (fondateur, 12/12/2026) : trois options étaient de trop.
        for attendu in ('type="checkbox" name="marque"', "rpc/creer_entreprise", "document: 'analyse_site'", "statut: 'valide'"):
            self.assertIn(attendu, ENVOI)
        self.assertNotIn('type="radio" name="marque"', ENVOI)
        self.assertIn("if (logoEnAttente) corps.marque_du_site = false; else if (propose) corps.marque_du_site = true;", COMPTE)

    def test_marque_saisie_sans_verification(self):
        self.assertIn("ADD COLUMN marque_du_site boolean NOT NULL DEFAULT false", M022)
        self.assertIn("SELECT * INTO m FROM entreprises WHERE id = i.entreprise_id;", M022)  # vérifiée ou non : le nom s'affiche
        self.assertIn("m_saisie := m_verifiee OR m.marque_du_site IS NOT TRUE;", M022)
        self.assertIn("'logo_chemin', CASE WHEN m_saisie THEN m.logo_chemin END", M022)
        self.assertIn("CASE WHEN m.id IS NULL OR NOT m_verifiee THEN NULL ELSE (", M022)  # bases : entreprises vérifiées seulement

    def test_suppression_du_compte_d_un_pro(self):
        # Recette du 13/12/2026 : un pro seul dans son entreprise ne pouvait plus supprimer son compte (23514). Les itinéraires
        # personnels s'effacent après le sort de l'entreprise, pour emporter ceux qu'elle vient de rendre à leur auteur.
        m = (RACINE / "db/migrations/023_suppression_compte_pro.sql").read_text(encoding="utf-8")
        self.assertLess(m.index("DELETE FROM entreprises WHERE id = e;"),
                        m.index("DELETE FROM itineraires WHERE auteur_id = OLD.id AND entreprise_id IS NULL;"))
        # Son logo part avant le compte, s'il est seul : la base ne vide pas le stockage.
        self.assertIn("rows.length === 1 ? stockage(logo, { method: 'DELETE' }) : null", COMPTE)

    def test_l_en_tete_suit_la_session(self):
        # L'en-tête restait « Mon espace » après « Annuler » (recette du 13/12/2026) : la page repart de zéro.
        self.assertIn("supprimer_mon_compte', { method: 'POST', corps: {} }).then(function () { oublier(); location.reload(); }", PAGE)
        # Et « Se connecter » dans l'espace membre au retour du fournisseur : site.js passe avant que la session soit gardée.
        self.assertLess(COMPTE.index("expires_at: Math.floor(Date.now() / 1000) + (parseInt(p.get('expires_in'), 10) || 3600) });"),
                        COMPTE.index("window.portolea.enteteMembre();"))


if __name__ == "__main__":
    unittest.main()
