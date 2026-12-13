"""Proposer un lieu, proposer une modification, signaler une erreur (D042, lot 6) : page, panneau, scripts, admin, espace membre."""
import re
import subprocess
import sys
import unittest
from pathlib import Path

ICI = Path(__file__).resolve().parent
RACINE = ICI.parent.parent
sys.path.insert(0, str(ICI.parent))
sys.path.insert(0, str(RACINE / "admin"))
import page_compte  # noqa: E402
import page_proposer  # noqa: E402
import panneau_avis  # noqa: E402

CONFIG = {"url": "https://x.supabase.co", "cle": "k", "fournisseurs": ["google"]}
PAGE = page_proposer.construire()[0]
HTML = page_proposer.contenu(CONFIG)
PROPOSER_JS = (ICI.parent / "assets/proposer.js").read_text(encoding="utf-8")
AVIS_JS = (ICI.parent / "assets/avis.js").read_text(encoding="utf-8")


class Page(unittest.TestCase):
    def test_page(self):
        self.assertEqual(PAGE["chemin"], "fr/proposer-un-lieu/index.html")
        self.assertFalse(PAGE["index"])
        self.assertEqual(PAGE["scripts"], ["site.js", "carte.js", "avis.js", "proposer.js"])
        self.assertNotIn("{{", HTML)
        for etat in ("attente", "demo", "connexion", "formulaire", "merci"):
            self.assertIn(f'data-etat="{etat}" hidden', HTML, etat)
        self.assertEqual(re.findall(r'name="type_lieu" value="([a-z_]+)"', HTML), ["mouillage", "port_marina", "quai"])  # pas de plongée (D077)
        self.assertNotIn("plong", HTML.lower())
        for champ in ('id="w-carte"', 'name="position"', "data-ma-position", "data-doublons", 'name="nom" type="text" minlength="3" maxlength="80" required',
                      'name="texte" maxlength="1000"', "data-niveau2-contenu", "data-si-port", 'name="port_vhf"', 'name="port_tirant_m"',
                      'data-index="/assets/recherche.json"', 'data-fond="/assets/carte/antilles.pmtiles"', "data-fournisseurs-liste"):
            self.assertIn(champ, HTML, champ)
        self.assertIn("Un repère, pas un point d’approche", HTML)  # CLAUDE.md §8

    def test_etapes(self):
        """Genre, position, nom (assez pour créer la fiche : on envoie dès l'étape 3), puis détails facultatifs."""
        self.assertEqual(re.findall(r'data-etape="(\d)"( hidden)?', HTML), [("1", ""), ("2", " hidden"), ("3", " hidden"), ("4", " hidden")])
        etapes = re.split(r'data-etape="\d"', HTML)[1:]
        self.assertIn('name="type_lieu"', etapes[0]); self.assertIn('id="w-carte"', etapes[1])
        self.assertIn('name="nom"', etapes[2]); self.assertIn('name="texte"', etapes[3]); self.assertIn("data-niveau2-contenu", etapes[3])
        self.assertEqual([e.count("data-envoyer") for e in etapes], [0, 0, 1, 1])
        self.assertEqual(HTML.count('required'), 1)  # seul le nom est un champ obligatoire du formulaire
        self.assertIn("Trois informations suffisent", HTML)

    def test_script(self):
        for attendu in ("REFUS_M = 200", "VOISINS_M = 1000", "'/rest/v1/suggestions'", "genre: 'ajout'", "window.portolea.avisFormulaire",
                        "F.niveau2(ref, 'mouillage', [])", "F.lireBlocs(form)", "zone_ext_key", "'portolea.retour'", "navigator.geolocation",
                        "data-decochable", "Compléter ou corriger ce lieu", "genre === 'quai' ? 'port_marina' : genre", "port.genre = 'quai'",
                        "function verifier(n)", "function aller(n)", "if (etape < 3) suivant(); else envoyer();"):
            self.assertIn(attendu, PROPOSER_JS, attendu)
        for expose in ("niveau2: niveau2Html", "fournisseurs: fournisseursHtml", "lireBlocs: lireBlocs"):
            self.assertIn(expose, AVIS_JS, expose)
        self.assertLess(AVIS_JS.index("window.portolea.avisFormulaire ="), AVIS_JS.index("if (!racine) return;"), "exposé avant le retour anticipé")

    def test_lecture_des_coordonnees_par_node(self):
        """lireCoordonnees et metres, joués par node depuis le script lui-même."""
        if not subprocess.run(["which", "node"], capture_output=True).returncode == 0:
            self.skipTest("node absent")
        harnais = ("const src = require('fs').readFileSync(process.argv[1], 'utf8');"
                   "global.window = { portolea: { avisFormulaire: {} }, matchMedia: () => ({ addEventListener() {} }) };"
                   "global.document = { querySelector: () => null, documentElement: { lang: 'fr' } };"
                   "global.sessionStorage = { getItem: () => null, setItem() {}, removeItem() {} }; global.localStorage = global.sessionStorage;"
                   "const m = src.match(/function lireCoordonnees[\\s\\S]*?\\n  \\}\\n/)[0] + src.match(/function metres[\\s\\S]*?\\n  \\}\\n/)[0];"
                   "eval(m + ';global.l = lireCoordonnees; global.d = metres;');"
                   "console.log(JSON.stringify([l('14°28.5\\'N 61°05\\'W'), l('14.475, -61.083'), l('14 28.5 S 61 05 E'), l('n importe quoi'),"
                   " Math.round(d({lat: 12.4559, lon: -61.4877}, {lat: 12.4559, lon: -61.4877 + 0.01}))]));")
        sortie = subprocess.run(["node", "-e", harnais, str(ICI.parent / "assets/proposer.js")], capture_output=True, text=True, check=True).stdout
        a, b, c, d, dist = eval(sortie.replace("null", "None").replace("true", "True").replace("false", "False"))  # noqa: S307 (sortie du test)
        self.assertAlmostEqual(a["lat"], 14.475, places=3); self.assertAlmostEqual(a["lon"], -61.0833, places=3)
        self.assertEqual(b, {"lat": 14.475, "lon": -61.083})
        self.assertAlmostEqual(c["lat"], -14.475, places=3); self.assertAlmostEqual(c["lon"], 61.0833, places=3)
        self.assertIsNone(d)
        self.assertTrue(1050 < dist < 1100, dist)  # 0,01° de longitude à 12,5° N ≈ 1 086 m


