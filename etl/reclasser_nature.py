"""Type d'installation de chaque escale (fondateur, 15/12/2026) : relecture des ports et mouillages, puis report après validation.

Usage : python3 etl/reclasser_nature.py               écrit data/review/nature-reclassement.csv : une ligne par escale,
                                                        type actuel, type proposé, origine (nom, amarrage, ia), confiance, raison.
        python3 etl/reclasser_nature.py --ia [--limite N]   fait relire par sonnet les escales que les règles ne classent pas
                                                        (cache : une ligne déjà relue garde sa réponse tant que son entrée ne change pas).
        python3 etl/reclasser_nature.py --page         écrit data/review/nature-reclassement.html : les fiches qui changent, icône
                                                        avant → après, regroupées par changement, pour la validation du fondateur.
        python3 etl/reclasser_nature.py --valider      lit ~/Downloads/nature-validation.json (cases cochées de la page) vers « valider ».
        python3 etl/reclasser_nature.py --appliquer    reporte « propose » dans la colonne du fondateur (nature) des CSV de relecture
                                                        pour les lignes où « valider » vaut oui ; « non » ou vide : rien.
Mouillages : le type suit le type de mouillage (attributs_mouillage.nature_auto) ; seuls ceux sans amarrage connu vont à l'IA.
"""
import csv
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "site"))
sys.path.insert(0, str(RACINE / "etl"))
import attributs_mouillage as am  # noqa: E402
import attributs_port as ap  # noqa: E402
import referentiel  # noqa: E402

SORTIE = RACINE / "data/review/nature-reclassement.csv"
COLONNES = ["lieu", "nom", "zone", "type", "actuel", "propose", "origine", "confiance", "raison", "valider", "empreinte"]
NATURES = dict(referentiel.NATURES)
# Le nom suffit quand il dit le genre sans ambiguïté ; sinon l'IA lit nom, guide et OSM.
NOM = [("peche", r"\b(p[eê]che|fishing|fisheries|pesca|pesquer\w*|fish (?:market|port|dock))\b"),
       ("commerce", r"\b(port de commerce|commercial (?:port|harbou?r)|cargo|container|cruise (?:ship )?(?:terminal|port|pier|dock)|deep ?water harbou?r)\b"),
       ("bouee", r"\b(mooring field|champ de bou[ée]es)\b"),
       ("quai", r"\b(town (?:dock|quay|jetty|pier)|government (?:dock|jetty|wharf)|public (?:dock|jetty|pier)|dinghy dock|quai|ponton|jetty|wharf|muelle|embarcadero)\b"),
       ("marina", r"\b(marina|yacht haven)\b")]

SYSTEME = """Tu classes des escales nautiques par type d'installation. Valeurs permises :
marina : installation de plaisance gérée par une société ou un club (pontons, capitainerie, services), privée ou concédée ;
plaisance_public : port de plaisance géré par une commune, une CCI, l'État ou une autorité portuaire, ou port mixte ouvert à la plaisance ;
quai : simple quai, ponton ou appontement (town dock, jetty, wharf), sans bassin aménagé ;
peche : port dont l'activité principale est la pêche ;
commerce : port de commerce, de fret, de ferries ou de croisière, où la plaisance n'est qu'accessoire ;
ancre : mouillage forain à l'ancre ; bouee : champ de bouées (mooring field) ; ancre_bouee : mouillage où l'on peut prendre une bouée ou mouiller.
Ne réponds que d'après ce que tu sais vraiment ; confiance « faible » si tu devines. Raison : une phrase de moins de 120 caractères, en français."""
SCHEMA = {"type": "object", "required": ["reponses"], "properties": {"reponses": {"type": "array", "items": {
    "type": "object", "required": ["id", "nature", "confiance", "raison"],
    "properties": {"id": {"type": "string"}, "nature": {"type": "string", "enum": list(NATURES)},
                   "confiance": {"type": "string", "enum": ["haute", "moyenne", "faible"]}, "raison": {"type": "string", "maxLength": 160}}}}}}
LOT = 20
MODELE = os.environ.get("RECLASSER_MODELE", "sonnet")  # haiku devine (15/12 : 13 réponses « faible » sur 20 contre 7)


def par_nom(nom):
    return next((v for v, rx in NOM if re.search(rx, nom or "", re.I)), "")


def _ia_ports():
    with ap.IA.open(encoding="utf-8") as f:
        return {r["lieu"]: r["valeur"] for r in csv.DictReader(f) if r["champ"] == "nature" and r.get("relu") != "non"}


