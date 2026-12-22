"""Complétude éditoriale des fiches publiées (demande du fondateur, 17/12) : data/review/completude-fiches.csv et une synthèse.

Usage : python3 etl/completude_fiches.py                 construit le site en mémoire (≈ 90 s, sans toucher dist/), puis mesure
        python3 etl/completude_fiches.py --pages F.pkl   relit une construction gardée par --garder F.pkl

Mesure les pages telles qu'elles sont publiées, en FR, EN, DE, ES, PL (une langue absente = page omise faute de traduction) :
- fiche de mouillage ou de port : longueur du texte de la rubrique « Le mouillage / Le port » (description), longueur de toute la
  prose de la fiche, rubrique « Histoire, à voir, à faire » vide ou non, indice d'histoire (siècle, année, fort, épave…),
  événements rattachés au lieu (agenda D039) et à son île (page d'île) ;
- page d'île, d'archipel ou de région : longueur de « Découvrir », nombre de dates de la frise d'histoire, nombre d'événements.
Aucun appel de modèle : comptage sur le HTML.
"""
import argparse
import csv
import html
import os
import pickle
import re
import sys
from collections import Counter
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
SORTIE = RACINE / "data/review/completude-fiches.csv"
LANGUES = ("fr", "en", "de", "es", "pl")
# Seuils (caractères, texte visible) : sous SEUIL_DESC le texte principal d'une fiche est « court », sous SEUIL_ILE celui d'une île.
SEUIL_DESC, SEUIL_ILE = 400, 600
HISTOIRE = re.compile(r"\b(1[4-9]\d\d|20[0-2]\d)\b|siècle|histor|histoire|colonial|fort\b|forteresse|épave|naufrage|bataille|"
                      r"plantation|sucrerie|habitation|esclav|amérindien|arawak|kalinago|taïno|caraïbe[s]? (?:noirs|rouges)|pirate|"
                      r"flibust|corsaire|phare|église|cathédrale|ruines?|vestiges?|patrimoine|musée", re.I)


def construire():
    """{chemin : html} des pages de lieux et de zones, toutes langues, par build.assembler() sans effet de bord sur le dépôt."""
    os.environ["PORTOLEA_TRADUCTION_AUTO"] = "0"
    sys.path.insert(0, str(RACINE / "site"))
    os.chdir(RACINE / "site")
    import i18n
    import maj_fiches
    i18n.enregistrer_adresses = lambda *a, **k: None
    maj_fiches.ecrire = lambda *a, **k: None
    import page_accueil
    remplir = page_accueil.remplir  # une autre session peut avoir un champ neuf de l'accueil en cours : il reste vide ici
    page_accueil.remplir = lambda g, v: remplir(g, {**{c: "" for c in re.findall(r"\{\{([a-z_0-9]+)\}\}", g)}, **v})
    import build
    f = build.assembler()
    return {k: v for k, v in f.items() if k.endswith("index.html") and k.split("/")[0] in LANGUES}


def texte(fragment):
    fragment = re.sub(r"<(svg|script|style|template)\b.*?</\1>", " ", fragment or "", flags=re.S)
    fragment = re.sub(r'<p class="l-(?:vide|renvoi)">.*?</p>', " ", fragment, flags=re.S)  # renvoi à l'île : pas un texte du lieu
    fragment = re.sub(r"<h[23][^>]*>.*?</h[23]>", " ", fragment, flags=re.S)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", fragment))).strip()


def section(page, ident):
    """Le HTML de la section id=ident (None si absente)."""
    m = re.search(rf'<section[^>]*\bid="{ident}"[^>]*>', page)
    if not m:
        return None
    profondeur = 1
    for b in re.finditer(r"<section\b|</section>", page[m.end():]):
        profondeur += 1 if b.group(0) == "<section" else -1
        if not profondeur:
            return page[m.end():m.end() + b.start()]
    return page[m.end():]


def genre(page):
    if 'id="decouvrir"' in page or ('id="escales"' in page and 'id="identite"' in page):  # page d'île sans texte : pas de « Découvrir »
        return "zone"
    if 'id="t-mouillage"' in page:
        return "port" if re.search(r'<h2[^>]*id="t-mouillage">(?:Le port|La marina)', page) else "mouillage"
    return None


def versions(page):
    """{langue : chemin dans dist/} d'après les hreflang de la page française."""
    res = {}
    for lg, url in re.findall(r'<link rel="alternate" hreflang="([a-z]{2})" href="https?://[^/]+/([^"]*)"', page):
        if lg in LANGUES:
            res[lg] = url.rstrip("/") + "/index.html" if url else "index.html"
    return res


def mesurer_lieu(page):
    voir = section(page, "voir") or ""
    agenda = section(page, "agenda")
    return {"desc": len(texte(section(page, "mouillage"))),
            "prose": sum(len(texte(x)) for x in re.findall(r'<div class="l-guide">(.*?)</div>', page, re.S)),
            "voir": len(texte(voir)), "voir_vide": 'class="l-vide"' in voir,
            "histoire": len(HISTOIRE.findall(texte(voir))),
            "evenements": len(re.findall(r'<tr><th scope="row">', agenda or ""))}  # une bande par événement


def mesurer_zone(page):
    return {"desc": len(texte(section(page, "decouvrir"))),
            "histoire": len(re.findall(r'class="z-frise__date"', section(page, "histoire") or "")),
            "evenements": len(re.findall(r'<tr><th scope="row">', section(page, "saison") or ""))}  # sans les saisons à risque


def iles_du_fil(page):
    """Chemins (dist/) des zones du fil d'Ariane d'une fiche française, de la plus proche à la plus large."""
    fil = re.search(r'<ol>((?:(?!</ol>).)*aria-current="page".*?)</ol>', page, re.S)
    liens = re.findall(r'href="/(fr/[^"]+/)"', fil.group(1)) if fil else []
    return [x + "index.html" for x in reversed(liens) if x != "fr/"]


