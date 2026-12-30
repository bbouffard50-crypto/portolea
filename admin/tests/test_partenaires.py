"""python3 -m unittest admin/tests/test_partenaires.py

Vue « Concurrents et partenaires » (D145) : le CSV du dépôt se lit, est trié, et refuse ce qui n'a rien à faire dans un dépôt public."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import partenaires  # noqa: E402

ENTETE = ",".join(partenaires.COLONNES)


class Partenaires(unittest.TestCase):
    def test_le_fichier_du_depot_porte_sailserver_et_navily(self):
        acteurs = {a["nom"]: a for a in partenaires.lister()["acteurs"]}
        self.assertEqual(acteurs["Sailserver ApS"]["type"], "partenaire_potentiel")
        self.assertEqual(acteurs["Sailserver ApS"]["derniere_date"], "2026-12-30")
        self.assertEqual(acteurs["Sailserver ApS"]["prochaine_date"], "2027-01-13")
        self.assertEqual(acteurs["Navily"]["type"], "concurrent")

    def test_prochaine_action_datee_d_abord_puis_partenaires(self):
        texte = "\n".join([ENTETE, "B,concurrent,,x,,,,,observe", "A,concurrent,,x,,,,2027-02-01,a_faire",
                           "C,partenaire,,x,,,,,observe", "D,concurrent,,x,,,,2027-01-01,en_attente"])
        self.assertEqual([a["nom"] for a in partenaires.lire_texte(texte)["acteurs"]], ["D", "A", "C", "B"])

    def test_refuse_adresse_type_statut_date_et_colonnes(self):
        for ligne in ["X,concurrent,,écrire à contact@exemple.com,,,,,observe", "X,ami,,x,,,,,observe", "X,concurrent,,x,,,,,fini",
                      "X,concurrent,,x,,30/12/2026,,,observe", "X,concurrent,http://x.com,x,,,,,observe", "X,concurrent,,x"]:
            with self.subTest(ligne=ligne), self.assertRaises(ValueError):
                partenaires.lire_texte(f"{ENTETE}\n{ligne}")


if __name__ == "__main__":
    unittest.main()
