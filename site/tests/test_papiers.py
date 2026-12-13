"""python3 -m unittest discover -s site/tests

Bateau et équipage (D099) : l'onglet dit que les papiers restent sur l'appareil, le script ne parle à aucun serveur, lit la
bande MRZ (spécimens OACI 9303) et écrit un .xlsx que SailClear peut importer (onglet « Individuals », entêtes de son modèle).
"""
import io
import json
import re
import shutil
import subprocess
import sys
import unittest
import zipfile
from pathlib import Path
from xml.etree import ElementTree

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent))
import page_papiers  # noqa: E402

SCRIPT = ICI.parent / "assets/papiers.js"
TD3 = "P<FRAERIKSSON<<ANNA<MARIA<<<<<<<<<<<<<<<<<<<\nL898902C36FRA7408122F1204159ZE184226B<<<<<10"
TD1 = "I<FRAD231458907<<<<<<<<<<<<<<<\n7408122F1204159FRA<<<<<<<<<<<6\nERIKSSON<<ANNA<MARIA<<<<<<<<<<"


def node(code):
    sortie = subprocess.run(["node", "-e", f"const P = require({json.dumps(str(SCRIPT))});\n{code}"], capture_output=True, check=True)
    return sortie.stdout


class Onglet(unittest.TestCase):
    def test_rassure_et_identifiants(self):
        html = page_papiers.panneau()
        self.assertIn("Vos papiers restent sur cet appareil.", html)
        self.assertIn("Portolea ne les reçoit jamais", html)
        ids = re.findall(r'\sid="([^"]+)"', html)
        self.assertEqual(len(ids), len(set(ids)))
        for i in ids:  # chaque champ a son étiquette
            self.assertTrue(f'for="{i}"' in html or i.endswith("-aide"), i)

    def test_aucun_serveur(self):
        js = SCRIPT.read_text(encoding="utf-8")
        self.assertNotRegex(js, r"fetch\(|XMLHttpRequest|sendBeacon|supabase|WebSocket")
        self.assertIn("localStorage", js)


