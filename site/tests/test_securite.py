"""D082 : en-têtes de sécurité écrits dans _headers."""
import base64
import hashlib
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
        csp = next(l for l in bloc.splitlines() if "Content-Security-Policy-Report-Only" in l)
        self.assertIn(f"'sha256-{h}'", csp)
        self.assertEqual(csp.count("'sha256-"), 1)  # seuls les scripts des pages HTML
        self.assertNotIn("'unsafe-inline' https://www.googletagmanager", csp)  # aucun script en ligne libre
        self.assertNotIn("Referrer-Policy", bloc)  # resterait collé au no-referrer des pages de partage


if __name__ == "__main__":
    unittest.main()
