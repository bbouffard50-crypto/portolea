"""python3 -m unittest discover -s admin/tests

File de modération (D042, lot 3) : assemblage de la file, décisions envoyées à Supabase, refus ; Supabase simulé."""
import copy
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import moderation  # noqa: E402

CONFIG = {"url": "https://x.supabase.co", "service": "secret"}


class Simulateur:
    """Répond aux chemins de l'API REST comme Supabase, et garde ce qu'on lui envoie."""
    def __init__(self):
        self.appels = []
        self.avis = [{"id": 7, "membre_id": "u1", "ext_key": "mq/anse-noire", "note": 4, "texte": "Bonne tenue.", "langue": "fr",
                      "visite": "2026-10-01", "conditions": {}, "criteres": {"roulis": "leger", "paysage": "tres_beau"}, "faits": {"fond": ["sable"]},
                      "services": ["gazole"], "bateau": None, "statut": "en_relecture", "cree_le": "2026-11-25T10:00:00+00:00",
                      "profils": {"pseudo": "Ben", "role": "membre"}},
                     {"id": 8, "membre_id": "u2", "ext_key": "x", "note": 2, "texte": "Sehr unruhig bei Nordwind, nachts laut.", "langue": "de",
                      "visite": "2026-09-01", "conditions": {}, "criteres": {}, "faits": {}, "services": [], "bateau": None, "statut": "en_relecture",
                      "cree_le": "2026-11-25T11:00:00+00:00", "profils": {"pseudo": "Klaus", "role": "confiance"}}]
        self.photos = [{"id": 3, "membre_id": "u1", "ext_key": "mq/anse-noire", "chemin": "u1/abc.webp", "largeur": 1200, "hauteur": 800,
                        "legende": None, "statut": "en_relecture", "cree_le": "2026-11-25T10:01:00+00:00", "profils": None}]

    def __call__(self, chemin, methode="GET", corps=None, prefer=None, config=None):
        self.appels.append((methode, chemin, corps))
        if methode == "PATCH":
            return [{"id": int(chemin.rsplit("eq.", 1)[1]), **corps}]
        if chemin == "/rest/v1/avis?select=statut":
            return [{"statut": "en_relecture"}, {"statut": "en_relecture"}, {"statut": "publie"}, {"statut": "refuse"}]
        if chemin.startswith("/rest/v1/avis?select=*,profils!membre_id(pseudo,role)&order=cree_le.desc&limit=300"):  # copies : comme une réponse HTTP
            return copy.deepcopy([a for a in self.avis if "statut=eq." not in chemin or a["statut"] == chemin.rsplit("statut=eq.", 1)[1]])
        if chemin.startswith("/rest/v1/avis?select=membre_id,statut"):
            return [{"membre_id": "u1", "statut": "publie"}, {"membre_id": "u1", "statut": "publie"}, {"membre_id": "u1", "statut": "refuse"}]
        if chemin.startswith("/rest/v1/avis?select=*"):
            return copy.deepcopy(self.avis)
        if chemin.startswith("/rest/v1/photos?select=*"):
            return copy.deepcopy(self.photos)
        if chemin.startswith("/rest/v1/suggestions") or chemin.startswith("/rest/v1/signalements"):
            return []
        if chemin.startswith("/rest/v1/avis_traductions?select=avis_id,texte&langue=eq.fr&avis_id=in.(8)"):
            return [{"avis_id": 8, "texte": "Très agité par vent de nord, bruyant la nuit."}]
        if chemin.startswith("/storage/v1/object/sign/photos/"):
            return {"signedURL": "/object/sign/photos/u1/abc.webp?token=t"}
        if chemin.startswith("/rest/v1/photos?select=id,avis_id"):  # photos des avis listés
            return [{"id": 3, "avis_id": 7, "ext_key": "mq/anse-noire", "chemin": "u1/abc.webp", "legende": None, "statut": "en_relecture"},
                    {"id": 4, "avis_id": 7, "ext_key": "mq/anse-noire", "chemin": "u1/def.webp", "legende": "Plage", "statut": "publie"}]
        if chemin == "/storage/v1/object/sign/photos":  # signature groupée
            return [{"path": p, "signedURL": f"/object/sign/photos/{p}?token=t"} for p in corps["paths"]]
        raise AssertionError(chemin)


