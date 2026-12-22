"""D135 : ce que les annuaires PWA et Taginfo exigent. Manifest (description anglaise, captures, catégories), taginfo.json
(format Taginfo Projects, chaque clé des requêtes Overpass de l'ETL), service worker (fichiers statiques seuls, page hors
ligne, enregistré depuis site.js sans casser les harnais Node). Sans construction du site ; Chrome sans écran si présent."""
import http.server
import json
import os
import re
import shutil
import socketserver
import struct
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

ICI = Path(__file__).resolve().parent.parent
RACINE = ICI.parent
ASSETS = ICI / "assets"
sys.path.insert(0, str(ICI))
import taginfo  # noqa: E402

SW = (ASSETS / "sw.js").read_text(encoding="utf-8")
NOYAU = (ASSETS / "site.js").read_text(encoding="utf-8")
ETL_OVERPASS = ["completer_web", "escales_osm", "georef_osm", "points_osm", "plan_port", "reglementation", "sources_reference"]


def taille_png(chemin):
    tete = chemin.read_bytes()[:24]
    assert tete[:8] == b"\x89PNG\r\n\x1a\n", chemin
    return struct.unpack(">II", tete[16:24])


def chrome():
    for c in (os.environ.get("CHROME", ""), "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
              shutil.which("google-chrome") or "", shutil.which("chromium") or ""):
        if c and Path(c).exists():
            return c
    return ""


class Manifest(unittest.TestCase):
    def setUp(self):
        self.m = json.loads((ASSETS / "marque/manifest.webmanifest").read_text(encoding="utf-8"))

    def test_description_anglaise_et_categories(self):
        self.assertIn("anchorages, harbours and marinas", self.m["description"])
        self.assertTrue(self.m["categories"])
        self.assertEqual(self.m["display"], "standalone")

    def test_captures_reelles(self):
        captures = self.m["screenshots"]
        self.assertEqual({c["form_factor"] for c in captures}, {"narrow", "wide"})
        for c in captures:
            fichier = ICI / c["src"].lstrip("/")
            self.assertTrue(fichier.exists(), c["src"])
            self.assertEqual("x".join(map(str, taille_png(fichier))), c["sizes"], c["src"])
            self.assertEqual(c["type"], "image/png")
            self.assertTrue(c["label"])


class Taginfo(unittest.TestCase):
    def setUp(self):
        self.d = json.loads(taginfo.document("https://portolea.com"))

    def test_format_taginfo_projects(self):
        self.assertEqual(self.d["data_format"], 1)
        self.assertEqual(self.d["data_url"], "https://portolea.com/taginfo.json")
        self.assertRegex(self.d["data_updated"], r"^\d{8}T\d{6}Z$")
        for champ in ("name", "description", "project_url", "contact_name", "contact_email"):
            self.assertTrue(self.d["project"][champ], champ)
        self.assertGreater(len(self.d["tags"]), 50)
        for t in self.d["tags"]:
            self.assertTrue(t["key"] and t["description"], t)
            self.assertTrue(set(t["object_types"]) <= {"node", "way", "area", "relation"})
        self.assertEqual(len({(t["key"], t.get("value")) for t in self.d["tags"]}), len(self.d["tags"]), "doublon")

    def test_chaque_cle_overpass_de_l_etl(self):
        """Toute clé filtrée dans une requête Overpass de l'ETL est déclarée."""
        cles = set()
        for nom in ETL_OVERPASS:
            src = (RACINE / "etl" / f"{nom}.py").read_text(encoding="utf-8")
            for ligne in src.splitlines():  # les filtres Overpass : nwr["clé"…] ou chaînes '["clé"…]' ; pas les accès aux dictionnaires
                if "nwr" in ligne or "'[\"" in ligne:
                    cles |= set(re.findall(r'\["([a-z_:]+)"[\]=~!]', ligne)) | set(re.findall(r"nwr\[([a-z_:]+)=", ligne))
        self.assertGreater(len(cles), 10)
        declarees = {t["key"] for t in self.d["tags"]}
        self.assertEqual(cles - declarees, set())

    def test_construit_a_la_racine(self):
        src = (ICI / "build.py").read_text(encoding="utf-8")
        self.assertIn('fichiers["taginfo.json"] = taginfo.document(SITE_URL)', src)
        self.assertIn('fichiers["sw.js"]', src)
        self.assertIn('fichiers["hors-ligne/index.html"]', src)


