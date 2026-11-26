"""python3 -m unittest discover -s etl/tests

Agent de complétion des fiches de mouillage (D033) : dossier soumis, vérification des propositions, lecture de la réponse
du CLI, écriture idempotente, et place des propositions parmi les sources de la fiche. Sans réseau ni CLI.
"""
import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path[:0] = [str(ICI.parent), str(ICI.parent.parent / "site")]
import completer_ia as ci  # noqa: E402
import attributs_mouillage as am  # noqa: E402

LIEU = {"ext_key": "test/anse", "nom": "Anse Test", "lat": 14.5020, "lon": -61.0890, "type": "mouillage"}
PASSAGE = {"titre": "Anse Test", "colonnes": [("Mouillage et prix", "Ancre sur **sable** par 4 à 8 m, gratuit."),
                                              ("Services et visite", "Snack sur la plage.")]}
CONNU = {"amarrage": "ancre", "fond": "sable", "profondeur": "4–8", "prix_montant": "0", "_web": set(), "_fondateur": set()}


class Dossier(unittest.TestCase):
    def test_champs_cibles_sans_les_calcules(self):
        cles = set(ci.CIBLES)
        self.assertIn("roulis", cles)
        self.assertIn("svc_restaurant", cles)
        self.assertIn("statut", cles)
        for c in ("tenue", "abri_vent", "prix", "nuit", "tenue_experience"):
            self.assertNotIn(c, cles)

    def test_dossier_liste_les_champs_vides_avec_leurs_valeurs(self):
        d = ci.dossier("Anse Test", "Martinique · Martinique", LIEU, PASSAGE, CONNU)
        self.assertEqual(d["position_wgs84"], "14.5020, -61.0890")
        self.assertEqual(d["connu"]["fond"], "sable (Nature du fond)")
        self.assertIn("Mouillage et prix : Ancre sur sable par 4 à 8 m, gratuit.", d["guide"])
        manquants = {m["champ"]: m for m in d["manquants"]}
        self.assertNotIn("fond", manquants)
        self.assertNotIn("svc_restaurant", manquants)  # les services ont leur bloc, aux valeurs communes
        self.assertEqual(d["services_manquants"]["champs"]["svc_restaurant"], "Restaurant")
        self.assertIn("svc_restaurant", ci.champs_vides(d))
        self.assertIn("roulis", ci.champs_vides(d))
        self.assertEqual(manquants["roulis"]["valeurs"]["calme"], "Plan d’eau calme")
        self.assertEqual(manquants["abri_de"]["genre"], "multi")
        self.assertIn("un nombre", manquants["tirant_max"]["texte"])
        self.assertTrue(ci.prompt(d).startswith("Dossier du mouillage :\n{"))

    def test_commande_chrome_web_ou_sans_reseau(self):
        chrome = ci.commande("claude", "sonnet", True)
        self.assertIn("--chrome", chrome)
        self.assertIn("mcp__claude-in-chrome", chrome)
        self.assertIn("--json-schema", chrome)
        self.assertIn("tabs_close_mcp", chrome[chrome.index("--append-system-prompt") + 1])
        web = ci.commande("claude", "sonnet", True, navigateur=False)
        self.assertIn("WebSearch,WebFetch", web)
        self.assertNotIn("--chrome", web)
        groupes = ["https://www.facebook.com/groups/voiliers-antilles"]
        fb = ci.commande("claude", "sonnet", True, groupes=groupes)
        consigne = fb[fb.index("--append-system-prompt") + 1]
        self.assertIn("- https://www.facebook.com/groups/voiliers-antilles", consigne)
        self.assertIn("Jamais un nom", consigne)
        self.assertEqual(int(fb[fb.index("--max-turns") + 1]), ci.TOURS_NAVIGATEUR + ci.TOURS_FACEBOOK)
        self.assertNotIn("facebook.com", chrome[chrome.index("--append-system-prompt") + 1])
        self.assertNotIn("facebook.com", web[web.index("--append-system-prompt") + 1])  # sans Chrome, pas de groupes
        sans = ci.commande("claude", "sonnet", False)
        self.assertNotIn("WebSearch,WebFetch", sans)
        self.assertNotIn("--chrome", sans)
        self.assertEqual(sans[sans.index("--tools") + 1], "")


