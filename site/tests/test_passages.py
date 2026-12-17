"""python3 -m unittest discover -s site/tests

Tables des itinéraires (D040) : horaires lisibles, ponts, accès par les ponts, clearance, formalités, vent moyen, et
cohérence avec les escales et le graphe de navigation publié.
"""
import json
import re
import sys
import unittest
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent))
import donnees  # noqa: E402
import itineraire_donnees  # noqa: E402
import passages  # noqa: E402

LIEUX = {x["ext_key"]: x for x in donnees.charger()["lieux"]}
GRAPHE = itineraire_donnees.graphe_monde()  # D116 : les graphes des cinq bassins
# Escales que le graphe ne relie pas encore : port au fond d'une rivière ou d'une rade que le fond au zoom 7 ferme (D116)
SANS_ACCES = {"pacifique-guides/australie/Brisbane", "pacifique-guides/australie/Sydney"}


class Horaires(unittest.TestCase):
    def test_plages_par_jour(self):
        h = passages.horaires("lun-ven 08:00-12:00,13:00-16:30; sam 08:00-12:00")
        self.assertEqual(h[0], [(480, 720), (780, 990)])
        self.assertEqual(h[5], [(480, 720)])
        self.assertNotIn(6, h)
        self.assertEqual(sorted(passages.horaires("tlj 08:00-18:00")), list(range(7)))
        self.assertEqual(passages.horaires(""), {})

    def test_ouvertures_et_jours(self):
        self.assertEqual(passages.heures("08:30,10:30,16:00"), [510, 630, 960])
        self.assertEqual(passages.heures(""), [])
        self.assertEqual(passages.jours("lun-sam"), [0, 1, 2, 3, 4, 5])
        self.assertEqual(passages.jours("sam,dim"), [5, 6])

    def test_saisie_illisible_refusee(self):
        for texte in ("lun-ven 8h-12h", "lun-ven 12:00-08:00", "lundi 08:00-12:00"):
            with self.assertRaises(ValueError):
                passages.horaires(texte)
        with self.assertRaises(ValueError):
            passages.heures("25:00")


