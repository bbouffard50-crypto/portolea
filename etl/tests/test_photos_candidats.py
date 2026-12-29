"""python3 -m unittest discover -s etl/tests

Crédits des photos de Commons (etl/photos_candidats.py) : le nom de l'auteur sans le wiki d'origine (D036 : aucune source nommée
sur les fiches), le lien de licence en https sans page « deed » (l'accueil ne sort que vers Commons et creativecommons.org).
"""
import sys
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(RACINE / "etl"))
import photos_candidats  # noqa: E402


class Credits(unittest.TestCase):
    def test_auteur_sans_le_wiki_d_origine(self):
        self.assertEqual(photos_candidats.auteur("Fred Hsu (Wikipedia:User:Fred Hsu on en.wikipedia)"), "Fred Hsu")
        self.assertEqual(photos_candidats.auteur("Ant83 at Serbian Wikipedia"), "Ant83")
        self.assertEqual(photos_candidats.auteur("L.Miguel Bugallo Sánchez (http://commons.wikimedia.org/wiki/User:Lmbuga)"), "L.Miguel Bugallo Sánchez")
        self.assertEqual(photos_candidats.auteur("Vitor Oliveira from Torres Vedras, PORTUGAL"), "Vitor Oliveira from Torres Vedras, PORTUGAL")
        self.assertEqual(photos_candidats.auteur(""), "")

    def test_lien_de_licence_https_sans_deed(self):
        self.assertEqual(photos_candidats.lien_licence("http://creativecommons.org/publicdomain/zero/1.0/deed.en"), "https://creativecommons.org/publicdomain/zero/1.0/")
        self.assertEqual(photos_candidats.lien_licence("http://creativecommons.org/licenses/by-sa/3.0/"), "https://creativecommons.org/licenses/by-sa/3.0/")
        self.assertEqual(photos_candidats.lien_licence("https://creativecommons.org/licenses/by/2.0"), "https://creativecommons.org/licenses/by/2.0")


if __name__ == "__main__":
    unittest.main()