def escales():
    """[{lieu, nom, zone, type, actuel, propose, origine, entree}] : tous les ports, puis tous les mouillages."""
    import attributs_mouillages as amf  # noqa: PLC0415
    import attributs_ports as apf  # noqa: PLC0415
    import reperes  # noqa: PLC0415
    fond_p, ia_p, fond_m = ap.corrections(), _ia_ports(), am.corrections()
    res = []
    for cle, nom, zone, nom_fiche, passage, lieu in apf.ports():
        f = fond_p.get(cle, {})
        actuel = f.get("nature") or ia_p.get(cle) or ap.NATURE.get(str(lieu.get("sous_type") or "").lower()) or ""
        if actuel == "bouees":
            actuel = "bouee"
        if not actuel:  # le repère affiché aujourd'hui, faute de nature
            actuel = {"port": "plaisance_public"}.get(reperes.classer(lieu), reperes.classer(lieu))
        osm = sorted({f"{k}={v}" for e in ap.plan(nom_fiche) for k, v in e.get("tags", {}).items()
                      if k in ("leisure", "harbour", "seamark:harbour:category", "industrial", "landuse", "man_made", "mooring")})[:12]
        entree = {"nom": nom, "zone": zone, "fiche": "port", "sous_type": lieu.get("sous_type") or "", "osm": osm,
                  "guide": ap._texte(passage)[:700] if passage else ""}
        propose, origine = ("", "fondateur") if f.get("nature") else (par_nom(nom), "nom")
        res.append({"lieu": cle, "nom": nom, "zone": zone, "type": "port", "actuel": actuel,
                    "propose": f.get("nature", "").replace("bouees", "bouee") or propose, "origine": origine if f.get("nature") or propose else "", "entree": entree})
    for cle, nom, zone, _, passage in amf.mouillages():
        f = fond_m.get(cle, {})
        amarrage = f.get("amarrage") or am.automatique(passage).get("amarrage", "")
        actuel = reperes.classer({"type": "mouillage", "sous_type": ""}, amarrage=amarrage)
        propose = f.get("nature") or am.nature_auto(amarrage)
        entree = {"nom": nom, "zone": zone, "fiche": "mouillage", "amarrage": amarrage,
                  "guide": " ".join(t for _, t in passage["colonnes"] if t)[:700] if passage else ""}
        res.append({"lieu": cle, "nom": nom, "zone": zone, "type": "mouillage", "actuel": actuel, "propose": propose,
                    "origine": ("fondateur" if f.get("nature") else "amarrage") if propose else "", "entree": entree})
    return res


def empreinte(entree):
    return hashlib.sha256(json.dumps(entree, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:12]


def lire(chemin=SORTIE):
    if not chemin.exists():
        return {}
    with chemin.open(encoding="utf-8") as f:
        return {r["lieu"]: r for r in csv.DictReader(f)}


def ecrire(lignes, chemin=SORTIE):
    with chemin.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, COLONNES, extrasaction="ignore")
        w.writeheader()
        w.writerows(lignes)


def construire(ancien):
    """Lignes du CSV : règles d'abord ; une réponse IA (ou une validation) déjà donnée reste si l'entrée n'a pas changé."""
    lignes = []
    for e in escales():
        emp = empreinte(e["entree"])
        ligne = {k: e[k] for k in ("lieu", "nom", "zone", "type", "actuel", "propose", "origine")}
        ligne.update(confiance="haute" if e["propose"] else "", raison="", valider="", empreinte=emp, _entree=e["entree"])
        a = ancien.get(e["lieu"])
        if a and a["empreinte"] == emp:
            if not e["propose"] and a["origine"] == "ia":
                ligne.update({k: a[k] for k in ("propose", "origine", "confiance", "raison")})
            ligne["valider"] = a.get("valider", "")
        lignes.append(ligne)
    return lignes


def prompt(lot):
    return "Classe chacune de ces escales. Réponds une fois par id.\n" + json.dumps(
        [{"id": str(i), **{k: v for k, v in x["_entree"].items() if v}} for i, x in enumerate(lot)], ensure_ascii=False)


