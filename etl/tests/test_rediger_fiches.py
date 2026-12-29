"""Descriptions étoffées des fiches (D131) : contrôles avant écriture, écriture du CSV, lecture par la fiche."""
import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "etl"))
sys.path.insert(0, str(RACINE / "site"))
import page_lieu  # noqa: E402
import rediger_fiches as rf  # noqa: E402
import textes_uniques as tu  # noqa: E402

PUBLIE = "Bouées du parc de jour, 6 h à 19 h, unités de 55 pieds au plus ; fond de sable par 4 m."
GUIDE = ["Bouées du parc utilisables de jour seulement entre 6 h et 19 h, interdites au-delà de 55 pieds, fond de sable par 4 m."]
BON = {"description": [
    "Petite anse de la côte nord-ouest, fermée par des falaises calcaires qui la protègent de l’alizé. Une plage étroite occupe le fond, "
    "accessible surtout par la mer, et l’eau y reste claire et turquoise par temps calme et sans houle.",
    "Le parc marin y pose des coffres : on s’y amarre de 6 h à 19 h, jamais la nuit, et ils sont réservés aux bateaux de 55 pieds au "
    "plus. Le sable apparaît par 4 m ; l’ancre ne touche ni l’herbier ni le récif. Snorkeling le long des falaises."],
    "histoire": [["1993", "Création du parc marin."]]}


class Controles(unittest.TestCase):
    def test_texte_propre_accepte(self):
        self.assertEqual(rf.defauts(BON, PUBLIE, GUIDE), [])

    def test_refus(self):
        court = {**BON, "description": ["Petite anse, bouées de 6 h à 19 h, 55 pieds, 4 m."]}
        self.assertTrue(any("caractères" in x for x in rf.defauts(court, PUBLIE, GUIDE)))
        perdu = {**BON, "description": [BON["description"][0], BON["description"][1].replace("55", "cinquante-cinq")]}
        self.assertTrue(any("chiffres du texte publié perdus : 55" in x for x in rf.defauts(perdu, PUBLIE, GUIDE)))
        for mauvais in ("On mouille par 18° 10′ N.", "Voir www.exemple.com.", "Selon les guides, le fond tient.", "D’après le dossier."):
            c = {**BON, "description": BON["description"] + [mauvais]}
            self.assertTrue(rf.defauts(c, PUBLIE, GUIDE), mauvais)
        self.assertEqual(rf.defauts(BON, PUBLIE + " L’ancre est admise au nord de 12°02,05′N.", GUIDE), [])  # la position n’est pas un chiffre à garder
        copie = {**BON, "description": BON["description"] + [GUIDE[0]]}
        self.assertTrue(any("trop proche du guide" in x for x in rf.defauts(copie, PUBLIE, GUIDE)))
        longue = {**BON, "histoire": [["1993", "x" * 300]]}
        self.assertTrue(any(x.startswith("histoire") for x in rf.defauts(longue, PUBLIE, GUIDE)))


class Ecriture(unittest.TestCase):
    def test_redige_verifie_ecrit_et_la_fiche_le_lit(self):
        d = rf.donnees.charger()
        lieu, fiche, publie = next(x for x in rf.fiches(d) if len(x[2]) < rf.SEUIL)
        chiffres = " ".join(sorted(set(tu.NOMBRE.findall(publie))))
        reponse = {"description": [BON["description"][0], BON["description"][1] + (" Repères : " + chiffres + "." if chiffres else "")],
                   "histoire": [["1745", "Un débarquement est repoussé dans la baie."]]}
        appels = []

        def appel(texte):
            appels.append(texte[:18])
            return {"erreurs": []} if texte.startswith("Fiche à vérifier") else json.loads(json.dumps(reponse))
        with tempfile.TemporaryDirectory() as t:
            sortie = Path(t) / "descriptions-fiches.csv"
            with mock.patch.object(rf, "SORTIE", sortie), mock.patch.object(rf, "CACHE", Path(t)), \
                    mock.patch.object(rf, "PAUSE", 0), mock.patch.object(rf, "fiches", lambda d: [(lieu, fiche, publie)]):
                self.assertEqual(rf.rediger(appel=appel), 1)
            self.assertEqual(appels, ["Dossier de la fich", "Fiche à vérifier :"])
            ligne = next(csv.DictReader(sortie.open(encoding="utf-8")))
            self.assertEqual(ligne["source"], tu.empreinte(publie))
            with mock.patch.object(page_lieu, "TEXTES_FICHES", sortie), mock.patch.dict(page_lieu._ETOFFEES, clear=True):
                zone = d["par_cle"][lieu["zone_key"]]["nom"]
                r = page_lieu.etoffee(fiche, lieu, zone)
                self.assertEqual(r["texte"].split("\n\n")[0], BON["description"][0])
                self.assertIn("<strong>1745</strong>", page_lieu.bloc_histoire(r, None))
                self.assertIsNone(page_lieu.etoffee(fiche, {**lieu, "description": "Texte du fondateur."}, zone))
            with mock.patch.object(page_lieu, "TEXTES_FICHES", sortie), mock.patch.dict(page_lieu._ETOFFEES, clear=True):
                ligne["source"] = "autre"  # le texte publié a changé depuis
                page_lieu._ETOFFEES["index"] = {lieu["ext_key"]: ligne}
                self.assertIsNotNone(page_lieu.etoffee(fiche, lieu, zone))  # sans passage de guide : un résumé automatique, la ligne reste
                with mock.patch.object(page_lieu, "texte_publie", lambda *a: "Le passage des guides, modifié."):
                    self.assertIsNone(page_lieu.etoffee({**fiche, "guide": {"colonnes": []}}, lieu, zone))  # caduque

    def test_meme_ligne_et_filtre_par_cles(self):
        d = rf.donnees.charger()
        lieu, fiche, publie = next(x for x in rf.fiches(d) if (x[1].get("guide") or {}).get("partage"))  # ligne de guide partagée (D138)
        doss = rf.dossier(d, lieu, fiche, publie)
        self.assertTrue(doss["meme_ligne"])
        self.assertNotIn(fiche["nom"], doss["meme_ligne"])
        long_ = "x" * (rf.SEUIL + 1)
        with mock.patch.object(rf, "fiches", lambda d: [(lieu, fiche, long_)]), mock.patch.object(rf, "lire", lambda: {}):
            self.assertEqual(rf.a_rediger(d), [])  # trop longue pour D131…
            self.assertEqual(len(rf.a_rediger(d, cles={lieu["ext_key"]})), 1)  # …mais nommée : texte caduc à refaire


class Renvois(unittest.TestCase):
    def test_renvois_a_l_ile(self):
        self.assertIn('href="/fr/anguilla/#histoire"', page_lieu.bloc_histoire(None, ("Anguilla", "/fr/anguilla/")))
        self.assertEqual(page_lieu.bloc_histoire(None, None), "")
        self.assertIn("#saison", page_lieu.bloc_sans_agenda(("Anguilla", "/fr/anguilla/")))
        self.assertIn("Aucune fête", page_lieu.bloc_sans_agenda(None))
        d = rf.donnees.charger()
        lieu = next(x for x in d["lieux"] if x["ext_key"] == "caraibes-gps/3.04/Blowing Point")
        self.assertEqual(page_lieu.zone_qui_a(d, lieu, "histoire"), ("Anguilla", "/fr/anguilla/"))


if __name__ == "__main__":
    unittest.main()
