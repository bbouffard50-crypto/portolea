"""Vidéos à valider par le fondateur, par e-mail (D092, docs/DEPLOIEMENT.md § Vidéos à valider).

Chaque matin, le workflow « Vidéos du jour » (.github/workflows/videos-jour.yml) lance, autour de etl/videos.py :
  appliquer  le choix fait sur la page privée /api/videos (fonction Cloudflare, espace KV CONTACTS) : les vidéos montrées
             sont gardées dans site/contenu/videos-escales.json, sauf les écartées ; une escale vue n'est plus proposée ;
             les mises à jour de fiche montrées (D093) passent dans les fiches, sauf les refusées (relu = non) ;
  publier    sur la page privée ce qui attend : les vidéos (etl/revue_videos.numerotees) et les mises à jour de fiche que
             l'agent des vidéos a tirées des vidéos validées ou ajoutées dans l'admin (etl/videos_faits.py, source « video »,
             relu vide dans data/review/attributs-ia.csv et attributs-ports-ia.csv), en effaçant le choix appliqué ;
  envoyer    s'il reste quelque chose, le mail au fondateur (Resend) : objet clair (« Portolea : N vidéos à valider (M fiches) »,
             « … mises à jour de fiche à valider … ») et lien.
Variables : PORTOLEA_URL (https://portolea.com), VIDEOS_JETON (secret du lien), RESEND_CLE, VIDEOS_DESTINATAIRE.
"""
import hashlib
import html
import json
import os
import sys
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

import completer_ia as ci
import revue_videos as rv

APPLIQUE = Path(os.environ.get("RUNNER_TEMP", "/tmp")) / "videos-applique.txt"  # lot appliqué par ce passage
EXPEDITEUR = "Portolea <videos@portolea.com>"
FICHES_DANS_LE_MAIL = 15
LOT_MAX = 40  # vidéos par mail, escales entières : quelques minutes de tri par jour
MAJ_MAX = 60  # mises à jour de fiche par mail
SORTIES = (("mouillage", ci.SORTIE, ci.CIBLES), ("port", ci.SORTIE_PORT, ci.CIBLES_PORT))


def lien():
    base = os.environ.get("PORTOLEA_URL", "https://portolea.com").rstrip("/")
    return f"{base}/api/videos?t={urllib.parse.quote(os.environ['VIDEOS_JETON'])}"


def api():
    """Adresse et en-tête du workflow : le jeton part en « Authorization: Bearer », jamais dans l'URL (audit D100)."""
    base = os.environ.get("PORTOLEA_URL", "https://portolea.com").rstrip("/")
    return f"{base}/api/videos", {"Authorization": "Bearer " + os.environ["VIDEOS_JETON"]}


def appel(methode, url, corps=None, entetes=None):
    donnees = None if corps is None else json.dumps(corps, ensure_ascii=False).encode()
    requete = urllib.request.Request(url, data=donnees, method=methode,
                                     headers={"Content-Type": "application/json", "User-Agent": "Portolea", **(entetes or {})})
    with urllib.request.urlopen(requete, timeout=60) as reponse:
        brut = reponse.read()
    return json.loads(brut) if brut else None


def attente():
    """Les premières vidéos qui attendent le choix du fondateur (LOT_MAX, escales entières) ; le lot est l'empreinte de
    cette liste, `total` le nombre de vidéos qui attendent en tout."""
    tout = [{"cle": cle, "fiche": escale["fiche"], "nom": escale["nom"], "video": video}
            for _, cle, escale, video in rv.numerotees()]
    videos = []
    for x in tout:
        if len(videos) >= LOT_MAX and x["cle"] != videos[-1]["cle"]:
            break
        videos.append(x)
    maj = propositions()
    cles = [[x["cle"], x["video"]["id"]] for x in videos]
    if maj:  # sans mise à jour, le lot reste celui des vidéos seules
        cles = [cles, [[m["lieu"], m["champ"], m["valeur"]] for m in maj[:MAJ_MAX]]]
    lot = hashlib.sha256(json.dumps(cles).encode()).hexdigest()[:12]
    return {"lot": lot, "date": date.today().isoformat(), "videos": videos, "total": len(tout),
            "maj": maj[:MAJ_MAX], "total_maj": len(maj)}


