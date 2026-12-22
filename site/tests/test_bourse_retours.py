"""python3 -m unittest tests.test_bourse_retours  (depuis site/)

Bourse aux équipiers, retours du fondateur du 17/12/2026 (D126) : libellé de l'en-tête, aucune promesse de gratuité,
« Que cherchez-vous ? » en six cartes, formulaire selon le choix (bateau saisi sur place, zone et période floue de l'équipier,
texte proposé), demande de connexion lisible, annonces d'essai jamais lues en production. Sans assemblage du site ; la base
est vérifiée par db/essais/035_pglite.mjs.
"""
import json
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent))
import page_equipiers  # noqa: E402
import page_missions  # noqa: E402

RACINE, ASSETS = ICI.parent.parent, ICI.parent / "assets"
JS = (ASSETS / "equipiers.js").read_text(encoding="utf-8")
CSS = (ASSETS / "equipiers.css").read_text(encoding="utf-8")
M035 = (RACINE / "db/migrations/035_bourse_retours.sql").read_text(encoding="utf-8")
GABARIT = (ICI.parent / "pages/gabarit.html").read_text(encoding="utf-8")
CONFIG = {"url": "https://exemple.supabase.co", "cle": "cle-publique", "fournisseurs": ["google"]}
PUBLIER = page_equipiers.publier(CONFIG)


class Textes(unittest.TestCase):
    def test_libelle_de_l_entete(self):
        self.assertIn('href="/fr/equipiers/" title="Bourse aux équipiers">{{icone:ship-wheel}}<span>Bourse aux équipiers</span>', GABARIT)
        self.assertNotIn("<span>Équipiers</span>", GABARIT)

    def test_aucune_promesse_de_gratuite(self):
        """« On va passer en payant un jour, pour l'instant on ne dit rien » : ni « gratuit » ni « pour toujours »."""
        pages = [page_equipiers.liste(CONFIG), PUBLIER, page_equipiers.annonce(CONFIG), page_equipiers.membre(CONFIG),
                 page_missions.liste(CONFIG), page_missions.mission(CONFIG), page_missions.publier(CONFIG)]
        pages += [p["description"] for p in page_equipiers.construire()]
        for html in pages:
            self.assertIsNone(re.search(r"gratuit|pour toujours|sans abonnement", html, re.I), html[:80])


class Choix(unittest.TestCase):
    def test_six_cartes_en_deux_colonnes(self):
        self.assertEqual(PUBLIER.count('class="q-choix__colonne"'), 2)
        cartes = re.findall(r'data-pour="([a-z-]+)"', PUBLIER)
        self.assertEqual(cartes, ["equipier", "pro", "regate", "equipiers", "marin-pro", "equipage-regate"])
        self.assertIn('href="/fr/emplois-en-mer/publier/" data-pour="marin-pro"', PUBLIER)  # le loueur et le propriétaire qui paie

    def test_un_seul_bouton_publier(self):
        liste = page_equipiers.liste(CONFIG)
        self.assertEqual(liste.count(f'href="{page_equipiers.PUBLIER}"'), 2)  # l'en-tête et « Publiez la vôtre »
        self.assertNotIn("Je cherche un bateau</a>", liste)

    def test_parties_selon_le_choix(self):
        """Chaque partie conditionnelle nomme des choix connus du script ; la régate n'apparaît que si on la choisit."""
        pour = set(re.search(r"var POUR = \{([^}]*)\}", JS).group(1).replace("'", "").replace(" ", "").split(","))
        connus = {x.split(":")[0] for x in pour}
        self.assertEqual(connus, {"equipier", "pro", "regate", "equipiers", "equipage-regate"})
        for si in re.findall(r'data-si="([^"]+)"', PUBLIER):
            self.assertTrue(set(si.split()) <= connus, si)
        self.assertIn('data-si="regate equipage-regate"><legend class="t-h3">La régate', PUBLIER)
        self.assertNotIn("Pour une régate (facultatif)", PUBLIER)

    def test_champs_lus_par_le_script(self):
        for champ in ("b_type", "b_modele", "b_longueur", "b_cabines", "b_annee", "b_photos", "z_depart", "z_arrivee", "quand", "mois",
                      "saison", "q_du", "q_au", "regate", "post", "texte"):
            self.assertIn(f'name="{champ}"', PUBLIER, champ)
            self.assertRegex(JS, rf"f\.{champ}\b|elements\.{champ}\b|'{champ}'|name=\"{champ}\"", champ)
        for v, _ in page_equipiers.TYPES_BATEAU:
            self.assertIn(f"{v}:", JS)
            self.assertIn(f"'{v}'", M035 + "'mono' 'cata' 'moteur_lent'")

    def test_formulaire_allege(self):
        """Le bateau se saisit ici ; l'itinéraire et la caisse sont repliés et facultatifs ; l'import est proposé en tête."""
        self.assertLess(PUBLIER.index("data-import-ouvrir"), PUBLIER.index("Le bateau"))
        self.assertIn('<details class="q-plus"><summary>Itinéraire et escales', PUBLIER)
        self.assertIn('<details class="k-groupe q-plus" data-si="equipiers equipage-regate"><summary class="t-h3">La caisse de bord', PUBLIER)
        self.assertIn("« Martinique » suffit.", PUBLIER)
        self.assertNotIn("Ajoutez d’abord votre bateau", JS)

    def test_connexion_lisible(self):
        """La demande de connexion a sa feuille sur la page (avis.css et compte.css n'y sont pas) et dit le retour au formulaire."""
        for html in (PUBLIER, page_missions.publier(CONFIG)):
            self.assertIn('class="v-etat q-connexion" data-etat="connexion"', html)
            self.assertIn("vous revenez ensuite sur ce formulaire", html)
        for regle in (".q-bourse .k-fournisseurs", ".q-bourse .k-tiers__logo", ".q-connexion"):
            self.assertIn(regle, CSS)


