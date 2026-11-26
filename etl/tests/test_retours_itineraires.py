"""python3 -m unittest discover -s etl/tests

Retours des membres sur les itinéraires (D065) : agrégats par départ, durée, niveau, escale et échange ; détail sans membre ;
codes des raisons identiques à ceux de la page. Sans réseau.
"""
import csv
import re
import sys
import tempfile
import unittest
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent))
import retours_itineraires as ri  # noqa: E402

MARIN, BEQUIA, CAYS, UNION = "mq/le-marin", "vc/Bequia", "vc/Tobago Cays", "vc/Union"


def retour(id_, membre, note, nuits=(MARIN, BEQUIA, CAYS), **plus):
    jours = [{"type": "navigation", "de": MARIN, "vers": n, "nuit": n, "nm": 30 + 10 * x, "heures": 5 + x, "formalites": []}
             for x, n in enumerate(nuits)]
    r = {"id": id_, "membre_id": membre, "note": note, "raisons": [], "jours": [], "commentaire": None, "cree_le": "2026-11-26T10:00:00Z",
         "parametres": {"depart": MARIN, "niveau": "confirme", "rythme": "equilibre", "bateau": {"type": "cata", "longueur": 12.8}},
         "programme": {"v": 1, "nuits": len(nuits), "nm": 120, "heures": 20, "rythme": "equilibre", "jours": jours}, "signaux": {}}
    r.update(plus)
    return r


RETOURS = [
    retour(1, "a", 2, raisons=["etapes_longues"], jours=[3], commentaire="Trop long  vers\nles Cays"),
    retour(2, "b", 3, raisons=["etapes_longues"], jours=[3, 9]),   # J9 n'existe pas : ignoré
    retour(3, "c", 5, signaux={"changees": [{"jour": 2, "avant": CAYS, "apres": UNION}], "variante": 1, "enregistre": True}),
    retour(4, "a", 4, nuits=(MARIN,) * 10),
    retour(5, "d", 1, raisons=["formalites"]),
]


class Agregats(unittest.TestCase):
    def setUp(self):
        self.lignes = {(x["groupe"], x["cle"]): x for x in ri.agreger(RETOURS)}

    def test_depart_duree_niveau(self):
        d = self.lignes[("depart", MARIN)]
        self.assertEqual((d["retours"], d["membres"], d["note_moyenne"], d["notes_1_2"]), (5, 4, 3.0, 2))
        self.assertEqual(d["raisons"], "etapes_longues 2 ; formalites 1")
        self.assertEqual(d["piste"], ri.RAISONS["etapes_longues"])
        self.assertEqual(d["fiable"], "oui")
        self.assertEqual(self.lignes[("duree", "1-4 nuits")]["retours"], 4)
        self.assertEqual(self.lignes[("duree", "9-14 nuits")]["retours"], 1)
        self.assertEqual(self.lignes[("niveau", "confirme")]["retours"], 5)

    def test_escale_signalee_et_remplacee(self):
        c = self.lignes[("escale", CAYS)]
        self.assertEqual((c["retours"], c["jours_signales"], c["remplacee"], c["remplacee_par"]), (4, 2, 1, "Union 1"))
        self.assertEqual(c["raisons"], "etapes_longues 2")   # la raison des retours 1 et 2, qui ont coché le jour des Cays
        self.assertEqual((c["nm_median_signale"], c["heures_median_signale"]), (50, 7))
        self.assertEqual(c["fiable"], "non")   # 4 retours : en deçà du seuil
        b = self.lignes[("escale", BEQUIA)]
        self.assertEqual((b["raisons"], b["jours_signales"]), ("", ""))   # aucun jour coché à Bequia
        self.assertEqual(self.lignes[("escale", MARIN)]["retours"], 5)   # dix nuits au Marin comptent pour un retour
        self.assertEqual(self.lignes[("echange", f"{CAYS} > {UNION}")]["retours"], 1)

    def test_ordre_des_groupes(self):
        groupes = [x["groupe"] for x in ri.agreger(RETOURS)]
        self.assertEqual(groupes, sorted(groupes, key=["depart", "duree", "niveau", "escale", "echange"].index))

    def test_sans_retour(self):
        self.assertEqual(ri.agreger([]), [])
        self.assertEqual(ri.nom("guides/m.md/Sainte-Anne, Pointe Marin / bourg"), "Sainte-Anne, Pointe Marin / bourg")


class Fichiers(unittest.TestCase):
    def test_detail_sans_membre_et_csv(self):
        rows = ri.detail(RETOURS)
        self.assertEqual(rows[0]["jours"], "J3 Tobago Cays")
        self.assertEqual(rows[0]["commentaire"], "Trop long vers les Cays")
        self.assertEqual(rows[2]["changees"], "J2 Tobago Cays > Union")
        self.assertEqual((rows[2]["variante"], rows[2]["enregistre"]), (1, "oui"))
        self.assertNotIn("membre_id", ri.COLONNES_DETAIL + ri.COLONNES)
        with tempfile.TemporaryDirectory() as d:
            chemin = Path(d) / "r.csv"
            ri.ecrire(ri.agreger(RETOURS), ri.COLONNES, chemin)
            lu = list(csv.DictReader(chemin.read_text(encoding="utf-8").splitlines()))
        self.assertEqual(lu[0]["groupe"], "depart")
        self.assertNotIn("a", {x["cle"] for x in lu})

    def test_codes_identiques_a_la_page(self):
        script = (ICI.parent.parent / "site/assets/itineraire-page.js").read_text(encoding="utf-8")
        bloc = re.search(r"var RAISONS = \[(.*?)\];", script, re.S).group(1)
        self.assertEqual(re.findall(r"\['([a-z_]+)'", bloc), list(ri.RAISONS))

    def test_detail_hors_git(self):
        self.assertIn("data/review/retours-itineraires-detail.csv", (ICI.parent.parent / ".gitignore").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
