"""python3 -m unittest discover -s etl/tests

Agent des vidéos (D085) : choix des vidéos, URL à la seconde, vérification des propositions, contradictions et vidéos hors
sujet, et séparation de ses lignes d'avec celles de l'agent web. Sans réseau ni CLI.
"""
import json
import sys
import unittest
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path[:0] = [str(ICI.parent), str(ICI.parent.parent / "site")]
import completer_ia as ci  # noqa: E402
import videos_faits as vf  # noqa: E402

A, B, C = "aaaaaaaaaaa", "bbbbbbbbbbb", "ccccccccccc"
VIDEOS = [{"id": A, "format": "video", "duree": 600}, {"id": B, "format": "video", "duree": 300},
          {"id": C, "format": "short", "duree": 20}]
DOSS = {"nom": "Anse Test", "connu": {"fond": "sable (Nature du fond)"},
        "manquants": [{"champ": "profondeur", "libelle": "Profondeur", "genre": "texte"},
                      {"champ": "amarrage", "libelle": "Amarrage", "genre": "multi"}]}


class Choix(unittest.TestCase):
    def test_retenues_sans_les_shorts(self):
        self.assertEqual([v["id"] for v in vf.retenues(VIDEOS)], [A, B])
        self.assertEqual(len(vf.retenues([{"id": str(i), "format": "video", "duree": 90} for i in range(9)])), vf.MAX_VIDEOS)

    def test_dossier_donne_les_adresses(self):
        d = vf.dossier(DOSS, vf.retenues(VIDEOS))
        self.assertEqual(d["videos"][0]["url"], vf.WATCH + A)
        self.assertEqual(d["manquants"], DOSS["manquants"])

    def test_consigne_et_schema(self):
        self.assertNotIn("DU_BASSIN", vf.CONSIGNE)
        self.assertEqual(vf.SCHEMA["properties"]["verdict"]["enum"], list(vf.VERDICTS))
        self.assertIn("seconde", vf.SCHEMA["properties"]["propositions"]["items"]["required"])


class Reponse(unittest.TestCase):
    """La réponse de Gemini pour une vidéo prend la forme d'une réponse d'escale : adresse à la seconde dite, dans la durée."""
    VIDEO = {"id": A, "url": vf.WATCH + A, "titre": "t", "date": "2025-01-01", "duree_s": 600}

    def test_adresse_a_la_seconde(self):
        r = vf.reponse_de(self.VIDEO, {"verdict": "ce_lieu", "raison": "r", "contradictions": [],
                                       "propositions": [{"champ": "profondeur", "valeur": "5", "confiance": "haute", "seconde": 95, "justification": "j"},
                                                        {"champ": "amarrage", "valeur": "bouee", "confiance": "haute", "seconde": 9000, "justification": "j"},
                                                        {"champ": "fond", "valeur": "sable", "confiance": "haute", "justification": "j"}]})
        self.assertEqual(r["videos"], [{"id": A, "verdict": "ce_lieu", "raison": "r"}])
        self.assertEqual([p["url"] for p in r["propositions"]], [f"{vf.WATCH}{A}&t=95s", vf.WATCH + A, vf.WATCH + A])
        props, _, _ = vf.verifier(r, DOSS, [{"id": A, "format": "video", "duree": 600}], ci.CIBLES)
        self.assertEqual([(p["champ"], p["url"]) for p in props], [("profondeur", f"{vf.WATCH}{A}&t=95s"), ("amarrage", vf.WATCH + A)])

    def test_memorisee_video_par_video(self):
        import tempfile
        from unittest import mock
        with tempfile.TemporaryDirectory() as dossier, mock.patch.object(vf, "MEMOIRE", Path(dossier)):
            r = vf.reponse_de(self.VIDEO, {"verdict": "autre_lieu", "raison": "Nouvelle-Calédonie", "propositions": [], "contradictions": []})
            self.assertEqual(len(vf.memoriser("lieu/x", [A], r, "gemini", "2026-12-22")), 1)
            self.assertEqual(vf.lecture("lieu/x", A)["verdict"], "autre_lieu")
            self.assertEqual(vf.verifier(vf.recomposer("lieu/x", [A]), DOSS, [{"id": A, "format": "video", "duree": 600}], ci.CIBLES)[2],
                             [{"id": A, "raison": "Nouvelle-Calédonie"}])


class Memoire(unittest.TestCase):
    """Une vidéo lue une fois pour un lieu ne l'est plus ; la réponse de l'escale se recompose depuis ses vidéos."""
    REPONSE = {"videos": [{"id": A, "verdict": "ce_lieu", "raison": "filmé"}, {"id": B, "verdict": "illisible", "raison": "page vide"}],
               "propositions": [{"champ": "profondeur", "valeur": "5", "confiance": "haute", "url": f"{vf.WATCH}{A}&t=95s", "justification": "j"}],
               "contradictions": [{"champ": "fond", "valeur": "herbier", "url": f"{vf.WATCH}{A}&t=120s", "justification": "j"}]}

    def test_memoriser_puis_recomposer(self):
        import tempfile
        from datetime import date, timedelta
        from unittest import mock
        jour = date.today()  # 29/12 : la date de lecture suit le jour du test, sinon l'illisible B expirait après ILLISIBLE_JOURS
        with tempfile.TemporaryDirectory() as dossier, mock.patch.object(vf, "MEMOIRE", Path(dossier)):
            ecrits = vf.memoriser("lieu/x", [A, B, C], self.REPONSE, "haiku", jour.isoformat())
            self.assertEqual(sorted(f.name for f in ecrits), sorted([f"{A}.json", f"{B}.json"]))  # C sans verdict : à relire
            self.assertEqual(vf.lecture("lieu/x", A)["propositions"][0]["valeur"], "5")
            self.assertIsNone(vf.lecture("lieu/y", A))  # un autre lieu relit la vidéo
            self.assertIsNone(vf.lecture("lieu/x", C))
            self.assertIsNotNone(vf.lecture("lieu/x", B, jour + timedelta(days=3)))  # illisible : retentée après ILLISIBLE_JOURS
            self.assertIsNone(vf.lecture("lieu/x", B, jour + timedelta(days=vf.ILLISIBLE_JOURS)))
            r = vf.recomposer("lieu/x", [A, B, C])
            self.assertEqual([v["verdict"] for v in r["videos"]], ["ce_lieu", "illisible"])
            self.assertEqual(len(r["propositions"]), 1)
            self.assertEqual(vf.verifier(r, DOSS, VIDEOS, ci.CIBLES)[0][0]["url"], f"{vf.WATCH}{A}&t=95s")
            vf.memoriser("lieu/y", [A], {"videos": [{"id": A, "verdict": "autre_lieu", "raison": "r"}], "propositions": [], "contradictions": []},
                         "haiku", (jour + timedelta(days=1)).isoformat())
            self.assertEqual(sorted(json.loads((Path(dossier) / f"{A}.json").read_text())["lieux"]), ["lieu/x", "lieu/y"])