class Essais(unittest.TestCase):
    def test_vue_selon_le_site(self):
        self.assertIn("'annonces_publiques' : 'annonces_essais'", JS)
        self.assertNotIn("'/rest/v1/annonces_publiques?", JS)
        self.assertIn("CREATE OR REPLACE VIEW annonces_publiques AS SELECT * FROM annonces_essais WHERE NOT essai;", M035)
        self.assertEqual(M035.count("AND NOT NEW.essai) EXECUTE FUNCTION"), 2)  # ni alerte ni Telegram
        self.assertNotRegex(M035, r"GRANT (INSERT|UPDATE) \([^)]*essai")

    def test_script_d_essai(self):
        sql = (RACINE / "db/essais/annonces_essai.sql").read_text(encoding="utf-8")
        self.assertEqual(sql.count("INSERT INTO annonces"), 50)
        self.assertEqual(sql.count(", true);"), 50)  # essai = true, dernière colonne
        self.assertIn("essai visible en production", sql)
        effacer = (RACINE / "db/essais/annonces_essai_effacer.sql").read_text(encoding="utf-8")
        self.assertIn("DELETE FROM annonces WHERE essai;", effacer)


@unittest.skipUnless(shutil.which("node"), "node absent")
class Script(unittest.TestCase):
    def test_titre_et_periode(self):
        """Une annonce partie d'une zone, sans arrivée, sur un mois ; la production lit la vue sans essais."""
        harnais = ("const src = require('fs').readFileSync(0, 'utf8');"
                   "global.window = {portolea: {T: (s, v) => s.replace(/\\{(\\w+)\\}/g, (m, k) => v[k]), esc: s => s, LANGUE: 'fr', sb: {},"
                   " chemin: k => '/fr/equipiers/', mois: d => 'mois ' + d.slice(0, 7), date: d => d}};"
                   "global.document = {querySelector: s => s === '.q-bourse' ? {getAttribute: () => null} : null};"
                   "eval(src); const l = window.portolea.bourse.lien;"
                   "console.log(JSON.stringify([l({id: 7, zone_depart: {k: 'MQ', n: 'Martinique'}}),"
                   " l({id: 8, depart_nom: 'Le Marin', zone_arrivee: {k: 'VC', n: 'Saint-Vincent'}})]));")
        sortie = subprocess.run(["node", "-e", harnais], input=JS, capture_output=True, text=True, timeout=30)
        self.assertEqual(sortie.returncode, 0, sortie.stderr)
        self.assertEqual(json.loads(sortie.stdout), ["/fr/equipiers/annonce/7-martinique/", "/fr/equipiers/annonce/8-le-marin--saint-vincent/"])


if __name__ == "__main__":
    unittest.main()
