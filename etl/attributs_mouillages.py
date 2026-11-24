"""Relecture des mouillages par le fondateur (D016) : data/review/attributs-mouillages.csv.

Usage : python3 etl/attributs_mouillages.py           réécrit le CSV : une ligne par fiche de mouillage, colonnes « _auto »
                                                       recalculées d'après les guides (site/attributs_mouillage.py),
                                                       colonnes sans suffixe (celles du fondateur) gardées telles quelles
        python3 etl/attributs_mouillages.py serveur   formulaire sur http://localhost:8004 (ou double-clic sur
                                                       « Relire les mouillages.command ») : chaque fiche montre ce que le
                                                       site affiche ; « Enregistrer » n'écrit que ce qui diffère des guides
Dans le CSV, « - » efface une valeur automatique fausse.
"""
import csv
import html
import http.server
import json
import subprocess
import sys
import threading
import webbrowser
from datetime import date
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "site"))
import attributs_mouillage as am  # noqa: E402
import evaluation  # noqa: E402
import referentiel  # noqa: E402
import donnees  # noqa: E402
import fiche_auto  # noqa: E402

PORT = 8004
SITE = "http://localhost:8000"  # site/serveur.py
CHAMPS = [c for c, _, _ in am.CHAMPS] + ["relu"]
SANS_AUTO = ("bouees", "saison", "clearance_detail", "surete_note", "calme_note", "nuit", "relu")  # le fondateur seul les remplit
AUTO = tuple(c for c in CHAMPS if c not in SANS_AUTO)  # champs que les guides (ou le calcul) peuvent proposer
COLONNES = ["lieu", "nom", "zone"] + [c for champ in CHAMPS for c in ([f"{champ}_auto", champ] if champ in AUTO else [champ])]
PERMIS = {c: v for c, _, v in am.CHAMPS} | {"relu": ("oui",)}
MULTIPLES = referentiel.MULTIPLES
NR = ("", "Non renseigné")
DIRECTIONS = list(referentiel.SECTEURS)


def mouillages():
    """[(lieu, nom affiché, zone, chemin de la fiche, passage des guides)] : toutes les fiches de mouillage, rédigées comprises."""
    d = donnees.charger()
    res = []
    for lieu in fiche_auto.escales(d, set()):
        if lieu["type"] != "mouillage":
            continue
        z = d["par_cle"][lieu["zone_key"]]
        pays = donnees.imp.PAYS[z["pays"]]
        zone = pays if z["niveau"] == "pays" else f'{pays} · {z["nom"]}'
        res.append((lieu["ext_key"], fiche_auto.nom_affiche(d, lieu), zone, d["chemins_lieux"][lieu["ext_key"]],
                    fiche_auto.passages().get(lieu["ext_key"])))
    return res


def ecrire(fondateur):
    lignes = []
    for cle, nom, zone, _, passage in mouillages():
        ligne = {"lieu": cle, "nom": nom, "zone": zone, **fondateur.get(cle, {})}
        ligne.update({f"{k}_auto": v for k, v in am.automatique(passage).items()})
        lignes.append(ligne)
    vus = {ligne["lieu"] for ligne in lignes}
    lignes += [{"lieu": cle, **v} for cle, v in fondateur.items() if cle not in vus and v]  # fiche retirée : gardée
    am.CORRECTIONS.parent.mkdir(parents=True, exist_ok=True)
    with am.CORRECTIONS.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, COLONNES, extrasaction="ignore")
        w.writeheader()
        w.writerows(lignes)
    return len(lignes)


def migrer():
    """Une fois (D029) : convertit les colonnes du fondateur aux anciens champs vers le référentiel, puis réécrit le CSV."""
    with am.CORRECTIONS.open(encoding="utf-8") as f:
        lignes = list(csv.DictReader(f))
    fondateur = {}
    for r in lignes:
        ancien = {k: v.strip() for k, v in r.items() if v and v.strip() and not k.endswith("_auto") and k not in ("lieu", "nom", "zone")}
        nouveau = {k: v for k, v in ancien.items() if k.startswith("svc_") or k in PERMIS and k not in am.ANCIENS_CHAMPS}
        nouveau.update(referentiel.depuis_ancien(ancien))
        if nouveau:
            fondateur[r["lieu"]] = nouveau
    return ecrire(fondateur)


