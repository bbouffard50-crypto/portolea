"""File de modération de l'admin local (D042, docs/AVIS.md §6) : avis, photos, suggestions et signalements en attente dans
Supabase, et les décisions (publier, refuser, corriger, traiter).

Parle à l'API REST de Supabase avec la **clé de service** (PORTOLEA_SUPABASE_SERVICE dans .env, jamais dans le site ni dans
dist/) : elle passe outre RLS, et la base la reconnaît comme modérateur (est_moderateur(), migration 004). Requêtes par curl
(le Python système échoue en TLS avec certains hôtes). Sans clé : la file dit comment la configurer.
"""
import json
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "site"))  # seul, hors serveur.py (tests)
import attributs_mouillage  # noqa: E402
import page_compte  # noqa: E402
import referentiel  # noqa: E402

TABLES = {"avis": "avis", "photo": "photos", "suggestion": "suggestions", "signalement": "signalements"}
MOTIFS = [("hors_sujet", "Hors sujet"), ("injurieux", "Injurieux ou irrespectueux"), ("publicite", "Publicité"),
          ("donnees_personnelles", "Données personnelles"), ("doublon", "Doublon"), ("photo_non_conforme", "Photo non conforme"),
          ("hors_charte", "Hors charte")]
# genre → action → (statut, champs supplémentaires acceptés)
ACTIONS = {
    "avis": {"publier": "publie", "corriger": "publie", "refuser": "refuse", "retirer": "retire"},
    "photo": {"publier": "publie", "refuser": "refuse", "retirer": "retire"},
    "suggestion": {"accepter": "publie", "refuser": "refuse"},
    "signalement": {"traiter": "traite", "rejeter": "rejete"},
}
SIGNEE = 3600  # durée (s) d'une adresse signée de photo, le temps de la relecture
STATUTS_AVIS = ("en_relecture", "publie", "refuse", "retire")
LIMITE_AVIS = 300  # derniers avis listés dans la vue « Avis »
GALERIES = Path(__file__).resolve().parent.parent / "site/contenu/photos-escales.json"  # fiche_auto.PHOTOS_VALIDEES
VERS_FICHE = {"ajouter": "fin", "principale": "tete", "remplacer": "seule"}  # choix de l'admin → position dans la galerie


def configuration():
    return {"url": page_compte.reglage("PORTOLEA_SUPABASE_URL").rstrip("/"), "service": page_compte.reglage("PORTOLEA_SUPABASE_SERVICE")}


def appeler(chemin, methode="GET", corps=None, prefer=None, config=None):
    """JSON de la réponse (ou None si vide) ; ValueError avec le message de Supabase sinon."""
    config = config or configuration()
    if not config["url"] or not config["service"]:
        raise ValueError("Modération non configurée : ajoutez PORTOLEA_SUPABASE_SERVICE=… (clé de service, Supabase → Settings → API) au fichier .env.")
    cmd = ["curl", "-s", "-m", "20", "-X", methode, "-H", f"apikey: {config['service']}", "-H", f"Authorization: Bearer {config['service']}",
           "-H", "Content-Type: application/json", "-w", "\n%{http_code}"]
    if prefer:
        cmd += ["-H", f"Prefer: {prefer}"]
    if corps is not None:
        cmd += ["--data-binary", json.dumps(corps, ensure_ascii=False)]
    r = subprocess.run(cmd + [config["url"] + chemin], capture_output=True, text=True)
    texte, _, code = r.stdout.rpartition("\n")
    if not code.isdigit() or int(code) == 0:
        raise ValueError(f"Supabase ne répond pas ({config['url']}).")
    try:
        reponse = json.loads(texte) if texte.strip() else None
    except ValueError:
        reponse = None
    if int(code) >= 400:
        message = (reponse or {}).get("message") if isinstance(reponse, dict) else None
        raise ValueError(f"Supabase répond {code} : {message or texte[:200]}")
    return reponse


def signer(chemin, config=None):
    """Adresse temporaire d'une photo du bucket privé « photos », pour la voir pendant la relecture."""
    r = appeler(f"/storage/v1/object/sign/photos/{quote(chemin)}", "POST", {"expiresIn": SIGNEE}, config=config)
    url = (r or {}).get("signedURL") or ""
    return (config or configuration())["url"] + "/storage/v1" + url if url else ""


