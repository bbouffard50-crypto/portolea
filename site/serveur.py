"""Consulter le site construit sur cet ordinateur, comme il sera servi en ligne (D012).

Usage : python3 site/serveur.py   (ou double-clic sur « Ouvrir Nootic.command »)
  Sert dist/ sur http://localhost:8000 (ou le port libre suivant) et ouvre le navigateur.
  Comme Cloudflare Pages : la racine mène à /fr/, une adresse sans fichier affiche 404.html.
"""
import functools
import http.server
import webbrowser
from pathlib import Path

DIST = Path(__file__).resolve().parent.parent / "dist"
PORTS = (8000, 8001, *range(8005, 8010))  # 8002 à 8004 : revue des vidéos, admin, relecture des mouillages


class Pages(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path in ("/", "/index.html"):
            self.send_response(302)
            self.send_header("Location", "/fr/")
            self.end_headers()
            return
        super().do_GET()

    def list_directory(self, path):
        self.send_error(404)  # un dossier sans page (pays, île) : pas de liste de fichiers

    def send_error(self, code, message=None, explain=None):
        page = DIST / "404.html"
        if code != 404 or not page.exists():
            return super().send_error(code, message, explain)
        corps = page.read_bytes()
        self.send_response(404)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(corps)))
        self.end_headers()
        self.wfile.write(corps)

    def log_message(self, *args):
        pass  # le terminal reste lisible


def lancer():
    if not (DIST / "fr/index.html").exists():
        raise SystemExit("Site pas encore construit : lancer d'abord python3 site/build.py")
    gestionnaire = functools.partial(Pages, directory=str(DIST))
    for port in PORTS:
        try:
            serveur = http.server.ThreadingHTTPServer(("127.0.0.1", port), gestionnaire)
            break
        except OSError:
            continue
    else:
        raise SystemExit("Ports 8000, 8001 et 8005 à 8009 occupés : fermez les fenêtres de Nootic déjà ouvertes")
    adresse = f"http://localhost:{port}/fr/"
    print(f"Nootic est ouvert sur {adresse}\nFermez cette fenêtre (ou Ctrl+C) pour l'arrêter.")
    webbrowser.open(adresse)
    try:
        serveur.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    lancer()