class Panneau(unittest.TestCase):
    def test_suggestion_sur_la_fiche(self):
        h = panneau_avis.html("Anse", "x", "mouillage", [], CONFIG)
        self.assertIn('data-etat="suggestion" data-form-suggestion hidden', h)
        for champ in ('name="genre" value="modification"', 'name="champ"', 'name="valeur" type="text" maxlength="200"', 'name="texte" maxlength="1000"', "data-si-modification"):
            self.assertIn(champ, h, champ)
        self.assertIn("faits_libelles", panneau_avis.donnees(CONFIG))
        self.assertEqual(panneau_avis.donnees(CONFIG)["faits_libelles"]["profondeur"], "Profondeur (m, ex. 3–8)")
        for attendu in ("'erreur' : 'modification'", "formulaireSuggestion(mode, r[1])", "contenu: genre === 'modification' ? { modification: { champ: champ, valeur:"):
            self.assertIn(attendu, AVIS_JS, attendu)


class Admin(unittest.TestCase):
    def test_accepter_avec_fiche_creee(self):
        import moderation
        from unittest import mock
        appels = []
        with mock.patch.object(moderation, "appeler", lambda chemin, methode="GET", corps=None, prefer=None, config=None: appels.append((chemin, corps)) or [{"id": 2, **corps}]):
            moderation.decider({"genre": "suggestion", "id": 2, "action": "accepter", "place_ext_key": "admin/abc"}, {"url": "u", "service": "s"})
            moderation.decider({"genre": "avis", "id": 7, "action": "publier", "place_ext_key": "pas pour un avis"}, {"url": "u", "service": "s"})
        self.assertEqual(appels[0], ("/rest/v1/suggestions?id=eq.2", {"statut": "publie", "motif_refus": None, "place_ext_key": "admin/abc"}))
        self.assertNotIn("place_ext_key", appels[1][1])
        js = (RACINE / "admin/moderation.js").read_text(encoding="utf-8")
        for attendu in ("'Créer la fiche'", "api('api/lieu'", "api('api/reporter'", "await decider('accepter'", "statut_publication: 'brouillon'", "decider('accepter', { place_ext_key: r.k })", "propositionsCarte", "'#e8590c'"):
            self.assertIn(attendu, js, attendu)


