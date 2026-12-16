"""Marées dans l'itinéraire (D118) : faits de marée des escales (itineraire_donnees.maree_escale), mouillages qui assèchent
écartés sauf bateau qui peut s'échouer, passage d'une écluse dans sa fenêtre autour de la pleine mer (itineraire.js + maree.js)."""
import json
import shutil
import subprocess
import sys
import unittest
from datetime import datetime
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
const M = window.portolea.itineraire.creer(D), k = n => D.lieux.find(l => l.n === n).k, nom = c => D.lieux.find(l => l.k === c).n;
const demande = x => ({depart: k('Concarneau'), debut: '2027-07-03', fin: '2027-07-10', bateau: {type: 'mono', longueur: 11, tirant: 1.8},
                       heureDepart: '11:00', ...x});
const escales = p => p.erreur ? [p.erreur] : p.jours.map(f => nom(f.vers));
const palais = M.programme(demande({visiter: [k('Le Palais')]}));
D.lieux.find(l => l.n === 'Sauzon').as = 'oui';
const M2 = window.portolea.itineraire.creer(D);
console.log(JSON.stringify({
  marees: palais.erreur ? [] : palais.jours.filter(f => (f.marees || []).length).map(f => ({arrivee: f.arriveeLocal, depart: f.departLocal, m: f.marees})),
  sansEchouage: escales(M2.programme(demande({visiter: [k('Sauzon')]}))),
  avecEchouage: escales(M2.programme(demande({visiter: [k('Sauzon')], echouage: true}))),
}));
"""


def minutes(hhmm):
    t = datetime.strptime(hhmm, "%H:%M")
    return t.hour * 60 + t.minute


class Donnees(unittest.TestCase):
    def test_faits_de_maree(self):
        self.assertEqual(itineraire_donnees.maree_escale({"assechement": "oui", "acces_maree": "ecluse", "acces_fenetre": "1,5", "courant": "oui"}),
                         {"as": "oui", "ac": ["ecluse", 1.5], "co": 1})
        self.assertEqual(itineraire_donnees.maree_escale({"assechement": "non", "acces_maree": "non", "courant": "non"}), {})
        self.assertEqual(itineraire_donnees.maree_escale({"acces_maree": "seuil"}), {"ac": ["seuil", 0]})
        self.assertEqual(itineraire_donnees.maree_escale(None), {})


@unittest.skipUnless(shutil.which("node"), "node absent")
class Moteur(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.D, _ = itineraire_donnees.construire(donnees.charger())
        entree = json.dumps([cls.D, str(ICI.parent / "assets")])
        cls.R = json.loads(subprocess.run(["node", "-e", HARNAIS], input=entree, capture_output=True, text=True, check=True).stdout)

    def test_donnees_des_escales(self):
        palais = next(e for e in self.D["lieux"] if e["n"] == "Le Palais")
        self.assertEqual(palais["ac"], ["ecluse", 1.5])
        self.assertEqual(len(palais["mc"]["c"]), 17)  # constantes EOT20 : le moteur calcule les pleines mers
        self.assertTrue(all("mc" not in e for e in self.D["lieux"] if not e.get("ac", [0, 0])[1]))

    def test_ecluse_franchie_dans_sa_fenetre(self):
        passages = [(j, m) for j in self.R["marees"] for m in j["m"]]
        self.assertEqual({m["sens"] for _, m in passages}, {"entree", "sortie"})
        for j, m in passages:
            self.assertEqual((minutes(m["fin"]) - minutes(m["debut"])) % 1440, 180, m)  # PM ± 1 h 30
            heure = j["arrivee"] if m["sens"] == "entree" else j["depart"]
            self.assertTrue(minutes(m["debut"]) <= minutes(heure) <= minutes(m["fin"]), (heure, m))

    def test_mouillage_qui_asseche(self):
        self.assertNotIn("Sauzon", self.R["sansEchouage"])
        self.assertIn("Sauzon", self.R["avecEchouage"])


if __name__ == "__main__":
    unittest.main()