def telecharger(chemin, config=None):
    """Les octets d'une photo du bucket privé « photos » (clé de service)."""
    config = config or configuration()
    r = subprocess.run(["curl", "-s", "-m", "60", "-f", "-H", f"apikey: {config['service']}", "-H", f"Authorization: Bearer {config['service']}",
                        f"{config['url']}/storage/v1/object/photos/{quote(chemin)}"], capture_output=True)
    if r.returncode or not r.stdout:
        raise ValueError("Photo introuvable dans le stockage Supabase.")
    return r.stdout


def photo(id_, config=None):
    """Une ligne de `photos` avec le pseudo de son auteur."""
    rows = appeler(f"/rest/v1/photos?select=*,profils!membre_id(pseudo)&id=eq.{int(id_)}", config=config)
    if not rows:
        raise ValueError("Cette photo n'existe plus.")
    x = rows[0]
    x["pseudo"] = (x.pop("profils", None) or {}).get("pseudo") or x.get("credit") or "membre Portolea"
    return x


def joindre_photos(avis, config=None, galeries=None):
    """Ajoute à chaque avis ses photos (adresse signée, statut, `sur_fiche` si elle est déjà dans la galerie de la fiche)."""
    if not avis:
        return
    galeries = galeries if galeries is not None else (
        json.loads(GALERIES.read_text(encoding="utf-8")) if GALERIES.exists() else {})
    ids = ",".join(str(x["id"]) for x in avis)
    rows = appeler(f"/rest/v1/photos?select=id,avis_id,ext_key,chemin,legende,statut&avis_id=in.({ids})&order=id", config=config) or []
    signees = {}
    if rows:  # une seule requête pour toutes les adresses signées
        try:
            r = appeler("/storage/v1/object/sign/photos", "POST", {"expiresIn": SIGNEE, "paths": [p["chemin"] for p in rows]}, config=config) or []
            base = (config or configuration())["url"] + "/storage/v1"
            signees = {s["path"]: base + s["signedURL"] for s in r if s.get("signedURL")}
        except ValueError:
            pass
    for p in rows:
        p["url"] = signees.get(p["chemin"], "")
        p["sur_fiche"] = any(g.get("avis_photo") == p["id"] for g in galeries.get(p["ext_key"], []))
    for x in avis:
        x["photos"] = [p for p in rows if p["avis_id"] == x["id"]]


def libelles():
    """Libellés des critères, de leurs valeurs, des faits et des services : la file les affiche en clair."""
    return {
        "criteres": {c: libelle for c, libelle, _, _, _ in referentiel.CRITERES},
        "valeurs": {f"{c}:{v}": libelle for (c, v), libelle in referentiel.LIBELLE_VALEUR.items()},
        "faits": {c: libelle for c, libelle, _, _ in referentiel.FAITS},
        "faits_valeurs": {f"{c}:{v}": libelle for (c, v), libelle in referentiel.LIBELLE_FAIT.items()},
        "services": referentiel.LIBELLE_SERVICE,
        "motifs": MOTIFS,
    }


def historique(membres, config=None):
    """{membre_id : {publie: n, refuse: n}} sur les avis, pour juger un auteur d'un coup d'œil."""
    membres = sorted({m for m in membres if m})
    if not membres:
        return {}
    rows = appeler(f"/rest/v1/avis?select=membre_id,statut&membre_id=in.({','.join(membres)})", config=config) or []
    h = {m: {"publie": 0, "refuse": 0} for m in membres}
    for r in rows:
        if r["statut"] in ("publie", "refuse"):
            h[r["membre_id"]][r["statut"]] += 1
    return h


