"""Agent de complétion des fiches de mouillage (D033) : data/review/attributs-ia.csv.

Usage : python3 etl/completer_ia.py                    Martinique (MQ), champs vides seulement
        python3 etl/completer_ia.py GP VC GD           d'autres pays (codes ISO des zones) ; « tous » pour tous
        python3 etl/completer_ia.py --lieu "Anse Noire"  un seul mouillage (bout de nom ou clé)
        python3 etl/completer_ia.py --limite 5         s'arrêter après 5 mouillages interrogés
        python3 etl/completer_ia.py --pauvres 5        seulement les fiches ayant moins de 5 propositions appuyées par une page
                                                       (rattrapage : WebSearch et Haiku sur tout, puis Chrome sur les fiches pauvres)
        python3 etl/completer_ia.py --sans-navigateur  recherche par WebSearch/WebFetch plutôt que par votre Chrome
        python3 etl/completer_ia.py --facebook         cherche aussi dans les groupes Facebook listés (data/raw/facebook/groupes.txt)
        python3 etl/completer_ia.py --sans-reseau      connaissances du modèle seules, sans recherche web
        python3 etl/completer_ia.py --essai            affiche le dossier du premier mouillage sans rien appeler
        python3 etl/completer_ia.py --relancer         ignore le cache
        python3 etl/completer_ia.py --modele sonnet    modèle (défaut : haiku, aussi bon que sonnet sur l'essai, 3 fois moins de jetons)
        python3 etl/completer_ia.py tous --ports       les ports et marinas (grille D052) : data/review/attributs-ports-ia.csv,
                                                       acceptées dans data/review/attributs-ports.csv (colonnes du fondateur, D057)

Pour chaque mouillage : un dossier (nom, zone, position, faits connus, passage des guides, champs vides avec leurs valeurs
permises) est soumis à Claude Code en ligne de commande (`claude -p`, abonnement du fondateur, aucune clé API), qui cherche
sur le web par le Chrome du fondateur (extension Claude in Chrome, `--chrome` : une vraie session de navigation, que les sites
ne prennent pas pour un robot ; Chrome doit être ouvert) ou, avec --sans-navigateur, par WebSearch et WebFetch, puis dans ses
connaissances, et répond par un JSON contraint. Les propositions sont vérifiées
(champ attendu, valeur permise, texte court, nombre pour un prix ou un tirant d'eau) puis écrites dans le CSV avec confiance
(haute / moyenne / faible), source (web + URL, ou connaissance), justification courte et date.
La fiche les lit après les faits du web (attributs_mouillage.ia, attributs) : elles ne comblent que les trous, un fait du web
(source ouverte) passe avant elles, elles s'affichent « à confirmer » tant que le fondateur ne les a pas relues, et une proposition
« faible » attend la relecture (relu = oui pour la montrer, non pour l'écarter).
Cache : data/raw/ia/<fiche>.json (empreinte du dossier → réponse) ; le script est idempotent (il remplace ses lignes par lieu
et garde la colonne relu). Depuis le 25/11/2026 (décision du fondateur), chaque passage accepte ses propositions sans
relecture (attributs_mouillages.accepter_tout) ; une ligne écartée (relu = non) le reste. Aucune phrase ni photo d'un site n'est conservée.
--facebook (D034, décision du fondateur, qui porte le risque : accès automatisé contraire aux conditions de Facebook, compte
suspendable) : l'agent cherche aussi le nom du mouillage dans les groupes dont le fondateur est membre, listés une URL par ligne
dans data/raw/facebook/groupes.txt (hors Git), par le Chrome connecté ; valeurs de critères seulement, jamais un texte, un nom
ni un pseudonyme ; collecte unique avant le lancement, comme les avis tiers (D028).
"""
import csv
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from collections import Counter
from datetime import date
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "site"))
import attributs_mouillage as am  # noqa: E402
import attributs_port as ap  # noqa: E402
import donnees  # noqa: E402
import fiche_auto  # noqa: E402
import referentiel  # noqa: E402

