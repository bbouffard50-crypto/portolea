"""Traduction des avis des membres (D042, docs/AVIS.md §5) : une fois, après publication, vers les langues du site ; pour un
avis en relecture écrit dans une autre langue, vers le français seulement (le modérateur le relit). Cache dans la table
avis_traductions : le hash du texte d'origine évite toute retraduction tant que le texte ne change pas (CLAUDE.md §3.7).

Usage : python3 etl/traduire_avis.py                 (traduit ce qui manque, par lots)
        python3 etl/traduire_avis.py --compter       (dit seulement ce qui manque)
        python3 etl/traduire_avis.py --moteur haiku  (force le moteur ; défaut : deepl si DEEPL_CLE est connue, sinon haiku)
        python3 etl/traduire_avis.py --limite 50
Clés (.env ou environnement) : PORTOLEA_SUPABASE_URL, PORTOLEA_SUPABASE_SERVICE (seule à écrire avis_traductions),
DEEPL_CLE (api-free.deepl.com, 500 000 caractères par mois, gratuit). Haiku : par le CLI claude de l'abonnement
(completer_ia.trouver_cli), sortie JSON contrainte, « traduis sans ajouter ni retirer ». Requêtes par curl.
"""
import hashlib
import json
import os
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RACINE / "site"), str(RACINE / "etl")]
import i18n  # noqa: E402
import page_compte  # noqa: E402

LANGUES = tuple(i18n.COMPLETES)      # langues publiées du site (pas l'italien partiel : il n'a pas de fiches)
LOT = 50                            # textes par appel (limite DeepL)
DEEPL_URL = "https://api-free.deepl.com/v2/translate"
DEEPL_CIBLE = {"en": "EN-GB", "pt": "PT-PT"}  # DeepL exige une variante pour certaines cibles
NOMS = {"fr": "français", "en": "anglais", "de": "allemand", "es": "espagnol", "it": "italien", "pl": "polonais", "nl": "néerlandais", "pt": "portugais"}
SCHEMA = {"type": "object", "properties": {"traductions": {"type": "array", "items": {"type": "string"}}}, "required": ["traductions"]}
CONSIGNE = ("Tu traduis des avis de plaisanciers sur des mouillages et des ports. Traduis chaque texte du {source} vers le {cible}, "
            "fidèlement, sans rien ajouter, retirer ni adoucir, en gardant les noms de lieux, les nombres et les unités. "
            "Réponds en JSON : {{\"traductions\": [...]}} dans le même ordre, une traduction par texte.")


def hash_texte(texte):
    return hashlib.sha256((texte or "").strip().encode("utf-8")).hexdigest()[:32]


def a_faire(avis, traductions, langues=LANGUES):
    """[(avis, langue cible)] : publié → toutes les autres langues du site ; en relecture dans une autre langue → le français ;
    rien pour les autres statuts, les avis sans texte, ni ce que le cache couvre déjà (même hash)."""
    cache = {(t["avis_id"], t["langue"]): t.get("hash_source") for t in traductions}
    o = []
    for a in avis:
        if not (a.get("texte") or "").strip() or a.get("langue") not in NOMS:
            continue
        if a.get("statut") == "publie":
            cibles = [lg for lg in langues if lg != a["langue"]]
        elif a.get("statut") == "en_relecture" and a["langue"] != "fr":
            cibles = ["fr"]
        else:
            continue
        h = hash_texte(a["texte"])
        o += [(a, lg) for lg in cibles if cache.get((a["id"], lg)) != h]
    return o


def lots(taches, taille=LOT):
    """Les tâches groupées par (langue source, langue cible), par paquets de `taille`."""
    groupes = defaultdict(list)
    for a, lg in taches:
        groupes[(a["langue"], lg)].append(a)
    return [(src, lg, liste[i:i + taille]) for (src, lg), liste in sorted(groupes.items()) for i in range(0, len(liste), taille)]


# ---- Supabase ----

def appeler(chemin, methode="GET", corps=None, prefer=None, config=None):
    cmd = ["curl", "-s", "-m", "30", "-X", methode, "-H", f"apikey: {config['service']}", "-H", f"Authorization: Bearer {config['service']}",
           "-H", "Content-Type: application/json", "-w", "\n%{http_code}"]
    if prefer:
        cmd += ["-H", f"Prefer: {prefer}"]
    if corps is not None:
        cmd += ["--data-binary", json.dumps(corps, ensure_ascii=False)]
    r = subprocess.run(cmd + [config["url"] + chemin], capture_output=True, text=True)
    texte, _, code = r.stdout.rpartition("\n")
    if not code.isdigit() or int(code) >= 400 or int(code) == 0:
        raise SystemExit(f"Supabase répond {code or 'rien'} sur {chemin} : {texte[:200]}")
    return json.loads(texte) if texte.strip() else None


def pages(chemin, config):
    o, depuis = [], 0
    while True:
        page = appeler(f"{chemin}&limit=1000&offset={depuis}", config=config) or []
        o += page
        if len(page) < 1000:
            return o
        depuis += 1000


def telecharger(config):
    avis = pages("/rest/v1/avis?select=id,texte,langue,statut&statut=in.(publie,en_relecture)&texte=not.is.null&order=id", config)
    traductions = pages("/rest/v1/avis_traductions?select=avis_id,langue,hash_source&order=avis_id", config)
    return avis, traductions


