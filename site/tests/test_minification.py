"""build.minifier (D105) : scripts et feuilles de dist/ minifiés en place, noms de premier niveau et textes gardés."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import build  # noqa: E402

JS = """// commentaire
function partagee(valeur) {
  var resultat = valeur + 1;
  return resultat;
}
window.texte = T('Fiche mise à jour le {date}');
"""
CSS = ".l-carte  {  color : #ffffff ;  margin : 0px 0px 0px 0px ; }\n/* note */\n"


@unittest.skipUnless(build.ESBUILD.exists(), "esbuild absent (npm ci --prefix outils/minification)")
class Minification(unittest.TestCase):
    def test_en_place(self):
        with tempfile.TemporaryDirectory() as d:
            dist = Path(d)
            (dist / "assets").mkdir()
            js, css = dist / "assets/a.js", dist / "assets/a.css"
            js.write_text(JS, encoding="utf-8")
            css.write_text(CSS, encoding="utf-8")
            with mock.patch.object(build, "DIST", dist):
                build.minifier([js, css])
            m = js.read_text(encoding="utf-8")
            self.assertLess(len(m), len(JS))
            self.assertNotIn("commentaire", m)
            self.assertIn("function partagee(", m)  # nom de premier niveau gardé : les scripts se le partagent
            self.assertIn("Fiche mise à jour le {date}", m)  # texte non échappé (--charset=utf8), clé du catalogue D102
            sortie = subprocess.run(["node", "-e", "global.window={};global.T=s=>s;" + m + ";console.log(partagee(1), window.texte)"],
                                    capture_output=True, text=True, check=True).stdout.strip()
            self.assertEqual(sortie, "2 Fiche mise à jour le {date}")
            self.assertEqual(css.read_text(encoding="utf-8").strip(), ".l-carte{color:#fff;margin:0}")

    def test_sans_esbuild(self):
        with mock.patch.object(build, "ESBUILD", Path("/nulle/part")):
            build.minifier([Path("/nulle/part.js")])  # avertit, ne casse pas


if __name__ == "__main__":
    unittest.main()
