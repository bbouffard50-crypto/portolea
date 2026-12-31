"""python3 -m unittest discover -s site/tests

Découpage par escale des lignes de guide partagées (D138) : une phrase étiquetée du nom d'une escale ne va qu'à elle,
les phrases sans étiquette restent le tronc commun, et aucune page ne reçoit une phrase étiquetée du nom d'une autre.
"""
import re
import sys
import unittest
from collections import defaultdict
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent))
import fiche_auto  # noqa: E402

LIGNE = {"nom": "Grand Anse / Morne Rouge / True Blue", "colonnes": [
    ("Amarrage, fond et prix", "Grand Anse : la baie est d’abord le champ d’amarrage Gren-Moor, l’ancre n’est admise que dans le "
                               "secteur nord ; eau plate non garantie. Morne Rouge : petite anse voisine où l’on ne reste que la journée. "
                               "True Blue : quai ou mouillage selon gestionnaire. Grand Anse et Morne Rouge : débarquement en annexe. "
                               "Pas de prix de nuit confirmé."),
    ("Services", "Courses et restauration ; eau et fuel au quai désigné.")]}
LIEUX = ["Grand Anse Bay", "Morne Rouge Bay", "True Blue Bay"]


class Decoupage(unittest.TestCase):
    def test_texte_apres_le_nom_en_gras(self):
        """Volume 4 : « **Grand Anse / …** Grand Anse : fonds… » complète la première colonne, sans phrase répétée ;
        une simple précision du nom (« **Carriacou Marine**, sud-ouest de la baie ») reste hors du texte."""
        import tempfile
        with tempfile.TemporaryDirectory() as dossier:
            chemin = Path(dossier) / "guide.md"
            chemin.write_text("## Grenade\n\n| Escale | Amarrage, fond | À terre |\n|---|---|---|\n"
                              "| **Grand Anse / Morne Rouge** Grand Anse : fonds de **4 à 10 m**. Grand Anse : fonds de **4 à 10 m**. "
                              "| Morne Rouge : petite anse. | Courses. |\n"
                              "| **Carriacou Marine**, sud-ouest de la baie | Quai. | Eau. |\n", encoding="utf-8")
            lignes = fiche_auto.lire_guide(chemin)[0]["lignes"]
        self.assertEqual(lignes[0]["nom"], "Grand Anse / Morne Rouge")
        self.assertEqual(lignes[0]["colonnes"][0], ("Amarrage, fond", "Morne Rouge : petite anse. Grand Anse : fonds de **4 à 10 m**."))
        self.assertEqual(lignes[0]["colonnes"][1], ("À terre", "Courses."))
        self.assertEqual(lignes[1]["colonnes"][0], ("Amarrage, fond", "Quai."))

    def test_alias(self):
        self.assertIn("grand anse", fiche_auto.alias("Grand Anse Bay"))
        self.assertIn("st david's", fiche_auto.alias("Saint David’s Harbour"))
        self.assertIn("marcel", fiche_auto.alias("Port de l’Anse Marcel"))
        self.assertEqual(fiche_auto.alias("Marina Cay"), {"marina cay"})  # deux mots génériques : le nom entier seulement

    def test_etiquette(self):
        self.assertEqual(fiche_auto.lieu_etiquette("Grand Anse", LIEUX), {"Grand Anse Bay"})
        self.assertEqual(fiche_auto.lieu_etiquette("St David", ["Saint David’s Harbour", "Grenada Marine", "La Sagesse Bay"]), {"Saint David’s Harbour"})
        self.assertEqual(fiche_auto.lieu_etiquette("Anse de Colombier", ["Anse du Colombier", "Pointe à Colombier"]), {"Anse du Colombier"})
        self.assertEqual(fiche_auto.lieu_etiquette("Santiago", ["Marina Santiago de Cuba", "Bahía de Santiago de Cuba", "Bahía de Guantánamo"]),
                         {"Marina Santiago de Cuba", "Bahía de Santiago de Cuba"})
        self.assertEqual(fiche_auto.lieu_etiquette("Camanoe", ["Great Camanoe", "Cooper Island"]), {"Great Camanoe"})
        self.assertEqual(fiche_auto.lieu_etiquette("Port d’entrée", LIEUX), set())  # une rubrique, pas une escale

    def test_chaque_escale_ses_phrases(self):
        grand_anse, propre = fiche_auto.pour_lieu(LIGNE, "Grand Anse Bay", LIEUX)
        self.assertTrue(propre)
        self.assertEqual(grand_anse[0][1], "La baie est d’abord le champ d’amarrage Gren-Moor, l’ancre n’est admise que dans le secteur nord ; "
                                           "eau plate non garantie. Débarquement en annexe. Pas de prix de nuit confirmé.")
        morne_rouge, _ = fiche_auto.pour_lieu(LIGNE, "Morne Rouge Bay", LIEUX)
        self.assertEqual(morne_rouge[0][1], "Petite anse voisine où l’on ne reste que la journée. Débarquement en annexe. Pas de prix de nuit confirmé.")
        true_blue, _ = fiche_auto.pour_lieu(LIGNE, "True Blue Bay", LIEUX)
        self.assertEqual(true_blue[0][1], "Quai ou mouillage selon gestionnaire. Pas de prix de nuit confirmé.")
        for colonnes in (grand_anse, morne_rouge, true_blue):
            self.assertEqual(colonnes[1][1], LIGNE["colonnes"][1][1])  # le tronc commun est sur chaque page

    def test_sans_etiquette_texte_de_secteur(self):
        ligne = {"nom": "Massacre / Mahaut", "colonnes": [("Amarrage", "Rades de pêche, fonds variables. Pas de prix établi.")]}
        colonnes, propre = fiche_auto.pour_lieu(ligne, "Massacre", ["Massacre", "Mahaut"])
        self.assertFalse(propre)
        self.assertEqual(colonnes, ligne["colonnes"])


