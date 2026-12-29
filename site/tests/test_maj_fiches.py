"""D076 : la date d'une fiche ne bouge que si son contenu change."""
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import maj_fiches  # noqa: E402


def page(texte, relatif="/fr/a/"):
    return {"relatif": relatif, "contenu": f"<p>{texte}</p>{maj_fiches.MARQUE}", "contenu_apercu": maj_fiches.MARQUE}


class Dater(unittest.TestCase):
    def test_date_gardee_si_contenu_identique(self):
        r1 = maj_fiches.dater([page("abri sud")], {}, date(2026, 11, 1))
        p = page("abri sud")
        r2 = maj_fiches.dater([p], r1, date(2026, 12, 5))
        self.assertEqual(r2["/fr/a/"]["date"], "2026-11-01")
        self.assertIn('datetime="2026-11-01">1er novembre 2026</time>', p["contenu"])
        self.assertNotIn(maj_fiches.MARQUE, p["contenu_apercu"])

    def test_date_du_jour_si_contenu_change(self):
        r1 = maj_fiches.dater([page("abri sud")], {}, date(2026, 11, 1))
        r2 = maj_fiches.dater([page("abri nord")], r1, date(2026, 12, 5))
        self.assertEqual(r2["/fr/a/"]["date"], "2026-12-05")

    def test_json_ld_et_sitemap_suivent_la_date(self):
        p = {"relatif": "/fr/a/", "contenu": f'{{"dateModified": "2026-11-20"}}{maj_fiches.MARQUE}'}
        maj_fiches.dater([p], {}, date(2026, 11, 27))
        self.assertIn('"dateModified": "2026-11-27"', p["contenu"])
        self.assertEqual(p["maj"], "2026-11-27")

    def test_entete_pied_et_blocs_hors_ne_datent_pas(self):
        """23/12 : seul le <main> compte, sans les blocs hors (voisins, rang, avis aux voyageurs)."""
        def page(entete, voisins):
            return {"relatif": "/fr/a/", "contenu": f"<header>{entete}</header><main><p>abri sud</p>"
                                                    f"{maj_fiches.hors(f'<ul>{voisins}</ul>')}{maj_fiches.MARQUE}</main><footer>{entete}</footer>"}
        r1 = maj_fiches.dater([page("menu v1", "Anse A · 7,1")], {}, date(2026, 11, 1))
        r2 = maj_fiches.dater([page("menu v2", "Anse A · 7,4")], r1, date(2026, 12, 5))
        self.assertEqual(r2["/fr/a/"]["date"], "2026-11-01")
        p = page("menu v2", "Anse A · 7,4")
        p["contenu"] = p["contenu"].replace("abri sud", "abri nord")
        maj_fiches.dater([p], r2, date(2026, 12, 6))
        self.assertNotIn(maj_fiches.HORS, p["contenu"])  # retirées de la page datée : i18n ne les voit pas
        p = page("menu v2", "Anse A · 7,4")
        p["contenu"] = p["contenu"].replace("abri sud", "abri nord")
        self.assertEqual(maj_fiches.dater([p], r2, date(2026, 12, 6))["/fr/a/"]["date"], "2026-12-06")

    def test_registre_d_avant_garde_sa_date(self):
        """Une entrée de l'ancien registre (empreinte de la page entière) ne sait pas si la fiche a changé : sa date reste."""
        r = maj_fiches.dater([page("abri nord")], {"/fr/a/": {"empreinte": "ancienne", "date": "2026-10-10"}}, date(2026, 12, 5))
        self.assertEqual(r["/fr/a/"], {"durable": r["/fr/a/"]["durable"], "date": "2026-10-10"})

    def test_page_sans_marque_ignoree(self):
        self.assertEqual(maj_fiches.dater([{"relatif": "/fr/b/", "contenu": "<p>x</p>"}], {}, date(2026, 11, 1)), {})


if __name__ == "__main__":
    unittest.main()