class Url(unittest.TestCase):
    def test_seconde_gardee_dans_la_duree(self):
        self.assertEqual(vf.url_video(f"https://www.youtube.com/watch?v={A}&t=95s", VIDEOS), f"{vf.WATCH}{A}&t=95s")
        self.assertEqual(vf.url_video(f"https://youtu.be/{B}?t=40", VIDEOS), f"{vf.WATCH}{B}&t=40s")
        self.assertEqual(vf.url_video(f"https://www.youtube.com/watch?v={B}&t=900s", VIDEOS), vf.WATCH + B)

    def test_video_inconnue_refusee(self):
        self.assertEqual(vf.url_video("https://www.youtube.com/watch?v=zzzzzzzzzzz&t=3s", VIDEOS), "")
        self.assertEqual(vf.url_video("https://example.com/", VIDEOS), "")


class Verifier(unittest.TestCase):
    def reponse(self):
        return {"videos": [{"id": A, "verdict": "ce_lieu", "raison": "mouillage filmé"},
                           {"id": B, "verdict": "autre_lieu", "raison": "Nouvelle-Calédonie"}],
                "propositions": [{"champ": "profondeur", "valeur": "5", "confiance": "haute", "url": f"{vf.WATCH}{A}&t=95s", "justification": "5 m annoncés"},
                                 {"champ": "amarrage", "valeur": "bouee", "confiance": "haute", "url": f"{vf.WATCH}{B}&t=10s", "justification": "autre lieu"},
                                 {"champ": "fond", "valeur": "herbier", "confiance": "haute", "url": f"{vf.WATCH}{A}&t=5s", "justification": "déjà connu"}],
                "contradictions": [{"champ": "fond", "valeur": "herbier", "url": f"{vf.WATCH}{A}&t=120s", "justification": "herbier dit à l'oral"},
                                   {"champ": "profondeur", "valeur": "9", "url": f"{vf.WATCH}{A}&t=1s", "justification": "pas connu"}]}

    def test_propositions_contradictions_hors_sujet(self):
        props, contras, hors = vf.verifier(self.reponse(), DOSS, VIDEOS[:2], ci.CIBLES)
        self.assertEqual([(p["champ"], p["valeur"], p["source"], p["url"]) for p in props],
                         [("profondeur", "5", "video", f"{vf.WATCH}{A}&t=95s")])  # pas la vidéo hors sujet, pas un champ connu
        self.assertEqual([(c["champ"], c["valeur_fiche"], c["valeur_video"]) for c in contras], [("fond", "sable (Nature du fond)", "herbier")])
        self.assertEqual(hors, [{"id": B, "raison": "Nouvelle-Calédonie"}])

    def test_sans_verdict_rien(self):
        r = self.reponse()
        r["videos"] = []
        self.assertEqual(vf.verifier(r, DOSS, VIDEOS[:2], ci.CIBLES), ([], [], []))


class Fusion(unittest.TestCase):
    def test_chaque_agent_remplace_ses_lignes(self):
        anciennes = [{"lieu": "x", "champ": "fond", "valeur": "sable", "source": "web", "relu": "oui"},
                     {"lieu": "x", "champ": "eau", "valeur": "claire", "source": "video", "relu": "oui"},
                     {"lieu": "y", "champ": "eau", "valeur": "trouble", "source": "video", "relu": ""}]
        video = ci.fusionner(anciennes, [{"lieu": "x", "champ": "eau", "valeur": "claire", "source": "video"}], {"x"}, video=True)
        self.assertEqual([(r["lieu"], r["source"], r["relu"]) for r in video], [("x", "web", "oui"), ("y", "video", ""), ("x", "video", "oui")])
        web = ci.fusionner(anciennes, [], {"x"})
        self.assertEqual([(r["lieu"], r["source"]) for r in web], [("x", "video"), ("y", "video")])

    def test_un_nouveau_passage_garde_la_source_des_valeurs_acceptees(self):
        anciennes = [{"lieu": "x", "champ": "eau", "valeur": "claire", "source": "video", "relu": "oui"},
                     {"lieu": "x", "champ": "plage", "valeur": "belle", "source": "video", "relu": ""}]
        o = vf.fusionner(anciennes, [{"lieu": "x", "champ": "calme", "valeur": "silencieux", "source": "video"}], {"x"})
        self.assertEqual([(r["champ"], r["relu"]) for r in o], [("eau", "oui"), ("calme", "")])


if __name__ == "__main__":
    unittest.main()