CACHE = RACINE / "data/raw/ia"
SORTIE = am.IA
SORTIE_PORT = RACINE / "data/review/attributs-ports-ia.csv"  # même format ; acceptées dans attributs-ports.csv (D057)
COLONNES = ["lieu", "champ", "valeur", "confiance", "source", "url", "justification", "date", "relu"]
CONFIANCES = ("haute", "moyenne", "faible")
SOURCES = ("web", "facebook", "connaissance")
GROUPES = RACINE / "data/raw/facebook/groupes.txt"  # une URL de groupe par ligne, # pour un commentaire (hors Git)
EXCLUS = {"tenue_experience", "nuit"} | set(referentiel.CALCULES)  # constaté sur place, ou calculé depuis les faits
NUMERIQUES = ("prix_montant", "tirant_max", "longueur_max", "places", "places_visiteurs", "tirant_entree", "tirant_poste", "aeroport_min")
NOMBRE = re.compile(r"^\d+([.,]\d+)?$")
PLAGE = re.compile(r"^(\d+(?:[.,]\d+)?)(?:\s*(?:–|-|à)\s*(\d+(?:[.,]\d+)?))?\s*m?$")  # profondeur : « 3 », « 3–8 »
INTERNE = re.compile(r"\s*[,(]?\s*(?:selon|d['’]après) le dossier\)?", re.I)  # le mot de la consigne ne s'affiche pas
# D028, D036 : une valeur ne nomme pas sa source (« selon Noonsite », « (Navily) ») ; ce qui en reste après réécriture est écarté.
_S = r"(?:Navily|Noonsite|Boatcible|Sandee|Imray)"
SANS_SOURCE = [(rf"\(info {_S} (\d{{4}})\)", r"(\1)"), (rf"\({_S}, ([^)]*)\)", r"(\1)"),
               (rf"\(fiche {_S} ancienne, ([^)]*)\)", r"(information ancienne, \1)"), (rf", selon une fiche {_S} \(ancienne\)", " (information ancienne)"),
               (rf"\(selon {_S}\)", ""), (rf"\s*\((?:fiche )?{_S}\)", ""), (rf"\s*;\s*tarifs {_S} divergents", " ; tarifs divergents selon les sources"),
               (rf"\({_S} : ([^)]*)\)", r"(\1 selon une autre source)"), (rf"\({_S} indique aussi ([^)]*)\)", r"(\1 aussi signalé)"),
               (rf" sur {_S} \(", " ("), (rf",? selon (?:un blog )?{_S}", ""), (rf" décrite par un blog {_S}", ""), (rf" (?:sur|par) {_S}", ""),
               (rf"{_S} signale des", "Signalement de")]
SOURCE_CITEE = re.compile(referentiel.SOURCES_CITEES, re.I)


def sans_source(valeur):
    """La valeur sans le nom de sa source ; '' si un nom reste."""
    for motif, par in SANS_SOURCE:
        valeur = re.sub(motif, par, valeur)
    valeur = re.sub(r"\s+([,.)])", r"\1", re.sub(r"\s{2,}", " ", valeur)).strip()
    return "" if SOURCE_CITEE.search(valeur) else valeur
LONGUEUR_TEXTE, LONGUEUR_JUSTIFICATION = 120, 160
TOURS, TOURS_NAVIGATEUR, TOURS_FACEBOOK, PAUSE, DELAI = 20, 40, 12, 2.0, 900  # tours par appel (web, Chrome, + Facebook), pause, délai
BUNDLE = Path.home() / "Library/Application Support/Claude/claude-code"  # le CLI livré avec l'application de bureau