@unittest.skipUnless(shutil.which("node"), "node absent")
class Script(unittest.TestCase):
    def test_mrz_passeport(self):
        r = json.loads(node(f"console.log(JSON.stringify(P.lireMrz({json.dumps(TD3)})))"))
        self.assertEqual(r["doutes"], [])
        self.assertEqual(r["personne"], {"document": "passeport", "numero": "L898902C3", "pays_emission": "FR", "nationalite": "FR",
                                         "naissance": "1974-08-12", "expiration": "2012-04-15", "sexe": "F", "nom": "ERIKSSON",
                                         "prenom": "ANNA", "autres_prenoms": "MARIA"})

    def test_mrz_carte_et_erreurs(self):
        r = json.loads(node(f"console.log(JSON.stringify(P.lireMrz({json.dumps(TD1)})))"))
        self.assertEqual((r["personne"]["document"], r["personne"]["numero"], r["doutes"]), ("identite", "D23145890", []))
        abime = TD3.replace("7408122F", "7408182F")  # un chiffre mal lu
        r = json.loads(node(f"console.log(JSON.stringify(P.lireMrz({json.dumps(abime)})))"))
        self.assertEqual(r["doutes"], ["date de naissance"])
        self.assertIn("erreur", json.loads(node("console.log(JSON.stringify(P.lireMrz('n importe quoi')))")))
        mal_lu = TD3.replace("P<FRAERIKSSON", "P<FPRERIKSSON")  # code pays sans clé de contrôle, mal lu
        r = json.loads(node(f"console.log(JSON.stringify(P.lireMrz({json.dumps(mal_lu)})))"))
        self.assertEqual(r["doutes"], ["pays de délivrance"])

    def test_fichier_sailclear(self):
        equipage = [{"prenom": "Anna", "autres_prenoms": "Maria", "nom": "Eriksson", "sexe": "F", "nationalite": "FR", "naissance": "1974-08-12",
                     "pays_naissance": "SE", "document": "passeport", "numero": "L898902C3", "pays_emission": "FR", "expiration": "2030-04-15",
                     "role": "capitaine", "etat_civil": "marie"},
                    {"prenom": "Jo & <Léa>", "nom": "Martin", "role": "passager"}]
        octets = node(f"process.stdout.write(Buffer.from(P.xlsx('Individuals', P.lignesSailClear({json.dumps(equipage)}))))")
        z = zipfile.ZipFile(io.BytesIO(octets))
        self.assertIsNone(z.testzip())  # sommes CRC justes
        ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
        classeur = ElementTree.fromstring(z.read("xl/workbook.xml"))
        self.assertEqual(classeur.find("m:sheets/m:sheet", ns).get("name"), "Individuals")
        lignes = [[t.text or "" for t in row.iter(f"{{{ns['m']}}}t")] for row in ElementTree.fromstring(z.read("xl/worksheets/sheet1.xml")).iter(f"{{{ns['m']}}}row")]
        self.assertEqual(lignes[0][:3], ["FIRST NAME", "LAST NAME", "GENDER"])
        self.assertEqual(len(lignes[0]), 13)
        self.assertEqual(lignes[1], ["Anna Maria", "Eriksson", "Female", "France", "1974-08-12", "Sweden", "Passport", "L898902C3", "France", "",
                                     "2030-04-15", "Master", "Married"])
        self.assertEqual((lignes[2][0], lignes[2][11]), ("Jo & <Léa>", "Passenger"))

    def test_texte_d_une_photo(self):
        # Ce que le lecteur rend d'une photo : texte autour, « < » lus K ou X, lettres à la place de chiffres.
        lu = "PASSEPORT\nP<FRAERIKSSON<<ANNA<XMARIA<<<<<K<<<<<<<<<<<<<\nL898902C36FRA74O8122F12O4159ZE184226B<<<<<10\n"
        r = json.loads(node(f"console.log(JSON.stringify(P.lireMrz(P.extraireMrz({json.dumps(lu)}))))"))
        self.assertEqual(r["doutes"], [])
        self.assertEqual((r["personne"]["autres_prenoms"], r["personne"]["naissance"], r["personne"]["expiration"]), ("MARIA", "1974-08-12", "2012-04-15"))
        xavier = "P<FRADUPONT<<XAVIER<<<<<<<<<<<<<<<<<<<<<<<<<<<\n" + TD3.split("\n")[1]
        self.assertTrue(node(f"console.log(P.extraireMrz({json.dumps(xavier)}))").decode().startswith("P<FRADUPONT<<XAVIER<"))
        self.assertEqual(node("console.log(JSON.stringify(P.extraireMrz('rien de lisible')))").decode().strip(), '""')

    def test_papiers_du_bateau(self):
        lu = ("ACTE DE FRANCISATION\nNom du navire : ALIZE II\nPort d'attache : Le Marin\nNuméro d'immatriculation : MA 123456\n"
              "Longueur hors tout : 12,35 m\nLength: 40 ft\nJauge brute : 9,8\nAnnée de construction : 2008\nN° de coque FR-BEN12345E808\n"
              "MMSI : 227 123 456\nIndicatif radio : FW1234\nPropriétaire\nJean Dupont")
        r = json.loads(node(f"console.log(JSON.stringify(P.extraireBateau({json.dumps(lu)})))"))
        self.assertEqual(r, {"nom": "ALIZE II", "port_attache": "Le Marin", "immatriculation": "MA 123456", "longueur": "12.35", "jauge": "9.8",
                             "annee": "2008", "hin": "FR-BEN12345E808", "mmsi": "227123456", "indicatif": "FW1234", "proprietaire": "Jean Dupont"})
        self.assertEqual(json.loads(node("console.log(JSON.stringify(P.extraireBateau('Length: 40 ft')))")), {"longueur": "12.19"})

    def test_lecteur_heberge(self):
        dossier = ICI.parent / "assets/vendor/tesseract"
        for f in ("tesseract.min.js", "worker.min.js", "eng.traineddata", "tesseract-core-lstm.wasm.js", "tesseract-core-simd-lstm.wasm.js",
                  "tesseract-core-relaxedsimd-lstm.wasm.js"):
            self.assertTrue((dossier / f).is_file(), f)
        self.assertIn("'/assets/vendor/tesseract'", SCRIPT.read_text(encoding="utf-8"))  # jamais un site tiers

    def test_validite_six_mois(self):
        r = node("console.log(P.bientotExpire({expiration: '2027-03-01'}, '2026-12-13'), P.bientotExpire({expiration: '2027-08-01'}, '2026-12-13'))")
        self.assertEqual(r.decode().split(), ["true", "false"])


if __name__ == "__main__":
    unittest.main()
