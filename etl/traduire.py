"""Traduction du site (D043, docs/I18N.md) : blocs manquants par langue, soumis par lots à `claude -p` (Haiku, abonnement, 0 €).

Usage : python3 etl/traduire.py                     état : par langue, pages publiées / omises, blocs à traduire
        python3 etl/traduire.py en                  traduit les blocs manquants en anglais (les plus partagés d'abord)
        python3 etl/traduire.py en de es pl --limite 20   au plus 20 lots par langue ; --lot 80 --mots 1500 : taille d'un lot
        python3 etl/traduire.py en --essai          affiche le premier lot sans rien appeler
        python3 etl/traduire.py en --modele sonnet  modèle (défaut : haiku)
        python3 etl/traduire.py --auto              lancé par site/build.py quand des blocs neufs attendent : toutes les
                                                    langues, puis reconstruction de dist/ (journal data/review/traduction-auto.log)

Le site est assemblé (site/build.py) : site/i18n.py relève, pour chaque langue, les blocs sans traduction et les pages omises.
Chaque bloc est un texte français avec des marqueurs ⟦n⟧ à la place des balises. Un lot est soumis avec le glossaire
nautique (data/traductions/glossaire.csv) et un schéma JSON de sortie ; chaque traduction est vérifiée par code (marqueurs,
nombres, adresses web, longueur, rien d'inchangé pour une phrase, longitudes et secteurs abrégés à l'image du source) puis
écrite dans data/traductions/<lg>.csv. Les refus vont
dans data/review/traductions-defauts.csv et seront représentés au prochain passage. Le script est idempotent : il ne retraduit
jamais un bloc présent dans le CSV ; un texte source modifié a une autre empreinte et redevient « à traduire ».
"""
import csv
import json
import os
import re
import subprocess
import sys
import time
from collections import Counter
from datetime import date
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "site"))
sys.path.insert(0, str(RACINE / "etl"))
import corriger_secteurs  # noqa: E402
import i18n  # noqa: E402
from completer_ia import lire_reponse, trouver_cli  # noqa: E402

GLOSSAIRE = RACINE / "data/traductions/glossaire.csv"
DEFAUTS = i18n.DEFAUTS
VERROU = RACINE / "data/review/traduction-auto.verrou"  # une seule traduction automatique à la fois
ECHECS_MAX = 3  # appels ratés d'affilée : Claude ne répond pas (bac à sable, hors ligne), inutile d'insister
ECRITES = 0  # traductions écrites par ce processus (la traduction automatique reconstruit le site s'il y en a)
LANGUE = {"en": "anglais", "de": "allemand", "es": "espagnol", "pl": "polonais"}
ROSE = {"en": "N, NE, E, SE, S, SW, W, NW", "de": "N, NO, O, SO, S, SW, W, NW", "es": "N, NE, E, SE, S, SO, O, NO",
        "pl": "N, NE, E, SE, S, SW, W, NW"}  # la rose française N, NE, E, SE, S, SO, O, NO dans chaque langue
TAILLE_LOT, MOTS_LOT, DELAI = 80, 1500, 600  # blocs et mots par lot, délai d'un appel (s)
SCHEMA = {"type": "object", "required": ["traductions"],
          "properties": {"traductions": {"type": "array", "items": {
              "type": "object", "required": ["i", "texte"],
              "properties": {"i": {"type": "integer"}, "texte": {"type": "string"}}}}}}