DU_BASSIN = donnees.DU_BASSIN  # le complément de nom du bassin (D101)
SYSTEME = """Tu es le documentaliste nautique de Portolea, guide collaboratif des mouillages DU_BASSIN.
On te donne le dossier d'un mouillage : ce que les guides en disent déjà (« connu », « guide ») et la liste des champs vides
(« manquants »), chacun avec ses valeurs permises. Propose une valeur pour chaque champ vide que tu peux renseigner avec une
bonne probabilité, d'après tes recherches sur le web (sites officiels, capitaineries et gestionnaires de bouées, arrêtés,
OpenStreetMap, Wikipédia, forums et guides nautiques en ligne, avis de plaisanciers) et d'après tes connaissances.
Règles :
- Ne propose que des champs listés dans « manquants », avec exactement une valeur permise (plusieurs séparées par « ; » pour
  un champ « multi ») ; pour un champ texte, 120 caractères au plus, des faits (chiffres, noms de lieux, règles), sans jamais
  nommer le site, le guide ou l'application d'où ils viennent (l'adresse va dans « url »).
- Ne contredis jamais « connu » ni « guide » ; sers-t'en pour situer le lieu et lever les homonymes.
- N'invente rien : un champ dont tu ne sais rien reste absent. confiance : « haute » (source fiable trouvée ou fait notoire),
  « moyenne » (recoupement partiel ou souvenir précis), « faible » (déduction plausible).
- source : « web » quand une page te l'a appris (son URL dans url), « facebook » pour un groupe Facebook (URL de la recherche dans
  le groupe), « connaissance » sinon (url vide).
- justification : une phrase courte (160 caractères au plus), en français, des faits en tes mots ; jamais une phrase copiée
  d'un site, jamais un nom de personne ni de pseudonyme ; un prix sans date connue le dit.
- Cherche en français et en anglais ; 6 recherches au plus, 4 pages lues au plus.
Réponds uniquement par le JSON demandé.""".replace("DU_BASSIN", DU_BASSIN)
SYSTEME_PORT = (SYSTEME.replace(f"des mouillages {DU_BASSIN}", f"des mouillages, ports et marinas {DU_BASSIN}")
                .replace("le dossier d'un mouillage", "le dossier d'un port ou d'une marina")
                .replace("capitaineries et gestionnaires de bouées, arrêtés", "capitainerie, tarifs publiés, plans du port, autorités portuaires"))
RECHERCHE = """
Avant de répondre, cherche sur le web : au moins deux recherches (le nom du mouillage avec son île, en français puis en anglais ;
« anchorage », « mouillage », « bouées », « arrêté » selon les champs vides), et lis les pages utiles. Préfère une valeur appuyée
par une page (source « web ») à un souvenir."""
RECHERCHE_PORT = (RECHERCHE.replace("le nom du mouillage avec son île", "le nom du port avec son île")
                  .replace("« anchorage », « mouillage », « bouées », « arrêté »", "« marina », « port », « tarifs », « capitainerie », « dockage »"))
NAVIGATEUR = """
Tu cherches avec le navigateur Chrome du fondateur (outils claude-in-chrome) : ouvre un onglet (tabs_create_mcp), va sur un
moteur de recherche (navigate), lis les résultats et les pages avec get_page_text ou find, jamais de capture d'écran ni de
clic inutile ; 3 recherches et 4 pages au plus ; ferme ton onglet à la fin (tabs_close_mcp). Si la lecture d'une page est
refusée (site non autorisé dans l'extension), n'insiste pas : les extraits des résultats de recherche suffisent, ou essaie un
autre site. Si une page demande de prouver que tu n'es pas un robot, passe à une autre page : tu ne résous pas ces contrôles."""
FACEBOOK = """
Le fondateur est membre de groupes Facebook de plaisanciers ; son Chrome y est connecté. Après tes recherches web, cherche le nom
du mouillage dans ces groupes : pour chaque URL ci-dessous, ouvre <URL>/search/?q=<nom du mouillage> et lis les résultats avec
get_page_text (une lecture par groupe, 3 groupes au plus, pas de défilement ni de clic sur un message ; les messages sont
tronqués et la recherche de Facebook est approximative : si aucun extrait ne cite le mouillage, abandonne ce groupe). Ne retiens que des faits
récurrents (fond, profondeur, bouées, prix, roulis, vols, affluence) ; source « facebook », url = l'adresse de la recherche dans
le groupe, confiance « moyenne » au plus, « haute » seulement si deux groupes ou une page web le confirment. Jamais un nom, un
pseudonyme, une date de message ni une phrase d'un membre dans la justification.
Groupes :
"""

SCHEMA = {"type": "object", "additionalProperties": False, "required": ["propositions"], "properties": {
    "propositions": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                                                "required": ["champ", "valeur", "confiance", "source", "justification"],
                                                "properties": {"champ": {"type": "string"}, "valeur": {"type": "string"},
                                                               "confiance": {"type": "string", "enum": list(CONFIANCES)},
                                                               "source": {"type": "string", "enum": list(SOURCES)},
                                                               "url": {"type": "string"}, "justification": {"type": "string"}}}},
    "remarque": {"type": "string"}}}


# ---- Champs et dossier ----

def champs_cibles():
    """[(champ, libellé, genre, [(valeur, libellé)])] que l'agent peut remplir : faits, critères à saisir, services « Autour »."""
    o = [(c, libelle, genre, list(valeurs)) for c, libelle, genre, valeurs in referentiel.FAITS if c not in EXCLUS]
    o += [(c, libelle, "choix", [(v, t) for v, t, _ in valeurs]) for c, libelle, _, calcule, valeurs in referentiel.CRITERES if not calcule]
    o += [(f"svc_{s}", referentiel.LIBELLE_SERVICE[s], "choix", list(referentiel.PRESENCE)) for s in referentiel.SERVICES]
    return o