class Verification(unittest.TestCase):
    MANQUANTS = ("roulis", "abri_de", "tirant_max", "statut_detail", "svc_restaurant", "activites")

    def test_garde_les_valeurs_permises_et_rejette_le_reste(self):
        retenues = ci.verifier([
            {"champ": "roulis", "valeur": "leger", "confiance": "haute", "source": "web", "url": "https://ex.org/p", "justification": "Baie fermée."},
            {"champ": "roulis", "valeur": "calme", "confiance": "haute", "source": "web", "justification": "doublon"},
            {"champ": "abri_de", "valeur": "E; NE ;E", "confiance": "moyenne", "source": "connaissance", "url": "pas une url", "justification": "x"},
            {"champ": "abri_de", "valeur": "E;Z", "confiance": "haute", "source": "web", "justification": ""},
            {"champ": "tirant_max", "valeur": "2,5", "confiance": "faible", "source": "connaissance", "justification": "y" * 300},
            {"champ": "statut_detail", "valeur": "x" * 121, "confiance": "haute", "source": "web", "justification": ""},
            {"champ": "svc_restaurant", "valeur": "ouvert", "confiance": "haute", "source": "web", "justification": ""},
            {"champ": "fond", "valeur": "sable", "confiance": "haute", "source": "web", "justification": "pas demandé"},
            {"champ": "activites", "valeur": "plongee;randonnee", "confiance": "certaine", "source": "web", "justification": ""},
        ], self.MANQUANTS)
        self.assertEqual([(r["champ"], r["valeur"]) for r in retenues], [("roulis", "leger"), ("abri_de", "E;NE"), ("tirant_max", "2,5")])
        self.assertEqual(retenues[0]["url"], "https://ex.org/p")
        self.assertEqual(retenues[1]["url"], "")  # une connaissance n'a pas d'URL
        self.assertEqual(len(retenues[2]["justification"]), ci.LONGUEUR_JUSTIFICATION)

    def test_source_facebook_garde_son_url(self):
        r = ci.verifier([{"champ": "roulis", "valeur": "souvent", "confiance": "moyenne", "source": "facebook",
                          "url": "https://www.facebook.com/groups/x/search/?q=Anse", "justification": "Roulis souvent signalé."}], self.MANQUANTS)
        self.assertEqual((r[0]["source"], r[0]["url"]), ("facebook", "https://www.facebook.com/groups/x/search/?q=Anse"))

    def test_lire_groupes(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "groupes.txt"
            f.write_text("# mes groupes\nhttps://www.facebook.com/groups/voiliers-antilles/\n\nhttps://example.org/pas-un-groupe\n", encoding="utf-8")
            self.assertEqual(ci.lire_groupes(f), ["https://www.facebook.com/groups/voiliers-antilles"])
            self.assertEqual(ci.lire_groupes(Path(tmp) / "absent.txt"), [])

    def test_un_montant_est_un_nombre(self):
        self.assertEqual(ci.verifier([{"champ": "tirant_max", "valeur": "environ 2 m", "confiance": "haute", "source": "web", "justification": ""}],
                                     self.MANQUANTS), [])

    def test_une_profondeur_est_une_plage_sans_commentaire(self):
        def prof(valeur):
            r = ci.verifier([{"champ": "profondeur", "valeur": valeur, "confiance": "haute", "source": "web", "justification": ""}],
                            ("profondeur",))
            return r[0]["valeur"] if r else None
        self.assertEqual(prof("5 à 15"), "5–15")
        self.assertEqual(prof("3-8 m"), "3–8")
        self.assertEqual(prof("4,5"), "4,5")
        self.assertIsNone(prof("5 à 15 (mouillage dans la baie, sable et vase)"))
        self.assertIsNone(prof("Rarement plus de 10 m"))


class Reponse(unittest.TestCase):
    def test_sortie_structuree(self):
        so = ci.lire_reponse(json.dumps({"is_error": False, "num_turns": 7, "total_cost_usd": 0.0,
                                         "structured_output": {"propositions": [{"champ": "roulis"}]}}))
        self.assertEqual(so["propositions"][0]["champ"], "roulis")
        self.assertEqual(so["_tours"], 7)

    def test_repli_sur_le_texte(self):
        so = ci.lire_reponse(json.dumps({"result": 'Voici : {"propositions": []} .'}))
        self.assertEqual(so["propositions"], [])

    def test_erreur_du_cli(self):
        with self.assertRaises(RuntimeError):
            ci.lire_reponse(json.dumps({"is_error": True, "result": "Not logged in · Please run /login"}))


class Ecriture(unittest.TestCase):
    def test_fusion_garde_les_autres_lieux_et_la_relecture(self):
        anciennes = [{"lieu": "a", "champ": "roulis", "valeur": "leger", "relu": "oui"},
                     {"lieu": "a", "champ": "eau", "valeur": "claire", "relu": ""},
                     {"lieu": "b", "champ": "roulis", "valeur": "calme", "relu": "non"}]
        nouvelles = [{"lieu": "a", "champ": "roulis", "valeur": "leger"}, {"lieu": "a", "champ": "eau", "valeur": "cristalline"}]
        res = ci.fusionner(anciennes, nouvelles, {"a"})
        self.assertEqual([(r["lieu"], r["champ"], r["valeur"], r["relu"]) for r in res],
                         [("b", "roulis", "calme", "non"), ("a", "roulis", "leger", "oui"), ("a", "eau", "cristalline", "")])

    def test_appuyees_compte_les_faits_du_web(self):
        lignes = [{"lieu": "a", "source": "web"}, {"lieu": "a", "source": "facebook"}, {"lieu": "a", "source": "connaissance"},
                  {"lieu": "b", "source": "connaissance"}]
        self.assertEqual(ci.appuyees(lignes), {"a": 2})

    def test_ecrire_puis_lire(self):
        with tempfile.TemporaryDirectory() as tmp:
            chemin = Path(tmp) / "ia.csv"
            ci.ecrire([{"lieu": "a", "champ": "roulis", "valeur": "leger", "confiance": "haute", "source": "web", "url": "https://x",
                        "justification": "j", "date": "2026-11-24", "relu": ""}], chemin)
            lignes = ci.lire(chemin)
            self.assertEqual(lignes[0]["confiance"], "haute")
            with chemin.open(encoding="utf-8") as f:
                self.assertEqual(next(csv.reader(f)), ci.COLONNES)


class Sources(unittest.TestCase):
    """Dans la fiche, l'agent comble les trous ; le web (source ouverte) passe avant lui ; « faible » attend la relecture."""

    def ecrire(self, chemin, colonnes, lignes):
        with chemin.open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, colonnes)
            w.writeheader()
            w.writerows(lignes)

    def test_place_des_propositions(self):
        with tempfile.TemporaryDirectory() as tmp:
            web, ia = Path(tmp) / "web.csv", Path(tmp) / "ia.csv"
            self.ecrire(web, ["lieu", "champ", "valeur", "source", "url", "date", "relu"],
                        [{"lieu": "a", "champ": "fond", "valeur": "sable", "source": "OSM", "url": "", "date": "", "relu": ""}])
            self.ecrire(ia, ci.COLONNES, [
                {"lieu": "a", "champ": "fond", "valeur": "vase", "confiance": "haute", "source": "connaissance", "relu": ""},
                {"lieu": "a", "champ": "roulis", "valeur": "leger", "confiance": "moyenne", "source": "web", "relu": ""},
                {"lieu": "a", "champ": "eau", "valeur": "claire", "confiance": "faible", "source": "connaissance", "relu": ""},
                {"lieu": "a", "champ": "calme", "valeur": "calme", "confiance": "faible", "source": "connaissance", "relu": "oui"},
                {"lieu": "a", "champ": "surete", "valeur": "aucun", "confiance": "haute", "source": "web", "relu": "non"},
                {"lieu": "a", "champ": "trajet_annexe", "valeur": "court", "confiance": "haute", "source": "connaissance", "relu": ""},
                {"lieu": "b", "champ": "svc_restaurant", "valeur": "sur_place", "confiance": "haute", "source": "web", "relu": ""}])
            res = am.ia(ia)
            self.assertEqual(res["a"], {"fond": "vase", "roulis": "leger", "calme": "calme", "trajet_annexe": "court"})
            self.assertEqual(res["b"], {"svc_restaurant": "sur_place"})
            a = am.attributs("a", None, fondateur={"a": {"roulis": "calme"}}, faits_web=am.web(web), rubriques_web={}, faits_ia=res)
            self.assertEqual(a["roulis"], "calme")  # le fondateur l'emporte
            self.assertEqual(a["fond"], "sable")
            self.assertIn("fond", a["_web"])  # affiché « à confirmer »
            self.assertEqual(a["trajet_annexe"], "court")  # un champ du référentiel passe tel quel
            self.assertEqual(a["calme"], "calme")
            self.assertIn("trajet_annexe", a["_web"])
            self.assertNotIn("roulis", a["_web"])

    def test_sans_fichier(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(am.ia(Path(tmp) / "absent.csv"), {})


class Formulaire(unittest.TestCase):
    """Le formulaire de relecture (localhost:8004) montre la proposition de l'agent sous son champ."""

    def test_proposition_sous_le_champ(self):
        import attributs_mouillages as form
        notes = {"roulis": {"valeur": "leger", "confiance": "moyenne", "source": "web", "url": "https://www.noonsite.com/place/x",
                            "justification": "Houle faible signalée.", "relu": ""},
                 "fond": {"valeur": "sable;herbier", "confiance": "faible", "source": "connaissance", "url": "", "justification": "Déduit.", "relu": ""},
                 "svc_restaurant": {"valeur": "sur_place", "confiance": "haute", "source": "web", "url": "https://ex.org/p", "justification": "Un snack.", "relu": "non"}}
        h = form.formulaire_referentiel({"amarrage": "ancre", "_web": set(), "_fondateur": set()}, notes)
        boutons = ' <button type="button" data-valider="oui">Accepter</button><button type="button" data-valider="non">Écarter</button></small>'
        self.assertIn('<small class="ia" data-ia="roulis" data-faible="0">Agent : <b>Léger roulis</b> (moyenne<span class="ia__etat"></span>) — Houle faible signalée. '
                      '[<a href="https://www.noonsite.com/place/x" target="_blank">www.noonsite.com</a>]' + boutons, h)
        self.assertIn('<small class="ia faible" data-ia="fond" data-faible="1">Agent : <b>sable · herbier</b> (faible<span class="ia__etat">, en attente de relecture</span>) — Déduit. [connaissance du modèle]' + boutons, h)
        self.assertIn('<small class="ia ecartee" data-ia="svc_restaurant" data-faible="0">Agent : <b>Sur place</b> (haute<span class="ia__etat">, écartée</span>)', h)
        self.assertIn('<button type="button" data-valider="non" class=actif>Écarter</button>', h)
        self.assertEqual(h.count('<small class="ia'), 3)
        self.assertNotIn('class="ia', form.formulaire_referentiel({"_web": set(), "_fondateur": set()}, {}))

    def test_ia_lignes(self):
        with tempfile.TemporaryDirectory() as tmp:
            chemin = Path(tmp) / "ia.csv"
            ci.ecrire([{"lieu": "a", "champ": "roulis", "valeur": "leger", "confiance": "faible", "source": "web", "url": "", "justification": "", "date": "", "relu": "non"},
                       {"lieu": "a", "champ": "eau", "valeur": "", "confiance": "haute", "source": "web", "url": "", "justification": "", "date": "", "relu": ""}], chemin)
            lignes = am.ia_lignes(chemin)
            self.assertEqual(list(lignes["a"]), ["roulis"])  # toutes gardées, sauf sans valeur
            self.assertEqual(lignes["a"]["roulis"]["relu"], "non")

    def test_relire_ia_reecrit_la_ligne(self):
        import attributs_mouillages as form
        with tempfile.TemporaryDirectory() as tmp:
            chemin = Path(tmp) / "ia.csv"
            ci.ecrire([{"lieu": "a", "champ": "roulis", "valeur": "leger", "confiance": "faible", "source": "web", "url": "", "justification": "j", "date": "d", "relu": ""},
                       {"lieu": "a", "champ": "eau", "valeur": "claire", "confiance": "haute", "source": "web", "url": "", "justification": "", "date": "", "relu": ""}], chemin)
            self.assertEqual(form.relire_ia("a", "roulis", "oui", chemin)["valeur"], "leger")
            lignes = ci.lire(chemin)
            self.assertEqual([(r["champ"], r["relu"], r["justification"]) for r in lignes], [("roulis", "oui", "j"), ("eau", "", "")])
            with self.assertRaises(ValueError):
                form.relire_ia("a", "fond", "oui", chemin)

    def test_valider_copie_puis_retire_la_valeur(self):
        from unittest import mock
        import attributs_mouillages as form
        cle, nom, zone, chemin, passage = next(m for m in form.mouillages() if m[4])
        fondateur, ecrits = {}, []
        ligne = {"lieu": cle, "champ": "roulis", "valeur": "leger", "confiance": "moyenne", "source": "web", "url": "", "justification": "", "date": "", "relu": ""}
        with mock.patch.object(form.am, "corrections", lambda: fondateur), mock.patch.object(form, "ecrire", ecrits.append), \
                mock.patch.object(form, "relire_ia", lambda lieu, champ, relu, chemin: {**ligne, "relu": relu}):
            self.assertEqual(form.valider({"lieu": cle, "champ": "roulis", "relu": "oui"}), {"valeur": "leger", "relu": "oui"})
            self.assertEqual(fondateur[cle]["roulis"], "leger")
            r = form.valider({"lieu": cle, "champ": "roulis", "relu": "non"})
            self.assertEqual(r["relu"], "non")
            self.assertNotIn("roulis", fondateur[cle])  # acceptée puis écartée : la colonne du fondateur se vide
            fondateur[cle]["roulis"] = "calme"  # saisie du fondateur : un refus de la proposition n'y touche pas
            form.valider({"lieu": cle, "champ": "roulis", "relu": "non"})
            self.assertEqual(fondateur[cle]["roulis"], "calme")
            with self.assertRaises(ValueError):
                form.valider({"lieu": cle, "champ": "roulis", "relu": "peut-être"})
            with self.assertRaises(ValueError):
                form.valider({"lieu": "inconnu", "champ": "roulis", "relu": "oui"})
        self.assertEqual(len(ecrits), 3)

    def test_accepter_tout_sans_relecture(self):
        from unittest import mock
        import attributs_mouillages as form
        a, b, c, d = [m[0] for m in form.mouillages() if m[4]][:4]
        fondateur, ecrits = {d: {"roulis": "calme"}}, []
        ligne = {"champ": "roulis", "confiance": "faible", "source": "web", "url": "", "justification": "", "date": ""}
        with tempfile.TemporaryDirectory() as tmp:
            chemin = Path(tmp) / "ia.csv"
            ci.ecrire([{**ligne, "lieu": a, "valeur": "leger", "relu": ""}, {**ligne, "lieu": b, "valeur": "tempête", "relu": ""},
                       {**ligne, "lieu": c, "valeur": "leger", "relu": "non"}, {**ligne, "lieu": d, "valeur": "leger", "relu": ""},
                       {**ligne, "lieu": "fiche-retiree", "valeur": "leger", "relu": ""}], chemin)
            with mock.patch.object(form.am, "corrections", lambda: fondateur), mock.patch.object(form, "ecrire", ecrits.append):
                self.assertEqual(form.accepter_tout(chemin), (2, 1))
            self.assertEqual([r["relu"] for r in ci.lire(chemin)], ["oui", "", "non", "oui", ""])  # hors référentiel et écartée : intactes
        self.assertEqual(fondateur[a]["roulis"], "leger")
        self.assertEqual(fondateur[d]["roulis"], "calme")  # la saisie du fondateur passe avant la proposition
        self.assertNotIn(c, fondateur)
        self.assertEqual(len(ecrits), 1)

    def test_grille_du_port(self):
        self.assertIn("svc_gazole_tarif", ci.CIBLES_PORT)  # services au ponton et leur tarif (D052)
        self.assertIn("places_visiteurs", ci.CIBLES_PORT)
        self.assertNotIn("services_ponton", ci.CIBLES_PORT)  # critère calculé
        self.assertNotIn("roulis", ci.CIBLES_PORT)
        r = ci.verifier([{"champ": "places", "valeur": "253", "confiance": "haute", "source": "web", "url": "https://x", "justification": ""},
                         {"champ": "places_visiteurs", "valeur": "une trentaine", "confiance": "haute", "source": "web", "justification": ""},
                         {"champ": "svc_gazole_tarif", "valeur": "payant", "confiance": "haute", "source": "connaissance", "justification": ""}],
                        {"places", "places_visiteurs", "svc_gazole_tarif"}, ci.CIBLES_PORT)
        self.assertEqual([x["champ"] for x in r], ["places", "svc_gazole_tarif"])  # un nombre de places est un nombre
        r = ci.verifier([{"champ": "clearance_detail", "valeur": "English Harbour (selon le dossier)", "confiance": "haute", "source": "web",
                          "justification": ""}], {"clearance_detail"}, ci.CIBLES_PORT)
        self.assertEqual(r[0]["valeur"], "English Harbour")  # le mot interne de la consigne ne s'affiche pas
        r = ci.verifier([{"champ": "statut_detail", "valeur": "Ancre interdite selon Navily ; bouées visiteurs", "confiance": "haute", "source": "web",
                          "justification": ""},
                         {"champ": "bouees", "valeur": "Voir Navionics", "confiance": "haute", "source": "web", "justification": ""}],
                        {"statut_detail", "bouees"})
        self.assertEqual([x["valeur"] for x in r], ["Ancre interdite ; bouées visiteurs"])  # D036 : la source n'est pas nommée, sinon écartée
        self.assertTrue(ci.commande("claude", "haiku", True, navigateur=False, genre="port")[-6:])
        self.assertIn("ports et marinas", " ".join(ci.commande("claude", "haiku", True, navigateur=False, genre="port")))
        self.assertTrue(ci.prompt({}, "port").startswith("Dossier du port :"))

    def test_accepter_ports(self):
        from unittest import mock
        ligne = {"confiance": "moyenne", "source": "web", "url": "", "justification": "", "date": ""}
        ecrits = []
        with tempfile.TemporaryDirectory() as tmp:
            chemin = Path(tmp) / "ports-ia.csv"
            ci.ecrire([{**ligne, "lieu": "p1", "champ": "places", "valeur": "253", "relu": ""},
                       {**ligne, "lieu": "p1", "champ": "vhf", "valeur": "16", "relu": ""},
                       {**ligne, "lieu": "p2", "champ": "places", "valeur": "40", "relu": "non"}], chemin)
            with mock.patch.object(ci.ap, "corrections", lambda: {"p1": {"vhf": "68"}}):
                self.assertEqual(ci.accepter_ports(chemin, ecrits.append), (2, 0))
            self.assertEqual([r["relu"] for r in ci.lire(chemin)], ["oui", "oui", "non"])
        self.assertEqual(ecrits, [{"p1": {"vhf": "68", "places": "253"}}])  # la saisie du fondateur reste ; l'écartée n'entre pas

    def test_description_position_zone(self):
        import attributs_mouillages as form
        zone = [[[-61.04, 14.54], [-61.03, 14.54], [-61.03, 14.55], [-61.04, 14.54]]]
        h = form._lieu({"description": "On mouille <devant> le bourg.", "lat": 14.5387672, "lon": -61.033545, "coord_status": "approx",
                        "nature_repere": "repere", "zone": zone, "reperes": [{"genre": "ponton"}]})
        self.assertIn('<textarea data-c="description" rows="3" placeholder="Vide : la fiche affiche le texte tiré du guide">On mouille &lt;devant&gt; le bourg.</textarea>', h)
        self.assertIn('<input data-c="lat" inputmode="decimal" value="14.5387672">', h)  # repère : la position se saisit
        self.assertIn('<option value="approx" selected>Approximative</option>', h)
        self.assertIn("repère à proximité (bourg, quai, pointe…) · 1 repère (ponton, bouée…)", h)
        self.assertIn("Zone de mouillage tracée : 1 polygone, 4 sommets, centre 14.54", h)
        self.assertIn('href="https://www.openstreetmap.org/?mlat=14.5387672&mlon=-61.033545#map=16/14.5387672/-61.033545"', h)
        h = form._lieu({"lat": 14.5, "lon": -61.0, "coord_status": "ok", "zone": zone})
        self.assertIn('<input data-c="lat" inputmode="decimal" value="14.5" disabled>', h)  # D026 : centre de la zone
        self.assertIn("point dans le mouillage, centre de la zone", h)
        h = form._lieu({"lat": None, "lon": None, "coord_status": "nc"})
        self.assertIn("Aucune zone de mouillage tracée", h)
        self.assertNotIn("openstreetmap", h)
        self.assertEqual(form._lieu(None), "")

    def test_corriger_lieu_seulement_si_change(self):
        import attributs_mouillages as form
        import corrections
        z, x = form.donnees.imp.load({"lieux": {}, "zones": {}})
        origine = ({e["ext_key"]: e for e in z}, {e["ext_key"]: e for e in x})
        cle, lieu = next((c, l) for c, l in form.lieux_courants().items() if l["type"] == "mouillage" and not l.get("zone") and c in origine[1])
        corr = corrections.lire(Path("/nonexistent/corrections.json"))
        self.assertFalse(form.corriger_lieu(cle, {"description": lieu.get("description") or "", "lat": str(lieu["lat"]), "lon": str(lieu["lon"]),
                                                  "coord_status": lieu["coord_status"]}, lieu, corr, origine))
        self.assertEqual(corr["lieux"], {})
        self.assertTrue(form.corriger_lieu(cle, {"description": " Essai. ", "lat": "14.5", "coord_status": "approx"}, lieu, corr, origine))
        self.assertEqual(corr["lieux"][cle]["description"], "Essai.")
        self.assertEqual((corr["lieux"][cle]["lat"], corr["lieux"][cle]["coord_status"]), (14.5, "approx"))
        with self.assertRaises(ValueError):
            form.corriger_lieu(cle, {"lat": "abc"}, lieu, corr, origine)


class Parcours(unittest.TestCase):
    def test_run_en_essai_sans_appel(self):
        import io
        from contextlib import redirect_stdout
        sortie = io.StringIO()
        with redirect_stdout(sortie):
            res = ci.run(("MQ",), essai=True)
        self.assertEqual(res, [])
        self.assertIn("champs vides", sortie.getvalue())
        self.assertIn('"manquants"', sortie.getvalue())


if __name__ == "__main__":
    unittest.main()