SYSTEME = """Tu es le traducteur de Portolea, guide nautique DU_BASSIN pour les marins. Tu traduis du français vers le {langue}
des blocs de texte d'un site web (titres, phrases, libellés, questions-réponses). Réponds uniquement par le JSON demandé.

Règles :
- Traduis fidèlement, dans un {langue} naturel de guide nautique, au registre d'un guide qui s'adresse au lecteur ; un libellé
  court reste court, un titre reste un titre, une phrase reste une phrase.
- Les marqueurs ⟦0⟧, ⟦1⟧… remplacent des balises : garde chacun exactement une fois, autour des mêmes mots ; n'en ajoute ni n'en
  retire. Les paires ⟦n⟧…⟦n+1⟧ encadrent souvent un lien : garde le même texte entre elles.
- Ne traduis pas les noms propres : baies, îles, marinas, entreprises, personnes, Portolea, « Portolea score ». Les pays et grandes
  îles prennent leur nom usuel en {langue} (Grenade → {exemple}).
- Garde tous les nombres, unités, prix, canaux VHF, téléphones, adresses web et e-mails ; adapte seulement la ponctuation des
  nombres à la langue. « m » reste le mètre, « M » le mille nautique, « nd » devient l'abréviation locale du nœud.
- Points cardinaux abrégés : en français « O » est l'ouest. La rose N, NE, E, SE, S, SO, O, NO s'écrit en {langue}, dans le même
  ordre : {rose}. Une longitude ouest « 61°05,00′ O » s'écrit « 61°05,00′ {ouest} ». Garde chaque liste de secteurs entière et
  dans son ordre, sans la résumer ni la mettre en toutes lettres.
- Garde la syntaxe Markdown ou les symboles (·, —, ›) tels quels s'il y en a.
- Glossaire (français → {langue}) :
{glossaire}
""".replace("DU_BASSIN", i18n.bassin.courant()["complement"]["fr"]["de"])


def glossaire(lg):
    if not GLOSSAIRE.exists():
        return ""
    with GLOSSAIRE.open(encoding="utf-8", newline="") as f:
        return "\n".join(f"- {r['fr']} → {r[lg]}" for r in csv.DictReader(f) if r.get(lg))


def consigne(lg):
    exemple = {"en": "Grenada", "de": "Grenada", "es": "Granada", "pl": "Grenada"}[lg]
    return SYSTEME.format(langue=LANGUE[lg], exemple=exemple, glossaire=glossaire(lg), rose=ROSE[lg], ouest=ROSE[lg].split(", ")[6])


def commande(cli, lg, modele):
    return [cli, "-p", "--output-format", "json", "--json-schema", json.dumps(SCHEMA), "--model", modele, "--max-turns", "2",
            "--no-session-persistence", "--setting-sources", "", "--strict-mcp-config", "--tools", "",
            "--append-system-prompt", consigne(lg)]


def prompt(lot):
    return "Traduis chaque bloc (clé i) :\n" + json.dumps([{"i": i, "texte": t} for i, t in enumerate(lot)], ensure_ascii=False, indent=0)


def appeler(cli, lg, lot, modele):
    env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT")}
    r = subprocess.run(commande(cli, lg, modele), input=prompt(lot), capture_output=True, text=True, env=env, cwd=RACINE, timeout=DELAI)
    if r.returncode != 0 and not r.stdout.strip():
        raise RuntimeError((r.stderr or "").strip()[-400:] or f"code {r.returncode}")
    reponse = lire_reponse(r.stdout)
    return {t["i"]: t["texte"] for t in reponse.get("traductions", []) if isinstance(t, dict) and "texte" in t}


# ---- Vérification ----
NOMBRES = re.compile(r"\d+")
UNITE_H = r"(?:h|heures?|hours?|horas?|godz\.?|Uhr|Stunden?)"
HEURES = re.compile(  # 8 h 30, 17 heures, 24 hours, 8:30, 8 a.m., noon, « de 8 à 17 heures » (le 8 nu)
    rf"\b\d{{1,2}}(?:\s?{UNITE_H}(?:\s?\d{{2}})?(?!\w)|:\d{{2}}|\s?(?:a\.?m\.?|p\.?m\.?|noon)(?!\w)"
    rf"|(?=\s?(?:à|–|—|-|to|a|bis|do|y|und|et)\s?\d{{1,2}}\s?(?:{UNITE_H}|:\d{{2}}|a\.?m|p\.?m|noon)))", re.I)