class Pages(unittest.TestCase):
    """Sur les vrais guides : aucune page ne porte une phrase étiquetée du nom d'une autre escale de sa ligne."""

    def test_aucune_phrase_d_une_autre_escale(self):
        passages = fiche_auto.passages()
        partages = {k: p for k, p in passages.items() if p.get("partage")}
        self.assertGreater(len(partages), 600)
        fautes = []
        for cle, p in partages.items():
            lieu = cle.rsplit("/", 1)[1]
            autres = [c.rsplit("/", 1)[1] for c in p["partage"]["cles"] if c != cle]
            for _, texte in p["colonnes"]:
                for seg in fiche_auto.SEGMENT.split(texte):
                    m = fiche_auto.ETIQUETTE.match(seg.replace("**", ""))
                    if not m:
                        continue
                    for part in fiche_auto.SEPARATEURS.split(re.sub(r"\s*\([^)]*\)", "", m.group(1))):
                        if fiche_auto.lieu_etiquette(part, autres) and not fiche_auto.lieu_etiquette(part, [lieu]):
                            fautes.append((cle, seg[:80]))
        self.assertEqual(fautes, [])

    def test_grenade(self):
        passages = fiche_auto.passages()
        textes = {k.rsplit("/", 1)[1]: passages[k]["colonnes"][0][1] for k in passages if k.startswith("caraibes-gps/4.21/")}
        self.assertEqual(set(textes), {"Grand Anse Bay", "Morne Rouge Bay", "True Blue Bay"})
        self.assertIn("Gren-Moor", textes["Grand Anse Bay"])
        self.assertNotIn("Gren-Moor", textes["Morne Rouge Bay"])
        self.assertNotIn("Morne Rouge", textes["Grand Anse Bay"])
        self.assertNotIn("True Blue", textes["Grand Anse Bay"])
        self.assertTrue(all(passages[k]["partage"]["propre"] for k in passages if k.startswith("caraibes-gps/4.21/")))
        partages = defaultdict(set)
        for k, p in passages.items():
            if p.get("partage"):
                partages[tuple(p["partage"]["cles"])].add(p["partage"]["propre"])
        self.assertGreater(sum(1 for v in partages.values() if True in v), 60)  # lignes étiquetées


if __name__ == "__main__":
    unittest.main()
