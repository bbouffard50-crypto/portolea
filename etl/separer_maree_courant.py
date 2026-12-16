"""D118 : sépare l'ancien fait « Marée ou courant » en deux faits, « Marée » et « Courant ».

Étape 1 (page) : python3 etl/separer_maree_courant.py
  Pour chaque lieu marqué « oui », propose Marée et Courant d'après le texte des guides, les justifications de l'agent
  (attributs-ia.csv, attributs-ports-ia.csv) et le marnage calculé (data/marees/constantes.json) ; écrit
  data/review/maree-courant.html, où le fondateur coche et télécharge maree-courant.csv.
Étape 2 (application) : python3 etl/separer_maree_courant.py --appliquer ~/Downloads/maree-courant.csv
  Écrit les colonnes maree, courant et courant_detail des deux CSV d'attributs, sans toucher aux autres cellules
  (fins de ligne gardées ; colonnes ajoutées juste après maree si elles manquent).
"""
import csv
import html
import io
import json
import re
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "site"))
import attributs_mouillage as am  # noqa: E402
import fiche_auto  # noqa: E402

REVUE = RACINE / "data/review"
CSVS = {"mouillage": REVUE / "attributs-mouillages.csv", "port": REVUE / "attributs-ports.csv"}
IA = (REVUE / "attributs-ia.csv", REVUE / "attributs-ports-ia.csv")
MAREES = RACINE / "data/marees/constantes.json"
PAGE = REVUE / "maree-courant.html"
MARNAGE_FORT, MARNAGE_FAIBLE = 1.0, 0.5  # m


def phrases(texte, motif):
    return [p.strip() for p in re.split(r"(?<=[.;!?])\s+", texte) if motif.search(p)]


def chaines(x):
    """Les textes d'un passage des guides (chaîne, ou titre, colonnes et contexte imbriqués)."""
    if isinstance(x, str):
        return [x if x.rstrip().endswith((".", ";", "!", "?")) else x + "."]
    if isinstance(x, dict):
        x = list(x.values())
    return [c for y in (x or ()) for c in chaines(y)]


def indices(lieu, passage, ia):
    """Les phrases qui parlent de marée ou de courant, du guide puis de l'agent."""
    motif = re.compile(am.MAREE_OUI.pattern + "|" + am.COURANT_OUI.pattern, re.I)
    texte = " ".join(chaines(passage))
    return [("guide", p) for p in phrases(am.nettoyer(texte), motif)][:4] + [("agent", j) for j in ia.get(lieu, [])]


def proposer(textes, marnage):
    t = " ".join(x for _, x in textes)
    sans_cm = re.sub(r"courants? de mar[ée]e|à (?:toute|n['’]importe quelle) mar[ée]e", "", t, flags=re.I)
    maree = bool(am.MAREE_OUI.search(sans_cm)) and not am.MAREE_NON.search(t)
    courant = bool(am.COURANT_OUI.search(t)) and not am.COURANT_NON.search(t)
    if marnage is not None and marnage >= MARNAGE_FORT:
        maree = True
    if not maree and not courant:  # rien de lisible : l'ancien « oui » reste une marée, à trancher
        maree = True
    doute = (not textes) or (maree and marnage is not None and marnage < MARNAGE_FAIBLE and not am.MAREE_OUI.search(sans_cm))
    return maree, courant, doute


def lignes():
    ia = {}
    for f in IA:
        for r in csv.DictReader(f.open(encoding="utf-8-sig")):
            if r["champ"] == "maree" and r["valeur"] == "oui" and r.get("justification"):
                ia.setdefault(r["lieu"], []).append(r["justification"])
    marees = json.loads(MAREES.read_text(encoding="utf-8")) if MAREES.exists() else {}
    passages = fiche_auto.passages()
    o = []
    for genre, f in CSVS.items():
        for r in csv.DictReader(f.open(encoding="utf-8-sig")):
            if "oui" not in (r.get("maree"), r.get("maree_auto")) or r.get("maree") in ("non", "-"):
                continue
            m = marees.get(r["lieu"], {}).get("marnage")
            textes = indices(r["lieu"], passages.get(r["lieu"]), ia)
            maree, courant, doute = proposer(textes, m)
            o.append({"lieu": r["lieu"], "nom": r["nom"], "zone": r["zone"], "genre": genre, "marnage": m, "textes": textes,
                      "maree": maree, "courant": courant, "doute": doute, "detail": r.get("courant_detail", "")})
    return sorted(o, key=lambda x: (not x["doute"], x["zone"], x["nom"]))


