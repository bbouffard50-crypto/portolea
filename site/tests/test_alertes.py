"""Alerte de modération (D042, lot 3) : functions/api/moderation-alerte.js joué par node avec KV, Resend et ntfy simulés,
et db/migrations/005_alertes.sql contrôlée hors base."""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

ICI = Path(__file__).resolve().parent
RACINE = ICI.parent.parent
FONCTION = RACINE / "functions/api/moderation-alerte.js"
MIGRATION = (RACINE / "db/migrations/005_alertes.sql").read_text(encoding="utf-8")


class Fonction(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "node absent")
    def test_alerte_groupee_par_heure(self):
        harnais = (
            "const {onRequestPost} = await import(process.argv[1]); const kv = new Map(); const envois = [];"
            "globalThis.fetch = async (url, o) => { envois.push([url, JSON.parse(o.body)]); return {ok: true}; };"
            "const env = {ALERTE_SECRET: 's', RESEND_CLE: 'r', ALERTE_EMAIL: 'a@b.c', ALERTES: {get: async k => kv.get(k) ?? null,"
            "  put: async (k, v) => kv.set(k, v), delete: async k => kv.delete(k)}};"
            "const envoi = (b, secret) => onRequestPost({env, request: new Request('https://n/api', {method: 'POST', body: b,"
            "  headers: secret === undefined ? {'X-Nootic-Secret': 's'} : {}})});"
            "const codes = [];"
            "const avis = t => JSON.stringify({type: 'INSERT', table: t, record: {id: 7, ext_key: 'mq/anse-noire', texte: 'secret'}});"
            "codes.push((await envoi(avis('avis'), null)).status);"  # sans secret
            "codes.push((await envoi('pas du json')).status);"
            "codes.push((await envoi(JSON.stringify({type: 'UPDATE', table: 'avis', record: {}}))).status);"
            "codes.push((await envoi(avis('avis'))).status);"       # 1er : envoyé
            "codes.push((await envoi(avis('photos'))).status);"     # 2e dans l'heure : groupé
            "codes.push((await envoi(avis('suggestions'))).status);"
            "codes.push((await envoi(JSON.stringify({type: 'INSERT', table: 'signalements', record: {id: 2, objet_id: '7', motif: 'injurieux'}}))).status);"  # urgent
            "kv.delete('dernier-envoi');"                            # une heure plus tard
            "codes.push((await envoi(avis('avis'))).status);"       # envoyé avec le compte des groupés
            "codes.push((await envoi(JSON.stringify({type: 'recapitulatif', avis: 3, photos: 0, suggestions: 1, signalements: 0, plus_ancien: '2026-11-24T08:00:00+00:00'}))).status);"
            "console.log(JSON.stringify([codes, envois.map(e => [e[1].subject, e[1].text]), [...kv.keys()]]));")
        sortie = subprocess.run(["node", "--input-type=module", "-e", harnais, FONCTION.as_uri()], capture_output=True, text=True, check=True).stdout
        codes, envois, cles = json.loads(sortie)
        self.assertEqual(codes, [403, 400, 400, 200, 202, 202, 200, 200, 200])
        sujets = [s for s, _ in envois]
        self.assertEqual(sujets, ["Nootic : avis à valider", "Nootic : signalement à traiter", "Nootic : avis à valider (+2 depuis une heure)",
                                  "Nootic : 4 à valider ce matin"])
        self.assertIn("avis 7 — mq/anse-noire", envois[0][1])
        self.assertNotIn("secret", json.dumps(envois))  # jamais le texte de l'avis
        self.assertIn("3 avis", envois[3][1])
        self.assertIn("1 suggestion\n", envois[3][1] + "\n")
        self.assertIn("depuis le 2026-11-24", envois[3][1])
        self.assertEqual(cles, ["dernier-envoi"])  # le compteur est remis à zéro après l'envoi


class Migration(unittest.TestCase):
    def test_structure(self):
        self.assertEqual(MIGRATION.count("\nBEGIN;"), 1)
        self.assertTrue(MIGRATION.rstrip().endswith("COMMIT;"))
        self.assertEqual(MIGRATION.count("$$") % 2, 0)
        self.assertEqual(MIGRATION.count("("), MIGRATION.count(")"))
        self.assertIn("REVOKE ALL ON reglages FROM anon, authenticated;", MIGRATION)
        for table in ("avis", "photos", "suggestions", "signalements"):
            self.assertRegex(MIGRATION, rf"CREATE TRIGGER {table}_alerte AFTER INSERT")
        self.assertIn("'X-Nootic-Secret', reglage('alerte_secret')", MIGRATION)
        self.assertIn("cron.schedule('nootic-recapitulatif-moderation', '0 12 * * *'", MIGRATION)
        self.assertNotIn("'texte'", MIGRATION)  # l'alerte ne transporte pas le texte de l'avis
        self.assertFalse(re.search(r"to_jsonb\(NEW\)\)", MIGRATION), "jamais la ligne entière")


if __name__ == "__main__":
    unittest.main()
