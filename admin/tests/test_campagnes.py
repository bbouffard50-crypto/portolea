"""python3 -m unittest admin/tests/test_campagnes.py

Vue « Campagnes » : envois et relances du programme de Gmail (D098), lus par son application web.
"""
import io
import json
import sys
import unittest
from datetime import datetime
from pathlib import Path

ICI = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ICI), str(ICI.parent / "site")]
import campagnes  # noqa: E402

ms = lambda iso: int(datetime.fromisoformat(iso).timestamp() * 1000)


def message(id, rang, quand, statut=None, le=None, repondu=False, a="contact@punch-croisieres.com", org="Punch Croisières"):
    return {"id": id, "fil": id[:-1] + "1", "rang": rang, "quand": quand, "a": a, "org": org,
            "objet": ("Re: " if rang > 1 else "") + "Où aller en 7 nuits depuis Le Marin ?", "statut": statut, "le": le,
            "repondu": repondu}


ETAT = {"maintenant": ms("2027-01-05T13:20:00+01:00"), "actif": True, "messages": [
    message("lot-1/1/1", 1, "2026-12-15T13:08:00+01:00", "envoyé", ms("2026-12-15T13:15:00+01:00")),
    message("lot-1/1/2", 2, "2027-01-05T13:08:00+01:00"),                                  # heure passée : en cours d'envoi
    message("lot-1/1/3", 3, "2027-01-12T13:08:00+01:00"),
    message("lot-1/2/1", 1, "2026-12-15T13:32:00+01:00", "envoyé", ms("2026-12-15T13:45:00+01:00"), True,
            "info@mermerlocation.com", "Mermer Location"),
    message("lot-1/2/2", 2, "2027-01-05T13:32:00+01:00", repondu=True, a="info@mermerlocation.com", org="Mermer Location"),
    message("lot-1/3/1", 1, "2026-12-15T09:10:00+01:00", "manqué", a="info@belle-croisiere.com", org="Belle Croisière"),
    message("lot-1/3/2", 2, "2027-01-05T09:10:00+01:00", "premier message non envoyé", a="info@belle-croisiere.com",
            org="Belle Croisière"),
]}


class Campagnes(unittest.TestCase):
    def test_un_contact_par_ligne_dans_l_ordre_des_premiers_messages(self):
        r = campagnes.resumer(ETAT)
        self.assertEqual([c["org"] for c in r["contacts"]], ["Belle Croisière", "Punch Croisières", "Mermer Location"])
        punch = r["contacts"][1]
        self.assertEqual([(x["rang"], x["etat"]) for x in punch["messages"]], [(1, "envoye"), (2, "en_cours"), (3, "prevu")])
        self.assertEqual(punch["messages"][0]["le"], "2026-12-15T12:15:00+00:00")
        self.assertFalse(punch["repondu"])

    def test_reponse_annule_les_relances_retard_et_premier_manque(self):
        r = campagnes.resumer(ETAT)
        mermer, belle = r["contacts"][2], r["contacts"][0]
        self.assertTrue(mermer["repondu"])
        self.assertEqual(mermer["messages"][1]["etat"], "annule")
        self.assertEqual([x["etat"] for x in belle["messages"]], ["manque", "annule"])
        self.assertEqual(belle["messages"][1]["raison"], "premier message non envoyé")

    def test_comptes_et_prochains_envois(self):
        r = campagnes.resumer(ETAT)
        self.assertEqual(r["compte"], {"envoyes": 2, "a_venir": 2, "relances_a_venir": 2, "annules": 2, "manques": 1, "repondu": 1})
        self.assertEqual([(x["org"], x["rang"]) for x in r["prochains"]], [("Punch Croisières", 2), ("Punch Croisières", 3)])
        self.assertTrue(r["actif"])

    def test_lecture_par_l_application_web(self):
        lu = []
        def ouvrir(url, timeout):
            lu.append(url)
            return io.BytesIO(json.dumps(ETAT).encode())
        self.assertEqual(len(campagnes.lire("https://script.google.com/macros/s/x/exec?cle=k", ouvrir)["contacts"]), 3)
        self.assertEqual(lu, ["https://script.google.com/macros/s/x/exec?cle=k"])
        refus = lambda url, timeout: io.BytesIO(b'{"erreur": "cl\\u00e9 refus\\u00e9e"}')
        with self.assertRaisesRegex(ValueError, "refuse la lecture : clé refusée"):
            campagnes.lire("https://x/exec?cle=mauvaise", refus)

    def test_sans_adresse_un_message_qui_dit_quoi_faire(self):
        ancien = campagnes.page_compte.reglage
        campagnes.page_compte.reglage = lambda nom, defaut="": ""
        try:
            with self.assertRaisesRegex(ValueError, "PORTOLEA_CAMPAGNE_URL"):
                campagnes.lire()
        finally:
            campagnes.page_compte.reglage = ancien


if __name__ == "__main__":
    unittest.main()
