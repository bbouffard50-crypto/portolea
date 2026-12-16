"""Non-régression de l'envoi d'un avis (incident du 16/12/2026) : un avis de port détaillé était refusé avec « Une valeur n'est
pas reconnue », sans dire laquelle (44 valeurs des ports absentes de la base), et aucun lien vidéo n'était possible.

Ce qui est vérifié ici, hors ligne : tout ce que le formulaire propose est dans le seed de la base, le message d'erreur nomme le
champ refusé, le lien vidéo suit la même règle dans le navigateur et dans la base (migration 026). Le contrôle de la base en ligne
est fait par site/verifier_supabase.py et par le robot de recette (recette/robot.py, base_avis) avant chaque mise en production.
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
import panneau_avis  # noqa: E402
import verifier_supabase  # noqa: E402

AVIS_JS = (ICI.parent / "assets/avis.js").read_text(encoding="utf-8")
M026 = (RACINE / "db/migrations/026_avis_video.sql").read_text(encoding="utf-8")
SEED = verifier_supabase.valeurs_du_seed()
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


def node(code):
    return json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True).stdout)


def valeurs_du_formulaire(d):
    """{(bloc, champ, valeur)} que le formulaire d'avis (mouillage et port) peut envoyer, depuis /assets/avis.json."""
    o = set()
    for c in d["criteres"] + d["criteres_port"]:
        o |= {("criteres", c["cle"], v[0]) for v in c["valeurs"]}
    for champ, _, valeurs in d["conditions"]:
        o |= {("conditions", champ, v[0]) for v in valeurs}
    for faits in (d["faits"], d["faits_port"]):
        for champ, valeurs in faits.items():
            o |= {("faits", champ, v[0]) for v in valeurs}
    o |= {("faits", "prix_unite", u[0]) for u in d["unites"]}
    for groupe in d["autour"] + d["autour_port"]:
        o |= {("services", "autour", v[0]) for v in groupe[1]}
    return o


class FormulaireEtBase(unittest.TestCase):
    def test_tout_ce_que_le_formulaire_propose_est_dans_le_seed(self):
        """Une pastille absente de valeurs_permises fait refuser tout l'avis par la base (cause de l'incident du 16/12)."""
        manquantes = valeurs_du_formulaire(panneau_avis.donnees()) - SEED
        self.assertFalse(manquantes, f"absentes de db/seeds/valeurs_permises.sql : {sorted(manquantes)[:10]} (python3 db/generer_valeurs.py)")
        self.assertTrue({("criteres", "accueil", "bon"), ("faits", "poste", "catway"), ("services", "autour", "wifi")} <= SEED)

    def test_le_verificateur_signale_une_base_incomplete(self):
        config = {"url": "https://x.supabase.co", "fournisseurs": []}
        complete = [{"bloc": b, "champ": c, "valeur": v} for b, c, v in SEED]
        lignes, ok = verifier_supabase.analyser(config, {}, 200, 200, complete, 200)
        self.assertTrue(ok, lignes)
        sans_ports = [l for l in complete if l["champ"] != "accueil"]
        lignes, ok = verifier_supabase.analyser(config, {}, 200, 200, sans_ports, 200)
        self.assertFalse(ok)
        self.assertTrue(any("criteres.accueil=bon" in l and "valeurs_permises.sql" in l for l in lignes), lignes)
        lignes, ok = verifier_supabase.analyser(config, {}, 200, 200, complete, 400)
        self.assertFalse(ok)
        self.assertTrue(any("026_avis_video.sql" in l for l in lignes), lignes)


class MessageErreur(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "node absent")
    def test_le_message_nomme_le_champ_refuse(self):
        d = panneau_avis.donnees()
        accueil = next(c["libelle"] for c in d["criteres_port"] if c["cle"] == "accueil")
        wifi = next(v[1] for g in d["autour_port"] for v in g[1] if v[0] == "wifi")
        roulis = next(c["libelle"] for c in d["criteres"] if c["cle"] == "roulis")
        code = "\n".join([NOYAU, fonction("grille"), fonction("champRefuse"), f"var ref = {json.dumps(d, ensure_ascii=False)};",
            "console.log(JSON.stringify([",
            "  champRefuse('valeur_invalide: criteres.accueil', ref, 'port_marina'),",
            "  champRefuse('champ_inconnu: criteres.roulis', ref, 'mouillage'),",
            "  champRefuse('service_inconnu: wifi', ref, 'port'),",
            "  champRefuse('valeur_invalide: faits.poste', ref, 'port'),",
            "  champRefuse('champ_inconnu: faits.inconnu', ref, 'port'),",
            "  champRefuse('valeur_invalide: criteres.accueil', null, 'port'),",
            "  champRefuse('quota_atteint: 10 avis par jour', ref, 'port')]));"])
        sortie = node(code)
        self.assertEqual(sortie[:3], [accueil, roulis, wifi])
        self.assertEqual(sortie[3], d["faits_libelles_port"]["poste"])
        self.assertEqual(sortie[4:], ["inconnu", "accueil", ""])

    def test_le_message_generique_a_disparu(self):
        self.assertNotIn("Une valeur n’est pas reconnue : rechargez la page", AVIS_JS)
        corps = fonction("traduire")
        self.assertIn("champRefuse(m, refCharge, cfg.genre)", corps)
        self.assertIn("{champ}", corps)
        self.assertIn(".then(function (j) { refCharge = j; return j; })", AVIS_JS)


