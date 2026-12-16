"""Signalement (DSA, notice & action ; recette B4, D121) : un avis, une photo ou une information erronée de la fiche, signalés
depuis la page dans le volet d'avis, avec ou sans compte (e-mail pour la réponse), accusé de réception à l'écran.

Vérifié hors ligne : le formulaire envoie ce que la table `signalements` accepte (004, 024 : objets, motifs, e-mail, longueurs),
les erreurs de la base donnent un message lisible, la fiche n'a plus qu'une voie (« Signaler une information erronée »).
"""
import json
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ICI = Path(__file__).resolve().parent
RACINE = ICI.parent.parent
sys.path.insert(0, str(ICI.parent))
import i18n  # noqa: E402
import page_lieu  # noqa: E402

AVIS_JS = (ICI.parent / "assets/avis.js").read_text(encoding="utf-8")
M004 = (RACINE / "db/migrations/004_avis.sql").read_text(encoding="utf-8")
M024 = (RACINE / "db/migrations/024_signalements_quota_index.sql").read_text(encoding="utf-8")
NOYAU = "function T(s, v) { return v ? s.replace(/\\{(\\w+)\\}/g, function (m, k) { return k in v ? v[k] : m; }) : s; }"


def fonction(nom):
    """Une fonction de premier niveau d'avis.js (dans l'IIFE), accolades comptées."""
    debut = AVIS_JS.index("\n  function " + nom + "(") + 1
    profondeur, i = 0, AVIS_JS.index("{", debut)
    while True:
        profondeur += {"{": 1, "}": -1}.get(AVIS_JS[i], 0)
        if profondeur == 0:
            return AVIS_JS[debut:i + 1]
        i += 1


def ligne(debut):
    return next(l for l in AVIS_JS.splitlines() if l.strip().startswith(debut))


def node(code):
    return json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True).stdout)


def table_signalements():
    return re.search(r"CREATE TABLE signalements \((.*?)\n\);", M004, re.S).group(1)


class MemeRegleQueLaBase(unittest.TestCase):
    def test_motifs_et_objets(self):
        table = table_signalements()
        motifs_base = re.findall(r"'(\w+)'", re.search(r"motif\s+text NOT NULL CHECK \(motif IN \(([^)]*)\)", table).group(1))
        motifs_js = re.findall(r"\['(\w+)', T\(", AVIS_JS[AVIS_JS.index("var MOTIFS"):AVIS_JS.index("var RUBRIQUES")])
        self.assertEqual(motifs_js, motifs_base)
        objets = re.findall(r"'(\w+)'", re.search(r"CHECK \(objet IN \(([^)]*)\)", table).group(1))
        for objet in ("avis", "photo", "lieu"):
            self.assertIn(objet, objets)
            self.assertIn(f'data-signaler="{objet}"' if objet != "lieu" else "data-signaler", AVIS_JS)

    def test_email_et_longueurs(self):
        regle = re.search(r"email ~ '([^']+)'", table_signalements()).group(1)
        self.assertIn(f"var EMAIL = /{regle.replace('/', chr(92) + '/')}/;", AVIS_JS)
        self.assertIn("char_length(email) <= 120", M024)
        self.assertIn('name="email" type="email" maxlength="120"', AVIS_JS)
        self.assertIn("texte      text CHECK (char_length(texte) <= 1000)", table_signalements())
        self.assertIn('name="texte" maxlength="1000"', AVIS_JS)
        self.assertIn("GRANT INSERT (objet, objet_id, motif, texte, email) ON signalements TO anon, authenticated;", M004)

    def test_insertion_sans_relecture(self):
        """Un visiteur peut insérer, pas relire (RLS) : return=minimal, sans jeton périmé ; un membre passe par rafraichir()."""
        envoi = fonction("envoyerSignalement")
        self.assertIn("sb.api('/rest/v1/signalements', { method: 'POST', corps: r.corps, prefer: 'return=minimal', anonyme: !membre })", envoi)
        self.assertIn("sb.rafraichir()", envoi)
        self.assertIn("montrer('signale')", envoi)
        self.assertNotIn("/contact/'", fonction("rendreAvis"))


