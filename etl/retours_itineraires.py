"""Retours des membres sur les itinéraires générés (D065, docs/ITINERAIRE.md §11) : agrégats à relire avant tout recalage.

Usage : python3 etl/retours_itineraires.py [--depuis AAAA-MM-JJ] [--fichier retours.json]
Lit la table itineraire_retours (db/migrations/012) avec PORTOLEA_SUPABASE_URL et PORTOLEA_SUPABASE_SERVICE (environnement,
sinon .env ; la clé de service passe outre les règles de la base : jamais dans le site). `--fichier` lit des retours d'essai
(liste JSON de lignes de la table) au lieu de Supabase. `--depuis` : seulement les retours reçus depuis le dernier recalage.
Écrit, sans LLM et toujours de la même façon :
- data/review/retours-itineraires.csv : une ligne par port de départ, durée, niveau, escale et échange d'escale (nombre de
  retours et de membres, note moyenne, raisons, escale signalée ou remplacée, réglage à regarder) ; ni membre ni commentaire ;
- data/review/retours-itineraires-detail.csv (hors Git) : une ligne par retour, avec le commentaire, sans le membre.
Un constat ne change rien tout seul : le fondateur décide du réglage (REGLES de site/assets/itineraire.js ou une table
data/raw/passages/*.csv). Requêtes par curl.
"""
import csv
import json
import statistics
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "site"))
import page_compte  # noqa: E402

SORTIE = RACINE / "data/review/retours-itineraires.csv"
DETAIL = RACINE / "data/review/retours-itineraires-detail.csv"
PAGE = 1000  # lignes par requête (limite de PostgREST)
FIABLE = (5, 3)  # retours et membres au moins pour qu'un groupe justifie un recalage

# Les codes des pastilles de site/assets/itineraire-page.js (RAISONS) et le réglage que chacune fait regarder.
RAISONS = {
    "etapes_longues": "REGLES.niveau (milles, heures), rythme.*.nm, grande, traversee",
    "etapes_courtes": "REGLES.rythme.*.nm, saut, etapeMin",
    "escale_decevante": "fiche de l'escale (critères) ; REGLES.inconnue, sansAvis, paysage",
    "escale_manquante": "escales-classiques.csv ; REGLES.classique, classiqueVoeu",
    "trop_sur_place": "REGLES.classiqueRepos, repos, sejour, deja",
    "pas_assez_sur_place": "REGLES.rythme.*.repos, repos, sejour",
    "formalites": "clearance.csv, formalites-pays.csv ; REGLES.frontiere, crochet, frontiereRetour",
    "horaires": "REGLES.depart, departTot, margeNuit, priseEnMain, margeRetour",
}
DUREES = [(4, "1-4 nuits"), (8, "5-8 nuits"), (14, "9-14 nuits"), (99, "15 nuits et plus")]
COLONNES = ["groupe", "cle", "nom", "retours", "membres", "note_moyenne", "notes_1_2", "raisons", "jours_signales",
            "remplacee", "remplacee_par", "nm_median_signale", "heures_median_signale", "piste", "fiable"]
COLONNES_DETAIL = ["id", "cree_le", "note", "depart", "retour", "nuits", "niveau", "rythme", "bateau", "raisons", "jours",
                   "changees", "variante", "enregistre", "commentaire"]


def appeler(chemin, config):
    r = subprocess.run(["curl", "-s", "-m", "30", "-H", f"apikey: {config['cle']}", "-H", f"Authorization: Bearer {config['cle']}",
                        "-w", "\n%{http_code}", config["url"] + chemin], capture_output=True, text=True)
    corps, _, code = r.stdout.rpartition("\n")
    if code != "200":
        raise SystemExit(f"Supabase répond {code or 'rien'} sur {chemin} : {corps[:200]}")
    return json.loads(corps or "[]")


def telecharger(config, depuis=None):
    retours, decalage = [], 0
    filtre = f"&cree_le=gte.{depuis}" if depuis else ""
    while True:
        page = appeler("/rest/v1/itineraire_retours?select=id,membre_id,note,raisons,jours,commentaire,parametres,programme,signaux,cree_le"
                       f"{filtre}&order=id&limit={PAGE}&offset={decalage}", config)
        retours += page
        if len(page) < PAGE:
            return retours
        decalage += PAGE


def nom(cle):
    """Les clés d'escale finissent par le nom, qui peut contenir « / » (« guides…/martinique-1….md/Sainte-Anne, Pointe Marin / Les Boucaniers »)."""
    return (cle or "").split("/", 2)[-1]


def duree(nuits):
    return next(libelle for borne, libelle in DUREES if (nuits or 0) <= borne)


def jours_signales(r):
    """Les journées du programme que le membre a cochées (numéros J1, J2… ; un numéro hors du programme est ignoré)."""
    jours = (r.get("programme") or {}).get("jours") or []
    return [jours[n - 1] for n in sorted(set(r.get("jours") or [])) if isinstance(n, int) and 1 <= n <= len(jours)]


def mediane(valeurs):
    valeurs = [v for v in valeurs if isinstance(v, (int, float))]
    return round(statistics.median(valeurs), 1) if valeurs else ""