class LienVideo(unittest.TestCase):
    BONS = ["https://youtu.be/abc123", "https://www.youtube.com/watch?v=abc", "https://vimeo.com/123", "https://m.facebook.com/x/videos/1",
            "https://www.instagram.com/reel/x/", "https://vm.tiktok.com/ZM/", "https://fb.watch/x/", "HTTPS://YOUTU.BE/abc", ""]
    MAUVAIS = ["http://youtu.be/abc", "https://evil.com/youtube.com/x", "https://youtube.com.evil.com/x", "javascript:alert(1)",
               "https://youtu.be/a b", "https://youtu.be/" + "a" * 300, "youtu.be/abc", 'https://youtu.be/"><script>']

    def test_champ_dans_le_panneau(self):
        for genre in ("mouillage", "port_marina"):
            h = panneau_avis.html("Anse", "g/1/Anse", genre, config={"url": "https://x.supabase.co", "cle": "k", "fournisseurs": []})
            self.assertIn('id="v-video" name="video" type="url" maxlength="300"', h)

    def test_envoye_relu_et_affiche(self):
        self.assertIn("video: d.video || null", fonction("envoyer"))
        self.assertIn("if (!videoValide(d.video)) return erreur(", fonction("envoyer"))
        self.assertIn("d.video = form.elements.video.value.trim();", fonction("lire"))
        self.assertIn("form.elements.video.value = d.video || '';", fonction("ecrire"))
        self.assertIn("select=id,membre_id,note,texte,video,", AVIS_JS)
        rendu = fonction("rendreAvis")
        self.assertIn("a.video && videoValide(a.video)", rendu)
        self.assertIn('rel="nofollow ugc noopener"', rendu)
        self.assertIn("esc(a.video)", rendu)

    @unittest.skipUnless(shutil.which("node"), "node absent")
    def test_regle_du_navigateur(self):
        ligne = next(l for l in AVIS_JS.splitlines() if l.strip().startswith("var VIDEO = "))
        code = "\n".join([ligne, fonction("videoValide"),
                          f"console.log(JSON.stringify([{json.dumps(self.BONS)}.map(videoValide), {json.dumps(self.MAUVAIS)}.map(videoValide)]));"])
        bons, mauvais = node(code)
        self.assertTrue(all(bons), list(zip(self.BONS, bons)))
        self.assertFalse(any(mauvais), list(zip(self.MAUVAIS, mauvais)))

    def test_meme_regle_dans_la_base(self):
        """Les hébergeurs et la longueur sont les mêmes dans avis.js et la contrainte de la migration 026."""
        hotes = lambda t: re.search(r"\((youtube\\\\?\.com\|[^)]*)\)", t).group(1).replace("\\\\", "\\")
        ligne = next(l for l in AVIS_JS.splitlines() if l.strip().startswith("var VIDEO = "))
        self.assertEqual(hotes(ligne), hotes(M026))
        self.assertIn("char_length(video) <= 300", M026)
        self.assertIn("u.length <= 300", fonction("videoValide"))


class Migration026(unittest.TestCase):
    def test_structure(self):
        self.assertEqual(M026.count("\nBEGIN;"), 1)
        self.assertTrue(M026.rstrip().endswith("COMMIT;"))
        self.assertEqual(M026.count("$$") % 2, 0)
        self.assertIn("CONSTRAINT avis_video_check CHECK", M026)
        self.assertIn("GRANT SELECT (video) ON avis TO anon;", M026)
        self.assertIn("GRANT INSERT (video), UPDATE (video) ON avis TO authenticated;", M026)
        self.assertIn("RAISE EXCEPTION 'service_inconnu: %', s;", M026)
        self.assertIn("STABLE SET search_path = public AS", M026)  # CREATE OR REPLACE effacerait le réglage de 017
        self.assertIn("AND NEW.video IS NULL", M026)       # un avis avec vidéo est toujours relu
        self.assertIn("NEW.video := nullif(btrim(NEW.video), '');", M026)
        # avis_avant de 026 = celui de 004 + les deux lignes de la vidéo : rien d'autre ne change.
        m004 = (RACINE / "db/migrations/004_avis.sql").read_text(encoding="utf-8")
        avant = m004[m004.index("CREATE FUNCTION avis_avant()"):m004.index("CREATE TRIGGER avis_avant")]
        apres = M026[M026.index("CREATE OR REPLACE FUNCTION avis_avant()"):M026.index("COMMIT;")]
        retire = lambda t: [l for l in t.replace("CREATE OR REPLACE", "CREATE").strip().splitlines() if "video" not in l.lower()]
        self.assertEqual(retire(avant), retire(apres))
        self.assertTrue((RACINE / "db/essais/026_pglite.mjs").exists())


if __name__ == "__main__":
    unittest.main()