def file(config=None, fondateur=None):
    """Tout ce qui attend, le plus ancien en tête, prêt pour la page : auteur, historique, photos signées, valeurs de la fiche."""
    config = config or configuration()
    embed = "profils!membre_id(pseudo,role)"  # l'auteur : modere_par mène aussi à profils (PostgREST refuse l'ambiguïté)
    avis = appeler(f"/rest/v1/avis?select=*,{embed}&statut=eq.en_relecture&order=cree_le", config=config) or []
    photos = appeler(f"/rest/v1/photos?select=*,{embed}&statut=eq.en_relecture&order=cree_le", config=config) or []
    suggestions = appeler(f"/rest/v1/suggestions?select=*,{embed}&statut=eq.en_relecture&order=cree_le", config=config) or []
    signalements = appeler(f"/rest/v1/signalements?select=*,{embed}&statut=eq.a_traiter&order=cree_le", config=config) or []
    h = historique([x["membre_id"] for x in avis + photos + suggestions], config)
    fondateur = fondateur if fondateur is not None else attributs_mouillage.corrections()
    for x in avis + photos + suggestions + signalements:
        p = x.pop("profils", None) or {}
        x["pseudo"], x["role"] = p.get("pseudo") or "membre supprimé", p.get("role") or ""
        x["historique"] = h.get(x.get("membre_id"), {"publie": 0, "refuse": 0})
    for x in avis:
        x["fiche"] = {c: v for c, v in fondateur.get(x["ext_key"], {}).items() if c in x.get("criteres", {})}
        x["traduction_fr"] = None
    etrangers = [str(x["id"]) for x in avis if x.get("texte") and x.get("langue") != "fr"]
    if etrangers:  # etl/traduire_avis.py traduit en français ce qui attend en relecture (docs/AVIS.md §5)
        for t in appeler(f"/rest/v1/avis_traductions?select=avis_id,texte&langue=eq.fr&avis_id=in.({','.join(etrangers)})", config=config) or []:
            for x in avis:
                if x["id"] == t["avis_id"]:
                    x["traduction_fr"] = t["texte"]
    for x in photos:
        try:
            x["url"] = signer(x["chemin"], config)
        except ValueError:
            x["url"] = ""
    joindre_photos(avis, config)
    return {"avis": avis, "photos": photos, "suggestions": suggestions, "signalements": signalements,
            "total": len(avis) + len(photos) + len(suggestions) + len(signalements), "libelles": libelles()}


def lister_avis(statut=None, config=None):
    """La vue « Avis » de l'admin : les derniers avis (tous, ou d'un statut), avec auteur, historique et valeurs de la fiche,
    plus le compte par statut sur l'ensemble."""
    config = config or configuration()
    filtre = f"&statut=eq.{statut}" if statut in STATUTS_AVIS else ""
    avis = appeler(f"/rest/v1/avis?select=*,profils!membre_id(pseudo,role)&order=cree_le.desc&limit={LIMITE_AVIS}{filtre}", config=config) or []
    comptes = {s: 0 for s in STATUTS_AVIS}
    for r in appeler("/rest/v1/avis?select=statut", config=config) or []:
        comptes[r["statut"]] = comptes.get(r["statut"], 0) + 1
    h = historique([x["membre_id"] for x in avis], config)
    fondateur = attributs_mouillage.corrections()
    for x in avis:
        p = x.pop("profils", None) or {}
        x["pseudo"], x["role"] = p.get("pseudo") or "membre supprimé", p.get("role") or ""
        x["historique"] = h.get(x.get("membre_id"), {"publie": 0, "refuse": 0})
        x["fiche"] = {c: v for c, v in fondateur.get(x["ext_key"], {}).items() if c in x.get("criteres", {})}
        x["traduction_fr"] = None
    joindre_photos(avis, config)
    return {"avis": avis, "comptes": comptes, "total": sum(comptes.values()), "libelles": libelles()}


def decider(entree, config=None):
    """Une décision : {genre, id, action, motif?, texte?, reponse?} → la ligne mise à jour."""
    genre, action = entree.get("genre"), entree.get("action")
    if genre not in ACTIONS or action not in ACTIONS[genre]:
        raise ValueError("Décision inconnue.")
    try:
        id_ = int(entree.get("id"))
    except (TypeError, ValueError):
        raise ValueError("Identifiant manquant.") from None
    statut = ACTIONS[genre][action]
    corps = {"statut": statut}
    if genre == "signalement":
        corps["reponse"] = (entree.get("reponse") or "").strip() or None
    else:
        motif = (entree.get("motif") or "").strip()
        if statut == "refuse" and not motif:
            raise ValueError("Un refus porte un motif : le membre le lit dans son espace.")
        corps["motif_refus"] = motif[:500] if statut in ("refuse", "retire") and motif else None
    if genre == "suggestion" and action == "accepter" and entree.get("place_ext_key"):
        corps["place_ext_key"] = str(entree["place_ext_key"])[:200]
    if action == "corriger":
        texte = (entree.get("texte") or "").strip()
        if not texte or len(texte) > 2000:
            raise ValueError("Le texte corrigé fait 1 à 2 000 caractères.")
        corps["texte"] = texte
    rows = appeler(f"/rest/v1/{TABLES[genre]}?id=eq.{id_}", "PATCH", corps, prefer="return=representation", config=config)
    if not rows:
        raise ValueError("Cette entrée n'existe plus.")
    return rows[0]
