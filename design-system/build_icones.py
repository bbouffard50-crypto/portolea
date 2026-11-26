"""Icônes du design system : fichiers SVG embarqués, planche du catalogue, aperçus autonomes.

Usage : python3 design-system/build_icones.py

1. Télécharge dans design-system/icons/ les icônes Lucide qui manquent (une fois ; ensuite hors ligne).
2. Vérifie le catalogue project/icones.json (icône présente, pas de doublon dans une famille).
3. Génère project/components/Icones/preview.html.
4. Remplace dans tous les aperçus <i data-lucide="x"></i> par le SVG lui-même : aucun script externe.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ICONS = HERE / "icons"
COMPONENTS = HERE / "project/components"
CATALOGUE = json.loads((HERE / "project/icones.json").read_text(encoding="utf-8"))
VERSION = CATALOGUE["bibliotheque"].split("@")[1]
SOURCE = f"https://unpkg.com/lucide-static@{VERSION}"
TAG = re.compile(r'<i data-lucide="([a-z0-9-]+)"(?: style="([^"]*)")?></i>')
SCRIPTS = re.compile(r'<script src="https://unpkg\.com/lucide@[^"]+"></script>\n<script>lucide\.createIcons\([^<]*</script>\n')
GRILLE = 'style="display:grid;grid-template-columns:repeat(auto-fill,minmax(176px,1fr));gap:14px 12px;margin-top:14px"'
ITEM = 'style="display:flex;align-items:center;gap:10px;font-size:15px;line-height:20px;min-height:40px"'
SOUS_TITRE = 'class="n-doux" style="font:400 14px/20px var(--font-texte)"'


def catalogue_icons():
    names = [t["icone"] for f in CATALOGUE["familles"] for t in f["types"]]
    names += [d["icone"] for d in CATALOGUE["donnees"]]
    names += [i["icone"] for g in CATALOGUE["interface"] for i in g["icones"]]
    return names


def fetch(path, target):
    subprocess.run(["curl", "-sS", "--fail", "-m", "30", "-A", "portolea-etl/0.1", "-o", str(target), f"{SOURCE}/{path}"], check=True)


def ensure_files(names):
    ICONS.mkdir(exist_ok=True)
    if not (ICONS / "LICENSE").exists():
        fetch("LICENSE", ICONS / "LICENSE")
    missing = sorted(n for n in set(names) if not (ICONS / f"{n}.svg").exists())
    for n in missing:
        fetch(f"icons/{n}.svg", ICONS / f"{n}.svg")
    return missing


def chemins(name):
    """Le dessin de l'icône, sans son enveloppe <svg>."""
    src = (ICONS / f"{name}.svg").read_text(encoding="utf-8")
    inner = re.search(r"<svg[^>]*>(.*)</svg>", src, re.S).group(1)
    return re.sub(r"\s*\n\s*", "", inner)


def svg(name, style=None):
    """Le SVG de l'icône, prêt à être posé dans la page : classe `lucide`, trait 1,75."""
    inner = chemins(name)
    attr = f' style="{style}"' if style else ""
    return (f'<svg class="lucide" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" '
            f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"{attr}>{inner}</svg>')


def check():
    errors = []
    keys = [t["cle"] for f in CATALOGUE["familles"] for t in f["types"]]
    errors += [f"clé en double : {k}" for k in set(keys) if keys.count(k) > 1]
    for f in CATALOGUE["familles"]:  # dans une famille, la forme est commune : l'icône doit distinguer
        icons = [t["icone"] for t in f["types"]]
        errors += [f"{f['cle']} : icône {i} utilisée deux fois" for i in set(icons) if icons.count(i) > 1]
    return errors


def build_planche():
    out = ['<!-- @dsCard group="Carte" height=3300 -->', '<div class="n-scope" style="padding:16px">']
    for f in CATALOGUE["familles"]:
        marker = f'n-marqueur {f["classe"]}'.strip()
        out.append('<section style="padding-block:14px;border-bottom:1px solid var(--trait)">')
        out.append(f'<h3 class="t-h3">{f["nom"]} <span {SOUS_TITRE}>· {f["forme"]}</span></h3>')
        out.append(f'<p class="n-doux" style="font-size:14px;line-height:20px">{f["sens"]}</p>')
        out.append(f'<div {GRILLE}>')
        for t in f["types"]:
            out.append(f'<div {ITEM}><span class="{marker}">{svg(t["icone"])}</span>{t["nom"]}</div>')
        out.append('</div></section>')
    groups = [{"nom": "Données d’une fiche", "sens": "Icône seule, à gauche de la valeur.", "icones": CATALOGUE["donnees"]}] + CATALOGUE["interface"]
    for g in groups:
        out.append('<section style="padding-block:14px;border-bottom:1px solid var(--trait)">')
        out.append(f'<h3 class="t-h3">{g["nom"]} <span {SOUS_TITRE}>· {g["sens"]}</span></h3>')
        out.append(f'<div {GRILLE}>')
        for i in g["icones"]:
            out.append(f'<div {ITEM}>{svg(i["icone"], "width:24px;height:24px")}{i["nom"]}</div>')
        out.append('</div></section>')
    out.append('</div>')
    return "\n".join(out) + "\n"


def inline_previews():
    changed = 0
    for path in sorted(COMPONENTS.glob("*/preview.html")):
        text = path.read_text(encoding="utf-8")
        new = SCRIPTS.sub("", TAG.sub(lambda m: svg(m.group(1), m.group(2)), text))
        if new != text:
            path.write_text(new, encoding="utf-8")
            changed += 1
    return changed


if __name__ == "__main__":
    used = [m.group(1) for p in COMPONENTS.glob("*/preview.html") for m in TAG.finditer(p.read_text(encoding="utf-8"))]
    fetched = ensure_files(catalogue_icons() + used)
    errors = check()
    for e in errors:
        print("ERREUR", e)
    (COMPONENTS / "Icones").mkdir(parents=True, exist_ok=True)
    (COMPONENTS / "Icones/preview.html").write_text(build_planche(), encoding="utf-8")
    n_types = sum(len(f["types"]) for f in CATALOGUE["familles"])
    n_ui = sum(len(g["icones"]) for g in CATALOGUE["interface"])
    print(f"{n_types} types de lieux, {len(CATALOGUE['donnees'])} données, {n_ui} icônes d'interface ; "
          f"{len(list(ICONS.glob('*.svg')))} fichiers SVG ({len(fetched)} téléchargés) ; "
          f"{inline_previews()} aperçus mis à jour ; {len(errors)} erreur(s)")
    sys.exit(1 if errors else 0)
