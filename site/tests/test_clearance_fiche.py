"""python3 -m unittest discover -s site/tests -p test_clearance_fiche.py

Module « Faire sa clearance ici » des fiches (D099, revu le 14/12) : bureau de la baie, horaires lisibles, démarches
dans l'ordre avec leur bouton, Bateau et équipage mis en avant, renvoi depuis la ligne Douane de « En bref ».
"""
import sys
import unittest
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent))
import page_lieu  # noqa: E402
import passages  # noqa: E402


def lieu(cle, lat, lon):
    return {"ext_key": cle, "lat": lat, "lon": lon}


class ClearanceFiche(unittest.TestCase):
    def test_horaires_lisibles(self):
        self.assertEqual(page_lieu.texte_horaires("lun-ven 08:00-12:00,14:00-17:00; sam-dim 08:00-12:00"),
                         "Lun–ven 8 h–12 h, 14 h–17 h · sam–dim 8 h–12 h")
        self.assertEqual(page_lieu.texte_horaires("tlj 07:00-18:30"), "Tous les jours 7 h–18 h 30")

    def test_bureau_de_la_baie(self):
        clearance = {c["cle"]: c for c in passages.clearance()}
        fort_louis, galisbay = clearance["marigot-fort-louis"], clearance["marigot-galisbay"]
        marina = lieu(fort_louis["lieu"], 18.0695, -63.08769)
        baie = lieu(galisbay["lieu"], 18.06733, -63.09024)
        voisin = lieu("voisin", 18.069, -63.089)  # dans la baie, plus près de la marina que du mouillage
        loin = lieu("loin", 18.0, -63.0)
        d = {"lieux_par_cle": {marina["ext_key"]: marina, baie["ext_key"]: baie}}
        self.assertEqual(page_lieu.formulaires_fiche(d, marina, "MF")[0]["cle"], "marigot-fort-louis")
        for escale in (baie, voisin):  # au mouillage : le port de commerce, jamais le bureau de la marina (14/12)
            bureau, formulaires = page_lieu.formulaires_fiche(d, escale, "MF")
            self.assertEqual(bureau["cle"], "marigot-galisbay")
            self.assertTrue(bureau["horaires_texte"])
            self.assertTrue(any(f["type"] == "port" for f in formulaires))  # la clairance du port de Marigot
        self.assertEqual(page_lieu.formulaires_fiche(d, loin, "MF"), (None, []))  # recette 17/12 (G4) : sans bureau, pas de module

    def test_mouillage_francais_sans_bureau(self):
        """Recette 17/12 (G4) : Roccapina n'a pas de bureau (« Pas de clearance sur place : Propriano ou Bonifacio ») :
        pas de module « Faire sa clearance ici » ; à Bonifacio, le formulaire hors Schengen n'est pas dit « Obligatoire » tout court."""
        bonifacio = next(c for c in passages.clearance() if c["cle"] == "fr-bonifacio")
        port = lieu(bonifacio["lieu"], 41.3871, 9.1597)
        roccapina = lieu("roccapina", 41.4934, 8.9353)
        d = {"lieux_par_cle": {port["ext_key"]: port}}
        self.assertEqual(page_lieu.formulaires_fiche(d, roccapina, "FR"), (None, []))
        bureau, formulaires = page_lieu.formulaires_fiche(d, port, "FR")
        self.assertEqual(bureau["cle"], "fr-bonifacio")
        h = page_lieu.bloc_clearance(bureau, formulaires)
        self.assertIn("Obligatoire seulement hors Schengen", h)
        self.assertNotIn("Obligatoire ·", h)

    def test_module(self):
        self.assertEqual(page_lieu.bloc_clearance(None, []), "")
        bureau = {"nom": "Marigot, capitainerie", "horaires_texte": "lun-ven 08:00-12:00"}
        formulaires = [
            {"nom": "SailClear", "url": "https://www.sailclear.com/", "statut": "conseille", "type": "bateau_equipage",
             "fiabilite": "pratique", "note": "Abonnement payant", "verifie_le": "2026-12-13"},
            {"nom": "Douane", "url": "https://exemple.gouv.fr/", "statut": "obligatoire", "type": "bateau_equipage",
             "fiabilite": "officiel", "note": "", "verifie_le": "2026-12-12"}]
        h = page_lieu.bloc_clearance(bureau, formulaires)
        self.assertIn('id="clearance"', h)
        self.assertIn("Lun–ven 8 h–12 h", h)
        self.assertLess(h.index("Douane"), h.index("SailClear"))  # l'obligatoire d'abord
        self.assertEqual(h.count(">Remplir"), 2)
        self.assertEqual(h.count('data-sortie="clearance">Remplir'), 2)  # D119 : chaque bouton compté par /api/sortie
        self.assertIn("service privé", h)
        self.assertIn('href="/fr/compte/#papiers"', h)  # Bateau et équipage, en évidence
        self.assertIn("vérifiés le 13/12/2026", h)

    def test_douane_renvoie_au_module(self):
        fiche = {"attributs": []}
        rubriques = [("Douane", "Clearance sur place", "")]
        self.assertIn('href="#clearance"', page_lieu.bloc_rubriques_bref(fiche, rubriques, True))
        self.assertNotIn('href="#clearance"', page_lieu.bloc_rubriques_bref(fiche, rubriques))
        # sans ligne Douane (ports, fiches sans fait rédigé) : elle est posée, avec le bureau et le renvoi (14/12)
        h = page_lieu.bloc_rubriques_bref(fiche, [("Accès", "Annexe", "")], {"nom": "Marigot, port de commerce de Galisbay"})
        self.assertIn("Galisbay", h)
        self.assertEqual(h.count('href="#clearance"'), 1)
        self.assertIn("Formalités en ligne", page_lieu.ligne_douane(None))

    def test_mouillage_loin_du_bureau_garde_sa_ligne_douane(self):
        """Retour du fondateur 18/12 : Plateau du Milieu (Lérins), Port Vauban à 5,5 M : pas de module, seulement la
        ligne Douane du guide, sans renvoi vers un module absent."""
        antibes = next(c for c in passages.clearance() if c["cle"] == "fr-antibes-vauban")
        port = lieu(antibes["lieu"], 43.5853, 7.1272)
        plateau = lieu("plateau-du-milieu", 43.5133, 7.0469)
        bureau, formulaires = page_lieu.formulaires_fiche({"lieux_par_cle": {port["ext_key"]: port}}, plateau, "FR")
        self.assertEqual((bureau, formulaires), (None, []))
        self.assertEqual(page_lieu.bloc_clearance(bureau, formulaires), "")
        h = page_lieu.bloc_rubriques_bref({"attributs": []}, [("Douane", "Pas de clearance sur place", "Cannes")],
                                          (bureau or True) if formulaires else False)  # l'appel de la fiche
        self.assertIn("Pas de clearance sur place", h)
        self.assertNotIn("#clearance", h)

    def test_port_d_entree_des_mouillages_francais(self):
        """Retour du fondateur 18/12 : « Pas de clearance sur place : Cannes » laissait croire au Vieux-Port. Le port
        d'entrée nommé par une fiche française est un port de la liste douane (mai 2026), avec la réserve hors Schengen."""
        import csv
        eligibles = ("Calvi", "Ajaccio", "Propriano", "Bonifacio", "Porto-Vecchio", "Sanary-sur-Mer", "Corbières",
                     "Hyères, port Saint-Pierre", "Saint-Tropez", "Saint-Raphaël", "Port Vauban", "Pierre Canto", "Cap-d'Ail")
        hors_liste = ("Saint-Florent", "Macinaggio", "Bastia", "Cassis", "Porquerolles", "Lavandou", "Villefranche", "Nice")
        with open(ICI.parent.parent / "data/review/attributs-ia.csv", encoding="utf-8", newline="") as f:
            lignes = [r for r in csv.DictReader(f) if r["champ"] == "clearance_detail" and r["valeur"]
                      and r["lieu"].startswith(("mediterranee-guides/corse/", "mediterranee-guides/provence-cote-d-azur/"))]
        self.assertGreaterEqual(len(lignes), 19)
        for r in lignes:
            self.assertTrue(any(p in r["valeur"] for p in eligibles), r["lieu"])
            self.assertFalse(any(p in r["valeur"] for p in hors_liste), r["lieu"])
            self.assertTrue(r["valeur"].endswith("seulement hors Schengen"), r["lieu"])
        plateau = next(r for r in lignes if r["lieu"].endswith("/Plateau du Milieu"))
        self.assertEqual(plateau["valeur"], "Cannes, port Pierre Canto, seulement hors Schengen")

    def test_ports_eligibles_de_la_douane(self):
        """Retour du fondateur 18/12 : chaque port de la liste douane (mai 2026) qui a une fiche porte son module, avec
        sa réserve hors Schengen ; le Vieux-Port de Cannes, absent de la liste, n'en a pas."""
        clearance = {c["cle"]: c for c in passages.clearance() if c["pays"] == "FR"}
        for cle in ("fr-cherbourg", "fr-saint-vaast", "fr-port-en-bessin", "fr-barneville-carteret", "fr-portbail", "fr-dielette",
                    "fr-saint-valery-en-caux", "fr-binic", "fr-saint-quay-portrieux", "fr-saint-cast", "fr-la-rochelle-minimes", "fr-cap-d-ail"):
            c = clearance[cle]
            self.assertIn("hors Schengen", c["note"])
            port = lieu(c["lieu"], 47.0, -2.0)
            bureau, formulaires = page_lieu.formulaires_fiche({"lieux_par_cle": {port["ext_key"]: port}}, port, "FR")
            self.assertEqual(bureau["cle"], cle)
            self.assertTrue(formulaires)
        self.assertFalse(any("Vieux Port" in c["lieu"] for c in clearance.values()))


if __name__ == "__main__":
    unittest.main()
