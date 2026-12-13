"""python3 -m unittest discover -s admin/tests

L'admin derrière GitHub Codespaces (D081) : adresse privée du port acceptée, autres hôtes refusés, accès venu du secret,
jamais créé par le premier venu, chaque enregistrement commité.
"""
import http.client
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import serveur  # noqa: E402

DOMAINE = {"GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN": "app.github.dev"}


class EnLigne(unittest.TestCase):
    def setUp(self):
        self.dossier = tempfile.TemporaryDirectory()
        self.acces = Path(self.dossier.name) / "acces.json"
        self.patches = [mock.patch.object(serveur, "ACCES", self.acces), mock.patch.dict(os.environ, DOMAINE),
                        mock.patch.object(serveur, "ECHECS", [])]
        for p in self.patches:
            p.start()
        serveur.connexion({"identifiant": "fondateur", "mot": "un mot de passe"})  # sur le Mac : crée l'accès
        self.secret = self.acces.read_text(encoding="utf-8")
        self.patches.append(mock.patch.object(serveur, "CODESPACE", "essai"))
        self.patches[-1].start()
        self.http = serveur.http.server.ThreadingHTTPServer(("127.0.0.1", 0), serveur.Admin)
        self.hote = f"essai-{self.http.server_port}.app.github.dev"
        threading.Thread(target=self.http.serve_forever, daemon=True).start()

    def tearDown(self):
        self.http.shutdown()
        self.http.server_close()
        for p in reversed(self.patches):
            p.stop()
        self.dossier.cleanup()

    def requete(self, methode, chemin, hote, origine=None, corps=None):
        c = http.client.HTTPConnection("127.0.0.1", self.http.server_port, timeout=10)
        entetes = {"Host": hote, "Content-Type": "application/json"}
        if origine:
            entetes["Origin"] = origine
        c.request(methode, chemin, json.dumps(corps).encode() if corps is not None else None, entetes)
        r = c.getresponse()
        r.read()
        return r.status, r.getheader("Set-Cookie") or ""

    def test_adresse_du_codespace(self):
        self.assertEqual(self.requete("GET", "/", self.hote)[0], 200)
        self.assertEqual(self.requete("GET", "/", f"autre-{self.http.server_port}.app.github.dev")[0], 403)
        identifiants = {"identifiant": "fondateur", "mot": "un mot de passe"}
        code, cookie = self.requete("POST", "/api/connexion", self.hote, f"https://{self.hote}", identifiants)
        self.assertEqual(code, 200)
        self.assertIn("Secure", cookie)
        self.assertEqual(self.requete("POST", "/api/connexion", self.hote, f"http://{self.hote}", identifiants)[0], 403)
        # ce que le relais de Codespaces transmet vraiment (27/11) : Host et Origin réécrits en localhost, Origin en https
        local = f"localhost:{self.http.server_port}"
        self.assertEqual(self.requete("POST", "/api/connexion", local, f"https://{local}", identifiants)[0], 200)
        self.assertEqual(self.requete("POST", "/api/connexion", local, f"https://{self.hote}", identifiants)[0], 200)
        self.assertEqual(self.requete("POST", "/api/connexion", local, "https://autre.example", identifiants)[0], 403)
        self.assertEqual(self.requete("POST", "/api/connexion", local, None, identifiants)[0], 403)  # sans Origin

    def test_acces_du_secret(self):
        self.acces.unlink()
        with self.assertRaisesRegex(ValueError, "PORTOLEA_ADMIN_ACCES"):  # personne ne le crée en ligne
            serveur.connexion({"identifiant": "pirate", "mot": "un autre mot de passe"})
        self.assertFalse(self.acces.exists())
        with mock.patch.dict(os.environ, {"PORTOLEA_ADMIN_ACCES": self.secret}):
            self.assertTrue(serveur.connexion({"identifiant": "fondateur", "mot": "un mot de passe"}))
            with self.assertRaises(ValueError):
                serveur.connexion({"identifiant": "fondateur", "mot": "pas le bon"})


class Sauvegarde(unittest.TestCase):
    def test_commit_seulement_si_changement(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(serveur, "RACINE", Path(d)), \
                mock.patch.object(serveur.threading, "Thread") as fil:
            git = ["git", "-C", d]
            subprocess.run(["git", "init", "-q", d], check=True)
            subprocess.run(["git", "-C", d, "config", "user.name", "essai"], check=True)
            subprocess.run(["git", "-C", d, "config", "user.email", "essai@example.com"], check=True)
            (Path(d) / "data").mkdir()
            (Path(d) / "data/corrections.json").write_text("{}", encoding="utf-8")
            (Path(d) / "export.html").write_text("", encoding="utf-8")  # un fichier qui traîne hors des dossiers de l'admin
            self.assertTrue(serveur.sauvegarder("/api/lieu"))
            suivis = subprocess.run(git + ["ls-files"], capture_output=True, text=True).stdout.split()
            self.assertEqual(suivis, ["data/corrections.json"])  # jamais `git add -A` du checkout entier (audit du 13/12)
            dernier = subprocess.run(git + ["log", "-1", "--format=%s"], capture_output=True, text=True).stdout.strip()
            self.assertEqual(dernier, "Admin en ligne : lieu")
            fil.assert_called_once()  # poussée en arrière-plan
            self.assertFalse(serveur.sauvegarder("/api/export"))  # rien n'a changé
            self.assertEqual(fil.call_count, 1)

    def test_mise_en_ligne_par_github(self):
        """En ligne, le bouton ne construit rien ici (504 du relais) : main poussé, puis la branche deployer-dev."""
        with mock.patch.object(serveur, "CODESPACE", "essai"), mock.patch.object(serveur.threading, "Thread") as fil, \
                mock.patch.object(serveur.subprocess, "run") as run:
            self.assertEqual(serveur.construire(), {"ok": True, "en_ligne": True})
            fil.assert_called_once_with(target=serveur.deployer_dev, daemon=True)
            run.assert_not_called()
        with tempfile.TemporaryDirectory() as d, mock.patch.object(serveur, "RACINE", Path(d)), \
                mock.patch.object(serveur.subprocess, "run") as run:
            with mock.patch.object(serveur, "pousser", return_value=False):
                serveur.deployer_dev()
            run.assert_not_called()  # main refusé : dev n'avance pas
            (Path(d) / "data/admin").mkdir(parents=True)
            with mock.patch.object(serveur, "pousser", return_value=True):
                serveur.deployer_dev()
            self.assertEqual(run.call_args[0][0], ["git", "push", "-f", "-q", "origin", "HEAD:refs/heads/deployer-dev"])


if __name__ == "__main__":
    unittest.main()
