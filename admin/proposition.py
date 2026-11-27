"""Un lieu proposé par un membre devient une fiche (D077) : ce qu'il a saisi en plus du genre, de la position et du nom passe dans
les colonnes du fondateur (En bref) de la fiche créée en brouillon, et l'agent de complétion (etl/completer_ia.py, D033) se lance
d'un bouton de l'admin sur une fiche, publiée ou non, pour chercher ce qui manque.

POST /api/reporter {k, type_lieu, contenu} → {n, refuses} : contenu tel que proposer.js l'envoie (faits, criteres, services, port).
POST /api/completer {k, action: lancer | etat} → {etat: en_cours | fini | aucun, code?, fin?} : un passage à la fois par fiche,
journal dans data/admin/completer/<fiche>.log ; l'agent cherche par WebSearch et WebFetch (pas le Chrome du fondateur).
"""
import subprocess
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "site"))
sys.path.insert(0, str(RACINE / "etl"))
import attributs_mouillage  # noqa: E402
import attributs_mouillages  # noqa: E402
import attributs_port  # noqa: E402
import attributs_ports  # noqa: E402
import donnees  # noqa: E402
import services_port  # noqa: E402

JOURNAUX = RACINE / "data/admin/completer"
EN_COURS = {}  # fiche → Popen
PORT = {"vhf": "vhf", "places": "places_visiteurs", "tirant_m": "tirant_poste"}  # le téléphone reste dans la note de la fiche


def _lieu(cle):
    lieu = next((x for x in donnees.imp.load()[1] if x["ext_key"] == cle), None)
    if not lieu:
        raise ValueError("Lieu inconnu.")
    return lieu


def _texte(v):
    if isinstance(v, list):
        return ";".join(str(x) for x in v)
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v)


def valeurs(type_, contenu):
    """{champ : valeur} des colonnes du fondateur, d'après le contenu d'une suggestion ; les conditions du jour ne vont pas sur la fiche."""
    if type_ == "port_marina":
        port = contenu.get("port") or {}
        v = {champ: _texte(port[k]) for k, champ in PORT.items() if port.get(k) not in (None, "")}
        if port.get("genre") == "quai":
            v["nature"] = "quai"
        return v
    champs = set(attributs_mouillages.CHAMPS)
    v = {c: _texte(x) for bloc in ("faits", "criteres") for c, x in (contenu.get(bloc) or {}).items() if c in champs and x not in (None, "", [])}
    v.update({f"svc_{s}": "sur_place" for s in contenu.get("services") or [] if f"svc_{s}" in champs})
    return v


def reporter(entree):
    """Les valeurs du membre dans les colonnes vides du fondateur ; une valeur hors référentiel est laissée de côté et comptée."""
    cle = entree.get("k")
    type_ = _lieu(cle)["type"]
    port = type_ == "port_marina"
    mod = attributs_ports if port else attributs_mouillages
    fondateur = attributs_port.corrections(services_port.CORRECTIONS) if port else attributs_mouillage.corrections()
    ligne, n, refuses = fondateur.setdefault(cle, {}), 0, []
    for champ, valeur in valeurs(type_, entree.get("contenu") or {}).items():
        if ligne.get(champ):
            continue  # ce que le fondateur a déjà écrit reste
        try:
            v = mod.colonne_fondateur(champ, valeur, "")
        except ValueError:
            refuses.append(champ)
            continue
        if v:
            ligne[champ], n = v, n + 1
    if n:
        attributs_ports.ecrire(fondateur, services_port.CORRECTIONS) if port else attributs_mouillages.ecrire(fondateur)
    return {"n": n, "refuses": refuses}


def completer(entree, lancer=subprocess.Popen):
    cle = entree.get("k")
    lieu = _lieu(cle)
    journal = JOURNAUX / f"{cle.replace('/', '_')}.log"
    p = EN_COURS.get(cle)
    if entree.get("action") == "etat":
        if p is None:
            return {"etat": "aucun"}
        code = p.poll()
        fin = journal.read_text(encoding="utf-8", errors="replace")[-1500:] if journal.exists() else ""
        return {"etat": "en_cours", "fin": fin} if code is None else {"etat": "fini", "code": code, "fin": fin}
    if entree.get("action") != "lancer":
        raise ValueError("Action inconnue.")
    if p is not None and p.poll() is None:
        return {"etat": "en_cours"}
    if lieu["type"] not in ("mouillage", "port_marina") or lieu["lat"] is None:
        raise ValueError("L'agent complète un mouillage ou un port placé sur la carte.")
    JOURNAUX.mkdir(parents=True, exist_ok=True)
    args = ["tous", "--lieu", cle, "--sans-navigateur"] + (["--ports"] if lieu["type"] == "port_marina" else [])
    with journal.open("w", encoding="utf-8") as f:
        EN_COURS[cle] = lancer([sys.executable, str(RACINE / "etl/lancer.py"), "completer_ia.py", *args], cwd=RACINE,
                               stdout=f, stderr=subprocess.STDOUT)
    return {"etat": "en_cours"}
