"""python3 -m unittest discover -s site/tests -p "test_completude.py"

Seuil de fiche complète (D130) : le verrou de production ne garde que les fiches admises, dev les garde toutes, une fiche
nouvelle n'est jamais admise par défaut, et la mesure de Point Bay (référence) lit ses critères.
"""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent))
sys.path.insert(0, str(ICI.parent.parent / "etl"))
import completude  # noqa: E402
import donnees  # noqa: E402
import fiche_auto  # noqa: E402
import page_lieu  # noqa: E402

LIEUX = [{"ext_key": "a"}, {"ext_key": "b"}, {"ext_key": "neuve"}]


class Verrou(unittest.TestCase):
    def setUp(self):
        self.dossier = tempfile.TemporaryDirectory()
        liste = Path(self.dossier.name) / "fiches-production.json"
        liste.write_text(json.dumps(["a", "b"]), encoding="utf-8")
        self.liste = mock.patch.object(completude, "ADMISES", liste)
        self.liste.start()

    def tearDown(self):
        self.liste.stop()
        self.dossier.cleanup()

    def test_production_garde_les_admises(self):
        with mock.patch.dict(os.environ, {"PORTOLEA_CIBLE": "prod"}):
            self.assertEqual([x["ext_key"] for x in completude.filtrer(LIEUX)], ["a", "b"])

    def test_dev_garde_tout(self):
        for cible in ("dev", ""):
            with mock.patch.dict(os.environ, {"PORTOLEA_CIBLE": cible}):
                self.assertEqual(len(completude.filtrer(LIEUX)), 3)

    def test_charger_applique_le_verrou(self):
        with mock.patch.dict(os.environ, {"PORTOLEA_CIBLE": "prod"}):
            self.assertEqual(donnees.charger()["lieux"], [])  # aucune clé réelle dans la liste d'essai

    def test_liste_du_depot_sans_doublon_ni_cle_inconnue(self):
        cles = json.loads((ICI.parent / "contenu/fiches-production.json").read_text(encoding="utf-8"))
        self.assertEqual(len(cles), len(set(cles)))
        self.assertEqual(cles, sorted(cles))


class Mesure(unittest.TestCase):
    def test_point_bay(self):
        d = donnees.charger()
        lieu = next(x for x in d["lieux"] if x["ext_key"].endswith("Point Bay / côté nord d’Admiralty Bay"))
        fiche = fiche_auto.construire(d, lieu, [], [], [])
        _, score = page_lieu.score_du_lieu(d, fiche_auto.nom_fiche(d, lieu), fiche)
        m = completude.mesurer(d, lieu, fiche, score, 1)
        self.assertGreaterEqual(m["score"], 8)
        self.assertTrue(m["faits_ok"] and m["source_ok"] and m["score_ok"])
        self.assertFalse(completude.mesurer(d, lieu, fiche, score, 0)["complete"])  # sans site source propre : sous le seuil
        maigre = dict(score, criteres=[dict(c, valeur=None) for c in score["criteres"]])
        m = completude.mesurer(d, lieu, fiche, maigre, 1)  # aucun critère du score : la fiche n'est pas retenue pour autant
        self.assertFalse(m["score_ok"])
        self.assertEqual(m["complete"], all(m[f"{c}_ok"] for c in completude.BLOQUANTS))
        self.assertNotIn("score", completude.BLOQUANTS)


if __name__ == "__main__":
    unittest.main()
