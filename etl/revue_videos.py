"""Validation des vidéos candidates des fiches automatiques (D009 : rien n'est publié sans l'accord du fondateur).

Usage : python3 etl/revue_videos.py page             télécharge les vignettes (data/raw/videos/, non versionné) et écrit
                                                     data/review/videos-revue.html (vignettes intégrées, numérotées)
        python3 etl/revue_videos.py serveur          sert la planche sur http://localhost:8002 (ou suivant) : cases « Garder » à
                                                     décocher, le bouton « Valider » enregistre le choix
        python3 etl/revue_videos.py valider 3 17 42  garde toutes les candidates sauf ces numéros, et les ajoute à
                                                     site/contenu/videos-escales.json ; relancer ensuite site/build.py
Même principe que etl/revue_photos.py : une escale déjà validée n'est plus proposée, les numéros restent stables.
"""
import base64
import html
import http.server
import io
import json
import re
import subprocess
import sys
from pathlib import Path

from PIL import Image

RACINE = Path(__file__).resolve().parent.parent
CANDIDATS = RACINE / "data/review/videos-candidats.json"
VIGNETTES = RACINE / "data/raw/videos"  # lues aussi par site/page_lieu.py pour les aperçus autonomes
PAGE = RACINE / "data/review/videos-revue.html"
VALIDEES = RACINE / "site/contenu/videos-escales.json"
EN_TETE = ('<header>\n    <h1>Vidéos des escales à valider</h1>\n    <p class="consigne">{{total}} vidéos YouTube publiées depuis 2023, '
           "dont le titre cite l'escale. Elles ne seront publiées qu'après votre accord. <strong>Décochez « Garder » sous les "
           "vidéos à écarter</strong> (hors sujet, publicité, autre lieu du même nom), puis cliquez sur « Valider mon choix » "
           "en bas de la page.</p>\n  </header>")
CHOIX = """<style>
  li:has(input:not(:checked)) img { opacity: .3 }
  .garder { grid-column: 2; display: flex; gap: 6px; align-items: center; font-weight: 600; cursor: pointer }
  .garder input { width: 18px; height: 18px; accent-color: var(--large) }
  .barre { position: sticky; bottom: 0; display: flex; gap: 16px; align-items: center; flex-wrap: wrap; padding: 12px 16px;
    background: var(--surface); border: 1px solid var(--trait); border-radius: 8px; box-shadow: 0 -2px 12px rgb(0 0 0 / .08) }
  .barre button { font: 600 16px var(--texte); padding: 10px 18px; border: 0; border-radius: 6px; background: var(--large);
    color: var(--surface); cursor: pointer }
  .barre button:disabled { opacity: .5; cursor: default }
</style>
<div class="barre"><button type="button" id="valider">Valider mon choix</button><span id="etat" aria-live="polite"></span></div>
<script>
  const cases = [...document.querySelectorAll('.garder input')], etat = document.getElementById('etat');
  const compter = () => { const n = cases.filter(c => !c.checked).length;
    etat.textContent = `${cases.length - n} gardées, ${n} écartées`; };
  cases.forEach(c => c.addEventListener('change', compter)); compter();
  document.getElementById('valider').addEventListener('click', async e => {
    e.target.disabled = true; etat.textContent = 'Enregistrement…';
    try {
      const r = await fetch('/valider', { method: 'POST', body: JSON.stringify(cases.filter(c => !c.checked).map(c => +c.value)) });
      etat.textContent = await r.text();
    } catch { etat.textContent = 'Le serveur ne répond pas : relancer python3 etl/revue_videos.py serveur'; e.target.disabled = false; }
  });
</script>"""
PORT = 8002


def numerotees():
    """[(numéro, clé du lieu, escale, vidéo)] dans l'ordre des fiches."""
    tout = json.loads(CANDIDATS.read_text(encoding="utf-8"))
    deja = json.loads(VALIDEES.read_text(encoding="utf-8")) if VALIDEES.exists() else {}
    res = []
    for cle, escale in sorted(tout.items(), key=lambda x: x[1]["fiche"]):
        if cle in deja:
            continue
        for video in escale["videos"]:
            res.append((len(res) + 1, cle, escale, video))
    return res


