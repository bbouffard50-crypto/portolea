"""Points cardinaux abrégés des traductions : une longitude ou un secteur ouest du français (« O », « SO », « NO ») resté tel
quel dit l'inverse en allemand (O = Ost, l'est) et ne veut rien dire en anglais ni en polonais.

Usage : python3 etl/corriger_secteurs.py            mesure de.csv, pl.csv et en.csv, sans rien écrire
        python3 etl/corriger_secteurs.py de pl      corrige ces langues (une seule écriture par fichier, lignes non retriées)
        python3 etl/corriger_secteurs.py de --liste data/review/secteurs-de.csv   écrit aussi les lignes à trancher à la main

Pour chaque ligne de data/traductions/<lg>.csv, les coordonnées et les secteurs abrégés de la colonne `source` sont comparés
à ceux de `texte`, un par un et dans l'ordre. Un secteur du texte est juste s'il se lit, dans la langue, comme celui du
source (allemand : O, SO, NO pour l'est ou E, SE, NE ; W, SW, NW pour l'ouest) ; il est corrigé quand il est resté dans la
forme française du source, ou en polonais dans une notation maison (« P, PN-E, W, Z » où W est wschód, l'est) ; tout autre
écart laisse la ligne intacte et la range parmi les lignes à trancher. L'espagnol garde la notation française (O = oeste) :
rien à corriger. etl/traduire.py applique le même examen à chaque traduction neuve (défaut « secteurs »).
"""
import csv
import io
import os
import re
import sys
import tempfile
from collections import Counter
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
DOSSIER = RACINE / "data/traductions"
COLONNES = ["cle", "source", "texte", "date", "relu"]
LANGUES = ("de", "pl", "en")
EST = {"de": "O"}  # la lettre de l'est : « O » (Ost) en allemand, « E » ailleurs ; l'ouest s'écrit « W » partout

ROSE = "N-E|N-O|N-W|S-E|S-O|S-W|NNE|ENE|ESE|SSE|SSO|OSO|ONO|NNO|NNW|WNW|WSW|SSW|NE|SE|SO|NO|NW|SW|N|S|E|O|W"
SUITE = "Schwell|Wind|Sektor|Bora|Dünung|Brise|Böen|Sturm|going"  # « SW-Wind », « NO- und O-Sektoren », « NE-going flood »
POLONAIS = "P[NnDd]?-?[EWZ]|[NS]Z|P[NnDd]?|Z"  # notation polonaise maison : « PN-Z », « PdW », « Pd », « Z » (zachód, l'ouest)
ISOLE = r"(?:(?<=\b[dDlL][’'])|(?<![\w'’.°′″\"/-]))({})(?![\w'’/°º]|\.\w|-(?!(?:{})|\s))"
SECTEUR = re.compile(ISOLE.format(ROSE, SUITE))  # ni « A.N.O.Z », ni « E-Mail », ni « E/S », ni « O'Neil », ni « N° 1 » ; « d’O » compte
SECTEUR_PL = re.compile(ISOLE.format(f"{POLONAIS}|{ROSE}", SUITE))
COORDONNEE = re.compile(r"(\d{1,3}\s?°\s?(?:\d{1,2}(?:[.,]\d+)?\s?[′'’]\s?)?(?:\d{1,2}(?:[.,]\d+)?\s?[″\"”]\s?)?)([NSEOW])(?!\w)")
ENTRE = re.compile(  # ce qui sépare deux secteurs d'une même liste : « , », « et de », « à », « , de l’ » ; pas « au S de O Grove »
    r"(?:\s*,\s*(?:(?:et|ou|puis|voire)\s+)?|\s+(?:et|ou|à|puis|voire)\s+)(?:(?:de|du|au)\s+)?(?:[dl][’'])?|\s+", re.I)
SUITE_FR = r"(?:(?:de|du|au|le)\s+)?(?:[dl][’'])?$"
AVANT = re.compile(  # ce qui annonce un secteur : « houle de », « vents d’ », « vient du », « exposé au »
    r"\b(?:secteurs?|houles?|vents?|brises?|rafales|flot|jusant|courants?|orienté\w*|exposé\w*|ouvert\w*|abrité\w*|protégé\w*|"
    r"tourn\w+|vir\w+|souffl\w+|port\w+|ven\w+|vien\w+|vers|plein|quart|côté)\s+" + SUITE_FR, re.I)