@unittest.skipUnless(shutil.which("node"), "node absent")
class Formulaire(unittest.TestCase):
    def executer(self, appels):
        code = "\n".join([NOYAU, "var sb = { erreur: function (e) { return 'generique:' + e.message; } };",
                          ligne("var EMAIL = "), fonction("corpsSignalement"), fonction("erreurSignalement"),
                          f"console.log(JSON.stringify([{', '.join(appels)}]));"])
        return node(code)

    def test_corps_envoye(self):
        visiteur, membre, lieu, sans_valeur = self.executer([
            "corpsSignalement({objet: 'avis', id: 42, motif: 'injurieux', rubriques: [], texte: '  ', email: ' a@b.fr '}, false)",
            "corpsSignalement({objet: 'photo', id: 7, motif: 'droit_auteur', rubriques: [], texte: 'C’est ma photo, prise en 2024.', email: 'x'}, true)",
            "corpsSignalement({objet: 'lieu', id: 'gd/carriacou/tyrrel-bay', motif: 'illegal', rubriques: [['profondeur', ' 3 à 4 m '], ['fond', '']], texte: 'Vu le 2 décembre.', email: 'a@b.fr'}, false)",
            "corpsSignalement({objet: 'lieu', id: 'k', rubriques: [['autre', '']], texte: '', email: ''}, true)"])
        self.assertEqual(visiteur, {"corps": {"objet": "avis", "objet_id": "42", "motif": "injurieux", "texte": None, "email": "a@b.fr"}})
        self.assertEqual(membre["corps"]["email"], None)
        self.assertEqual(membre["corps"]["objet_id"], "7")
        self.assertEqual(lieu["corps"], {"objet": "lieu", "objet_id": "gd/carriacou/tyrrel-bay", "motif": "faux",
                                         "texte": "profondeur : 3 à 4 m\nfond\n\nVu le 2 décembre.", "email": "a@b.fr"})
        self.assertEqual(sans_valeur["corps"]["texte"], "autre")

    def test_formulaire_incomplet(self):
        r = self.executer([
            "corpsSignalement({objet: 'avis', id: 1, rubriques: [], texte: '', email: 'a@b.fr'}, false)",
            "corpsSignalement({objet: 'lieu', id: 'k', rubriques: [], texte: 'tout', email: 'a@b.fr'}, false)",
            "corpsSignalement({objet: 'avis', id: 1, motif: 'illegal', rubriques: [], texte: 'non', email: 'a@b.fr'}, false)",
            "corpsSignalement({objet: 'avis', id: 1, motif: 'autre', rubriques: [], texte: '', email: 'a@b'}, false)",
            "corpsSignalement({objet: 'avis', id: 1, motif: 'autre', rubriques: [], texte: '', email: 'a@b.fr'.padStart(121, 'x')}, false)",
            "corpsSignalement({objet: 'lieu', id: 'k', rubriques: [['texte', 'x'.repeat(80)]], texte: 'y'.repeat(990), email: 'a@b.fr'}, false)"])
        self.assertEqual([x["erreur"] for x in r], [
            "Choisissez le motif du signalement.", "Cochez au moins une information qui ne va pas.",
            "Expliquez en quelques mots ce qui rend ce contenu illicite.",
            "Indiquez une adresse e-mail valide : elle sert à vous répondre.", "Indiquez une adresse e-mail valide : elle sert à vous répondre.",
            "Mille caractères au plus."])

    def test_erreurs_de_la_base(self):
        r = self.executer([
            "erreurSignalement(new Error('quota_signalements'))",
            "erreurSignalement(new Error('new row for relation \"signalements\" violates check constraint \"signalements_check\"'))",
            "erreurSignalement(new Error('new row for relation \"signalements\" violates check constraint \"signalements_email_longueur\"'))",
            "erreurSignalement(new Error('new row for relation \"signalements\" violates check constraint \"signalements_texte_check\"'))",
            "erreurSignalement(new Error('insert or update on table \"signalements\" violates foreign key constraint \"signalements_membre_id_fkey\"'))",
            "erreurSignalement(new Error('autre chose'))"])
        self.assertTrue(r[0].startswith("Trop de signalements envoyés depuis une heure"))
        self.assertEqual(r[1], "Cette adresse e-mail n’est pas acceptée : vérifiez-la.")
        self.assertEqual(r[2], r[1])
        self.assertEqual(r[3], "Mille caractères au plus.")
        self.assertEqual(r[4], "Finalisez d’abord votre inscription dans votre espace membre.")
        self.assertEqual(r[5], "generique:autre chose")
        self.assertIn("RAISE EXCEPTION 'quota_signalements'", M024)


class Fiche(unittest.TestCase):
    def test_une_seule_voie(self):
        h = page_lieu.bloc_corrections()
        self.assertIn('<a href="/fr/contact/" data-signaler="lieu">Signaler une information erronée</a>', h)
        self.assertNotIn("Proposer une modification", h)
        self.assertNotIn("/compte/connexion/", h)
        self.assertNotIn(".l-corriger", AVIS_JS)

    def test_rubriques_de_la_fiche(self):
        rubriques = re.findall(r"\['(\w+)', T\(", AVIS_JS[AVIS_JS.index("var RUBRIQUES"):AVIS_JS.index("var EMAIL")])
        self.assertEqual(rubriques, ["position", "profondeur", "fond", "abri", "equipements", "services", "tarifs", "contacts", "texte", "photo", "autre"])
        self.assertIn("pastilles('rubrique', RUBRIQUES, true)", AVIS_JS)
        self.assertIn('name="valeur_\' + r[0] + \'" type="text" maxlength="80"', AVIS_JS)

    def test_libelles_par_t(self):
        textes = i18n.textes_js(AVIS_JS)
        for t in ("Signaler une information erronée", "Signaler cet avis", "Signaler cette photo", "Envoyer le signalement",
                  "Merci, votre signalement est bien reçu ({date}).", "Un modérateur l’examine et vous répondra à {email}.",
                  "Contenu illégal", "Contacts et horaires", "{rubrique} : la bonne valeur"):
            self.assertIn(t, textes, t)


class Admin(unittest.TestCase):
    def test_la_file_montre_les_signalements(self):
        moderation_js = (RACINE / "admin/moderation.js").read_text(encoding="utf-8")
        self.assertIn("motif : ${x.motif}${x.email ? ` · ${x.email}` : ''}", moderation_js)
        self.assertIn("/rest/v1/signalements?select=*,${EMBED}&statut=eq.a_traiter", (RACINE / "admin/cloudflare/supabase.js").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
