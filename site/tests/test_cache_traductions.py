"""i18n.Cache (D105) : une page traduite reprise d'une construction à l'autre est celle qu'on aurait retraduite."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import i18n  # noqa: E402

PAGE = ('<html lang="fr"><head><title>Mouillage abrité | Portolea</title></head><body><h1>Mouillage abrité</h1>'
        '<p>Fond de sable, bonne tenue.</p><p>Eau potable au quai.</p></body></html>')
TABLE = {i18n.empreinte("Mouillage abrité | Portolea"): "Sheltered anchorage | Portolea",
         i18n.empreinte("Mouillage abrité"): "Sheltered anchorage",
         i18n.empreinte("Fond de sable, bonne tenue."): "Sand bottom, good holding.",
         i18n.empreinte("Eau potable au quai."): "Drinking water on the quay."}
INCOMPLETE = {k: v for k, v in TABLE.items() if v != "Drinking water on the quay."}  # un bloc manque : page omise


class Cache(unittest.TestCase):
    def setUp(self):
        self.dossier = tempfile.TemporaryDirectory()
        self.chemin = Path(self.dossier.name) / "c.sqlite"

    def tearDown(self):
        self.dossier.cleanup()

    def traduire(self, table, cache=True):
        tr = i18n.Traducteur("en")
        tr.table, tr.page = dict(table), "fr/x/index.html"
        if not cache:
            return tr.html(PAGE), tr, None
        c = i18n.Cache(self.chemin)
        t = c.traduire(tr, PAGE)
        c.valider()
        c.fermer()
        return t, tr, c

    def etat(self, tr):
        return tr.vus, tr.rates, tr.manquants

    def test_reprise_identique(self):
        attendu, tr0, _ = self.traduire(TABLE, cache=False)
        self.assertIn("Sand bottom", attendu)
        froid, tr1, c1 = self.traduire(TABLE)
        chaud, tr2, c2 = self.traduire(TABLE)
        self.assertEqual((c1.refaits, c1.repris, c2.refaits, c2.repris), (1, 0, 0, 1))
        self.assertEqual(froid, attendu)
        self.assertEqual(chaud, attendu)
        self.assertEqual(self.etat(tr2), self.etat(tr0))  # compteurs et manquants rejoués

    def test_traduction_changee_ou_ajoutee(self):
        self.assertIsNone(self.traduire(INCOMPLETE)[0])
        _, tr, c = self.traduire(INCOMPLETE)  # page omise reprise, son manquant relevé de même
        self.assertEqual((c.repris, tr.manquants), (1, {"Eau potable au quai.": {"n": 1, "exemple": "fr/x/index.html"}}))
        for table in (TABLE, {**TABLE, i18n.empreinte("Fond de sable, bonne tenue."): "Sandy bottom."}):  # ajoutée, puis changée
            t, tr, c = self.traduire(table)
            attendu, tr0, _ = self.traduire(table, cache=False)
            self.assertEqual((c.refaits, t, self.etat(tr)), (1, attendu, self.etat(tr0)))

    def test_page_omise_et_coupure(self):
        tr = i18n.Traducteur("en")
        tr.table = {}
        c = i18n.Cache(self.chemin)
        self.assertIsNone(c.traduire(tr, PAGE))  # trop de blocs manquants : None, gardé tel quel
        self.assertIsNone(c.traduire(tr, PAGE))
        self.assertEqual(c.repris, 1)
        c.fermer()
        os.environ["PORTOLEA_CACHE_TRADUCTION"] = "0"
        try:
            self.assertIsNone(i18n.Cache(self.chemin).base)
        finally:
            del os.environ["PORTOLEA_CACHE_TRADUCTION"]


if __name__ == "__main__":
    unittest.main()
