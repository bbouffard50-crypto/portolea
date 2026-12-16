"""Panneau d'avis des fiches (D042, lot 2) : HTML de site/panneau_avis.py, données d'avis.json et cohérence avec avis.js."""
import re
import sys
import unittest
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent))
import panneau_avis  # noqa: E402
import referentiel  # noqa: E402

CONFIG = {"url": "https://x.supabase.co", "cle": "k", "fournisseurs": ["google", "linkedin_oidc"]}
MOUILLAGE = panneau_avis.html("Anse Noire", "mq/anse-noire", "mouillage", ["paysage", "roulis"], CONFIG)
PORT = panneau_avis.html("Le Marin", "mq/marin", "port", [], CONFIG)
DONNEES = panneau_avis.donnees(CONFIG)
AVIS_JS = (ICI.parent / "assets/avis.js").read_text(encoding="utf-8")


class Panneau(unittest.TestCase):
    def test_niveau_un(self):
        """Note, mois, texte, photos : présents ; le panneau caché ; les états prêts ; le niveau 2 et la connexion construits par avis.js."""
        for h in (MOUILLAGE, PORT):
            self.assertIn('<div class="v-avis" data-lieu=', h)
            self.assertIn(' hidden>', h.split("v-avis__fond")[0])
            self.assertEqual(h.count('name="note"'), 5)
            self.assertIn('name="visite" type="month" required', h)
            self.assertIn('name="texte" maxlength="2000"', h)
            self.assertIn('name="photos" accept="image/*" multiple', h)
            for etat in ("attente", "demo", "connexion", "formulaire", "merci"):
                self.assertIn(f'data-etat="{etat}" hidden', h, etat)
            self.assertIn('<ul class="k-fournisseurs" role="list" data-fournisseurs-liste></ul>', h)
            self.assertIn("<div data-niveau2-contenu></div>", h)
            self.assertNotIn("Google", h)  # les fournisseurs viennent d'avis.json : aucune marque dans la page (test des sources citées)
            self.assertNotIn("{{", h)
            self.assertIn('data-supabase-url="https://x.supabase.co"', h)
            self.assertLess(len(h.encode("utf-8")) / 1024, 10.5, "le panneau doit rester léger : le niveau 2 est dans avis.json")  # 10 → 10,5 : lien vidéo (16/12)
        self.assertIn('data-manque="paysage,roulis"', MOUILLAGE)
        self.assertIn('data-manque=""', PORT)
        self.assertIn("Compléter la fiche de ce port", PORT)
        self.assertIn("Compléter la fiche de ce mouillage", MOUILLAGE)

    def test_donnees_suivent_le_referentiel(self):
        """avis.json : les dix critères saisissables + Débarquement avec leurs valeurs exactes, conditions, faits, 34 services, fournisseurs."""
        criteres = {c["cle"]: c for c in DONNEES["criteres"]}
        self.assertEqual(set(criteres), set(referentiel.SAISIS) | {"debarquement"})
        for cle, c in criteres.items():
            self.assertEqual([v for v, _ in c["valeurs"]], [v for v, _, _ in referentiel.PAR_CLE[cle][4]], cle)
            self.assertEqual([l for _, l in c["valeurs"]], [l for _, l, _ in referentiel.PAR_CLE[cle][4]], cle)
            self.assertEqual(c["groupe"], referentiel.PAR_CLE[cle][2])
        self.assertEqual([g for g, _ in DONNEES["groupes"]], [g for g, _, _, _ in referentiel.GROUPES])
        self.assertEqual([c for c, _, _ in DONNEES["conditions"]], ["vent_de", "force", "houle"])
        self.assertEqual([v for v, _ in DONNEES["conditions"][0][2]], list(referentiel.SECTEURS))
        self.assertEqual(set(DONNEES["faits"]), {"amarrage", "fond", "tenue_experience", "trajet_annexe", "prix_devise"})
        self.assertEqual([v for v, _ in DONNEES["faits"]["fond"]], [v for v, _ in dict((c, val) for c, _, _, val in referentiel.FAITS)["fond"]])
        self.assertEqual([s for _, services in DONNEES["autour"] for s, _ in services], list(referentiel.SERVICES))
        self.assertEqual([u for u, _ in DONNEES["unites"]], ["nuit", "bateau", "metre"])
        self.assertEqual([(f[0], f[3]) for f in DONNEES["fournisseurs"]], [("google", True), ("facebook", False), ("linkedin_oidc", True)])
        self.assertTrue(all(f[2].startswith("<path") for f in DONNEES["fournisseurs"]))

    def test_script_coherent_avec_le_html(self):
        """avis.js lit ce que le HTML nomme : états, crochets data-*, préfixes des champs, limite de photos, avis.json."""
        for crochet in ("data-etat", "data-fermer", "data-supprimer", "data-envoyer", "data-envoyer-texte",
                        "data-titre", "data-bateau", "data-bateau-texte", "data-niveau2", "data-niveau2-contenu", "data-fournisseurs-liste", "data-erreur",
                        "data-compteur", "data-note-libelle", "data-photos", "data-merci-texte", "data-photos-max", "data-supabase-url", "data-supabase-cle",
                        "data-lieu", "data-genre", "data-manque"):
            self.assertIn(crochet, MOUILLAGE, crochet)
            self.assertIn(crochet, AVIS_JS, crochet)
        self.assertIn("'/assets/avis.json'", AVIS_JS)
        for pose in ("data-fournisseur=", "data-bientot=", "k-tiers__logo"):  # boutons de connexion construits par le script
            self.assertIn(pose, AVIS_JS, pose)
        for cle in ("groupes", "criteres", "conditions", "faits", "unites", "autour", "fournisseurs"):
            self.assertIn(f"ref.{cle}", AVIS_JS, cle)
        for champ in ("crit_", "cond_", "fait_amarrage", "fait_fond", "fait_profondeur_m", "fait_tenue_experience", "fait_prix_montant",
                      "fait_prix_devise", "fait_prix_unite", "fait_trajet_annexe", "pastilles('services'", "name=\"gratuit\"", "data-decochable"):
            self.assertIn(champ, AVIS_JS, champ)
        self.assertIn("/^(cond|crit|fait)_(.+)$/", AVIS_JS)
        self.assertIn("'portolea.retour'", AVIS_JS)
        self.assertIn("'portolea.retour'", (ICI.parent / "assets/compte.js").read_text(encoding="utf-8"))
        self.assertIn("/storage/v1/object/photos/", AVIS_JS)
        self.assertIn("'/rest/v1/avis'", AVIS_JS)
        self.assertIn(f'data-photos-max="{panneau_avis.PHOTOS_MAX}"', MOUILLAGE)
        # Les libellés du référentiel arrivent tels quels (valeurs permises en base) : aucun libellé de critère n'est écrit dans le script
        self.assertNotIn("Rouleur par certaines houles", AVIS_JS)


if __name__ == "__main__":
    unittest.main()
