"""Agrège les CSV des vérificateurs : verdicts, grades, par lieu et par catégorie."""
import csv, glob, collections, sys
from pathlib import Path
D = Path(__file__).parent / "resultats"
rows = []
for f in sorted(D.glob("lot-*.csv")):
    with open(f, encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh, delimiter=";"):
            if r.get("lieu_slug"): r["_lot"] = f.stem; rows.append(r)
print("faits", len(rows))
def tab(cle, titre):
    c = collections.defaultdict(collections.Counter)
    for r in rows: c[r[cle]][r["verdict"]] += 1
    print(f"\n## {titre}"); print("| | n | confirmé | contredit | partiel | introuvable | non vérifiable |"); print("|---|---|---|---|---|---|---|")
    for k, v in sorted(c.items(), key=lambda kv: -sum(kv[1].values())):
        n = sum(v.values()); print(f"| {k[:60]} | {n} | {v['confirme']} | {v['contredit']} | {v['partiel']} | {v['introuvable']} | {v['non_verifiable']} |")
tab("lieu_slug", "Par lieu"); tab("categorie", "Par catégorie")
print("\n## Grades"); print(collections.Counter(r["grade"] for r in rows))
print("\n## Grade × verdict")
gv = collections.defaultdict(collections.Counter)
for r in rows: gv[r["grade"]][r["verdict"]] += 1
for g in "ABCX0": print(g, dict(gv[g]))
print("\n## Origine réelle × verdict")
ov = collections.defaultdict(collections.Counter)
for r in rows: ov[r["origine_reelle"][:30]][r["verdict"]] += 1
for k, v in sorted(ov.items(), key=lambda kv: -sum(kv[1].values())): print(k, dict(v))
print("\n## Mono-source (nb_sources_indep ≤ 1) :", sum(1 for r in rows if r["nb_sources_indep"].strip() in ("0", "1")), "/", len(rows))
print("\n## Contredits")
for r in rows:
    if r["verdict"] == "contredit": print(f"- [{r['lieu_slug'][:30]}] {r['categorie']} : « {r['fait_publie'][:90]} » → {r['valeur_trouvee'][:90]} ({r['grade']}, {r['sources'][:80]})")
