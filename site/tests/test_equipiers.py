"""python3 -m unittest tests.test_equipiers  (depuis site/)

Bourse aux équipiers (D120, lot 2) : migration 029 (annonces, vue publique, contrôle par règles), pages /fr/equipiers/,
onglet Mes annonces. Sans assemblage du site. Le comportement de la base (RLS, règles du texte, quotas, vue, export) est
vérifié par db/essais/029_pglite.mjs.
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
import page_compte  # noqa: E402
import page_equipiers  # noqa: E402

RACINE, ASSETS = ICI.parent.parent, ICI.parent / "assets"
M028 = (RACINE / "db/migrations/028_mes_bateaux.sql").read_text(encoding="utf-8")
M029 = (RACINE / "db/migrations/029_annonces.sql").read_text(encoding="utf-8")
JS = (ASSETS / "equipiers.js").read_text(encoding="utf-8")
COMPTE = (ASSETS / "compte.js").read_text(encoding="utf-8")
CONFIG = {"url": "https://exemple.supabase.co", "cle": "cle-publique", "fournisseurs": ["google"]}


class Migration(unittest.TestCase):
    def test_forme(self):
        self.assertTrue(M029.startswith("-- 029") and "BEGIN;" in M029 and M029.rstrip().endswith("COMMIT;"))
        self.assertTrue((RACINE / "db/essais/029_pglite.mjs").exists())
        self.assertIn("NOTIFY pgrst", M029)

    def test_seule_la_vue_est_publique(self):
        """anon lit la vue, jamais la table ; la vue ne montre ni les ids de lieux internes ni l'itinéraire."""
        publics = re.findall(r"GRANT [^;]*TO anon[^;]*;", M029)
        self.assertTrue(publics and all("annonces_publiques" in g for g in publics), publics)
        vue = M029[M029.index("VIEW annonces_publiques"):]
        vue = vue[:vue.index(";")]
        colonnes = vue[:vue.index("FROM annonces")]
        for interdit in ("depart_id", "arrivee_id", "itineraire_id,", "a.bateau_id"):
            self.assertNotIn(interdit, colonnes)
        self.assertIn("statut IN ('publiee', 'pourvue')", vue)

    def test_ce_que_le_membre_ecrit(self):
        """Ni le statut suspendue, ni l'auteur, ni les ids internes ne s'écrivent depuis le site ; la base fixe le reste."""
        insertion = re.search(r"GRANT INSERT \(([^)]*)\) ON annonces", M029).group(1)
        maj = re.search(r"GRANT UPDATE \(([^)]*)\) ON annonces", M029).group(1)
        for col in ("depart_id", "arrivee_id", "cree_le", "modifie_le", "id"):
            self.assertNotRegex(insertion, rf"\b{col}\b")
            self.assertNotRegex(maj, rf"\b{col}\b")
        self.assertNotIn("membre_id", maj)
        self.assertIn("reserve_aux_moderateurs", M029)

    def test_export_garde_028(self):
        cles = lambda t: re.findall(r"'(\w+)', \(SELECT", t)  # noqa: E731
        self.assertEqual(cles(M029[M029.index("FUNCTION mes_donnees"):]), cles(M028[M028.index("FUNCTION mes_donnees"):]) + ["annonces"])
        self.assertIn("SECURITY INVOKER STABLE SET search_path = public", M029)

    def test_messages_de_refus_connus_du_formulaire(self):
        """Chaque refus levé par la base a sa phrase dans equipiers.js."""
        levees = set(re.findall(r"RAISE EXCEPTION '([a-z_]+)", M029))
        levees |= {f"annonce_refusee_{r}" for r in re.findall(r"THEN '(\w+)'", M029[M029.index("FUNCTION annonce_controle"):])}
        levees.discard("annonce_refusee_")
        for cle in levees:
            self.assertIn(f"{cle}:", JS, cle)


