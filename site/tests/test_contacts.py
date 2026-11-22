import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import contacts  # noqa: E402


def passage(*textes):
    return {"colonnes": [("Amarrage", t) for t in textes]}


class Contacts(unittest.TestCase):
    def test_nom_pris_dans_la_proposition(self):
        p = passage("830 places. Appeler la capitainerie sur VHF 09 à l’approche pour les consignes, +596 596 74 83 83. Bureau : 8 h.")
        self.assertEqual(contacts.contacts(p), [("vhf", "Capitainerie", "09", None),
                                                ("tel", "Capitainerie", "+596 596 74 83 83", "tel:+596596748383")])

    def test_plusieurs_lieux_dans_une_ligne(self):
        p = passage("**VHF 16 / 9** : Key West Bight **+1 305 809 3983**, Stock Island **+1 305 294 2288**.")
        self.assertEqual([(g, n, v) for g, n, v, _ in contacts.contacts(p)],
                         [("vhf", "", "16 / 9"), ("tel", "Key West Bight", "+1 305 809 3983"),
                          ("tel", "Stock Island", "+1 305 294 2288")])

    def test_sans_nom_ni_doublon(self):
        p = passage("Tirant d’eau **4 m**, **VHF 16**, **+1 869 466 5021**.", "Rappel : **VHF 16**.")
        self.assertEqual([(g, n) for g, n, *_ in contacts.contacts(p)], [("vhf", ""), ("tel", "")])

    def test_horaires_regroupes_par_guichet(self):
        p = passage("Bureau : **lun–sam 8 h–13 h**, puis 14 h–17 h en haute saison ; dim. et fériés 8 h–13 h. "
                    "Station au ponton 3, 8 h–17 h 15 tous les jours.")
        self.assertEqual([(n, v) for g, n, v, _ in contacts.contacts(p) if g == "horaire"],
                         [("Bureau", "lun–sam 8 h–13 h · 14 h–17 h en haute saison · dim. et fériés 8 h–13 h"),
                          ("Station", "8 h–17 h 15 tous les jours")])

    def test_sans_passage(self):
        self.assertEqual(contacts.contacts(None), [])


if __name__ == "__main__":
    unittest.main()
