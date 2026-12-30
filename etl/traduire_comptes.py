"""python3 etl/traduire_comptes.py [--ecrire]

Traduit sans modèle (CLAUDE.md §3.5) la phrase de compte des pages de zone (site/page_zone.py, compte) : « 12 mouillages,
3 champs de bouées et 4 ports répertoriés, dont 17 avec leur fiche. Données vérifiées le 20 novembre 2026. », et les nombres
affichés seuls (chiffre de l'accueil, carte de destination, ligne d'une carte d'île).

La phrase a une forme par combinaison (chaque genre absent, au singulier ou au pluriel), par accord de « fiche » et par mois
des données (un bassin daté d'un nouveau mois : relancer) ; i18n la retrouve par gabarit : les nombres changent, les mots non. Une forme sans traduction laisse le chapô en français et
peut faire omettre la page (quatre blocs manquants). Chaque ligne écrite est une ligne-gabarit : ses nombres sont fictifs et
tous distincts, comme i18n.gabarits l'exige, même devant un singulier (« 52 mouillage ») ; c'est ce qui couvre « 1 mouillage
et 1 port », dont les deux 1 ne font pas un gabarit. Le polonais énumère (« Kotwicowiska: 5 ») : son pluriel dépend du nombre.

Sans --ecrire : dit combien de formes manquent par langue. Les lignes neuves vont en fin de CSV (data/traductions), les formes
déjà traduites sont laissées. Les blocs propres à une zone (« Anegada : 1 champ de bouées ») restent à etl/traduire.py.
"""
import csv
import sys
from datetime import date
from itertools import product
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "site"))
import bassin  # noqa: E402
import donnees  # noqa: E402
import i18n  # noqa: E402
import traduire  # noqa: E402

M, B, P = donnees.COMPTES  # les genres comptés, dans l'ordre de la phrase
N = {M: 52, B: 43, P: 67}  # nombres fictifs, distincts entre eux, de FICHES, de CLASSES et de la date
FICHES, CLASSES, JOUR, AN = 89, 71, 28, 2031
MOIS = {
    "fr": "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split(),
    "en": "January February March April May June July August September October November December".split(),
    "de": "Januar Februar März April Mai Juni Juli August September Oktober November Dezember".split(),
    "es": "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split(),
    "pl": "stycznia lutego marca kwietnia maja czerwca lipca sierpnia września października listopada grudnia".split(),
}
NOMS = {  # genre -> (singulier, pluriel) ; termes du glossaire (data/traductions/glossaire.csv)
    "en": {M: ("anchorage", "anchorages"), B: ("mooring field", "mooring fields"), P: ("port", "ports")},
    "de": {M: ("Ankerplatz", "Ankerplätze"), B: ("Bojenfeld", "Bojenfelder"), P: ("Hafen", "Häfen")},
    "es": {M: ("fondeadero", "fondeaderos"), B: ("campo de boyas", "campos de boyas"), P: ("puerto", "puertos")},
    "pl": {M: ("kotwicowiska",) * 2, B: ("pola boi",) * 2, P: ("porty",) * 2},  # « Kotwicowiska: 5 » : juste pour tout nombre
}
# et ; plusieurs lieux (leur fiche, sa fiche) ; un seul lieu (avec, sans fiche) ; date des données ; classement du bassin
TEXTES = {
    "fr": (" et ", ("{liste} répertoriés, dont {f} avec leur fiche.", "{liste} répertoriés, dont {f} avec sa fiche."),
           ("{liste} répertorié, avec sa fiche.", "{liste} répertorié, sans fiche pour l’instant."), " Données vérifiées le {j} {mois} {a}.",
           "{n} mouillages classés par Portolea score, du mieux noté au moins bien, toutes îles confondues. "),
    "en": (" and ", ("{liste} listed, {f} of them with their page.", "{liste} listed, {f} of them with its page."),
           ("{liste} listed, with its page.", "{liste} listed, no page yet."), " Data verified on {j} {mois} {a}.",
           "{n} anchorages ranked by Portolea score, from best rated to least, all islands combined. "),
    "de": (" und ", ("{liste} erfasst, davon {f} mit Steckbrief.",) * 2,
           ("{liste} erfasst, mit Steckbrief.", "{liste} erfasst, noch ohne Steckbrief."), " Daten geprüft am {j}. {mois} {a}.",
           "{n} Ankerplätze nach Portolea-Score sortiert, von der besten Bewertung zur schwächsten, alle Inseln zusammen. "),
    "es": (" y ", ("{liste} registrados, de los cuales {f} con su ficha.",) * 2,
           ("{liste} registrado, con su ficha.", "{liste} registrado, sin ficha por ahora."), " Datos verificados el {j} de {mois} de {a}.",
           "{n} fondeaderos ordenados por puntuación Portolea, del mejor valorado al menos valorado, todas las islas incluidas. "),
    "pl": (", ", ("{liste}. Z kartą: {f}.",) * 2,
           ("{liste}, z kartą.", "{liste}, na razie bez karty."), " Dane zweryfikowane {j} {mois} {a} r.",
           "{n} kotwicowisk uszeregowanych według wyniku Portolea, od najlepiej ocenianego do najsłabiej, wszystkie wyspy łącznie. "),
}


