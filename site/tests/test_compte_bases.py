"""python3 -m unittest tests.test_compte_bases  (depuis site/)

Embarquement à la base du loueur (D066, docs/COMPTE-ENTREPRISE.md § Bases) : migration 013, saisie et ajout à la main des bases
dans « Mon entreprise », clé des ports dans l'index de recherche, copie envoyée et page partagée. Sans assemblage du site.
Le générateur (heures par défaut, blocs du programme) est testé dans test_itineraire_page.py.
"""
import inspect
import json
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent))
import donnees  # noqa: E402
import page_compte  # noqa: E402
import page_partage  # noqa: E402

RACINE, ASSETS = ICI.parent.parent, ICI.parent / "assets"
MIGRATION = (RACINE / "db/migrations/013_bases_embarquement.sql").read_text(encoding="utf-8")
COMPTE = (ASSETS / "compte.js").read_text(encoding="utf-8")
ENVOI = (ASSETS / "itineraire-envoi.js").read_text(encoding="utf-8")
PARTAGE = (ASSETS / "partage.js").read_text(encoding="utf-8")
# D102 : les fonctions extraites lisent T et P.LANGUE du noyau ; en français, T rend sa source avec les {clés} remplacées
NOYAU_FACTICE = ("var P = {LANGUE: 'fr'}; function T(s, v) { return v ? s.replace(/\\{(\\w+)\\}/g, function (m, k) { return k in v ? v[k] : m; }) : s; }")
COLONNES = ("ponton", "accueil_heure", "prise_en_main_min", "retour_heure", "telephone", "vhf", "consignes")


def fonction(source, nom):
    """Une fonction de premier niveau d'un script (deux espaces d'indentation, dans l'IIFE), accolades comptées.
    Naïf : à réserver aux fonctions sans accolade dans leurs chaînes."""
    debut = source.index("\n  function " + nom + "(") + 1
    profondeur, i = 0, source.index("{", debut)
    while True:
        profondeur += {"{": 1, "}": -1}.get(source[i], 0)
        if profondeur == 0:
            return source[debut:i + 1]
        i += 1


class Migration(unittest.TestCase):
    def test_colonnes_et_droits(self):
        self.assertTrue(MIGRATION.startswith("-- 013") and "BEGIN;" in MIGRATION and MIGRATION.rstrip().endswith("COMMIT;"))
        for c in COLONNES:
            self.assertRegex(MIGRATION, rf"ADD COLUMN {c}\s", c)
        self.assertIn("GRANT UPDATE (" + ", ".join(COLONNES) + ") ON entreprise_bases TO authenticated;", MIGRATION)
        self.assertNotRegex(MIGRATION, r"GRANT [^;]*TO anon")  # le public ne lit les bases que par la fonction de partage
        self.assertNotIn("CREATE TABLE", MIGRATION)  # entreprise_bases existe (008)
        self.assertIn("char_length(consignes) BETWEEN 1 AND 500", MIGRATION)
        self.assertIn("telephone ~ '^[0-9 +().-]+$'", MIGRATION)  # même règle que le téléphone de l'entreprise (006)

    def test_page_de_partage(self):
        f = re.search(r"CREATE OR REPLACE FUNCTION itineraire_partage.*?END \$\$;", MIGRATION, re.S).group(0)
        m006 = (RACINE / "db/migrations/006_entreprises.sql").read_text(encoding="utf-8")
        avant = re.search(r"CREATE FUNCTION itineraire_partage.*?END \$\$;", m006, re.S).group(0)
        # Le corps de 006 est repris tel quel (jeton valable, marque vérifiée) ; seules les bases s'ajoutent.
        tronc = avant.replace("CREATE FUNCTION", "CREATE OR REPLACE FUNCTION").rsplit(" END);", 1)[0]
        self.assertTrue(f.startswith(tronc), "corps de 006 changé")
        bases = f[len(tronc):]
        self.assertIn("'bases', CASE WHEN m.id IS NULL THEN NULL", bases)  # m : l'entreprise de l'itinéraire, vérifiée
        self.assertIn("b.entreprise_id = m.id AND b.statut = 'valide'", bases)
        self.assertIn("b.ext_key IN (i.resultat ->> 'depart', i.resultat ->> 'retour')", bases)
        self.assertEqual(set(re.findall(r"'([a-z_]+)', b\.", bases)), {"ext_key", "ponton", "telephone", "vhf", "consignes"})


