"""python3 -m unittest tests.test_bourse_profils  (depuis site/)

Bourse aux équipiers, lot 3 (D120) : migration 030 (profil d'équipier, papiers lus sur l'appareil, messagerie entre profils
vérifiés, avis croisés en double aveugle), onglets « Profil d'équipier » et « Messages », profil public. Sans assemblage du
site. Le comportement de la base est vérifié par db/essais/030_pglite.mjs.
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
import page_bourse_compte  # noqa: E402
import page_compte  # noqa: E402
import page_equipiers  # noqa: E402

RACINE, ASSETS = ICI.parent.parent, ICI.parent / "assets"
M029 = (RACINE / "db/migrations/029_annonces.sql").read_text(encoding="utf-8")
M030 = (RACINE / "db/migrations/030_equipiers_profils_messages.sql").read_text(encoding="utf-8")
BOURSE = (ASSETS / "bourse-compte.js").read_text(encoding="utf-8")
EQUIPIERS = (ASSETS / "equipiers.js").read_text(encoding="utf-8")
PAPIERS_JS = (ASSETS / "papiers.js").read_text(encoding="utf-8")


def liste_sql(debut):
    i = M030.index(debut)
    return re.findall(r"'([a-z_]+)'", M030[i:M030.index(")", M030.index("(", i + len(debut) - 1))])


class Migration(unittest.TestCase):
    def test_forme(self):
        self.assertTrue(M030.startswith("-- 030") and "BEGIN;" in M030 and M030.rstrip().endswith("COMMIT;"))
        self.assertTrue((RACINE / "db/essais/030_pglite.mjs").exists())

    def test_papiers_jamais_en_base(self):
        """D099 : seulement le type, la date de lecture et le mois de fin ; ni numéro, ni nom, ni photo."""
        cles = liste_sql("e.key NOT IN (")
        self.assertEqual(cles, [k for k, _ in page_bourse_compte.PAPIERS])
        self.assertIn("k NOT IN ('lu_le', 'fin')", M030)
        colonnes = re.findall(r"^\s+(\w+)\s+(?:uuid|text|jsonb|integer|boolean|bigint|smallint|timestamptz|bigserial)", M030, re.M)
        for mot in ("numero", "passeport", "nom_", "naissance", "photo", "document"):
            self.assertFalse([c for c in colonnes if mot in c], mot)
        self.assertIn("to_char(current_date, 'YYYY-MM-DD')", M030)  # la date de lecture vient de la base

    def test_listes_communes(self):
        competences = re.search(r"competences <@ ARRAY\[([^\]]*)\]", M030).group(1)
        self.assertEqual(re.findall(r"'(\w+)'", competences), [k for k, _ in page_bourse_compte.COMPETENCES])
        criteres = re.search(r"e\.key NOT IN \(('fiabilite'[^)]*)\)", M030).group(1)
        self.assertEqual(re.findall(r"'(\w+)'", criteres), [k for k, _ in page_bourse_compte.CRITERES])
        for k, _ in page_bourse_compte.CRITERES:
            self.assertIn(f"'{k}'", BOURSE)

    def test_public_par_les_vues(self):
        """anon ne lit que des vues et deux fonctions ; jamais equipiers, messages, conversations ni avis_equipage."""
        for g in re.findall(r"GRANT [^;]*TO anon[^;]*;", M030):
            self.assertRegex(g, r"equipiers_publics|avis_equipage_publics|membre_verifie|auteur_bourse", g)
        self.assertIn("WHERE e.visible", M030)
        self.assertNotIn("p.email", M030)

    def test_double_aveugle_et_moderation(self):
        self.assertIn("v.cree_le < now() - interval '14 days'", M030)
        self.assertIn("w.auteur_id = v.cible_id AND w.cible_id = v.auteur_id", M030)
        self.assertIn("est_moderateur() AND conversation_signalee(conversation_id)", M030)  # pas toutes les conversations

    def test_courriel_sans_le_message(self):
        corps = M030[M030.index("FUNCTION message_apres"):M030.index("CREATE TRIGGER message_apres")]
        self.assertNotIn("NEW.texte", corps)
        self.assertIn("courriels_messages", corps)

    def test_export_garde_029(self):
        cles = lambda t: re.findall(r"'(\w+)', \(SELECT", t)  # noqa: E731
        self.assertEqual(cles(M030[M030.index("FUNCTION mes_donnees"):]),
                         cles(M029[M029.index("FUNCTION mes_donnees"):]) + ["equipier", "messages", "avis_equipage"])

    def test_refus_traduits(self):
        levees = set(re.findall(r"RAISE EXCEPTION '([a-z_]+)'", M030)) - {"anonyme", "conversation_inconnue", "annonce_inconnue", "membre_inconnu", "soi_meme"}
        for cle in levees:
            self.assertTrue(cle in BOURSE or cle in EQUIPIERS, cle)


class Pages(unittest.TestCase):
    def test_onglets_de_l_espace(self):
        espace = page_compte.espace()
        for i in ("equipier", "messages"):
            self.assertIn(f'data-panneau="{i}"', espace)
            self.assertIn(f'data-onglet="{i}"', espace)
        self.assertIn('name="messages_courriel"', espace)
        page = [p for p in page_compte.construire() if p["nom"] == "compte"][0]
        self.assertLess(page["scripts"].index("papiers.js"), page["scripts"].index("bourse-compte.js"))

    def test_mention_lu_sur_l_appareil(self):
        """§ 7 Q3 : jamais « vérifié par Portolea » pour un papier ; la photo ne quitte pas l'appareil."""
        html = page_bourse_compte.panneau_equipier() + page_equipiers.membre({"url": "u", "cle": "c"})
        self.assertIn("lu sur l’appareil", html)
        self.assertNotRegex(html + BOURSE + EQUIPIERS, r"[Vv]érifiés? par Portolea")
        self.assertIn("window.portolea.lecture = { mrz: lirePhotoMrz, texte: lirePhotoTexte", PAPIERS_JS)
        self.assertNotIn("fetch(", BOURSE.replace("sb.api", ""))  # rien n'est envoyé hors de l'API Supabase


