"""Inscription de Portolea dans les annuaires (liens entrants, 22/12/2026) : page de validation du fondateur et report de ses cases.

Usage : python3 etl/annuaires.py --page       écrit data/campagne/annuaires-a-valider.html depuis data/campagne/annuaires.csv :
                                              une case par annuaire « à valider », texte complet dans la langue de l'annuaire, destination.
        python3 etl/annuaires.py --valider    lit ~/Desktop/sortie septeo/portolea/annuaires-validation.json (cases cochées) :
                                              statut « validé » (coché) ou « refusé » (décoché) dans annuaires.csv.
Source de vérité : annuaires.csv (une ligne par annuaire ; textes dans la langue de l'annuaire, jamais deux fois le même).
"""
import csv
import html
import json
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
CSV = RACINE / "data/campagne/annuaires.csv"
PAGE = RACINE / "data/campagne/annuaires-a-valider.html"
VALIDATION = "annuaires-validation.json"
TELECHARGEMENTS = Path.home() / "Desktop" / "sortie septeo" / "portolea"
COLONNES = ["annuaire", "url_soumission", "langue", "regle", "page_regle", "compte_requis", "champs", "texte_titre",
            "texte_court", "texte_long", "tags", "visuel_requis", "statut", "prochaine_action", "lien_obtenu", "date"]
LANGUES = {"fr": "Français", "en": "English", "de": "Deutsch", "es": "Español", "it": "Italiano", "pl": "Polski",
           "pt": "Português", "nl": "Nederlands", "multi": "Plusieurs langues"}


def lire():
    with CSV.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def ecrire(lignes):
    with CSV.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLONNES, lineterminator="\n")
        w.writeheader()
        w.writerows({c: x.get(c, "") for c in COLONNES} for x in lignes)


def _p(texte):
    return "".join(f"<p>{html.escape(t)}</p>" for t in texte.split("\n\n") if t.strip())