def appeler_ia(lot, cli):
    cmd = [cli, "-p", "--output-format", "json", "--json-schema", json.dumps(SCHEMA), "--model", MODELE, "--max-turns", "2",
           "--no-session-persistence", "--setting-sources", "", "--strict-mcp-config", "--tools", "", "--append-system-prompt", SYSTEME]
    env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT")}
    r = subprocess.run(cmd, input=prompt(lot), capture_output=True, text=True, env=env, timeout=300)
    j = json.loads(r.stdout or "{}")
    if j.get("is_error") or not j:
        raise RuntimeError((j.get("result") or r.stderr or "")[-300:])
    return {x["id"]: x for x in (j.get("structured_output") or {}).get("reponses", [])}


def relire_ia(lignes, limite=0):
    import completer_ia  # noqa: PLC0415  (CLI de l'abonnement)
    cli = completer_ia.trouver_cli()
    a_faire = [x for x in lignes if not x["propose"]][: limite or None]
    for i in range(0, len(a_faire), LOT):
        lot = a_faire[i:i + LOT]
        try:
            rep = appeler_ia(lot, cli)
        except (RuntimeError, ValueError, subprocess.TimeoutExpired) as e:
            print(f"lot {i // LOT + 1} : {e}", file=sys.stderr)
            continue
        for j, x in enumerate(lot):
            r = rep.get(str(j))
            if r and r["nature"] in NATURES and (r["confiance"] != "faible" or r["nature"] == x["actuel"]):
                x.update(propose=r["nature"], origine="ia", confiance=r["confiance"], raison=r["raison"][:160])
            elif r and r["nature"] in NATURES:  # deviné : le type actuel reste, la piste est notée pour le fondateur
                x.update(propose=x["actuel"], origine="ia", confiance="faible", raison=f"Incertain, peut-être {NATURES[r['nature']]} : {r['raison']}"[:160])
        ecrire(lignes)  # au fil de l'eau : un arrêt ne perd que le lot en cours
        print(f"{min(i + LOT, len(a_faire))}/{len(a_faire)}", flush=True)


def appliquer(lignes):
    """Reporte « propose » dans la colonne nature du fondateur (ports, mouillages) pour les lignes validées, entrée par entrée."""
    import attributs_mouillages as amf  # noqa: PLC0415
    import attributs_ports as apf  # noqa: PLC0415
    n = 0
    for genre, chemin, colonnes in (("port", ap.CORRECTIONS, apf.COLONNES), ("mouillage", am.CORRECTIONS, amf.COLONNES)):
        voulu = {x["lieu"]: x["propose"] for x in lignes if x["type"] == genre and x["valider"].strip().lower() == "oui" and x["propose"]}
        if not voulu:
            continue
        brut = chemin.read_bytes()
        crlf = b"\r\n" in brut
        lecteur = csv.DictReader(brut.decode("utf-8").splitlines())
        entete = list(lecteur.fieldnames)
        entete += [c for c in ("nature_auto", "nature") if c not in entete and c in colonnes]
        rangs = list(lecteur)
        for r in rangs:
            if r["lieu"] in voulu and r.get("nature") != voulu[r["lieu"]]:
                r["nature"] = voulu[r["lieu"]]
                n += 1
            elif r.get("nature") == "bouees":
                r["nature"] = "bouee"
        vus = {r["lieu"] for r in rangs}
        rangs += [{"lieu": cle, "nature": v} for cle, v in voulu.items() if cle not in vus]  # escale absente du CSV (nouveau bassin)
        n += sum(1 for cle in voulu if cle not in vus)
        with chemin.open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, entete, extrasaction="ignore", lineterminator="\r\n" if crlf else "\n")
            w.writeheader()
            w.writerows(rangs)
    return n


PAGE = RACINE / "data/review/nature-reclassement.html"
VALIDATION = "nature-validation.json"  # téléchargé par la page (cases du fondateur), lu par --valider


def valider(lignes, chemin=Path.home() / "Downloads" / VALIDATION):
    """Reporte les cases de la page dans la colonne « valider » du CSV (oui / non) ; renvoie (oui, non)."""
    v = json.loads(chemin.read_text(encoding="utf-8"))
    oui, non = set(v["oui"]), set(v["non"])
    for x in lignes:
        x["valider"] = "oui" if x["lieu"] in oui else "non" if x["lieu"] in non else x.get("valider", "")
    ecrire(lignes)
    return len(oui), len(non)


