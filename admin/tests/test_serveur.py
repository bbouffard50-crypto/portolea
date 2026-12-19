"""python3 -m unittest discover -s admin/tests

Le serveur de l'admin sur un port libre, avec des fichiers de corrections et de médias temporaires : lecture, écriture, refus.
"""
import base64
import http.client
import io
import json
import shutil
import sys
import tempfile
import threading
import unittest
from datetime import date
from pathlib import Path
from unittest import mock
from urllib.parse import quote

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import serveur  # noqa: E402

corrections, donnees, services_port = serveur.corrections, serveur.donnees, serveur.services_port


class Serveur(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dossier = tempfile.TemporaryDirectory()
        tmp = Path(cls.dossier.name)
        cls.services_csv = tmp / "services-ports.csv"
        cls.patches = [mock.patch.object(corrections, "FICHIER", tmp / "corrections.json"),
                       mock.patch.object(serveur, "ACCES", tmp / "acces.json"),
                       mock.patch.object(services_port, "CORRECTIONS", cls.services_csv),
                       mock.patch.object(services_port.corrections, "__defaults__", (cls.services_csv,)),
                       mock.patch.object(serveur.services_ports, "RACINE", tmp),  # son message cite le CSV sous RACINE
                       mock.patch.object(serveur.fiche_auto, "PHOTOS_VALIDEES", tmp / "photos-escales.json"),
                       mock.patch.object(serveur.fiche_auto, "VIDEOS_VALIDEES", tmp / "videos-escales.json"),
                       mock.patch.object(serveur.medias.photos, "CACHE", tmp / "originaux"),
                       mock.patch.object(serveur.medias.photos, "SORTIE", tmp / "photos"),
                       mock.patch.object(serveur.page_lieu, "PHOTOS", tmp / "photos"),
                       mock.patch.object(serveur.attributs_mouillage, "CORRECTIONS", tmp / "attributs.csv"),
                       mock.patch.object(serveur.attributs_mouillage.corrections, "__defaults__", (tmp / "attributs.csv",))]
        for nom in ("photos-escales.json", "videos-escales.json"):
            shutil.copy(serveur.fiche_auto.ICI / "contenu" / nom, tmp / nom)
        for p in cls.patches:
            p.start()
        cls.http = serveur.http.server.ThreadingHTTPServer(("127.0.0.1", 0), serveur.Admin)
        cls.port = cls.http.server_port
        threading.Thread(target=cls.http.serve_forever, daemon=True).start()
        cls.cookie = ""
        code, _, entetes = cls.requete_brute("POST", "/api/connexion", {"identifiant": "fondateur", "mot": "un mot de passe"})
        assert code == 200, code  # première ouverture : crée l'accès
        cls.cookie = entetes["Set-Cookie"].split(";")[0]

    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown()
        for p in cls.patches:
            p.stop()
        cls.dossier.cleanup()

    @classmethod
    def requete_brute(cls, methode, chemin, corps=None, **entetes):
        hote = f"localhost:{cls.port}"
        entetes = {"Host": hote, "Origin": f"http://{hote}", "Content-Type": "application/json", "Cookie": cls.cookie, **entetes}
        c = http.client.HTTPConnection("127.0.0.1", cls.port, timeout=60)
        c.request(methode, chemin, body=None if corps is None else json.dumps(corps), headers=entetes)
        r = c.getresponse()
        corps = r.read()
        return r.status, json.loads(corps or b"{}") if r.getheader("Content-Type", "").startswith("application/json") else corps, r.headers

    def test_corps_trop_volumineux_refuse_avant_lecture(self):
        code, corps, _ = self.requete_brute("POST", "/api/connexion", None, **{"Content-Length": str(serveur.CORPS_MAX + 1)})
        self.assertEqual((code, corps["erreur"]), (413, "Envoi trop volumineux"))

    def requete(self, methode, chemin, corps=None, **entetes):
        code, corps, _ = self.requete_brute(methode, chemin, corps, **entetes)
        return code, corps if isinstance(corps, dict) or corps is None else None

    def lieu(self, etat, cle):
        return next(x for x in etat["lieux"] if x["k"] == cle)

    def formulaire(self, x, **kw):
        return {"k": x["k"], "nom": x["nom"], "sous_type": x["sous_type"], "zone_key": x["zone"], "lat": x["lat"], "lon": x["lon"],
                "coord_status": x["coord"], "note": x["note"], "statut_publication": x["pub"], **kw}

    def test_etat(self):
        code, etat = self.requete("GET", "/api/etat")
        self.assertEqual(code, 200)
        self.assertEqual(len(etat["lieux"]), len(serveur.imp.load()[1]))
        self.assertTrue(all(x["url"] for x in etat["lieux"] if x["pub"] == "publie"))

    def test_connexion(self):
        self.assertEqual(self.requete("GET", "/api/etat", Cookie="")[0], 401)
        self.assertEqual(self.requete("POST", "/api/lieu", {}, Cookie="portolea_admin=faux")[0], 401)
        self.assertEqual(self.requete("GET", "/admin.js", Cookie="")[0], 401)
        code, page, _ = self.requete_brute("GET", "/", Cookie="")
        self.assertIn(b'api/connexion', page)  # la page de connexion, l'accès existant déjà
        self.assertNotIn(b'data-creer', page)
        self.assertIn(b'id="deconnexion"', self.requete_brute("GET", "/")[1])  # connecté : l'admin
        with mock.patch.object(serveur, "ECHECS", []):
            for _ in range(5):
                self.assertEqual(self.requete("POST", "/api/connexion", {"identifiant": "fondateur", "mot": "faux"}, Cookie="")[0], 401)
            self.assertEqual(self.requete("POST", "/api/connexion", {"identifiant": "fondateur", "mot": "un mot de passe"}, Cookie="")[0], 429)
        code, _, entetes = self.requete_brute("POST", "/api/connexion", {"identifiant": "fondateur", "mot": "un mot de passe"}, Cookie="")
        autre = entetes["Set-Cookie"].split(";")[0]
        self.assertIn("HttpOnly", entetes["Set-Cookie"])
        self.assertEqual(self.requete("GET", "/api/etat", Cookie=autre)[0], 200)
        self.assertEqual(self.requete("POST", "/api/deconnexion", {}, Cookie=autre)[0], 200)
        self.assertEqual(self.requete("GET", "/api/etat", Cookie=autre)[0], 401)

    def test_refus(self):
        self.assertEqual(self.requete("GET", "/api/etat", Host="portolea.example")[0], 403)  # rebinding DNS
        self.assertEqual(self.requete("POST", "/api/construire", {}, Origin="https://autre.example")[0], 403)
        self.assertEqual(self.requete("POST", "/api/construire", {}, **{"Content-Type": "text/plain"})[0], 403)

    def test_renommer_un_lieu_garde_son_adresse(self):
        _, etat = self.requete("GET", "/api/etat")
        x = next(x for x in etat["lieux"] if x["type"] == "mouillage" and x["pub"] == "publie")
        code, r = self.requete("POST", "/api/lieu", self.formulaire(x, nom=f"{x['nom']} (corrigé)"))
        self.assertEqual(code, 200)
        apres = self.lieu(r["etat"], x["k"])
        self.assertEqual((apres["nom"], apres["url"]), (f"{x['nom']} (corrigé)", x["url"]))
        self.assertEqual(set(corrections.lire()["lieux"][x["k"]]), {"nom", "modifie_le"})
        self.requete("POST", "/api/lieu", self.formulaire(x))  # retour à la source : plus de correction
        self.assertNotIn(x["k"], corrections.lire()["lieux"])

    def test_erreur_lisible(self):
        _, etat = self.requete("GET", "/api/etat")
        code, r = self.requete("POST", "/api/lieu", self.formulaire(etat["lieux"][0], lat="45", coord_status="ok"))
        self.assertEqual(code, 400)
        self.assertIn("hors des bassins de ce pays", r["erreur"])  # D114 : le contrôle se fait par bassin du pays

    def test_nouveau_point_en_brouillon_hors_du_site(self):
        _, etat = self.requete("GET", "/api/etat")
        modele = etat["lieux"][0]
        code, r = self.requete("POST", "/api/lieu", self.formulaire(modele, k=None, nom="Anse d’essai", statut_publication="brouillon"))
        self.assertEqual(code, 200)
        self.assertTrue(r["k"].startswith("portolea/"))
        self.assertIsNone(self.lieu(r["etat"], r["k"])["url"])
        self.assertNotIn(r["k"], {x["ext_key"] for x in donnees.charger()["lieux"]})

    def test_texte_d_une_ile(self):
        _, etat = self.requete("GET", "/api/etat")
        z = next(z for z in etat["zones"] if z["niveau"] == "ile")
        code, r = self.requete("POST", "/api/zone", {"k": z["k"], "nom": z["nom"], "parent": z["parent"], "texte": "Une île."})
        self.assertEqual(code, 200)
        self.assertEqual(next(y for y in r["etat"]["zones"] if y["k"] == z["k"])["texte"], "Une île.")
        self.assertEqual(corrections.lire()["zones"][z["k"]]["texte"], "Une île.")

    def test_services_d_un_port(self):
        _, etat = self.requete("GET", "/api/etat")
        port = next(x for x in etat["lieux"] if x["type"] == "port_marina" and x["pub"] == "publie" and x["lat"])
        code, s = self.requete("GET", f"/api/services?lieu={quote(port['k'])}")
        self.assertEqual((code, set(s["auto"])), (200, {cle for cle, *_ in services_port.SERVICES}))
        code, _ = self.requete("POST", "/api/lieu", self.formulaire(port, services={"eau": "oui", "eau_tarif": "payant", "gazole": "non"}))
        self.assertEqual(code, 200)
        self.assertEqual({k: v for k, v in services_port.corrections()[port["k"]].items() if k not in ("lieu", "nom")},
                         {"eau": "oui", "eau_tarif": "payant", "gazole": "non"})
        code, r = self.requete("POST", "/api/lieu", self.formulaire(port, services={"eau": "peut-être"}))
        self.assertEqual(code, 400)


    # ---- Tableaux ----

    def poster_media(self, **corps):
        return self.requete("POST", "/api/media", corps)

    def test_tableau(self):
        _, etat = self.requete("GET", "/api/etat")
        code, t = self.requete("GET", "/api/tableau")
        self.assertEqual(code, 200)
        self.assertEqual(set(t["lieux"]), {x["k"] for x in etat["lieux"] if x["type"] in ("mouillage", "port_marina")})
        self.assertEqual(set(t["zones"]), {z["k"] for z in etat["zones"]})
        self.assertTrue(all(v["description_auto"] for v in t["lieux"].values()))
        self.assertTrue(any(v["photos"] for v in t["lieux"].values()) and any(v["bref"] for v in t["lieux"].values()))

    def test_lignes_tout_ou_rien(self):
        _, etat = self.requete("GET", "/api/etat")
        m1, m2 = [x for x in etat["lieux"] if x["type"] == "mouillage" and x["pub"] == "publie"][:2]
        z = next(z for z in etat["zones"] if z["niveau"] == "ile")
        bonne = self.formulaire(m1, description="Baie calme.", activites=["plage"])
        zone = {"k": z["k"], "nom": z["nom"], "parent": z["parent"], "texte": "", "activites": ["plongee"]}
        code, r = self.requete("POST", "/api/lignes", {"lieux": [bonne, self.formulaire(m2, lat="99")], "zones": [zone]})
        self.assertEqual(code, 400)
        self.assertIn(m2["nom"], r["erreur"])
        self.assertNotIn(m1["k"], corrections.lire()["lieux"])  # rien d'écrit
        code, r = self.requete("POST", "/api/lignes", {"lieux": [bonne], "zones": [zone]})
        self.assertEqual((code, r["n"]), (200, 2))
        self.assertEqual((self.lieu(r["etat"], m1["k"])["description"], self.lieu(r["etat"], m1["k"])["activites"]), ("Baie calme.", ["plage"]))
        self.assertEqual(corrections.lire()["zones"][z["k"]]["activites"], ["plongee"])
        self.requete("POST", "/api/lieu", self.formulaire(m1, nom=f"{m1['nom']} (corrigé)"))  # la carte n'envoie ni texte ni activités
        self.assertEqual(corrections.lire()["lieux"][m1["k"]]["description"], "Baie calme.")
        self.requete("POST", "/api/lignes", {"lieux": [self.formulaire(m1, description="", activites=[])],
                                             "zones": [{**zone, "activites": []}]})
        self.assertNotIn(m1["k"], corrections.lire()["lieux"])
        self.assertNotIn(z["k"], corrections.lire()["zones"])

    def test_photos_du_fondateur(self):
        z = next(z for z in self.requete("GET", "/api/etat")[1]["zones"] if z["niveau"] == "ile")
        image = io.BytesIO()
        Image.new("RGB", (1200, 800), "#0a5b7c").save(image, "PNG")
        contenu = "data:image/png;base64," + base64.b64encode(image.getvalue()).decode()
        self.assertEqual(self.poster_media(k=z["k"], action="ajouter_photo", contenu=contenu, auteur="")[0], 400)
        _, r = self.poster_media(k=z["k"], action="ajouter_photo", contenu=contenu, auteur="Benoit")
        _, r = self.poster_media(k=z["k"], action="ajouter_photo", contenu=contenu, auteur="Benoit")
        premiere, seconde = [p["id"] for p in r["photos"]][:2]
        self.assertEqual(r["photos"][0]["licence"], "Portolea")
        self.assertEqual(self.requete("GET", f"/vignette/{premiere}.webp")[0], 200)
        _, r = self.poster_media(k=z["k"], action="premiere_photo", id=seconde)
        self.assertEqual([p["id"] for p in r["photos"]][:2], [seconde, premiere])
        _, r = self.poster_media(k=z["k"], action="retirer_photo", id=seconde)
        self.assertNotIn(seconde, [p["id"] for p in r["photos"]])

    def test_photo_d_un_avis_vers_la_fiche(self):
        m = next(x for x in self.requete("GET", "/api/etat")[1]["lieux"] if x.get("lat"))
        image = io.BytesIO()
        Image.new("RGB", (1200, 800), "#1e8c9a").save(image, "WEBP")
        ligne = {"id": 42, "ext_key": m["k"], "chemin": "u1/a.webp", "legende": "Le lagon", "statut": "en_relecture", "pseudo": "Marin"}
        decisions = []
        with mock.patch.object(serveur.moderation, "photo", lambda i: dict(ligne)), \
                mock.patch.object(serveur.moderation, "telecharger", lambda c: image.getvalue()), \
                mock.patch.object(serveur.moderation, "decider", lambda e: decisions.append(e)):
            self.assertEqual(self.requete("POST", "/api/photo-fiche", {"id": 42, "mode": "n_importe"})[0], 400)
            self.assertEqual(self.requete("POST", "/api/photo-fiche", {"id": 42, "mode": "ajouter"})[0], 200)
            galerie = serveur.medias.lire(serveur.fiche_auto.PHOTOS_VALIDEES)[m["k"]]
            self.assertEqual((galerie[-1]["avis_photo"], galerie[-1]["auteur"], galerie[-1]["alt"]), (42, "Marin", "Le lagon"))
            self.assertEqual(decisions, [{"genre": "photo", "id": 42, "action": "publier"}])  # elle attendait : publiée au passage
            code, r = self.requete("POST", "/api/photo-fiche", {"id": 42, "mode": "principale"})
            self.assertEqual((code, r["erreur"]), (400, "Cette photo est déjà sur la fiche."))
            ligne["id"] = 43
            self.assertEqual(self.requete("POST", "/api/photo-fiche", {"id": 43, "mode": "principale"})[0], 200)
            self.assertEqual(serveur.medias.lire(serveur.fiche_auto.PHOTOS_VALIDEES)[m["k"]][0]["avis_photo"], 43)
            ligne["id"] = 44
            self.assertEqual(self.requete("POST", "/api/photo-fiche", {"id": 44, "mode": "remplacer"})[0], 200)
            self.assertEqual([p.get("avis_photo") for p in serveur.medias.lire(serveur.fiche_auto.PHOTOS_VALIDEES)[m["k"]]], [44])

    def test_ecarts_des_avis_et_arbitrage(self):
        m = next(x for x in self.requete("GET", "/api/etat")[1]["lieux"] if x.get("type") == "mouillage")
        avis = [{"id": 1, "note": 4, "visite": date.today().strftime("%Y-%m"), "confiance": False, "criteres": {"surete": "graves"}, "faits": {}, "conditions": {}}]
        fiche = {"surete": "aucun", "approche": "jour", "_fondateur": set()}
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(serveur, "ARBITRAGES", Path(tmp) / "arbitrages.json"), \
                mock.patch.object(serveur.evaluation, "lire_avis", lambda: {m["k"]: avis}), \
                mock.patch.object(serveur, "fiche_avis", lambda lieu, d, csv_m=None: (dict(fiche), "mouillage")):
            e = self.requete("GET", "/api/ecarts")[1]["ecarts"]
            self.assertEqual([(x["k"], x["cle"], x["type"], x["valeur"]) for x in e], [(m["k"], "surete", "securite", "graves")])
            self.assertEqual(self.requete("POST", "/api/ecart", {"k": m["k"], "cle": "surete", "decision": "attendre"})[0], 200)
            self.assertEqual(self.requete("GET", "/api/ecarts")[1]["ecarts"], [])  # jusqu'au prochain avis contraire
            avis.append({**avis[0], "id": 2})
            self.assertEqual(len(self.requete("GET", "/api/ecarts")[1]["ecarts"]), 1)
            self.assertEqual(self.requete("POST", "/api/ecart", {"k": m["k"], "cle": "surete", "decision": "adopter"})[0], 200)
            self.assertEqual(serveur.attributs_mouillage.corrections()[m["k"]]["surete"], "graves")  # devenue la valeur du fondateur
            self.assertEqual(self.requete("POST", "/api/ecart", {"k": m["k"], "cle": "eau", "decision": "garder"})[0], 400)

    def test_decision_sur_un_avis_relance_l_export(self):
        ecrits = []
        with mock.patch.object(serveur.moderation, "decider", lambda e: {"id": e["id"]}), \
                mock.patch.object(serveur.avis_membres, "configuration", lambda: {}), \
                mock.patch.object(serveur.avis_membres, "telecharger", lambda c: ([{"id": 1, "ext_key": "x", "note": 5}], {})), \
                mock.patch.object(serveur.avis_membres, "ecrire", ecrits.append):
            _, r = self.requete("POST", "/api/moderation", {"genre": "avis", "id": 1, "action": "publier"})
            self.assertIn("1 avis publiés exportés", r["export"])
            _, r = self.requete("POST", "/api/moderation", {"genre": "photo", "id": 1, "action": "publier"})
            self.assertNotIn("export", r)
        self.assertEqual(len(ecrits), 1)

    def test_video_par_lien(self):
        z = next(z for z in self.requete("GET", "/api/etat")[1]["zones"] if z["niveau"] == "ile")
        reponse = {"items": [{"status": {"privacyStatus": "public", "embeddable": True}, "contentDetails": {"duration": "PT2M5S"},
                              "snippet": {"title": "Carriacou", "channelTitle": "Voile", "publishedAt": "2026-01-02T10:00:00Z"}}]}
        with mock.patch.object(serveur.medias.videos, "cle", return_value="cle"), \
                mock.patch.object(serveur.medias.videos, "appel", return_value=reponse):
            code, r = self.poster_media(k=z["k"], action="ajouter_video", lien="https://youtu.be/abcdefghijk?t=3")
            self.assertEqual((code, r["videos"][-1]["id"]), (200, "abcdefghijk"))
            self.assertEqual(self.poster_media(k=z["k"], action="ajouter_video", lien="https://youtu.be/abcdefghijk")[0], 400)  # doublon
            reponse["items"][0]["status"]["embeddable"] = False
            self.assertEqual(self.poster_media(k=z["k"], action="ajouter_video", lien="https://www.youtube.com/watch?v=bcdefghijkl")[0], 400)
        _, r = self.poster_media(k=z["k"], action="retirer_video", id="abcdefghijk")
        self.assertNotIn("abcdefghijk", [v["id"] for v in r["videos"]])

    def test_bref_d_un_mouillage(self):
        cle = serveur.attributs_mouillages.mouillages()[0][0]
        code, r = self.requete("GET", f"/api/bref?lieu={quote(cle)}")
        self.assertEqual(code, 200)
        self.assertIn('data-c="nuit"', r["html"])
        code, _ = self.requete("POST", "/api/bref", {"k": cle, "valeurs": {"nuit": "agreable", "relu": "oui"}})
        self.assertEqual(code, 200)
        self.assertEqual({k: v for k, v in serveur.attributs_mouillage.corrections()[cle].items() if k in ("nuit", "relu")},
                         {"nuit": "agreable", "relu": "oui"})
        self.assertTrue(self.requete("GET", "/api/tableau")[1]["lieux"][cle]["relu"])

    def test_bref_d_un_port(self):
        """D052 : la fenêtre En bref d'un port sert le formulaire du référentiel port et écrit dans le CSV des ports."""
        cle = next(k for k in serveur.attributs_ports.connus() if k.endswith("Le Marin, port de plaisance"))
        code, r = self.requete("GET", f"/api/bref?lieu={quote(cle)}")
        self.assertEqual(code, 200)
        self.assertIn('data-c="abri_bassin"', r["html"])
        self.assertIn('data-c="svc_wifi_tarif"', r["html"])
        code, _ = self.requete("POST", "/api/bref", {"k": cle, "valeurs": {"abri_bassin": "ferme", "svc_eau_quai": "absent", "relu": "oui"}})
        self.assertEqual(code, 200)
        self.assertEqual(serveur.attributs_port.corrections(services_port.CORRECTIONS)[cle], {"abri_bassin": "ferme", "svc_eau_quai": "absent", "relu": "oui"})
        self.assertEqual(services_port.corrections()[cle], {"eau": "non"})  # le bandeau lit la même colonne
        self.assertEqual(self.requete("POST", "/api/bref", {"k": cle, "valeurs": {"abri_bassin": "xx"}})[0], 400)


    # ---- Export et import ----

    def test_export_puis_import(self):
        code, fichier = self.requete("GET", "/api/export")
        self.assertEqual((code, fichier["format"]), (200, "portolea-fiches"))
        pages = [f["fiche"] for f in fichier["lieux"] if "fiche" in f]  # le contenu des pages publiées, en lecture seule
        self.assertTrue(pages and all(f["resume"] and f["adresse"].startswith(serveur.SITE) for f in pages))
        self.assertTrue(any(p["image"].endswith("-960.webp") for f in pages for p in f["photos"]))
        self.assertTrue(any(f.get("le_mouillage") for f in pages) and any(f.get("services_du_port") for f in pages))
        self.assertTrue(any(z["fiche"]["escales"] for z in fichier["zones"]))
        importer = lambda f, appliquer=False: self.requete("POST", "/api/import", {"contenu": json.dumps(f), "appliquer": appliquer})  # noqa: E731
        self.assertEqual(importer(fichier)[1], {"changements": [], "erreurs": []})  # aller-retour sans changement
        lieux = {f["cle"]: f for f in fichier["lieux"]}
        premier = serveur.attributs_mouillages.mouillages()[0]
        m = lieux[premier[0]]
        code, liste = self.requete("POST", "/api/export", {"cles": [m["cle"]]})  # la liste affichée seulement
        self.assertEqual((code, [f["cle"] for f in liste["lieux"]], liste["zones"]), (200, [m["cle"]], []))
        port = next(f for f in fichier["lieux"] if "services" in f)
        ile = next(z for z in fichier["zones"] if z["info"]["niveau"] == "ile")
        calcul = serveur.attributs_mouillage.automatique(premier[4]).get("nuit", "")
        # D029 : nuit forcée (agreable, calme, jour) ; ni la valeur affichée (un test précédent a pu la forcer), ni celle du calcul,
        # que le fondateur n'a pas à recopier et qui n'est donc pas gardée
        nuit = next(v for v in ("agreable", "calme", "jour") if v not in (m["bref"]["nuit"], calcul))
        m.update(nom=f"{m['nom']} (import)", description="Baie calme.", activites=["plage"])
        m["bref"]["nuit"] = nuit
        port["services"]["eau"] = "oui"
        ile.update(texte="Une île.", videos=["https://youtu.be/zyxwvutsrqp"])
        nouveau = {"nom": "Anse d’import", "zone_key": m["zone_key"], "lat": m["lat"], "lon": m["lon"]}  # dans le bassin du premier mouillage
        fichier["lieux"].append(nouveau)
        reponse = {"items": [{"status": {"privacyStatus": "public", "embeddable": True}, "contentDetails": {"duration": "PT3M"},
                              "snippet": {"title": "Île", "channelTitle": "Voile", "publishedAt": "2026-01-02T10:00:00Z"}}]}
        with mock.patch.object(serveur.medias.videos, "cle", return_value="cle"), \
                mock.patch.object(serveur.medias.videos, "appel", return_value=reponse):
            code, apercu = importer(fichier)
            self.assertEqual((code, apercu["erreurs"]), (200, []))
            self.assertEqual({(c["cle"] or c["nom"]) if c["action"] == "modifier" else "nouveau" for c in apercu["changements"]},
                             {m["cle"], port["cle"], ile["cle"], "nouveau"})
            self.assertNotIn(m["cle"], corrections.lire()["lieux"])  # l'aperçu n'écrit rien
            code, r = importer(fichier, appliquer=True)
        self.assertEqual(code, 200)
        self.assertEqual((corrections.lire()["lieux"][m["cle"]]["description"], corrections.lire()["zones"][ile["cle"]]["texte"]),
                         ("Baie calme.", "Une île."))
        self.assertEqual(services_port.corrections()[port["cle"]]["eau"], "oui")
        self.assertEqual(serveur.attributs_mouillage.corrections()[m["cle"]]["nuit"], nuit)
        self.assertEqual([v["id"] for v in serveur.fiche_auto.videos_validees()[ile["cle"]]], ["zyxwvutsrqp"])
        cree = next(x for x in r["etat"]["lieux"] if x["nom"] == "Anse d’import")
        self.assertEqual((cree["pub"], cree["coord"]), ("brouillon", "ok"))
        code, apercu = importer(fichier)  # réimporté tel quel : le nouveau point existe déjà
        self.assertEqual(len(apercu["erreurs"]), 1)
        self.assertIn("existe déjà", apercu["erreurs"][0])
        fichier["lieux"].pop()
        m["lat"] = 99
        self.assertEqual(importer(fichier, appliquer=True)[0], 400)  # une fiche fausse bloque tout
        self.assertEqual(importer({"format": "autre"})[0], 400)


    # ---- Tracés de Google Earth ----

    def test_kml_et_traces_a_rattacher(self):
        _, etat = self.requete("GET", "/api/etat")
        noms = [x["nom"].casefold() for x in etat["lieux"]]
        x = next(x for x in etat["lieux"] if x["type"] == "mouillage" and x["lat"] and not x["polygone"] and x["zone"].startswith("MQ")
                 and noms.count(x["nom"].casefold()) == 1 and "/" not in x["nom"] and "," not in x["nom"])
        la, lo = x["lat"], x["lon"]
        carre = lambda dx: " ".join(f"{lo + dx + a},{la + b},0" for a, b in ((0, 0), (0.002, 0), (0.002, 0.002), (0, 0.002), (0, 0)))  # noqa: E731
        pm = lambda nom, corps: f"<Placemark><name>{nom}</name>{corps}</Placemark>"  # noqa: E731
        poly = lambda dx: f"<Polygon><outerBoundaryIs><LinearRing><coordinates>{carre(dx)}</coordinates></LinearRing></outerBoundaryIs></Polygon>"  # noqa: E731
        kml = ('<?xml version="1.0" encoding="UTF-8"?><kml xmlns="http://www.opengis.net/kml/2.2"><Document>'
               + pm(f"Mouillage {x['nom']}", poly(0)) + pm(f"Ponton {x['nom']}", f"<Point><coordinates>{lo},{la + 0.001},0</coordinates></Point>")
               + "".join(pm("Polygone sans titre", poly(dx)) for dx in (0.01, 0.02, 0.03)) + "</Document></kml>")
        corps = {"kml": base64.b64encode(kml.encode()).decode(), "fichier": "trace.kml"}
        code, apercu = self.requete("POST", "/api/import", corps)
        self.assertEqual((code, [c["cle"] for c in apercu["changements"]], len(apercu["a_rattacher"])), (200, [x["k"]], 3))
        self.assertNotIn(x["k"], corrections.lire()["lieux"])  # l'aperçu n'écrit rien
        code, r = self.requete("POST", "/api/import", {**corps, "appliquer": True})
        apres = self.lieu(r["etat"], x["k"])
        self.assertEqual((code, len(apres["polygone"]), [p["genre"] for p in apres["reperes"]]), (200, 1, ["ponton"]))
        t1, t2, t3 = r["etat"]["a_rattacher"]
        _, r = self.requete("POST", "/api/trace", {"action": "rattacher", "id": t1["id"], "cle": x["k"]})
        self.assertEqual(len(self.lieu(r["etat"], x["k"])["polygone"]), 2)
        code, r = self.requete("POST", "/api/trace", {"action": "creer", "id": t2["id"], "nom": ""})
        self.assertEqual(code, 400)  # un nouveau mouillage a besoin d'un nom
        _, r = self.requete("POST", "/api/trace", {"action": "creer", "id": t2["id"], "nom": "Anse du tracé"})
        cree = self.lieu(r["etat"], r["k"])
        self.assertEqual((cree["nom"], cree["pub"], len(cree["polygone"]), cree["zone"]), ("Anse du tracé", "brouillon", 1, x["zone"]))
        _, r = self.requete("POST", "/api/trace", {"action": "ignorer", "id": t3["id"]})
        self.assertEqual(r["etat"]["a_rattacher"], [])
        _, apercu = self.requete("POST", "/api/import", corps)  # le même fichier réimporté : rien de neuf
        self.assertEqual((apercu["changements"], apercu["a_rattacher"]), ([], []))
        code, export = self.requete("GET", "/api/export")
        self.assertEqual(next(f for f in export["lieux"] if f["cle"] == x["k"])["reperes"][0]["genre"], "ponton")
        self.assertEqual(export["a_rattacher"], [])


if __name__ == "__main__":
    unittest.main()
