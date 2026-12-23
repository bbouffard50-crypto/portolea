"""Date de la dernière mise à jour des fiches (D076).

La date d'une fiche ne change que si l'empreinte de son contenu change : une fiche reconstruite à l'identique garde sa date.
Le registre {chemin de la fiche : {"empreinte", "date"}} est dans contenu/maj-fiches.json ; seule la tâche de nuit l'écrit
(.github/workflows/site-nuit.yml, qui le garde sur la branche `donnees`). Les blocs rapides (météo, sargasses…) sont lus par la page : hors empreinte.
"""
import hashlib
import json
import os
import re
from datetime import date
from pathlib import Path

from composants import date_fr

REGISTRE = Path(__file__).resolve().parent / "contenu/maj-fiches.json"
MARQUE = '<p class="l-maj" data-maj></p>'  # posée par page_lieu.bloc_corrections, remplie ici
HORS, FIN = "<!--maj:hors-->", "<!--/maj:hors-->"  # encadrent ce qui ne parle pas de la fiche : hors empreinte, puis retirés (23/12)
NOUVEAU = None  # registre mis à jour par le dernier dater(), écrit par build.py


def lire():
    return json.loads(REGISTRE.read_text(encoding="utf-8")) if REGISTRE.exists() else {}


def hors(fragment):
    """Un bloc qui ne date pas la fiche : voisins et leurs notes, rang, avis aux voyageurs."""
    return f"{HORS}{fragment}{FIN}" if fragment else fragment


def durable(contenu):
    """Ce qui date une fiche : son <main>, sans les blocs `hors` ; l'entête, le pied et les scripts, communs à toutes les pages,
    n'en font pas partie (23/12 : avant, chaque gabarit retouché redatait tout le site)."""
    m = re.search(r"<main\b.*?</main>", contenu, re.S)
    return re.sub(f"{re.escape(HORS)}.*?{re.escape(FIN)}", "", m.group(0) if m else contenu, flags=re.S)


def dater(pages, registre, aujourdhui):
    """Remplit la marque de chaque page qui la porte ; renvoie le registre mis à jour."""
    nouveau = {}
    for page in pages:
        if MARQUE not in page["contenu"]:
            continue
        empreinte = hashlib.sha256(durable(page["contenu"]).encode("utf-8")).hexdigest()[:16]
        ancien = registre.get(page["relatif"], {})
        # une fiche du registre d'avant le 23/12 (clé « empreinte », page entière) garde sa date : rien ne dit qu'elle a changé
        quand = ancien["date"] if ancien and (ancien.get("durable") == empreinte or "durable" not in ancien) else aujourdhui.isoformat()
        nouveau[page["relatif"]] = {"durable": empreinte, "date": quand}
        texte = f'<p class="l-maj">Fiche mise à jour le <time datetime="{quand}">{date_fr(quand)}</time></p>'
        page["maj"] = quand  # lastmod du sitemap
        page["contenu"] = re.sub(r'"dateModified": "[^"]*"', f'"dateModified": "{quand}"',  # JSON-LD = date affichée
                                 page["contenu"].replace(MARQUE, texte).replace(HORS, "").replace(FIN, ""))  # marques retirées : rien pour i18n
        if page.get("contenu_apercu"):
            page["contenu_apercu"] = page["contenu_apercu"].replace(MARQUE, texte).replace(HORS, "").replace(FIN, "")
    return nouveau


def appliquer(pages):
    global NOUVEAU
    NOUVEAU = dater(pages, lire(), date.today())


def ecrire():
    """Seule la tâche de nuit tient le registre (PORTOLEA_REGISTRE_MAJ=1, branche `donnees`) : un build local calcule
    les dates sans le réécrire."""
    if NOUVEAU is not None and os.environ.get("PORTOLEA_REGISTRE_MAJ") == "1":
        REGISTRE.write_text(json.dumps(NOUVEAU, ensure_ascii=False, indent=0, sort_keys=True) + "\n", encoding="utf-8")