class MonEntreprise(unittest.TestCase):
    def test_ajout_a_la_main(self):
        e = page_compte.panneau_entreprise()
        bases = re.search(r'<section class="k-groupe" data-bases hidden>.*?</section>', e, re.S).group(0)
        form = re.search(r'<form class="k-form" data-form-base data-proprio hidden novalidate>.*?</form>', bases, re.S).group(0)
        self.assertIn('list="ports-portolea"', form)
        self.assertIn('<datalist id="ports-portolea"></datalist>', form)
        self.assertIn("data-bases-non-verifiee hidden", bases)
        self.assertIn("n-alerte--danger k-erreur", bases)  # les erreurs de la section s'y disent
        self.assertIn("if (e.target.hasAttribute('data-form-base')) ajouterBase(e.target);", COMPTE)
        self.assertIn("x.t === 'port' && x.f && x.k", fonction(COMPTE, "chargerPorts"))  # ports publiés : les escales du générateur
        ajout = fonction(COMPTE, "ajouterBase")
        self.assertIn("statut: 'valide'", ajout)  # ajoutée par le propriétaire : validée d'emblée
        self.assertIn("e.code === '23505' ? T('Ce port est déjà dans vos bases.')", ajout)
        self.assertIn("zone.hidden = !rows.length && !proprio;", fonction(COMPTE, "chargerBases"))  # sans base, le propriétaire en ajoute

    def test_saisie_de_l_embarquement(self):
        maj = fonction(COMPTE, "enregistrerBase")
        for c in COLONNES:
            self.assertIn(c + ":", maj, c)
        self.assertIn("'PGRST204'", maj)  # migration 013 pas encore exécutée : on le dit
        ligne = fonction(COMPTE, "ligneBase")
        self.assertIn("if (!proprio) return li;", ligne)  # l'équipe lit, le propriétaire modifie (règle bases_modifier)
        self.assertNotIn("innerHTML", ligne)  # ce que saisit le loueur s'écrit en texte
        self.assertIn("consignes.maxLength = 500", ligne)
        self.assertIn("b.consignes)).style.whiteSpace = 'pre-line'", ligne)  # ses retours à la ligne, sans grossir compte.css (8 Ko)
        self.assertLess(len((ASSETS / "compte.css").read_bytes()) / 1024, 9)  # 9 Ko depuis les cartes des lieux sauvegardés (13/12)

    def test_index_porte_la_cle_des_ports_publies(self):
        d = donnees.charger()
        tout = donnees.index_recherche(d, publiees=set(d["chemins_lieux"].values()))
        ports = [x for x in tout if x["t"] == "port"]
        self.assertGreater(len(ports), 300)
        self.assertTrue(all(d["chemins_lieux"][x["k"]] == x["u"] for x in ports))  # la clé du générateur, celle de entreprise_bases
        self.assertFalse([x for x in tout if x["t"] not in ("port", "mouillage") and "k" in x])  # D120 : départ d'une annonce
        self.assertIn("x.t === 'port' && x.f && x.k", (ASSETS / "compte.js").read_text(encoding="utf-8"))  # les bases : ports seuls
        self.assertFalse([x for x in donnees.index_recherche(d) if "k" in x])  # port sans page : pas de base possible


