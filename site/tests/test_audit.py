"""Corrections de l'audit technique du 13/12/2026 (docs/AUDIT-2026-12.md) : voisins par grille, recherches par clé, identifiants
de vidéos, langue des dates et délais dans les scripts, manifest PWA, Consent Mode, sitemaps découpés. Sans construction du site."""
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ICI = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ICI))
import composants  # noqa: E402
import donnees  # noqa: E402
import fiche_auto  # noqa: E402
import i18n  # noqa: E402
import itineraire_donnees  # noqa: E402
import page_lieu  # noqa: E402

D = donnees.charger()
ASSETS = ICI / "assets"


def force_brute(d, lieu):
    res = []
    for autre in d["lieux"]:
        if autre is lieu or autre["lat"] is None or autre["type"] not in ("mouillage", "port_marina"):
            continue
        m = composants.milles((lieu["lat"], lieu["lon"]), (autre["lat"], autre["lon"]))
        if m <= page_lieu.RAYON:
            res.append((m, autre["ext_key"]))
    return [k for _, k in sorted(res)][:page_lieu.NB_VOISINS]


class Voisins(unittest.TestCase):
    def test_grille_rend_les_memes_voisins_que_le_parcours_complet(self):
        places = [x for x in D["lieux"] if x["lat"] is not None]
        for lieu in places[::7]:  # un lieu sur sept, toute la zone
            self.assertEqual([x["ext_key"] for x in page_lieu.voisins(D, lieu)], force_brute(D, lieu), lieu["ext_key"])

    def test_memorise_par_lieu(self):
        lieu = next(x for x in D["lieux"] if x["lat"] is not None)
        self.assertIs(page_lieu.voisins(D, lieu), page_lieu.voisins(D, lieu))

    def test_cellules_autour_de_l_antimeridien_et_des_hautes_latitudes(self):
        a = {"ext_key": "a", "type": "mouillage", "lat": 60.0, "lon": 179.9, "coord_status": "ok"}
        b = {"ext_key": "b", "type": "mouillage", "lat": 60.1, "lon": -179.9, "coord_status": "ok"}
        c = {"ext_key": "c", "type": "mouillage", "lat": 60.0, "lon": 178.5, "coord_status": "ok"}  # 45 M à l'ouest, dans deux cellules de plus
        loin = {"ext_key": "loin", "type": "mouillage", "lat": 60.0, "lon": 170.0, "coord_status": "ok"}
        d = {"lieux": [a, b, c, loin]}
        attendu = force_brute(d, a)
        self.assertEqual([x["ext_key"] for x in page_lieu.voisins(d, a)], attendu)
        self.assertIn("b", attendu)

    def test_lieux_par_cle(self):
        self.assertEqual(set(D["lieux_par_cle"]), {x["ext_key"] for x in D["lieux"]})

    def test_voisines_du_siege_dans_le_pays(self):
        lieux = [{"k": "s", "p": "MQ", "la": 14.47, "lo": -60.87}, {"k": "p", "p": "MQ", "la": 14.48, "lo": -60.86},
                 {"k": "autre_pays", "p": "LC", "la": 14.48, "lo": -60.86}, {"k": "loin", "p": "MQ", "la": 14.8, "lo": -61.1}]
        v = itineraire_donnees._voisines(lieux, ["s"])
        self.assertEqual(v["s"], ("s", 0.0))
        self.assertEqual(v["p"][0], "s")
        self.assertNotIn("autre_pays", v)
        self.assertNotIn("loin", v)


class Videos(unittest.TestCase):
    def test_identifiant_youtube_revalide(self):
        with tempfile.TemporaryDirectory() as d:
            chemin = Path(d) / "videos.json"
            chemin.write_text(json.dumps({"k/1": [{"id": "dQw4w9WgXcQ", "titre": "ok"}, {"id": "\"><script>", "titre": "piège"}, {"titre": "sans id"}]}),
                              encoding="utf-8")
            with mock.patch.object(fiche_auto, "VIDEOS_VALIDEES", chemin):
                self.assertEqual([v["id"] for v in fiche_auto.videos_validees()["k/1"]], ["dQw4w9WgXcQ"])


class Scripts(unittest.TestCase):
    def test_recherche_sans_fonctions_homonymes(self):
        noms = re.findall(r"^\s*function (\w+)\(", (ASSETS / "recherche.js").read_text(encoding="utf-8"), re.M)
        self.assertEqual(sorted(x for x in set(noms) if noms.count(x) > 1), [])

    def test_dates_dans_la_langue_de_la_page(self):
        for nom in ["frequentation.js", "partage.js", "compte.js", "avis.js", "carte.js", "recherche.js"]:  # meteo.js : LOCALE par langue, repli fr-FR
            self.assertNotIn("'fr-FR'", (ASSETS / nom).read_text(encoding="utf-8"), nom)
        self.assertNotIn("lang: 'fr'", (ASSETS / "carte.js").read_text(encoding="utf-8"))

    def test_appels_supabase_avec_delai(self):
        # D102 : un seul client Supabase, dans le noyau ; les scripts passent par sb.api
        t = (ASSETS / "site.js").read_text(encoding="utf-8")
        self.assertIn("signal: delai()", t)
        self.assertIn("AbortSignal.timeout(15000)", t)
        for nom in ["compte.js", "avis.js", "proposer.js", "itineraire-envoi.js", "partage.js", "itineraire-page.js"]:
            t = (ASSETS / nom).read_text(encoding="utf-8")
            self.assertNotIn("/auth/v1/authorize", t, nom)
            self.assertNotIn("grant_type=refresh_token", t, nom)
            self.assertIn("sb.", t, nom)

    def test_consentement_refuse_par_defaut_puis_accorde(self):
        t = (ASSETS / "mesure.js").read_text(encoding="utf-8")
        self.assertLess(t.index("'consent', 'default', { analytics_storage: 'denied'"), t.index("'consent', 'update', { analytics_storage: 'granted' }"))


class Pages(unittest.TestCase):
    def test_manifest_pwa(self):
        gabarit = (ICI / "pages/gabarit.html").read_text(encoding="utf-8")
        self.assertIn('<link rel="manifest" href="/assets/marque/manifest.webmanifest">', gabarit)
        self.assertIn('<meta name="twitter:card" content="summary_large_image">', gabarit)
        m = json.loads((ASSETS / "marque/manifest.webmanifest").read_text(encoding="utf-8"))
        self.assertEqual((m["display"], m["start_url"]), ("standalone", "/"))
        self.assertEqual({i["sizes"] for i in m["icons"]}, {"192x192", "512x512", "any"})
        for icone in m["icons"]:
            self.assertTrue((ICI / icone["src"].lstrip("/")).exists(), icone["src"])

    def test_sitemaps_decoupes(self):
        self.assertLessEqual(i18n.SITEMAP_MAX, 50_000)
        src = (ICI / "i18n.py").read_text(encoding="utf-8")
        self.assertIn("range(0, len(urls), SITEMAP_MAX)", src)
        self.assertIn('f"Disallow: /{lg}/proposer-un-lieu/"', src)


if __name__ == "__main__":
    unittest.main()
