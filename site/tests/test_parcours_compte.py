"""Parcours de création de compte (D097) : compte demandé après les six questions de la page itinéraire (D147, 29/12/2026 ;
à l'entrée auparavant), inscription à une case, première personnalisation dans la fenêtre d'envoi, marque saisie affichée
sans vérification (migration 022). Contrôles hors base."""
import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent))
import page_compte  # noqa: E402
import page_itineraire  # noqa: E402

RACINE, ASSETS = ICI.parent.parent, ICI.parent / "assets"
PAGE = (ASSETS / "itineraire-page.js").read_text(encoding="utf-8")
ENVOI = (ASSETS / "itineraire-envoi.js").read_text(encoding="utf-8")
COMPTE = (ASSETS / "compte.js").read_text(encoding="utf-8")
M022 = (RACINE / "db/migrations/022_marque_saisie.sql").read_text(encoding="utf-8")
PY = (ICI.parent / "page_itineraire.py").read_text(encoding="utf-8")


def fonction(source, nom):
    """Une fonction de premier niveau d'un script (deux espaces d'indentation), accolades comptées : sans accolade dans ses chaînes."""
    debut = source.index("\n  function " + nom + "(") + 1
    profondeur, i = 0, source.index("{", debut)
    while True:
        profondeur += {"{": 1, "}": -1}.get(source[i], 0)
        if profondeur == 0:
            return source[debut:i + 1]
        i += 1


