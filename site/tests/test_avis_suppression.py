"""Recette du 14/12/2026, B6 : supprimer son avis laissait ses photos en base (avis_id NULL, « en relecture »), dans le stockage
et dans l'export RGPD, sans moyen de les retirer (« Mes photos » n'a pas de bouton). Supprimer l'avis retire aussi les photos
envoyées avec lui : fichiers du stockage, puis lignes `photos`, puis l'avis.
Recette du 22/12 : le DELETE par fichier partait avec un en-tête JSON sans corps, refusé par le stockage (400) et avalé ;
un seul DELETE du bucket avec la liste des chemins en corps JSON (comme supabase-js `remove`).
"""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

AVIS_JS = (Path(__file__).resolve().parent.parent / "assets/avis.js").read_text(encoding="utf-8")


def fonction(nom):
    debut = AVIS_JS.index("\n  function " + nom + "(") + 1
    profondeur, i = 0, AVIS_JS.index("{", debut)
    while True:
        profondeur += {"{": 1, "}": -1}.get(AVIS_JS[i], 0)
        if profondeur == 0:
            return AVIS_JS[debut:i + 1]
        i += 1


HARNAIS = """
var appels = [], messages = [], fin;
var window = { confirm: function (m) { messages.push(m); return true; } };
function T(s) { return s; }
function dire(m) { messages.push(m); } function erreur(m) { messages.push('erreur ' + m); } function traduire(e) { return e.message; }
function fermer() {} function marquerOuvreurs() { fin(); }
var uid = 'u1', existant = { id: 7 };
var sb = { api: function (url, o) {
  appels.push(((o && o.method) || 'GET') + ' ' + url + (o && o.corps !== undefined ? ' ' + JSON.stringify(o.corps) : ''));
  if (/^\\/rest\\/v1\\/photos\\?select=/.test(url)) return Promise.resolve(PHOTOS);
  return Promise.resolve(null);
} };
%s
new Promise(function (r) { fin = r; supprimer(); }).then(function () {
  console.log(JSON.stringify({ appels: appels, messages: messages, existant: existant }));
});
"""


def jouer(photos):
    code = "var PHOTOS = " + json.dumps(photos) + ";\n" + HARNAIS % fonction("supprimer")
    return json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True, timeout=30).stdout)


@unittest.skipUnless(shutil.which("node"), "node absent")
class SuppressionAvis(unittest.TestCase):
    def test_les_photos_de_l_avis_partent_avec_lui(self):
        r = jouer([{"id": 3, "chemin": "u1/a.webp"}, {"id": 4, "chemin": "u1/b.webp"}])
        self.assertEqual(r["appels"], [
            "GET /rest/v1/photos?select=id,chemin&avis_id=eq.7&membre_id=eq.u1",
            'DELETE /storage/v1/object/photos {"prefixes":["u1/a.webp","u1/b.webp"]}',  # recette 22/12 : un seul appel, avec corps
            "DELETE /rest/v1/photos?avis_id=eq.7&membre_id=eq.u1",
            "DELETE /rest/v1/avis?id=eq.7",
        ])
        self.assertIsNone(r["existant"])
        self.assertIn("Avis supprimé.", r["messages"])

    def test_sans_photo_seul_l_avis_est_supprime(self):
        r = jouer([])
        self.assertEqual(r["appels"], ["GET /rest/v1/photos?select=id,chemin&avis_id=eq.7&membre_id=eq.u1",
                                       "DELETE /rest/v1/avis?id=eq.7"])

    def test_la_confirmation_ne_promet_plus_que_les_photos_restent(self):
        self.assertNotIn("Les photos jointes restent", AVIS_JS)
        self.assertIn("photos", jouer([])["messages"][0])


if __name__ == "__main__":
    unittest.main()
