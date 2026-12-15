"""Repères de carte (D112) : classement d'un lieu, règle de taille, légende, images des cartes MapLibre."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import reperes  # noqa: E402
import referentiel  # noqa: E402

M = {"ext_key": "t/m", "type": "mouillage", "sous_type": "natural=bay"}
P = {"ext_key": "t/p", "type": "port_marina", "sous_type": "harbour=yes"}


class Classement(unittest.TestCase):
    def test_mouillage_par_amarrage(self):
        self.assertEqual(reperes.classer(M), "ancre")
        self.assertEqual(reperes.classer(M, amarrage="ancre"), "ancre")
        self.assertEqual(reperes.classer(M, amarrage="bouee"), "bouee")
        self.assertEqual(reperes.classer(M, amarrage="ancre;bouee;quai"), "ancre_bouee")
        self.assertEqual(reperes.classer(M, amarrage="ancre?"), "ancre")  # un doute reste une ancre

    def test_champ_de_bouees_du_guide(self):
        self.assertEqual(reperes.classer(dict(M, sous_type="Champ de bouées")), "bouee")
        self.assertEqual(reperes.classer(dict(M, sous_type="Champ de bouées"), amarrage="ancre"), "ancre_bouee")

    def test_port_par_nature_puis_osm(self):
        self.assertEqual(reperes.classer(P), "port")
        self.assertEqual(reperes.classer(dict(P, sous_type="leisure=marina")), "marina")
        self.assertEqual(reperes.classer(dict(P, sous_type="harbour=fishing")), "peche")
        self.assertEqual(reperes.classer(dict(P, sous_type="Quai de yacht-club")), "quai")
        self.assertEqual(reperes.classer(dict(P, sous_type="leisure=marina"), nature="peche"), "peche")  # la fiche l'emporte
        self.assertEqual(reperes.classer(dict(P, sous_type="leisure=marina"), nature="commerce"), "port")

    def test_type_d_installation_pour_tous(self):
        """Le type d'installation (liste commune, 15/12) donne le repère d'un port comme d'un mouillage, avant l'amarrage."""
        self.assertEqual(reperes.classer(dict(P, sous_type="leisure=marina"), nature="bouee"), "bouee")  # champ de bouées
        self.assertEqual(reperes.classer(M, nature="quai", amarrage="ancre"), "quai")
        self.assertEqual(reperes.classer(M, nature="ancre_bouee"), "ancre_bouee")

    def test_hors_escales(self):
        self.assertIsNone(reperes.classer({"type": "poi", "sous_type": "place=town"}))

    def test_enregistre_puis_rendu_a_toutes_les_pages(self):
        lieu = dict(M, ext_key="t/enregistre")
        self.assertEqual(reperes.cle(lieu), "ancre")
        reperes.enregistrer(lieu, {"amarrage": "bouee"})
        self.assertEqual(reperes.cle(lieu), "bouee")
        port = dict(P, ext_key="t/port-enregistre")
        reperes.enregistrer(port, attributs_port={"nature": "marina"})
        self.assertEqual(reperes.cle(port), "marina")

    def test_vocabulaire_du_referentiel(self):
        """Chaque type d'installation a son repère, le même pour les ports et les mouillages ; huit valeurs (fondateur, 15/12)."""
        for faits in (referentiel.FAITS, referentiel.FAITS_PORT):
            natures = [v for c, _, _, valeurs in faits if c == "nature" for v, _ in valeurs]
            self.assertEqual(natures, ["marina", "ancre", "bouee", "ancre_bouee", "plaisance_public", "quai", "peche", "commerce"])
        self.assertEqual(set(natures), set(reperes.PAR_NATURE))
        self.assertTrue(set(reperes.PAR_NATURE.values()) <= set(reperes.CLES))


class NatureDuMouillage(unittest.TestCase):
    def test_d_apres_le_type_de_mouillage(self):
        import attributs_mouillage as am
        cas = {"ancre": "ancre", "bouee?": "bouee", "ancre;bouee?": "ancre_bouee", "aussiere": "ancre", "quai": "quai",
               "ancre;quai": "ancre", "": "", "-": ""}
        self.assertEqual({a: am.nature_auto(a) for a in cas}, cas)


class Dessin(unittest.TestCase):
    def test_sept_reperes(self):
        self.assertEqual(set(reperes.CLES), set(reperes.DESSINS))
        self.assertEqual(set(reperes.CLES), set(reperes.LIBELLE))

    def test_rose_des_vents_selon_la_taille(self):
        grand, petit = reperes.svg("ancre", 30), reperes.svg("ancre", 22)
        self.assertIn(f'<use href="{reperes.SPRITE}#ancre-r"/>', grand)
        self.assertIn(f'<use href="{reperes.SPRITE}#ancre-s"/>', petit)
        self.assertIn('width="22" height="22"', petit)
        self.assertIn("<polygon", reperes.dessin("ancre", True))
        sans = reperes.dessin("ancre", False)
        self.assertNotIn("<polygon", sans)
        self.assertIn('stroke-width="3.4"', sans)  # liseré épaissi sans les pointes

    def test_une_teinte_par_genre(self):
        self.assertEqual(set(reperes.STYLE), set(reperes.CLES))
        self.assertEqual(len({f for f, *_ in reperes.STYLE.values()}), len(reperes.CLES))  # sept fonds distincts
        self.assertIn('fill="#0F2942" stroke="#FFFFFF"', reperes.dessin("marina", True))  # port : disque plein, liseré blanc
        self.assertIn('fill="#FFFFFF" stroke="#0F2942"', reperes.dessin("ancre", True))

    def test_sprite(self):
        s = reperes.sprite()
        self.assertEqual(s.count("<symbol"), 2 * len(reperes.CLES))
        for c in reperes.CLES:
            self.assertIn(f'<symbol id="{c}-r"', s)
            self.assertIn(f'<symbol id="{c}-s"', s)
        self.assertNotIn("{E}", s)

    def test_place_dans_une_carte_dessinee(self):
        s = reperes.svg("port", 36, x=-18, y=-18, inline=True)
        self.assertIn('x="-18" y="-18"', s)
        self.assertIn("<polygon", s)
        self.assertNotIn("{E}", s)
        self.assertNotIn("{EAU}", s)

    def test_images_des_cartes_maplibre(self):
        images = reperes.images()
        self.assertEqual(set(images), set(reperes.CLES) | {f"{c}-s" for c in reperes.CLES})
        self.assertIn("<polygon", images["ancre"])
        self.assertNotIn("<polygon", images["ancre-s"])  # sans la rose, pour la carte dézoomée
        for s in images.values():
            self.assertTrue(s.startswith('<svg xmlns="http://www.w3.org/2000/svg"'))
            self.assertNotIn("class=", s)

    def test_legende_des_presents_dans_l_ordre(self):
        legende = reperes.legende({"port", "ancre", "quai"})
        self.assertEqual(legende.count("<li>"), 3)
        self.assertLess(legende.index("Mouillage à l’ancre"), legende.index("Port"))
        self.assertIn("Quai, ponton", legende)
        self.assertNotIn("Marina", legende)
        self.assertEqual(reperes.legende(set()), "")


if __name__ == "__main__":
    unittest.main()
