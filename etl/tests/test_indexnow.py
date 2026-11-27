"""D084 : IndexNow n'envoie que les pages datées du jour, toutes langues, et jamais sans vrai domaine."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import indexnow  # noqa: E402

PLAN = ('<urlset><url><loc>https://portolea.com/{lg}/a/</loc><lastmod>2026-12-01</lastmod></url>'
        '<url><loc>https://portolea.com/{lg}/b/</loc><lastmod>2026-11-20</lastmod></url></urlset>')


class IndexNow(unittest.TestCase):
    def test_pages_du_jour_dans_chaque_langue(self):
        with tempfile.TemporaryDirectory() as tmp:
            for lg in ("fr", "en"):
                (Path(tmp) / f"sitemap-{lg}.xml").write_text(PLAN.format(lg=lg), encoding="utf-8")
            (Path(tmp) / "sitemap.xml").write_text("<sitemapindex/>", encoding="utf-8")
            self.assertEqual(indexnow.adresses(tmp, "2026-12-01"), ["https://portolea.com/en/a/", "https://portolea.com/fr/a/"])
            self.assertEqual(len(indexnow.adresses(tmp)), 4)

    def test_rien_sans_vrai_domaine(self):
        with mock.patch.dict("os.environ", {"PORTOLEA_URL": "https://portolea.example"}), \
                mock.patch.object(indexnow, "envoyer") as envoi:
            indexnow.main([])
        envoi.assert_not_called()


if __name__ == "__main__":
    unittest.main()