class Migration(unittest.TestCase):
    def test_015_autres_noms(self):
        """015 = la fonction de 004 avec la clé autres_noms (que proposer.js envoie) ; rien d'autre ne change."""
        m = (RACINE / "db/migrations/015_proposer_autres_noms.sql").read_text(encoding="utf-8")
        a = (RACINE / "db/migrations/004_avis.sql").read_text(encoding="utf-8")
        corps = lambda t: re.search(r"FUNCTION suggestions_avant\(\)[\s\S]*?END \$\$;", t).group(0)
        self.assertIn("'modification', 'autres_noms'", corps(m))
        self.assertIn("valeurs_invalides: autres_noms", corps(m))
        retire = re.sub(r"  IF NEW.contenu \? 'autres_noms'[\s\S]*?END IF;\n", "", corps(m)).replace(", 'autres_noms'", "")
        self.assertEqual(retire, corps(a))
        self.assertIn("contenu.autres_noms = autres", PROPOSER_JS)
        self.assertTrue(m.rstrip().endswith("COMMIT;"))


class Acces(unittest.TestCase):
    """D077 : le bouton « Proposer un lieu » dans l'espace membre, sur les pages de destination et sur la page de recherche."""
    BOUTON = 'href="/fr/proposer-un-lieu/">'

    def test_espace_membre_toujours(self):
        page = [p for p in page_compte.construire() if p["nom"] == "compte"][0]["contenu"]
        panneau = page[page.index('<h1 class="t-h1">Mes suggestions</h1>'):]
        self.assertLess(panneau.index(self.BOUTON), panneau.index('data-liste="suggestions"'), "hors de l'état vide, que la liste remplace")

    def test_destination(self):
        import page_zone
        self.assertIn(self.BOUTON, page_zone.proposer())
        src = (ICI.parent / "page_zone.py").read_text(encoding="utf-8")
        self.assertIn("escales = carte + iles + ouvert + escales + proposer()", src)

    def test_recherche(self):
        src = (ICI.parent / "build.py").read_text(encoding="utf-8")
        self.assertIn('<p class="r-proposer">Vous ne trouvez pas', src)
        self.assertIn('/{donnees.LANGUE}/proposer-un-lieu/">', src)


class EspaceMembre(unittest.TestCase):
    def test_mes_suggestions(self):
        page = [p for p in page_compte.construire() if p["nom"] == "compte"][0]["contenu"]
        self.assertIn('href="/fr/compte/../proposer-un-lieu/"'.replace("compte/../", ""), page)
        js = (ICI.parent / "assets/compte.js").read_text(encoding="utf-8")
        for attendu in ("chargerContributions()", "/rest/v1/suggestions?select=id,genre,nom,ext_key,lieux(nom),statut,motif_refus,place_ext_key", "/rest/v1/avis?select=id,ext_key,lieux(nom),note,visite,statut,motif_refus",
                        "[data-compteur=\"avis\"]", "T('Motif : {motif}'"):
            self.assertIn(attendu, js, attendu)


if __name__ == "__main__":
    unittest.main()