def enregistrer(lignes, config):
    """Écrit ou remplace (clé avis_id + langue) ; jamais de ligne vide."""
    lignes = [l for l in lignes if l["texte"].strip()]
    if lignes:
        appeler("/rest/v1/avis_traductions", "POST", lignes, prefer="resolution=merge-duplicates,return=minimal", config=config)
    return len(lignes)


# ---- Moteurs ----

def requete_deepl(textes, source, cible):
    return {"text": list(textes), "source_lang": source.upper(), "target_lang": DEEPL_CIBLE.get(cible, cible.upper()), "preserve_formatting": True}


def traduire_deepl(textes, source, cible, cle):
    r = subprocess.run(["curl", "-s", "-m", "60", "-H", f"Authorization: DeepL-Auth-Key {cle}", "-H", "Content-Type: application/json",
                        "--data-binary", json.dumps(requete_deepl(textes, source, cible), ensure_ascii=False), "-w", "\n%{http_code}", DEEPL_URL],
                       capture_output=True, text=True)
    corps, _, code = r.stdout.rpartition("\n")
    if code != "200":
        raise RuntimeError(f"DeepL répond {code or 'rien'} : {corps[:200]}")
    sorties = [t["text"] for t in json.loads(corps)["translations"]]
    if len(sorties) != len(textes):
        raise RuntimeError("DeepL n'a pas rendu une traduction par texte.")
    return sorties


def prompt_haiku(textes, source, cible):
    return CONSIGNE.format(source=NOMS[source], cible=NOMS[cible]) + "\n\n" + json.dumps({"textes": list(textes)}, ensure_ascii=False)


def lire_haiku(sortie, n):
    j = json.loads(sortie)
    if j.get("is_error"):
        raise RuntimeError(j.get("result") or "appel en erreur")
    so = j.get("structured_output") or json.loads(j.get("result") or "{}")
    traductions = so.get("traductions") or []
    if len(traductions) != n or not all(isinstance(t, str) for t in traductions):
        raise RuntimeError("Haiku n'a pas rendu une traduction par texte.")
    return traductions


def traduire_haiku(textes, source, cible, cli):
    cmd = [cli, "-p", "--output-format", "json", "--json-schema", json.dumps(SCHEMA), "--model", "haiku", "--max-turns", "1",
           "--no-session-persistence", "--setting-sources", "", "--strict-mcp-config", "--tools", ""]
    env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT")}
    r = subprocess.run(cmd, input=prompt_haiku(textes, source, cible), capture_output=True, text=True, env=env, timeout=300)
    if r.returncode != 0 and not r.stdout.strip():
        raise RuntimeError((r.stderr or "").strip()[-300:] or f"code {r.returncode}")
    return lire_haiku(r.stdout, len(textes))


def moteur_disponible(force=None):
    """(nom, traducteur(textes, source, cible)) : deepl si DEEPL_CLE est connue, sinon haiku si le CLI claude existe, sinon None."""
    cle = page_compte.reglage("DEEPL_CLE")
    if force in (None, "deepl") and cle:
        return "deepl", lambda t, s, c: traduire_deepl(t, s, c, cle)
    if force in (None, "haiku"):
        import completer_ia  # noqa: PLC0415  (CLI de l'abonnement)
        cli = completer_ia.trouver_cli()
        if cli:
            return "haiku", lambda t, s, c: traduire_haiku(t, s, c, cli)
    return None, None


def main():
    args = sys.argv[1:]
    option = lambda nom, defaut=None: args[args.index(nom) + 1] if nom in args and args.index(nom) + 1 < len(args) else defaut  # noqa: E731
    config = {"url": page_compte.reglage("PORTOLEA_SUPABASE_URL").rstrip("/"), "service": page_compte.reglage("PORTOLEA_SUPABASE_SERVICE")}
    if not config["url"] or not config["service"]:
        raise SystemExit("PORTOLEA_SUPABASE_URL et PORTOLEA_SUPABASE_SERVICE manquent (.env, docs/SUPABASE.md).")
    avis, traductions = telecharger(config)
    taches = a_faire(avis, traductions)
    limite = int(option("--limite", "0") or 0)
    if limite:
        taches = taches[:limite]
    print(f"{len(avis)} avis avec texte, {len(traductions)} traductions en cache, {len(taches)} à faire")
    if "--compter" in args or not taches:
        return
    nom, traduire = moteur_disponible(option("--moteur"))
    if not traduire:
        print("Aucun moteur : ajoutez DEEPL_CLE à .env, ou installez le CLI claude. Rien n'est fait.")
        return
    faites, echecs = 0, 0
    for source, cible, liste in lots(taches):
        try:
            sorties = traduire([a["texte"] for a in liste], source, cible)
        except RuntimeError as err:
            echecs += len(liste)
            print(f"✗ {source}→{cible}, {len(liste)} textes : {err}")
            continue
        faites += enregistrer([{"avis_id": a["id"], "langue": cible, "texte": t, "moteur": nom, "hash_source": hash_texte(a["texte"])}
                               for a, t in zip(liste, sorties)], config)
    print(f"{faites} traductions écrites par {nom}" + (f", {echecs} en échec" if echecs else ""))


if __name__ == "__main__":
    main()