def run():
    n = ecrire(am.corrections())
    print(f"{n} mouillages dans {am.CORRECTIONS.relative_to(RACINE)}")


def colonne_fondateur(champ, valeur, auto):
    """Ce que le fondateur écrit : rien si la valeur est celle des guides, « - » s'il efface une valeur des guides."""
    valeur = " ".join(str(valeur).split())[:160]
    if champ in MULTIPLES:
        if set(am._liste(valeur)) == set(am._liste(auto)):
            return ""
    elif valeur == auto:
        return ""
    if not valeur:
        return "-" if auto else ""
    permis = PERMIS.get(champ)
    if champ == "amarrage":
        permis = [m + s for m in am.MODES for s in ("", "?")]
    if permis and not all(x in permis for x in (am._liste(valeur) if champ in MULTIPLES else [valeur])):
        raise ValueError(f"valeur refusée pour {champ} : {valeur}")
    return valeur


def description(cle, passage, valeurs):
    """La description réécrite d'un mouillage, telle que le fondateur la laisse dans le formulaire (D025)."""
    lignes = fiche_auto.lire_descriptions()
    ancienne = lignes.get(cle, {})
    mouillage = valeurs.get("desc_mouillage", ancienne.get("mouillage", "")).strip()  # D029 : plus saisi ici, gardé tel quel
    terre = valeurs.get("desc_terre", "").strip()
    if not mouillage and not terre:
        lignes.pop(cle, None)
    else:
        ancienne = lignes.get(cle, {})
        changee = (ancienne.get("mouillage"), ancienne.get("terre")) != (mouillage, terre)
        lignes[cle] = {"lieu": cle, "nom": ancienne.get("nom", valeurs.get("nom", "")), "mouillage": mouillage, "terre": terre,
                       "source": fiche_auto.empreinte(passage) if passage else "", "relu": valeurs.get("desc_relu", ""),
                       "date": date.today().isoformat() if changee or not ancienne.get("date") else ancienne["date"]}
    fiche_auto.ecrire_descriptions(lignes)
    fiche_auto.descriptions.cache_clear()


def enregistrer(entree):
    """`entree` : {lieu : {champ : valeur affichée}} ; renvoie le nombre de mouillages relus."""
    connus = {cle: passage for cle, *_, passage in mouillages()}
    fondateur = am.corrections()
    for cle, valeurs in entree.items():
        if cle not in connus:
            raise ValueError(f"mouillage inconnu : {cle}")
        auto = am.automatique(connus[cle])
        fondateur[cle] = {c: v for c in CHAMPS if c in valeurs and (v := colonne_fondateur(c, valeurs[c], auto.get(c, "")))}
        if "desc_mouillage" in valeurs or "desc_terre" in valeurs:
            description(cle, connus[cle], valeurs)
    ecrire(fondateur)
    return sum(1 for v in fondateur.values() if v.get("relu") == "oui")


def _option(valeur, texte, actuelle):
    return f'<option value="{html.escape(valeur)}"{" selected" if valeur == actuelle else ""}>{html.escape(texte)}</option>'


def _choix(champ, libelle, options, valeur, vide="Non renseigné"):
    o = _option("", vide, valeur) + "".join(_option(v, t, valeur) for v, t in options)
    return f'<label>{html.escape(libelle)}<select data-c="{champ}">{o}</select></label>'


def _texte(champ, libelle, valeur):
    return f'<label>{html.escape(libelle)}<input data-c="{champ}" value="{html.escape(valeur)}"></label>'


def _cases(champ, libelle, options, valeurs):
    cases = "".join(f'<label class="case"><input type="checkbox" data-m="{champ}" value="{v}"{" checked" if v in valeurs else ""}>'
                    f"{html.escape(t)}</label>" for v, t in options)
    return f"<fieldset><legend>{html.escape(libelle)}</legend>{cases}</fieldset>"


