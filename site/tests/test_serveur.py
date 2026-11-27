"""Serveur local (site/serveur.py) : plages d'octets des fonds de carte (D069). Lancer depuis site/ : python3 -m unittest tests.test_serveur"""
import functools
import http.server
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

import serveur


class Plages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dossier = tempfile.TemporaryDirectory()
        (Path(cls.dossier.name) / "a.pmtiles").write_bytes(bytes(range(256)) * 4)
        cls.serveur = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(serveur.Pages, directory=cls.dossier.name))
        threading.Thread(target=cls.serveur.serve_forever, daemon=True).start()
        cls.url = f"http://127.0.0.1:{cls.serveur.server_address[1]}/a.pmtiles"

    @classmethod
    def tearDownClass(cls):
        cls.serveur.shutdown()
        cls.serveur.server_close()
        cls.dossier.cleanup()

    def lire(self, plage=None):
        requete = urllib.request.Request(self.url, headers={"Range": plage} if plage else {})
        with urllib.request.urlopen(requete) as r:
            return r.status, r.headers.get("Content-Range"), r.read()

    def test_plage(self):
        self.assertEqual(self.lire("bytes=10-19"), (206, "bytes 10-19/1024", bytes(range(10, 20))))
        self.assertEqual(self.lire("bytes=1020-")[1:], ("bytes 1020-1023/1024", bytes(range(252, 256))))

    def test_sans_plage_ou_hors_fichier(self):
        statut, _, corps = self.lire()
        self.assertEqual((statut, len(corps)), (200, 1024))
        with self.assertRaises(urllib.error.HTTPError) as erreur:
            self.lire("bytes=2000-2001")
        self.assertEqual(erreur.exception.code, 416)

    def test_contact(self):
        """POST /api/contact renvoie vers #envoye ou #erreur, comme functions/api/contact.js."""
        class SansSuivre(urllib.request.HTTPRedirectHandler):
            redirect_request = lambda *args: None
        ouvrir = urllib.request.build_opener(SansSuivre).open
        for corps, ancre in ((b"email=a%40b.fr&message=Bonjour+Portolea", "envoye"), (b"email=a%40b.fr&message=court", "erreur"),
                             (b"email=a%40b.fr&message=Bonjour+Portolea&site=x", "erreur")):
            with self.assertRaises(urllib.error.HTTPError) as reponse:
                ouvrir(self.url.replace("/a.pmtiles", "/api/contact"), data=corps)
            self.assertEqual((reponse.exception.code, reponse.exception.headers["Location"]), (303, "/fr/contact/#" + ancre))


if __name__ == "__main__":
    unittest.main()