AVANT_FAIBLE = re.compile(r"(?:\b(?:par|en|au|du|de|le)\s+|\b[dl][’']|\(\s*)" + SUITE_FR, re.I)  # « au NO », « de l’O », « (NE) »
INITIALE = re.compile(r"\.\s+[A-ZÀ-Þ]")  # « de W. E. B. Du Bois » : après une simple préposition, une lettre et un point font une initiale
SEUL = (re.compile(r"(?:^|⟧)\s*$"), re.compile(r"\s*(?:⟦|$)"))  # « SO⟦0⟧⟦1⟧16⟦2⟧ » : le secteur d'une prévision, seul dans sa case
NOM_PROPRE = re.compile(r"\s+[A-ZÀ-Þ][\wà-ÿ'’]")  # « O Grove », « O P'tit Barjau », « Man O War » : un nom, pas un secteur
PREPOSITION_PL = re.compile(r"(?:^|[.!?:;…·–—(„«]\s*|⟧\s*)$")  # « O ile… », « W zatoce… », « Z portu… » en tête de phrase
MOT_FR = re.compile(r"(?<![\w-])((?:nord|sud|ouest|(?<=[dl][’'])est|(?<=-)est)(?:-(?:nord|sud|ouest|est))*)(?![\w-])", re.I)
MOTS = {"de": r"\b(?:nord|nörd|süd|ost|öst|west)", "pl": r"\b(?:półno|połud|wsch|zach|płn|płd)", "en": r"\b(?:north|south|east|west)"}


def lire(abreviation, lg):
    """La direction (notation internationale) qu'un lecteur de la langue comprend, ou None : « SO » se lit SE en allemand
    et ne se lit pas en anglais ni en polonais."""
    abreviation = abreviation.replace("-", "")
    if "O" not in abreviation:
        return abreviation
    return abreviation.replace("O", "E") if lg in EST else None


def ecrire(direction, lg):
    return direction.replace("E", EST.get(lg, "E"))


def _francais(abreviation):
    return abreviation.replace("-", "").replace("O", "W")


def _autres_lectures(abreviation, lg):
    """Ce qu'une abréviation fautive a pu vouloir dire : le français resté tel quel (« SO » = sud-ouest) et, en polonais,
    la notation maison où « W » est wschód (l'est) et « Z » zachód (l'ouest) : « PN-W » se lit alors NE."""
    lues = {_francais(abreviation)} if "O" in abreviation else set()
    if lg == "pl" and (m := re.fullmatch(r"(P[NnDd]?|[NS])?-?([EWZ])?", abreviation)) and abreviation not in ("N", "S", "E"):
        nord_sud = {None: "", "N": "N", "S": "S"}.get(m.group(1), "S" if (m.group(1) or "")[1:].upper() == "D" else "N")
        lues |= {nord_sud + x for x in {None: [""], "E": ["E"], "Z": ["W"], "W": ["E", "W"]}[m.group(2)]}
    return lues


def _secteurs(texte, lg):
    """Les abréviations d'un texte hors coordonnées : [(début, fin, abréviation, est un secteur, n° de liste)]. Dans le
    source français (lg « fr »), un secteur ou une liste de secteurs suit un mot qui l'annonce (« houle de », « vents d’ »,
    « au ») ou tient seul dans sa case ; le reste (« Île O Fruits », « Man O War », « pontons O et N ») est un nom."""
    nu = COORDONNEE.sub(lambda m: " " * len(m.group()), texte)
    trouves = [(m.start(1), m.end(1), m.group(1)) for m in (SECTEUR_PL if lg == "pl" else SECTEUR).finditer(nu)]
    if lg == "pl":
        trouves = [(a, b, t) for a, b, t in trouves
                   if not (t in "OWZ" and re.match(r"\s+\w", nu[b:]) and PREPOSITION_PL.search(nu[:a]))]
    if lg != "fr":
        return [(a, b, t, True, 0) for a, b, t in trouves]
    lies = [ENTRE.fullmatch(nu, b, a2) is not None for (_, b, _), (a2, _, _) in zip(trouves, trouves[1:])]
    res, liste, annonce = [], 0, False
    for i, (a, b, t) in enumerate(trouves):
        if i == 0 or not lies[i - 1]:  # le premier d'une liste (ou un secteur seul) dit ce qu'elle est : « pontons O et N » sont des noms
            liste += i > 0
            fin = next((trouves[j][1] for j in range(i, len(trouves)) if j == len(lies) or not lies[j]), b)
            avant = nu[max(0, a - 40):a]
            annonce = bool(AVANT.search(avant) or (AVANT_FAIBLE.search(avant) and not (fin == b and len(t) == 1 and INITIALE.match(nu, b)))
                           or (SEUL[0].search(nu[:a]) and SEUL[1].match(nu, fin)))
        res.append((a, b, t, annonce and not NOM_PROPRE.match(nu, b), liste))  # « au S de O Grove » : S est un secteur, O un nom
    return res


def _mots(source):
    """Les directions écrites en toutes lettres dans le source : « nord-nord-est » → NNE."""
    return {"".join("W" if p == "ouest" else p[0].upper() for p in m.lower().split("-")) for m in MOT_FR.findall(source)}


def _suite(courte, longue):
    reste = iter(longue)
    return all(x in reste for x in courte)


