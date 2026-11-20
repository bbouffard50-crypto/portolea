"""Génère design-system/tokens.css depuis project/tokens.json et contrôle les contrastes.

Usage : python3 design-system/build_tokens.py
Le site charge tokens.css puis project/components/bundle.css.
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOKENS = json.loads((HERE / "project/tokens.json").read_text(encoding="utf-8"))
THEMES = [t["id"] for t in TOKENS["color"]["themes"]]

# (premier plan, fond, ratio minimal) vérifiés dans chaque thème.
TEXTE, MARQUE = 4.5, 3.0
SURFACES = ["fond", "surface"]
PAIRES = (
    [("encre", f, TEXTE) for f in SURFACES + ["surface-creux", "haut-fond", "sable", "reglement-fond", "succes-fond", "alerte-fond", "danger-fond"]]
    + [("encre-douce", f, TEXTE) for f in SURFACES + ["surface-creux"]]
    + [("large", f, TEXTE) for f in SURFACES + ["haut-fond"]]
    + [("sur-large", "large", TEXTE), ("sur-large", "large-fonce", TEXTE), ("sur-danger", "danger", TEXTE)]
    + [("lagon", f, TEXTE) for f in SURFACES + ["succes-fond"]]
    + [("reglement", f, TEXTE) for f in SURFACES + ["reglement-fond"]]
    + [("alerte", f, TEXTE) for f in SURFACES + ["alerte-fond"]]
    + [("danger", f, TEXTE) for f in SURFACES + ["danger-fond"]]
    + [("trait-fort", f, MARQUE) for f in SURFACES]
    + [("note", f, MARQUE) for f in SURFACES]
    + [("surface", m, MARQUE) for m in ("large", "encre", "lagon")]  # glyphe et anneau des marqueurs
)


def color(name, theme):
    tok = next(t for t in TOKENS["color"]["tokens"] if t["name"] == name)
    v = tok["value"]
    v = v if isinstance(v, str) else v.get(theme, v[THEMES[0]])
    m = re.fullmatch(r"\{(.+)\}", v)
    return color(m.group(1), theme) if m else v


def luminance(hex_):
    ch = [int(hex_[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in ch]
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def css_value(v, theme):
    v = v if isinstance(v, str) else v.get(theme, v[THEMES[0]])
    m = re.fullmatch(r"\{(.+)\}", v)
    return f"var(--{m.group(1)})" if m else v


def build_css():
    out = [f"/* {TOKENS['name']} — generated from tokens.json */"]
    themed = TOKENS["color"]["tokens"] + TOKENS.get("shadow", {}).get("tokens", [])
    for i, theme in enumerate(THEMES):
        rows = [f"  --{t['name']}: {css_value(t['value'], theme)};" for t in themed] + [f"  color-scheme: {theme};"]
        bloc = " {\n" + "\n".join(rows) + "\n}"
        if i == 0:
            out.append(f':root, [data-theme="{theme}"]' + bloc)
        else:  # réglage de l'appareil d'abord, puis choix explicite dans l'interface
            out.append(f'@media (prefers-color-scheme: {theme}) {{\n:root:not([data-theme="{THEMES[0]}"])' + bloc + "\n}")
            out.append(f'[data-theme="{theme}"]' + bloc)
    rows = [f"  --{t['name']}: {t['value']};" for fam in ("spacing", "radius", "taille") for t in TOKENS[fam]["tokens"]]
    rows += [f"  --font-{k}: {v};" for k, v in TOKENS["type"]["families"].items()]
    out.append(":root {\n" + "\n".join(rows) + "\n}")
    for g in TOKENS["type"]["groups"]:
        for s in g["styles"]:
            props = [f"font-family: var(--font-{s.get('family', g['family'])})", f"font-size: {s['fontSize']}",
                     f"line-height: {s['lineHeight']}", f"font-weight: {s['fontWeight']}"]
            if "letterSpacing" in s:
                props.append(f"letter-spacing: {s['letterSpacing']}")
            if "fontStyle" in s:
                props.append(f"font-style: {s['fontStyle']}")
            out.append(f".{s['name']} {{ " + "; ".join(props) + " }")
    return "\n".join(out) + "\n"


def check():
    fails = []
    for fg, bg, mini in PAIRES:
        for theme in THEMES:
            r = contrast(color(fg, theme), color(bg, theme))
            if r < mini:
                fails.append(f"{theme}: {fg} sur {bg} = {r:.2f} (< {mini})")
    return fails


if __name__ == "__main__":
    fails = check()
    for f in fails:
        print("CONTRASTE", f)
    (HERE / "tokens.css").write_text(build_css(), encoding="utf-8")
    print(f"tokens.css écrit, {len(PAIRES) * len(THEMES)} paires vérifiées, {len(fails)} en échec")
    sys.exit(1 if fails else 0)
