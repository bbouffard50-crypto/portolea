"""Liens de réservation des ports (D061) : vérification polie des adresses, fusion avec le CSV du fondateur. Tout hors ligne."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import reservations_ports as r  # noqa: E402

SITE = "https://marina.example"


def faux_site(pages, robots=""):
    """Un `lire` en mémoire : pages = {url: (code, adresse finale)}."""
    lus = []

    def lire(url):
        lus.append(url)
        if url.endswith("/robots.txt"):
            return (200, url, robots) if robots else (404, url, "")
        code, finale = pages.get(url, (404, url))
        return code, finale, "<html><form></form></html>" if code == 200 else ""
    lire.lus = lus
    return lire


class Verifier(unittest.TestCase):
    def test_page_qui_repond(self):
        lire = faux_site({SITE + "/reservations/": (200, SITE + "/reservations/")})
        self.assertEqual(r.verifier(SITE + "/reservations/", lire), ("ok", SITE + "/reservations/"))
        self.assertEqual(lire.lus[0], SITE + "/robots.txt")  # le robots.txt est lu d'abord

    def test_redirection_gardee_sauf_vers_l_accueil(self):
        lire = faux_site({"http://marina.example/book": (200, SITE + "/book/"), SITE + "/old": (200, SITE + "/")})
        self.assertEqual(r.verifier("http://marina.example/book", lire), ("ok", SITE + "/book/"))
        self.assertEqual(r.verifier(SITE + "/old", lire), ("morte", SITE + "/old"))

    def test_morte_interdite_ou_ecartee(self):
        self.assertEqual(r.verifier(SITE + "/rien", faux_site({})), ("morte", SITE + "/rien"))
        lire = faux_site({SITE + "/reservations/": (200, SITE + "/reservations/")}, robots="User-agent: PortoleaBot\nDisallow: /\n")
        self.assertEqual(r.verifier(SITE + "/reservations/", lire), ("non_verifiee", SITE + "/reservations/"))
        self.assertEqual(lire.lus, [SITE + "/robots.txt"])  # la page n'est pas lue
        dockwa = "https://dockwa.com/explore/destination/marina-x"  # 403 aux robots : adresse gardée, non vérifiée
        self.assertEqual(r.verifier(dockwa, faux_site({dockwa: (403, dockwa)})), ("non_verifiee", dockwa))
        self.assertEqual(r.verifier("https://www.navily.com/port/123", faux_site({}))[0], "ecartee")
        self.assertEqual(r.verifier("mailto:x@y.z", faux_site({}))[0], "ecartee")
        igy = "https://www.igymarinas.com/reserve-a-slip/?marina_id=1089"  # pas marinas.com
        self.assertEqual(r.verifier(igy, faux_site({igy: (200, igy)})), ("ok", igy))

    def test_via(self):
        self.assertEqual(r.via_de("https://dockwa.com/explore/destination/x"), "dockwa")
        self.assertEqual(r.via_de("https://www.snagaslip.com/marinas/x"), "snagaslip")
        self.assertEqual(r.via_de("https://crownbay.com/reservations/"), "site")


class Fusion(unittest.TestCase):
    RECHERCHE = [{"lieu": "b", "nom": "Marina B", "site": SITE, "reservation": SITE + "/reservations/", "via": "", "note": "page Reservations"},
                 {"lieu": "a", "nom": "Port A", "site": "", "reservation": "", "via": "", "note": "aucun site trouvé"},
                 {"lieu": "c", "nom": "Marina C", "site": "https://c.example", "reservation": "https://c.example/book", "via": "site", "note": ""}]

    def test_le_fondateur_garde_la_main(self):
        existantes = [{"lieu": "b", "nom": "Marina B", "site": SITE, "url": SITE + "/resa", "via": "fondateur", "verifie_le": "2026-11-20", "note": ""}]
        lignes = r.fusionner(self.RECHERCHE, existantes)
        self.assertEqual([l["lieu"] for l in lignes], ["a", "b", "c"])  # triées par lieu
        self.assertEqual(lignes[1]["url"], SITE + "/resa")
        self.assertEqual(lignes[2]["via"], "site")

    def test_controle_puis_csv(self):
        lire = faux_site({SITE + "/reservations/": (200, SITE + "/reservations/")})  # c.example/book ne répond pas
        lignes = r.controler(r.fusionner(self.RECHERCHE, []), lire, jour="2026-11-26", pause=0)
        b, c = lignes[1], lignes[2]
        self.assertEqual((b["url"], b["via"], b["verifie_le"]), (SITE + "/reservations/", "site", "2026-11-26"))
        self.assertEqual((c["url"], c["via"]), ("", ""))
        self.assertEqual(c["note"], "lien mort : https://c.example/book")
        with tempfile.TemporaryDirectory() as d:
            chemin = Path(d) / "reservations-ports.csv"
            r.ecrire(lignes, chemin)
            self.assertTrue(chemin.read_bytes().startswith(b"lieu,nom,site,url,via,verifie_le,note\r\n"))  # comme les autres CSV
            self.assertEqual([l["lieu"] for l in r.lire_csv(chemin)], ["a", "b", "c"])


if __name__ == "__main__":
    unittest.main()
