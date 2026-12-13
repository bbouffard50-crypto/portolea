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

    def test_publier_ne_retire_rien_en_ligne(self):
        """Une publication remplace tout le projet : ce qui est en ligne et absent ici est d'abord téléchargé (D096, lot 4c)."""
        from unittest import mock
        with tempfile.TemporaryDirectory() as tmp:
            r = Path(tmp)
            (r / "site/contenu/photos").mkdir(parents=True)
            (r / "site/contenu/photos/a.webp").write_bytes(b"a")
            envoyes = []

            def telecharger(chemins):
                for c in chemins:
                    (r / c).write_bytes(b"b")

            def deployer(cmd, **_):
                envoyes.extend(sorted(p.relative_to(cmd[5]).as_posix() for p in Path(cmd[5]).rglob("*.webp")))
            with mock.patch.object(binaires, "RACINE", r), mock.patch.object(binaires, "distant", return_value={"site/contenu/photos/b.webp": "x"}), \
                    mock.patch.object(binaires, "telecharger", side_effect=telecharger), mock.patch.object(binaires.subprocess, "run", side_effect=deployer), \
                    mock.patch.object(binaires, "inventaire", lambda racine=None, inv=binaires.inventaire: inv(r)):
                binaires.publier()
        self.assertEqual(envoyes, ["site/contenu/photos/a.webp", "site/contenu/photos/b.webp"])


if __name__ == "__main__":
    unittest.main()
