"""D076 : inventaire des photos et fonds de carte, et ce que la tâche de nuit doit télécharger."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import binaires  # noqa: E402


class Binaires(unittest.TestCase):
    def test_inventaire_des_seuls_motifs(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = Path(tmp)
            (r / "site/contenu/photos").mkdir(parents=True)
            (r / "site/assets/carte").mkdir(parents=True)
            (r / "site/contenu/photos/a.webp").write_bytes(b"a")
            (r / "site/contenu/photos/a.json").write_bytes(b"{}")
            (r / "site/assets/carte/z.pmtiles").write_bytes(b"z")
            inv = binaires.inventaire(r)
        self.assertEqual(sorted(inv), ["site/assets/carte/z.pmtiles", "site/contenu/photos/a.webp"])

    def test_a_telecharger(self):
        local = {"p/a.webp": "1", "p/b.webp": "2"}
        distant = {"p/a.webp": "1", "p/b.webp": "3", "p/c.webp": "4"}
        self.assertEqual(binaires.a_telecharger(local, distant), ["p/b.webp", "p/c.webp"])


if __name__ == "__main__":
    unittest.main()