def _etoiles(note):
    return "" if note is None else " " + "★" * round(note / 2) + "☆" * (5 - round(note / 2))


# Le formulaire, bloc par bloc (docs/REFERENTIEL-MOUILLAGE.md) ; « amarrage » a ses propres listes (oui, à confirmer).
BLOCS = [
    ("Amarrage et fond", ("bouees", "capacite", "fond", "profondeur", "tenue_experience")),
    ("Bateau et exposition", ("tirant_max", "longueur_max", "maree", "abri_de", "houle_de", "vent_irregulier", "saison", "abri_cyclonique")),
    ("Règles et douane", ("statut", "statut_detail", "clearance", "clearance_detail")),
    ("Débarquement et prix", ("trajet_annexe", "debarque_mouille", "prix_montant", "prix_devise", "prix_detail")),
    ("Activités", ("activites",)),
]
FAITS = {c: (libelle, genre, valeurs) for c, libelle, genre, valeurs in referentiel.FAITS}


def _fait(champ, a):
    libelle, genre, valeurs = FAITS[champ]
    if genre == "multi":
        return _cases(champ, libelle, valeurs, am._liste(a.get(champ, "")))
    if genre == "choix":
        return _choix(champ, libelle, valeurs, a.get(champ, ""))
    return _texte(champ, libelle, a.get(champ, ""))


def formulaire_referentiel(a):
    """Les champs du référentiel (D029) : faits par blocs, dix critères à saisir, six critères calculés (forçables),
    nuit, services « Autour ». Chaque critère montre ses valeurs avec leurs étoiles de mer ; un calculé, sa valeur du moment."""
    s = evaluation.evaluer(a)
    o = []
    for titre, champs in BLOCS:
        multi = "".join(_fait(c, a) for c in champs if FAITS[c][1] == "multi")
        simples = "".join(_fait(c, a) for c in champs if FAITS[c][1] != "multi")
        o.append(f'<fieldset class="bloc"><legend>{titre}</legend><div class="grille">{simples}</div>{multi}</fieldset>')
    saisis = "".join(_choix(c, libelle, [(v, f"{t}{_etoiles(n)}" if n is not None else t) for v, t, n in valeurs], a.get(c, ""))
                     for c, libelle, _, calcule, valeurs in referentiel.CRITERES if not calcule)
    notes = {x["cle"]: x for x in s["criteres"]}
    calcules = ""
    for c, libelle, _, calcule, valeurs in referentiel.CRITERES:
        if not calcule:
            continue
        x = notes[c]
        actuel = (f"{x['valeur_libelle']} ({str(x['note']).replace('.', ',')}/10)" if x["note"] is not None else x["valeur_libelle"]) \
            if x["valeur"] else "pas assez de données"
        vide = f"Calcul : {actuel}"
        calcules += _choix(c, libelle, [(v, f"Forcer : {t}{_etoiles(n)}") for v, t, n in valeurs],
                           a.get(c, ""), vide)
    nuit = dict(referentiel.NUIT).get(s["nuit"], "pas assez de données")
    calcules += _choix("nuit", "Nuit", [(v, f"Forcer : {t}") for v, t in referentiel.NUIT],
                       a.get("nuit", ""), f"Calcul : {nuit}")
    o.append(f'<fieldset class="bloc"><legend>Critères à saisir (étoiles de mer)</legend><div class="grille">{saisis}</div>'
             f'<div class="grille">{_texte("surete_note", "Sûreté : précision", a.get("surete_note", ""))}'
             f'{_texte("calme_note", "Calme : précision", a.get("calme_note", ""))}'
             f'{_texte("affluence_periode", "Période chargée", a.get("affluence_periode", ""))}</div></fieldset>')
    o.append(f'<fieldset class="bloc"><legend>Critères calculés à partir des faits : ne forcer que si le calcul se trompe</legend>'
             f'<div class="grille">{calcules}</div></fieldset>')
    autour = "".join(f'<div class="categorie"><strong>{html.escape(cat)}</strong><div class="grille">'
                     + "".join(_choix(f"svc_{k}", libelle, referentiel.PRESENCE, a.get(f"svc_{k}", ""), "—") for k, libelle in liste)
                     + "</div></div>" for cat, liste in referentiel.AUTOUR)
    o.append(f'<details class="bloc"><summary>Autour : services à terre (sur place, à proximité, absent)</summary>{autour}</details>')
    note = "Pas encore de note" if s["note"] is None else f'{str(s["note"]).replace(".", ",")}/10 {s["libelle"]}'
    o.append(f'<p class="score">Nootik score : <strong>{note}</strong> · confiance {s["confiance"]}'
             + (f' · plafonné : {s["plafond"]}' if s["plafond"] else "") + "</p>")
    return "".join(o)


