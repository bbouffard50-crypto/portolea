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
    D = {"chemins_lieux": {"a": "/fr/a/", "b": "/fr/b/", "c": "/fr/c/"}, "bassin": {"date_donnees": "15/12/2026"}}

    def test_accord(self):
        c = lambda lieux, pub: page_zone.compte(lieux, pub, self.D)  # noqa: E731
        port, mouillage = {"ext_key": "a", "type": "port_marina"}, {"ext_key": "b", "type": "mouillage"}
        self.assertTrue(c([port], {"/fr/a/"}).startswith("1 port répertorié, avec sa fiche."))
        self.assertTrue(c([port], set()).startswith("1 port répertorié, sans fiche"))
        self.assertTrue(c([port, mouillage], {"/fr/a/"}).endswith("répertoriés, dont 1 avec sa fiche. Données vérifiées le 15/12/2026."))

    def test_champs_de_bouees_a_part(self):
        """30/12 : un champ de bouées (ancre interdite) garde le type mouillage mais ne compte plus dans « mouillages »."""
        c = lambda lieux, pub=frozenset(): page_zone.compte(lieux, pub, self.D)  # noqa: E731
        port, mouillage = {"ext_key": "a", "type": "port_marina"}, {"ext_key": "b", "type": "mouillage", "sous_type": "natural=bay"}
        champ = {"ext_key": "c", "type": "mouillage", "sous_type": "Champ de bouées"}
        self.assertTrue(c([mouillage] * 2 + [champ] * 3 + [port] * 4).startswith("2 mouillages, 3 champs de bouées et 4 ports répertoriés, dont 0 avec leur fiche."))
        self.assertTrue(c([mouillage, champ, port]).startswith("1 mouillage, 1 champ de bouées et 1 port répertoriés, dont "))
        self.assertTrue(c([mouillage, champ, champ]).startswith("1 mouillage et 2 champs de bouées répertoriés, dont "))  # sans port
        self.assertTrue(c([champ, port, port]).startswith("1 champ de bouées et 2 ports répertoriés, dont "))  # sans mouillage
        self.assertTrue(c([mouillage, port]).startswith("1 mouillage et 1 port répertoriés, dont "))  # sans champ de bouées : la phrase d'avant
        self.assertTrue(c([champ], {"/fr/c/"}).startswith("1 champ de bouées répertorié, avec sa fiche."))  # un seul lieu : singulier
        self.assertTrue(c([champ]).startswith("1 champ de bouées répertorié, sans fiche"))
        self.assertEqual(c([]), "Aucun mouillage ni port répertorié pour l’instant.")


if __name__ == "__main__":
    unittest.main()
