"""Vidéos à valider par le fondateur, par e-mail (D092, docs/DEPLOIEMENT.md § Vidéos à valider).

Chaque matin, le workflow « Vidéos du jour » (.github/workflows/videos-jour.yml) lance, autour de etl/videos.py :
  appliquer  le choix fait sur la page privée /api/videos (fonction Cloudflare, espace KV CONTACTS) : les vidéos montrées
             sont gardées dans site/contenu/videos-escales.json, sauf les écartées ; une escale vue n'est plus proposée ;
  publier    sur la page privée les vidéos qui attendent (etl/revue_videos.numerotees), en effaçant le choix appliqué ;
  envoyer    s'il en reste, le mail au fondateur (Resend) : objet « Portolea : N vidéos à valider (M fiches) » et lien.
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

import revue_videos as rv

APPLIQUE = Path(os.environ.get("RUNNER_TEMP", "/tmp")) / "videos-applique.txt"  # lot appliqué par ce passage
EXPEDITEUR = "Portolea <videos@portolea.com>"
FICHES_DANS_LE_MAIL = 15
LOT_MAX = 40  # vidéos par mail, escales entières : quelques minutes de tri par jour


def lien():
    base = os.environ.get("PORTOLEA_URL", "https://portolea.com").rstrip("/")
    return f"{base}/api/videos?t={urllib.parse.quote(os.environ['VIDEOS_JETON'])}"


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
    lot = hashlib.sha256(json.dumps([[x["cle"], x["video"]["id"]] for x in videos]).encode()).hexdigest()[:12]
    return {"lot": lot, "date": date.today().isoformat(), "videos": videos, "total": len(tout)}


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


def courriel(att, adresse):
    """(objet, html, texte) du mail quotidien."""
    n, fiches = len(att["videos"]), {}
    for x in att["videos"]:
        fiches.setdefault(x["fiche"], [x["nom"], 0])[1] += 1
    m = len(fiches)
    objet = f"Portolea : {n} vidéo{'s' if n > 1 else ''} à valider ({m} fiche{'s' if m > 1 else ''})"
    lignes = [f"{nom} : {k} vidéo{'s' if k > 1 else ''}" for nom, k in list(fiches.values())[:FICHES_DANS_LE_MAIL]]
    if m > FICHES_DANS_LE_MAIL:
        lignes.append(f"et {m - FICHES_DANS_LE_MAIL} autres fiches")
    reste = att.get("total", n) - n
    intro = (f"{n} vidéo{'s' if n > 1 else ''} YouTube attend{'ent' if n > 1 else ''} votre choix"
             + (f" (encore {reste} ensuite, dans les prochains mails)" if reste else "")
             + ". Rien n'est publié avant votre validation.")
    fin = "Ce lien est personnel : ne le transférez pas. Ce mail revient chaque matin tant que des vidéos attendent."
    bouton = ("display:inline-block;padding:14px 22px;background:#0b4f6c;color:#ffffff;text-decoration:none;"
              "border-radius:8px;font-weight:600")
    corps = ('<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8">'
             '<meta name="viewport" content="width=device-width, initial-scale=1"></head><body>'
             f'<div style="font-family:-apple-system,Segoe UI,Roboto,sans-serif;font-size:16px;line-height:1.5;color:#1b2a33">'
             f"<p>Bonjour,</p><p>{html.escape(intro)}</p>"
             f'<p><a href="{html.escape(adresse)}" style="{bouton}">Valider les vidéos</a></p>'
             f"<ul>{''.join(f'<li>{html.escape(l)}</li>' for l in lignes)}</ul>"
             f'<p style="font-size:13px;color:#5b6b75">{html.escape(fin)}</p></div></body></html>')
    texte = "\n".join(["Bonjour,", "", intro, "", f"Valider les vidéos : {adresse}", "", *(f"- {l}" for l in lignes), "", fin])
    return objet, corps, texte


def main(action):
    adresse = lien()
    if action == "appliquer":
        r = appel("GET", adresse + "&quoi=decision")
        decision, att = r.get("decision"), r.get("attente")
        if not decision or not att or decision["lot"] != att["lot"]:
            print("Aucun choix à appliquer.")
            return
        gardees = appliquer(att["videos"], set(decision["ecartees"]))
        APPLIQUE.write_text(decision["lot"], encoding="utf-8")
        print(f"Choix du {decision['date'][:10]} appliqué : {gardees} vidéos gardées, {len(decision['ecartees'])} écartées.")
    elif action == "publier":
        att = attente()
        applique = APPLIQUE.read_text(encoding="utf-8") if APPLIQUE.exists() else None
        appel("PUT", adresse, {"attente": att, "applique": applique})
        print(f"Page privée : {len(att['videos'])} vidéos à valider (lot {att['lot']}).")
    elif action == "envoyer":
        att = attente()
        if not att["videos"]:
            print("Aucune vidéo à valider : pas de mail.")
            return
        objet, corps, texte = courriel(att, adresse)
        appel("POST", "https://api.resend.com/emails",
              {"from": EXPEDITEUR, "to": [os.environ["VIDEOS_DESTINATAIRE"]], "subject": objet, "html": corps, "text": texte},
              {"Authorization": "Bearer " + os.environ["RESEND_CLE"]})
        print(f"Mail envoyé : {objet}")
    else:
        sys.exit("Usage : python3 etl/videos_validation.py appliquer|publier|envoyer")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "")
