"""IndexNow (D084) : signale à Bing, et par lui à ChatGPT, Copilot et Yandex, les pages de production qui ont changé.

Usage : python3 etl/indexnow.py          les adresses des sitemaps de dist/ datées d'aujourd'hui (lastmod), toutes langues
        python3 etl/indexnow.py --tout   toutes les adresses (premier envoi, au lancement)
        python3 etl/indexnow.py --essai  affiche ce qui serait envoyé, sans rien envoyer

Lancé par .github/workflows/construire.yml après une publication en production seulement (dev n'est pas référencé).
La clé n'est pas un secret : le protocole la publie à la racine du site (CLE.txt, écrit par site/build.py).
"""
import json
import os
import re
import sys
import urllib.request
from datetime import date
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
CLE = "8e1c608720065887eea4e5786d7f0c09"
POINT = "https://api.indexnow.org/indexnow"
PAR_ENVOI = 10000  # limite du protocole


def adresses(dist, jour=None):
    """Les <loc> des sitemaps par langue, celles dont le lastmod vaut `jour` (toutes si jour est None)."""
    res = []
    for plan in sorted(Path(dist).glob("sitemap-*.xml")):
        for loc, lastmod in re.findall(r"<loc>([^<]+)</loc><lastmod>([^<]*)</lastmod>", plan.read_text(encoding="utf-8")):
            if jour is None or lastmod == jour:
                res.append(loc)
    return res


def envoyer(urls, site):
    hote = re.sub(r"^https?://", "", site).rstrip("/")
    for i in range(0, len(urls), PAR_ENVOI):
        corps = json.dumps({"host": hote, "key": CLE, "keyLocation": f"{site.rstrip('/')}/{CLE}.txt",
                            "urlList": urls[i:i + PAR_ENVOI]}).encode("utf-8")
        req = urllib.request.Request(POINT, corps, {"Content-Type": "application/json; charset=utf-8"})
        with urllib.request.urlopen(req, timeout=60) as r:
            print(f"IndexNow : {len(urls[i:i + PAR_ENVOI])} adresses, réponse {r.status}")


def main(args):
    site = os.environ.get("PORTOLEA_URL", "")
    if not site or "example" in site:
        print("IndexNow : PORTOLEA_URL n'est pas le vrai domaine, rien à envoyer")
        return
    urls = adresses(RACINE / "dist", None if "--tout" in args else date.today().isoformat())
    if not urls:
        print("IndexNow : aucune page changée aujourd'hui")
    elif "--essai" in args:
        print(f"IndexNow (essai) : {len(urls)} adresses, dont {urls[:3]}")
    else:
        envoyer(urls, site)


if __name__ == "__main__":
    main(sys.argv[1:])