class LienPartage(unittest.TestCase):
    def test_copie_et_rendu(self):
        self.assertIn("embarquement: x.embarquement || null", fonction(ENVOI, "copiePublique"))  # heures gelées à l'envoi
        self.assertIn("/rest/v1/entreprise_bases?statut=eq.valide&select=", fonction(ENVOI, "chargerBases"))
        self.assertIn("new CustomEvent('portolea:bases'", ENVOI)
        self.assertIn("it.marque && Array.isArray(it.bases)", fonction(PARTAGE, "baseDe"))  # entreprise vérifiée seulement
        self.assertIn("if (x === 0 && depart) li.appendChild(blocBase('Rendez-vous chez'", PARTAGE)
        self.assertIn("if (dernier && retour) li.appendChild(blocBase('Retour chez'", PARTAGE)
        self.assertNotIn("innerHTML", PARTAGE)
        self.assertTrue({"phone", "radio", "anchor", "clock", "map-pin"} <= set(page_partage.SYMBOLES))  # icônes des blocs de la base
        self.assertRegex((ASSETS / "partage.css").read_text(encoding="utf-8"), r"\.p-base__consignes \{[^}]*white-space: pre-line")

    @unittest.skipUnless(shutil.which("node"), "node absent")
    def test_heures_du_rendez_vous(self):
        code = "\n".join([NOYAU_FACTICE] + [fonction(PARTAGE, n) for n in ("duree", "heure", "accueil")] + [
            "console.log(JSON.stringify([accueil({accueil: '17:00', prise: 120}, true), accueil({accueil: '09:00', prise: 90}, false),",
            "  accueil({prise: 45}, false), accueil({accueil: '<b>', prise: 'x'}, true), accueil({accueil: '08:30', prise: 600}, false)]));"])
        sortie = json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True).stdout)
        self.assertEqual(sortie, [
            "Accueil à 17 h, puis 2 h de prise en main du bateau. Première nuit à bord, au port : on appareille le lendemain matin.",
            "Accueil à 9 h, puis 1 h 30 de prise en main du bateau.",
            "Prise en main du bateau : 45 min.",
            "",  # copie altérée : rien plutôt qu'une heure fausse
            "Accueil à 8 h 30."])

    @unittest.skipUnless(shutil.which("node"), "node absent")
    def test_libelles_du_lien_au_marin(self):
        code = "\n".join([NOYAU_FACTICE, fonction(PARTAGE, "aLieu"), fonction(PARTAGE, "deLieu"),
            "console.log(JSON.stringify(['Le Marin', 'Les Saintes', 'La Trinité', 'Admiralty Bay', 'Rodney Bay'].map(function (n) { return [aLieu(n), deLieu(n)]; })));"])
        sortie = json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True).stdout)
        self.assertEqual(sortie, [["au Marin", "du Marin"], ["aux Saintes", "des Saintes"], ["à La Trinité", "de La Trinité"],
                                  ["à Admiralty Bay", "d’Admiralty Bay"], ["à Rodney Bay", "de Rodney Bay"]])
        for brut in ("'Embarquement à ' +", "'Retour à ' +", "'Journée à ' +", "'Fin de croisière à ' +", "', arrivée à ' +", "' à ' + lieu("):
            self.assertNotIn(brut, PARTAGE)

    def test_recette_loueur_du_11_12(self):
        page = (ASSETS / "itineraire-page.js").read_text(encoding="utf-8")
        # rendez-vous gelé à l'envoi même avant la vérification ; la page partagée ne le montre qu'avec la marque (baseDe)
        self.assertIn("embarquement: rendezVous(true)", page)
        self.assertIn("(tous || pro.verifiee)", fonction(page, "vitrine"))
        self.assertIn("heureParDefaut();", fonction(page, "idee"))  # une idée prend les heures de la base
        self.assertIn("zone.innerHTML = videItineraires", fonction(COMPTE, "chargerItineraires"))  # dernier itinéraire supprimé
        self.assertIn("lit le premier jour en entier ; un compte gratuit lui ouvre la suite, le PDF et le GPX", ENVOI)  # D089
        self.assertNotIn("le télécharge en PDF", ENVOI)
        for f in (page_compte.page_inscription, page_compte.page_connexion):
            source = inspect.getsource(f)
            self.assertNotRegex(source, r"Microsoft ou LinkedIn|Facebook, Microsoft ou")  # fournisseurs réellement proposés

    def test_bloc_d_acces_tient_sur_telephone(self):
        # recette du 13/12 : à 375 px, « Continuer avec Facebook » + « bientôt » élargissait la colonne (page de 389 px)
        css = (ASSETS / "itineraire.css").read_text(encoding="utf-8")
        self.assertIn(".i-acces { min-width: 0; }", css)
        self.assertRegex(css, r"\.i-acces \.k-tiers > span \{ white-space: normal;")

    @unittest.skipUnless(shutil.which("node"), "node absent")
    def test_syntaxe_des_scripts(self):
        for nom in ("compte.js", "itineraire-envoi.js", "partage.js"):
            subprocess.run(["node", "--check", str(ASSETS / nom)], check=True, capture_output=True)


if __name__ == "__main__":
    unittest.main()
