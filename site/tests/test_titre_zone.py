import unittest

import page_zone


class TitreMouillages(unittest.TestCase):
    def test_article_contracte(self):
        t = page_zone.titre_mouillages
        self.assertEqual(t("le Panama"), "Mouillages du Panama")  # et non « de le Panama » (15/12)
        self.assertEqual(t("la Floride"), "Mouillages de la Floride")
        self.assertEqual(t("l’Anguilla"), "Mouillages de l’Anguilla")
        self.assertEqual(t("les Abacos"), "Mouillages des Abacos")
        self.assertEqual(t("Antigua"), "Mouillages d’Antigua")

    def test_articles_des_nouveaux_bassins(self):
        """Recette du 16/12 : « Mouillages d’Açores », « de Seychelles » ; les zones sans texte rédigé ont leur article."""
        t, a = page_zone.titre_mouillages, page_zone.ARTICLES
        self.assertEqual(t(a["PT/region:Açores"]), "Mouillages des Açores")
        self.assertEqual(t(a["SC"]), "Mouillages des Seychelles")
        self.assertEqual(t(a["TR"]), "Mouillages de la Turquie")
        self.assertEqual(t(a["FJ"]), "Mouillages des Fidji")
        self.assertEqual(t(a["ES/region:Îles Baléares"]), "Mouillages des Baléares")


class Compte(unittest.TestCase):
    D = {"chemins_lieux": {"a": "/fr/a/", "b": "/fr/b/"}, "bassin": {"date_donnees": "15/12/2026"}}

    def test_accord(self):
        c = lambda lieux, pub: page_zone.compte(lieux, pub, self.D)  # noqa: E731
        port, mouillage = {"ext_key": "a", "type": "port_marina"}, {"ext_key": "b", "type": "mouillage"}
        self.assertTrue(c([port], {"/fr/a/"}).startswith("1 port répertorié, avec sa fiche."))
        self.assertTrue(c([port], set()).startswith("1 port répertorié, sans fiche"))
        self.assertTrue(c([port, mouillage], {"/fr/a/"}).endswith("répertoriés, dont 1 avec sa fiche. Données vérifiées le 15/12/2026."))


if __name__ == "__main__":
    unittest.main()