def _a_trancher(source, texte, lg, ss, st):
    """Quand la comparaison terme à terme échoue : None si le texte reste l'image du source (mêmes secteurs dans chaque
    liste, ou une partie écrite en toutes lettres d'un côté), sinon l'écart."""
    s, t = [_francais(fr) for _, _, fr, _, _ in ss], [lire(x, lg) for _, _, x, _, _ in st]
    ecart = f"secteurs {' '.join(x for _, _, x, _, _ in st) or '(aucun)'} pour {' '.join(fr for _, _, fr, _, _ in ss) or '(aucun)'}"
    if None in t:
        return ecart
    if len(s) == len(t):
        listes = [liste for *_, liste in ss]
        juste = all(Counter(x for x, n in zip(s, listes) if n == k) == Counter(x for x, n in zip(t, listes) if n == k)
                    for k in set(listes))
    elif len(t) < len(s):
        juste = _suite(t, s) and re.search(MOTS[lg], texte, re.I)
    else:
        juste = _suite(s, t) and set((Counter(t) - Counter(s))) <= _mots(source)
    return None if juste else ecart


def examiner(source, texte, lg):
    """(texte corrigé, écarts) : le texte dont les hémisphères et les secteurs restés en français sont réécrits dans la
    langue, et les écarts que la comparaison ne sait pas trancher ([] si le texte est l'image du source)."""
    if lg not in LANGUES:
        return texte, []
    remplacements, ecarts = [], []
    cs, ct = list(COORDONNEE.finditer(source)), list(COORDONNEE.finditer(texte))
    if [_chiffres(m.group(1)) for m in cs] != [_chiffres(m.group(1)) for m in ct]:
        if any(m.group(2) == "O" for m in ct):
            ecarts.append("coordonnées « O » sans vis-à-vis dans le source")
    else:
        for s, t in zip(cs, ct):
            voulu, lu = s.group(2).replace("O", "W"), t.group(2)
            if lu == "O" and voulu == "W":
                remplacements.append((t.start(2), t.end(2), "W"))
            elif lire(lu, lg) != voulu:
                ecarts.append(f"coordonnée {t.group()} pour {s.group()}")
    ss, st = _secteurs(source, "fr"), _secteurs(texte, lg)
    if any(vrai for _, _, _, vrai, _ in ss) or any("O" in t for _, _, t, _, _ in st):
        terme_a_terme = len(ss) == len(st)
        secteurs = []
        for (_, _, fr, vrai, _), (a, b, t, _, _) in zip(ss, st) if terme_a_terme else ():
            if not vrai:
                terme_a_terme = t == fr
            elif lire(t, lg) != _francais(fr):
                terme_a_terme = _francais(fr) in _autres_lectures(t, lg)
                secteurs.append((a, b, ecrire(_francais(fr), lg)))
            if not terme_a_terme:
                break
        if terme_a_terme:
            remplacements += secteurs
        elif (ecart := _a_trancher(source, texte, lg, ss, st)):
            ecarts.append(ecart)
    if ecarts:
        return texte, ecarts
    for a, b, neuf in sorted(remplacements, reverse=True):
        texte = texte[:a] + neuf + texte[b:]
    return texte, []


def _chiffres(nombre):
    return re.sub(r"\D", "", nombre)


def lignes(lg):
    with (DOSSIER / f"{lg}.csv").open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def passer(lg):
    """(lignes du fichier, clés corrigées {clé : ancien texte}, lignes à trancher [(ligne, écarts)])."""
    toutes, corrigees, a_trancher = lignes(lg), {}, []
    for r in toutes:
        texte, ecarts = examiner(r["source"], r["texte"] or "", lg)
        if ecarts:
            a_trancher.append((r, ecarts))
        elif texte != r["texte"]:
            corrigees[r["cle"]] = r["texte"]
            r["texte"] = texte
    return toutes, corrigees, a_trancher


def enregistrer(lg, toutes):
    """Une seule écriture, atomique, dans l'ordre du fichier (i18n.ecrire le retrierait), fins de ligne CRLF."""
    cible = DOSSIER / f"{lg}.csv"
    tampon = io.StringIO(newline="")
    w = csv.DictWriter(tampon, fieldnames=COLONNES)
    w.writeheader()
    w.writerows(toutes)
    fd, provisoire = tempfile.mkstemp(dir=DOSSIER, prefix=f".{lg}-", suffix=".csv")
    with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
        f.write(tampon.getvalue())
    os.chmod(provisoire, cible.stat().st_mode & 0o777)
    os.replace(provisoire, cible)


def main():
    args = sys.argv[1:]
    liste = Path(args.pop(args.index("--liste") + 1)) if "--liste" in args else None
    if liste:
        args.remove("--liste")
    ecrit = [a for a in args if a in LANGUES]
    if len(ecrit) != len(args):
        sys.exit(f"Langues possibles : {' '.join(LANGUES)}")
    a_lister = []
    for lg in ecrit or LANGUES:
        toutes, corrigees, a_trancher = passer(lg)
        if ecrit and corrigees:
            enregistrer(lg, toutes)
        print(f"{lg} : {len(corrigees)} lignes {'corrigées' if ecrit else 'à corriger'}, {len(a_trancher)} à trancher")
        a_lister += [(lg, r, e) for r, e in a_trancher]
    if liste:
        with liste.open("w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["langue", "cle", "ecarts", "source", "texte"])
            w.writerows([lg, r["cle"], " ; ".join(e), r["source"], r["texte"]] for lg, r, e in a_lister)


if __name__ == "__main__":
    main()
