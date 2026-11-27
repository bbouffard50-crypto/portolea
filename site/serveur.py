"""Consulter le site construit sur cet ordinateur, comme il sera servi en ligne (D012).

Usage : python3 site/serveur.py   (ou double-clic sur « Ouvrir Portolea.command »)
  Sert dist/ sur http://localhost:8000 (ou le port libre suivant) et ouvre le navigateur.
  Comme Cloudflare Pages : la racine mène à /fr/, une adresse sans fichier affiche 404.html.
  Sert aussi l'admin sur /admin/ (admin/serveur.py, avec identifiant et mot de passe) ; « python3 site/serveur.py admin » l'ouvre.
"""
import functools
import importlib.util
import re
import http.server
import sys
import threading
import urllib.parse
import urllib.request
import webbrowser
from pathlib import Path

DIST = Path(__file__).resolve().parent.parent / "dist"
PORTS = (8000, 8001, *range(8005, 8010))  # 8002 à 8004 : revue des vidéos, admin, relecture des mouillages
ADMIN = []  # admin/serveur.py, chargé à la première visite de /admin/ (ses modules mettent quelques secondes à se charger)
CHARGEMENT = threading.Lock()


def admin():
    with CHARGEMENT:
        if ADMIN:
            return ADMIN[0]
        sys.path.insert(0, str(DIST.parent / "admin"))  # ses modules (medias, moderation…)
        spec = importlib.util.spec_from_file_location("admin_serveur", DIST.parent / "admin/serveur.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        ADMIN.append(module.Admin)
    return ADMIN[0]


class Pages(http.server.SimpleHTTPRequestHandler):
    def vers_admin(self):
        """Une adresse /admin/… passe à l'admin, sans le préfixe (une requête par connexion : HTTP/1.0)."""
        if not self.path.startswith("/admin/"):
            return False
        self.path = self.path[len("/admin"):]
        self.__class__ = admin()
        return True

    def do_POST(self):
        if self.vers_admin():
            return self.do_POST()
        if self.path == "/api/contact":
            return self.contact()
        self.send_error(405)

    def contact(self):
        """Imite functions/api/contact.js (mêmes contrôles, même renvoi) : le message s'affiche dans ce terminal, rien ne part."""
        champs = urllib.parse.parse_qs(self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode("utf-8", "replace"))
        texte = lambda nom, n: (champs.get(nom) or [""])[0].strip()[:n]
        email, message = texte("email", 120), texte("message", 4000)
        valide = not texte("site", 1) and re.match(r"^[^\s@]+@[^\s@]+\.[^\s@]+$", email) and len(message) >= 10
        if valide:
            print(f"Contact (local, non envoyé) — {texte('nom', 80)} <{email}>, {texte('sujet', 20)} :\n{message}\n")
        self.send_response(303)
        self.send_header("Location", "/fr/contact/#" + ("envoye" if valide else "erreur"))
        self.end_headers()

    def do_GET(self):
        if self.path.split("?")[0] == "/admin":
            self.send_response(301)
            self.send_header("Location", "/admin/")
            self.end_headers()
            return
        if self.vers_admin():
            return self.do_GET()
        if re.match(r"^/[a-z]{2}/i/[0-9a-f]{36}/?$", self.path):  # itinéraire partagé (D048), comme la réécriture de _redirects
            self.path = self.path[:3] + "/i/index.html" if (DIST / self.path[1:3] / "i/index.html").exists() else "/fr/i/index.html"
        if self.path in ("/", "/index.html"):
            self.send_response(302)
            self.send_header("Location", "/fr/")
            self.end_headers()
            return
        super().do_GET()

    def send_head(self):
        """Une plage d'octets (« Range: bytes=a-b ») reçoit 206 et ce morceau seul : la carte lit ses fonds ainsi (D069)."""
        plage = re.match(r"bytes=(\d+)-(\d*)$", self.headers.get("Range", ""))
        chemin = Path(self.translate_path(self.path))
        if not plage or not chemin.is_file():
            return super().send_head()
        taille = chemin.stat().st_size
        debut, fin = int(plage[1]), min(int(plage[2] or taille - 1), taille - 1)
        if debut > fin:
            self.send_response(416)
            self.send_header("Content-Range", f"bytes */{taille}")
            self.end_headers()
            return None
        f = chemin.open("rb")
        f.seek(debut)
        self.send_response(206)
        self.send_header("Content-Type", self.guess_type(str(chemin)))
        self.send_header("Content-Range", f"bytes {debut}-{fin}/{taille}")
        self.send_header("Content-Length", str(fin - debut + 1))
        self.end_headers()
        self.reste = fin - debut + 1
        return f

    def copyfile(self, source, sortie):
        if getattr(self, "reste", None) is None:
            return super().copyfile(source, sortie)
        sortie.write(source.read(self.reste))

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


def deja_ouvert(port):
    """Vrai si ce port sert déjà ce site avec son admin (une fenêtre de Portolea encore ouverte)."""
    try:
        with urllib.request.urlopen(f"http://localhost:{port}/admin/tokens.css", timeout=5) as r:
            return r.status == 200
    except OSError:
        return False


def lancer(chemin="/fr/"):
    if not (DIST / "fr/index.html").exists():
        raise SystemExit("Site pas encore construit : lancer d'abord python3 site/build.py")
    gestionnaire = functools.partial(Pages, directory=str(DIST))
    for port in PORTS:
        if deja_ouvert(port):
            print(f"Portolea est déjà ouvert sur http://localhost:{port}{chemin}")
            webbrowser.open(f"http://localhost:{port}{chemin}")
            return
        try:
            serveur = http.server.ThreadingHTTPServer(("127.0.0.1", port), gestionnaire)
            break
        except OSError:
            continue
    else:
        raise SystemExit("Ports 8000, 8001 et 8005 à 8009 occupés : fermez les fenêtres de Portolea déjà ouvertes")
    adresse = f"http://localhost:{port}{chemin}"
    print(f"Portolea est ouvert sur {adresse}\nFermez cette fenêtre (ou Ctrl+C) pour l'arrêter.")
    webbrowser.open(adresse)
    try:
        serveur.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    lancer("/admin/" if sys.argv[1:] == ["admin"] else "/fr/")
