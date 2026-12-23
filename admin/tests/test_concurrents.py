"""python3 -m unittest admin/tests/test_concurrents.py

Vue « Concurrents » : data/campagne/concurrents.json lu et écrit par l'admin ; une mention garde une citation de 15 mots au
plus et un auteur en prénom + initiale, jamais un nom complet (D028, RGPD) ; le vrai fichier respecte ces règles.
"""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ICI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ICI))
import concurrents  # noqa: E402

JOUR = date(2026, 12, 23)
MENTION = {"date": "2026-12-22", "source": "Grenada Cruisers", "auteur": "Ian W.", "citation": "SailClear has all crew passport details",
           "url": "https://www.facebook.com/groups/1404986086293180/posts/27936290316069396/"}
ENTREE = {"id": "sailclear", "nom": "SailClear", "url": "https://www.sailclear.com", "type": "outil officiel", "couverture": ["Caraïbes"],
          "modele": "gratuit", "forces": ["Pré-déclaration unique"], "faiblesses": [], "position_portolea": "Portolea y renvoie."}


class Concurrents(unittest.TestCase):
    def setUp(self):
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d)
        self.f = d / "concurrents.json"

    def agir(self, **e):
        return concurrents.agir(e, JOUR, self.f)["concurrents"]

    def test_ajouter_puis_modifier_une_entree_garde_ses_mentions(self):
        self.assertEqual(concurrents.lire(self.f), {"concurrents": []})
        c = self.agir(action="enregistrer", concurrent=ENTREE)[0]
        self.assertEqual((c["id"], c["date_maj"], c["mentions"]), ("sailclear", "2026-12-23", []))
        self.agir(action="mention", id="sailclear", mention=MENTION)
        c = self.agir(action="enregistrer", concurrent=dict(ENTREE, nom="SailClear (eSeaClear)", forces=["A", " ", "B"]))[0]
        self.assertEqual((c["nom"], c["forces"], len(c["mentions"])), ("SailClear (eSeaClear)", ["A", "B"], 1))
        self.assertEqual(json.loads(self.f.read_text(encoding="utf-8"))[0]["mentions"][0], MENTION)
        self.assertTrue(self.f.read_text(encoding="utf-8").startswith('[\n {\n  "couverture"'))  # trié, indent 1, comme le Worker

    def test_mentions_par_date_et_tri_par_nombre_de_mentions(self):
        self.agir(action="enregistrer", concurrent=ENTREE)
        self.agir(action="enregistrer", concurrent=dict(ENTREE, id="windy", nom="Windy", type="météo"))
        self.agir(action="mention", id="windy", mention=MENTION)
        self.agir(action="mention", id="windy", mention=dict(MENTION, date="2026-12-24", citation="plus récente"))
        self.agir(action="mention", id="windy", mention=dict(MENTION, date="2026-12-20", citation="plus ancienne"))
        liste = self.agir(action="mention", id="windy", index=2, mention=dict(MENTION, date="2026-12-21", citation="remplacée"))
        self.assertEqual([c["id"] for c in liste], ["windy", "sailclear"])
        self.assertEqual([m["citation"] for m in liste[0]["mentions"]], ["plus récente", MENTION["citation"], "remplacée"])
        with self.assertRaisesRegex(ValueError, "Mention inconnue"):
            self.agir(action="mention", id="windy", index=7, mention=MENTION)
        with self.assertRaisesRegex(ValueError, "Concurrent inconnu"):
            self.agir(action="mention", id="navily", mention=MENTION)

    def test_citation_de_15_mots_au_plus_et_jamais_de_nom_complet(self):
        self.agir(action="enregistrer", concurrent=ENTREE)
        quinze = " ".join(["mot"] * 15)
        self.agir(action="mention", id="sailclear", mention=dict(MENTION, citation=quinze))
        with self.assertRaisesRegex(ValueError, "15 mots au plus \\(16\\)"):
            self.agir(action="mention", id="sailclear", mention=dict(MENTION, citation=quinze + " seize"))
        for auteur in ("Ian Wilson", "Per Finnström", "Marc-André J", "Dig van der S."):
            with self.assertRaisesRegex(ValueError, "prénom et initiale", msg=auteur):
                self.agir(action="mention", id="sailclear", mention=dict(MENTION, auteur=auteur))
        for auteur in ("", "Per F.", "Marc-André J.", "Faida+ A."):
            self.agir(action="mention", id="sailclear", mention=dict(MENTION, auteur=auteur))
        with self.assertRaisesRegex(ValueError, "Source"):
            self.agir(action="mention", id="sailclear", mention=dict(MENTION, source=""))
        with self.assertRaisesRegex(ValueError, "Lien du fil"):
            self.agir(action="mention", id="sailclear", mention=dict(MENTION, url="facebook.com/groups/x"))

    def test_entree_verifiee(self):
        for champ, valeur, motif in (("id", "Sail Clear", "Identifiant"), ("nom", "", "Nom"), ("type", "forum", "Type"),
                                     ("modele", "cher", "Modèle"), ("url", "sailclear.com", "Adresse"), ("couverture", "Caraïbes", "liste"),
                                     ("position_portolea", "x" * 301, "300 caractères")):
            with self.assertRaisesRegex(ValueError, motif, msg=champ):
                self.agir(action="enregistrer", concurrent=dict(ENTREE, **{champ: valeur}))
        with self.assertRaisesRegex(ValueError, "Action inconnue"):
            self.agir(action="supprimer", id="sailclear")
        self.assertFalse(self.f.exists())

    def test_le_vrai_fichier_respecte_les_regles(self):
        r = concurrents.lire()["concurrents"]
        self.assertGreaterEqual(len(r), 12)
        self.assertEqual(r[0]["id"], "sailclear")  # le plus cité d'abord
        self.assertEqual(concurrents.FICHIER.read_text(encoding="utf-8"), concurrents.ecrire_texte(r))  # forme canonique
        for c in r:
            for m in c["mentions"]:
                self.assertLessEqual(len(m["citation"].split()), 15, m)
                self.assertRegex(m["auteur"], r"^(\S{1,30}( \S\.)?)?$", m)
                self.assertFalse(m["url"] and not m["url"].startswith("https://"), m)

    def test_le_script_de_la_page_se_charge(self):
        if subprocess.run(["which", "node"], capture_output=True).returncode != 0:
            self.skipTest("node absent")
        subprocess.run(["node", "--check", str(ICI / "concurrents.js")], check=True)
        page = (ICI / "index.html").read_text(encoding="utf-8")
        for id_ in ("voir-concurrents", "vue-concurrents", "k-corps", "k-type", "k-zone", "f-concurrent", "f-mention", "k-m-citation"):
            self.assertIn(f'id="{id_}"', page)
        self.assertIn('<script src="concurrents.js" defer>', page)


if __name__ == "__main__":
    unittest.main()
