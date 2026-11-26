"""python3 -m unittest discover -s etl/tests

Corrections de l'admin locale (etl/corrections.py) : application sur les sources, contrôles, écarts seuls gardés.
"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import corrections as c  # noqa: E402
import import_points_gps as imp  # noqa: E402

CARRIACOU = "GD/archipel:Grenadines/ile:Carriacou"
ZONES = [
    {"ext_key": "GD", "parent": None, "niveau": "pays", "nom": "Grenade", "pays": "GD"},
    {"ext_key": "GD/archipel:Grenadines", "parent": "GD", "niveau": "archipel", "nom": "Grenadines", "pays": "GD"},
    {"ext_key": CARRIACOU, "parent": "GD/archipel:Grenadines", "niveau": "ile", "nom": "Carriacou", "pays": "GD"},
    {"ext_key": "GD/ile:Grenade", "parent": "GD", "niveau": "ile", "nom": "Grenade", "pays": "GD"},
    {"ext_key": "LC", "parent": None, "niveau": "pays", "nom": "Sainte-Lucie", "pays": "LC"},
]
PAR_CLE = {z["ext_key"]: z for z in ZONES}
CLE = "caraibes-gps/5.01/Tyrrel Bay"
LIEU = {"ext_key": CLE, "zone_key": CARRIACOU, "type": "mouillage", "sous_type": "Point de mouillage publié", "nom": "Tyrrel Bay",
        "lat": 12.4545, "lon": -61.4893, "coord_status": "ok", "note": None, "source": None, "source_hash": "h"}
SOURCE = c.appliquer(ZONES, [LIEU], {"lieux": {}, "zones": {}})[1][0]  # comme admin/serveur.py : statut « publie » compris


def vide():
    return {"lieux": {}, "zones": {}}


def entree(**kw):
    e = {"nom": "Tyrrel Bay", "sous_type": "Point de mouillage publié", "zone_key": CARRIACOU, "lat": "12.4545", "lon": "-61.4893",
         "coord_status": "ok", "note": "", "statut_publication": "publie"}
    e.update(kw)
    return e


class Appliquer(unittest.TestCase):
    def test_sans_correction_rien_ne_change(self):
        zones, lieux = c.appliquer(ZONES, [LIEU], vide())
        self.assertEqual({k: lieux[0][k] for k in LIEU}, LIEU)
        self.assertEqual((lieux[0]["statut_publication"], lieux[0]["nom_url"]), ("publie", "Tyrrel Bay"))
        self.assertEqual([z["nom_url"] for z in zones], [z["nom"] for z in ZONES])

    def test_renommer_garde_le_nom_d_adresse(self):
        _, lieux = c.appliquer(ZONES, [LIEU], {"lieux": {CLE: {"nom": "Tyrrel Bay, Carriacou", "modifie_le": "2026-11-22"}}, "zones": {}})
        self.assertEqual((lieux[0]["nom"], lieux[0]["nom_url"]), ("Tyrrel Bay, Carriacou", "Tyrrel Bay"))
        self.assertNotEqual(lieux[0]["source_hash"], "h")  # l'import en base réécrira la ligne
        self.assertNotIn("modifie_le", lieux[0])

    def test_lieu_cree_dans_l_admin(self):
        nouveau = {**c.verifier_lieu(entree(nom="Anse La Roche", statut_publication="brouillon"), None, PAR_CLE), "nouveau": True}
        _, lieux = c.appliquer(ZONES, [LIEU], {"lieux": {"nootic/1a2b3c4d": nouveau}, "zones": {}})
        self.assertEqual(len(lieux), 2)
        self.assertEqual((lieux[1]["ext_key"], lieux[1]["nom_url"], lieux[1]["statut_publication"], lieux[1]["source"]),
                         ("nootic/1a2b3c4d", "Anse La Roche", "brouillon", "Portolea"))

    def test_zone_renommee_rattachee_et_presentee(self):
        corr = {"lieux": {}, "zones": {CARRIACOU: {"nom": "Carriacou et Petite Martinique", "parent": "GD", "texte": "Île sœur."}}}
        zones, _ = c.appliquer(ZONES, [LIEU], corr)
        z = next(z for z in zones if z["ext_key"] == CARRIACOU)
        self.assertEqual((z["nom"], z["nom_url"], z["parent"], z["texte"]), ("Carriacou et Petite Martinique", "Carriacou", "GD", "Île sœur."))

    def test_correction_d_un_lieu_disparu_ignoree(self):
        _, lieux = c.appliquer(ZONES, [LIEU], {"lieux": {"caraibes-gps/9.99/Disparu": {"nom": "X"}}, "zones": {}})
        self.assertEqual([x["ext_key"] for x in lieux], [CLE])

    def test_load_applique_les_corrections(self):
        _, sources = imp.load(vide())
        cle = sources[0]["ext_key"]
        _, lieux = imp.load({"lieux": {cle: {"statut_publication": "archive"}}, "zones": {}})
        self.assertEqual(len(lieux), len(sources))
        self.assertEqual(lieux[0]["statut_publication"], "archive")


class Verifier(unittest.TestCase):
    def test_type_tire_du_libelle(self):
        x = c.verifier_lieu(entree(sous_type="Marina"), LIEU, PAR_CLE)
        self.assertEqual((x["type"], x["sous_type"], x["lat"], x["note"]), ("port_marina", "Marina", 12.4545, None))

    def test_nature_osm_d_origine_gardee(self):
        source = {**LIEU, "type": "port_marina", "sous_type": "place=town"}
        self.assertEqual(c.verifier_lieu(entree(sous_type="place=town"), source, PAR_CLE)["type"], "port_marina")
        with self.assertRaises(ValueError):
            c.verifier_lieu(entree(sous_type="place=town"), None, PAR_CLE)

    def test_sous_type_inchange_garde_le_type_du_guide(self):
        """Îlet Pinel, Roseau, Gran Roque… : mouillages du guide au sous-type « Repère » ; les enregistrer (ou réimporter
        l'export de l'admin) ne doit pas en faire des points d'intérêt. Choisir ce sous-type, lui, change le type."""
        source = {**LIEU, "type": "mouillage", "sous_type": "Repère géographique"}
        self.assertEqual(c.verifier_lieu(entree(sous_type="Repère géographique"), source, PAR_CLE)["type"], "mouillage")
        self.assertEqual(c.verifier_lieu(entree(sous_type="Repère géographique"), LIEU, PAR_CLE)["type"], "poi")

    def test_sans_position_efface_les_coordonnees(self):
        x = c.verifier_lieu(entree(coord_status="nc", lat="", lon=""), LIEU, PAR_CLE)
        self.assertEqual((x["lat"], x["lon"]), (None, None))

    def test_refus(self):
        for mauvais in (entree(nom="  "), entree(lat="45.0"), entree(lon=""), entree(zone_key="XX"), entree(sous_type="Hôtel"),
                        entree(coord_status="peut-être"), entree(statut_publication="supprime"), entree(note="x" * 1001)):
            with self.assertRaises(ValueError, msg=mauvais):
                c.verifier_lieu(mauvais, LIEU, PAR_CLE)

    def test_rattachement_plus_large_et_du_meme_pays(self):
        ile = PAR_CLE[CARRIACOU]
        self.assertEqual(c.verifier_zone({"nom": "Carriacou", "parent": "GD"}, ile, PAR_CLE)["parent"], "GD")
        for parent in ("LC", "GD/ile:Grenade", CARRIACOU, "XX"):
            with self.assertRaises(ValueError, msg=parent):
                c.verifier_zone({"nom": "Carriacou", "parent": parent}, ile, PAR_CLE)

    def test_un_pays_ne_change_que_de_texte(self):
        x = c.verifier_zone({"nom": "Autre", "parent": "LC", "texte": " Texte. ", "activites": ["plage"]}, PAR_CLE["GD"], PAR_CLE)
        self.assertEqual(x, {"nom": "Grenade", "parent": None, "texte": "Texte.", "activites": ["plage"]})

    def test_description_et_activites(self):
        x = c.verifier_lieu(entree(description=" Baie calme. ", activites=["plage", "plongee"]), SOURCE, PAR_CLE)
        self.assertEqual((x["description"], x["activites"]), ("Baie calme.", ["plongee", "plage"]))  # ordre du catalogue
        self.assertEqual(c.verifier_lieu(entree(activites=[]), SOURCE, PAR_CLE)["activites"], None)
        for mauvais in (entree(activites=["golf"]), entree(activites="plage"), entree(description="x" * 1501)):
            with self.assertRaises(ValueError, msg=mauvais):
                c.verifier_lieu(mauvais, SOURCE, PAR_CLE)