class Groupe:
    def __init__(self):
        self.notes, self.membres, self.raisons = [], set(), Counter()
        self.signales, self.remplacee, self.par, self.nm, self.heures = 0, 0, Counter(), [], []

    def ajouter(self, r, raisons=None):
        self.notes.append(r["note"])
        self.membres.add(r.get("membre_id") or r["id"])
        self.raisons.update(r.get("raisons") or [] if raisons is None else raisons)

    def ligne(self, groupe, cle):
        n = len(self.notes)
        haut = self.raisons.most_common(1)
        return {"groupe": groupe, "cle": cle, "nom": nom(cle) if groupe in ("escale", "depart") else "", "retours": n,
                "membres": len(self.membres), "note_moyenne": round(sum(self.notes) / n, 2) if n else "",
                "notes_1_2": sum(1 for x in self.notes if x <= 2),
                "raisons": " ; ".join(f"{c} {k}" for c, k in sorted(self.raisons.items(), key=lambda x: (-x[1], x[0]))),
                "jours_signales": self.signales or "", "remplacee": self.remplacee or "",
                "remplacee_par": " ; ".join(f"{nom(c)} {k}" for c, k in sorted(self.par.items(), key=lambda x: (-x[1], x[0]))[:3]),
                "nm_median_signale": mediane(self.nm), "heures_median_signale": mediane(self.heures),
                "piste": RAISONS.get(haut[0][0], "") if haut else "",
                "fiable": "oui" if n >= FIABLE[0] and len(self.membres) >= FIABLE[1] else "non"}


def agreger(retours):
    """Lignes du CSV de revue, triées par groupe puis par nombre de retours (le plus parlant d'abord)."""
    groupes = defaultdict(Groupe)
    for r in retours:
        d, p, s = r.get("parametres") or {}, r.get("programme") or {}, r.get("signaux") or {}
        groupes[("depart", d.get("depart") or "?")].ajouter(r)
        groupes[("duree", duree(p.get("nuits")))].ajouter(r)
        groupes[("niveau", d.get("niveau") or "?")].ajouter(r)
        signales = jours_signales(r)
        for cle in dict.fromkeys(j["nuit"] for j in p.get("jours") or [] if j.get("nuit")):
            g = groupes[("escale", cle)]
            ici = [j for j in signales if j.get("nuit") == cle or j.get("vers") == cle]
            g.ajouter(r, raisons=(r.get("raisons") or []) if ici else [])  # les raisons ne comptent qu'aux escales des jours cochés
            g.signales += len(ici)
            if "etapes_longues" in (r.get("raisons") or []):
                g.nm += [j.get("nm") for j in ici]
                g.heures += [j.get("heures") for j in ici]
        for c in s.get("changees") or []:
            if not c.get("avant") or not c.get("apres"):
                continue
            g = groupes[("escale", c["avant"])]
            g.remplacee += 1
            g.par[c["apres"]] += 1
            groupes[("echange", f"{c['avant']} > {c['apres']}")].ajouter(r, raisons=[])
    ordre = ["depart", "duree", "niveau", "escale", "echange"]
    lignes = [g.ligne(k[0], k[1]) for k, g in groupes.items() if g.notes or g.remplacee]
    return sorted(lignes, key=lambda x: (ordre.index(x["groupe"]), -x["retours"], -(x["remplacee"] or 0), x["cle"]))


def detail(retours):
    o = []
    for r in sorted(retours, key=lambda x: x["id"]):
        d, p, s = r.get("parametres") or {}, r.get("programme") or {}, r.get("signaux") or {}
        b = d.get("bateau") or {}
        o.append({"id": r["id"], "cree_le": (r.get("cree_le") or "")[:10], "note": r["note"], "depart": nom(d.get("depart")),
                  "retour": nom(d.get("retour") or d.get("depart")), "nuits": p.get("nuits", ""), "niveau": d.get("niveau", ""),
                  "rythme": p.get("rythme") or d.get("rythme") or "", "bateau": f"{b.get('type', '')} {b.get('longueur', '')}".strip(),
                  "raisons": " ".join(r.get("raisons") or []),
                  "jours": " ; ".join(f"J{n} {nom(j.get('nuit') or j.get('vers'))}" for n, j in
                                      zip(sorted(set(r.get("jours") or [])), jours_signales(r))),
                  "changees": " ; ".join(f"J{c.get('jour')} {nom(c.get('avant'))} > {nom(c.get('apres'))}" for c in s.get("changees") or []),
                  "variante": s.get("variante", ""), "enregistre": "oui" if s.get("enregistre") else "non",
                  "commentaire": " ".join((r.get("commentaire") or "").split())})
    return o


def ecrire(rows, colonnes, chemin):
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with chemin.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=colonnes)
        w.writeheader()
        w.writerows(rows)


def option(nom_):
    return sys.argv[sys.argv.index(nom_) + 1] if nom_ in sys.argv[:-1] else None


def main():
    depuis, fichier = option("--depuis"), option("--fichier")
    if fichier:
        retours = [r for r in json.loads(Path(fichier).read_text(encoding="utf-8")) if not depuis or r.get("cree_le", "") >= depuis]
    else:
        config = {"url": page_compte.reglage("PORTOLEA_SUPABASE_URL").rstrip("/"), "cle": page_compte.reglage("PORTOLEA_SUPABASE_SERVICE")}
        if not config["url"] or not config["cle"]:
            raise SystemExit("PORTOLEA_SUPABASE_URL et PORTOLEA_SUPABASE_SERVICE manquent (.env, docs/SUPABASE.md).")
        retours = telecharger(config, depuis)
    lignes = agreger(retours)
    ecrire(lignes, COLONNES, SORTIE)
    ecrire(detail(retours), COLONNES_DETAIL, DETAIL)
    fiables = sum(1 for x in lignes if x["fiable"] == "oui")
    print(f"{len(retours)} retours, {len(lignes)} lignes dont {fiables} assez fournies → {SORTIE.relative_to(RACINE)}, "
          f"{DETAIL.relative_to(RACINE)}")


if __name__ == "__main__":
    main()
