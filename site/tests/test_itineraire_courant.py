"""Courants généraux par zone dans l'itinéraire (D123) : zones validées seulement (itineraire_donnees.courants), conseil de
cap de l'étape qui traverse un canal (itineraire.js : dérive vers l'ouest dans le canal de la Guadeloupe → viser plus à l'est)."""
import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent))
import donnees  # noqa: E402
import itineraire_donnees  # noqa: E402

HARNAIS = r"""
const fs = require('fs'), [D, dossier] = JSON.parse(fs.readFileSync(0, 'utf8'));
global.window = {portolea: {}};
eval(fs.readFileSync(dossier + '/maree.js', 'utf8'));
eval(fs.readFileSync(dossier + '/itineraire.js', 'utf8'));
const k = n => D.lieux.find(l => l.n.startsWith(n)).k;
const conseils = d => {
  const p = window.portolea.itineraire.creer(d).programme({depart: k('Deshaies : baie'), debut: '2027-02-06', fin: '2027-02-13',
    bateau: {type: 'mono', longueur: 12, tirant: 1.8}, heureDepart: '09:00', visiter: [k('Falmouth Harbour')]});
  return p.erreur ? [p.erreur] : p.jours.filter(f => f.etape && f.etape.courant).map(f => f.etape.courant);
};
const sans = conseils(D);
D.courants = D.toutes;
const iroise = window.portolea.itineraire.creer(D).programme({depart: k('Camaret'), debut: '2027-07-03', fin: '2027-07-10',
  bateau: {type: 'mono', longueur: 12, tirant: 1.8}, heureDepart: '09:00', visiter: [k('Brest')]});
console.log(JSON.stringify({sans: sans, avec: conseils(D), iroise: iroise.erreur ? [iroise.erreur] : [].concat(...iroise.jours.map(f => (f.etape && f.etape.avisCourant) || []))}));
"""


class Donnees(unittest.TestCase):
    def test_zones_validees_seulement(self):
        toutes = itineraire_donnees.courants(toutes=True)
        self.assertGreaterEqual(len(toutes), 17)
        ids = [z[0] for z in toutes]
        self.assertLess(ids.index("canal-guadeloupe"), ids.index("caraibes"))  # le fond de la mer des Caraïbes après les canaux
        for z in toutes:
            ident, vers, nd, lo0, la0, lo1, la1, nom, genre, maxi, m0, m1 = z
            self.assertTrue(0 <= vers < 360 and lo0 < lo1 and la0 < la1 and nom and genre in "gmv" and 0 <= m0 <= 12 and 0 <= m1 <= 12, z)
            self.assertTrue(0 < nd <= 4.5 if genre == "g" else nd == 0, z)  # marée et variable : conseil seul, sans vitesse
        brut = json.loads(itineraire_donnees.COURANTS.read_text(encoding="utf-8"))["zones"]
        self.assertEqual([z[0] for z in itineraire_donnees.courants()], [z["id"] for z in brut if z.get("valide")])
        self.assertTrue(all(z["source"] for z in brut))


@unittest.skipUnless(shutil.which("node"), "node absent")
class Moteur(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        D, _ = itineraire_donnees.construire(donnees.charger())
        D["courants"], D["toutes"] = [], itineraire_donnees.courants(toutes=True)
        entree = json.dumps([D, str(ICI.parent / "assets")])
        cls.R = json.loads(subprocess.run(["node", "-e", HARNAIS], input=entree, capture_output=True, text=True, check=True).stdout)

    def test_sans_zone_pas_de_conseil(self):
        self.assertEqual(self.R["sans"], [])

    def test_canal_de_la_guadeloupe(self):
        canal = [c for c in self.R["avec"] if c["zone"] == "canal-guadeloupe"]
        self.assertTrue(canal, self.R["avec"])
        for c in canal:
            self.assertEqual(c["vers"], 280)
            self.assertTrue(45 <= c["cote"] <= 135, c)  # route nord-sud, courant vers l'ouest : viser plus à l'est
            self.assertTrue(c["derive"] >= 1.5 and c["angle"] >= 3, c)

    def test_courant_de_maree_en_conseil(self):
        self.assertIn({"zone": "iroise", "nom": "en mer d'Iroise", "type": "m", "max": 4}, self.R["iroise"])


if __name__ == "__main__":
    unittest.main()