@unittest.skipUnless(shutil.which("node"), "node absent")
class ServiceWorker(unittest.TestCase):
    HARNAIS = """
const source = require('fs').readFileSync(0, 'utf8');
const ecouteurs = {}; const journal = {caches: [], supprimes: []};
global.self = { addEventListener: (n, f) => { ecouteurs[n] = f; }, location: { origin: 'https://portolea.com' },
                skipWaiting: () => Promise.resolve(), clients: { claim: () => Promise.resolve() } };
const depot = {};
global.caches = { open: () => Promise.resolve({ add: u => { journal.precache = u; return Promise.resolve(); }, put: (r, v) => { depot[r.url] = v; } }),
                  match: r => Promise.resolve(depot[new URL(typeof r === 'string' ? r : r.url, 'https://portolea.com').href]),
                  keys: () => Promise.resolve(['portolea-vieux', 'portolea-' + VERSION_ATTENDUE]), delete: k => { journal.supprimes.push(k); return Promise.resolve(true); } };
global.fetch = r => r.url.includes('coupe') ? Promise.reject(new Error('hors ligne'))
  : Promise.resolve({ ok: true, type: 'basic', url: r.url, clone() { return 'copie:' + r.url; } });
eval(source);
const essais = JSON.parse(process.argv[1]);
(async () => {
  await ecouteurs.install({ waitUntil: p => p });
  await ecouteurs.activate({ waitUntil: p => p });
  depot['https://portolea.com/hors-ligne/'] = 'page hors ligne';
  const resultats = {};
  for (const e of essais) {
    let promesse = null;
    ecouteurs.fetch({ request: { url: e.url, method: e.method || 'GET', mode: e.mode || 'no-cors' }, respondWith: p => { promesse = p; } });
    resultats[e.nom] = promesse ? await promesse : 'reseau';
  }
  await new Promise(r => setTimeout(r, 5));
  console.log(JSON.stringify({ ...journal, resultats, depot: Object.keys(depot) }));
})();
"""

    def executer(self, essais, version="abc12345"):
        harnais = self.HARNAIS.replace("VERSION_ATTENDUE", json.dumps(version))
        r = subprocess.run(["node", "-e", harnais, json.dumps(essais)], input=SW.replace("__VERSION__", version),
                           capture_output=True, text=True, check=True)
        return json.loads(r.stdout)

    def test_statiques_en_cache_le_reste_au_reseau(self):
        s = self.executer([
            {"nom": "feuille", "url": "https://portolea.com/assets/site.css?v=abc12345"},
            {"nom": "script", "url": "https://portolea.com/assets/lieu.js?v=abc12345"},
            {"nom": "police", "url": "https://portolea.com/assets/polices/commissioner-latin.woff2"},
            {"nom": "icone", "url": "https://portolea.com/assets/marque/icone-192.png"},
            {"nom": "carte_lib", "url": "https://portolea.com/assets/vendor/maplibre-gl@5.0.0/maplibre-gl.js"},
            {"nom": "script_sans_version", "url": "https://portolea.com/assets/lieu.js"},
            {"nom": "photo", "url": "https://portolea.com/assets/photos/x-480.webp"},
            {"nom": "fond", "url": "https://portolea.com/assets/carte/monde.pmtiles"},
            {"nom": "meteo", "url": "https://portolea.com/meteo/martinique.json"},
            {"nom": "api", "url": "https://portolea.com/api/videos"},
            {"nom": "tesseract", "url": "https://portolea.com/assets/vendor/tesseract/worker.min.js"},
            {"nom": "page_par_script", "url": "https://portolea.com/fr/martinique/"},
            {"nom": "ailleurs", "url": "https://x.supabase.co/rest/v1/profils"},
            {"nom": "envoi", "url": "https://portolea.com/assets/site.css?v=abc12345", "method": "POST"},
        ])
        self.assertEqual(s["precache"], "/hors-ligne/")
        self.assertEqual(s["supprimes"], ["portolea-vieux"])  # l'ancien cache part, le courant reste
        for nom in ("feuille", "script", "police", "icone", "carte_lib"):
            self.assertEqual(s["resultats"][nom]["ok"], True, nom)
        for nom in ("script_sans_version", "photo", "fond", "meteo", "api", "tesseract", "page_par_script", "ailleurs", "envoi"):
            self.assertEqual(s["resultats"][nom], "reseau", nom)
        self.assertEqual(sorted(u.split("/assets/")[1] for u in s["depot"] if "/assets/" in u),
                         ["lieu.js?v=abc12345", "marque/icone-192.png", "polices/commissioner-latin.woff2", "site.css?v=abc12345", "vendor/maplibre-gl@5.0.0/maplibre-gl.js"])

    def test_page_hors_ligne_quand_le_reseau_coupe(self):
        s = self.executer([{"nom": "page", "url": "https://portolea.com/fr/martinique/?coupe", "mode": "navigate"},
                           {"nom": "page_ok", "url": "https://portolea.com/fr/", "mode": "navigate"}])
        self.assertEqual(s["resultats"]["page"], "page hors ligne")
        self.assertEqual(s["resultats"]["page_ok"]["url"], "https://portolea.com/fr/")
        self.assertNotIn("https://portolea.com/fr/", s["depot"])  # une page n'entre jamais dans le cache

    def test_version_du_build(self):
        self.assertIn("var VERSION = '__VERSION__';", SW)
        self.assertNotIn("<script", (ICI / "pages/hors-ligne.html").read_text(encoding="utf-8"))  # page sobre, sans script (CSP)

    def test_site_js_enregistre_derriere_une_garde(self):
        """Le harnais Node des autres tests (document factice, pas de location) ne doit rien enregistrer ni planter ;
        un navigateur enregistre /sw.js au chargement."""
        base = ("const source = require('fs').readFileSync(0, 'utf8');"
                "global.document = {documentElement: {lang: 'fr'}, querySelector: () => null, getElementById: () => null, querySelectorAll: () => []};"
                "global.localStorage = {getItem: () => null, setItem: () => {}, removeItem: () => {}};")
        sans = base + "global.window = {alert: () => {}}; eval(source); console.log('ok');"
        r = subprocess.run(["node", "-e", sans], input=NOYAU, capture_output=True, text=True, check=True)
        self.assertEqual(r.stdout.strip(), "ok")
        avec = (base + "const ev = {}; global.window = {addEventListener: (n, f) => { ev[n] = f; }};"
                "global.location = {protocol: 'https:', pathname: '/fr/'}; const enregistre = [];"
                "Object.defineProperty(global, 'navigator', {value: {serviceWorker: {register: u => { enregistre.push(u); return Promise.resolve(); }}}});"
                "eval(source); ev.load(); console.log(JSON.stringify(enregistre));")
        r = subprocess.run(["node", "-e", avec], input=NOYAU, capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(r.stdout), ["/sw.js"])


