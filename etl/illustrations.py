"""Illustrations de l'accueil (D060, retour du fondateur) : images générées par IA ou tirées de sa bibliothèque, préparées en
WebP pour le héros de l'accueil (page_accueil.bloc_heros les prend à la place des photos libres dès qu'il y en a).

Usage :
  python3 etl/illustrations.py --essai             affiche les demandes (style + prompt) sans rien générer
  python3 etl/illustrations.py                     génère les images qui manquent (Gemini, clé GEMINI_API_KEY) puis les prépare
  python3 etl/illustrations.py --preparer          ne fait que préparer ce qui est déjà dans data/raw/illustrations/
  python3 etl/illustrations.py --refaire heros-1   régénère une image même si son fichier brut existe
  python3 etl/illustrations.py --modele <nom>      autre modèle d'image Gemini (défaut : gemini-2.5-flash-image)

Les demandes sont dans site/contenu/illustrations/demandes.json (un style commun, puis une entrée par image : id, format,
titre, alt, prompt). Une image générée est gardée brute dans data/raw/illustrations/<id>.png (hors Git) avec sa provenance
(<id>.ia.json : modèle, date, prompt), puis réduite en WebP 480, 960 et 1440 px de large (sans agrandir, plus sa largeur native si elle est moindre) dans
site/contenu/illustrations/, où index.json garde dimensions, largeurs produites, alt et origine (« ia » ou « fondateur »).
Vos propres photos : déposez data/raw/illustrations/<id>.jpg (ou .png, .webp) avec un id de demandes.json, puis --preparer ;
une photo présente n'est jamais remplacée par une génération. Les métadonnées (dont la position GPS de l'appareil) ne sont
pas recopiées. Appels HTTP par curl, comme les autres ETL. Budget 0 € : le niveau gratuit de l'API Gemini suffit pour quelques
images par jour, et rien n'est régénéré tant que le fichier brut existe. Il faut Pillow (python3 du système l'a).
"""
import base64
import json
import os
import subprocess
import sys
from datetime import date
from pathlib import Path

from PIL import Image

RACINE = Path(__file__).resolve().parent.parent
DEMANDES = RACINE / "site/contenu/illustrations/demandes.json"
SORTIE = RACINE / "site/contenu/illustrations"
BRUT = RACINE / "data/raw/illustrations"
INDEX = SORTIE / "index.json"
LARGEURS = (480, 960, 1440)
MODELE = "gemini-2.5-flash-image"
API = "https://generativelanguage.googleapis.com/v1beta/models/{modele}:generateContent"
USER_AGENT = "portolea-etl/0.1"
EXTENSIONS = (".png", ".jpg", ".jpeg", ".webp")
QUALITE = 80


def demandes():
    d = json.loads(DEMANDES.read_text(encoding="utf-8"))
    return d.get("style", "").strip(), d["images"]


def brut_de(ident):
    """Le fichier brut d'une image (photo déposée ou génération gardée), ou None."""
    return next((BRUT / f"{ident}{ext}" for ext in EXTENSIONS if (BRUT / f"{ident}{ext}").exists()), None)