MILLIERS = re.compile(r"(?<!\d{4})(?<=\d)[ ,.\u202f\u00a0](?=\d{3}\b)")  # 1 102 / 1,102 / 1.102 -> 1102 ; « 1820 338 » reste deux nombres
ADRESSES = re.compile(r"https?://\S+|[\w.+-]+@[\w-]+\.[\w.]+")
MOTS_FR = re.compile(r"\b(le|la|les|des|une|est|sont|pour|dans|sur|avec|vous|nous|pas|que|qui|ou|et)\b", re.I)
ROMAIN = re.compile(r"\b[IVXL]+(?:er|e|è)?\b")  # « XIXe siècle » : la traduction peut l'écrire en chiffres
SIECLE = re.compile(r"\b([IVXL]+)(?:er|e|è)\b")
VALEUR_ROMAINE = {"I": 1, "V": 5, "X": 10, "L": 50}
PREMIER = re.compile(r"\b1(?:er|re|ère)\b")  # « 1er arrivé » → « first come »
H24 = re.compile(r"\b24\s?/\s?7\b")  # « 24 h/24 » → « 24/7 »
PARITE = re.compile(r"\b1\s?:\s?1\b")  # « à parité avec l'USD » → « im Kurs 1:1 zum USD »
H24_SOURCE = re.compile(r"\b24\s?h(?:eures)?\s?(?:/|sur)\s?24\b")  # « 24 h/24 » → « całodobowo », « rund um die Uhr »
PAIRE = re.compile(r"⟦(\d+)⟧([^⟦]+)⟦(\d+)⟧")
BORDS = re.compile(r"^((?:⟦\d+⟧\s*)*)(.*?)((?:\s*⟦\d+⟧)*)$", re.S)  # marqueurs de tête, cœur, marqueurs de queue


def nombres(texte):
    """Les nombres d'un texte, sans les heures (8 h 30 → 8:30 a.m.) ; un ensemble : « 2 ports, dont 2 » → « 2 harbours, both »."""
    return set(NOMBRES.findall(HEURES.sub(" ", MILLIERS.sub("", texte))))


def siecles(texte):
    """Les siècles en chiffres romains, en nombres : « XVIe » → « 16 »."""
    vus = set()
    for chiffres in SIECLE.findall(texte):
        v = [VALEUR_ROMAINE[c] for c in chiffres]
        vus.add(str(sum(-x if x < y else x for x, y in zip(v, v[1:] + [0]))))
    return vus


def nombres_concordent(source, texte):
    """Chaque nombre d'un côté se retrouve de l'autre, sous une forme ou une autre : une heure écrite autrement (« 72 heures »
    → « 72 godzin », « de 8 h à 17 h » → « od 8 do 17 »), un siècle romain en chiffres, « 1er » en lettres, « 24/7 », une
    décennie abrégée (« années 1970 » → « lata 70. »), « 24 h/24 » en lettres, « à parité » en « 1:1 ». Un nombre absent de l'autre côté reste un défaut."""
    texte = H24.sub("24", PARITE.sub(" ", texte) if "parité" in source else texte)
    tous_s = set(NOMBRES.findall(MILLIERS.sub("", source))) | siecles(source)
    tous_t = set(NOMBRES.findall(MILLIERS.sub("", texte)))
    decennie = lambda n, autres: len(n) == 4 and n.endswith("0") and n[2:] in autres
    return (all(n in tous_t or decennie(n, tous_t) for n in nombres(H24_SOURCE.sub(" ", PREMIER.sub(" ", source))))
            and all(n in tous_s or any(decennie(a, {n}) for a in tous_s) for n in nombres(texte)))


def adresses(texte):
    return {a.rstrip(")]:,.;»") for a in ADRESSES.findall(texte)}


def reparer(source, texte):
    """Remet les marqueurs de bord du source (⟦0⟧ en tête, ⟦n⟧ en queue) qu'une traduction a perdus ou déplacés ;
    sans effet quand le source a des marqueurs au milieu."""
    texte = re.sub(r"</?\d+>", "", texte)  # « <0>…</1> » : fausses balises que le modèle invente autour des marqueurs
    tete, coeur, queue = BORDS.match(source).groups()
    if (tete or queue) and not i18n.MARQUEUR.search(coeur):
        return tete + i18n.MARQUEUR.sub("", texte).strip() + queue
    for a, dedans, b in PAIRE.findall(source):  # « ⟦0⟧+596 596 74 83 83⟦1⟧ » : le contenu gardé tel quel, les marqueurs perdus
        if int(b) == int(a) + 1 and dedans.strip() and f"⟦{a}⟧" not in texte and f"⟦{b}⟧" not in texte and texte.count(dedans) == 1:
            texte = texte.replace(dedans, f"⟦{a}⟧{dedans}⟦{b}⟧")
    return texte