def carte(cle, nom, zone, chemin, passage, fondateur):
    a = am.attributs(cle, passage, fondateur)
    desc = fiche_auto.descriptions().get(cle, {})
    modes = am._liste(a.get("amarrage", ""))
    amarrage = ""
    for m, libelle in am.MODES.items():
        actuel = "oui" if m in modes else "?" if f"{m}?" in modes else ""
        options = "".join(f'<option value="{v}"{" selected" if v == actuel else ""}>{t}</option>'
                          for v, t in (("", "—"), ("oui", "Oui"), ("?", "À confirmer")))
        amarrage += f'<label>{libelle}<select data-mode="{m}">{options}</select></label>'
    guide = "".join(f"<p><strong>{html.escape(t)}</strong> : {html.escape(am.nettoyer(v))}</p>" for t, v in passage["colonnes"] if v) \
        if passage else "<p>Pas de passage dans les guides.</p>"
    relu = a.get("relu") == "oui"
    relue = "".join(f'<option value="{v}"{" selected" if v == desc.get("relu", "") else ""}>{t}</option>'
                    for v, t in (("", "—"), ("oui", "Oui"), ("non", "Non : afficher le guide")))  # Python 3.9 : pas de f-string imbriquée
    return (f'<article data-lieu="{html.escape(cle)}" data-recherche="{html.escape((nom + " " + zone).lower())}"{" class=relu" if relu else ""}>'
            f'<header><h3><a href="{SITE}{chemin}" target="_blank">{html.escape(nom)}</a></h3>'
            f'<label class="case relu"><input type="checkbox" data-c="relu"{" checked" if relu else ""}>Relu</label></header>'
            f"<details><summary>Texte du guide</summary>{guide}</details>"
            f'<fieldset class="desc"><legend>Texte « À terre » (la description du mouillage s’écrit dans le champ « Description » de l’admin, D029)</legend>'
            f'<label>À terre<textarea data-c="desc_terre" rows="2">{html.escape(desc.get("terre", ""))}</textarea></label>'
            f'<label>Relue<select data-c="desc_relu">{relue}</select></label></fieldset>'
            f'<fieldset><legend>Type de mouillage</legend>{amarrage}</fieldset>'
            f"{formulaire_referentiel(a)}"
            "</article>")