def champs_cibles_port():
    """Les mêmes, pour la grille du port (D052) : faits, critères à saisir, services et leur tarif au ponton."""
    o = [(c, libelle, genre, list(valeurs)) for c, libelle, genre, valeurs in referentiel.FAITS_PORT]
    o += [(c, libelle, "choix", [(v, t) for v, t, _ in valeurs]) for c, libelle, _, calcule, valeurs in referentiel.CRITERES_PORT if not calcule]
    for s in referentiel.SERVICES_PORT:
        o.append((f"svc_{s}", referentiel.LIBELLE_SERVICE[s], "choix", list(referentiel.PRESENCE)))
        if s in referentiel.SERVICES_PONTON:
            o.append((f"svc_{s}_tarif", f"{referentiel.LIBELLE_SERVICE[s]} : tarif", "choix", list(referentiel.TARIF_PONTON)))
    return o


CIBLES = {c: (libelle, genre, valeurs) for c, libelle, genre, valeurs in champs_cibles()}
CIBLES_PORT = {c: (libelle, genre, valeurs) for c, libelle, genre, valeurs in champs_cibles_port()}


def libelle(champ, valeur, cibles=CIBLES):
    """La valeur d'un champ connu, lisible : « sable ; herbier (Nature du fond) »."""
    if champ not in cibles:
        return valeur
    titre, _, valeurs = cibles[champ]
    noms = dict(valeurs)
    texte = " ; ".join(noms.get(v, v) for v in str(valeur).split(";") if v)
    return f"{texte} ({titre})"


def dossier(nom, zone, lieu, passage, a, cibles=CIBLES):
    """Ce que l'agent reçoit : position, faits connus, passage des guides, champs vides avec leurs valeurs permises."""
    connu = {k: libelle(k, v, cibles) for k, v in a.items() if not k.startswith("_") and v}
    guide = []
    if passage:
        guide.append(passage.get("titre", ""))
        guide += [f"{titre} : {am.nettoyer(texte)}" for titre, texte in passage.get("colonnes", []) if texte]
    manquants, services = [], {}
    for champ, (titre, genre, valeurs) in cibles.items():
        if champ in a:
            continue
        if champ.startswith("svc_") and not champ.endswith("_tarif"):
            services[champ] = titre
            continue
        m = {"champ": champ, "libelle": titre, "genre": genre}
        if genre == "texte":
            m["texte"] = f"libre, {LONGUEUR_TEXTE} caractères au plus" + (", un nombre" if champ in NUMERIQUES else ", un nombre ou une plage en mètres (ex. 3–8), sans commentaire" if champ == "profondeur" else "")
        else:
            m["valeurs"] = {v: t for v, t in valeurs}
        manquants.append(m)
    o = {"nom": nom, "zone": zone, "position_wgs84": f"{lieu['lat']:.4f}, {lieu['lon']:.4f}", "connu": connu, "guide": guide,
         "manquants": manquants}
    if services:  # un seul jeu de valeurs pour tous les services « Autour », le dossier reste court
        o["services_manquants"] = {"consigne": "autant de champs « manquants » (genre choix), valeurs communes ci-dessous",
                                   "valeurs": dict(referentiel.PRESENCE), "champs": services}
    return o


def champs_vides(doss):
    """Les champs que le dossier demande à l'agent."""
    return {m["champ"] for m in doss["manquants"]} | set(doss.get("services_manquants", {}).get("champs", ()))


def prompt(doss, genre="mouillage"):
    return f"Dossier du {genre} :\n" + json.dumps(doss, ensure_ascii=False)


# ---- Appel de l'agent ----

def lire_groupes(chemin=GROUPES):
    """Les URL de groupes Facebook du fondateur, une par ligne ; vide si le fichier manque."""
    if not chemin.exists():
        return []
    return [l.split("#")[0].strip().rstrip("/") for l in chemin.read_text(encoding="utf-8").splitlines()
            if l.strip() and not l.lstrip().startswith("#") and "facebook.com/groups/" in l]


