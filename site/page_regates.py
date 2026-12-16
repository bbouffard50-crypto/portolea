"""Bourse aux équipiers, lot 6 (D120, docs/BOURSE-EQUIPIERS.md § 3.2 « Par régate », § 3.3) : une page par régate et course au
large du calendrier relu (data/review/evenements.csv, genres regate et course_au_large), ouverte aux moteurs.

- /{lg}/regates/ : la liste, par mois.
- /{lg}/regates/{slug}/ : dates, ports (liens vers les fiches), le texte du calendrier, et le tableau d'équipiers : bateaux qui
  cherchent, équipiers disponibles, lus dans annonces_publiques par le champ `regate` (migration 033) par equipiers.js.
Balisage `SportsEvent` seulement quand la prochaine édition est datée (Google exige startDate) ; jamais d'AggregateRating.
"""
import evenements
import page_compte
import page_equipiers
from composants import SITE_URL, e, icones, json_ld, noeuds_site, typo

LG = page_equipiers.LG
CHEMIN = f"/{LG}/regates/"
GENRES = ("regate", "course_au_large")


def regates(liste=None):
    """Les régates et courses au large relues, triées par premier mois puis nom ; `slug` : le deuxième segment de l'id."""
    out = [dict(x, slug=x["id"].split("/")[1]) for x in (evenements.lire() if liste is None else liste) if x["genre"] in GENRES]
    out.sort(key=lambda x: (x["mois"][0], x["nom"]))
    slugs = [x["slug"] for x in out]
    if len(slugs) != len(set(slugs)):
        raise ValueError("slug de régate en double")
    return out


def _quand(ev):
    p = evenements.a_venir(ev.get("prochaine"))
    if not p:
        return ev["quand"]
    debut, fin = p.split("/")[:2]
    f = lambda d: f"{int(d[8:])} {evenements.MOIS[int(d[5:7]) - 1]} {d[:4]}"  # noqa: E731
    return f"du {f(debut)} au {f(fin)}" if debut != fin else f(debut)


def _ports(ev, chemins_lieux, noms):
    liens = [f'<li><a href="{e(chemins_lieux[k])}">{e(noms.get(k, k.rsplit("/", 1)[-1]))}</a></li>' for k in ev["lieux"] if k in chemins_lieux]
    return f'<ul class="q-ports">{"".join(liens)}</ul>' if liens else ""


def page(ev, chemins_lieux, noms, config):
    publier = f'{page_equipiers.PUBLIER}?regate={e(ev["id"])}'
    depart = next((k for k in ev["lieux"] if k in chemins_lieux), "")
    libelle, icone = evenements.GENRES[ev["genre"]]
    contenu = "".join([
        f'<p class="t-petit"><a href="{CHEMIN}">Régates et équipages</a></p>',
        f'<h1 class="t-h1">{e(ev["nom"])} : équipiers et bateaux</h1>',
        f'<p class="q-regate__quand">{icones.svg(icone)} <span>{e(libelle)} · {e(_quand(ev))} · {e(ev["ville"])}</span></p>',
        f'<p>{e(ev["texte"])}</p>' if ev.get("texte") else "",
        f'<p class="t-petit">{e(ev["conseil"])}</p>' if ev.get("conseil") else "",
        f'<h2 class="t-h3">Ports de la régate</h2>{_ports(ev, chemins_lieux, noms)}' if _ports(ev, chemins_lieux, noms) else "",
        '<p class="k-actions">',
        f'<a class="n-btn n-btn--primaire" href="{publier}&amp;sens=equipiers{"&amp;depart=" + e(depart) if depart else ""}">Chercher des équipiers pour cette régate</a>',
        f'<a class="n-btn n-btn--secondaire" href="{publier}&amp;sens=embarquement{"&amp;depart=" + e(depart) if depart else ""}">Proposer de courir sur un bateau</a></p>',
        '<section data-tableau-regate><h2 class="t-h2">Bateaux qui cherchent un équipage</h2><ol class="q-liste" data-annonces-bateaux></ol>',
        '<p class="t-petit" data-vide-bateaux hidden>Aucun bateau ne cherche d’équipage pour l’instant : publiez la première annonce.</p>',
        '<h2 class="t-h2">Équipiers disponibles</h2><ol class="q-liste" data-annonces-equipiers></ol>',
        '<p class="t-petit" data-vide-equipiers hidden>Aucun équipier ne s’est encore proposé pour cette régate.</p></section>',
        '<p class="t-petit q-avertissement">Les dates viennent du calendrier de Portolea, relu à la main : vérifiez-les auprès de '
        'l’organisateur. Le partage des frais se fait sans bénéfice ; Portolea n’encaisse rien.</p>'])
    return (f'<link rel="stylesheet" href="/assets/equipiers.css?v={page_compte.VERSION}">'
            f'<div class="s-contenu q-bourse" data-vue="regate" data-regate="{e(ev["id"])}" data-supabase-url="{e(config["url"])}" '
            f'data-supabase-cle="{e(config["cle"])}" data-index="/assets/recherche.json">{contenu}</div>')


