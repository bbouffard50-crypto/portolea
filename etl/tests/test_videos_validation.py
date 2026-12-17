"""Tests hors ligne des vidéos à valider par e-mail (etl/videos_validation.py, D092)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import completer_ia as ci  # noqa: E402
import revue_videos as rv  # noqa: E402
import videos_validation as vv  # noqa: E402


def video(i):
    return {"id": i, "format": "video", "titre": f"Titre {i}", "langue": "en", "chaine": "C", "date": "2025-01-01", "duree": 75}


class Validation(unittest.TestCase):
    def setUp(self):
        self.dossier = tempfile.TemporaryDirectory()
        d = Path(self.dossier.name)
        self.candidats, self.validees = d / "candidats.json", d / "validees.json"
        self.candidats.write_text(json.dumps({
            "k/a": {"fiche": "a-fiche", "nom": "Anse A", "videos": [video("a1"), video("a2")]},
            "k/b": {"fiche": "b-fiche", "nom": "Baie B", "videos": [video("b1")]},
            "k/c": {"fiche": "c-fiche", "nom": "Cay C", "videos": [video("c1")]}}), encoding="utf-8")
        self.validees.write_text(json.dumps({"k/c": [video("c1")]}), encoding="utf-8")
        for nom, valeur in (("CANDIDATS", self.candidats), ("VALIDEES", self.validees)):
            patch = mock.patch.object(rv, nom, valeur)
            patch.start()
            self.addCleanup(patch.stop)
        self.ia, self.ia_port = d / "ia.csv", d / "ia-port.csv"
        ligne = {"confiance": "haute", "url": "https://www.youtube.com/watch?v=a1&t=30s", "justification": "J", "date": "2026-12-07"}
        ci.ecrire([{"lieu": "k/a", "champ": "fond", "valeur": "sable", "source": "video", "relu": "", **ligne},
                   {"lieu": "k/a", "champ": "eau", "valeur": "non", "source": "video", "relu": "oui", **ligne},
                   {"lieu": "k/b", "champ": "fond", "valeur": "herbier", "source": "web", "relu": "", **ligne}], self.ia)
        ci.ecrire([{"lieu": "k/b", "champ": "carburant", "valeur": "oui", "source": "video", "relu": "", **ligne}], self.ia_port)
        patch = mock.patch.object(vv, "SORTIES", (("mouillage", self.ia, ci.CIBLES), ("port", self.ia_port, ci.CIBLES_PORT)))
        patch.start()
        self.addCleanup(patch.stop)

    def tearDown(self):
        self.dossier.cleanup()

    def test_attente_sans_les_escales_deja_vues_et_lot_stable(self):
        att = vv.attente()
        self.assertEqual([(x["cle"], x["video"]["id"]) for x in att["videos"]], [("k/a", "a1"), ("k/a", "a2"), ("k/b", "b1")])
        self.assertEqual(att["lot"], vv.attente()["lot"])

    def test_appliquer_garde_sauf_ecartees_et_ferme_les_escales_vues(self):
        att = vv.attente()
        self.assertEqual(vv.appliquer(att["videos"], {1, 2}), 1)
        res = json.loads(self.validees.read_text(encoding="utf-8"))
        self.assertEqual([v["id"] for v in res["k/a"]], ["a1"])
        self.assertEqual(res["k/b"], [])  # toutes écartées : l'escale n'est plus proposée
        self.assertEqual(vv.attente()["videos"], [])
        self.assertEqual(vv.appliquer(att["videos"], {1, 2}), 0)  # rejoué : rien en double

    def test_courriel_objet_clair_et_lien(self):
        objet, corps, texte = vv.courriel({**vv.attente(), "maj": []}, "https://portolea.com/api/videos?t=x&y")
        self.assertEqual(objet, "Portolea : 3 vidéos à valider (2 fiches)")
        self.assertIn('href="https://portolea.com/api/videos?t=x&amp;y"', corps)
        self.assertIn("Anse A : 2 vidéos", texte)
        self.assertIn("Baie B : 1 vidéo\n", texte)

    def test_lot_limite_a_des_escales_entieres(self):
        with mock.patch.object(vv, "LOT_MAX", 1):
            att = vv.attente()
        self.assertEqual([x["video"]["id"] for x in att["videos"]], ["a1", "a2"])
        self.assertEqual(att["total"], 3)
        self.assertIn("(encore 1 ensuite, dans les prochains mails)", vv.courriel(att, "u")[2])

    def test_mises_a_jour_des_videos_en_attente_seulement(self):
        maj = vv.attente()["maj"]
        self.assertEqual([(m["type"], m["lieu"], m["nom"], m["champ"], m["valeur"]) for m in maj],
                         [("mouillage", "k/a", "Anse A", "fond", "sable"), ("port", "k/b", "Baie B", "carburant", "oui")])
        self.assertEqual(maj[0]["fiche"], "a-fiche")
        self.assertNotEqual(vv.attente()["lot"], self._lot_sans_maj())  # une mise à jour change le lot

    def test_propositions_des_sites_le_lundi_seulement(self):
        lignes = ci.lire(self.ia_port) + [{"lieu": "k/b", "champ": "vhf", "valeur": "68", "source": "site", "relu": "",
                                           "url": "https://marina.gp", "justification": "Site officiel"}]
        ci.ecrire(lignes, self.ia_port)
        self.assertNotIn("vhf", [m["champ"] for m in vv.attente()["maj"]])  # en semaine : la page n'en montre aucune
        maj = vv.attente(sites=True)["maj"]
        self.assertIn(("vhf", "68"), [(m["champ"], m["valeur"]) for m in maj])
        self.assertEqual(vv.appliquer_maj(maj, {i for i, m in enumerate(maj) if m["champ"] == "vhf"}, {"mouillage": lambda k: (len(k), 0),
                                                                                                        "port": lambda k: (len(k), 0)}), (2, 1))
        self.assertEqual([r["relu"] for r in ci.lire(self.ia_port)], ["", "non"])  # refusée : jamais reproposée

    def _lot_sans_maj(self):
        with mock.patch.object(vv, "propositions", lambda sites=False: []):
            return vv.attente()["lot"]

    def test_appliquer_maj_refusees_jamais_reproposees(self):
        recu = {}
        acc = {t: (lambda k, t=t: recu.setdefault(t, k) and (len(k), 0)) for t in ("mouillage", "port")}
        self.assertEqual(vv.appliquer_maj(vv.attente()["maj"], {1}, acc), (1, 1))
        self.assertEqual(recu, {"mouillage": {("k/a", "fond", "sable")}})
        self.assertEqual([r["relu"] for r in ci.lire(self.ia_port)], ["non"])
        self.assertEqual([r["relu"] for r in ci.lire(self.ia)], ["", "oui", ""])  # acceptée par `acc`, simulé ici

    def test_courriel_videos_et_mises_a_jour(self):
        objet, corps, texte = vv.courriel(vv.attente(), "u")
        self.assertEqual(objet, "Portolea : 3 vidéos et 2 mises à jour de fiche à valider (2 fiches)")
        self.assertIn("Anse A : 2 vidéos, 1 mise à jour", texte)
        self.assertIn("Valider les vidéos et les mises à jour : u", texte)
        att = {"videos": [], "maj": vv.attente()["maj"][:1]}
        self.assertEqual(vv.courriel(att, "u")[0], "Portolea : 1 mise à jour de fiche à valider (1 fiche)")

    def test_courriel_singulier(self):
        att = {"videos": vv.attente()["videos"][2:]}
        self.assertEqual(vv.courriel(att, "u")[0], "Portolea : 1 vidéo à valider (1 fiche)")

    def test_alerte_des_sites_changes_ce_matin(self):
        from datetime import date
        etat = {"changements": [
            {"date": "2026-12-28", "url": "https://marina.gp/tarifs", "fiches": [["lieu", "k", "Marina", "port"]], "extraits": ["0,72€"]},
            {"date": "2026-12-27", "url": "https://hier.gp", "fiches": [["lieu", "h", "Hier", "port"]], "extraits": ["x"]}]}
        sites = vv.sites_changes(date(2026, 12, 28), etat, jours=0)
        self.assertEqual([x["url"] for x in sites], ["https://marina.gp/tarifs"])
        self.assertEqual(len(vv.sites_changes(date(2026, 12, 28), etat)), 2)  # la semaine
        self.assertTrue(vv.hebdo(date(2026, 12, 28)))  # un lundi
        self.assertFalse(vv.hebdo(date(2026, 12, 29)))
        objet, corps, texte = vv.courriel({"videos": [], "maj": [], "sites": sites}, "u")
        self.assertEqual(objet, "Portolea : des sites de vos fiches ont changé")
        self.assertIn('<a href="https://marina.gp/tarifs">', corps)
        self.assertNotIn("Valider", texte)  # rien à valider sur la page : pas de bouton
        att = {"videos": vv.attente()["videos"][2:], "sites": sites}
        self.assertEqual(vv.courriel(att, "u")[0], "Portolea : 1 vidéo à valider (1 fiche), 1 site changé")


if __name__ == "__main__":
    unittest.main()
