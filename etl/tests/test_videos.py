"""Tests hors ligne du choix des vidéos YouTube (etl/videos.py)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import videos as v  # noqa: E402


def item(i, titre, date, duree="PT4M13S"):
    return {"id": i, "snippet": {"title": titre, "publishedAt": f"{date}T12:00:00Z", "channelTitle": "C"},
            "contentDetails": {"duration": duree}}


class Secondes(unittest.TestCase):
    def test_durees_iso(self):
        self.assertEqual(v.secondes("PT4M13S"), 253)
        self.assertEqual(v.secondes("PT1H2M"), 3720)
        self.assertEqual(v.secondes("PT45S"), 45)


class Retenir(unittest.TestCase):
    def test_titre_doit_citer_l_escale(self):
        res = v.retenir("Tyrrel Bay", {"items": [item("a", "Tyrrel Bay, Carriacou", "2024-01-01"),
                                                  item("b", "Sailing the Grenadines", "2025-01-01")]})
        self.assertEqual([x["id"] for x in res], ["a"])

    def test_mots_vides_ne_suffisent_pas(self):
        self.assertEqual(v.retenir("Rodney Bay", {"items": [item("a", "Best bay in the world", "2024-01-01")]}), [])

    def test_plus_recentes_d_abord_et_plafond(self):
        items = [item(c, f"Tyrrel {c}", f"202{n}-01-01") for n, c in enumerate("abcde")]
        self.assertEqual([x["id"] for x in v.retenir("Tyrrel Bay", {"items": items})], ["e", "d", "c"])

    def test_durees_hors_bornes_et_shorts(self):
        res = v.retenir("Tyrrel Bay", {"items": [item("a", "Tyrrel", "2024-01-01", "PT10S"),
                                                  item("b", "Tyrrel", "2024-01-02", "PT1H"),
                                                  item("c", "Tyrrel", "2024-01-03", "PT50S")]})
        self.assertEqual([(x["id"], x["format"]) for x in res], [("c", "short")])

    def test_tous_les_mots_de_l_escale(self):
        self.assertEqual(v.retenir("Marina Cayo Largo", {"items": [item("a", "Key Largo hotel", "2024-01-01")]}), [])
        self.assertEqual(len(v.retenir("Walker’s Cay", {"items": [item("a", "Walkers Cay fishing", "2024-01-01")]})), 1)

    def test_annonces_immobilieres_ecartees(self):
        items = [item("a", "Tyrrel Bay lots for sale", "2024-01-01"), item("b", "Tyrrel Bay | Sotheby's", "2024-01-02")]
        self.assertEqual(v.retenir("Tyrrel Bay", {"items": items}), [])

    def test_doublons_ecartes(self):
        items = [item("a", "Chub Cay Resort", "2024-01-01"), item("b", "Chub Cay resort", "2024-01-02")]
        self.assertEqual(len(v.retenir("Chub Cay", {"items": items})), 1)

    def test_accents_ignores(self):
        self.assertEqual(len(v.retenir("Sainte-Anne", {"items": [item("a", "Anse à SAINTE ANNE", "2024-01-01")]})), 1)

    def test_mots_generiques_etrangers_ignores(self):
        self.assertEqual(len(v.retenir("Puerto de Los Cristianos", {"items": [item("a", "Los Cristianos, Tenerife", "2024-01-01")]})), 1)
        self.assertEqual(len(v.retenir("Porti i Sarandës", {"items": [item("a", "Saranda Beach, Albania", "2024-01-01")]})), 1)
        self.assertEqual(len(v.retenir("Marina Dársena Varadero", {"items": [item("a", "Marina de Varadero", "2024-01-01")]})), 1)

    def test_mots_faibles_seuls_ne_suffisent_pas(self):
        self.assertEqual(v.retenir("Secret Harbour Marina", {"items": [item("a", "Fallout 4 secrets", "2024-01-01")]}), [])
        self.assertEqual(len(v.retenir("Secret Harbour Marina", {"items": [item("a", "Secret Harbour, Grenada", "2024-01-01")]})), 1)
        self.assertEqual(v.retenir("Port de pêche de Vieux-Bourg", {"items": [item("a", "Vieux-Fort, Guadeloupe", "2024-01-01")]}), [])

    def test_tous_sauf_un_a_partir_de_trois(self):
        self.assertEqual(len(v.retenir("Empire Marina Bobbin Head", {"items": [item("a", "Holiday Marina | Bobbin Head", "2024-01-01")]})), 1)
        self.assertEqual(v.retenir("Empire Marina Bobbin Head", {"items": [item("a", "Bobbin lace tutorial", "2024-01-01")]}), [])

    def test_locations_ecartees(self):
        self.assertEqual(v.retenir("Bogaz", {"items": [item("a", "2 Bedroom Apartment in Bogaz", "2024-01-01")]}), [])


class Tentatives(unittest.TestCase):
    D = {"par_cle": {"BS": {"nom": "Bahamas"}, "BS/archipel:Exumas": {"nom": "Exumas", "niveau": "archipel", "pays": "BS"},
                     "AU/region:WA": {"nom": "Australie-Occidentale", "niveau": "region", "pays": "AU"}}}

    def test_noms_du_libelle(self):
        self.assertEqual(v.noms("Conception Island — West Bay"), ["Conception Island", "West Bay"])
        self.assertEqual(v.noms("Anse de Cacalu (Cala d'Orzu)"), ["Anse de Cacalu", "Cala d'Orzu"])
        self.assertEqual(v.noms("Cayos Limón (Banedup, Nuinudup)"), ["Cayos Limón", "Banedup", "Nuinudup"])
        self.assertEqual(v.noms("Funchal"), ["Funchal"])

    def test_nom_puis_autres_noms_puis_ile_ou_archipel(self):
        res = v.tentatives(self.D, {"nom": "Red Shanks Cay", "zone_key": "BS/archipel:Exumas"})
        self.assertEqual(res, [("", "Red Shanks Cay Exumas", "Red Shanks Cay"), ("~zone", "Exumas Bahamas", "Exumas")])
        res = v.tentatives(self.D, {"nom": "Fremantle (Success Harbour)", "zone_key": "AU/region:WA"})
        self.assertEqual(res, [("", "Fremantle Australie-Occidentale", "Fremantle"),
                               ("~1", "Success Harbour Australie-Occidentale", "Success Harbour")])  # pas de région : trop large


class Valider(unittest.TestCase):
    def test_escale_toute_ecartee_n_est_plus_proposee(self):
        import json
        import tempfile
        from unittest import mock
        import revue_videos as r
        with tempfile.TemporaryDirectory() as dossier:
            candidats, validees = Path(dossier) / "c.json", Path(dossier) / "v.json"
            candidats.write_text(json.dumps({"a": {"fiche": "a", "nom": "A", "videos": [{"id": "x"}]},
                                             "b": {"fiche": "b", "nom": "B", "videos": [{"id": "y"}]}}))
            with mock.patch.object(r, "CANDIDATS", candidats), mock.patch.object(r, "VALIDEES", validees):
                r.valider({1})
                self.assertEqual(json.loads(validees.read_text()), {"a": [], "b": [{"id": "y"}]})
                self.assertEqual(r.numerotees(), [])


class QuotaEpuise(unittest.TestCase):
    def test_escales_deja_cherchees_gardees_apres_le_quota(self):
        import json
        import tempfile
        from unittest import mock
        escales = [{"ext_key": k, "nom": k, "zone_key": "z"} for k in ("Alpha", "Beta", "Gamma")]
        details = {"items": [item("x", "Gamma plage", "2025-01-01")]}

        def appel(chemin, parametres):
            raise v.QuotaEpuise

        with tempfile.TemporaryDirectory() as dossier:
            cache, sortie = Path(dossier) / "api", Path(dossier) / "c.json"
            cache.mkdir()
            (cache / "Gamma.json").write_text(json.dumps(details))
            with mock.patch.object(v, "CACHE", cache), mock.patch.object(v, "SORTIE", sortie), \
                    mock.patch.object(v, "SANS_SOURCE", Path(dossier) / "s.csv"), mock.patch.object(v, "appel", appel), mock.patch.object(v, "cle", lambda: "k"), \
                    mock.patch.object(v.donnees, "charger", lambda: {"par_cle": {"z": {"nom": "Z"}}}), \
                    mock.patch.object(v.fiche_auto, "escales", lambda d, r: escales), \
                    mock.patch.object(v.fiche_auto, "nom_fiche", lambda d, l: l["ext_key"]):
                v.run()
            self.assertEqual(list(json.loads(sortie.read_text())), ["Gamma"])


if __name__ == "__main__":
    unittest.main()