def accueil(liste):
    par_mois = {}
    for ev in liste:
        par_mois.setdefault(ev["mois"][0], []).append(ev)
    blocs = "".join(
        f'<h2 class="t-h3">{evenements.MOIS[m - 1].capitalize()}</h2><ul class="q-regates">'
        + "".join(f'<li><a href="{CHEMIN}{e(ev["slug"])}/">{e(ev["nom"])}</a> <span class="t-petit">{e(ev["ville"])} · {e(_quand(ev))}</span></li>' for ev in evs)
        + "</ul>" for m, evs in sorted(par_mois.items()))
    return (f'<link rel="stylesheet" href="/assets/equipiers.css?v={page_compte.VERSION}"><div class="s-contenu q-bourse">'
            '<h1 class="t-h1">Régates : trouver un équipage ou un bateau</h1>'
            '<p>Pour chaque régate et course au large du calendrier, les bateaux qui cherchent des équipiers et les équipiers '
            f'disponibles, poste par poste. Pour un trajet hors course, voyez la <a href="{page_equipiers.CHEMIN}">bourse aux équipiers</a>.</p>'
            f'{blocs}</div>')


def _evenement(ev, url, chemins_lieux):
    p = evenements.a_venir(ev.get("prochaine"))
    if not p:
        return []
    debut, fin = p.split("/")[:2]
    lieu = {"@type": "Place", "name": ev["ville"], "geo": {"@type": "GeoCoordinates", "latitude": ev["lat"], "longitude": ev["lon"]}}
    k = next((k for k in ev["lieux"] if k in chemins_lieux), None)
    if k:
        lieu["url"] = f"{SITE_URL}{chemins_lieux[k]}"
    return [{"@type": "SportsEvent", "@id": f"{url}#evenement", "name": ev["nom"], "url": url, "startDate": debut, "endDate": fin,
             "eventStatus": "https://schema.org/EventScheduled", "eventAttendanceMode": "https://schema.org/OfflineEventAttendanceMode",
             "sport": "Sailing", "location": lieu, **({"description": ev["texte"]} if ev.get("texte") else {})}]


def construire(chemins_lieux, noms=None, liste=None):
    """Les pages des régates. `chemins_lieux` : {clé d'import: chemin de fiche} ; `noms` : {clé: nom affiché}."""
    config, noms, evs = page_compte.configuration(), noms or {}, regates(liste)
    scripts = ["site.js", "equipiers.js"]
    icones.ensure_files({evenements.GENRES[g][1] for g in GENRES})

    def fiche(nom, chemin, titre, description, contenu, graphe):
        return {"nom": nom, "chemin": chemin.strip("/") + "/index.html", "url": f"{SITE_URL}{chemin}", "titre": titre,
                "description": description, "json_ld": json_ld(noeuds_site() + graphe), "contenu": typo(contenu), "contenu_apercu": None,
                "symboles": "", "scripts": scripts, "index": False, "noindex": False}
    pages = [fiche("regates", CHEMIN, "Régates : équipiers et bateaux, régate par régate | Portolea",
                   "Trouvez un bateau ou un équipage pour les régates et courses au large : postes à bord, dates, ports.", accueil(evs), [])]
    for ev in evs:
        chemin = f"{CHEMIN}{ev['slug']}/"
        pages.append(fiche(f"regate-{ev['slug']}", chemin, f"{ev['nom']} : équipiers et bateaux | Portolea",
                           f"{ev['nom']} ({ev['ville']}, {_quand(ev)}) : bateaux qui cherchent un équipage, équipiers disponibles.",
                           page(ev, chemins_lieux, noms, config), _evenement(ev, f"{SITE_URL}{chemin}", chemins_lieux)))
    return pages
