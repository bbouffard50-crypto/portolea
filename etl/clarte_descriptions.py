"""python3 etl/clarte_descriptions.py

Clarté des descriptions de mouillage (D025) : chaque passage des guides est noté sans LLM, phrase par phrase, pour
dire au fondateur lesquels se lisent comme une liste de mots plutôt que comme un texte pour un marin.
Sortie : data/review/descriptions-a-relire.csv (lieu, nom, zone, phrases, fragments, jargon, verdict, texte) et un résumé.
"""
import csv
import difflib
import re
import sys
from collections import Counter
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "site"))
import attributs_mouillage as am  # noqa: E402
import donnees  # noqa: E402
import fiche_auto  # noqa: E402
import page_lieu  # noqa: E402

SORTIE = RACINE / "data/review/descriptions-a-relire.csv"
COLONNES = ["lieu", "nom", "zone", "reecrite", "similarite", "phrases", "fragments", "jargon", "verdict", "texte"]
# Une phrase sans l'un de ces verbes (impératif en -ez, participe prédicat ou « à + infinitif » compris) est tenue pour un fragment.
VERBE = re.compile(r"\b(est|sont|a|ont|était|peut|peuvent|faut|reste|restent|offre|offrent|permet|permettent|donne|donnent|"
                   r"trouve|trouvent|mouille|mouillent|propose|proposent|demande|demandent|prévoir|éviter|préférer|compter|"
                   r"arrive|existe|accueille|accueillent|tient|tiennent|dispose|disposent|sert|servent|ferme|ouvre|vaut|valent|"
                   r"passe|passent|rentre|entre|suffit|devient|dépend|manque|convient|protège|abrite|abritent|tombe|impose|"
                   r"autorise|interdit|exige|attend|coûte|couvre|borde|domine|relie|mène|conduit|débouche|se fait|se font|"
                   r"va|vont|fait|font|part|partent|met|mettent|prend|prennent|sert|servent|descend|lève|gêner|gênent|"
                   r"il y a|n['’]y a|y a\b|\w+ez|\w+(ée?s?|us?|is?) (de|par|dans|sur|en|à|au|aux|pour|sans|hors|seulement|que)|"
                   r"à (\w+er|\w+ir|prendre|vendre|confirmer))\b", re.I)
JARGON = re.compile(r"signalée?s?\b|confirmée?s?\b|évoquée?s?\b|rapportée?s?\b|à vérifier|non vérifi|indicati(f|ve)s?\b|"
                    r"à confirmer|non confirm|par défaut|repérée?s?\b", re.I)


def texte_affiche(passage):
    """Ce que la fiche montre du passage : la cellule d'amarrage et les autres, sans références."""
    return " ".join(am.nettoyer(page_lieu.sans_references(t)) for _, t in passage["colonnes"] if t)


def noter(texte):
    """(phrases, fragments, jargon, verdict) d'un texte de fiche."""
    phrases = [p.strip() for p in re.split(r"(?<=[.!?])\s", texte) if p.strip()]  # un « ; » joint deux propositions d'une phrase
    fragments = sum(1 for p in phrases if len(p.split()) <= 3 or not VERBE.search(p))
    jargon = len(JARGON.findall(texte))
    if not phrases:
        verdict = "vide"
    elif fragments > len(phrases) / 2 or jargon >= 3:
        verdict = "à réécrire"
    elif fragments or jargon >= 2:
        verdict = "à relire"
    else:
        verdict = "ok"
    return len(phrases), fragments, jargon, verdict


def lignes():
    d = donnees.charger()
    passages = fiche_auto.passages()
    for lieu in fiche_auto.escales(d, set()):
        if lieu["type"] != "mouillage":
            continue
        z = d["par_cle"][lieu["zone_key"]]
        zone = donnees.imp.PAYS[z["pays"]] if z["niveau"] == "pays" else f'{donnees.imp.PAYS[z["pays"]]} · {z["nom"]}'
        source = passages.get(lieu["ext_key"])
        p = fiche_auto.reecrit(source, fiche_auto.descriptions().get(lieu["ext_key"]))
        texte = texte_affiche(p) if p else ""
        n, fragments, jargon, verdict = noter(texte)
        reecrite = p is not source
        similarite = round(difflib.SequenceMatcher(None, texte_affiche(source), texte).ratio(), 2) if reecrite else ""
        yield {"lieu": lieu["ext_key"], "nom": fiche_auto.nom_affiche(d, lieu), "zone": zone, "reecrite": "oui" if reecrite else "",
               "similarite": similarite, "phrases": n, "fragments": fragments, "jargon": jargon, "verdict": verdict, "texte": texte}


def resume(rows):
    verdicts = Counter(r["verdict"] for r in rows)
    o = [f"{len(rows)} descriptions ({sum(1 for r in rows if r['reecrite'])} réécrites) : " + ", ".join(f"{v} {n}" for v, n in verdicts.most_common())]
    par_pays = {}
    for r in rows:
        par_pays.setdefault(r["zone"].split(" · ")[0], Counter())[r["verdict"]] += 1
    for pays, c in sorted(par_pays.items(), key=lambda x: -sum(x[1].values())):
        o.append(f"  {pays:34} à réécrire {c['à réécrire']:3}  à relire {c['à relire']:3}  ok {c['ok']:3}  vide {c['vide']:3}")
    return "\n".join(o)


def run():
    rows = list(lignes())
    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    with SORTIE.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, COLONNES)
        w.writeheader()
        w.writerows(sorted(rows, key=lambda r: ({"à réécrire": 0, "à relire": 1, "vide": 2, "ok": 3}[r["verdict"]], r["zone"], r["nom"])))
    print(resume(rows))
    print(f"→ {SORTIE.relative_to(RACINE)}")
    return rows


if __name__ == "__main__":
    run()
