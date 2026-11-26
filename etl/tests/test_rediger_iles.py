"""Rédaction des îles sans texte (D059) : contrôles avant écriture et format de la page."""
import sys
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "etl"))
sys.path.insert(0, str(RACINE / "site"))
import page_zone  # noqa: E402
import rediger_iles as ri  # noqa: E402

GUIDE = ["Honda : chenal d’entrée à suivre avec attention, plan d’eau abrité de 3 à 7 m sur vase et sable ; bonne protection contre la houle et les vents d’est."]
BON = {"nom_article": "Culebra",
       "description": ["Culebra est une petite île à l'est de Porto Rico, entre Vieques et Saint-Thomas, avec un seul village, Dewey.",
                       "Ensenada Honda est le mouillage le mieux protégé ; on y entre par une passe balisée, avec prudence."],
       "arriver": [["Entrée", "Le port d'entrée le plus proche est Fajardo."]],
       "histoire": [["1975", "La Marine quitte l'île."]],
       "evenements": [{"mois": [7], "nom": "Fêtes patronales", "texte": "Procession et musique à Dewey."}],
       "sources": ["https://fr.wikipedia.org/wiki/Culebra"], "_tours": 5}


class Controles(unittest.TestCase):
    def test_texte_propre_accepte(self):
        self.assertEqual(ri.defauts(BON, GUIDE), [])

    def test_refus(self):
        copie = {**BON, "arriver": [["Honda", "Chenal d’entrée à suivre avec attention, plan d’eau abrité de 3 à 7 m sur vase et sable."]]}
        self.assertTrue(any("trop proche du guide" in x for x in ri.defauts(copie, GUIDE)))
        for mauvais in ("On mouille par 18° 18′ N.", "Voir www.exemple.com pour les bouées.", "Selon les guides, le fond tient bien.",
                        "Position 18.30412, -65.30117."):
            c = {**BON, "description": [BON["description"][0], mauvais]}
            self.assertTrue(ri.defauts(c, GUIDE), mauvais)
        self.assertIn("description : 2 ou 3 paragraphes", ri.defauts({**BON, "description": BON["description"][:1]}, GUIDE))
        self.assertTrue(ri.defauts({**BON, "evenements": [{"mois": [13], "nom": "x", "texte": "y"}]}, GUIDE))
        self.assertTrue(ri.defauts({**BON, "description": [BON["description"][0], "Navily le recommande."]}, GUIDE))
        self.assertIn("description : mot interne « dossier »",
                      ri.defauts({**BON, "description": [BON["description"][0], "Le dossier retient trois mouillages."]}, GUIDE))

    def test_ni_sources_ni_site(self):
        for mauvais in ("Les sources divergent sur le droit d’ancrer.", "Aucune escale publiée sur l’île.", "Portolea n’y publie rien.",
                        "Je n’ai trouvé aucun détail fiable.", "D’anciens récits signalent un abri.", "Le port est cité comme port d’entrée."):
            self.assertTrue(any("parle de ses sources" in x for x in ri.defauts({**BON, "description": [BON["description"][0], mauvais]}, GUIDE)), mauvais)
        for bon in ("Les sources chaudes de Wotten Waven se visitent à pied.", "J’ouvert ouvre le carnaval avant l’aube.",
                    "Le mouillage dépend de la houle, selon la saison."):
            self.assertEqual(ri.defauts({**BON, "description": [BON["description"][0], bon]}, GUIDE), [], bon)

    def test_nom_de_la_zone(self):
        self.assertEqual(ri.nom_article("Saint-Jean", "St John"), "St John")
        for propose, zone in (("Margarita", "Isla Margarita"), ("Tintamarre", "Île Tintamarre"), ("les Colorados", "Los Colorados"),
                              ("la Dominique", "Dominique"), ("les Anses-d’Arlet et le Diamant", "Anses-d’Arlet et Diamant")):
            self.assertEqual(ri.nom_article(propose, zone), propose)

    def test_contenu_est_une_page_valide(self):
        c = ri.contenu(BON, {}, "haiku")
        self.assertEqual(page_zone.valider(c, False), [])
        self.assertNotIn("sources", c)
        self.assertIn("https://fr.wikipedia.org/wiki/Culebra", c["_note"])  # provenance interne, jamais affichée
        self.assertEqual(c["arriver"], [["Entrée", "Le port d’entrée le plus proche est Fajardo."]])  # apostrophe typographique