def page(lignes, chemin=PAGE):
    """Les changements proposés, groupés par (actuel → proposé), numérotés pour que le fondateur puisse en écarter."""
    import html  # noqa: PLC0415
    import reperes  # noqa: PLC0415
    icone = lambda n: reperes.dessin(reperes.PAR_NATURE[n], True) if n in reperes.PAR_NATURE else ""  # noqa: E731
    svg = lambda n: f'<svg viewBox="0 0 64 64" width="28" height="28">{icone(n)}</svg>'  # noqa: E731
    changes = [x for x in lignes if x["propose"] and x["propose"] != x["actuel"]]
    groupes = {}
    for x in changes:
        groupes.setdefault((x["actuel"], x["propose"]), []).append(x)
    corps, n = [], 0
    for (a, b), xs in sorted(groupes.items(), key=lambda g: -len(g[1])):
        corps.append(f'<h2><input type="checkbox" checked class="groupe" title="Tout le groupe"> {svg(a)} '
                     f'{html.escape(NATURES.get(a, a or "Non renseigné"))} → {svg(b)} {html.escape(NATURES[b])} <small>({len(xs)})</small></h2><table>')
        for x in sorted(xs, key=lambda x: (x["zone"], x["nom"])):
            n += 1
            x["_numero"] = n
            corps.append(f'<tr><td><input type="checkbox" checked data-lieu="{html.escape(x["lieu"])}"></td><td><b>{html.escape(x["nom"])}</b><br><small>{html.escape(x["zone"])}</small></td>'
                         f'<td>{x["origine"]} · {x["confiance"]}</td><td>{html.escape(x["raison"])}</td></tr>')
        corps.append("</table>")
    faibles = sum(1 for x in lignes if x["confiance"] == "faible")
    chemin.write_text(f"""<!doctype html><meta charset="utf-8"><title>Type d'installation : changements proposés</title>
<style>body{{font:15px system-ui;max-width:1000px;margin:2em auto;color:#0F2942}}h2{{display:flex;gap:.4em;align-items:center;margin-top:2em}}
table{{border-collapse:collapse;width:100%}}td{{border-top:1px solid #ddd;padding:.35em .5em;vertical-align:top}}td:first-child{{color:#888}}</style>
<h1>Type d'installation : {len(changes)} changements proposés</h1>
<p>{len(lignes)} escales relues. Les autres gardent leur type. {faibles} réponses incertaines gardent le type actuel.
Tout est coché : décochez ce qui est faux, puis cliquez « Enregistrer ma validation » (un fichier part dans Téléchargements).</p>
<p><button id="ok" style="font-size:1.1em;padding:.5em 1em;position:sticky;top:1em">Enregistrer ma validation</button> <span id="compte"></span></p>
{"".join(corps)}
<script>
const cases = () => [...document.querySelectorAll('input[data-lieu]')];
const compter = () => document.getElementById('compte').textContent = cases().filter(c => c.checked).length + ' / ' + cases().length + ' acceptés';
document.querySelectorAll('input.groupe').forEach(g => g.onchange = () => {{
  g.closest('h2').nextElementSibling.querySelectorAll('input[data-lieu]').forEach(c => c.checked = g.checked); compter(); }});
cases().forEach(c => c.onchange = compter); compter();
document.getElementById('ok').onclick = () => {{
  const v = {{fichier: "{VALIDATION}", oui: cases().filter(c => c.checked).map(c => c.dataset.lieu),
             non: cases().filter(c => !c.checked).map(c => c.dataset.lieu)}};
  const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([JSON.stringify(v)], {{type: 'application/json'}}));
  a.download = "{VALIDATION}"; a.click(); document.getElementById('ok').textContent = 'Enregistré : dites « fait » à Claude';
}};
</script>""", encoding="utf-8")
    return len(changes)


def main():
    args = sys.argv[1:]
    if "--page" in args:
        print(f"{page(list(lire().values()))} changements dans {PAGE.relative_to(RACINE)}")
        return
    if "--valider" in args:
        print("%d acceptés, %d écartés" % valider(list(lire().values())))
        return
    if "--appliquer" in args:
        print(f"{appliquer(list(lire().values()))} types d'installation reportés")
        return
    lignes = construire(lire())
    ecrire(lignes)
    if "--ia" in args:
        limite = int(args[args.index("--limite") + 1]) if "--limite" in args else 0
        relire_ia(lignes, limite)
    faits = sum(1 for x in lignes if x["propose"])
    print(f"{len(lignes)} escales, {faits} classées, {len(lignes) - faits} à relire ; {SORTIE.relative_to(RACINE)}")


if __name__ == "__main__":
    main()