@unittest.skipUnless(chrome(), "Chrome absent (variable CHROME)")
class Racine(unittest.TestCase):
    """La page racine (choix de langue, i18n.racine) : déclarable aux annuaires PWA, et mondiale comme le reste du site."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(RACINE / "etl"))
        import i18n
        cls.page = i18n.racine("https://portolea.example", {"/fr/", "/en/"})

    def test_manifest_et_worker(self):
        self.assertIn('<link rel="manifest" href="/assets/marque/manifest.webmanifest">', self.page)
        scripts = re.findall(r"<script>(.*?)</script>", self.page, re.S)  # la même expression que build.securite() : haché dans la CSP
        self.assertEqual(len(scripts), 1)
        self.assertIn("navigator.serviceWorker.register('/sw.js')", scripts[0])
        self.assertIn("'serviceWorker' in navigator", scripts[0])
        self.assertNotIn("site.js", self.page)

    def test_mondiale(self):
        for mot in ("Caribbean", "Antilles", "Miami", "Venezuela"):
            self.assertNotIn(mot, self.page)
        self.assertIn("<title>Portolea — cruising guide: anchorages, ports and marinas</title>", self.page)
        self.assertIn('hreflang="x-default" href="https://portolea.example/"', self.page)


class ChromeSansEcran(unittest.TestCase):
    def test_enregistre_sans_erreur(self):
        """Une page qui charge site.js enregistre /sw.js ; le worker s'active (navigator.serviceWorker.ready) et sert
        /hors-ligne/ depuis son cache."""
        with tempfile.TemporaryDirectory() as d:
            racine = Path(d) / "site"
            (racine / "assets").mkdir(parents=True)
            (racine / "hors-ligne").mkdir()
            shutil.copy(ASSETS / "site.js", racine / "assets/site.js")
            (racine / "sw.js").write_text(SW.replace("__VERSION__", "test1234"), encoding="utf-8")
            (racine / "hors-ligne/index.html").write_text((ICI / "pages/hors-ligne.html").read_text(encoding="utf-8"), encoding="utf-8")
            (racine / "index.html").write_text(
                '<!doctype html><html lang="fr"><head><meta charset="utf-8"><title>attente</title></head><body>'
                '<script type="application/json" id="textes">{}</script><script src="/assets/site.js"></script>'
                "<script>navigator.serviceWorker.ready.then(function (r) { return caches.match('/hors-ligne/'); })"
                ".then(function (p) { return p ? p.text() : ''; }).then(function (t) { document.title = 'SW:' + (t.indexOf('hors ligne') > 0 ? 'ok' : 'cache vide'); })"
                ".catch(function (e) { document.title = 'SW:erreur ' + e; });</script></body></html>", encoding="utf-8")
            gestionnaire = lambda *a, **k: http.server.SimpleHTTPRequestHandler(*a, directory=str(racine), **k)  # noqa: E731
            with socketserver.TCPServer(("127.0.0.1", 0), gestionnaire) as serveur:
                serveur.allow_reuse_address = True
                threading.Thread(target=serveur.serve_forever, daemon=True).start()
                url = f"http://127.0.0.1:{serveur.server_address[1]}/"
                r = subprocess.run(["node", str(ICI / "tests/chrome_titre.mjs"), chrome(), url, "SW:"], capture_output=True, text=True, timeout=120)
                serveur.shutdown()
        self.assertEqual(r.stdout.strip(), "SW:ok", r.stderr[-800:])


if __name__ == "__main__":
    unittest.main()
