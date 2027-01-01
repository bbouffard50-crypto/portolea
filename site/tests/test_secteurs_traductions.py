"""PYTHONPATH=tests python3 -m unittest tests.test_secteurs_traductions   (depuis site/)

Points cardinaux des traductions (sécurité de navigation) : « O » est l'ouest en français et l'est (Ost) en allemand. Aucune
ligne de data/traductions/{de,pl,en}.csv ne garde une longitude ouest écrite « O » ni une liste de secteurs qui n'est pas
l'image de celle du source ; etl/traduire.py réécrit ce qu'il peut et refuse le reste (défaut « secteurs »). Ce que les tables
ne voient pas (rose d'abri et graduations de la carte en SVG, data-copier du bouton « Copier ») suit la rose de la langue
(i18n.ROSE) ; test_site.PointsCardinauxTraduits le vérifie sur toutes les pages construites. Le « Vent de » du formulaire d'avis
(avis.js, depuis /assets/avis.json, un fichier français pour toutes les langues) affiche la même rose et envoie le secteur français.
"""
import html
import json
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent))
sys.path.insert(0, str(ICI.parent.parent / "etl"))
import composants  # noqa: E402
import corriger_secteurs as cs  # noqa: E402
import i18n  # noqa: E402
import page_lieu  # noqa: E402
import panneau_avis  # noqa: E402
import referentiel  # noqa: E402
sys.path.insert(0, str(ICI))  # test_avis_envoi, lancé sans PYTHONPATH=tests
from test_avis_envoi import NOYAU, fonction  # noqa: E402
import traduire  # noqa: E402

ABRI = "Le mouillage est abrité des secteurs N, SE, S, SO, O, NO ; la houle de NE, E y fait rouler."


