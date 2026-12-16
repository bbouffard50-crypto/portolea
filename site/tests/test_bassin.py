"""python3 -m unittest discover -s site/tests -p "test_bassin.py"

Bassin en données (D101) : chargement du bassin antilles et d'un bassin fictif sans lieu, emprise de contrôle, langues partagées,
et plus aucun « Antilles » / « Caraïbes » écrit en dur dans le Python du site et de l'ETL (docstrings et commentaires exceptés).
"""
import ast
import io
import sys
import tokenize
import unittest
from pathlib import Path

ICI = Path(__file__).resolve().parent
RACINE = ICI.parent.parent
sys.path.insert(0, str(ICI.parent))
sys.path.insert(0, str(RACINE / "etl"))
import bassin  # noqa: E402
import donnees  # noqa: E402
import i18n  # noqa: E402
import import_points_gps as imp  # noqa: E402
import noms_zones  # noqa: E402

MOTS = ("Antilles", "Caraïbes")


class Antilles(unittest.TestCase):
    def test_bassin_courant(self):
        b = bassin.courant()
        self.assertEqual((b["cle"], b["slug"]["fr"], b["nom"]["fr"]), ("antilles", "antilles", "Antilles"))
        self.assertEqual(len(b["pays"]), 32)  # Panama (D110)
        self.assertEqual(b["emprise"], {"lat": (5.0, 30.0), "lon": (-90.0, -55.0)})
        self.assertEqual(bassin.chemin(b, "en"), "/en/caribbean/")
        self.assertEqual(donnees.BASSIN, "antilles")
        self.assertEqual((donnees.DU_BASSIN, donnees.AU_BASSIN, donnees.ETENDUE_MAJ), ("des Antilles", "aux Antilles", "De Miami au Venezuela"))
        self.assertEqual(len(donnees.REGIONS), 7)  # Panama : San Blas (D110)
        self.assertEqual({c.split("/")[0] for _, _, cles in donnees.REGIONS for c in cles} | donnees.HORS_ACCUEIL, set(b["pays"]))

    def test_pays_depuis_la_table(self):
        """Les pays de tous les bassins (D109) viennent de data/ref/pays.csv ; leurs noms français (ils font les URL) sont inchangés."""
        self.assertEqual(set(imp.PAYS), {c for b in bassin.tous() for c in b["pays"]})
        self.assertLessEqual(set(bassin.courant()["pays"]), set(imp.PAYS))
        self.assertEqual(imp.PAYS["BQ"], "Pays-Bas caribéens")
        self.assertEqual(imp.PAYS["VG"], "Îles Vierges britanniques")
        self.assertEqual(bassin.noms_pays("en", ["MQ", "VC"]), {"MQ": "Martinique", "VC": "Saint Vincent and the Grenadines"})
        self.assertGreater(len(bassin.pays()), 200)  # la table couvre le monde, pas seulement le bassin

    def test_segments_et_langues(self):
        self.assertEqual(i18n.SEGMENTS["antilles"], {"en": "caribbean", "de": "karibik", "es": "caribe", "pl": "karaiby"})
        self.assertEqual(i18n.LANGUES, tuple(bassin.langues()["site"]))
        self.assertTrue(set(i18n.LANGUES) <= set(noms_zones.LANGUES))  # une seule liste de langues (data/ref/langues.json)
        self.assertEqual(i18n.NOMS["pl"], "Polski")


class Essai(unittest.TestCase):
    """Un bassin fictif, fichier seul : un pays, zéro lieu."""

    def setUp(self):
        self.dossier = bassin.DOSSIER
        bassin.DOSSIER = ICI / "bassins"
        bassin.charger.cache_clear()

    def tearDown(self):
        bassin.DOSSIER = self.dossier
        bassin.charger.cache_clear()

    def test_se_charge(self):
        b = bassin.charger("essai")
        self.assertEqual((b["cle"], b["pays"], b["fond"]), ("essai", ["FR"], "essai"))
        self.assertEqual(bassin.chemin(b, "pl"), "/pl/proba/")
        self.assertEqual(sum(b["rose_des_vents"].values()), 100)
        self.assertEqual(b["regions"][0]["zones"], ["FR"])
        self.assertIn("essai", bassin.slugs())

    def test_fichier_invalide(self):
        with self.assertRaises(FileNotFoundError):
            bassin.charger("atlantide")