class ParcoursCompte(unittest.TestCase):
    def test_compte_apres_les_questions(self):
        """Fondateur, 29/12/2026 (revient sur l'entrée de D097, qui arrêtait le visiteur avant la première question) : les six
        questions d'abord ; le bloc de connexion prend ensuite la place du formulaire, la demande dite au-dessus de ses boutons."""
        self.assertIn("{acces}{attente}{formulaire()}", PY)
        self.assertNotIn("function porte(", PAGE)  # plus de mur à l'entrée
        self.assertIn("sb.connecter(f, location.origin + location.pathname)", PAGE)  # D102 : le fournisseur ramène sur cette page
        self.assertNotIn("portolea.retour", PAGE)
        self.assertIn("window.portolea.enteteMembre();", PAGE)  # l'en-tête passe à « Mon espace » dès le retour
        html = page_itineraire.construire()[0]["contenu"]
        bloc = html[html.index('data-etat="connexion"'):html.index("data-form")]
        for attendu in ("Créez votre compte gratuit pour voir votre itinéraire", "data-acces-demande", "data-acces-erreur", "data-fournisseurs-liste", "data-acces-retour"):
            self.assertIn(attendu, bloc, attendu)
        # Au retour du fournisseur, la demande gardée dans l'onglet repart d'elle-même : « Calcul du programme… » tient la place
        # du formulaire, puis le programme (membre) ou la fenêtre de bienvenue, qui relance le calcul (nouveau membre).
        self.assertIn("if (auRetour) etat('attente');", PAGE)
        self.assertIn("if (memo(CLE_LANCER)) { memo(CLE_LANCER, null); soumettre(); return null; }", fonction(PAGE, "demarrer"))
        self.assertIn("if (memo(CLE_LANCER)) { memo(CLE_LANCER, null); soumettre(); }", fonction(PAGE, "inscrire"))
        # « Modifier ma demande », dans le bloc : le formulaire revient, la demande n'attend plus.
        retour = PAGE[PAGE.index("c('[data-acces-retour]')"):]
        self.assertLess(retour.index("memo(CLE_LANCER, null); etat('');"), retour.index("else if"))

    @unittest.skipUnless(shutil.which("node"), "node absent")
    def test_aiguillage_vers_le_programme(self):
        """Le visiteur qui crée son compte par ce parcours arrive à son programme : visiteur, membre, nouveau membre, session
        expirée et connexion refusée, joués sur les fonctions de la page."""
        code = ("var stock = {}, sessionStorage = { getItem: function (k) { return k in stock ? stock[k] : null; }, setItem: function (k, v) { stock[k] = String(v); }, removeItem: function (k) { delete stock[k]; } };\n"
                "var CLE_LANCER = 'portolea.itineraire.lancer', suivis = [], appels = [], refus = '', demande = null, faites = {}, ouverte = null, signaux = null, cfg = { url: 'x' };\n"
                "function el(nom) { return { hidden: true, textContent: '', getAttribute: function () { return nom; }, scrollIntoView: function () {}, focus: function () {}, querySelector: function () { return this; } }; }\n"
                "var blocs = { connexion: el('connexion'), attente: el('attente') }, alerte = el(''), recap = el(''), form = { hidden: false };\n"
                "var racine = { querySelectorAll: function () { return [blocs.connexion, blocs.attente]; },\n"
                "  querySelector: function (s) { return s === '[data-acces-erreur]' ? alerte : s === '[data-acces-demande]' ? recap : blocs.connexion; } };\n"
                "var window = { portolea: { suivre: function (n) { suivis.push(n); } } };\n"
                "function T(t) { return t; } function lire() { return { debut: '2027-01-02', fin: '2027-01-09', nuits: 5, style: 'equilibre' }; }\n"
                "function enBref(n) { return 'Le Marin · ' + n + ' nuits'; } function prochaine() { return null; } function ouvrirEtape() {} function brouillon() {}\n"
                "function erreur() { appels.push('erreur'); } function calculer() { appels.push('calculer'); } function bienvenue() { appels.push('bienvenue'); }\n"
                "var connecte = false, profil = null;   // profil : null, à créer ; 'expire', session refusée par le service\n"
                "function oublier() { appels.push('oublier'); connecte = false; } function session() { return connecte ? {} : null; }\n"
                "function membre() { return profil === 'expire' ? Promise.reject({ statut: 401 }) : profil ? Promise.resolve(profil) : Promise.reject(new Error('profil')); }\n"
                + "\n".join(fonction(PAGE, n) for n in ("memo", "etat", "demanderCompte", "soumettre"))
                + "\nfunction vue() { return { connexion: !blocs.connexion.hidden, attente: !blocs.attente.hidden, formulaire: !form.hidden, lancer: memo(CLE_LANCER),\n"
                "  appels: appels.splice(0), suivis: suivis.splice(0), demande: recap.textContent, alerte: alerte.hidden ? null : alerte.textContent }; }\n"
                "function tour() { return new Promise(function (ok) { setTimeout(ok, 0); }); }\n"
                "(async function () {\n"
                "  var r = {};\n"
                "  soumettre(); r.visiteur = vue();\n"                                                      # « Créer mon itinéraire », sans compte
                "  connecte = true; profil = { pseudo: 'x' }; memo(CLE_LANCER, null); soumettre(); r.attente = vue(); await tour(); r.membre = vue();\n"   # retour d'un membre
                "  profil = null; soumettre(); await tour(); r.nouveau = vue();\n"                           # retour d'un nouveau membre
                "  profil = { pseudo: 'x' }; memo(CLE_LANCER, null); soumettre(); await tour(); r.inscrit = vue();\n"   # sa case cochée (inscrire())
                "  profil = 'expire'; soumettre(); await tour(); r.expiree = vue();\n"
                "  refus = 'Connexion refusée : annulée'; soumettre(); r.refusee = vue(); soumettre(); r.ensuite = vue();\n"
                "  console.log(JSON.stringify(r));\n"
                "})();")
        r = json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True).stdout)
        bloc = {"connexion": True, "attente": False, "formulaire": False, "lancer": "1", "appels": [], "suivis": ["itineraire_connexion_demandee"],
                "demande": "Le Marin · 7 nuits", "alerte": None}   # les dates disent les nuits ; la demande attend dans l'onglet
        self.assertEqual(r["visiteur"], bloc)
        self.assertEqual([r["attente"][k] for k in ("connexion", "attente", "formulaire")], [False, True, False])   # « Calcul du programme… »
        self.assertEqual([r["membre"]["appels"], r["membre"]["lancer"]], [["calculer"], None])
        self.assertEqual([r["nouveau"]["appels"], r["nouveau"]["lancer"], r["nouveau"]["connexion"]], [["bienvenue"], "1", False])   # la fenêtre, puis le calcul
        self.assertEqual(r["inscrit"]["appels"], ["calculer"])
        self.assertEqual(r["expiree"], dict(bloc, appels=["oublier"]))
        self.assertEqual(r["refusee"], dict(bloc, suivis=["itineraire_connexion_refusee"], alerte="Connexion refusée : annulée"))
        self.assertEqual(r["ensuite"], bloc)   # le refus ne se redit pas

    def test_inscription_a_une_case(self):
        f = page_compte.finalisation()
        self.assertEqual(f.count('type="checkbox"'), 1)
        self.assertIn("J’ai 15 ans ou plus et j’accepte", f)
        for absent in ('name="pro"', 'name="langue"', 'name="alertes"', 'name="age"'):
            self.assertNotIn(absent, f)
        # Sur la page itinéraire comme dans l'espace membre, les trois preuves de D038 restent enregistrées.
        self.assertIn("[['cgu', cfg.cgu], ['confidentialite', cfg.cgu], ['age', '15']]", PAGE)
        # La fenêtre de bienvenue est dans la page (traduite avec elle), avec les champs de l'espace membre ; le script ne l'écrit pas.
        b = page_itineraire.bienvenue()
        self.assertEqual(b.count('type="checkbox"'), 1)
        self.assertIn(page_compte.champs_inscription("bienvenue-pseudo"), b)
        self.assertNotIn("bienvenue-titre", PAGE)
        self.assertIn("{ document: 'cgu', version: cfg.cgu }, { document: 'confidentialite', version: cfg.cgu }, { document: 'age', version: '15' }", COMPTE)

    def test_personnalisation_a_l_envoi(self):
        # Un seul choix, personnaliser ou non (fondateur, 12/12/2026) : trois options étaient de trop.
        for attendu in ('type="checkbox" name="marque"', "rpc/creer_entreprise", "document: 'analyse_site'", "statut: 'valide'"):
            self.assertIn(attendu, ENVOI)
        self.assertNotIn('type="radio" name="marque"', ENVOI)
        self.assertIn("if (logoEnAttente) corps.marque_du_site = false; else if (propose) corps.marque_du_site = true;", COMPTE)

    def test_marque_saisie_sans_verification(self):
        self.assertIn("ADD COLUMN marque_du_site boolean NOT NULL DEFAULT false", M022)
        self.assertIn("SELECT * INTO m FROM entreprises WHERE id = i.entreprise_id;", M022)  # vérifiée ou non : le nom s'affiche
        self.assertIn("m_saisie := m_verifiee OR m.marque_du_site IS NOT TRUE;", M022)
        self.assertIn("'logo_chemin', CASE WHEN m_saisie THEN m.logo_chemin END", M022)
        self.assertIn("CASE WHEN m.id IS NULL OR NOT m_verifiee THEN NULL ELSE (", M022)  # bases : entreprises vérifiées seulement

    def test_suppression_du_compte_d_un_pro(self):
        # Recette du 13/12/2026 : un pro seul dans son entreprise ne pouvait plus supprimer son compte (23514). Les itinéraires
        # personnels s'effacent après le sort de l'entreprise, pour emporter ceux qu'elle vient de rendre à leur auteur.
        m = (RACINE / "db/migrations/023_suppression_compte_pro.sql").read_text(encoding="utf-8")
        self.assertLess(m.index("DELETE FROM entreprises WHERE id = e;"),
                        m.index("DELETE FROM itineraires WHERE auteur_id = OLD.id AND entreprise_id IS NULL;"))
        # Son logo part avant le compte, s'il est seul : la base ne vide pas le stockage.
        self.assertIn("rows.length === 1 ? stockage(logo, { method: 'DELETE' }) : null", COMPTE)

    def test_l_en_tete_suit_la_session(self):
        # L'en-tête restait « Mon espace » après « Annuler » (recette du 13/12/2026) : la page repart de zéro.
        self.assertIn("supprimer_mon_compte', { method: 'POST', corps: {} }).then(function () { oublier(); location.reload(); }", PAGE)
        # Et « Se connecter » dans l'espace membre au retour du fournisseur : site.js passe avant que la session soit gardée.
        self.assertLess(COMPTE.index("expires_at: Math.floor(Date.now() / 1000) + (parseInt(p.get('expires_in'), 10) || 3600) });"),
                        COMPTE.index("window.portolea.enteteMembre();"))


