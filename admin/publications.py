"""Vue « Publications » de l'admin : où en sont ce poste, dev.portolea.com et portolea.com, les constructions GitHub en
cours, et le bouton « Mettre en production » (D095).

Rien n'est stocké ici : tout se lit dans Git (branche `donnees`, étiquette `prod`), dans `docs/recettes/` et dans les
exécutions GitHub Actions (`gh`, déjà connecté sur le Mac comme dans le codespace). Le bouton pousse le commit de dev sur
la branche `promouvoir`, qui lance « Promouvoir en production » : le robot de recette y tourne avant toute publication.
"""
import json
import re
import subprocess
import time
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
RECETTES = RACINE / "docs/recettes"
# Les workflows qui construisent ou publient le site, et l'environnement qu'ils touchent.
WORKFLOWS = {"Déployer dev": "dev", "Promouvoir en production": "prod", "Publier le contenu": "prod", "Site de nuit": "dev et prod"}
ETATS = {"success": "réussi", "failure": "échec", "cancelled": "annulé", "skipped": "sauté", "timed_out": "trop long"}
_lu = 0  # dernière lecture de GitHub (git fetch), pour ne pas la refaire à chaque rafraîchissement


def git(*args, racine=None):
    """La sortie d'une commande git, ou None si elle échoue (référence absente, pas de réseau)."""
    r = subprocess.run(["git", *args], cwd=racine or RACINE, capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


def commit(ref, racine=None):
    ligne = git("log", "-1", "--format=%H%x1f%s%x1f%cI", ref, "--", racine=racine)
    if not ligne:
        return None
    sha, titre, date = ligne.split("\x1f")
    return {"sha": sha, "court": sha[:7], "titre": titre, "date": date}


def ecart(de, vers, racine=None):
    """Les commits de `vers` absents de `de`, du plus récent au plus ancien."""
    lignes = git("log", "--format=%h%x1f%s", f"{de}..{vers}", racine=racine)
    return [dict(zip(("court", "titre"), x.split("\x1f"))) for x in lignes.splitlines()] if lignes else []


def verdict(texte):
    """« VERT » ou « ROUGE » d'un procès-verbal de recette (première ligne « VERDICT : … »), sinon None."""
    m = re.search(r"VERDICT\s*:\s*(VERT|ROUGE)", texte)
    return m.group(1) if m else None


def recette(sha, dossier=None):
    """Le dernier procès-verbal écrit pour ce commit (`docs/recettes/<date>-<7 caractères>.md`, docs/RECETTE.md)."""
    pv = sorted((dossier or RECETTES).glob(f"*-{sha[:7]}.md"))
    if not pv:
        return None
    texte = pv[-1].read_text(encoding="utf-8")
    ligne = next((x for x in texte.splitlines() if "VERDICT" in x), "")
    return {"fichier": pv[-1].name, "verdict": verdict(texte), "resume": ligne.replace("*", "").strip()[:300]}


def etat_de(x):
    """« en file », « en cours » ou l'issue d'une exécution ou d'une de ses étapes."""
    if x["status"] in ("queued", "waiting", "pending", "requested"):
        return "en file"
    return "en cours" if x["status"] != "completed" else ETATS.get(x.get("conclusion"), x.get("conclusion") or "?")


def nom_de(run):
    """Le nom du workflow : promouvoir.yml ajoute le commit promu à son titre (run-name), « Promouvoir en production <sha> »."""
    return "Promouvoir en production" if run["name"].startswith("Promouvoir en production") else run["name"]


def commit_promu(run):
    """Lancée à la main, une promotion part de main : le commit publié est à la fin du titre (None s'il n'y est pas)."""
    if run["event"] == "push":
        return run["head_sha"][:7]
    m = re.search(r" ([0-9a-f]{7,40})$", run.get("display_title") or run["name"])
    return m.group(1)[:7] if m else None


def resumer(run):
    """Une exécution GitHub Actions, réduite à ce que la console affiche."""
    nom = nom_de(run)
    return {"id": run["id"], "nom": nom, "cible": WORKFLOWS[nom], "etat": etat_de(run),
            "debut": run.get("run_started_at") or run["created_at"], "fin": run["updated_at"] if run["status"] == "completed" else None,
            "commit": commit_promu(run) if nom == "Promouvoir en production" else run["head_sha"][:7],
            "lien": run["html_url"],
            "par": {"schedule": "la nuit", "push": "l'admin", "workflow_dispatch": "à la main"}.get(run["event"], run["event"])}


def depot():
    m = re.search(r"github\.com[:/](.+?)(?:\.git)?$", git("remote", "get-url", "origin") or "")
    return m.group(1) if m else None


def gh(chemin):
    r = subprocess.run(["gh", "api", f"repos/{depot()}/{chemin}"], capture_output=True, text=True, timeout=30)
    if r.returncode:
        raise RuntimeError(r.stderr.strip()[:200])
    return json.loads(r.stdout)


def executions():
    """Les 12 dernières constructions du site, avec les étapes de celles qui tournent et de la dernière promotion.
    None si GitHub ne répond pas (pas de `gh`, pas de réseau)."""
    try:
        runs = [x for x in gh("actions/runs?per_page=100")["workflow_runs"] if nom_de(x) in WORKFLOWS][:12]
        res = [resumer(x) for x in runs]
        promotion = next((x for x in res if x["nom"] == "Promouvoir en production"), None)
        for x in res:
            if x["etat"] in ("en cours", "en file") or x is promotion:
                x["etapes"] = [{"nom": j["name"], "etat": etat_de(j)} for j in gh(f"actions/runs/{x['id']}/jobs")["jobs"]]
        return res
    except (OSError, RuntimeError, ValueError, KeyError, subprocess.TimeoutExpired):
        return None


def blocages(dev, prod, pv, runs, en_attente=None):
    """Pourquoi le bouton « Mettre en production » reste éteint. Liste vide : prêt.
    La règle (D087) ne change pas : jamais de production sans recette terminée et verte sur le commit qui est sur dev."""
    if not dev:
        return ["Aucune version connue sur dev.portolea.com."]
    if prod and dev["sha"] == prod["sha"]:
        return ["La production porte déjà ce que montre dev : rien à mettre en production."]
    if prod and en_attente == []:  # dev en retard sur la production (son commit y est déjà)
        return [f"La production contient déjà la version {dev['court']} de dev : rien à mettre en production."]
    raisons = []
    if not pv:
        raisons.append(f"La recette de la version {dev['court']} n'est pas faite (aucun procès-verbal).")
    elif pv["verdict"] != "VERT":
        raisons.append(f"La recette de la version {dev['court']} n'est pas verte ({pv['fichier']}).")
    for x in runs or []:
        if x["etat"] in ("en cours", "en file") and x["cible"] != "dev":
            raisons.append(f"« {x['nom']} » est {x['etat']} : attendre sa fin.")
    return raisons


def rafraichir(force=False):
    """Ramène de GitHub main, la branche donnees et l'étiquette prod (au plus toutes les 20 s). Faux sans réseau."""
    global _lu
    if not force and time.time() - _lu < 20:
        return True
    ok = git("fetch", "-q", "origin", "main", "donnees", "+refs/tags/prod:refs/tags/prod") is not None
    _lu = time.time() if ok else 0
    return ok


def publie_le(fichier):
    return git("log", "-1", "--format=%cI", "origin/donnees", "--", fichier) or None


def mesurer(site_local="http://localhost:8000", force=False):
    """Tout ce que la vue affiche."""
    a_jour = rafraichir(force)
    tete = commit("origin/main")
    dev = commit(git("show", "origin/donnees:dev-commit.txt") or "inconnu")
    prod = commit("refs/tags/prod")
    ici = commit("HEAD")
    runs = executions()
    pv = recette(dev["sha"]) if dev else None
    construit = RACINE / "dist/fr/index.html"
    attente_prod = ecart(prod["sha"], dev["sha"]) if dev and prod else []
    return {
        "a_jour": a_jour, "depot": depot(), "main": tete,
        "local": {"commit": ici, "adresse": site_local,
                  "modifies": len((git("status", "--porcelain", "--untracked-files=no") or "").splitlines()),
                  "a_pousser": len(ecart("origin/main", "HEAD")), "en_retard": len(ecart("HEAD", "origin/main")),
                  "construit_le": time.strftime("%Y-%m-%dT%H:%M:%S%z", time.localtime(construit.stat().st_mtime)) if construit.exists() else None},
        "dev": {"commit": dev, "adresse": "https://dev.portolea.com", "publie_le": publie_le("dev-commit.txt"),
                "en_attente": ecart(dev["sha"], "origin/main") if dev else []},
        "prod": {"commit": prod, "adresse": "https://portolea.com", "publie_le": publie_le("publie.txt"),
                 "en_attente": attente_prod},
        "recette": pv, "executions": runs, "blocages": blocages(dev, prod, pv, runs, attente_prod if dev and prod else None),
    }


def promouvoir(entree):
    """Le « go » du fondateur : pousse le commit de dev sur la branche `promouvoir` (.github/workflows/promouvoir.yml).
    Refusé si la page affichait un autre commit que celui de dev, ou si la recette n'est pas verte."""
    e = mesurer(force=True)
    if not e["a_jour"]:
        raise ValueError("GitHub ne répond pas : impossible de vérifier l'état de dev avant de publier.")
    if e["blocages"]:
        raise ValueError(e["blocages"][0])
    sha = e["dev"]["commit"]["sha"]
    if entree.get("sha") != sha:
        raise ValueError("Dev a changé depuis l'affichage : rafraîchir et relire avant de mettre en production.")
    git("push", "-q", "origin", ":refs/heads/promouvoir")  # une branche déjà sur ce commit ne relancerait rien
    if git("push", "-q", "origin", f"{sha}:refs/heads/promouvoir") is None:
        raise ValueError("La poussée vers GitHub a échoué : rien n'est lancé.")
    return {"ok": True, "commit": sha[:7]}
