"""Tests hors ligne des mises à jour de fiche lues sur les sites surveillés (etl/propositions_sites.py)."""
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import completer_ia as ci  # noqa: E402
import propositions_sites as ps  # noqa: E402

CHAMPS = {c: {} for c in ps.FAITS["port"]}
EXTRAITS = ["Transient berths: USD 2.10 per foot per night, VHF channel 16 then 68.", "Fuel dock open daily 8:00–17:00."]


def p(champ, valeur, citation):
    return {"champ": champ, "valeur": valeur, "citation": citation}


class Controle(unittest.TestCase):
    def garder(self, *props, actuels=None):
        return ps.controler({"propositions": list(props)}, EXTRAITS, actuels or {}, ci.CIBLES_PORT, CHAMPS)

    def test_citation_exacte_et_nombre_dans_la_citation(self):
        r = self.garder(p("prix_montant", "2.10", "USD 2.10 per foot  per night"), p("prix_unite", "pied", "2.10 per foot"),
                        p("vhf", "68", "VHF channel 16 then 68"))
        self.assertEqual([(x["champ"], x["valeur"]) for x in r], [("prix_montant", "2.10"), ("prix_unite", "pied"), ("vhf", "68")])

    def test_citation_inventee_ou_nombre_absent(self):
        self.assertEqual(self.garder(p("prix_montant", "45", "USD 45 per night")), [])
        self.assertEqual(self.garder(p("prix_montant", "45", "USD 2.10 per foot per night")), [])

    def test_valeur_hors_referentiel_champ_non_permis_ou_inchangee(self):
        self.assertEqual(self.garder(p("prix_unite", "semaine", "per foot per night")), [])
        self.assertEqual(self.garder(p("fond", "sable", "Fuel dock open daily")), [])
        self.assertEqual(self.garder(p("vhf", "68", "VHF channel 16 then 68"), actuels={"vhf": "68"}), [])


class FausseIA:
    arret, appels = None, 0

    def __init__(self, reponse):
        self.reponse, self.consignes = reponse, []

    def _demander(self, genre, consigne, schema):
        self.consignes.append(consigne)
        return self.reponse


class Passage(unittest.TestCase):
    def test_propose_une_fois_et_marque_le_changement_lu(self):
        import donnees
        import fiche_auto
        d = donnees.charger()
        port = next(l for l in fiche_auto.escales(d, set()) if l["type"] == "port_marina")
        etat = {"changements": [{"date": "2026-12-20", "url": "https://marina.example/tarifs", "extraits": ["Nightly rate: 987 USD"],
                                 "fiches": [["lieu", port["ext_key"], port["nom"], "port"]]},
                                {"date": "2026-12-20", "url": "https://ile.example", "extraits": ["Rate 987"],
                                 "fiches": [["ile", port["zone_key"], "", "tourisme"]]}]}
        ia = FausseIA({"propositions": [p("prix_montant", "987", "Nightly rate: 987 USD")]})
        with tempfile.TemporaryDirectory() as t:
            anciens = ci.SORTIE, ci.SORTIE_PORT
            ci.SORTIE, ci.SORTIE_PORT = Path(t) / "m.csv", Path(t) / "p.csv"
            try:
                self.assertEqual(ps.run(etat, ia, date(2026, 12, 21), charger=lambda: d), 1)
                lignes = ci.lire(ci.SORTIE_PORT)
                self.assertEqual([(x["lieu"], x["champ"], x["valeur"], x["source"], x["relu"]) for x in lignes],
                                 [(port["ext_key"], "prix_montant", "987", "site", "")])
                self.assertIn("Nightly rate", lignes[0]["justification"])
                self.assertNotIn("Prix pour", lignes[0]["justification"])  # la valeur actuelle, sans le libellé du champ
                self.assertEqual(etat["changements"][0]["lu_ia"], "2026-12-21")
                self.assertNotIn("lu_ia", etat["changements"][1])  # page d'île : pas une fiche, rien à lire
                del etat["changements"][0]["lu_ia"]  # relu : la même proposition n'est pas ajoutée deux fois
                self.assertEqual(ps.run(etat, ia, date(2026, 12, 22), charger=lambda: d), 0)
            finally:
                ci.SORTIE, ci.SORTIE_PORT = anciens


class Acceptation(unittest.TestCase):
    def test_une_ligne_de_site_n_est_acceptee_que_par_le_choix_et_remplace(self):
        with tempfile.TemporaryDirectory() as t:
            chemin = Path(t) / "p.csv"
            ci.ecrire([{"lieu": "L", "champ": "vhf", "valeur": "68", "source": "site", "relu": ""},
                       {"lieu": "L", "champ": "places", "valeur": "40", "source": "web", "relu": ""}], chemin)
            ecrit = []
            ci.accepter_ports(chemin, ecrire_csv=ecrit.append)
            self.assertEqual([x["relu"] for x in ci.lire(chemin)], ["", "oui"])  # sans choix, la ligne du site attend
            ci.ap.corrections, avant = (lambda: {"L": {"vhf": "16"}}), ci.ap.corrections
            try:
                ci.accepter_ports(chemin, ecrire_csv=ecrit.append, seulement={("L", "vhf", "68")})
            finally:
                ci.ap.corrections = avant
            self.assertEqual(ecrit[-1]["L"]["vhf"], "68")  # la valeur du site remplace celle de la fiche

    def test_un_passage_de_l_agent_web_garde_les_lignes_du_site(self):
        anciennes = [{"lieu": "L", "champ": "vhf", "valeur": "68", "source": "site"}, {"lieu": "L", "champ": "fond", "valeur": "sable", "source": "web"}]
        r = ci.fusionner(anciennes, [], {"L"})
        self.assertEqual([x["source"] for x in r], ["site"])
        self.assertEqual([x["source"] for x in ci.fusionner(anciennes, [], {"L"}, video=True)], ["site", "web"])


if __name__ == "__main__":
    unittest.main()
