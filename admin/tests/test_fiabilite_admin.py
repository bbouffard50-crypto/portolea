"""python3 -m unittest discover -s admin/tests

La fiche que le fondateur vient de cocher « vérifiée aujourd'hui » est mise à jour à l'écran sans attendre le recalcul
(verifieeIci, admin.js ; en ligne le recalcul est nocturne, D142) : elle doit dire exactement ce que noter()
(etl/fiabilite.py) dira au prochain calcul, compteurs compris.
"""
import itertools
import json
import subprocess
import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

ICI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ICI.parent / "etl"))
import fiabilite  # noqa: E402

HARNAIS = r"""
const fs = require('fs');
eval(fs.readFileSync(process.argv[1], 'utf8').match(/^function verifieeIci[\s\S]*?^}/m)[0]);
const { fiches, ind, jour } = JSON.parse(fs.readFileSync(0, 'utf8'));
for (const f of fiches) verifieeIci(f, jour, ind);
console.log(JSON.stringify({ fiches, ind }));
"""
COUVERTURES = [{"port": "ok", "tourisme": "ok", "evenements": "ok"}, {"port": "", "tourisme": "ok", "evenements": "ok"},
               {"port": "mort", "tourisme": "ok", "evenements": "a_verifier"}, {"port": "absent", "tourisme": "bloque", "evenements": "absent"}]


def fiche(couv, verifiee_le, relue, attente_site, jour):
    faits = {"attente": attente_site + 1, "attente_site": attente_site, "acceptes": 0, "refuses": 0}
    note, raisons, verifiee = fiabilite.noter(couv, verifiee_le, relue, faits, jour)
    return {"note": note, "raisons": raisons, "verifiee_le": verifiee_le, "relue": relue, "verifiee": verifiee,
            "attente_site": attente_site, "enjeu": 6 + (verifiee_le is None)}


def indicateurs(fiches):
    return {"notes": {n: sum(f["note"] == n for f in fiches) for n in fiabilite.NOTES}, "verifiees": sum(f["verifiee"] for f in fiches),
            "jamais_verifiees": sum(f["verifiee_le"] is None and not f["relue"] for f in fiches)}


class FicheCochee(unittest.TestCase):
    def test_meme_resultat_que_noter(self):
        if subprocess.run(["which", "node"], capture_output=True).returncode != 0:
            self.skipTest("node absent")
        jour = date(2026, 12, 30)
        dates = [None, (jour - timedelta(days=400)).isoformat(), (jour - timedelta(days=1)).isoformat(), jour.isoformat()]
        cas = list(itertools.product(COUVERTURES, dates, (False, True), (0, 2)))
        avant = [fiche(c, v, r, a, jour) for c, v, r, a in cas]
        attendu = [fiche(c, jour.isoformat(), r, a, jour) for c, v, r, a in cas]
        sortie = subprocess.run(["node", "-e", HARNAIS, str(ICI / "admin.js")], capture_output=True, text=True, check=True,
                                input=json.dumps({"fiches": avant, "ind": indicateurs(avant), "jour": jour.isoformat()})).stdout
        obtenu = json.loads(sortie)
        self.assertEqual(obtenu["fiches"], attendu)
        self.assertEqual(obtenu["ind"], indicateurs(attendu))


if __name__ == "__main__":
    unittest.main()