class Pages(unittest.TestCase):
    PAGES = {p["nom"]: p for p in page_equipiers.construire()}

    def test_trois_pages(self):
        self.assertEqual(set(self.PAGES), {"equipiers", "equipiers-annonce", "equipiers-membre", "equipiers-publier"})
        self.assertFalse(self.PAGES["equipiers"]["noindex"])  # la recherche est dans le plan du site
        for nom in ("equipiers-annonce", "equipiers-membre", "equipiers-publier"):  # profils fermés aux moteurs (§ 6 Q3)
            self.assertTrue(self.PAGES[nom]["noindex"], nom)
        self.assertEqual(self.PAGES["equipiers-annonce"]["chemin"], "fr/equipiers/annonce/index.html")
        for p in self.PAGES.values():
            self.assertEqual(p["scripts"][0], "site.js")
            self.assertEqual(p["scripts"][-1], "equipiers.js")
        self.assertIn("avis.js", self.PAGES["equipiers-publier"]["scripts"])  # boutons de connexion

    def test_reecriture_des_annonces(self):
        redirections, entetes = page_equipiers.regles_hebergeur({"fr/equipiers/annonce/index.html": ""})
        self.assertIn("/fr/equipiers/annonce/* /fr/equipiers/annonce/ 200", redirections)
        self.assertIn("/en/crew/annonce/* /fr/equipiers/annonce/ 200", redirections)  # pas encore de page anglaise ; segment traduit (lot 8)
        self.assertIn("/fr/equipiers/membre/* /fr/equipiers/membre/ 200", redirections)
        self.assertEqual(entetes.count("X-Robots-Tag: noindex"), 2 * len(page_equipiers.i18n.LANGUES))

    def test_vues_et_configuration(self):
        for nom, vue in (("equipiers", "liste"), ("equipiers-annonce", "annonce"), ("equipiers-membre", "membre"), ("equipiers-publier", "publier")):
            html = self.PAGES[nom]["contenu"]
            self.assertIn(f'data-vue="{vue}"', html)
            self.assertIn('data-index="/assets/recherche.json"', html)
            self.assertIn("equipiers.css?v=", html)

    def test_regles_et_securite_dites(self):
        """Avant d'écrire, le membre lit les règles ; l'annonce porte l'avertissement de navigation et la mise en garde acompte."""
        publier, annonce = self.PAGES["equipiers-publier"]["contenu"], self.PAGES["equipiers-annonce"]["contenu"]
        for regle in ("critère d’âge ni de genre", "Pas d’acompte", "Pas de numéro"):
            self.assertIn(regle, publier)
        self.assertIn("Ne payez jamais d’acompte", annonce)
        self.assertIn("non destinées à la navigation", annonce)
        self.assertIn("non vérifiée par Portolea", annonce)

    def test_champs_du_formulaire_lus_par_le_script(self):
        html = self.PAGES["equipiers-publier"]["contenu"]
        for champ in ("sens", "bateau_id", "itineraire_id", "depart", "arrivee", "date_debut", "date_fin", "dates_souples", "escale",
                      "places", "experience", "poste_l", "poste_m", "devise", "texte"):
            self.assertIn(f'name="{champ}"', html, champ)
            self.assertRegex(JS, rf"\b(f|form\.elements)\.{champ}\b|name=\"{champ}\"|'{champ}'|\[name=\"{champ}\"\]", champ)
        for v, _ in page_equipiers.EXPERIENCES:
            self.assertIn(f"{v}:", JS)
        for code, _ in page_equipiers.LANGUES_BORD:
            self.assertIn(f'name="langue_{code}"', html)
        for devise in page_equipiers.DEVISES:
            self.assertIn(devise, M029)

    def test_espace_membre(self):
        espace = page_compte.espace()
        self.assertIn('data-panneau="annonces"', espace)
        self.assertIn('data-liste="annonces"', espace)
        self.assertIn("chargerAnnonces();", COMPTE)
        self.assertIn("P.chemin('equipiers') + 'publier/?itineraire='", COMPTE)


@unittest.skipUnless(shutil.which("node"), "node absent")
class Script(unittest.TestCase):
    def test_adresse_d_une_annonce(self):
        """Le lien d'une annonce : id, puis départ--arrivée sans accents ; la page d'annonce relit l'id seul."""
        harnais = ("const src = require('fs').readFileSync(0, 'utf8');"
                   "global.window = {portolea: {T: (s, v) => s.replace(/\\{(\\w+)\\}/g, (m, k) => v[k]), esc: s => s, LANGUE: 'fr', sb: {}, chemin: k => '/fr/equipiers/'}};"
                   "global.document = {querySelector: s => s === '.q-bourse' ? {getAttribute: () => null} : null};"
                   "eval(src); const l = window.portolea.bourse.lien;"
                   "console.log(JSON.stringify([l({id: 12, depart_nom: 'Le Marin', arrivee_nom: 'Bequia (Port Elizabeth)'}),"
                   " l({id: 3, depart_nom: 'Île à Vache', arrivee_nom: ''})]));")
        sortie = subprocess.run(["node", "-e", harnais], input=JS, capture_output=True, text=True, timeout=30)
        self.assertEqual(sortie.returncode, 0, sortie.stderr)
        self.assertEqual(json.loads(sortie.stdout), ["/fr/equipiers/annonce/12-le-marin--bequia-port-elizabeth/",
                                                     "/fr/equipiers/annonce/3-ile-a-vache/"])  # D126 : sans arrivée, le départ seul
        self.assertRegex(JS, r"/\\/annonce\\/\(\\d\+\)/")  # segment traduit selon la langue (lot 8)


if __name__ == "__main__":
    unittest.main()
