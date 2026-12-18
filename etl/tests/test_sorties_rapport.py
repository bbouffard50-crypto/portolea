import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import sorties_rapport as r  # noqa: E402


class SortiesRapport(unittest.TestCase):
    CLES = [{"name": "2026-12-02|clearance|sailclear.com|sainte-lucie/marigot-bay", "metadata": {"n": 3}},
            {"name": "2026-12-16|clearance|sailclear.com|sainte-lucie/rodney-bay", "metadata": {"n": 2}},
            {"name": "2026-11-30|reservation|marina.com|martinique/le-marin", "metadata": {"n": 1}},
            {"name": "ancienne-cle", "metadata": {"n": 9}}]

    def test_lignes_ignore_les_cles_mal_formees(self):
        self.assertEqual(r.lignes(self.CLES)[0], ("2026-11-30", "reservation", "marina.com", "martinique/le-marin", 1))
        self.assertEqual(len(r.lignes(self.CLES)), 3)

    def test_total_par_societe_et_par_mois(self):
        rangs = r.lignes(self.CLES)
        self.assertEqual(r.par_societe(rangs)[("2026-12", "clearance", "sailclear.com")], 5)
        self.assertEqual(list(r.par_societe(rangs, "2026-11")), [("2026-11", "reservation", "marina.com")])


if __name__ == "__main__":
    unittest.main()