class Verification(unittest.TestCase):
    """Le rédacteur, puis le vérificateur : une erreur de fait est renvoyée une fois, revérifiée, et bloque la publication."""

    def setUp(self):
        import tempfile
        self.dossier = Path(tempfile.mkdtemp())
        self.sauve = {k: getattr(ri, k) for k in ("zones", "fichier", "dossier", "CACHE", "PAUSE")}
        self.sauve_d = (ri.donnees.charger, ri.fiche_auto.passages)
        zone = {"nom": "Culebra", "ext_key": "PR/ile:Culebra"}
        ri.zones = lambda d, nom=None, refaire=False: [(zone, [])]
        ri.fichier = lambda d, z: self.dossier / "porto-rico-culebra.json"
        ri.dossier = lambda d, z, e, p: {"zone": "Culebra", "guide": GUIDE}
        ri.CACHE, ri.PAUSE = self.dossier / "cache", 0
        ri.donnees.charger, ri.fiche_auto.passages = (lambda: {}), (lambda: {})

    def tearDown(self):
        for k, v in self.sauve.items():
            setattr(ri, k, v)
        ri.donnees.charger, ri.fiche_auto.passages = self.sauve_d

    def faux_appel(self, verdicts):
        appels = []

        def appel(texte):
            appels.append(texte)
            return dict(BON) if not texte.startswith("Page à vérifier") else {"erreurs": verdicts.pop(0)}
        return appel, appels

    def test_publie_si_verifie(self):
        appel, appels = self.faux_appel([[]])
        self.assertEqual(ri.run(appel=appel), ["Culebra"])
        self.assertEqual(len(appels), 2)  # rédaction, vérification
        self.assertIn("Vérifié par un second agent", (self.dossier / "porto-rico-culebra.json").read_text(encoding="utf-8"))

    def test_erreur_corrigee_puis_revérifiée(self):
        erreur = {"phrase": "La Marine quitte l'île.", "probleme": "date", "correction": "en 1975", "url": "https://x"}
        appel, appels = self.faux_appel([[erreur], []])
        self.assertEqual(ri.run(appel=appel), ["Culebra"])
        self.assertEqual(len(appels), 4)
        self.assertIn("fait faux", appels[2])  # la correction demandée cite l'erreur

    def test_erreur_persistante_bloque(self):
        erreur = {"phrase": "", "probleme": "omis", "correction": "Mouillage de nuit interdit dans la réserve.", "url": "https://x"}
        appel, _ = self.faux_appel([[erreur], [erreur]])
        self.assertEqual(ri.run(appel=appel), [])
        self.assertFalse((self.dossier / "porto-rico-culebra.json").exists())

    def test_refaire_ne_touche_qu_aux_textes_de_l_agent(self):
        f = self.dossier / "porto-rico-culebra.json"
        f.write_text('{"_note": "Texte du fondateur"}', encoding="utf-8")
        appel, _ = self.faux_appel([[]])
        self.assertEqual(ri.run(appel=appel, refaire=True), [])
        self.assertIn("fondateur", f.read_text(encoding="utf-8"))
        f.write_text('{"_note": "Rédigé par l\'agent (D059, 2026-11-26, haiku)"}', encoding="utf-8")
        appel, _ = self.faux_appel([[]])
        self.assertEqual(ri.run(appel=appel, refaire=True), ["Culebra"])


if __name__ == "__main__":
    unittest.main()
