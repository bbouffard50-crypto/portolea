"""python3 -m unittest tests.test_mes_bateaux  (depuis site/)

Mes bateaux (D120, bourse aux équipiers lot 1) : migration 028 (flotte ouverte aux particuliers), onglet de l'espace membre,
Ma flotte des entreprises (D055) qui ne mélange pas les bateaux personnels. Sans assemblage du site. Le comportement de la base
(RLS, quota, bateau par défaut, profils.bateau, export) est vérifié par db/essais/028_pglite.mjs.
"""
import re
import sys
import unittest
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent))
import page_compte  # noqa: E402

RACINE, ASSETS = ICI.parent.parent, ICI.parent / "assets"
M028 = (RACINE / "db/migrations/028_mes_bateaux.sql").read_text(encoding="utf-8")
M012 = (RACINE / "db/migrations/012_retours_itineraires.sql").read_text(encoding="utf-8")
COMPTE = (ASSETS / "compte.js").read_text(encoding="utf-8")
ENVOI = (ASSETS / "itineraire-envoi.js").read_text(encoding="utf-8")
PAPIERS = ("immatriculation", "hin", "mmsi", "indicatif", "proprietaire", "adresse", "assurance", "passeport")


def liste_js(nom):
    return re.findall(r"'([a-z_]+)'", re.search(rf"\b{nom} = \[([^\]]*)\]", COMPTE).group(1))


class Migration(unittest.TestCase):
    def test_forme(self):
        self.assertTrue(M028.startswith("-- 028") and "BEGIN;" in M028 and M028.rstrip().endswith("COMMIT;"))
        self.assertTrue((RACINE / "db/essais/028_pglite.mjs").exists())
        self.assertNotRegex(M028, r"GRANT [^;]*TO anon")  # rien de public avant les annonces (lot 2)
        self.assertIn("CHECK ((entreprise_id IS NULL) <> (membre_id IS NULL))", M028)

    def test_papiers_jamais_en_base(self):
        """D099 : aucune colonne ni clé de fiche pour les papiers du bateau ; ils restent sur l'appareil."""
        colonnes = re.findall(r"ADD COLUMN (\w+)", M028)
        cles = re.findall(r"'([a-z_]+)'", M028[M028.index("FUNCTION fiche_bateau_valide"):M028.index("ALTER TABLE flotte ADD CONSTRAINT flotte_fiche")])
        for mot in PAPIERS:
            self.assertFalse([c for c in colonnes + cles if mot in c], mot)

    def test_regles_du_membre(self):
        for regle in ("flotte_membre_lire ON flotte FOR SELECT TO authenticated USING (membre_id = auth.uid())",
                      "flotte_membre_ajouter ON flotte FOR INSERT TO authenticated WITH CHECK (membre_id = auth.uid() AND entreprise_id IS NULL)",
                      "flotte_membre_modifier ON flotte FOR UPDATE TO authenticated USING (membre_id = auth.uid()) WITH CHECK (membre_id = auth.uid())",
                      "flotte_membre_supprimer ON flotte FOR DELETE TO authenticated USING (membre_id = auth.uid())"):
            self.assertIn(regle, M028)
        maj = re.search(r"GRANT UPDATE \(([^)]*)\) ON flotte", M028).group(1)
        self.assertNotIn("membre_id", maj)  # le titulaire ne change pas

    def test_export_garde_012(self):
        """mes_donnees() reprend toutes les clés de 012 et ajoute les bateaux ; search_path de 017 gardé."""
        cles = lambda t: re.findall(r"'(\w+)', \(SELECT", t)  # noqa: E731
        avant = cles(M012[M012.index("FUNCTION mes_donnees"):])
        apres = cles(M028[M028.index("FUNCTION mes_donnees"):])
        self.assertEqual(apres, avant + ["bateaux"])
        self.assertIn("SECURITY INVOKER STABLE SET search_path = public", M028)

    def test_fiche_meme_cles_que_le_formulaire(self):
        sql = M028[M028.index("FUNCTION fiche_bateau_valide"):M028.index("ALTER TABLE flotte ADD CONSTRAINT flotte_fiche")]
        nombres = re.findall(r"'([a-z_]+)'", re.search(r"k IN \(([^)]*)\) THEN\s+IF jsonb_typeof\(v\) <> 'number' OR v::numeric <> trunc", sql).group(1))
        cases = re.findall(r"'([a-z_]+)'", re.search(r"ELSIF k IN \(([^)]*)\) THEN\s+IF jsonb_typeof\(v\) <> 'boolean'", sql).group(1))
        self.assertEqual(liste_js("NUMS"), nombres)
        self.assertEqual(liste_js("CASES"), cases)


class Espace(unittest.TestCase):
    def test_onglet_et_formulaire(self):
        esp = page_compte.espace()
        self.assertIn('data-onglet="bateaux"', esp)
        self.assertLess(esp.index('data-onglet="bateaux"'), esp.index('data-onglet="papiers"'))  # à côté de « Bateau et équipage »
        p = page_compte.panneau_bateaux()
        for nom in liste_js("NUMS") + liste_js("CASES") + ["nom", "modele", "annee", "type", "longueur_m", "largeur_m", "tirant_m",
                                                            "pavillon", "port", "usage", "categorie_ce", "par_defaut"]:
            self.assertIn(f'name="{nom}"', p, nom)
        for mot in PAPIERS:
            self.assertNotRegex(p, rf'name="[a-z_]*{mot}', mot)
        self.assertIn('href="#papiers"', p)
        self.assertIn('list="modeles-bateaux"', p)  # catalogue de Ma flotte
        self.assertIn('list="ports-portolea"', p)

    def test_profil_renvoie_a_mes_bateaux(self):
        """Le bateau ne se saisit plus dans Profil : le bateau par défaut remplit profils.bateau (028)."""
        esp = page_compte.espace()
        self.assertNotIn('name="bateau_nom"', esp)
        self.assertIn('href="#bateaux"', esp)
        self.assertNotIn("bateau_nom", COMPTE)
        corps = re.search(r"var corps = \{ pseudo: pseudo,[^}]*\}", COMPTE).group(0)
        self.assertNotIn("bateau", corps)  # l'enregistrement du profil n'efface plus profils.bateau

    def test_ma_flotte_sans_bateaux_personnels(self):
        """Un pro qui a aussi ses bateaux : Ma flotte et le générateur ne lisent que ceux de l'entreprise."""
        self.assertIn("/rest/v1/flotte?select=*&entreprise_id=not.is.null", COMPTE)
        self.assertIn("/rest/v1/flotte?statut=eq.valide&entreprise_id=not.is.null", ENVOI)
        self.assertIn("/rest/v1/flotte?select=*&membre_id=eq.' + utilisateur.id", COMPTE)


if __name__ == "__main__":
    unittest.main()