def defauts(source, texte, lg=None):
    """Les défauts d'une traduction : [] si elle est recevable. Avec la langue, les longitudes et les secteurs abrégés
    doivent être l'image de ceux du source (etl/corriger_secteurs.py) : « O » resté tel quel dit l'est en allemand."""
    d = []
    if not texte or not texte.strip():
        return ["vide"]
    if Counter(i18n.MARQUEUR.findall(source)) != Counter(i18n.MARQUEUR.findall(texte)):
        d.append("marqueurs")
    nu = i18n.MARQUEUR.sub(" ", source)  # les chiffres des marqueurs ne comptent pas
    if not nombres_concordent(nu, i18n.MARQUEUR.sub(" ", texte)):
        d.append("nombres")
    if adresses(source) != adresses(texte):
        d.append("adresses")
    if texte.count("<") > source.count("<") or texte.count(">") > source.count(">"):
        d.append("balise")
    if len(source) >= 30 and not 0.4 <= len(texte) / len(source) <= 2.5:
        d.append("longueur")
    mots = i18n.MARQUEUR.sub(" ", source).split()
    nom_propre = sum(m[:1].isupper() for m in mots) * 2 >= len(mots)  # « Le Fruit de la Patience » : un nom, pas une phrase
    titre = len(mots) <= 8 and not re.search(r"[.!?;]", source) and sum(m[:1].isupper() for m in mots) >= 2  # « Auberge de la Roche d'Or »
    if len(mots) >= 5 and " ".join(texte.split()) == " ".join(source.split()) and MOTS_FR.search(source) and not (nom_propre or titre):
        d.append("inchangé")
    if lg and corriger_secteurs.examiner(source, texte, lg) != (texte, []):
        d.append("secteurs")
    return d


