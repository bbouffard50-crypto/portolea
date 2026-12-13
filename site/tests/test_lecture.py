"""lecture.une_fois (audit F-P5) : un CSV lu une fois par version du fichier, relu dès qu'il change."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import lecture  # noqa: E402


class UneFois(unittest.TestCase):
    def setUp(self):
        self.dossier = tempfile.TemporaryDirectory()
        self.a, self.b = Path(self.dossier.name) / "a.csv", Path(self.dossier.name) / "b.csv"
        self.a.write_text("1", encoding="utf-8")
        self.appels = 0

    def tearDown(self):
        self.dossier.cleanup()

    def lecteur(self, chemin=None):
        self.appels += 1
        return self.a.read_text(encoding="utf-8") + (self.b.read_text(encoding="utf-8") if self.b.exists() else "")

    def test_une_lecture_tant_que_rien_ne_change(self):
        def lire(chemin=self.a):
            return self.lecteur()
        self.assertEqual([lecture.une_fois(lire) for _ in range(3)], ["1"] * 3)
        self.assertEqual(self.appels, 1)

    def test_relu_quand_le_fichier_change(self):
        def lire(chemin=self.a):
            return self.lecteur()
        lecture.une_fois(lire)
        self.a.write_text("22", encoding="utf-8")  # taille changée
        self.assertEqual(lecture.une_fois(lire), "22")
        os.utime(self.a, ns=(1, 1))  # même taille, date changée
        lecture.une_fois(lire)
        self.assertEqual(self.appels, 3)

    def test_autres_chemins_et_fichier_absent(self):
        def lire():
            return self.lecteur()
        self.assertEqual(lecture.une_fois(lire, self.a, self.b), "1")  # b absent
        self.b.write_text("x", encoding="utf-8")  # b apparaît
        self.assertEqual(lecture.une_fois(lire, self.a, self.b), "1x")
        self.assertEqual(self.appels, 2)


if __name__ == "__main__":
    unittest.main()
