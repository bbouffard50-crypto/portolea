"""Génère db/seeds/valeurs_permises.sql depuis site/referentiel.py (D042, docs/AVIS.md §3).

Usage : python3 db/generer_valeurs.py          (écrit le fichier)
        python3 db/generer_valeurs.py --verifier   (code 1 si le fichier n'est plus à jour)
La table valeurs_permises (migration 004) contrôle, dans la base, les critères, conditions, faits et services qu'un membre
peut envoyer : une seule source de vérité, le référentiel, pour l'admin, la fiche et les avis.
"""
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent / "site"))
import referentiel  # noqa: E402

SORTIE = ICI / "seeds" / "valeurs_permises.sql"
NOMBRE = "*"  # nombre positif libre
# Critères saisissables par un membre : ceux des deux grilles (mouillage, port D052), plus Débarquement (saisi quand ni ponton
# ni plage ne le calcule) ; une clé commune aux deux grilles n'apparaît qu'une fois.
CRITERES = tuple(dict.fromkeys(tuple(referentiel.SAISIS) + ("debarquement",) + tuple(referentiel.SAISIS_PORT)))
PAR_CLE = {**referentiel.PAR_CLE_PORT, **referentiel.PAR_CLE}
CONDITIONS = (("vent_de", referentiel.SECTEURS), ("force", ("calme", "modere", "fort", "tres_fort")), ("houle", ("nulle", "faible", "forte")))
# Faits constatés pendant le séjour (clés et valeurs de referentiel.FAITS et FAITS_PORT), plus la mesure de profondeur et le prix payé.
FAITS_CHOIX = ("amarrage", "fond", "trajet_annexe", "prix_devise", "tenue_experience", "poste", "tension", "frequence")
FAITS_NOMBRES = ("profondeur_m", "prix_montant")
PRIX_UNITES = ("nuit", "bateau", "metre", "pied")


def lignes():
    """[(bloc, champ, valeur)] dans un ordre stable."""
    o = [("criteres", c, v) for c in CRITERES for v, _, _ in PAR_CLE[c][4]]
    o += [("conditions", champ, v) for champ, valeurs in CONDITIONS for v in valeurs]
    faits = {c: valeurs for c, _, _, valeurs in referentiel.FAITS_PORT + referentiel.FAITS}
    o += [("faits", c, v) for c in FAITS_CHOIX for v, _ in faits[c]]
    o += [("faits", c, NOMBRE) for c in FAITS_NOMBRES]
    o += [("faits", "prix_unite", u) for u in PRIX_UNITES]
    o += [("services", "autour", s) for s in dict.fromkeys(referentiel.SERVICES + referentiel.SERVICES_PORT)]
    return o


def sql():
    valeurs = ",\n".join(f"  ('{b}', '{c}', '{v}')" for b, c, v in lignes())
    return ("-- Généré par python3 db/generer_valeurs.py depuis site/referentiel.py : ne pas modifier à la main.\n"
            "-- À exécuter après db/migrations/004_avis.sql, et à chaque changement du référentiel (remplace tout).\n"
            f"BEGIN;\nDELETE FROM valeurs_permises;\nINSERT INTO valeurs_permises (bloc, champ, valeur) VALUES\n{valeurs};\nCOMMIT;\n")


def main():
    texte = sql()
    if "--verifier" in sys.argv:
        a_jour = SORTIE.exists() and SORTIE.read_text(encoding="utf-8") == texte
        print("✓ db/seeds/valeurs_permises.sql à jour" if a_jour else "✗ db/seeds/valeurs_permises.sql dépassé : python3 db/generer_valeurs.py")
        sys.exit(0 if a_jour else 1)
    SORTIE.parent.mkdir(exist_ok=True)
    SORTIE.write_text(texte, encoding="utf-8")
    print(f"{len(lignes())} valeurs → {SORTIE.relative_to(ICI.parent)}")


if __name__ == "__main__":
    main()
