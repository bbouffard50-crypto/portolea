"""python3 -m unittest discover -s site/tests

Textes uniques et sources (D036) : filtre des mentions de source, contrôle anti-plagiat, réécriture par empreinte.
"""
import sys
import unittest
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent))
import referentiel as R  # noqa: E402
import textes_uniques as tu  # noqa: E402


class Sources(unittest.TestCase):
    def test_mentions_retirees(self):
        for avant, apres in (("Bouées présentes selon Noonsite (fiche 2020) ; gestionnaire à confirmer", "Bouées présentes ; gestionnaire à confirmer"),
                             ("Env. 50 bouées, longueur max 20 m (Navily) ; VHF 68", "Env. 50 bouées, longueur max 20 m ; VHF 68"),
                             ("Calme la nuit selon des avis ; boîte de nuit voisine", "Calme la nuit ; boîte de nuit voisine"),
                             ("Noonsite signale des soucis de sécurité ; ne rien laisser dans l'annexe", "Ne rien laisser dans l'annexe"),
                             ("Zone de mouillage cartographiée sur OpenSeaMap (small_craft)", "Zone de mouillage")):
            self.assertEqual(R.sans_source(avant), apres)

    def test_tournures_legitimes_gardees(self):
        for texte in ("Bouée 20 à 25 € selon longueur (tarif 2025)", "Puerto La Cruz ou Cumaná selon le trajet",
                      "Juin à novembre (cyclones) ; alizés", "Environ 60 bouées (ZMEL) gérées par la Ville du Gosier"):
            self.assertEqual(R.sans_source(texte), texte)


class Plagiat(unittest.TestCase):
    SOURCE = "Ancre sur sable par 4 à 8 m devant la plage ; bouées payantes du parc, 30 EC$ la nuit, VHF 16."

    def test_defauts(self):
        self.assertIn("suite de", " ".join(tu.defauts(self.SOURCE, self.SOURCE)))
        bon = "Devant la plage, l’ancre croche dans le sable entre 4 et 8 m ; le parc loue ses bouées 30 EC$ par nuit (canal 16)."
        self.assertEqual(tu.defauts(self.SOURCE, bon), [])
        self.assertIn("chiffres perdus : 30", tu.defauts(self.SOURCE, bon.replace("30 EC$", "quelques dollars")))
        self.assertIn("source citée", tu.defauts(self.SOURCE, bon + " D’après les guides, c’est calme."))

    def test_empreinte_et_passage(self):
        self.assertEqual(tu.empreinte("a  b\nc"), tu.empreinte("a b c"))
        tu.reecritures.cache_clear()
        cle = tu.empreinte("Texte du guide.")
        ancien = tu.reecritures
        try:
            tu.reecritures = lambda: {cle: "Texte réécrit.", tu.empreinte("l1\nl2"): "L un\nL deux"}
            p = tu.passage({"titre": "T", "colonnes": [("Amarrage", "Texte du guide."), ("Services", "Autre.")],
                            "contexte": [("Secteur", ["l1", "l2"])]})
            self.assertEqual(p["colonnes"], [("Amarrage", "Texte réécrit."), ("Services", "Autre.")])
            self.assertEqual(p["contexte"], [("Secteur", ["L un", "L deux"])])
        finally:
            tu.reecritures = ancien


if __name__ == "__main__":
    unittest.main()