def auditer(pages):
    fr = {k: v for k, v in pages.items() if k.startswith("fr/")}
    zones = {k: mesurer_zone(v) for k, v in fr.items() if genre(v) == "zone"}
    lignes = []
    for chemin, page in sorted(fr.items()):
        g = genre(page)
        if not g:
            continue
        nom = texte(re.search(r"<h1[^>]*>(.*?)</h1>", page, re.S).group(1)) if "<h1" in page else chemin
        alt = versions(page)
        m = {}
        for lg in LANGUES:
            p = pages.get(alt.get(lg, "")) if lg != "fr" else page
            m[lg] = (mesurer_zone(p) if g == "zone" else mesurer_lieu(p)) if p else None
        ligne = {"chemin": "/" + chemin.removesuffix("index.html"), "genre": g, "nom": nom}
        for lg in LANGUES:
            ligne[f"desc_{lg}"] = "" if m[lg] is None else m[lg]["desc"]
        seuil = SEUIL_ILE if g == "zone" else SEUIL_DESC
        courtes = [lg for lg in LANGUES if m[lg] is None or m[lg]["desc"] < seuil]
        ligne["langues_manquantes"] = " ".join(lg for lg in LANGUES if m[lg] is None)
        ligne["desc_courte"] = " ".join(courtes)
        if g == "zone":
            ligne.update(prose_fr="", voir_fr="", voir_vide="", histoire_fiche=m["fr"]["histoire"], ile="",
                         histoire_ile=m["fr"]["histoire"], evenements_lieu=m["fr"]["evenements"], evenements_ile=m["fr"]["evenements"])
        else:
            ile = next((z for z in iles_du_fil(page) if z in zones and (zones[z]["histoire"] or zones[z]["evenements"])), "")
            ligne.update(prose_fr=m["fr"]["prose"], voir_fr=m["fr"]["voir"], voir_vide="oui" if m["fr"]["voir_vide"] else "",
                         histoire_fiche=m["fr"]["histoire"], ile="/" + ile.removesuffix("index.html") if ile else "",
                         histoire_ile=zones[ile]["histoire"] if ile else 0, evenements_lieu=m["fr"]["evenements"],
                         evenements_ile=zones[ile]["evenements"] if ile else 0)
        lignes.append(ligne)
    return lignes


COLONNES = (["chemin", "genre", "nom"] + [f"desc_{lg}" for lg in LANGUES]
            + ["langues_manquantes", "desc_courte", "prose_fr", "voir_fr", "voir_vide", "histoire_fiche", "ile", "histoire_ile",
               "evenements_lieu", "evenements_ile"])


def synthese(lignes):
    o = []
    for g in ("mouillage", "port", "zone"):
        ls = [x for x in lignes if x["genre"] == g]
        if not ls:
            continue
        n = len(ls)
        c = Counter()
        for x in ls:
            for lg in LANGUES:
                c[f"absente_{lg}"] += lg in x["langues_manquantes"].split()
                c[f"courte_{lg}"] += lg in x["desc_courte"].split()
            c["vide_voir"] += x["voir_vide"] == "oui"
            c["sans_histoire_fiche"] += not x["histoire_fiche"]
            c["sans_histoire"] += not x["histoire_fiche"] and not x["histoire_ile"]
            c["sans_ev_lieu"] += not x["evenements_lieu"]
            c["sans_ev"] += not x["evenements_lieu"] and not x["evenements_ile"]
            c["complete"] += not x["desc_courte"] and bool(x["histoire_fiche"] or x["histoire_ile"]) and bool(x["evenements_lieu"] or x["evenements_ile"])
        seuil = SEUIL_ILE if g == "zone" else SEUIL_DESC
        o.append(f"\n{g} : {n} pages (seuil description {seuil} car.)")
        o.append("  page absente  : " + "  ".join(f"{lg} {c['absente_' + lg]}" for lg in LANGUES))
        o.append("  courte/absente: " + "  ".join(f"{lg} {c['courte_' + lg]}" for lg in LANGUES))
        if g != "zone":
            o.append(f"  rubrique Histoire/à voir vide : {c['vide_voir']} ; sans indice d'histoire sur la fiche : {c['sans_histoire_fiche']}"
                     f" ; ni sur la fiche ni sur son île : {c['sans_histoire']}")
            o.append(f"  sans événement rattaché au lieu : {c['sans_ev_lieu']} ; ni au lieu ni à son île : {c['sans_ev']}")
        else:
            o.append(f"  sans frise d'histoire : {c['sans_histoire']} ; sans événement : {c['sans_ev']}")
        o.append(f"  complètes (5 langues au seuil + histoire + événement, île comprise) : {c['complete']} / {n}")
        descs = sorted(x["desc_fr"] for x in ls if x["desc_fr"] != "")
        if descs:
            o.append(f"  description FR : médiane {descs[len(descs) // 2]} car., 1er quartile {descs[len(descs) // 4]}, min {descs[0]}")
    return "\n".join(o)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--pages")
    a.add_argument("--garder")
    args = a.parse_args()
    pages = pickle.load(open(args.pages, "rb"))["pages"] if args.pages else construire()
    if args.garder:
        pickle.dump({"pages": pages}, open(args.garder, "wb"))
    lignes = auditer(pages)
    with SORTIE.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, COLONNES)
        w.writeheader()
        w.writerows(lignes)
    print(f"{len(lignes)} pages → {SORTIE.relative_to(RACINE)}")
    print(synthese(lignes))


if __name__ == "__main__":
    main()
