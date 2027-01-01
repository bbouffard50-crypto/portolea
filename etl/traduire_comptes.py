"""python3 etl/traduire_comptes.py [--classement] [--ecrire]

Traduit sans modèle (CLAUDE.md §3.5) la phrase de compte des pages de zone (site/page_zone.py, compte) : « 12 mouillages,
3 champs de bouées et 4 ports répertoriés, dont 17 avec leur fiche. Données vérifiées le 20 novembre 2026. », et les nombres
affichés seuls (chiffre de l'accueil, carte de destination, ligne d'une carte d'île).

La phrase a une forme par combinaison (chaque genre absent, au singulier ou au pluriel), par accord de « fiche » et par mois
des données (un bassin daté d'un nouveau mois : relancer) ; i18n la retrouve par gabarit : les nombres changent, les mots non. Une forme sans traduction laisse le chapô en français et
peut faire omettre la page (quatre blocs manquants). Chaque ligne écrite est une ligne-gabarit : ses nombres sont fictifs et
tous distincts, comme i18n.gabarits l'exige, même devant un singulier (« 52 mouillage ») ; c'est ce qui couvre « 1 mouillage
et 1 port », dont les deux 1 ne font pas un gabarit. Le polonais énumère (« Kotwicowiska: 5 ») : son pluriel dépend du nombre.

--classement : construit le site (quelques minutes) et traduit les blocs manquants du classement qui nomment les champs de
bouées (« N° 2 sur 33 mouillages et champs de bouées classés · … », « Top champ de bouées · … ») à partir du même bloc sans eux,
déjà traduit : seul le nom change (deriver). À relancer quand une zone gagne son premier champ de bouées classé.

Sans --ecrire : dit combien de formes manquent par langue. Les lignes neuves vont en fin de CSV (data/traductions), les formes
déjà traduites sont laissées. Les blocs propres à une zone (« Anegada : 1 champ de bouées ») restent à etl/traduire.py.
"""
import csv
import os
import re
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
N = {M: 52, B: 43, P: 67}  # nombres fictifs, distincts entre eux, de ceux des classés, de FICHES et de la date
CLASSES = {M: 71, B: 34}
FICHES, JOUR, AN = 89, 28, 2031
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
# et ; plusieurs lieux (leur fiche, sa fiche) ; un seul lieu (avec, sans fiche) ; date des données ; classés du bassin
TEXTES = {
    "fr": (" et ", ("{liste} répertoriés, dont {f} avec leur fiche.", "{liste} répertoriés, dont {f} avec sa fiche."),
           ("{liste} répertorié, avec sa fiche.", "{liste} répertorié, sans fiche pour l’instant."), " Données vérifiées le {j} {mois} {a}.",
           "{liste} classés par Portolea score, du mieux noté au moins bien, toutes îles confondues. "),
    "en": (" and ", ("{liste} listed, {f} of them with their page.", "{liste} listed, {f} of them with its page."),
           ("{liste} listed, with its page.", "{liste} listed, no page yet."), " Data verified on {j} {mois} {a}.",
           "{liste} ranked by Portolea score, from best rated to least, all islands combined. "),
    "de": (" und ", ("{liste} erfasst, davon {f} mit Steckbrief.",) * 2,
           ("{liste} erfasst, mit Steckbrief.", "{liste} erfasst, noch ohne Steckbrief."), " Daten geprüft am {j}. {mois} {a}.",
           "{liste} nach Portolea-Score sortiert, von der besten Bewertung zur schwächsten, alle Inseln zusammen. "),
    "es": (" y ", ("{liste} registrados, de los cuales {f} con su ficha.",) * 2,
           ("{liste} registrado, con su ficha.", "{liste} registrado, sin ficha por ahora."), " Datos verificados el {j} de {mois} de {a}.",
           "{liste} ordenados por puntuación Portolea, del mejor valorado al menos valorado, todas las islas incluidas. "),
    "pl": (", ", ("{liste}. Z kartą: {f}.",) * 2,
           ("{liste}, z kartą.", "{liste}, na razie bez karty."), " Dane zweryfikowane {j} {mois} {a} r.",
           "{liste} – uszeregowane według wyniku Portolea, od najlepiej ocenianego do najsłabiej, wszystkie wyspy łącznie. "),
}
# Polonais, des mouillages seuls au pluriel : la phrase d'avant les champs de bouées, gardée telle quelle
PL_MOUILLAGES = "{n} kotwicowisk uszeregowanych według wyniku Portolea, od najlepiej ocenianego do najsłabiej, wszystkie wyspy łącznie. "
# Classement : un bloc qui nomme les champs de bouées se traduit à partir du même bloc sans eux. Mots français neufs -> (mots
# d'avant, par langue le nom à remplacer dans le même morceau de la traduction et ce qui le remplace).
DERIVES = {
    "mouillages et champs de bouées classés · ": ("mouillages classés · ", {
        "en": ("anchorages", "anchorages and mooring fields"), "de": ("Ankerplätzen", "Ankerplätzen und Bojenfeldern"),
        "es": ("fondeaderos", "fondeaderos y campos de boyas"), "pl": ("kotwicowisk", "kotwicowisk i pól boi")}),
    "Top champ de bouées": ("Top mouillage", {
        "en": ("anchorage", "mooring field"), "de": ("Ankerplatz", "Bojenfeld"), "es": ("fondeadero", "campo de boyas"), "pl": ("kotwicowisko", "pole boi")}),
}
MARQUE = re.compile(r"(⟦\d+⟧)")


