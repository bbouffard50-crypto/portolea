"""Drapeaux des pays et pavillons de courtoisie, depuis Wikidata (P41) et Wikimedia Commons.

Usage : python3 etl/drapeaux.py   (après etl/wikidata_zones.py, dont il reprend les identifiants Wikidata)
  Pavillon de courtoisie : le drapeau du pays s'il est indépendant ; dans un territoire, celui de l'État souverain
  (France, États-Unis, Pays-Bas) et, pour un territoire britannique, le Red Ensign. Règle d'usage, à confirmer sur place.
  Écrit site/assets/drapeaux/<code>.png (vignettes Commons de 120 px) et data/raw/wikidata/drapeaux.json
  (fichier Commons, licence, auteur : pour la page Crédits).
  Drapeaux de langue (mini-fiche des zones sur la carte de l'accueil) : LANGUES, mêmes vignettes.
"""
import json
import subprocess
import sys
import time
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "etl"))
import wikidata_zones as wd  # noqa: E402

COMMONS = "https://commons.wikimedia.org/w/api.php"
DOSSIER = RACINE / "site/assets/drapeaux"
SORTIE = RACINE / "data/raw/wikidata/drapeaux.json"
LARGEUR = 120  # vignette standard de Commons : 60 px affichés, écran haute densité compris
# Pavillon de courtoisie des territoires : code du drapeau à hisser (fichier Commons quand il n'est pas celui d'un pays).
SOUVERAIN = {"Q142": "FR", "Q30": "US", "Q29999": "NL", "Q55": "NL", "Q145": "GB"}
AUTRES = {"FR": "Flag of France.svg", "US": "Flag of the United States.svg", "NL": "Flag of the Netherlands.svg",
          "GB": "Civil Ensign of the United Kingdom.svg"}
NOM_AUTRES = {"FR": "Drapeau français", "US": "Drapeau américain", "NL": "Drapeau néerlandais", "GB": "Red Ensign britannique"}
# Langue -> (code du drapeau qui la figure, fichier Commons). Les créoles et le papiamento n'ont pas de drapeau : texte seul.
LANGUES = {"anglais": ("EN", "Flag of the United Kingdom.svg"), "français": ("FR", "Flag of France.svg"),
           "espagnol": ("ES", "Flag of Spain.svg"), "néerlandais": ("NL", "Flag of the Netherlands.svg"),
           # D114 : langues des nouveaux bassins qui ont un drapeau d'État (celui du pays, même fichier)
           "portugais": ("PT", "Flag of Portugal.svg"), "italien": ("IT", "Flag of Italy.svg"), "turc": ("TR", "Flag of Turkey.svg"),
           "indonésien": ("ID", "Flag of Indonesia.svg"),
           # D122 : langues des pays des 600 escales OpenStreetMap (le drapeau du pays où elle est seule langue d'État)
           "grec": ("GR", "Flag of Greece.svg"), "croate": ("HR", "Flag of Croatia.svg"), "slovène": ("SI", "Flag of Slovenia.svg"),
           "albanais": ("AL", "Flag of Albania.svg"), "monténégrin": ("ME", "Flag of Montenegro.svg"), "maltais": ("MT", "Flag of Malta.svg"),
           "malgache": ("MG", "Flag of Madagascar.svg"), "thaï": ("TH", "Flag of Thailand.svg"), "malais": ("MY", "Flag of Malaysia.svg")}


def drapeau_actuel(element):
    """Le drapeau en vigueur : rang préféré, sinon une valeur sans date de fin."""
    vals = wd.valeurs(element, "P41")
    actuels = [a for a in vals if "P582" not in a.get("qualifiers", {})]
    return wd.valeur((actuels or vals)[0]) if vals else None


def courtoisie(code, element):
    """Code du pavillon de courtoisie : le pays lui-même, ou son État souverain (P17)."""
    souverains = [wd.valeur(a)["id"] for a in wd.valeurs(element, "P17")]
    if not souverains or element["id"] in souverains:
        return code
    return next((SOUVERAIN[q] for q in souverains if q in SOUVERAIN), code)


def texte(meta, cle):
    """Valeur d'extmetadata sans balises HTML."""
    import re
    return re.sub(r"<[^>]+>", "", meta.get(cle, {}).get("value", "")).strip() or None


def main():
    pays = json.loads(wd.SORTIE.read_text(encoding="utf-8"))
    elements = wd.entites(sorted({f["wikidata"] for f in pays.values()}))
    fichiers, res = {}, {}
    for code, f in sorted(pays.items()):
        el = elements[f["wikidata"]]
        fichiers[code] = drapeau_actuel(el)
        res[code] = {"courtoisie": courtoisie(code, el)}
    fichiers.update({k: v for k, v in AUTRES.items() if any(r["courtoisie"] == k for r in res.values())})
    fichiers.update({code: fichier for code, fichier in LANGUES.values()})
    titres = {k: f"File:{v}" for k, v in fichiers.items() if v}
    infos = {}
    liste = sorted(set(titres.values()))
    for i in range(0, len(liste), 50):
        reponse = wd.appel(COMMONS, action="query", titles="|".join(liste[i:i + 50]), prop="imageinfo",
                           iiprop="url|extmetadata", iiurlwidth=LARGEUR)
        normal = {n["to"]: n["from"] for n in reponse["query"].get("normalized", [])}
        for page in reponse["query"]["pages"].values():
            if "imageinfo" in page:
                infos[normal.get(page["title"], page["title"])] = page["imageinfo"][0]
    DOSSIER.mkdir(parents=True, exist_ok=True)
    credits = {}
    for code, titre in sorted(titres.items()):
        info = infos.get(titre)
        if not info:
            print(f"{code} : {titre} introuvable sur Commons")
            continue
        time.sleep(1)
        subprocess.run(["curl", "-sS", "--fail", "-m", "60", "-A", wd.AGENT, "-o", str(DOSSIER / f"{code}.png"), info["thumburl"]], check=True)
        meta = info.get("extmetadata", {})
        credits[code] = {"fichier": titre[5:], "page": info["descriptionurl"], "licence": texte(meta, "LicenseShortName"),
                         "auteur": texte(meta, "Artist")}
    for code, r in res.items():
        r.update(credits.get(code, {}))
        r["nom_courtoisie"] = NOM_AUTRES.get(r["courtoisie"])
    res["_courtoisie"] = {k: credits.get(k) for k in AUTRES if k in credits}
    res["_langues"] = {code: credits.get(code) for code, _ in LANGUES.values() if code in credits}
    SORTIE.write_text(json.dumps(res, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"{len(credits)} drapeaux dans {DOSSIER.relative_to(RACINE)} ; licences : {sorted({c['licence'] for c in credits.values()})}")


if __name__ == "__main__":
    main()