def page(rows):
    e = html.escape
    corps = []
    for i, r in enumerate(rows):
        m = "—" if r["marnage"] is None else f'{r["marnage"]:.1f} m'.replace(".", ",")
        textes = "".join(f'<li><b>{s}</b> {e(t)}</li>' for s, t in r["textes"]) or "<li><i>Aucun texte : l’ancien « oui » vient d’une saisie.</i></li>"
        corps.append(
            f'<tr class="{"doute" if r["doute"] else ""}" data-lieu="{e(r["lieu"])}"><td><b>{e(r["nom"])}</b><br><small>{e(r["zone"])} · {r["genre"]}</small>'
            f'{"<br><span class=d>à trancher</span>" if r["doute"] else ""}</td><td class=n>{m}</td><td><ul>{textes}</ul></td>'
            f'<td><label><input type=checkbox name=maree {"checked" if r["maree"] else ""}> Marée</label><br>'
            f'<label><input type=checkbox name=courant {"checked" if r["courant"] else ""}> Courant</label><br>'
            f'<input name=detail placeholder="Courant : de marée ou permanent, force, quand passer" value="{e(r["detail"])}"></td></tr>')
    return f"""<!doctype html><html lang=fr><meta charset=utf-8><title>Marée ou courant : à valider</title>
<style>body{{font:15px/1.4 system-ui;margin:24px;max-width:1200px}}table{{border-collapse:collapse;width:100%}}td,th{{border-bottom:1px solid #ddd;padding:8px;vertical-align:top;text-align:left}}
.doute{{background:#fff7e0}}.d{{color:#b45309;font-weight:600}}.n{{white-space:nowrap}}ul{{margin:0;padding-left:16px}}input[name=detail]{{width:260px;margin-top:6px}}
button{{position:sticky;top:8px;font-size:16px;padding:10px 18px;background:#0e7490;color:#fff;border:0;border-radius:8px;cursor:pointer}}</style>
<h1>Marée ou courant : {len(rows)} lieux à valider</h1>
<p><b>Marée</b> = l’eau monte et descend (profondeur, seuil, fond qui découvre). <b>Courant</b> = l’eau se déplace (passe, chenal, tenue au mouillage).
Les cases sont pré-cochées d’après le texte des guides et le marnage calculé (modèle EOT20 : plus grande marée de 2027). En jaune : les cas douteux, en tête.
Décochez ce qui est faux, ajoutez si vous voulez une précision sur le courant, puis téléchargez le fichier et renvoyez-le-moi.</p>
<button onclick="telecharger()">Télécharger maree-courant.csv</button>
<table><tr><th>Lieu</th><th>Marnage calculé</th><th>Ce que disent les sources</th><th>Votre choix</th></tr>{"".join(corps)}</table>
<script>function telecharger(){{var l=['lieu,maree,courant,courant_detail'];document.querySelectorAll('tr[data-lieu]').forEach(function(t){{
var q=function(n){{return t.querySelector('[name='+n+']')}};var c=function(v){{return '"'+String(v).replace(/"/g,'""')+'"'}};
l.push([c(t.dataset.lieu),q('maree').checked?'oui':'non',q('courant').checked?'oui':'non',c(q('detail').value.trim())].join(','))}});
var a=document.createElement('a');a.href=URL.createObjectURL(new Blob([l.join('\\n')+'\\n'],{{type:'text/csv'}}));a.download='maree-courant.csv';a.click()}}</script></html>"""


def appliquer(fichier):
    choix = {r["lieu"]: r for r in csv.DictReader(open(fichier, encoding="utf-8-sig"))}
    for f in CSVS.values():
        brut = f.read_bytes().decode("utf-8")
        fin = "\r\n" if "\r\n" in brut else "\n"
        lecteur = csv.DictReader(io.StringIO(brut, newline=""))
        colonnes = list(lecteur.fieldnames)
        for c in ("courant_detail", "courant", "courant_auto"):  # insérées dans l'ordre après maree
            if c not in colonnes:
                colonnes.insert(colonnes.index("maree") + 1, c)
        rows = list(lecteur)
        for r in rows:
            if r["lieu"] in choix:
                c = choix[r["lieu"]]
                r["maree"], r["courant"], r["courant_detail"] = c["maree"], c["courant"], c["courant_detail"]
        sortie = io.StringIO(newline="")
        w = csv.DictWriter(sortie, colonnes, lineterminator=fin, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
        f.write_bytes(sortie.getvalue().encode("utf-8"))
        print(f"{f.name} : {sum(r['lieu'] in choix for r in rows)} lieux mis à jour")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--appliquer"]:
        appliquer(sys.argv[2])
    else:
        rows = lignes()
        PAGE.write_text(page(rows), encoding="utf-8")
        print(f"{len(rows)} lieux ({sum(r['doute'] for r in rows)} à trancher) → {PAGE.relative_to(RACINE)}")
