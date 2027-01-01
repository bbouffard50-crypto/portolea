"""python3 -m unittest discover -s site/tests

Classement des mouillages (D045, docs/CLASSEMENT.md) : éligibilité, zone de référence, rangs, ex æquo, badge.
"""
import sys
import unittest
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent))
import classement  # noqa: E402


def score(note, confiance="elevee", part=0.8, interdit=False):
    return {"note": note, "confiance": confiance, "part_connue": part, "interdit": interdit, "libelle": "Bon",
            "groupes": [{"libelle": "Sécurité", "note": 8.2}, {"libelle": "Prix", "note": None}, {"libelle": "Confort", "note": 6.0}]}


def monde(n_mq=12, n_bq=4):
    """Un pays Martinique (île = pays) avec une région Côte sud, et Bequia (île) sous Saint-Vincent, trop petite pour être une référence."""
    zones = [{"ext_key": "MQ", "parent": None, "niveau": "pays", "pays": "MQ", "nom": "Martinique"},
             {"ext_key": "MQ/sud", "parent": "MQ", "niveau": "region", "pays": "MQ", "nom": "Côte sud"},
             {"ext_key": "VC", "parent": None, "niveau": "pays", "pays": "VC", "nom": "Saint-Vincent-et-les-Grenadines"},
             {"ext_key": "VC/bequia", "parent": "VC", "niveau": "ile", "pays": "VC", "nom": "Bequia"}]
    lieux = [{"ext_key": f"mq{i}", "zone_key": "MQ/sud", "nom": f"Anse {i:02d}", "type": "mouillage"} for i in range(n_mq)]
    lieux += [{"ext_key": f"bq{i}", "zone_key": "VC/bequia", "nom": f"Bay {i:02d}", "type": "mouillage"} for i in range(n_bq)]
    return {"zones": zones, "lieux": lieux, "par_cle": {z["ext_key"]: z for z in zones},
            "chemins": {"MQ": "/fr/martinique/", "MQ/sud": "/fr/martinique/cote-sud/", "VC": "/fr/svg/", "VC/bequia": "/fr/svg/bequia/"}}