STYLE = """
  :root { color-scheme: light dark; --trait: #c9d3dc; --doux: #5b6b7a; --accent: #0b5f8a; --relu: #e7f4ea }
  @media (prefers-color-scheme: dark) { :root { --trait: #34414d; --doux: #a3b1be; --accent: #6cc0ea; --relu: #1d3325 } }
  body { font: 15px/1.5 system-ui, sans-serif; margin: 0 auto; max-width: 980px; padding: 16px 16px 96px }
  h1 { font-size: 22px; margin: 0 0 4px } h2 { font-size: 18px; margin: 28px 0 8px } h3 { font-size: 16px; margin: 0 }
  .consigne, summary, legend { color: var(--doux) }
  .filtres { display: flex; gap: 12px; flex-wrap: wrap; margin: 12px 0 }
  .desc textarea { width: 100%; box-sizing: border-box; font: inherit } .desc label { display: block; margin: 4px 0 }
  article { border: 1px solid var(--trait); border-radius: 8px; padding: 12px 14px; margin: 10px 0 }
  article.relu { background: var(--relu) }
  header { display: flex; justify-content: space-between; align-items: center; gap: 12px }
  a { color: var(--accent) }
  details p { margin: 6px 0; font-size: 14px }
  .bloc { display: block; margin: 12px 0 } .bloc > legend, .bloc > summary { font-weight: 600; color: inherit; font-size: 14px }
  .categorie { margin: 6px 0 } .score { margin: 8px 0 }
  .grille { display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 8px 12px; margin: 8px 0 }
  label { display: flex; flex-direction: column; gap: 2px; font-size: 13px; color: var(--doux) }
  label.case { flex-direction: row; align-items: center; gap: 4px; color: inherit; font-size: 14px }
  fieldset { border: 0; padding: 0; margin: 8px 0; display: flex; flex-wrap: wrap; gap: 6px 14px; align-items: end }
  legend { font-size: 13px; padding: 0; margin-bottom: 2px }
  select, input:not([type]) { font: inherit; padding: 4px 6px; min-height: 32px }
  .barre { position: fixed; left: 0; right: 0; bottom: 0; display: flex; gap: 12px; align-items: center; flex-wrap: wrap;
    padding: 12px 16px; background: Canvas; border-top: 1px solid var(--trait) }
  .barre button { font: 600 15px system-ui; padding: 10px 16px; border-radius: 6px; border: 0; background: var(--accent);
    color: Canvas; cursor: pointer }
"""
SCRIPT = """
const cartes = [...document.querySelectorAll('article')];
const etat = document.getElementById('etat');
function filtrer() {
  const q = document.getElementById('q').value.toLowerCase(), f = document.getElementById('f').value;
  for (const c of cartes) {
    const relu = c.querySelector('[data-c=relu]').checked;
    c.hidden = !c.dataset.recherche.includes(q) || (f === 'a' && relu) || (f === 'r' && !relu);
  }
  for (const h of document.querySelectorAll('h2')) {
    let n = h.nextElementSibling, vis = false;
    while (n && n.tagName === 'ARTICLE') { vis ||= !n.hidden; n = n.nextElementSibling; }
    h.hidden = !vis;
  }
}
document.getElementById('q').addEventListener('input', filtrer);
document.getElementById('f').addEventListener('change', filtrer);
for (const c of cartes) c.querySelector('[data-c=relu]').addEventListener('change', e => c.classList.toggle('relu', e.target.checked));
function valeurs(c) {
  const v = {};
  for (const x of c.querySelectorAll('[data-c]')) v[x.dataset.c] = x.type === 'checkbox' ? (x.checked ? 'oui' : '') : x.value;
  const modes = [...c.querySelectorAll('[data-mode]')];
  v.amarrage = [...modes.filter(m => m.value === 'oui').map(m => m.dataset.mode),
                ...modes.filter(m => m.value === '?').map(m => m.dataset.mode + '?')].join(';');
  for (const m of new Set([...c.querySelectorAll('[data-m]')].map(x => x.dataset.m))) v[m] = [...c.querySelectorAll(`[data-m=${m}]:checked`)].map(x => x.value).join(';');
  return v;
}
async function envoyer(url, corps) {
  const r = await fetch(url, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(corps)});
  const j = await r.json();
  if (!r.ok) throw new Error(j.erreur);
  return j;
}
document.getElementById('enregistrer').addEventListener('click', async () => {
  etat.textContent = 'Enregistrement…';
  try {
    const j = await envoyer('/api/enregistrer', Object.fromEntries(cartes.map(c => [c.dataset.lieu, valeurs(c)])));
    etat.textContent = `Enregistré : ${j.relus} mouillages relus sur ${cartes.length}.`;
  } catch (e) { etat.textContent = 'Échec : ' + e.message; }
});
document.getElementById('construire').addEventListener('click', async () => {
  etat.textContent = 'Mise à jour du site (environ une minute)…';
  try { await envoyer('/api/construire', {}); etat.textContent = 'Site à jour : rechargez la fiche sur localhost:8000.'; }
  catch (e) { etat.textContent = 'Échec : ' + e.message; }
});
"""


