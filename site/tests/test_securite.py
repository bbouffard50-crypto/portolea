"""D082 : en-têtes de sécurité écrits dans _headers."""
import base64
import hashlib
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build  # noqa: E402


class Securite(unittest.TestCase):
    def test_entetes(self):
        script = "document.body.classList.add('js');"
        h = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
        bloc = build.securite({"fr/index.html": f"<p>x</p><script>{script}</script>", "assets/a.js": "<script>x</script>"})
        self.assertTrue(bloc.startswith("/*\n"))
        for entete in ("Strict-Transport-Security: max-age=31536000", "X-Content-Type-Options: nosniff", "X-Frame-Options: SAMEORIGIN"):
            self.assertIn(entete, bloc)
        csp = next(l for l in bloc.splitlines() if "Content-Security-Policy:" in l)  # bloquante (07/12/2026)
        self.assertNotIn("Report-Only", bloc)
        self.assertIn(f"'sha256-{h}'", csp)
        self.assertEqual(csp.count("'sha256-"), 1)  # seuls les scripts des pages HTML
        self.assertNotIn("'unsafe-inline' https://www.googletagmanager", csp)  # aucun script en ligne libre
        self.assertNotIn("Referrer-Policy", bloc)  # resterait collé au no-referrer des pages de partage

    def test_mesure_hors_production(self):
        """D082 : GA4 ne se charge ni en local, ni sur dev, ni sur les aperçus Pages."""
        js = (Path(__file__).resolve().parents[1] / "assets/mesure.js").read_text(encoding="utf-8")
        local = re.compile(re.search(r"var local = /(.*?)/\.test\(location\.hostname\)", js).group(1))
        for hote in ("localhost", "127.0.0.1", "dev.portolea.com", "dev.portolea.pages.dev", "a1b2c3.portolea.pages.dev"):
            self.assertTrue(local.search(hote), hote)
        for hote in ("portolea.com", "www.portolea.com"):
            self.assertFalse(local.search(hote), hote)

    def test_variables_vides(self):
        """D082 : sur GitHub, une variable de dépôt absente arrive vide ; elle vaut « non réglée » (noindex gardé)."""
        import subprocess
        code = "import composants, page_lieu; print(composants.SITE_URL, page_lieu.METEO_URL, page_lieu.FREQUENTATION_URL)"
        env = {**__import__("os").environ, "PORTOLEA_URL": "", "PORTOLEA_METEO": "", "PORTOLEA_FREQUENTATION": ""}
        sortie = subprocess.run([sys.executable, "-c", code], cwd=Path(__file__).resolve().parents[1], env=env,
                                capture_output=True, text=True, check=True).stdout.split()
        self.assertEqual(sortie, ["https://portolea.example", "/meteo", "/frequentation"])


if __name__ == "__main__":
    unittest.main()