class AppareilApresSuppression(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "node absent")
    def test_l_appareil_oublie_ce_qu_il_gardait(self):
        # Recette du 30/12/2026 : après « Supprimer mon compte », le bateau du générateur, les recherches et les fiches vues restaient
        # sur l'appareil alors que la page les annonce effacés. Les papiers de clearance gardent leur propre bouton (D099).
        code = "\n".join([
            "const l = {'portolea.itineraire.profil': '{}', 'portolea.recherches': '[]', 'portolea.fiches': 'a|b', 'portolea.papiers': '{}', 'portolea.session': 'x'};",
            "const s = {'portolea.itineraire': '{}', 'portolea.itineraire.lancer': '1', 'portolea.retour': '/fr/'};",
            "const magasin = (o) => ({getItem: (k) => (k in o ? o[k] : null), setItem: (k, v) => { o[k] = String(v); }, removeItem: (k) => { delete o[k]; }});",
            "global.localStorage = magasin(l); global.sessionStorage = magasin(s); global.window = {confirm: () => true}; global.location = {href: ''};",
            "const entreprise = null, monRole = null, URL_CONNEXION = '/fr/compte/connexion/';",
            "const sb = {api: () => Promise.resolve(null), oublier: () => { delete l['portolea.session']; }};",
            "const T = (x) => x, dire = (m) => console.log('ERREUR ' + m), rpc = () => Promise.resolve([]), stockage = () => Promise.resolve();",
            fonction(COMPTE, "supprimerCompte"),
            "supprimerCompte();",
            "setTimeout(() => console.log(JSON.stringify({l: Object.keys(l), s: Object.keys(s), href: location.href})), 50);"])
        r = json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True).stdout)
        self.assertEqual(r, {"l": ["portolea.papiers"], "s": ["portolea.retour"], "href": "/fr/compte/connexion/#supprime"})


if __name__ == "__main__":
    unittest.main()