class Examen(unittest.TestCase):
    def test_francais_reste_tel_quel(self):
        self.assertEqual(cs.examiner("47°34,57′ N  2°17,05′ O", "47°34,57′ N  2°17,05′ O", "de"), ("47°34,57′ N  2°17,05′ W", []))
        self.assertEqual(cs.examiner(ABRI, "Geschützt vor den Sektoren N, SE, S, SO, O, NO; Schwell aus NE, E rollt.", "de"),
                         ("Geschützt vor den Sektoren N, SE, S, SW, W, NW; Schwell aus NE, E rollt.", []))
        self.assertEqual(cs.examiner("La houle d’O et de NO entre.", "Swell from O and NO comes in.", "en"),
                         ("Swell from W and NW comes in.", []))
        self.assertEqual(cs.examiner("SO⟦0⟧⟦1⟧16⟦2⟧", "SO⟦0⟧⟦1⟧16⟦2⟧", "pl"), ("SW⟦0⟧⟦1⟧16⟦2⟧", []))
        self.assertEqual(cs.examiner("La houle vient de l’O. Réservation par téléphone.", "Der Schwell kommt aus O. Reservierung per Telefon.", "de"),
                         ("Der Schwell kommt aus W. Reservierung per Telefon.", []))
        self.assertEqual(cs.examiner("Abrité des vents du N, de l’O et du SE.", "Geschützt vor Winden aus N, O und SE.", "de"),
                         ("Geschützt vor Winden aus N, W und SE.", []))

    def test_traduction_juste_intacte(self):
        for lg, texte in (("de", "Geschützt vor den Sektoren N, SO, S, SW, W, NW; Schwell aus NO, O rollt."),  # O = Ost
                          ("de", "Geschützt vor den Sektoren N, SE, S, SW, W, NW; Schwell aus NE, E rollt."),
                          ("de", "Geschützt vor N, SO, S, SW, W und NW; bei NO- bis O-Wind rollt es."),
                          ("de", "Geschützt vor N, SO, S, SW, W, NW; Schwell aus Nordost und Ost rollt."),
                          ("pl", "Osłonięte od sektorów N, SE, S, SW, W, NW; fala z NE, E kołysze."),
                          ("en", "Sheltered from N, SE, S, SW, W and NW; NE and E swell makes it roll.")):
            self.assertEqual(cs.examiner(ABRI, texte, lg), (texte, []), texte)
        self.assertEqual(cs.examiner("12°27,09′ S  130°49,22′ E", "12°27,09′ S  130°49,22′ O", "de")[1], [])  # 130° Ost
        self.assertEqual(cs.examiner(ABRI, ABRI, "es"), (ABRI, []))  # O = oeste : l'espagnol garde la notation française

    def test_noms_propres(self):
        for nom in ("Man O War Albury Ferry Dock", "Île O Fruits", "O P'tit Barjau", "Où se trouve Te Ao O Mutu Harbour ?",
                    "Postes jusqu’à 4,5 m aux pontons O et N.", "N° 1 sur 10 mouillages classés", "Écrivez par e-mail, E-Mail.",
                    "Mouillage au S de O Grove.", "Le grand-père de O. Henry y est né.", "Appel « O Seixo » en VHF 09."):
            for lg in cs.LANGUES:
                self.assertEqual(cs.examiner(nom, nom, lg), (nom, []), nom)

    def test_ecarts(self):
        for lg, texte in (("de", "Geschützt vor den Sektoren N, SO, S, SW, W, NW; Schwell aus NNO, O rollt."),  # NNO pour NE
                          ("de", "Geschützt vor den Sektoren N, SO, S, SW, W, NW; Schwell aus NW, O rollt."),  # NW pour NE
                          ("de", "Geschützt vor den Sektoren N, SO, S, SW, W; Schwell aus NO, O rollt."),  # NO oublié
                          ("en", "Sheltered from N, SE, S, SW, W and NW; NE swell makes it roll."),  # E oublié
                          ("pl", "Osłonięte ze wszystkich sektorów; fala kołysze.")):
            corrige, ecarts = cs.examiner(ABRI, texte, lg)
            self.assertTrue(ecarts, texte)
            self.assertEqual(corrige, texte)  # une ligne à trancher n'est pas touchée

    def test_polonais_maison(self):
        self.assertEqual(cs.examiner("Abrité des secteurs N, NE, E, O, NO.", "Osłonięte od sektorów P, PN-E, W, Z, PN-Z.", "pl"),
                         ("Osłonięte od sektorów N, NE, E, W, NW.", []))  # « W » y était wschód, l'est
        texte = "O ile nie podano inaczej, osłonięte od sektorów N, NE. W zatoce fala z W."
        self.assertEqual(cs.examiner("Sauf mention contraire, abrité des secteurs N, NE. Dans la baie, houle d’O.", texte, "pl"), (texte, []))

    def test_le_traducteur_refuse(self):
        self.assertIn("secteurs", traduire.defauts(ABRI, "Geschützt vor den Sektoren N, SE, S, SO, O, NO; Schwell aus NE, E rollt.", "de"))
        self.assertIn("secteurs", traduire.defauts("2°17,05′ O", "2°17,05′ O", "de"))
        self.assertEqual(traduire.defauts(ABRI, "Geschützt vor den Sektoren N, SO, S, SW, W, NW; Schwell aus NO, O rollt.", "de"), [])
        self.assertEqual(traduire.defauts("2°17,05′ O", "2°17,05′ O", "es"), [])
        for lg in ("de", "en", "pl"):
            self.assertEqual(traduire.ROSE[lg].split(", ")[6], "W")
            self.assertIn(traduire.ROSE[lg], traduire.consigne(lg))


class Tables(unittest.TestCase):
    def test_aucune_ligne_fausse(self):
        """Chaque ligne des tables : rien à réécrire, rien à trancher. En cas d'échec : python3 etl/corriger_secteurs.py de pl en
        corrige les abréviations restées en français et liste les lignes à reprendre à la main."""
        for lg in cs.LANGUES:
            with self.subTest(langue=lg):
                _, corrigees, a_trancher = cs.passer(lg)
                self.assertEqual(sorted(corrigees)[:20], [], "abréviations françaises restées dans la traduction")
                self.assertEqual([(r["cle"], e) for r, e in a_trancher][:20], [], "secteurs qui ne sont pas l'image du source")