def noms():
    """{clé de l'escale : (fiche, nom)} d'après les vidéos proposées et validées."""
    res = {}
    for chemin in (rv.CANDIDATS, rv.VALIDEES):
        if chemin.exists():
            for cle, x in json.loads(chemin.read_text(encoding="utf-8")).items():
                if isinstance(x, dict) and x.get("nom"):
                    res[cle] = (x.get("fiche", ""), x["nom"])
    return res


def propositions():
    """Les mises à jour de fiche tirées des vidéos qui attendent le choix du fondateur (D093), par escale."""
    connus, res = noms(), []
    for type_, chemin, cibles in SORTIES:
        for r in ci.lire(chemin):
            if r.get("source") != "video" or r.get("relu", "").strip():
                continue
            fiche, nom = connus.get(r["lieu"], ("", r["lieu"]))
            titre = cibles[r["champ"]][0] if r["champ"] in cibles else r["champ"]
            texte = ci.libelle(r["champ"], r["valeur"], cibles)
            res.append({"type": type_, "lieu": r["lieu"], "fiche": fiche, "nom": nom, "champ": r["champ"], "titre": titre,
                        "valeur": r["valeur"], "texte": texte.rsplit(" (", 1)[0] if r["champ"] in cibles else texte,
                        "url": r.get("url", ""), "justification": r.get("justification", "")})
    return sorted(res, key=lambda m: (m["nom"], m["lieu"], m["titre"]))


def appliquer_maj(maj, refusees, accepter=None):
    """Les mises à jour montrées passent dans les fiches, sauf les refusées (relu = non, plus jamais proposées) ;
    renvoie (acceptées, refusées)."""
    montrees = {"mouillage": set(), "port": set()}
    for rang, m in enumerate(maj):
        montrees[m["type"]].add((rang in refusees, (m["lieu"], m["champ"], m["valeur"])))
    for type_, chemin, _ in SORTIES:
        non = {k for refusee, k in montrees[type_] if refusee}
        if non:
            lignes = ci.lire(chemin)
            for r in lignes:
                if r.get("source") == "video" and not r.get("relu", "").strip() and (r["lieu"], r["champ"], r["valeur"]) in non:
                    r["relu"] = "non"
            ci.ecrire(lignes, chemin)
    if accepter is None:
        import attributs_mouillages
        accepter = {"mouillage": lambda k: attributs_mouillages.accepter_tout(ci.SORTIE, k),
                    "port": lambda k: ci.accepter_ports(ci.SORTIE_PORT, seulement=k)}
    oui = 0
    for type_ in montrees:
        k = {k for refusee, k in montrees[type_] if not refusee}
        if k:
            oui += accepter[type_](k)[0]
    return oui, len(refusees)


