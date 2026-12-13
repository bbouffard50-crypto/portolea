"""disque.Fichiers (audit P-E1) : même comportement qu'un dict, textes longs sur disque, fins de ligne intactes."""
import gc
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import disque  # noqa: E402

LONG = "é’\r\n" * 3000  # au-delà de COURT, accents, apostrophe typographique et CRLF


class Fichiers(unittest.TestCase):
    def test_comme_un_dict(self):
        f = disque.Fichiers({"a": "court", "b": LONG})
        f["c"] = LONG + "x"
        self.assertEqual(list(f), ["a", "b", "c"])
        self.assertEqual(f["b"], LONG)  # relu tel quel, \r\n compris
        self.assertEqual(dict(f.items()), {"a": "court", "b": LONG, "c": LONG + "x"})
        self.assertEqual(len(list(f._dossier.iterdir())), 2)
        f["b"] = "court"  # un texte long devenu court quitte le disque
        f["a"] = LONG  # et l'inverse
        self.assertEqual(f.pop("c"), LONG + "x")
        self.assertEqual((f["a"], f["b"], "c" in f, len(f)), (LONG, "court", False, 2))
        self.assertEqual(len(list(f._dossier.iterdir())), 1)

    def test_copier_et_effacer(self):
        f = disque.Fichiers({"long": LONG, "court": "ok\r\n"})
        with tempfile.TemporaryDirectory() as d:
            for nom in f:
                f.copier_vers(nom, Path(d) / nom)
                self.assertEqual((Path(d) / nom).read_bytes(), f[nom].encode("utf-8"))
        dossier = f._dossier
        del f
        gc.collect()
        self.assertFalse(dossier.exists(), "dossier temporaire effacé avec l'objet")


if __name__ == "__main__":
    unittest.main()