def page(lignes, chemin=PAGE):
    """Une section par langue, une case par annuaire à valider ; les écartés en fin de page, sans case."""
    a_valider = [x for x in lignes if x["statut"].startswith("à valider")]
    attente = [x for x in lignes if x["statut"].startswith("en attente")]
    ecartes = [x for x in lignes if x["statut"].startswith("écarté")]
    groupes = {}
    for x in a_valider:
        groupes.setdefault(x["langue"], []).append(x)
    corps = []
    for langue in sorted(groupes, key=lambda l: list(LANGUES).index(l) if l in LANGUES else 99):
        xs = groupes[langue]
        corps.append(f'<h2><input type="checkbox" checked class="groupe" title="Toute la langue"> {html.escape(LANGUES.get(langue, langue))} <small>({len(xs)})</small></h2>')
        for x in xs:
            e = {k: html.escape(v) for k, v in x.items()}
            e["href_soumission"], e["href_regle"] = (html.escape(x[c].split(" ")[0]) for c in ("url_soumission", "page_regle"))
            corps.append(f'''<section>
<label><input type="checkbox" checked data-annuaire="{e["annuaire"]}"> <b>{e["annuaire"]}</b></label>
<div class="meta">Destination : <a href="{e["href_soumission"]}" target="_blank" rel="noopener">{e["url_soumission"]}</a><br>
Compte : {e["compte_requis"]} · Visuel : {e["visuel_requis"] or "aucun"} · Champs : {e["champs"]}<br>
Règle lue : {e["regle"]} <a href="{e["href_regle"]}" target="_blank" rel="noopener">(page)</a><br>
Prochaine action : {e["prochaine_action"]}</div>
<div class="texte"><div class="titre">{e["texte_titre"]}</div>
<div class="court">{e["texte_court"]}</div>
{_p(x["texte_long"])}
{f'<div class="tags">Tags : {e["tags"]}</div>' if x["tags"] else ""}</div>
</section>''')
    if attente:
        corps.append(f"<h2>En attente d'un prérequis technique, sans case ({len(attente)})</h2><table>")
        for x in attente:
            corps.append(f'<tr><td><b>{html.escape(x["annuaire"])}</b><br><small>{html.escape(x["langue"])}</small></td><td>{html.escape(x["statut"])}</td><td>{html.escape(x["prochaine_action"])}</td></tr>')
        corps.append("</table>")
    if ecartes:
        corps.append(f"<h2>Écartés, sans case ({len(ecartes)})</h2><table>")
        for x in ecartes:
            corps.append(f'<tr><td><b>{html.escape(x["annuaire"])}</b><br><small>{html.escape(x["langue"])}</small></td><td>{html.escape(x["statut"])}</td><td>{html.escape(x["regle"])}</td></tr>')
        corps.append("</table>")
    chemin.write_text(f"""<!doctype html><html lang="fr"><meta charset="utf-8"><title>Annuaires : fiches Portolea à valider</title>
<style>body{{font:15px system-ui;max-width:1000px;margin:2em auto;padding:0 1em;color:#0F2942}}h2{{display:flex;gap:.4em;align-items:center;margin-top:2em;border-bottom:2px solid #0F2942;padding-bottom:.3em}}
section{{border:1px solid #ccd;border-radius:8px;padding:.8em 1em;margin:1em 0}}label{{font-size:1.1em}}.meta{{color:#555;font-size:.9em;margin:.4em 0 .8em;line-height:1.5}}
.texte{{background:#f5f8fa;padding:.8em 1em;border-radius:6px;white-space:normal}}.titre{{font-weight:700;font-size:1.05em}}.court{{font-style:italic;margin:.3em 0 .6em;color:#333}}
.texte p{{margin:.4em 0;line-height:1.45}}.tags{{color:#555;font-size:.9em;margin-top:.5em}}a{{color:#1d5fa8;word-break:break-all}}
table{{border-collapse:collapse;width:100%}}td{{border-top:1px solid #ddd;padding:.35em .5em;vertical-align:top;font-size:.9em}}
#ok{{font-size:1.1em;padding:.5em 1em;position:sticky;top:1em;background:#0F2942;color:#fff;border:0;border-radius:6px;cursor:pointer}}</style>
<h1>Annuaires : {len(a_valider)} fiches Portolea à valider</h1>
<p>Chaque fiche est écrite dans la langue de l'annuaire, aux longueurs qu'il demande. Rien n'est soumis sans votre oui : décochez ce que vous refusez
(une case par annuaire, une par langue), puis cliquez « Enregistrer ma validation » (un fichier part dans Desktop/sortie septeo/portolea) et dites « fait » à Claude.
Les textes se soumettent mot pour mot ; une correction se fait ici avant d'enregistrer : dites-la à Claude.</p>
<p><button id="ok">Enregistrer ma validation</button> <span id="compte"></span></p>
{"".join(corps)}
<script>
const cases = () => [...document.querySelectorAll('input[data-annuaire]')];
const compter = () => document.getElementById('compte').textContent = cases().filter(c => c.checked).length + ' / ' + cases().length + ' acceptés';
document.querySelectorAll('input.groupe').forEach(g => g.onchange = () => {{
  let s = g.closest('h2').nextElementSibling;
  while (s && s.tagName === 'SECTION') {{ s.querySelector('input[data-annuaire]').checked = g.checked; s = s.nextElementSibling; }}
  compter(); }});
cases().forEach(c => c.onchange = compter); compter();
document.getElementById('ok').onclick = () => {{
  const v = {{fichier: "{VALIDATION}", oui: cases().filter(c => c.checked).map(c => c.dataset.annuaire),
             non: cases().filter(c => !c.checked).map(c => c.dataset.annuaire)}};
  const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([JSON.stringify(v, null, 1)], {{type: 'application/json'}}));
  a.download = "{VALIDATION}"; a.click(); document.getElementById('ok').textContent = 'Enregistré : dites « fait » à Claude';
}};
</script></html>""", encoding="utf-8")
    return len(a_valider), len(attente) + len(ecartes)


def valider(lignes, chemin=TELECHARGEMENTS / VALIDATION):
    """Reporte les cases dans « statut » : validé / refusé ; renvoie (oui, non)."""
    v = json.loads(chemin.read_text(encoding="utf-8"))
    oui, non = set(v["oui"]), set(v["non"])
    for x in lignes:
        if x["annuaire"] in oui and x["statut"].startswith("à valider"):
            x["statut"] = "validé (fondateur)"
        elif x["annuaire"] in non and x["statut"].startswith("à valider"):
            x["statut"] = "refusé (fondateur)"
    return len(oui), len(non)


def main():
    args = sys.argv[1:]
    lignes = lire()
    if "--page" in args:
        n, e = page(lignes)
        print(f"{n} fiches à valider, {e} écartés → {PAGE.relative_to(RACINE)}")
    elif "--valider" in args:
        oui, non = valider(lignes)
        ecrire(lignes)
        print(f"{oui} validés, {non} refusés → {CSV.relative_to(RACINE)}")
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