def nombres(lg, forme):
    """Le nombre de chaque genre présent dans la forme : « 52 mouillages », « 43 mooring fields », « porty: 67 »."""
    noms = donnees.COMPTES if lg == "fr" else NOMS[lg]
    return [f"{noms[g][k - 1]}: {N[g]}" if lg == "pl" else f"{N[g]} {noms[g][k - 1]}" for g, k in forme.items() if k]


def phrase(lg, forme, accord, mois, classement):
    """La phrase d'une forme dans une langue. `forme` : {genre: 0 absent, 1 singulier, 2 pluriel} ; `accord` : 0 ou 1, le rang
    dans TEXTES (leur ou sa fiche ; avec ou sans fiche pour un seul lieu) ; `classement` : la phrase du hub des mouillages."""
    et, plusieurs, seul, donnees_le, classes = TEXTES[lg]
    parts = nombres(lg, forme)
    liste = et.join(filter(None, [", ".join(parts[:-1]), *parts[-1:]]))
    if lg == "pl":
        liste = liste[:1].upper() + liste[1:]
    corps = (seul if sum(forme.values()) == 1 else plusieurs)[accord].format(liste=liste, f=FICHES)
    return (classes.format(n=CLASSES) if classement else "") + corps + donnees_le.format(j=JOUR, mois=MOIS[lg][mois], a=AN)


def formes():
    """Toutes les formes de la phrase : (forme, accord, mois, classement), pour les mois des dates de données en cours (une par
    bassin). Le hub des mouillages n'a pas de port."""
    dates = {b.get("date_donnees") or donnees.DATE_DONNEES for b in bassin.tous()}
    mois_ = sorted({MOIS["fr"].index(d.split()[1]) for d in dates})
    for ks, accord, mois, classement in product(product(range(3), repeat=3), range(2), mois_, (False, True)):
        forme = dict(zip((M, B, P), ks))
        if any(ks) and not (classement and forme[P]):
            yield forme, accord, mois, classement


def etiquettes(lg):
    """(source, traduction) des nombres affichés seuls : carte de destination de l'accueil (un <span> par genre), ligne d'une
    carte d'île (picto et lien : « ⟦0⟧⟦1⟧…⟦2⟧ ») et chiffre des champs de bouées de l'accueil."""
    for ks in product(range(3), repeat=3):
        forme = dict(zip((M, B, P), ks))
        fr, t = nombres("fr", forme), [x[:1].upper() + x[1:] for x in nombres(lg, forme)]
        if fr:
            yield tuple("".join(f"⟦{2 * i}⟧{x}⟦{2 * i + 1}⟧" for i, x in enumerate(xs)) for xs in (fr, t))
        if len(fr) == 1:
            yield f"⟦0⟧⟦1⟧{fr[0]}⟦2⟧", f"⟦0⟧⟦1⟧{t[0]}⟦2⟧"
            if forme[B]:
                yield fr[0], t[0]


def manquantes(lg):
    """{texte français : traduction} des formes que la langue ne sait pas encore traduire."""
    tr = i18n.Traducteur(lg)
    toutes = [(phrase("fr", *f), phrase(lg, *f)) for f in formes()] + list(etiquettes(lg))
    return {s: t for s, t in toutes if tr.chercher(s) is None}


def ajouter(lg, traductions):
    """Ajoute les lignes en fin de CSV, sans réécrire le fichier (i18n.ecrire le trierait : des milliers de lignes déplacées)."""
    with i18n.fichier(lg).open("a", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\r\n")
        w.writerows([i18n.empreinte(s), s, t, date.today().isoformat(), ""] for s, t in traductions.items())
    i18n.lire.cache_clear()
    i18n.gabarits.cache_clear()


def main():
    ecrire = "--ecrire" in sys.argv[1:]
    verrou = traduire.verrouiller() if ecrire else None
    if ecrire and verrou is None:
        sys.exit("Une autre traduction écrit déjà les CSV : relancer plus tard.")
    for lg in i18n.AUTRES:
        m = manquantes(lg)
        if ecrire and m:
            ajouter(lg, m)
        print(f"{lg} : {len(m)} formes {'ajoutées' if ecrire else 'à traduire'}")


if __name__ == "__main__":
    main()