class HorsDesTables(unittest.TestCase):
    """Ce que les tables ne voient pas (SVG opaques, attribut data-copier) : la page traduite l'écrit dans la rose de sa langue.
    Page faite des vraies fonctions de la fiche ; la table traduit les coordonnées comme data/traductions (corriger_secteurs)."""

    def traduire(self, page, lg):
        with mock.patch.object(i18n, "lire", lambda lg: {}), mock.patch.object(i18n, "gabarits", lambda lg: {}):
            vide = i18n.Traducteur(lg)
            vide.html(page)
        table = {i18n.empreinte(s): cs.examiner(s, s, lg)[0] if lg in cs.LANGUES else s for s in vide.manquants}
        if lg == "de":  # 372 des 890 longitudes est de de.csv s'écrivent « O » (Ost)
            table = {k: re.sub(r"′ E(?=⟦)", "′ O", t) for k, t in table.items()}
        with mock.patch.object(i18n, "lire", lambda lg: table), mock.patch.object(i18n, "gabarits", lambda lg: {}):
            tr = i18n.Traducteur(lg)
            t = tr.html(page)
        self.assertIsNotNone(t, tr.manquants)
        return t

    def test_rose_graduations_et_copie(self):
        for (lat, lon), ouest in (((12.4667, -61.4833), True), ((43.1, 5.9), False)):  # Tyrrel Bay ; rade d'Hyères (est)
            lieu = {"lat": lat, "lon": lon, "type": "mouillage", "ext_key": "essai"}
            carte, _ = page_lieu.carte(None, lieu, {"carte": {}}, [])
            page = (f'<html lang="fr"><body><div class="n-rose">{composants.rose({"SO", "O", "NO"}, "Abrité des secteurs SO, O, NO")}'
                    f"</div>{carte}{page_lieu.bloc_coord(lieu)}</body></html>")
            for lg in ("de", "en", "pl", "es"):
                with self.subTest(langue=lg, lon=lon):
                    t = self.traduire(page, lg)
                    rose = dict(zip(i18n.ROSE_FR.split(", "), i18n.ROSE[lg].split(", ")))
                    self.assertEqual(re.findall(r'<text class="n-rose__cardinal"[^>]*>([^<]*)</text>', t),
                                     [rose[x] for x in ("N", "E", "S", "O")])  # de : N, O, S, W ; en, pl : N, E, S, W ; es : N, E, S, O
                    lettre = rose["O" if ouest else "E"]
                    graduations = re.findall(r"<text [^>]*>\d+°\d+′ ([EOW])</text>", t)
                    self.assertGreaterEqual(len(graduations), 3)
                    self.assertEqual(set(graduations), {lettre})
                    affiche, copie = (html.unescape(x) for x in re.search(
                        r'<span class="t-donnee">([^<]*)</span><button\b[^>]*?\sdata-copier="([^"]*)"', t).groups())
                    if lg == "es":  # l'espagnol garde la copie du français, octet pour octet
                        self.assertEqual(copie, html.unescape(re.search(r'data-copier="([^"]*)"', page).group(1)))
                        continue
                    self.assertEqual(affiche[-1], lettre)  # de, à l'est : « O » affiché
                    self.assertEqual(copie[:-1], affiche[:-1])  # le bouton copie ce que la page affiche…
                    self.assertEqual(copie[-1], "W" if ouest else "E")  # … en lettres internationales, jamais « O »


class FormulaireAvis(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "node absent")
    def test_vent_de_dans_la_langue_de_la_page(self):
        """Le niveau 2 du formulaire d'avis (avis.js, niveau2Html) : chaque pastille « Vent de » garde
        pour valeur le secteur français (la base, referentiel.SECTEURS) et affiche la lettre de la rose de la langue ; un membre
        allemand ne voit plus « O » pour l'ouest (il l'aurait pris pour Ost, la base aurait enregistré l'ouest)."""
        esc = "function esc(s) { return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/\"/g, '&quot;'); }"
        noms = ("secteurAffiche", "pastilles", "critere", "bloc", "grille", "niveau2Html")
        ref = json.dumps(panneau_avis.donnees({"fournisseurs": []}), ensure_ascii=False)
        for lg in ("fr", "es", "de", "en", "pl"):
            code = "\n".join([NOYAU, esc, f"var P = {{ LANGUE: '{lg}' }};", *map(fonction, noms), f"var ref = {ref};",
                              "console.log(JSON.stringify(niveau2Html(ref, 'mouillage', [])));"])
            h = json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True).stdout)
            pastilles = re.findall(r'name="cond_vent_de" value="([^"]*)"><span>([^<]*)</span>', h)
            self.assertEqual([v for v, _ in pastilles], list(referentiel.SECTEURS), lg)
            self.assertEqual([l for _, l in pastilles], i18n.ROSE.get(lg, i18n.ROSE_FR).split(", "), lg)
            if lg in ("de", "en", "pl"):
                self.assertEqual(dict(pastilles)["O"], "W", lg)


if __name__ == "__main__":
    unittest.main()
