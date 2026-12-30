"""Dossiers de faits publiés pour le test de véracité (Antilles, lieux très documentés)."""
import csv, json, sys
from pathlib import Path
RACINE = Path("/Users/benoitbouffard/Downloads/nootic")
sys.path.insert(0, str(RACINE / "site")); sys.path.insert(0, str(RACINE / "etl"))
import donnees, fiche_auto, contacts, attributs_mouillage as am, attributs_port as ap
import completer_ia as ci
SORTIE = Path(__file__).parent / "dossiers"; SORTIE.mkdir(exist_ok=True)
CIBLES = [  # (bout de nom, type)
    ("Le Marin, port de plaisance", "port_marina"), ("Marina Bas-du-Fort", "port_marina"), ("Deshaies : baie", "mouillage"),
    ("Pain de Sucre / Anse à Cointe", "mouillage"), ("Rodney Bay", "port_marina"), ("Port Elizabeth / Admiralty Bay", "mouillage"),
    ("Prickly Bay et chantiers", "mouillage"), ("English Harbour", "port_marina"), ("Simpson Bay", "mouillage"),
    ("Gustavia", "port_marina"), ("Prince Rupert Bay", "mouillage"), ("Clifton Harbour", "mouillage")]
d = donnees.charger()
passages = fiche_auto.passages(); fiches = ci.redigees()
fond_m, fond_p = am.corrections(), ap.corrections()
refs = list(csv.DictReader(open(RACINE / "data/review/sources-reference.csv", encoding="utf-8")))
ia_rows = {}
for f in ("attributs-ia.csv", "attributs-ports-ia.csv"):
    for r in csv.DictReader(open(RACINE / "data/review" / f, encoding="utf-8")):
        ia_rows.setdefault(r["lieu"], []).append(r)
web_rows = {}
for r in csv.DictReader(open(RACINE / "data/review/attributs-web.csv", encoding="utf-8")):
    web_rows.setdefault(r["lieu"], []).append(r)
escales = {l["ext_key"]: l for l in fiche_auto.escales(d, set())}
for bout, type_ in CIBLES:
    cands = sorted([l for l in escales.values() if bout.lower() in l["nom"].lower() and l["type"] == type_], key=lambda l: len(l["nom"]))
    if not cands:
        cands = [l for l in escales.values() if bout.lower() in l["nom"].lower()]
    if not cands:
        print("INTROUVABLE", bout); continue
    l = cands[0]; cle = l["ext_key"]; port = l["type"] == "port_marina"
    slug, nom, zone, a = ci.attributs_lieu(d, l, port, fiches, fond_p if port else fond_m, passages)
    p = passages.get(cle) or {}
    z = d["par_cle"][l["zone_key"]]
    out = [f"# {nom}", f"type: {l['type']} · zone: {zone} · clé: {cle} · page: {slug}", f"position WGS84 (repère, pas point d'approche): {l['lat']:.4f}, {l['lon']:.4f}", ""]
    out += ["## Passage du guide (texte source, ce que la fiche affiche après réécriture)", p.get("titre", "")]
    out += [f"**{t}** : {x}" for t, x in p.get("colonnes", []) if x]
    out += ["", "## Contacts affichés « En bref »"] + [f"- {g} : {n} {v}" for g, n, v, _ in contacts.contacts(p)]
    out += ["", "## Attributs affichés (champ = valeur [origine])"]
    for k, v in sorted(a.items()):
        if k.startswith("_") or not v: continue
        orig = "fondateur" if k in a.get("_fondateur", ()) else "web/IA à confirmer" if k in a.get("_web", ()) else "guide (auto)"
        out.append(f"- {k} = {v} [{orig}]")
    out += ["", "## Propositions de l'agent (attributs-ia / ports-ia) : champ = valeur · confiance · source · url · relu"]
    for r in ia_rows.get(cle, []):
        out.append(f"- {r['champ']} = {r['valeur']} · {r['confiance']} · {r['source']} · {r['url']} · relu={r['relu']} · {r['justification'][:120]}")
    out += ["", "## Faits OSM (attributs-web)"] + [f"- {r['champ']} : {r['valeur']}" for r in web_rows.get(cle, [])]
    pays = z["pays"]
    mes = [r for r in refs if (r["niveau"] == "lieu" and r["cle"] == cle) or (r["niveau"] == "ile" and r["cle"] == l["zone_key"]) or (r["niveau"] == "pays" and r["cle"] == pays)]
    out += ["", "## Sites de référence connus (lieu, île, pays)"] + [f"- [{r['niveau']}/{r['genre']}/{r['statut']}] {r['nom']} — {r['url']}" for r in mes]
    (SORTIE / f"{slug.replace('/', '_')}.md").write_text("\n".join(out), encoding="utf-8")
    print(slug, len(p.get("colonnes", [])), "colonnes;", sum(1 for k in a if not k.startswith('_')), "attributs;", len(ia_rows.get(cle, [])), "IA;", len(mes), "refs")