@unittest.skipUnless(shutil.which("node"), "node absent")
class Regles(unittest.TestCase):
    def lancer(self, code):
        sortie = subprocess.run(["node", "-e", f"const R = require({json.dumps(str(ASSETS / 'bourse-compte.js'))}); console.log(JSON.stringify({code}));"],
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(sortie.returncode, 0, sortie.stderr)
        return json.loads(sortie.stdout)

    def test_diplome(self):
        r = self.lancer("""[
          R.diplome('permis_cotier', 'PERMIS DE CONDUIRE LES BATEAUX DE PLAISANCE\\nOption côtière\\nDUPONT Jean', 'Dupont'),
          R.diplome('permis_cotier', 'PERMIS PLAISANCE option côtière MARTIN', 'Dupont'),
          R.diplome('stcw', 'Basic safety training DUPONT', 'Dupont'),
          R.diplome('crr', 'Certificat restreint de radiotéléphoniste LE GALL-DUPONT', 'Le Gall Dupont'),
          R.diplome('crr', 'Certificat restreint ... DUPONTEL', 'Dupont'),
          R.diplome('passeport', 'PASSEPORT DUPONT', 'Dupont'),
          R.diplome('plongee', 'PADI Open Water Diver DUPONT', '')]""")
        self.assertEqual(r, [{"ok": True}, {"ok": False, "manque": "nom"}, {"ok": False, "manque": "type"}, {"ok": True},
                             {"ok": False, "manque": "nom"}, {"ok": False, "manque": "type"}, {"ok": False, "manque": "nom"}])

    def test_identite(self):
        r = self.lancer("""[
          R.identite({personne: {expiration: '2030-05-01', nom: 'DUPONT'}, doutes: []}, '2026-12-16'),
          R.identite({personne: {expiration: '2026-12-15'}, doutes: []}, '2026-12-16'),
          R.identite({personne: {expiration: '2030-05-01'}, doutes: ['numéro']}, '2026-12-16'),
          R.identite({erreur: 'x'}, '2026-12-16'), R.identite(null, '2026-12-16')]""")
        self.assertEqual(r, [{"ok": True, "fin": "2030-05", "nom": "DUPONT"}, {"ok": False, "raison": "expiree"},
                             {"ok": False, "raison": "doutes"}, {"ok": False, "raison": "illisible"}, {"ok": False, "raison": "illisible"}])


if __name__ == "__main__":
    unittest.main()