def trouver_cli():
    """`claude` du PATH, sinon le binaire livré avec l'application de bureau (version la plus récente)."""
    cli = shutil.which("claude")
    if cli:
        return cli
    candidats = sorted(BUNDLE.glob("*/*/claude.app/Contents/MacOS/claude"), key=lambda p: p.parts)
    return str(candidats[-1]) if candidats else None


def commande(cli, modele, reseau, navigateur=True, groupes=(), genre="mouillage"):
    """La ligne de commande : sortie JSON contrainte, sans réglages du projet ; si `reseau`, recherche par le Chrome du fondateur
    (`navigateur`, extension Claude in Chrome : une vraie session de navigation, que les sites ne prennent pas pour un robot)
    ou, sinon, par les outils WebSearch et WebFetch ; `groupes` : URL de groupes Facebook à consulter aussi (Chrome seulement)."""
    facebook = navigateur and reseau and groupes
    systeme, recherche = (SYSTEME_PORT, RECHERCHE_PORT) if genre == "port" else (SYSTEME, RECHERCHE)
    consigne = systeme + ((recherche + NAVIGATEUR if navigateur else recherche) if reseau else "")
    if facebook:
        consigne += FACEBOOK + "\n".join(f"- {g}" for g in groupes)
    tours = ((TOURS_NAVIGATEUR + (TOURS_FACEBOOK if facebook else 0)) if navigateur else TOURS) if reseau else 2
    cmd = [cli, "-p", "--output-format", "json", "--json-schema", json.dumps(SCHEMA), "--model", modele,
           "--max-turns", str(tours), "--no-session-persistence",
           "--setting-sources", "", "--append-system-prompt", consigne]  # ajoutée : remplacée, le modèle ignore les outils Chrome
    if reseau and navigateur:
        cmd += ["--chrome", "--tools", "", "--allowedTools", "mcp__claude-in-chrome"]
    elif reseau:
        cmd += ["--strict-mcp-config", "--tools", "WebSearch,WebFetch", "--allowedTools", "WebSearch", "WebFetch"]
    else:
        cmd += ["--strict-mcp-config", "--tools", ""]
    return cmd


def lire_reponse(sortie):
    """Le JSON structuré d'une réponse de `claude -p --output-format json` ; lève RuntimeError si l'appel a échoué."""
    j = json.loads(sortie)
    if j.get("is_error"):
        raise RuntimeError(j.get("result") or "appel en erreur")
    so = j.get("structured_output")
    if so is None:
        texte = j.get("result") or ""
        m = re.search(r"\{.*\}", texte, re.S)
        so = json.loads(m.group(0)) if m else {"propositions": []}
    so["_tours"], so["_cout_usd"] = j.get("num_turns"), j.get("total_cost_usd")
    return so


def appeler(cli, doss, modele, reseau, cwd, navigateur=True, groupes=(), genre="mouillage"):
    env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT")}
    r = subprocess.run(commande(cli, modele, reseau, navigateur, groupes, genre), input=prompt(doss, genre), capture_output=True, text=True, env=env, cwd=cwd, timeout=DELAI)
    if r.returncode != 0 and not r.stdout.strip():
        raise RuntimeError((r.stderr or "").strip()[-400:] or f"code {r.returncode}")
    return lire_reponse(r.stdout)


# ---- Vérification et écriture ----

def verifier(propositions, attendus, cibles=CIBLES, sources=SOURCES):
    """Les propositions recevables : champ attendu (parmi `attendus`), valeur permise (ou texte court, nombre pour un montant),
    confiance et source connues (parmi `sources`) ; justification tronquée. Renvoie [{champ, valeur, confiance, source, url, justification}]."""
    attendus = set(attendus)
    o, vus = [], set()
    for p in propositions or []:
        champ, valeur = str(p.get("champ", "")).strip(), str(p.get("valeur", "")).strip()
        if champ not in attendus or champ in vus or not valeur or champ not in cibles:
            continue
        _, genre, valeurs = cibles[champ]
        permises = {v for v, _ in valeurs}
        if genre == "texte":
            valeur = sans_source(INTERNE.sub("", valeur).strip())
            if not valeur or len(valeur) > LONGUEUR_TEXTE or (champ in NUMERIQUES and not NOMBRE.match(valeur)):
                continue
            if champ == "profondeur":
                plage = PLAGE.match(valeur)
                if not plage:
                    continue
                valeur = plage.group(1) + (f"–{plage.group(2)}" if plage.group(2) else "")
        elif genre == "multi":
            parts = [v.strip() for v in valeur.split(";") if v.strip()]
            if not parts or any(v not in permises for v in parts):
                continue
            valeur = ";".join(dict.fromkeys(parts))
        elif valeur not in permises:
            continue
        confiance, source = str(p.get("confiance", "")).strip(), str(p.get("source", "")).strip()
        if confiance not in CONFIANCES or source not in sources:
            continue
        url = str(p.get("url", "")).strip()
        if source == "connaissance" or not url.startswith("http"):
            url = ""
        vus.add(champ)
        o.append({"champ": champ, "valeur": valeur, "confiance": confiance, "source": source, "url": url,
                  "justification": str(p.get("justification", "")).strip()[:LONGUEUR_JUSTIFICATION]})
    return o