class File(unittest.TestCase):
    def test_file_assemblee(self):
        sim = Simulateur()
        with mock.patch.object(moderation, "appeler", sim):
            f = moderation.file(CONFIG, fondateur={"mq/anse-noire": {"roulis": "calme", "eau": "claire"}})
        self.assertEqual(f["total"], 3)
        self.assertIsNone(f["avis"][0]["traduction_fr"])
        self.assertEqual(f["avis"][1]["traduction_fr"], "Très agité par vent de nord, bruyant la nuit.")
        a = f["avis"][0]
        self.assertEqual((a["pseudo"], a["role"]), ("Ben", "membre"))
        self.assertEqual(a["historique"], {"publie": 2, "refuse": 1})
        self.assertEqual(a["fiche"], {"roulis": "calme"})  # seules les valeurs de la fiche face aux critères proposés
        self.assertNotIn("profils", a)
        p = f["photos"][0]
        self.assertEqual(p["pseudo"], "membre supprimé")
        self.assertEqual(p["url"], "https://x.supabase.co/storage/v1/object/sign/photos/u1/abc.webp?token=t")
        self.assertEqual(f["libelles"]["valeurs"]["roulis:leger"], "Léger roulis")
        self.assertEqual(f["libelles"]["services"]["gazole"], "Gazole")
        self.assertEqual([m for m, _ in f["libelles"]["motifs"]][:2], ["hors_sujet", "injurieux"])
        self.assertEqual([c for m, c, _ in sim.appels if m == "GET"][0], "/rest/v1/avis?select=*,profils!membre_id(pseudo,role)&statut=eq.en_relecture&order=cree_le")

    def test_photos_des_avis(self):
        sim = Simulateur()
        avis = [{"id": 7}, {"id": 8}]
        with mock.patch.object(moderation, "appeler", sim):
            moderation.joindre_photos(avis, CONFIG, galeries={"mq/anse-noire": [{"id": "x", "avis_photo": 4}]})
        self.assertEqual([(p["id"], p["sur_fiche"]) for p in avis[0]["photos"]], [(3, False), (4, True)])
        self.assertEqual(avis[0]["photos"][1]["url"], "https://x.supabase.co/storage/v1/object/sign/photos/u1/def.webp?token=t")
        self.assertEqual(avis[1]["photos"], [])
        self.assertEqual(len([c for _, c, _ in sim.appels if c.startswith("/storage")]), 1)  # une seule signature pour toutes

    def test_vue_avis(self):
        sim = Simulateur()
        with mock.patch.object(moderation, "appeler", sim), mock.patch.object(moderation.attributs_mouillage, "corrections", lambda: {}):
            tout = moderation.lister_avis(None, CONFIG)
            attente = moderation.lister_avis("en_relecture", CONFIG)
            inconnu = moderation.lister_avis("n_importe_quoi", CONFIG)
        self.assertEqual(tout["comptes"], {"en_relecture": 2, "publie": 1, "refuse": 1, "retire": 0})
        self.assertEqual(tout["total"], 4)
        self.assertEqual([a["id"] for a in tout["avis"]], [7, 8])
        self.assertEqual(tout["avis"][0]["pseudo"], "Ben")
        self.assertEqual(tout["avis"][0]["historique"], {"publie": 2, "refuse": 1})
        self.assertNotIn("profils", tout["avis"][0])
        self.assertEqual(len(attente["avis"]), 2)
        self.assertEqual(len(inconnu["avis"]), 2)  # statut inconnu : pas de filtre
        self.assertIn("/rest/v1/avis?select=*,profils!membre_id(pseudo,role)&order=cree_le.desc&limit=300&statut=eq.en_relecture", [c for _, c, _ in sim.appels])
        js = (Path(__file__).resolve().parent.parent / "moderation.js").read_text(encoding="utf-8")
        for attendu in ("'api/avis?statut='", "function chargerAvis", "x.statut !== 'en_relecture'", "b('Retirer', null, true)", "$('av-statut')", "$('av-q')", "zoneMsg()"):
            self.assertIn(attendu, js, attendu)
        html = (Path(__file__).resolve().parent.parent / "index.html").read_text(encoding="utf-8")
        for attendu in ('id="voir-avis"', 'id="vue-avis"', 'id="av-statut"', '<option value="en_relecture">'):
            self.assertIn(attendu, html, attendu)

    def test_decisions(self):
        sim = Simulateur()
        with mock.patch.object(moderation, "appeler", sim):
            ligne = moderation.decider({"genre": "avis", "id": 7, "action": "publier"}, CONFIG)
            self.assertEqual(ligne["statut"], "publie")
            self.assertEqual(sim.appels[-1], ("PATCH", "/rest/v1/avis?id=eq.7", {"statut": "publie", "motif_refus": None}))
            moderation.decider({"genre": "avis", "id": "7", "action": "corriger", "texte": " Bonne tenue dans le sable. "}, CONFIG)
            self.assertEqual(sim.appels[-1][2], {"statut": "publie", "motif_refus": None, "texte": "Bonne tenue dans le sable."})
            moderation.decider({"genre": "photo", "id": 3, "action": "refuser", "motif": "Photo non conforme"}, CONFIG)
            self.assertEqual(sim.appels[-1], ("PATCH", "/rest/v1/photos?id=eq.3", {"statut": "refuse", "motif_refus": "Photo non conforme"}))
            moderation.decider({"genre": "signalement", "id": 1, "action": "traiter", "reponse": "Avis retiré."}, CONFIG)
            self.assertEqual(sim.appels[-1], ("PATCH", "/rest/v1/signalements?id=eq.1", {"statut": "traite", "reponse": "Avis retiré."}))
            moderation.decider({"genre": "suggestion", "id": 2, "action": "accepter"}, CONFIG)
            self.assertEqual(sim.appels[-1][2], {"statut": "publie", "motif_refus": None})

    def test_refus(self):
        sim = Simulateur()
        with mock.patch.object(moderation, "appeler", sim):
            for entree in ({"genre": "avis", "id": 7, "action": "accepter"}, {"genre": "x", "id": 7, "action": "publier"},
                           {"genre": "avis", "action": "publier"}, {"genre": "avis", "id": 7, "action": "refuser"},
                           {"genre": "avis", "id": 7, "action": "corriger", "texte": ""}):
                with self.assertRaises(ValueError, msg=entree):
                    moderation.decider(entree, CONFIG)
        self.assertEqual(sim.appels, [])  # rien n'est parti
        with self.assertRaises(ValueError) as cm:
            moderation.appeler("/rest/v1/avis", config={"url": "https://x.supabase.co", "service": ""})
        self.assertIn("_SUPABASE_SERVICE=", str(cm.exception))  # le préfixe suit le nom du projet


if __name__ == "__main__":
    unittest.main()