class DeuxBassins(unittest.TestCase):
    """Les Antilles et le bassin d'essai ensemble : chaque bassin lit son dossier, sous sa propre emprise."""

    def setUp(self):
        import json
        import shutil
        import tempfile
        self.tmp = Path(tempfile.mkdtemp())
        shutil.copy(bassin.DOSSIER / "antilles.json", self.tmp)
        essai = json.loads((ICI / "bassins/essai.json").read_text(encoding="utf-8"))
        essai["sources"]["dossier"] = str((ICI / "bassins/donnees-essai").relative_to(RACINE))
        (self.tmp / "essai.json").write_text(json.dumps(essai, ensure_ascii=False), encoding="utf-8")
        self.dossier, self.pays = bassin.DOSSIER, dict(imp.PAYS)
        bassin.DOSSIER = self.tmp
        bassin.charger.cache_clear()
        imp.PAYS.update(bassin.noms_pays("fr", ["FR"]))
        self.segments = dict(i18n.SEGMENTS)
        i18n.SEGMENTS["essai"] = {"en": "trial", "de": "probe", "es": "ensayo", "pl": "proba"}

    def tearDown(self):
        import shutil
        bassin.DOSSIER = self.dossier
        bassin.charger.cache_clear()
        imp.PAYS.clear()
        imp.PAYS.update(self.pays)
        i18n.SEGMENTS.clear()
        i18n.SEGMENTS.update(self.segments)
        shutil.rmtree(self.tmp)

    def test_un_pays_un_bassin(self):
        self.assertEqual((bassin.par_pays()["MQ"], bassin.par_pays()["FR"]), (["antilles"], ["essai"]))
        self.assertEqual(bassin.de_pays("FR")["cle"], "essai")
        self.assertEqual(bassin.du_lieu("FR", 47.7, -3.0), "essai")
        self.assertTrue(bassin.dans_un_bassin(47.7, "lat") and bassin.dans_un_bassin(14.6, "lat"))
        self.assertFalse(bassin.dans_un_bassin(40.0, "lat"))  # ni les Antilles ni l'essai

    def test_les_deux_bassins_se_chargent(self):
        zones, lieux = imp.load({"lieux": {}, "zones": {}})
        essai = [x for x in lieux if x["ext_key"].startswith("essai-gps/")]
        self.assertEqual(sorted(x["nom"] for x in essai), ["Anse de Locmalo", "Port de Lorient La Base"])
        self.assertEqual({x["zone_key"] for x in essai}, {"FR/region:Bretagne"})
        self.assertGreater(len(lieux), 1000)  # les Antilles sont toujours là
        self.assertIn("FR", {z["ext_key"] for z in zones})

    def test_pages_et_classement_par_bassin(self):
        import classement
        import page_zone
        zones, lieux = imp.load({"lieux": {}, "zones": {}})
        par_cle = {z["ext_key"]: z for z in zones}
        chemins = donnees.chemins_zones(zones)
        total, par_type = donnees.compter(par_cle, lieux)
        d = {"bassin": bassin.charger("antilles"), "zones": zones, "lieux": lieux, "par_cle": par_cle,
             "lieux_par_cle": {x["ext_key"]: x for x in lieux}, "chemins": chemins,
             "chemins_lieux": donnees.chemins_lieux(lieux, chemins, par_cle), "total": total, "par_type": par_type}
        essai, antilles = donnees.vue(d, bassin.charger("essai")), donnees.vue(d, bassin.charger("antilles"))
        self.assertEqual(len(essai["lieux"]), 2)
        self.assertEqual(len(antilles["lieux"]) + 2, len(lieux))
        self.assertEqual({z["pays"] for z in essai["zones"]}, {"FR"})
        relatifs = {p["relatif"] for p in page_zone.construire(essai, set())}
        self.assertEqual(relatifs, {"/fr/essai/", "/fr/essai/mouillages/", "/fr/essai/ports/", "/fr/france/", "/fr/france/bretagne/"})
        cles = [x["ext_key"] for x in essai["lieux"]]
        note = {"note": 8.0, "interdit": False, "confiance": "elevee", "part_connue": 1, "libelle": "Très bien", "groupes": []}
        c = classement.calculer(essai, {k: dict(note) for k in cles})
        c["ports"] = classement.calculer(essai, {}, "port")  # comme site/build.py
        self.assertEqual({r["url"] for r in c["rangs"].values()}, {"/fr/essai/mouillages/"})  # le classement de son bassin
        self.assertEqual(c["rangs"][cles[0]]["zone_nom"], "Essai")
        autre = {"notes": {"x": 5}, "rangs": {"x": {}}, "fiches": {}, "par_zone": {None: ["x"]}, "bassin": {"x": 1}, "palmares": ["x"],
                 "ports": {"notes": {}, "rangs": {}, "par_zone": {}}}
        tout = classement.fusionner([c, autre])
        self.assertEqual(set(tout["rangs"]), set(c["rangs"]) | {"x"})
        self.assertNotIn(None, tout["par_zone"])  # le classement d'un bassin entier ne se mélange pas
        self.assertIs(classement.fusionner([c]), c)

    def _donnees(self):
        zones, lieux = imp.load({"lieux": {}, "zones": {}})
        par_cle = {z["ext_key"]: z for z in zones}
        chemins = donnees.chemins_zones(zones)
        total, par_type = donnees.compter(par_cle, lieux)
        return {"bassin": bassin.charger("antilles"), "zones": zones, "lieux": lieux, "par_cle": par_cle,
                "lieux_par_cle": {x["ext_key"]: x for x in lieux}, "chemins": chemins,
                "chemins_lieux": donnees.chemins_lieux(lieux, chemins, par_cle), "total": total, "par_type": par_type}

    def test_carte_accueil_et_adresses_par_bassin(self):
        """D109 lot 3 : la carte d'un second bassin, le bloc des bassins de l'accueil, ses adresses traduites."""
        import page_accueil
        import page_carte
        d = self._donnees()
        self.assertEqual([b["cle"] for b in donnees.bassins_publies(d)], ["antilles", "essai"])
        essai = donnees.vue(d, bassin.charger("essai"))
        antilles = donnees.vue(d, bassin.charger("antilles"))
        # Une seule carte, le globe (D109, 15/12) : chaque page porte tous les bassins ; celle d'un autre bassin s'ouvre sur lui.
        carte = page_carte.construire(essai, [antilles, essai])
        self.assertEqual((carte["relatif"], carte["chemin"], carte["nom"]), ("/fr/essai/carte/", "fr/essai/carte/index.html", "carte-essai"))
        self.assertIn('data-cadre="essai"', carte["contenu"])
        self.assertIn('<a href="/fr/essai/" data-bassin="essai" data-fond="/assets/carte/essai.pmtiles" data-zones="/assets/zones-essai.json" '
                      "data-emprise='[[-5.5, 47.0], [-2.0, 49.0]]' data-vue='[[-5.5, 47.0], [-2.0, 49.0]]'>Essai</a>", carte["contenu"])  # sans `carte`, l'emprise
        self.assertIn('data-bassin="antilles" data-fond="/assets/carte/antilles.pmtiles" data-zones="/assets/zones.json"', carte["contenu"])
        self.assertIn('href="/fr/essai/">Destinations de l’Essai</a>', carte["contenu"])
        self.assertEqual({z["u"] for z in page_carte.zones(essai)} >= {"/fr/france/"}, True)
        self.assertEqual(page_carte.chemin(antilles["bassin"]), "/fr/carte/")
        globe = page_carte.construire(antilles, [antilles, essai])["contenu"]
        self.assertNotIn("data-cadre", globe)  # /fr/carte/ s'ouvre sur le globe
        self.assertIn('<img class="m-plan__globe"', globe)  # recette B7 : son image fixe d'abord
        self.assertNotIn("m-plan__globe", carte["contenu"])
        self.assertIn("data-vue='[[-85.5, 9.3], [-58.1, 21.1]]'", globe)  # vue des Antilles choisie par le fondateur (clé `carte`)
        bloc = page_accueil.bloc_bassins([antilles, essai])
        self.assertIn('href="/fr/essai/carte/">Carte', bloc)
        self.assertIn(">Essai</a>", bloc)
        self.assertEqual(page_accueil.bloc_bassins([antilles]), "")  # un seul bassin : l'accueil ne change pas
        corr = i18n.correspondances(d, "en")
        self.assertEqual((corr["/fr/essai/"], corr["/fr/essai/mouillages/"], corr["/fr/essai/carte/"]),
                         ("/en/trial/", "/en/trial/anchorages/", "/en/trial/map/"))
        self.assertEqual(corr["/fr/antilles/"], "/en/caribbean/")
        self.assertNotIn("/fr/antilles/carte/", corr)

    def test_pays_hors_de_son_bassin_refuse(self):
        with self.assertRaises(ValueError):  # la Martinique n'est pas du bassin d'essai
            imp.zone_chain({"pays": "MQ", "region": "", "archipel": "", "ile": ""}, "x", bassin.charger("essai"))
        with self.assertRaises(ValueError):  # Lorient hors de l'emprise des Antilles
            imp.parse_coord("47.7", "lat", "x", bassin.charger("antilles"))