class Classement(unittest.TestCase):
    def test_eligible(self):
        self.assertTrue(classement.eligible(score(7.0, "moyenne")))
        self.assertFalse(classement.eligible(score(7.0, "estimee")))
        self.assertFalse(classement.eligible(score(None)))
        self.assertFalse(classement.eligible(score(7.0, interdit=True)))
        self.assertFalse(classement.eligible(None))

    def test_zone_de_reference_et_rangs(self):
        """La Côte sud (région) ne sert jamais de référence : la Martinique classe ses 12 mouillages ; le badge va aux 3 premiers."""
        d = monde()
        scores = {f"mq{i}": score(8.5 - i * 0.2) for i in range(12)}
        c = classement.calculer(d, scores)
        self.assertEqual(c["rangs"]["mq0"], {"rang": 1, "n": 12, "ex_aequo": False, "top": True, "zone": "MQ", "zone_nom": "Martinique",
                                             "url": "/fr/martinique/#palmares", "genre": "mouillage", "quoi": "mouillages", "bouee": False})  # D058 : les meilleurs spots de la zone
        self.assertTrue(c["rangs"]["mq2"]["top"])
        self.assertFalse(c["rangs"]["mq3"]["top"])
        self.assertEqual(c["rangs"]["mq11"]["rang"], 12)
        self.assertEqual(c["par_zone"]["MQ"][:3], ["mq0", "mq1", "mq2"])
        self.assertEqual(classement.libelle(c["rangs"]["mq3"]), "N° 4 sur 12 mouillages classés · Martinique")
        ports = classement.calculer(d, scores, "port")  # D052 : les ports se classent à part, vers le hub des ports
        self.assertEqual((ports["rangs"]["mq0"]["genre"], ports["rangs"]["mq0"]["url"]), ("port", "/fr/antilles/ports/"))
        self.assertEqual(classement.libelle(ports["rangs"]["mq3"]), "N° 4 sur 12 ports classés · Martinique")
        self.assertIn("ports", classement.VIDE)

    def test_champ_de_bouees_classe_avec_les_mouillages(self):
        """Un champ de bouées garde son rang parmi les mouillages ; le libellé du rang et le badge le nomment à part."""
        d = monde()
        d["lieux"][1]["sous_type"] = "Champ de bouées"
        c = classement.calculer(d, {f"mq{i}": score(8.5 - i * 0.2) for i in range(12)})
        self.assertEqual([c["rangs"][k]["rang"] for k in ("mq0", "mq1", "mq2")], [1, 2, 3])
        self.assertEqual(classement.libelle(c["rangs"]["mq0"]), "N° 1 sur 12 mouillages et champs de bouées classés · Martinique")
        self.assertEqual((classement.top(c["rangs"]["mq0"]), classement.top(c["rangs"]["mq1"])), ("Top mouillage", "Top champ de bouées"))
        seuls = monde()
        for x in seuls["lieux"]:
            x["sous_type"] = "Champ de bouées"
        c = classement.calculer(seuls, {f"mq{i}": score(8.5 - i * 0.2) for i in range(12)})
        self.assertEqual(classement.libelle(c["rangs"]["mq3"]), "N° 4 sur 12 champs de bouées classés · Martinique")
        self.assertEqual(classement.top(classement.calculer(d, {f"mq{i}": score(8.0) for i in range(12)}, "port")["rangs"]["mq1"]), "Top port")

    def test_usage_avere(self):
        """D137 : une halte de jour déclarée ou un amarrage seulement supposé ne se classe pas et n'entre pas au palmarès."""
        self.assertFalse(classement.eligible(dict(score(7.0), halte_jour=True)))
        self.assertFalse(classement.eligible(dict(score(7.0), amarrage_incertain=True)))
        self.assertTrue(classement.eligible(dict(score(7.0), halte_jour=False, amarrage_incertain=False)))
        d = monde()
        scores = {f"mq{i}": score(8.0 - i * 0.1) for i in range(12)}
        scores["mq0"]["halte_jour"] = True
        scores["mq1"]["amarrage_incertain"] = True
        c = classement.calculer(d, scores)
        self.assertNotIn("mq0", c["rangs"])
        self.assertNotIn("mq1", c["palmares"])
        self.assertEqual((c["rangs"]["mq2"]["rang"], c["rangs"]["mq2"]["n"]), (1, 10))

    def test_estimee_hors_classement_mais_notee(self):
        d = monde()
        scores = {f"mq{i}": score(8.0 - i * 0.1, "estimee" if i == 0 else "elevee") for i in range(12)}
        c = classement.calculer(d, scores)
        self.assertNotIn("mq0", c["rangs"])
        self.assertEqual(c["notes"]["mq0"], 8.0)
        self.assertEqual(c["rangs"]["mq1"]["rang"], 1)
        self.assertEqual(c["rangs"]["mq1"]["n"], 11)

    def test_petite_zone_classee_dans_le_bassin(self):
        """Bequia (4) et Saint-Vincent (4) n'atteignent pas 10 : le bassin Antilles sert de référence."""
        d = monde(n_mq=12, n_bq=4)
        scores = {f"mq{i}": score(7.0) for i in range(12)}
        scores.update({f"bq{i}": score(8.0 - i) for i in range(4)})
        c = classement.calculer(d, scores)
        r = c["rangs"]["bq0"]
        self.assertEqual((r["zone"], r["zone_nom"], r["url"], r["n"], r["rang"], r["top"]), (None, "Antilles", "/fr/antilles/mouillages/", 16, 1, True))
        self.assertEqual(c["rangs"]["mq0"]["zone"], "MQ")  # un rang par mouillage : celui de son île
        self.assertEqual(len(c["par_zone"][None]), 16)  # le bassin classe tout le monde (top des Antilles de l'accueil)
        self.assertEqual(c["par_zone"][None][0], "bq0")
        self.assertEqual(c["bassin"]["bq0"], 1)
        self.assertEqual(c["bassin"]["mq0"], 2)  # les 12 Martiniquais à 7,0 ex æquo avec bq1, derrière bq0
        self.assertEqual(c["fiches"]["bq0"], {"note": 8.0, "libelle": "Bon", "confiance": "elevee", "forts": ["Sécurité"]})
        ordre = classement.classes(d["lieux"], c)
        self.assertEqual((ordre[0], ordre[-1], len(ordre)), ("bq0", "bq3", 16))
        self.assertEqual(classement.classes([x for x in d["lieux"] if x["zone_key"] == "MQ/sud"], c)[0], "mq0")

    def test_zone_videe_par_sa_sous_zone(self):
        """Les Grenadines (archipel, 10) prennent leurs mouillages ; Saint-Vincent (pays, 11 au total) n'en garde qu'un : il va au bassin."""
        d = monde(n_mq=0, n_bq=0)
        d["zones"] += [{"ext_key": "VC/gren", "parent": "VC", "niveau": "archipel", "pays": "VC", "nom": "Grenadines"}]
        d["par_cle"] = {z["ext_key"]: z for z in d["zones"]}
        d["chemins"]["VC/gren"] = "/fr/svg/grenadines/"
        d["lieux"] = [{"ext_key": f"g{i}", "zone_key": "VC/gren", "nom": f"Cay {i:02d}", "type": "mouillage"} for i in range(10)]
        d["lieux"].append({"ext_key": "sv", "zone_key": "VC", "nom": "Wallilabou", "type": "mouillage"})
        c = classement.calculer(d, {x["ext_key"]: score(7.0) for x in d["lieux"]})
        self.assertEqual((c["rangs"]["g0"]["zone"], c["rangs"]["g0"]["n"]), ("VC/gren", 10))
        self.assertEqual((c["rangs"]["sv"]["zone"], c["rangs"]["sv"]["n"]), (None, 11))
        self.assertNotIn("VC", c["par_zone"])

    def test_ex_aequo_puis_confiance(self):
        d = monde()
        scores = {f"mq{i}": score(6.0) for i in range(12)}
        scores["mq0"] = score(8.0, part=0.6)
        scores["mq1"] = score(8.0, part=0.9)  # même note, plus de critères connus : devant
        scores["mq2"] = score(8.0, part=0.9)
        c = classement.calculer(d, scores)
        self.assertEqual((c["rangs"]["mq1"]["rang"], c["rangs"]["mq1"]["ex_aequo"]), (1, True))
        self.assertEqual((c["rangs"]["mq2"]["rang"], c["rangs"]["mq2"]["ex_aequo"]), (1, True))
        self.assertEqual((c["rangs"]["mq0"]["rang"], c["rangs"]["mq0"]["ex_aequo"]), (3, False))
        self.assertEqual(c["rangs"]["mq3"]["rang"], 4)
        self.assertIn("ex æquo", classement.libelle(c["rangs"]["mq1"]))

    def test_top_10_des_30(self):
        d = monde(n_mq=30)
        c = classement.calculer(d, {f"mq{i}": score(9.0 - i * 0.1) for i in range(30)})
        self.assertTrue(c["rangs"]["mq9"]["top"])
        self.assertFalse(c["rangs"]["mq10"]["top"])

    def test_palmares_inclut_les_estimees_sans_rang(self):
        """Le palmarès liste toutes les notes admissibles, estimées comprises, sans rang ; interdit et avis officiel exclus."""
        d = monde(n_mq=3)
        scores = {"mq0": score(6.1, "elevee"), "mq1": score(8.0, "estimee"), "mq2": score(7.3, "estimee")}
        c = classement.calculer(d, scores)
        self.assertEqual(classement.palmares(d["lieux"], c), ["mq0", "mq1", "mq2"])  # classée d'abord, puis les estimées
        self.assertNotIn("mq1", c["rangs"])
        self.assertNotIn("mq2", c["rangs"])
        scores["mq3"] = score(9.0, interdit=True)
        c = classement.calculer(d, scores)
        self.assertNotIn("mq3", classement.palmares(d["lieux"], c))


if __name__ == "__main__":
    unittest.main()