def vignette(video):
    """Vignette servie par YouTube, gardée une fois en local, réduite à 240 px et intégrée en data URI."""
    fichier = VIGNETTES / f"{video['id']}.jpg"
    if not fichier.exists():
        VIGNETTES.mkdir(parents=True, exist_ok=True)
        subprocess.run(["curl", "-sSf", "-m", "30", "-o", str(fichier), f"https://i.ytimg.com/vi/{video['id']}/hqdefault.jpg"],
                       check=True)
    image = Image.open(fichier).convert("RGB")
    image.thumbnail((240, 240))
    tampon = io.BytesIO()
    image.save(tampon, "JPEG", quality=70)
    return "data:image/jpeg;base64," + base64.b64encode(tampon.getvalue()).decode()


def page(choix=False):
    """La planche ; `choix` : avec les cases et le bouton, pour le serveur local."""
    e = html.escape
    liste = numerotees()
    blocs, courant = [], None
    for numero, _, escale, video in liste:
        if escale["fiche"] != courant:
            if courant:
                blocs.append("</ul></section>")
            courant = escale["fiche"]
            blocs.append(f'<section><h2>{e(escale["nom"])}</h2><p class="lieu">{e(courant)}</p><ul>')
        blocs.append(f'<li><figure><img src="{vignette(video)}" alt="" width="240"><figcaption><b>{numero}</b>'
                     f'<span>{e(video["titre"])}</span><small>{e(video["chaine"])} · {video["date"]} · '
                     f'{video["duree"] // 60}:{video["duree"] % 60:02d} · '
                     f'<a href="https://www.youtube.com/watch?v={video["id"]}">YouTube</a></small><label class="garder">'
                     f'<input type="checkbox" value="{numero}" checked> Garder</label></figcaption></figure></li>')
    if courant:
        blocs.append("</ul></section>")
    gabarit = (RACINE / "etl/revue_photos.html").read_text(encoding="utf-8")
    gabarit = re.sub(r"<header>.*?</header>", lambda _: EN_TETE, gabarit, flags=re.S)
    gabarit = gabarit.replace("<title>Photos des escales à valider", "<title>Vidéos des escales à valider")
    if choix:
        blocs.append(CHOIX if liste else "<p>Toutes les vidéos proposées ont été validées.</p>")
    contenu = gabarit.replace("{{total}}", str(len(liste))).replace("{{blocs}}", "".join(blocs))
    if choix:
        return contenu
    PAGE.write_text(contenu, encoding="utf-8")
    print(f"{PAGE.relative_to(RACINE)} : {len(liste)} vidéos, {PAGE.stat().st_size / 1e6:.1f} Mo")


def valider(ecartees):
    res = json.loads(VALIDEES.read_text(encoding="utf-8")) if VALIDEES.exists() else {}
    for numero, cle, _, video in numerotees():
        res.setdefault(cle, [])  # escale vue, même si toutes ses vidéos sont écartées : elle n'est plus proposée
        if numero not in ecartees:
            res[cle].append(video)
    VALIDEES.write_text(json.dumps(res, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    bilan = f"{sum(len(v) for v in res.values())} vidéos validées pour {len(res)} escales"
    print(bilan)
    return bilan


class Planche(http.server.BaseHTTPRequestHandler):
    def repondre(self, texte, type_):
        corps = texte.encode()
        self.send_response(200)
        self.send_header("Content-Type", f"{type_}; charset=utf-8")
        self.send_header("Content-Length", str(len(corps)))
        self.end_headers()
        self.wfile.write(corps)

    def do_GET(self):
        self.repondre(page(choix=True), "text/html")

    def do_POST(self):
        ecartees = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.repondre(f"Enregistré : {valider({int(n) for n in ecartees})}. Vous pouvez fermer la page.", "text/plain")


def serveur():
    for port in range(PORT, PORT + 10):  # premier port libre : d'autres serveurs locaux tournent souvent
        try:
            service = http.server.HTTPServer(("127.0.0.1", port), Planche)
        except OSError:
            continue
        print(f"Planche des vidéos : http://localhost:{port}", flush=True)
        service.serve_forever()


if __name__ == "__main__":
    {"page": page, "serveur": serveur}.get(sys.argv[1], lambda: valider({int(n) for n in sys.argv[2:]}))()