class Poser(unittest.TestCase):
    def test_seuls_les_ecarts_sont_gardes(self):
        corr = vide()
        c.poser(corr, "lieux", CLE, c.verifier_lieu(entree(nom="Tyrrel Bay, Carriacou", lat="12.4545000001"), SOURCE, PAR_CLE), SOURCE)
        self.assertEqual(set(corr["lieux"][CLE]), {"nom", "modifie_le"})

    def test_revenir_a_la_source_efface_la_correction(self):
        corr = {"lieux": {CLE: {"nom": "Autre"}}, "zones": {}}
        c.poser(corr, "lieux", CLE, c.verifier_lieu(entree(), SOURCE, PAR_CLE), SOURCE)
        self.assertEqual(corr["lieux"], {})

    def test_lieu_nouveau_garde_tout(self):
        corr = vide()
        c.poser(corr, "lieux", "portolea/1", c.verifier_lieu(entree(), None, PAR_CLE), None)
        self.assertTrue(corr["lieux"]["portolea/1"]["nouveau"])
        self.assertEqual(corr["lieux"]["portolea/1"]["nom"], "Tyrrel Bay")

    def test_fichier(self):
        with tempfile.TemporaryDirectory() as dossier:
            chemin = Path(dossier) / "admin/corrections.json"
            self.assertEqual(c.lire(chemin), {**vide(), "a_rattacher": [], "rattachements": {}, "traces_ignorees": []})
            c.ecrire({"lieux": {CLE: {"nom": "Tyrrel Bay ’"}}, "zones": {}}, chemin)
            self.assertEqual(c.lire(chemin)["lieux"][CLE]["nom"], "Tyrrel Bay ’")


if __name__ == "__main__":
    unittest.main()
