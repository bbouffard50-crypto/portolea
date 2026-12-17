"""Page « Calendrier des événements » (D127) : /fr/calendrier/, fêtes, régates et festivals par mois, puis par bassin.

Deux sources, déjà publiées sur le site : le calendrier relu des escales (data/review/evenements.csv, D039), chaque événement
renvoyant à la fiche de son lieu, et les événements des textes de zones (site/contenu/zones/*.json), renvoyant à la page de la
zone. Un même nom dans un bassin n'est listé qu'une fois (le CSV l'emporte). Chaque mois a une ancre neutre (#m1 … #m12),
la même dans toutes les langues : le post hebdomadaire des groupes Facebook pointe vers le mois en cours. Les rendez-vous
hebdomadaires et ceux de toute l'année ont leur propre section (#chaque-semaine). Aucune source n'est affichée (D036).
"""
import donnees
import evenements
import page_zone
from composants import SITE_URL, e, json_ld, noeuds_site

NOM = "calendrier"
CHEMIN = f"/{donnees.LANGUE}/{NOM}/"
TITRE = "Calendrier des événements nautiques"
TOUTE_L_ANNEE = 8  # un événement sur 8 mois ou plus n'a pas sa place dans chaque mois : section « Chaque semaine »


def collecter(d, publies, zones_publiees, fiches_publiees):
    """[{nom, mois, lieu, url, bassin, hebdo}] : le CSV relu, puis les événements des zones, sans doublon de nom par bassin.
    `publies` : bassins publiés, dans l'ordre ; `zones_publiees`, `fiches_publiees` : chemins des pages construites."""
    bassin_de_zone = {}
    for b in publies:  # une zone de deux bassins (la France) va au premier
        for z in donnees.vue(d, b)["zones"]:
            bassin_de_zone.setdefault(z["ext_key"], b["cle"])
    out, vus = [], set()
    for ev in evenements.lire():
        url = next((d["chemins_lieux"][k] for k in ev["lieux"] if d["chemins_lieux"].get(k) in fiches_publiees), None)
        url = url or (d["chemins"].get(ev["zone"]) if d["chemins"].get(ev["zone"]) in zones_publiees else None)
        b = bassin_de_zone.get(ev["zone"])
        if not url or not b:
            continue
        vus.add((b, ev["nom"].casefold()))
        out.append({"nom": ev["nom"], "mois": ev["mois"], "lieu": ev["ville"], "url": url, "bassin": b,
                    "hebdo": ev["genre"] == "fete_hebdo" or len(ev["mois"]) >= TOUTE_L_ANNEE})
    faites = set()
    for z in d["zones"]:
        relatif, b = d["chemins"][z["ext_key"]], bassin_de_zone.get(z["ext_key"])
        if relatif in faites or relatif not in zones_publiees or not b:
            continue
        faites.add(relatif)
        for ev in page_zone.contenu_zone(relatif).get("evenements", []):
            if (b, ev["nom"].casefold()) in vus:
                continue
            vus.add((b, ev["nom"].casefold()))
            out.append({"nom": ev["nom"], "mois": ev["mois"], "lieu": donnees.nom_zone(z), "url": relatif, "bassin": b,
                        "hebdo": len(ev["mois"]) >= TOUTE_L_ANNEE})
    return out


def item(ev):
    return (f'<li><span class="z-quand">{e(evenements.quand_court(ev["mois"]))}</span>'
            f'<div><a href="{e(ev["url"])}">{e(ev["nom"])}</a> · {e(ev["lieu"])}</div></li>')


def par_bassin(liste, publies, niveau):
    """Les événements d'une section, un sous-titre par bassin (s'il y en a plusieurs), triés par nom (un événement de déc.–janv. n'a pas de « premier » mois)."""
    blocs = []
    for b in publies:
        evs = sorted((x for x in liste if x["bassin"] == b["cle"]), key=lambda x: x["nom"].casefold())
        if evs:
            titre = f'<h{niveau} class="t-h3">{e(b["nom"][donnees.LANGUE])}</h{niveau}>' if len(publies) > 1 else ""
            blocs.append(f'{titre}<ul class="z-detail">{"".join(item(x) for x in evs)}</ul>')
    return "".join(blocs)


def contenu(evs, publies):
    datees = [x for x in evs if not x["hebdo"]]
    hebdo = [x for x in evs if x["hebdo"]]
    presents = [b for b in publies if any(x["bassin"] == b["cle"] for x in evs)]
    mois = [m for m in range(1, 13) if any(m in x["mois"] for x in datees)]
    sommaire = "".join(f'<li><a class="h-lien" href="#m{m}">{evenements.MOIS[m - 1].capitalize()}</a></li>' for m in mois)
    if hebdo:
        sommaire += '<li><a class="h-lien" href="#chaque-semaine">Chaque semaine</a></li>'
    sections = [f'<section class="l-section" id="m{m}" aria-labelledby="t-m{m}"><h2 class="t-h2" id="t-m{m}">'
                f'{evenements.MOIS[m - 1].capitalize()}</h2>{par_bassin([x for x in datees if m in x["mois"]], presents, 3)}</section>'
                for m in mois]
    if hebdo:
        sections.append('<section class="l-section" id="chaque-semaine" aria-labelledby="t-hebdo"><h2 class="t-h2" id="t-hebdo">'
                        f'Chaque semaine et toute l’année</h2>{par_bassin(hebdo, presents, 3)}</section>')
    return f"""<div class="s-contenu">
<section class="s-section g-page" aria-labelledby="titre">
  <header class="s-section__tete">
    <p class="t-etiquette">Agenda des escales</p>
    <h1 class="t-h1" id="titre">{TITRE}</h1>
    <p class="t-lead s-section__chapo">Régates, carnavals, festivals et fêtes de village près des mouillages, mois par mois. Chaque événement mène à la fiche de son escale.</p>
  </header>
  <nav aria-label="Mois"><ul class="h-liens">{sommaire}</ul></nav>
  {"".join(sections)}
  <p class="l-corriger">Dates indicatives : elles changent d’une année à l’autre. Vérifiez-les auprès des organisateurs avant de prévoir votre escale.</p>
</section>
</div>"""


def construire(d, publies, zones_publiees, fiches_publiees, ariane):
    """La page, au format de build.page_fixe ; `ariane(titre, url)` : le nœud JSON-LD du fil d'Ariane (build.ariane)."""
    evs = collecter(d, publies, zones_publiees, fiches_publiees)
    url = f"{SITE_URL}{CHEMIN}"
    return {"nom": NOM, "chemin": f"{donnees.LANGUE}/{NOM}/index.html", "url": url, "titre": f"{TITRE} | Portolea",
            "description": "Régates, carnavals, festivals et fêtes près des mouillages, mois par mois et par bassin : "
                           "le calendrier des escales à prévoir pendant votre croisière.",
            "json_ld": json_ld(noeuds_site() + [ariane(TITRE, url)]), "contenu": contenu(evs, publies),
            "contenu_apercu": None, "symboles": "", "scripts": ["site.js"], "index": False}
