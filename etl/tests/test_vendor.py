"""python3 -m unittest discover -s etl/tests

Bibliothèques de carte hébergées par le site (etl/vendor.py) : versions et empreintes lues dans carte.js, fichiers vérifiés.
"""
import base64
import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import vendor  # noqa: E402

SCRIPT = "  var CDN = '/assets/vendor/';\n  var BIBLIOTHEQUES = [\n    ['a@1.0.0/dist/a.js', 'sha256-%s'],\n    ['@b/c@2.0.0/dist/c.js', 'sha256-%s']\n  ];\n"
FICHIERS = {"a@1.0.0/dist/a.js": b"aaa", "@b/c@2.0.0/dist/c.js": b"ccc"}


def empreinte(octets):
    return base64.b64encode(hashlib.sha256(octets).digest()).decode("ascii")


class Vendor(unittest.TestCase):
    def test_carte_js_declare_des_versions_figees(self):
        libs = vendor.bibliotheques()
        self.assertEqual(len(libs), 3)
        for chemin, e in libs:
            self.assertRegex(chemin, r"^(@[\w-]+/)?[\w-]+@\d+\.\d+\.\d+/dist/[\w.-]+\.js$")
            self.assertRegex(e, r"^sha256-[A-Za-z0-9+/]{43}=$")

    def test_tesseract_fige_par_version_et_empreinte(self):  # audit D100
        self.assertEqual(len(vendor.TESSERACT), 6)
        for adresse, nom, e in vendor.TESSERACT:
            self.assertRegex(adresse, r"^https://.+(@\d+\.\d+\.\d+/|/\d+\.\d+\.\d+/)")
            self.assertRegex(e, r"^sha256-[A-Za-z0-9+/]{43}=$")
        with tempfile.TemporaryDirectory() as tmp:  # une empreinte différente : rien n'est écrit
            with self.assertRaises(ValueError):
                vendor.run(Path(tmp), SCRIPT % (empreinte(b"aaa"), empreinte(b"ccc")), lambda a: b"x",
                           tesseract=[("https://x/t@1.0.0/t.js", "t.js", "sha256-" + empreinte(b"y"))])
            self.assertFalse((Path(tmp) / "tesseract/t.js").exists())

    def test_ecrit_les_fichiers_conformes_et_refuse_les_autres(self):
        script = SCRIPT % (empreinte(b"aaa"), empreinte(b"ccc"))
        appels = []

        def telecharger(chemin):
            appels.append(chemin)
            return FICHIERS[chemin]

        with tempfile.TemporaryDirectory() as tmp:
            sortie = Path(tmp)
            self.assertEqual(vendor.run(sortie, script, telecharger, tesseract=()), {"a@1.0.0/dist/a.js": "écrit", "@b/c@2.0.0/dist/c.js": "écrit"})
            self.assertEqual((sortie / "@b/c@2.0.0/dist/c.js").read_bytes(), b"ccc")
            self.assertEqual(vendor.run(sortie, script, telecharger, tesseract=()), {"a@1.0.0/dist/a.js": "gardé", "@b/c@2.0.0/dist/c.js": "gardé"})
            self.assertEqual(len(appels), 2)  # un fichier conforme n'est pas retéléchargé
            with self.assertRaises(ValueError):  # empreinte différente : rien n'est écrit
                vendor.run(sortie, SCRIPT % (empreinte(b"aaa"), empreinte(b"autre")), telecharger, tesseract=())
            self.assertEqual((sortie / "@b/c@2.0.0/dist/c.js").read_bytes(), b"ccc")


if __name__ == "__main__":
    unittest.main()