class Tables(unittest.TestCase):
    def test_ponts(self):
        ponts = {p["cle"]: p for p in passages.ponts()}
        simpson = ponts["simpson-bay"]
        self.assertEqual((simpson["entree"], simpson["sortie"]), ([570, 690, 840, 1020], [510, 630, 960]))
        self.assertEqual(simpson["tirant_air_ferme_m"], 2.4)
        self.assertEqual(ponts["gabarre"]["etat"], "ferme")
        for p in ponts.values():
            self.assertTrue(9 < p["lat"] < 28 and -86 < p["lon"] < -58.5, p["cle"])
            self.assertTrue(p["source"].startswith("https://") and p["verifie_le"], p["cle"])
            if p["etat"] == "ouvert":
                self.assertTrue(p["entree"] and p["sortie"] and p["jours"], p["cle"])

    def test_acces_par_les_ponts(self):
        ponts = {p["cle"] for p in passages.ponts()}
        acces = passages.acces_ponts()
        self.assertEqual(acces["caraibes-gps/3.05/Marina Royale"], [["sandy-ground"], ["simpson-bay", "causeway"]])
        for lieu, suites in acces.items():
            self.assertIn(lieu, LIEUX)
            self.assertIn(lieu, GRAPHE["lieux"])
            self.assertTrue(all(p in ponts for suite in suites for p in suite), lieu)

    def test_clearance(self):
        points = passages.clearance()
        self.assertEqual(len({c["cle"] for c in points}), len(points))
        par_cle = {c["cle"]: c for c in points}
        self.assertEqual(par_cle["le-marin"]["horaires"][6], [(480, 750)])
        self.assertEqual(par_cle["anses-d-arlet"]["horaires"][2], [(480, 780)])  # mercredi : le matin seulement
        self.assertNotIn(6, par_cle["les-saintes"]["horaires"])  # fermé le dimanche
        self.assertEqual(par_cle["saint-pierre"]["horaires"], {})  # point agréé, heures non publiées
        self.assertEqual(par_cle["clifton"]["fiabilite"], "non_verifie")
        for c in points:
            self.assertTrue(c["source"].startswith("https://") and c["verifie_le"], c["cle"])
            if c["lieu"]:
                self.assertEqual(LIEUX[c["lieu"]]["zone_key"][:2], c["pays"], c["cle"])
                if c["lieu"] not in SANS_ACCES:
                    self.assertIn(c["lieu"], GRAPHE["lieux"], c["cle"])
        self.assertEqual({c["cle"] for c in points if c["sens"] == "sortie"}, {"prickly-bay"})  # Grenade : on entre à St George's ou à Tyrrel Bay
        self.assertTrue(par_cle["le-marin"]["lieu"].endswith("/Le Marin, port de plaisance"))  # la capitainerie est au port, pas au mouillage
        self.assertEqual(len(par_cle["nelsons-dockyard"]["aussi"]), 3)  # Falmouth Harbour : on va au bureau à pied
        for c in points:
            for cle in c["aussi"]:  # escales de la baie du bureau, d'où l'on entre aussi dans le pays
                self.assertEqual(LIEUX[cle]["zone_key"][:2], c["pays"], cle)
            self.assertNotRegex(c["note"], r"(?i)non trouv|non publi|relevées|selon les sources|rapportés")  # une consigne, pas une note de recherche
        lies = [c["lieu"] for c in points if c["lieu"]]
        self.assertEqual(len(lies), len(set(lies)))  # un bureau par escale
        self.assertGreater(len(lies), 70)

    def test_formulaires_en_ligne(self):
        table, pays = passages.formulaires(), passages.formalites()
        bureaux = {c["cle"]: c for c in passages.clearance()}
        self.assertEqual(len({(r["pays"], r["lieu"], r["nom"]) for r in table}), len(table))
        for r in table:
            self.assertIn(r["pays"], pays, r["nom"])
            self.assertTrue(r["source"].startswith("https://") and r["verifie_le"], r["nom"])
            if r["lieu"]:
                self.assertEqual(bureaux[r["lieu"]]["pays"], r["pays"], r["nom"])
        # Une seule démarche de la douane pour les quatre îles françaises ; Gustavia ajoute celle de son port.
        francais = {r["url"] for r in table if r["pays"] in ("MQ", "GP", "MF", "BL") and r["type"] == "bateau_equipage"}
        self.assertEqual(len(francais), 1)
        self.assertEqual(len(passages.formulaires_du_lieu("BL", "gustavia", table)), 2)
        self.assertEqual(len(passages.formulaires_du_lieu("BL", "", table)), 1)
        self.assertTrue(any(r["nom"] == "SailClear" and r["statut"] == "obligatoire" for r in passages.formulaires_du_lieu("MS", "", table)))
        for sans in ("CU", "DO", "JM", "KY", "HT", "VE", "AI"):  # tout au bureau, ou système en ligne non confirmé pour un voilier
            self.assertEqual(passages.formulaires_du_lieu(sans, "", table), [], sans)
        spots = [x for x in LIEUX.values() if x["type"] in ("mouillage", "port_marina")]
        self.assertGreater(sum(1 for x in spots if passages.formulaires_du_lieu(x["zone_key"][:2], "", table)), 550)

    def test_formalites_et_territoires(self):
        table = passages.formalites()
        escales = {x["zone_key"][:2] for x in LIEUX.values() if x["type"] in ("mouillage", "port_marina", "reparation")}
        # D116 : l'itinéraire couvre les cinq bassins, chaque pays a sa ligne (sinon le moteur prend des valeurs « à confirmer »)
        self.assertEqual(escales - set(table), set())  # chaque pays qui a une escale a sa ligne
        self.assertTrue({c["pays"] for c in passages.clearance()} <= set(table))
        # Entre îles françaises, la douane n'a pas tranché par écrit : chaque île reste un territoire, par prudence.
        self.assertEqual(len({passages.territoire(p, table) for p in ("MQ", "GP", "MF", "BL")}), 4)
        self.assertEqual(passages.territoire("XX", table), "XX")  # pays sans ligne : son propre territoire
        self.assertEqual((table["LC"]["groupee_h"], table["LC"]["depart_sous_h"]), (24, 24))  # 72 h non confirmées : 24 h, comme pour un bateau de location
        self.assertEqual(table["DM"]["groupee_h"], 14 * 24)
        self.assertIsNone(table["VC"]["groupee_h"])
        self.assertEqual((table["BS"]["sortie"], table["US"]["sortie"], table["KY"]["sortie"]), ("non", "non", ""))
        self.assertEqual({p for p, r in table.items() if r["interne"] == "port"}, {"TT", "CU", "DO", "JM", "MA", "CV", "LK", "AL", "MY"})  # D122 : Albanie, Malaisie
        # Partout il faut aller droit au port d'entrée, sauf là où la déclaration se fait en ligne ou par application.
        self.assertEqual({p for p, r in table.items() if r["entree_directe"] == "non"}, {"MQ", "GP", "MF", "BL", "US", "PR", "VI", "GB", "IE", "JE", "MC"})  # D122 : Jersey (déclaration en ligne), Monaco
        # D116 : entre pays de l'Union européenne, ni douane ni Schengen ; l'Irlande, hors Schengen, garde son territoire
        self.assertEqual({p for p, r in table.items() if r["territoire"] == "UE"}, {"FR", "ES", "IT", "PT", "GR", "MT", "SI", "HR"})  # D122 : UE et Schengen
        self.assertFalse([p for p, r in table.items() if re.search(r"(?i)non trouv|non document|arrêté du", r["note"])])
        self.assertEqual(table["MS"]["preavis_h"], 24)
        for pays, r in table.items():
            self.assertTrue(r["source"].startswith("https://") and r["verifie_le"], pays)

    def test_vent_moyen(self):
        vent = passages.vent()
        martinique = [vent[(15.0, -61.0, mois)] for mois in range(1, 13)]
        self.assertTrue(all(60 <= direction <= 110 and 10 <= force <= 20 for direction, force in martinique), martinique)
        self.assertGreater(martinique[0][1], martinique[9][1])  # l'alizé de janvier est plus fort que celui d'octobre


if __name__ == "__main__":
    unittest.main()