def lire(chemin=SORTIE):
    if not chemin.exists():
        return []
    with chemin.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def ecrire(lignes, chemin=SORTIE):
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with chemin.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, COLONNES, extrasaction="ignore")
        w.writeheader()
        w.writerows(lignes)


def appuyees(lignes):
    """{lieu : nombre de propositions appuyées par une page (web ou facebook)} dans les lignes du CSV."""
    o = Counter()
    for r in lignes:
        if r.get("source") in ("web", "facebook"):
            o[r["lieu"]] += 1
    return o


def fusionner(anciennes, nouvelles, traites, video=False):
    """Les anciennes lignes des lieux non traités, puis les nouvelles, qui héritent de relu quand lieu, champ et valeur sont inchangés.
    Les lignes de l'agent des vidéos (source « video », etl/videos_faits.py, `video` = True) et celles de cet agent se remplacent à part ;
    celles des sites surveillés (source « site », etl/propositions_sites.py) ne sont remplacées par aucun des deux."""
    relus = {(r["lieu"], r["champ"], r["valeur"]): r.get("relu", "") for r in anciennes}
    for r in nouvelles:
        r["relu"] = relus.get((r["lieu"], r["champ"], r["valeur"]), "")
    return [r for r in anciennes if r["lieu"] not in traites or r.get("source") == "site" or (r.get("source") == "video") != video] + nouvelles


