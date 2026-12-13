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

    def test_deux_marinas_nommees_par_leur_en_tete(self):
        # guide BVI, 13/12/2026 : sans en-tête, Nanny Cay et Village Cay affichaient deux VHF sans nom
        p = passage("**Nanny Cay** (côte sud) : **environ 180 places**, tirant d’eau jusqu’à **3,50 m**, **VHF 16 / 68**, "
                    "**+1 284 494 2512**. **Village Cay** (centre de Road Town) : **100 places**, **VHF 16 / 71**, "
                    "**+1 284 494 2771**. **Tous les jours 8 h–17 h**.")
        self.assertEqual([(g, n, v) for g, n, v, _ in contacts.contacts(p)],
                         [("vhf", "Nanny Cay", "16 / 68"), ("tel", "Nanny Cay", "+1 284 494 2512"),
                          ("vhf", "Village Cay", "16 / 71"), ("tel", "Village Cay", "+1 284 494 2771"),
                          ("horaire", "", "Tous les jours 8 h–17 h")])

    def test_horaires_de_deux_marinas_non_fusionnes(self):
        # Fort Louis affichait « lun–sam 8 h–18 h · dim. 8 h–12 h · lun–ven 8 h–17 h · sam. 8 h–12 h »
        p = passage("**Fort-Louis** : cœur de Marigot, sans pont ; environ **150 places**. **VHF 16 ou 12**, "
                    "**+590 590 51 11 11**, **lun–sam 8 h–18 h**, **dim. 8 h–12 h**. **Port La Royale** : dans le lagon ; "
                    "environ **120 places** (limité par le pont). **VHF 16 ou 12**, **lun–ven 8 h–17 h**, **sam. 8 h–12 h**.")
        self.assertEqual([(n, v) for g, n, v, _ in contacts.contacts(p) if g == "horaire"],
                         [("Fort-Louis", "lun–sam 8 h–18 h · dim. 8 h–12 h"),
                          ("Port La Royale", "lun–ven 8 h–17 h · sam. 8 h–12 h")])

    def test_en_tete_qui_n_est_pas_un_nom(self):
        p = passage("Quai dans le port ouest : **VHF 16**, **+1 869 466 5021**.")
        self.assertEqual([(g, n) for g, n, *_ in contacts.contacts(p)], [("vhf", ""), ("tel", "")])

    def test_canal_americain(self):
        p = passage("**Simpson Bay Marina** : **VHF 16 / 79A**, **+1 721 544 2309**.")
        self.assertEqual([(n, v) for g, n, v, _ in contacts.contacts(p) if g == "vhf"], [("Simpson Bay Marina", "16 / 79A")])

    def test_sans_passage(self):
        self.assertEqual(contacts.contacts(None), [])


if __name__ == "__main__":
    unittest.main()