def appliquer(liste, ecartees):
    """Garde les vidéos de `liste` dont le rang n'est pas dans `ecartees` ; chaque escale montrée n'est plus proposée."""
    res = json.loads(rv.VALIDEES.read_text(encoding="utf-8")) if rv.VALIDEES.exists() else {}
    gardees = 0
    for rang, x in enumerate(liste):
        deja = res.setdefault(x["cle"], [])
        if rang not in ecartees and x["video"]["id"] not in {v["id"] for v in deja}:
            deja.append(x["video"])
            gardees += 1
    rv.VALIDEES.write_text(json.dumps(res, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return gardees


def pluriel(n, mot, s="s"):
    return f"{n} {mot}{s if n > 1 else ''}"


def courriel(att, adresse):
    """(objet, html, texte) du mail quotidien."""
    maj = att.get("maj") or []
    n, k, fiches = len(att["videos"]), len(maj), {}
    for x in att["videos"]:
        fiches.setdefault(x["fiche"] or x["cle"], [x["nom"], 0, 0])[1] += 1
    for x in maj:
        fiches.setdefault(x["fiche"] or x["lieu"], [x["nom"], 0, 0])[2] += 1
    m = len(fiches)
    def mises(u):
        return "1 mise à jour de fiche" if u == 1 else f"{u} mises à jour de fiche"

    quoi = " et ".join(q for q in (n and pluriel(n, "vidéo"), k and mises(k)) if q)
    objet = f"Portolea : {quoi} à valider ({pluriel(m, 'fiche')})"
    lignes = [f"{nom} : " + ", ".join(q for q in (v and pluriel(v, "vidéo"), u and mises(u).replace(" de fiche", "")) if q)
              for nom, v, u in list(fiches.values())[:FICHES_DANS_LE_MAIL]]
    if m > FICHES_DANS_LE_MAIL:
        lignes.append(f"et {m - FICHES_DANS_LE_MAIL} autres fiches")
    reste, reste_maj = att.get("total", n) - n, att.get("total_maj", k) - k
    phrases = []
    if n:
        phrases.append(f"{pluriel(n, 'vidéo')} YouTube attend{'ent' if n > 1 else ''} votre choix"
                       + (f" (encore {reste} ensuite, dans les prochains mails)" if reste else "") + ".")
    if k:
        phrases.append(f"D'après les vidéos de vos fiches, l'agent propose {mises(k)}"
                       + (f" (encore {reste_maj} ensuite)" if reste_maj else "") + ".")
    intro = " ".join(phrases) + " Rien n'est publié avant votre validation."
    fin = "Ce lien est personnel : ne le transférez pas. Ce mail revient chaque matin tant que quelque chose attend."
    action = "Valider les vidéos" if not k else "Valider les mises à jour" if not n else "Valider les vidéos et les mises à jour"
    bouton = ("display:inline-block;padding:14px 22px;background:#0b4f6c;color:#ffffff;text-decoration:none;"
              "border-radius:8px;font-weight:600")
    corps = ('<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8">'
             '<meta name="viewport" content="width=device-width, initial-scale=1"></head><body>'
             f'<div style="font-family:-apple-system,Segoe UI,Roboto,sans-serif;font-size:16px;line-height:1.5;color:#1b2a33">'
             f"<p>Bonjour,</p><p>{html.escape(intro)}</p>"
             f'<p><a href="{html.escape(adresse)}" style="{bouton}">{html.escape(action)}</a></p>'
             f"<ul>{''.join(f'<li>{html.escape(l)}</li>' for l in lignes)}</ul>"
             f'<p style="font-size:13px;color:#5b6b75">{html.escape(fin)}</p></div></body></html>')
    texte = "\n".join(["Bonjour,", "", intro, "", f"{action} : {adresse}", "", *(f"- {l}" for l in lignes), "", fin])
    return objet, corps, texte


def main(action):
    adresse, jeton = api()
    if action == "appliquer":
        r = appel("GET", adresse + "?quoi=decision", entetes=jeton)
        decision, att = r.get("decision"), r.get("attente")
        if not decision or not att or decision["lot"] != att["lot"]:
            print("Aucun choix à appliquer.")
            return
        gardees = appliquer(att["videos"], set(decision["ecartees"]))
        oui, non = appliquer_maj(att.get("maj") or [], set(decision.get("refusees") or []))
        APPLIQUE.write_text(decision["lot"], encoding="utf-8")
        print(f"Choix du {decision['date'][:10]} appliqué : {gardees} vidéos gardées, {len(decision['ecartees'])} écartées ; "
              f"{oui} mises à jour de fiche acceptées, {non} refusées.")
    elif action == "publier":
        att = attente()
        applique = APPLIQUE.read_text(encoding="utf-8") if APPLIQUE.exists() else None
        appel("PUT", adresse, {"attente": att, "applique": applique}, entetes=jeton)
        print(f"Page privée : {len(att['videos'])} vidéos et {len(att['maj'])} mises à jour à valider (lot {att['lot']}).")
    elif action == "envoyer":
        att = attente()
        if not att["videos"] and not att["maj"]:
            print("Rien à valider : pas de mail.")
            return
        objet, corps, texte = courriel(att, lien())
        appel("POST", "https://api.resend.com/emails",
              {"from": EXPEDITEUR, "to": [os.environ["VIDEOS_DESTINATAIRE"]], "subject": objet, "html": corps, "text": texte},
              {"Authorization": "Bearer " + os.environ["RESEND_CLE"]})
        print(f"Mail envoyé : {objet}")
    else:
        sys.exit("Usage : python3 etl/videos_validation.py appliquer|publier|envoyer")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "")
