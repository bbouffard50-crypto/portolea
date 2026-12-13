"""etl/traduire.py : le verrou des fichiers de traduction (audit du 13/12/2026, corruption de de.csv le 02/12)."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import traduire  # noqa: E402


class Verrou(unittest.TestCase):
    def test_un_seul_ecrivain_a_la_fois(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(traduire, "VERROU", Path(d) / "verrou"):
            premier = traduire.verrouiller()
            self.assertIsNotNone(premier)
            self.assertIsNone(traduire.verrouiller())  # une autre traduction écrit déjà
            premier.close()
            second = traduire.verrouiller()
            self.assertIsNotNone(second)
            second.close()

    def test_appel_manuel_refuse_sous_verrou(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(traduire, "VERROU", Path(d) / "verrou"), \
                mock.patch.object(traduire, "etat", return_value={lg: {"publiees": 0, "partielles": [], "omises": [], "manquants": []} for lg in traduire.i18n.AUTRES}), \
                mock.patch.object(traduire, "trouver_cli", return_value="claude"), \
                mock.patch.object(traduire, "traduire_langue") as tl, mock.patch.object(sys, "argv", ["traduire.py", "de"]):
            tenu = traduire.verrouiller()
            with self.assertRaises(SystemExit):
                traduire.main()
            tl.assert_not_called()
            tenu.close()
            traduire.main()  # verrou libre : la traduction part
            tl.assert_called_once()


if __name__ == "__main__":
    unittest.main()