def nombres(lg, forme, n=N):
    """Le nombre de chaque genre présent dans la forme : « 52 mouillages », « 43 mooring fields », « porty: 67 »."""
    noms = donnees.COMPTES if lg == "fr" else NOMS[lg]
    return [f"{noms[g][k - 1]}: {n[g]}" if lg == "pl" else f"{n[g]} {noms[g][k - 1]}" for g, k in forme.items() if k]


def liste(lg, parts):
    """« 52 mouillages, 43 champs de bouées et 67 ports » ; en polonais « Kotwicowiska: 52, pola boi: 43, porty: 67 »."""
    res = TEXTES[lg][0].join(filter(None, [", ".join(parts[:-1]), *parts[-1:]]))
    return res[:1].upper() + res[1:] if lg == "pl" else res


def phrase(lg, forme, accord, mois, classes):
    """La phrase d'une forme dans une langue. `forme` : {genre: 0 absent, 1 singulier, 2 pluriel} ; `accord` : 0 ou 1, le rang
    dans TEXTES (leur ou sa fiche ; avec ou sans fiche pour un seul lieu) ; `classes` : la forme des classés du bassin, en tête de
    la phrase du hub des mouillages (« 71 mouillages et 34 champs de bouées classés par Portolea score, … »), ou None."""
    _, plusieurs, seul, donnees_le, classes_par = TEXTES[lg]
    tete = ""
    if classes:
        tete = (PL_MOUILLAGES.format(n=CLASSES[M]) if lg == "pl" and classes == {M: 2, B: 0}
                else classes_par.format(liste=liste(lg, nombres(lg, classes, CLASSES))))
    corps = (seul if sum(forme.values()) == 1 else plusieurs)[accord].format(liste=liste(lg, nombres(lg, forme)), f=FICHES)
    return tete + corps + donnees_le.format(j=JOUR, mois=MOIS[lg][mois], a=AN)


def formes():
    """Toutes les formes de la phrase : (forme, accord, mois, classes), pour les mois des dates de données en cours (une par
    bassin). Le hub des mouillages n'a pas de port ; ses classés sont parmi ses lieux (un genre classé y est donc répertorié,
    au pluriel s'il est classé au pluriel)."""
    dates = {b.get("date_donnees") or donnees.DATE_DONNEES for b in bassin.tous()}
    mois_ = sorted({MOIS["fr"].index(d.split()[1]) for d in dates})
    hubs = [None] + [dict(zip((M, B), ks)) for ks in product(range(3), repeat=2) if any(ks)]
    for ks, accord, mois, classes in product(product(range(3), repeat=3), range(2), mois_, hubs):
        forme = dict(zip((M, B, P), ks))
        if any(ks) and not (classes and (forme[P] or any(classes[g] > forme[g] for g in classes))):
            yield forme, accord, mois, classes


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


def deriver(lg, bloc, tr=None):
    """La traduction d'un bloc du classement qui nomme les champs de bouées (DERIVES), tirée de celle du même bloc sans eux :
    seul le nom change, dans le morceau (entre deux marqueurs ⟦n⟧) qui le porte. None : rien à dériver, bloc d'avant non
    traduit, ou nom introuvable (ou en double) dans le morceau : le bloc reste alors à etl/traduire.py."""
    neufs = MARQUE.split(bloc)
    cibles = [(i, ancien, mots[lg]) for i, m in enumerate(neufs) for neuf, (ancien, mots) in DERIVES.items() if neuf in m]
    source = bloc
    for neuf, (ancien, _) in DERIVES.items():
        source = source.replace(neuf, ancien)
    t = (tr or i18n.Traducteur(lg)).chercher(source) if cibles else None
    if t is None:
        return None
    parts = MARQUE.split(t)
    for i, ancien, (avant, apres) in cibles:
        if i and neufs[i - 1] not in parts:
            return None
        j = parts.index(neufs[i - 1]) + 1 if i else 0  # le morceau qui suit le même marqueur
        if len(re.findall(rf"\b{avant}\b", parts[j])) != 1:
            return None
        parts[j] = re.sub(rf"\b{avant}\b", apres, parts[j])
    return "".join(parts)


def manquantes(lg, blocs=("Top champ de bouées",)):
    """{texte français : traduction} des formes que la langue ne sait pas encore traduire, et de ceux des `blocs` du classement
    qui se dérivent (le badge des scripts, toujours ; avec --classement, les blocs manquants de la construction)."""
    tr = i18n.Traducteur(lg)
    toutes = [(phrase("fr", *f), phrase(lg, *f)) for f in formes()] + list(etiquettes(lg)) + [(s, deriver(lg, s, tr)) for s in blocs]
    return {s: t for s, t in toutes if t is not None and tr.chercher(s) is None}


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
    blocs = {lg: ["Top champ de bouées"] for lg in i18n.AUTRES}
    if "--classement" in sys.argv[1:]:
        os.environ["PORTOLEA_TRADUCTION_AUTO"] = "0"  # la construction ne lance pas elle-même de traduction
        for lg, r in traduire.etat().items():
            blocs[lg] += r["manquants"]
    for lg in i18n.AUTRES:
        m = manquantes(lg, blocs[lg])
        if ecrire and m:
            ajouter(lg, m)
        print(f"{lg} : {len(m)} formes {'ajoutées' if ecrire else 'à traduire'}")


if __name__ == "__main__":
    main()