class Emprise(unittest.TestCase):
    def test_bassin_refuse_hors_emprise(self):
        b = bassin.courant()
        bassin.verifier_position(14.6, -61.05, b, "x")  # Fort-de-France
        with self.assertRaises(ValueError):
            bassin.verifier_position(43.3, 5.4, b, "x")  # Marseille
        with self.assertRaises(ValueError):
            imp.parse_coord("43.3", "lat", "x")

    def test_sans_bassin_le_monde(self):
        bassin.verifier_position(43.3, 5.4)
        bassin.verifier_position(-45.0, 170.0)
        self.assertEqual(bassin.emprise(), bassin.MONDE)
        with self.assertRaises(ValueError):
            bassin.verifier_position(91.0, 0.0)


class RienEnDur(unittest.TestCase):
    def test_aucun_nom_de_bassin_dans_le_code(self):
        """site/*.py et etl/*.py : les mots du bassin n'apparaissent plus que dans les docstrings et les commentaires."""
        fautes = []
        for chemin in sorted(list((RACINE / "site").glob("*.py")) + list((RACINE / "etl").glob("*.py"))):
            source = chemin.read_text(encoding="utf-8")
            if not any(m in source for m in MOTS):
                continue
            doc = set()
            for noeud in ast.walk(ast.parse(source)):
                if isinstance(noeud, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and ast.get_docstring(noeud, clean=False) is not None:
                    premier = noeud.body[0].value
                    doc.update(range(premier.lineno, premier.end_lineno + 1))
            for tok in tokenize.generate_tokens(io.StringIO(source).readline):
                if tok.type == tokenize.STRING and any(m in tok.string for m in MOTS) and tok.start[0] not in doc:
                    fautes.append(f"{chemin.relative_to(RACINE)}:{tok.start[0]}")
        self.assertEqual(fautes, [])


if __name__ == "__main__":
    unittest.main()
