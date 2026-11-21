"""Tests hors ligne du rapprochement escales ↔ OSM."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import georef_osm as g  # noqa: E402

BBOX = (12.9, -61.3, 13.1, -61.1)


def el(i, name, lat=13.0, lon=-61.2, **tags):
    return {"type": "node", "id": i, "lat": lat, "lon": lon, "tags": {"name": name, **tags}}


class Norm(unittest.TestCase):
    def test_accents_apostrophes(self):
        self.assertEqual(g.norm("Îlet à Cabrit / Anse Sous-le-Vent"), "ilet a cabrit anse sous le vent")
        self.assertEqual(g.norm("Lambi’s Dock"), g.norm("Lambi's Dock"))


class ParseGuide(unittest.TestCase):
    def test_lignes_en_gras_des_sections_connues(self):
        text = "## L’essentiel\n| **Courses** | x |\n### Mayreau\n| Escale | a |\n|---|---|\n| **Salt Whistle Bay, nord-ouest** | x |\n"
        self.assertEqual(g.parse_guide(text, "f.md"), [("f.md", "Mayreau", "Salt Whistle Bay, nord-ouest")])

    def test_complement_apres_le_gras(self):
        text = "### Mayreau\n| **Carriacou Marine**, sud-ouest de la baie | x |\n"
        self.assertEqual(g.parse_guide(text, "f.md"), [("f.md", "Mayreau", "Carriacou Marine")])


class Candidates(unittest.TestCase):
    def test_baie_preferee_au_bourg(self):
        els = [el(1, "Port Elizabeth", place="town"), el(2, "Admiralty Bay", natural="bay")]
        c = g.candidates("Port Elizabeth / Admiralty Bay, mouillage principal", els, BBOX)
        self.assertEqual([x["nom"] for x in c], ["Admiralty Bay", "Port Elizabeth"])
        self.assertEqual(g.statut(c), "auto")

    def test_hors_emprise_ignore(self):
        c = g.candidates("Lower Bay", [el(1, "Lower Bay", lat=14.0, natural="bay")], BBOX)
        self.assertEqual(g.statut(c), "sans_match")

    def test_nom_generique_ou_partiel_ignore(self):
        els = [el(1, "Anse", natural="bay"), el(2, "Lower", natural="bay")]
        self.assertEqual([x["nom"] for x in g.candidates("Anse Lowerbay", els, BBOX)], [])

    def test_homonymes_a_verifier(self):
        els = [el(1, "Friendship Bay", natural="bay"), el(2, "Friendship Bay", lat=13.05, natural="bay")]
        self.assertEqual(g.statut(g.candidates("Friendship Bay, sud", els, BBOX)), "a_verifier")

    def test_bourg_seul_a_verifier(self):
        c = g.candidates("Deshaies : baie et quai du bourg", [el(1, "Deshaies", place="village")], BBOX)
        self.assertEqual(g.statut(c), "a_verifier")

    def test_grande_ile_exclue_mais_pas_son_bourg(self):
        els = [el(1, "Mustique", place="island"), el(2, "Britannia Bay", natural="bay")]
        c = g.candidates("Mustique : Britannia Bay / Lovell", els, BBOX, {"Mustique"})
        self.assertEqual([x["nom"] for x in c], ["Britannia Bay"])
        c = g.candidates("Basse-Terre : port de commerce", [el(3, "Basse-Terre", place="town")], BBOX, {"Basse-Terre"})
        self.assertEqual([x["nom"] for x in c], ["Basse-Terre"])

    def test_way_avec_centre(self):
        way = {"type": "way", "id": 7, "center": {"lat": 13.0, "lon": -61.2},
               "tags": {"name": "Bequia Marina", "leisure": "marina"}}
        [c] = g.candidates("Bequia Marina, Occar / Hamilton", [way], BBOX)
        self.assertEqual((c["osm_id"], c["rang"]), ("w7", 3))


class Zones(unittest.TestCase):
    def test_prefixe_ile_et_override(self):
        self.assertEqual(g.zone_for("Mustique et Canouan", "Canouan : Mahault Bay, nord")[3], "Canouan")
        self.assertEqual(g.zone_for("Bases de repli sur Saint-Vincent et la Grenade",
                                    "Prickly Bay et chantiers du sud de Grenade")[1], "GD")


if __name__ == "__main__":
    unittest.main()