def empreinte(doss, modele, reseau):
    return hashlib.sha1(json.dumps([doss, modele, reseau], ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


# ---- Parcours ----

def accepter_ports(chemin=SORTIE_PORT, ecrire_csv=None, seulement=None):
    """Comme attributs_mouillages.accepter_tout, pour les ports (D057) : chaque proposition en attente passe dans la colonne du
    fondateur de attributs-ports.csv, sauf si le fondateur a déjà rempli ce champ ; « relu = non » reste écartée.
    Les valeurs ont déjà été vérifiées contre le référentiel (verifier). `seulement` : comme pour accepter_tout (D093) ;
    une ligne d'un site surveillé (source « site ») n'est acceptée que par ce choix, et remplace alors la valeur de la fiche.
    Renvoie (acceptées, laissées en attente)."""
    lignes = lire(chemin)
    fondateur, acceptees = ap.corrections(), 0
    for ligne in lignes:
        if ligne.get("relu", "").strip() or ligne.get("source") == "gemini":  # Gemini : « à confirmer » (15/12)
            continue
        if (seulement is None and ligne.get("source") == "site") or (
                seulement is not None and (ligne["lieu"], ligne["champ"], ligne["valeur"]) not in seulement):
            continue
        ligne["relu"] = "oui"
        acceptees += 1
        if ligne.get("source") == "site":  # mise à jour lue sur le site officiel, acceptée par le fondateur
            fondateur.setdefault(ligne["lieu"], {})[ligne["champ"]] = ligne["valeur"]
        else:
            fondateur.setdefault(ligne["lieu"], {}).setdefault(ligne["champ"], ligne["valeur"])
    ecrire(lignes, chemin)
    if ecrire_csv is None:
        import attributs_ports
        ecrire_csv = attributs_ports.ecrire
    ecrire_csv(fondateur)
    return acceptees, 0


def redigees():
    res = {}
    for chemin in sorted((RACINE / "site/contenu/lieux").glob("*.json")):
        fiche = json.loads(chemin.read_text(encoding="utf-8"))
        res[fiche["lieu"]] = fiche
    return res


def mouillages(d, pays, lieu=None, type_="mouillage"):
    """Les mouillages (ou les ports : `type_` = port_marina) placés des pays demandés (« tous » = tous), ou ceux dont la clé ou le
    nom contient `lieu` (une clé entière : ce lieu seul)."""
    exacte = lieu and any(l["ext_key"] == lieu for l in d["lieux"])  # une clé entière (bouton de l'admin) : cette fiche seule
    for l in fiche_auto.escales(d, set()):
        if l["type"] != type_:
            continue
        if exacte:
            if l["ext_key"] == lieu:
                yield l
        elif lieu:
            if lieu.lower() in l["ext_key"].lower() or lieu.lower() in l["nom"].lower():
                yield l
        elif "tous" in pays or d["par_cle"][l["zone_key"]]["pays"] in pays:
            yield l


def attributs_lieu(d, l, port, fiches, fondateur, passages, officiels=None):
    """(slug, nom affiché, zone, attributs) d'une escale : ses valeurs actuelles, sans les propositions de l'agent."""
    cle = l["ext_key"]
    z = d["par_cle"][l["zone_key"]]
    zone = donnees.imp.PAYS[z["pays"]] if z["niveau"] == "pays" else f'{donnees.imp.PAYS[z["pays"]]} · {z["nom"]}'
    slug, nom = fiche_auto.nom_fiche(d, l), fiche_auto.nom_affiche(d, l)
    if port:
        auto = ap.automatique(l, passages.get(cle), slug, (officiels or {}).get(cle), nom=nom)
        a = ap.attributs(cle, passages.get(cle), l, slug, fondateur, auto=auto, nom=nom)
    else:
        a = am.attributs(cle, passages.get(cle), fondateur, redige=(fiches.get(cle) or {}).get("criteres"),
                         faits_ia={})  # sans ses propres propositions : il redit ce qu'il a déjà proposé, ou mieux
    return slug, nom, zone, a


def dossier_lieu(d, l, port, fiches, fondateur, passages, officiels=None, cibles_=CIBLES):
    """(slug, dossier) d'une escale : ce que l'agent reçoit, sans ses propres propositions."""
    slug, nom, zone, a = attributs_lieu(d, l, port, fiches, fondateur, passages, officiels)
    return slug, dossier(nom, zone, l, passages.get(l["ext_key"]), a, cibles_)


def run(pays=("MQ",), lieu=None, limite=None, reseau=True, essai=False, relancer=False, modele="haiku", appel=None, navigateur=True,
        facebook=False, pauvres=None, genre="mouillage"):
    """`genre` : « mouillage » (grille D029, attributs-ia.csv) ou « port » (grille D052, attributs-ports-ia.csv)."""
    port = genre == "port"
    sortie, cibles_ = (SORTIE_PORT, CIBLES_PORT) if port else (SORTIE, CIBLES)
    d = donnees.charger(brouillons=lieu is not None)  # --lieu : une fiche encore en brouillon aussi (D077)
    deja = appuyees(lire(sortie)) if pauvres is not None else None
    groupes = lire_groupes() if facebook else []
    if facebook and not groupes:
        sys.exit(f"--facebook : aucun groupe dans {GROUPES.relative_to(RACINE)} (une URL facebook.com/groups/… par ligne).")
    fiches, fondateur, passages = redigees(), (ap.corrections() if port else am.corrections()), fiche_auto.passages()
    officiels = None
    if port:
        import services_port
        officiels = services_port.officiels()
    cli = trouver_cli() if appel is None else "test"
    if not cli and not essai:
        sys.exit("Claude Code introuvable : installer le CLI `claude` (ou l'application de bureau Claude) et s'y connecter.")
    cwd = tempfile.mkdtemp(prefix="portolea-ia-")  # hors du projet : aucun CLAUDE.md ni réglage n'est chargé
    aujourdhui = date.today().isoformat()
    cibles = list(mouillages(d, set(pays), lieu, "port_marina" if port else "mouillage"))
    nouvelles, traites, compte, confiances, sans, interroges = [], set(), Counter(), Counter(), [], 0
    for i, l in enumerate(cibles, 1):
        cle = l["ext_key"]
        if deja is not None and deja.get(cle, 0) >= pauvres:
            continue  # déjà assez de faits appuyés par une page
        slug, doss = dossier_lieu(d, l, port, fiches, fondateur, passages, officiels, cibles_)
        if essai:
            print(prompt(doss, genre))
            print(f"\n{len(champs_vides(doss))} champs vides, {len(doss['connu'])} connus — {slug}")
            return []
        if not champs_vides(doss):
            continue
        h = empreinte(doss, modele, reseau and (2 if navigateur else 1) + (10 if groupes else 0))
        fichier = CACHE / f"{slug}.json"
        reponse = None
        if fichier.exists() and not relancer:
            cache = json.loads(fichier.read_text(encoding="utf-8"))
            if cache.get("empreinte") == h:
                reponse = cache["reponse"]
        if reponse is None:
            if limite is not None and interroges >= limite:
                break
            interroges += 1
            try:
                reponse = appeler(cli, doss, modele, reseau, cwd, navigateur, groupes, genre) if appel is None else appel(doss)
            except Exception as e:  # noqa: BLE001 — on passe au mouillage suivant, l'erreur est dite
                print(f"[{i}/{len(cibles)}] {slug} : échec ({str(e)[:200]})")
                if "logged in" in str(e).lower():
                    sys.exit(f"Claude Code n'est pas connecté : lancer une fois dans le Terminal\n  \"{cli}\" auth login\npuis relancer.")
                continue
            CACHE.mkdir(parents=True, exist_ok=True)
            fichier.write_text(json.dumps({"empreinte": h, "date": aujourdhui, "modele": modele, "reseau": reseau, "navigateur": navigateur, "groupes": len(groupes),
                                           "dossier": doss, "reponse": reponse}, ensure_ascii=False, indent=1), encoding="utf-8")
            time.sleep(PAUSE if appel is None else 0)
        vides = champs_vides(doss)
        retenues = verifier(reponse.get("propositions"), vides, cibles_)
        traites.add(cle)
        for r in retenues:
            compte[r["champ"]] += 1
            confiances[r["confiance"]] += 1
            nouvelles.append({"lieu": cle, "date": aujourdhui, **r})
        if not retenues:
            sans.append(slug)
        detail = ", ".join(f"{n} {c}" for c, n in Counter(r["confiance"] for r in retenues).most_common())
        tours, du_web = reponse.get("_tours"), sum(1 for r in retenues if r["source"] in ("web", "facebook"))
        print(f"[{i}/{len(cibles)}] {slug} : {len(retenues)} propositions sur {len(vides)} champs vides"
              + (f" ({detail})" if detail else "") + (f", {du_web} appuyées par une page" if retenues else "")
              + (f" · {tours} tours" if tours else ""))
    if not essai:
        ecrire(fusionner(lire(sortie), nouvelles, traites), sortie)
        if port:
            acceptees, attente = accepter_ports(sortie)
        else:
            import attributs_mouillages  # acceptées sans relecture (décision du fondateur, 25/11/2026)
            acceptees, attente = attributs_mouillages.accepter_tout(sortie)
        print(f"{acceptees} propositions acceptées" + (f", {attente} hors référentiel laissées en attente" if attente else ""))
        print(f"\n{len(nouvelles)} propositions pour {len(traites)} {genre}s ({interroges} interrogés) → {sortie.relative_to(RACINE)}")
        print("  confiance : " + ", ".join(f"{c} {n}" for c, n in confiances.most_common()))
        for champ, n in compte.most_common(15):
            print(f"  {champ:18} {n}")
        if sans:
            print("Aucune proposition pour : " + ", ".join(sans))
    return nouvelles


if __name__ == "__main__":
    sys.stdout.reconfigure(line_buffering=True)  # progression visible même dans un tube (tee, journal)
    args = sys.argv[1:]

    def option(nom, defaut=None):
        if nom in args:
            i = args.index(nom)
            v = args[i + 1]
            del args[i:i + 2]
            return v
        return defaut

    lieu_ = option("--lieu")
    limite_ = option("--limite")
    pauvres_ = option("--pauvres")
    modele_ = option("--modele", "haiku")
    drapeaux = {a for a in args if a.startswith("--")}
    pays_ = tuple(a for a in args if not a.startswith("--")) or ("MQ",)
    run(pays_, lieu=lieu_, limite=int(limite_) if limite_ else None, reseau="--sans-reseau" not in drapeaux,
        essai="--essai" in drapeaux, relancer="--relancer" in drapeaux, modele=modele_, navigateur="--sans-navigateur" not in drapeaux,
        facebook="--facebook" in drapeaux, pauvres=int(pauvres_) if pauvres_ else None, genre="port" if "--ports" in drapeaux else "mouillage")