def ecrire_defauts(lg, lignes):
    DEFAUTS.parent.mkdir(parents=True, exist_ok=True)
    neuf = not DEFAUTS.exists()
    with DEFAUTS.open("a", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        if neuf:
            w.writerow(["langue", "source", "texte", "defauts", "date"])
        for source, texte, d in lignes:
            w.writerow([lg, source, texte, ";".join(d), date.today().isoformat()])


# ---- Pilotage ----

def etat():
    import build
    build.assembler()
    return i18n.RAPPORT


def lots(manquants, taille, mots_max=MOTS_LOT):
    """Les blocs manquants, les plus partagés d'abord (ils débloquent le plus de pages), par lots d'au plus `taille` blocs
    et `mots_max` mots."""
    ordre = sorted(manquants, key=lambda s: (-manquants[s]["n"], s))
    res, lot, mots = [], [], 0
    for s in ordre:
        n = len(s.split())
        if lot and (len(lot) >= taille or mots + n > mots_max):
            res.append(lot)
            lot, mots = [], 0
        lot.append(s)
        mots += n
    return res + ([lot] if lot else [])


def quota_epuise(err):
    """« You've hit your session limit · resets 6:40pm » : inutile d'insister, le passage s'arrête et reprendra plus tard."""
    return "limit" in str(err).lower() and "reset" in str(err).lower()


def option(nom, defaut):
    return sys.argv[sys.argv.index(nom) + 1] if nom in sys.argv else defaut


def traduire_langue(cli, lg, manquants, modele, taille, mots, limite=0):
    """Soumet les blocs manquants d'une langue par lots, contrôle chaque réponse, écrit les bonnes et consigne les refus.
    S'arrête (SystemExit) sur quota épuisé ou après ECHECS_MAX appels ratés d'affilée."""
    global ECRITES
    serie = lots(manquants, taille, mots)
    if limite:
        serie = serie[:limite]
    acceptees, refusees, echecs = 0, 0, 0
    for n, lot in enumerate(serie, 1):
        try:
            reponses = appeler(cli, lg, lot, modele)
        except (RuntimeError, subprocess.TimeoutExpired, ValueError) as err:
            if quota_epuise(err):
                sys.exit(f"{lg} lot {n}/{len(serie)} : quota de l'abonnement épuisé ({str(err)[:120]}). "
                         f"{acceptees} traductions écrites ; relancer après la réinitialisation.")
            print(f"{lg} lot {n}/{len(serie)} : échec ({str(err)[:120]})")
            echecs += 1
            if echecs >= ECHECS_MAX:
                sys.exit(f"{lg} : {echecs} appels ratés d'affilée, Claude ne répond pas. {acceptees} traductions écrites.")
            continue
        echecs = 0
        bonnes, mauvaises = {}, []
        for i, source in enumerate(lot):
            texte = reparer(source, (reponses.get(i) or "").strip())
            texte = corriger_secteurs.examiner(source, texte, lg)[0]  # « 2°17,05′ O », « SO, O, NO » recopiés : réécrits dans la langue
            d = defauts(source, texte, lg)
            (bonnes.__setitem__(source, texte) if not d else mauvaises.append((source, texte, d)))
        if bonnes:
            i18n.ecrire(lg, bonnes)
            ECRITES += len(bonnes)
        if mauvaises:
            ecrire_defauts(lg, mauvaises)
        acceptees, refusees = acceptees + len(bonnes), refusees + len(mauvaises)
        print(f"{lg} lot {n}/{len(serie)} : {len(bonnes)} acceptées, {len(mauvaises)} refusées")
    print(f"{lg} : {acceptees} traductions écrites, {refusees} refusées (data/review/traductions-defauts.csv)")


def verrouiller():
    """Le fichier verrou (flock), ou None si une autre traduction écrit déjà les CSV. Pris par --auto comme par l'appel
    manuel : deux traductions à la fois ont corrompu de.csv le 02/12/2026. Garder la valeur rendue tant qu'on écrit."""
    import fcntl
    verrou = VERROU.open("w")
    try:
        fcntl.flock(verrou, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        verrou.close()
        return None
    return verrou


def auto(modele, taille, mots):
    """Traduction automatique (D043), lancée en arrière-plan par site/build.py quand des blocs neufs attendent : traduit dans
    toutes les langues ce qu'aucun passage n'a refusé, recommence si le site a changé entre-temps (3 tours au plus), puis
    reconstruit dist/ s'il y a du nouveau. Une seule à la fois (verrou) ; quota épuisé ou Claude injoignable : arrêt."""
    import build
    global ECRITES
    ECRITES = 0
    verrou = verrouiller()
    if verrou is None:
        return print("Une traduction automatique est déjà en cours.")
    print(time.strftime("%d/%m/%Y %H:%M"), "traduction automatique")
    cli = trouver_cli()
    if not cli:
        return print("Claude Code introuvable : rien n'est traduit.")
    try:
        for _ in range(3):
            build.assembler()
            attente = {lg: m for lg, m in i18n.en_attente(i18n.RAPPORT).items() if m}
            if not attente:
                break
            avant = ECRITES
            for lg, manquants in attente.items():
                traduire_langue(cli, lg, manquants, modele, taille, mots)
            if ECRITES == avant:
                break
    except SystemExit as arret:
        print(arret)
    if ECRITES:
        build.ecrire(build.assembler())
        print(time.strftime("%d/%m/%Y %H:%M"), f"site reconstruit avec {ECRITES} traductions de plus")


def main():
    langues = [a for a in sys.argv[1:] if a in i18n.AUTRES]
    essai, modele = "--essai" in sys.argv, option("--modele", "haiku")
    limite, taille, mots = int(option("--limite", 0)), int(option("--lot", TAILLE_LOT)), int(option("--mots", MOTS_LOT))
    if "--auto" in sys.argv:
        return auto(modele, taille, mots)
    rapport = etat()
    for lg in i18n.AUTRES:
        r = rapport[lg]
        print(f"{lg} : {r['publiees']} pages publiées (dont {len(r['partielles'])} avec quelques blocs en français), "
              f"{len(r['omises'])} omises, {len(r['manquants'])} blocs à traduire "
              f"({sum(len(s.split()) for s in r['manquants'])} mots)")
    if not langues:
        return
    cli = None if essai else trouver_cli()
    if not essai and not cli:
        sys.exit("Claude Code introuvable : installer le CLI `claude` (ou l'application de bureau Claude) et s'y connecter.")
    verrou = None if essai else verrouiller()
    if not essai and verrou is None:
        sys.exit("Une autre traduction écrit déjà les fichiers de traduction : réessayer quand elle aura fini.")
    for lg in langues:
        if essai:
            serie = lots(rapport[lg]["manquants"], taille, mots)
            print(f"\n--- {lg} : {len(serie)} lots ; premier lot ---\n{consigne(lg)}\n{prompt(serie[0]) if serie else '(rien)'}")
            continue
        traduire_langue(cli, lg, rapport[lg]["manquants"], modele, taille, mots, limite)


if __name__ == "__main__":
    main()
