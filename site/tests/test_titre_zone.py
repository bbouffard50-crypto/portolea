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


if __name__ == "__main__":
    unittest.main()
