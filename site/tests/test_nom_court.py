import unittest

import donnees


class NomCourt(unittest.TestCase):
    def test_virgule_entre_parentheses(self):
        self.assertEqual(donnees.nom_court("Grand Bay / Jew Bay, Carriacou"), "Grand Bay")
        self.assertEqual(donnees.nom_court("Cayos Limón (Banedup, Nuinudup)"), "Cayos Limón (Banedup, Nuinudup)")  # 15/12
        self.assertEqual(donnees.nom_court("Pillories (Big, Middle, Small), Brooks/North Rocks et Wilks Cays"),
                         "Pillories (Big, Middle, Small), Brooks/North Rocks et Wilks Cays")


if __name__ == "__main__":
    unittest.main()