def page():
    fondateur = am.corrections()
    liste = mouillages()
    relus = sum(1 for cle, *_ in liste if fondateur.get(cle, {}).get("relu") == "oui")
    o, zone_courante = [], None
    for cle, nom, zone, chemin, passage in sorted(liste, key=lambda x: (x[2], x[1])):
        if zone != zone_courante:
            o.append(f"<h2>{html.escape(zone)}</h2>")
            zone_courante = zone
        o.append(carte(cle, nom, zone, chemin, passage, fondateur))
    return (f'<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, '
            f'initial-scale=1"><title>Relire les mouillages</title><style>{STYLE}</style></head><body>'
            f"<h1>Relire les mouillages</h1><p class=consigne>{len(liste)} mouillages, {relus} relus. Chaque fiche montre ce que "
            "le site affiche, pré-rempli d’après les guides. Corrigez, complétez ce que vous savez (dix critères à saisir, "
            "faits, services autour), cochez « Relu », puis « Enregistrer ». Laisser « Non renseigné » plutôt que deviner.</p>"
            '<div class="filtres"><input id="q" placeholder="Chercher un mouillage ou une île"><select id="f">'
            '<option value="">Tous</option><option value="a">À relire</option><option value="r">Relus</option></select></div>'
            f'{"".join(o)}<div class="barre"><button id="enregistrer" type="button">Enregistrer</button>'
            '<button id="construire" type="button">Mettre à jour le site</button><span id="etat" role="status"></span></div>'
            f"<script>{SCRIPT}</script></body></html>")


VERROU = threading.Lock()


class Formulaire(http.server.BaseHTTPRequestHandler):
    def repondre(self, code, corps, type_="application/json"):
        if type_ == "application/json":
            corps = json.dumps(corps, ensure_ascii=False)
        corps = corps.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", f"{type_}; charset=utf-8")
        self.send_header("Content-Length", str(len(corps)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(corps)

    def hote_connu(self):
        """Un autre nom d'hôte qui pointerait vers cette machine (rebinding DNS) n'obtient rien."""
        return self.headers.get("Host") in (f"localhost:{PORT}", f"127.0.0.1:{PORT}")

    def do_GET(self):
        if not self.hote_connu() or self.path != "/":
            return self.repondre(404, {"erreur": "Introuvable"})
        self.repondre(200, page(), "text/html")

    def do_POST(self):
        # Une page d'un autre site n'envoie pas notre Origin, et son JSON exige une requête CORS préalable, sans réponse ici.
        origine_ok = self.headers.get("Origin") == f"http://{self.headers.get('Host')}"
        if not (self.hote_connu() and origine_ok and self.headers.get("Content-Type", "").startswith("application/json")):
            return self.repondre(403, {"erreur": "Refusé"})
        try:
            entree = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
            with VERROU:
                if self.path == "/api/enregistrer":
                    return self.repondre(200, {"relus": enregistrer(entree)})
                if self.path == "/api/construire":
                    subprocess.run([sys.executable, str(RACINE / "site/build.py")], check=True, capture_output=True)
                    return self.repondre(200, {})
        except (ValueError, subprocess.CalledProcessError) as err:
            return self.repondre(400, {"erreur": str(err)})
        self.repondre(404, {"erreur": "Introuvable"})

    def log_message(self, *args):
        pass


def serveur():
    run()
    try:
        s = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), Formulaire)
    except OSError:
        raise SystemExit(f"Le port {PORT} est occupé : le formulaire est sans doute déjà ouvert sur http://localhost:{PORT}/")
    print(f"Formulaire ouvert sur http://localhost:{PORT}/\nFermez cette fenêtre (ou Ctrl+C) pour l'arrêter.")
    webbrowser.open(f"http://localhost:{PORT}/")
    try:
        s.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    if sys.argv[1:] == ["migrer"]:
        print(f"{migrer()} mouillages convertis au référentiel (D029)")
    else:
        serveur() if sys.argv[1:] == ["serveur"] else run()
