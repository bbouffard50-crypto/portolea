"""D084 : descriptions tirées des faits, descriptions de zone, pages vides hors moteurs."""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import build  # noqa: E402
import page_lieu  # noqa: E402
import page_zone  # noqa: E402

FICHE = {"nom": "Lower Bay", "etiquette": "Mouillage"}
ZONE = {"nom": "Bequia", "niveau": "ile", "pays": "VC"}
PICTOS = [("fond", "", "Type de fond", "Sable · 3–6 m", "info"), ("amarrage", "", "Type de mouillage", "Ancre · Bouée", "info"),
          ("prix", "", "Prix", "Non renseigné", "inconnu")]


class Descriptions(unittest.TestCase):
    def test_faits_du_mouillage(self):
        with mock.patch.object(page_lieu.attributs_mouillage, "pictos", lambda a: PICTOS):
            t = page_lieu.description_faits(FICHE, ZONE, {}, None, ["NE", "E"], [])
        self.assertEqual(t, "Lower Bay (Bequia), mouillage. Fond de sable, 3–6 m ; amarrage : ancre, bouée ; abrité des secteurs NE, E.")

    def test_region_prend_le_nom_du_pays(self):
        import fiche_auto
        self.assertEqual(fiche_auto.ou_chercher({"nom": "Côte sud", "niveau": "region", "pays": "MQ"}), "Martinique")
        self.assertEqual(fiche_auto.ou_chercher({"nom": "Floride", "niveau": "region", "pays": "US"}), "Floride")
        self.assertEqual(fiche_auto.ou_chercher({"nom": "Carriacou", "niveau": "ile", "pays": "GD"}), "Carriacou")

    def test_lieu_jamais_repete(self):
        """Audit du 07/12 : ni « Sandy Island (Sandy Island) » en titre, ni « un port de Anguilla, Anguilla » en description."""
        import fiche_auto
        self.assertEqual(fiche_auto.de("Anguilla"), "d’Anguilla")
        self.assertEqual(fiche_auto.de("Carriacou, Grenade"), "de Carriacou, Grenade")
        self.assertEqual(fiche_auto.de("Îles Vierges britanniques"), "des Îles Vierges britanniques")
        kvarner = {"ext_key": "HR/region:Comitat de Primorje-Gorski Kotar", "nom": "Kvarner"}  # D128 : l'article de la zone
        self.assertEqual(fiche_auto.de_zone(kvarner, "Kvarner, Croatie"), "du Kvarner, Croatie")
        d = build.donnees.charger()
        for lieu in d["lieux"]:
            zone = d["par_cle"].get(lieu.get("zone_key"))
            if not zone or lieu["type"] not in ("mouillage", "port") or lieu.get("lat") is None:
                continue
            fiche = fiche_auto.construire(d, lieu, [], [], [])
            nom = fiche["nom"]
            self.assertNotIn(f"{nom} ({nom})", fiche["titre_page"])
            self.assertNotRegex(fiche["description"], r"de ([^,:]+), \1(?![\w-])")
            self.assertNotRegex(fiche["description"], r"(?:mouillage|port|marina|bouées) de [AEIOUÉÎ]")

    def test_moins_de_deux_faits_garde_le_modele(self):
        with mock.patch.object(page_lieu.attributs_mouillage, "pictos", lambda a: PICTOS[:1]):
            self.assertIsNone(page_lieu.description_faits(FICHE, ZONE, {}, None, [], []))

    def test_zone_sans_preposition(self):
        lieux = [{"type": "mouillage"}] * 3 + [{"type": "port_marina"}]
        self.assertEqual(page_zone.description_zone("Bahamas", lieux),
                         "Bahamas : 3 mouillages et 1 port, avec abri, services et formalités, fiche par fiche.")
        self.assertEqual(page_zone.description_zone("Redonda", []), "Redonda : aucun mouillage ni port répertorié pour l’instant.")
        champs = [{"type": "mouillage", "sous_type": "Champ de bouées"}] * 2  # 30/12 : comptés à part des mouillages
        self.assertEqual(page_zone.description_zone("Bahamas", lieux + champs),
                         "Bahamas : 3 mouillages, 2 champs de bouées et 1 port, avec abri, services et formalités, fiche par fiche.")
        self.assertEqual(page_zone.description_zone("Anegada", champs[:1]),
                         "Anegada : 1 champ de bouées, avec abri, services et formalités, fiche par fiche.")

    def test_titre_traduit_trop_long(self):
        import i18n
        long_ = "<title>Wyspy Dziewicze Stanów Zjednoczonych: kotwicowiska i porty | Portolea</title>"
        self.assertEqual(i18n.titre_court(long_), "<title>Wyspy Dziewicze Stanów Zjednoczonych: kotwicowiska i porty</title>")
        self.assertEqual(i18n.titre_court("<title>Bequia | Portolea</title>"), "<title>Bequia | Portolea</title>")
        d = i18n.titre_court('<meta name="description" content="' + "słowo " * 40 + '">')
        self.assertLessEqual(len(d) - len('<meta name="description" content="">'), 160)
        self.assertTrue(d.endswith('…">'))

    def test_page_vide_hors_plan_du_site(self):
        plan = build.plan_du_site([{"url": "https://x/fr/a/"}, {"url": "https://x/fr/b/", "noindex": True}])
        self.assertIn("https://x/fr/a/", plan)
        self.assertNotIn("https://x/fr/b/", plan)


if __name__ == "__main__":
    unittest.main()