def generer(image, style, modele, cle):
    """Demande l'image à Gemini (réponse en image seule, au format voulu) et la garde brute, avec sa provenance."""
    prompt = f"{style}\n\n{image['prompt']}".strip()
    corps = {"contents": [{"parts": [{"text": prompt}]}],
             "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": image.get("format", "4:3")}}}
    r = subprocess.run(["curl", "-sS", "--fail-with-body", "-A", USER_AGENT, "-H", "Content-Type: application/json",
                        "-H", f"x-goog-api-key: {cle}", "-X", "POST", API.format(modele=modele), "--data-binary", "@-"],
                       input=json.dumps(corps).encode("utf-8"), capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(f"{image['id']} : Gemini a refusé ({r.stderr.decode(errors='replace').strip()[:160]} ; "
                           f"{r.stdout.decode(errors='replace').strip()[:300]})")
    reponse = json.loads(r.stdout.decode("utf-8"))
    for candidat in reponse.get("candidates", []):
        for part in candidat.get("content", {}).get("parts", []):
            if "inlineData" in part:
                mime = part["inlineData"].get("mimeType", "image/png")
                ext = ".jpg" if "jpeg" in mime else ".webp" if "webp" in mime else ".png"
                BRUT.mkdir(parents=True, exist_ok=True)
                fichier = BRUT / f"{image['id']}{ext}"
                fichier.write_bytes(base64.b64decode(part["inlineData"]["data"]))
                (BRUT / f"{image['id']}.ia.json").write_text(json.dumps(
                    {"modele": modele, "date": date.today().isoformat(), "format": image.get("format", "4:3"), "prompt": prompt},
                    ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
                return fichier
    raise RuntimeError(f"{image['id']} : aucune image dans la réponse ({json.dumps(reponse, ensure_ascii=False)[:300]})")


def preparer(image, brut, index):
    """WebP aux largeurs voulues (jamais agrandi), sans métadonnées ; l'index garde dimensions, largeurs, alt et origine."""
    original = Image.open(brut).convert("RGB")
    largeurs = [w for w in LARGEURS if w <= original.width]
    if original.width < LARGEURS[-1] and original.width not in largeurs:
        largeurs.append(original.width)  # la largeur native en plus : le héros plein cadre reste net sans agrandir
    SORTIE.mkdir(parents=True, exist_ok=True)
    for ancien in SORTIE.glob(f"{image['id']}-*.webp"):
        ancien.unlink()
    for largeur in largeurs:
        copie = original.copy()
        copie.thumbnail((largeur, largeur * 4))
        copie.save(SORTIE / f"{image['id']}-{largeur}.webp", "WEBP", quality=QUALITE, method=6)
    grande = Image.open(SORTIE / f"{image['id']}-{largeurs[-1]}.webp")
    index[image["id"]] = {"largeurs": largeurs, "largeur": grande.width, "hauteur": grande.height, "alt": image["alt"],
                          "titre": image["titre"], "origine": "ia" if (BRUT / f"{image['id']}.ia.json").exists() else "fondateur"}
    if image.get("lieu"):
        index[image["id"]]["lieu"] = image["lieu"]
    poids = sum((SORTIE / f"{image['id']}-{w}.webp").stat().st_size for w in largeurs) // 1024
    print(f"{image['id']} : {grande.width} × {grande.height}, largeurs {largeurs}, {poids} ko, {index[image['id']]['origine']}")


def option(nom, defaut):
    return sys.argv[sys.argv.index(nom) + 1] if nom in sys.argv else defaut


def main():
    style, images = demandes()
    essai, seulement_preparer = "--essai" in sys.argv, "--preparer" in sys.argv
    modele = option("--modele", MODELE)
    refaire = {sys.argv[i + 1] for i, a in enumerate(sys.argv) if a == "--refaire" and i + 1 < len(sys.argv)}
    cle = os.environ.get("GEMINI_API_KEY", "")
    index = json.loads(INDEX.read_text(encoding="utf-8")) if INDEX.exists() else {}
    for image in images:
        if essai:
            print(f"--- {image['id']} ({image.get('format', '4:3')}) : {image['titre']}\n{style}\n\n{image['prompt']}\n")
            continue
        brut = brut_de(image["id"])
        if (brut is None or image["id"] in refaire) and not seulement_preparer:
            if not cle:
                print(f"{image['id']} : rien à préparer et pas de clé GEMINI_API_KEY pour générer (export GEMINI_API_KEY=…)")
                continue
            if brut and image["id"] in refaire and not (BRUT / f"{image['id']}.ia.json").exists():
                print(f"{image['id']} : {brut.name} est une photo déposée, pas une génération : elle est gardée")
            else:
                brut = generer(image, style, modele, cle)
                print(f"{image['id']} : généré par {modele} -> {brut.name}")
        if brut is None:
            print(f"{image['id']} : aucun fichier brut dans {BRUT}")
            continue
        preparer(image, brut, index)
    if not essai:
        INDEX.write_text(json.dumps(index, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        print(f"{len(index)} illustration(s) dans {INDEX}")


if __name__ == "__main__":
    main()
