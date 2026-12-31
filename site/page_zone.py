"""Pages de destination : pays, régions, archipels et îles (D003 ; plus de hub de type par zone depuis D058),
et l'annuaire du bassin (/fr/antilles/) avec ses pages mouillages et ports. Chaque page liste les escales de la zone, liées à leur fiche quand elle existe.

Pages de pays, régions, archipels et îles (D019, D046) : drapeau, titre et décompte des escales, puis découvrir, mouillages et ports
(carte zone.js et liste du nord au sud), histoire, arriver par la mer, quand venir ; à côté, faits pratiques, mieux notés,
carte d'identité.
Faits : Wikidata (etl/wikidata_zones.py, etl/drapeaux.py) ; formalités : celles de l'accueil ; le reste est rédigé dans
site/contenu/zones/<chemin>.json quand il existe."""
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import avis_officiels
import donnees
import fiche_auto
import i18n
import page_lieu
import classement
from composants import SITE_URL, e, icones, json_ld, noeuds_site
import reperes
from page_accueil import bloc_regions
from page_lieu import ancetres, bloc_fil

ESCALES = ("mouillage", "port_marina")
REPERE_COMPTE = {**reperes.PAR_DEFAUT, donnees.BOUEES: "bouee"}  # le picto de chaque genre compté (donnees.COMPTES)
LIBELLE = {"mouillage": "Mouillage", "port_marina": "Port"}
imp = donnees.imp
ICI = Path(__file__).resolve().parent
CONTENU = ICI / "contenu/zones"
FAITS = donnees.RACINE / "data/raw/wikidata/pays.json"
DRAPEAUX = donnees.RACINE / "data/raw/wikidata/drapeaux.json"
LISTE_OUVERTE = 12  # au-delà, la liste des escales est repliée sous la carte
MIEUX_NOTES = 10  # « Les mieux notés » d'une zone, dans la colonne de droite : 10 au plus (D045, D046)
SANS_FAITS = {"US"}  # la page parle de la Floride : les chiffres des États-Unis n'y diraient rien
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
MOIS_COURTS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]


def milliers(n):
    return f"{n:,}".replace(",", "\u202f")


def lire(chemin):
    return json.loads(chemin.read_text(encoding="utf-8")) if chemin.exists() else {}


CLES_PAYS = {"langues", "monnaie", "pratique", "chiffres"}  # valent pour tout le pays : jamais dans le texte d'une île
CLES = {"_note", "nom_article", "description", "histoire", "arriver", "saisons", "evenements", "evenements_note"} | CLES_PAYS


def valider(c, pays):
    """Erreurs de format d'un texte rédigé (site/contenu/zones/*.json) ; `pays` : page de pays, sinon d'île ou d'archipel."""
    err = [f"clé inconnue : {k}" for k in c if k not in CLES]
    err += [f"clé réservée aux pays : {k}" for k in c if k in CLES_PAYS and not pays]
    for k in ("nom_article", "evenements_note", "langues", "monnaie", "_note"):
        if k in c and not (isinstance(c[k], str) and c[k].strip()):
            err.append(f"{k} : texte attendu")
    if not all(isinstance(x, str) and x.strip() for x in c.get("description", [])):
        err.append("description : liste de paragraphes")
    for k in ("histoire", "arriver", "pratique", "chiffres"):
        if not all(isinstance(x, list) and len(x) == 2 and all(isinstance(y, str) and y.strip() for y in x) for x in c.get(k, [])):
            err.append(f"{k} : liste de paires [titre, texte]")
    for k in ("saisons", "evenements"):
        for x in c.get(k, []):
            if not (isinstance(x, dict) and set(x) <= {"mois", "nom", "texte", "risque"} and x.get("nom") and x.get("texte")
                    and x.get("mois") and all(isinstance(m, int) and 1 <= m <= 12 for m in x["mois"])):
                err.append(f"{k} : {x}")
    if "navily" in json.dumps(c, ensure_ascii=False).lower():
        err.append("mention d'un guide concurrent")
    return err


def contenu_zone(relatif):
    """Texte rédigé d'une zone : site/contenu/zones/<chemin sans la langue, tirets>.json, ou {}."""
    return lire(CONTENU / (relatif.strip("/").split("/", 1)[1].replace("/", "-") + ".json"))


def formalites():
    """{chemin de pays : formalités} tirées du guide « Préparer sa croisière » (D060 ; « Quelles formalités… ») : une seule source."""
    bloc = re.search(r'<dl class="h-pays">(.*?)</dl>', (ICI / "pages/preparer-antilles.html").read_text(encoding="utf-8"), re.S).group(1)
    return {href: dd for dt, dd in re.findall(r"<dt>(.*?)</dt><dd>(.*?)</dd>", bloc, re.S) for href in re.findall(r'href="([^"]+)"', dt)}


def drapeau(code, hauteur, alt=""):
    """Vignette d'un drapeau (etl/drapeaux.py), à la hauteur voulue ; largeur tirée de l'en-tête PNG."""
    f = ICI / "assets/drapeaux" / f"{code}.png"
    if not code or not f.exists():
        return ""
    entete = f.read_bytes()[16:24]
    largeur = round(int.from_bytes(entete[:4], "big") * hauteur / int.from_bytes(entete[4:], "big"))
    return f'<img class="z-drapeau" src="/assets/drapeaux/{code}.png" alt="{e(alt)}" width="{largeur}" height="{hauteur}">'


def quand(mois):
    """[2, 3] → « févr.–mars » ; [7] → « juillet »."""
    return MOIS[mois[0] - 1] if len(mois) == 1 else f"{MOIS_COURTS[mois[0] - 1]}–{MOIS_COURTS[mois[-1] - 1]}"


def majuscule(texte):
    return texte[:1].upper() + texte[1:]


def langues(f, c):
    return c.get("langues") or majuscule(", ".join(f.get("langues", [])))


def monnaie(f, c):
    return c.get("monnaie") or majuscule(", ".join(f.get("monnaies", [])))


def codes_langues(f, c):
    """Codes des drapeaux de langue (etl/drapeaux.LANGUES) : le texte rédigé d'abord (sa première clause, celle des langues
    officielles), sinon Wikidata. Créoles et papiamento n'ont pas de drapeau et sont laissés au texte."""
    DRAPEAU = {"anglais": "EN", "français": "FR", "espagnol": "ES", "néerlandais": "NL", "portugais": "PT", "italien": "IT", "turc": "TR", "indonésien": "ID",
                "grec": "GR", "croate": "HR", "slovène": "SI", "albanais": "AL", "monténégrin": "ME", "maltais": "MT", "malgache": "MG",
                "thaï": "TH", "malais": "MY"}
    texte = (c.get("langues") or "").split(";")[0].lower() or " ".join(f.get("langues", []))
    return [code for mot, code in DRAPEAU.items() if mot in texte]


def zones_carte(d):
    """{clé de zone: champs de la mini-fiche affichée au survol d'une zone sur la carte de l'accueil (accueil.js)} :
    ce : centre (lat, lon) de ses escales ; nv : niveau d'affichage (pays tant que d'autres zones du pays ont leur page,
    sinon seul) ; p : pays ; cp : pavillon de courtoisie s'il diffère ; m, po : mouillages (champs de bouées compris) et ports, poids
    de la zone dans la recherche ; mo : monnaie ; lg : langues."""
    faits, dr = lire(FAITS), lire(DRAPEAUX)
    positions = defaultdict(list)
    for lieu in d["lieux"]:
        if lieu["type"] in ESCALES and lieu.get("lat") is not None:
            for a in ancetres(d, lieu["zone_key"]):
                positions[a["ext_key"]].append((lieu["lat"], lieu["lon"]))
    chemins_pays = defaultdict(set)  # pages d'un pays : une seule quand l'île principale partage celle du pays
    for z in d["zones"]:
        chemins_pays[z["pays"]].add(d["chemins"][z["ext_key"]])
    res = {}
    for z in d["zones"]:
        cle, relatif = z["ext_key"], d["chemins"][z["ext_key"]]
        if z["pays"] in donnees.HORS_ACCUEIL or not positions[cle]:
            continue
        c = contenu_zone(relatif) if z["niveau"] == "pays" else contenu_zone(d["chemins"][z["pays"]])
        f = faits.get(z["pays"], {}) if z["pays"] not in SANS_FAITS else {}
        lat = sum(x[0] for x in positions[cle]) / len(positions[cle])
        lon = sum(x[1] for x in positions[cle]) / len(positions[cle])
        # seul : pays réduit à une page (Dominique, Barbade…), nommé de loin comme un pays et de près comme une île
        nv = z["niveau"] if z["niveau"] != "pays" or len(chemins_pays[z["pays"]]) > 1 else "seul"
        code = dr.get(z["pays"], {}).get("courtoisie")
        x = {"ce": [round(lat, 4), round(lon, 4)], "nv": nv, "p": z["pays"],
             "m": d["par_type"][(cle, "mouillage")] + d["par_type"][(cle, donnees.BOUEES)], "po": d["par_type"][(cle, "port_marina")],
             "mo": re.split(r"[;,]", monnaie(f, c))[0].strip(), "lg": codes_langues(f, c)}
        if not (ICI / "assets/drapeaux" / f"{z['pays']}.png").exists():
            x["p"] = code  # Pays-Bas caribéens : pas de drapeau propre, celui de l'État souverain
        elif code and code != z["pays"]:
            x["cp"] = code
        res[cle] = x
    return res


def courtoisie(z, dr, court=False):
    """(code du pavillon de courtoisie, son nom) ; le pays lui-même quand il est indépendant."""
    code = dr.get(z["pays"], {}).get("courtoisie")
    if not code:  # pays d'un nouveau bassin dont etl/drapeaux.py n'a pas encore les faits
        return None, None
    nom = (donnees.PAYS_COURT.get(code, imp.PAYS[code]) if court else imp.PAYS[code]) if code == z["pays"] else dr[z["pays"]].get("nom_courtoisie")
    return (code, nom) if code else (None, None)


def bloc_puces(z, f, c, dr):
    """Sous le titre, ce qu'on vérifie avant d'appareiller : pavillon, monnaie, langue, indicatif."""
    code, nom = courtoisie(z, dr, court=True)
    puces = [("Pavillon de courtoisie", drapeau(code, 16) + e(nom) if code else ""), ("Monnaie", e(monnaie(f, c))),
             ("Langues", e(langues(f, c))), ("Indicatif", e(f.get("indicatif") or ""))]
    puces += [(k, e(v)) for k, v in c.get("pratique", [])]
    dl = "".join(f"<div><dt>{k}</dt><dd>{v}</dd></div>" for k, v in puces if v)
    return f'<dl class="z-puces">{dl}</dl>' if dl else ""


def bloc_carte(d, nom, lieux, publiees, notes=None):
    """Carte interactive des escales (zone.js), sur le fond de carte commun à ses escales, sinon celui du bassin (D109)."""
    places = [x for x in lieux if x.get("lat") is not None]
    if not places:
        return ""
    fonds = Counter(fiche_auto.fond(x) for x in places)
    fond = next(iter(fonds)) if len(fonds) == 1 and None not in fonds else (d.get("bassin") or donnees.B)["fond"]
    points = [{"n": x["nom"], "t": reperes.cle(x), "p": int(reperes.FAMILLE[reperes.cle(x)] == "port"),
               "s": reperes.libelle(x) or donnees.LIBELLE_SOUS_TYPE.get(x["sous_type"], LIBELLE[x["type"]]),
               "u": d["chemins_lieux"][x["ext_key"]] if d["chemins_lieux"][x["ext_key"]] in publiees else "",
               "la": round(x["lat"], 5), "lo": round(x["lon"], 5),
               **({"q": notes[x["ext_key"]]} if notes and x["ext_key"] in notes else {})} for x in places]
    donnees_ = json.dumps(points, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    # Les repères de carte (D112) : une image par repère présent, la légende ne montre qu'eux.
    presents = {p["t"] for p in points}
    pictos = json.dumps({c: s for c, s in reperes.images().items() if c.split("-")[0] in presents}, ensure_ascii=False).replace("</", "<\\/")
    return (f'<figure class="l-carte z-carte" data-zone-fond="/assets/carte/{fond}.pmtiles" data-zone-polices="/assets/carte/polices/">'
            f'<div class="l-carte__vue" role="region" aria-label="Carte des mouillages et ports de {e(nom)}"></div>'
            f'<figcaption class="z-legende l-corriger">{reperes.legende(presents)}'
            '<span class="z-legende__aide">Touchez un repère pour ouvrir sa fiche</span></figcaption>'
            f'<script type="application/json" data-points>{donnees_}</script>'
            f'<script type="application/json" data-icones>{pictos}</script></figure>')


def partie(cle, titre, corps, classe="l-section z-partie"):
    return (cle, titre, f'<section class="{classe}" id="{cle}" aria-labelledby="t-{cle}"><h2 class="t-h2" id="t-{cle}">{titre}</h2>{corps}</section>'
            if corps else "")


def bloc_arriver(z, c, dr, formalite):
    """Formalités, règles d'amarrage du texte rédigé, pavillon à hisser (monnaie, langues… sont sous le titre)."""
    cartes = [("Formalités", formalite)] if formalite else []
    cartes += [(e(t), e(x)) for t, x in c.get("arriver", [])]
    code, nom = courtoisie(z, dr)
    if code:
        cartes.append(("Pavillon de courtoisie", f'<strong class="z-pavillon">{drapeau(code, 24)}{e(nom)}</strong>'
                       'Sous la barre de flèche tribord, avec le pavillon Q jaune jusqu’à la fin de la clearance.'))
    o = "".join(f'<div><h3 class="t-h3">{t}</h3><p>{x}</p></div>' for t, x in cartes)
    return f'<div class="z-infos">{o}</div>' if o else ""


def bloc_saison(c):
    """L'année d'un coup d'œil (bandes sur douze mois), puis le détail de chaque saison et événement."""
    lignes = [dict(x, risque=x.get("risque", False)) for x in c.get("saisons", [])]
    lignes += sorted(c.get("evenements", []), key=lambda x: x["mois"][0])
    if not lignes:
        return ""
    tete = "".join(f'<th scope="col" title="{m}">{m[0].upper()}</th>' for m in MOIS)
    rangs = "".join(f'<tr{" class=z-risque" if x.get("risque") else ""}><th scope="row">{e(x["nom"])}</th>'
                    + "".join(f'<td{" class=z-on" if m in x["mois"] else ""}></td>' for m in range(1, 13)) + "</tr>" for x in lignes)
    detail = "".join(f'<li><span class="z-quand">{quand(x["mois"])}</span><div><strong>{e(x["nom"])}</strong> {e(x["texte"])}</div></li>' for x in lignes)
    note = f'<p class="l-corriger">{e(c["evenements_note"])}</p>' if c.get("evenements_note") else ""
    return (f'<table class="z-an" aria-hidden="true"><thead><tr><td></td>{tete}</tr></thead><tbody>{rangs}</tbody></table>'
            f'<ul class="z-detail">{detail}</ul>{note}')


def bloc_identite(f, c, z, dr, pays):
    """Carte d'identité (D054) : d'abord ce qu'on vérifie avant d'appareiller (pavillon, monnaie, langues, indicatif, pratique),
    puis, pour un pays, les faits Wikidata et les chiffres du texte rédigé. Un seul bloc, sans doublon d'indicatif."""
    puces = bloc_puces(z, f, c, dr)
    if not pays:
        return puces
    lignes = [("Capitale", f.get("capitale"))]
    if f.get("population"):
        annee = f" ({f['population_annee']})" if f.get("population_annee") else ""
        lignes.append(("Habitants", f"{milliers(f['population'])}{annee}"))
    if f.get("superficie_km2"):
        lignes.append(("Superficie", f"{milliers(f['superficie_km2'])} km²"))
        if f.get("population"):
            lignes.append(("Densité", f"{milliers(round(f['population'] / f['superficie_km2']))} habitants au km²"))
    if f.get("sommet"):
        lignes.append(("Point culminant", f"{majuscule(f['sommet']['nom'])}, {milliers(f['sommet']['altitude_m'])} m"))
    lignes += [tuple(x) for x in c.get("chiffres", []) if not (f.get("indicatif") and x[0].lower().startswith("indicatif"))]
    dl = "".join(f"<div><dt>{e(k)}</dt><dd>{e(v)}</dd></div>" for k, v in lignes if v)
    return puces + (f'<dl class="z-dl">{dl}</dl>' if dl else "")


def proposer():
    """Sous les escales d'une destination : un lieu qui manque se propose (D077)."""
    return ('<p class="z-proposer">Il manque un mouillage, un port ou un quai&nbsp;? '
            f'<a class="n-btn n-btn--secondaire" href="/{donnees.LANGUE}/proposer-un-lieu/">{icones.svg("map-pin-plus")}Proposer un lieu</a></p>')


def blocs_zone(d, z, nom, relatif, lieux, escales, publiees, sources, c=None, iles="", ouvert="", n_liste=None):
    """Les parties d'une page de destination, dans l'ordre d'un équipage qui prépare son escale :
    où s'arrêter, comment arriver, quand venir, puis l'île elle-même. Renvoie (drapeau, puces, chapô, parties).
    `iles` : les cartes des sous-zones d'un groupement (D053) ; `ouvert` : ses escales hors sous-zone, toujours visibles ;
    `n_liste` : les escales de la liste repliée, quand `iles` contient déjà des escales visibles (pays à plusieurs bassins)."""
    faits, dr, formalite = sources
    cl = c
    c = contenu_zone(relatif)
    # Une île reprend de son pays ce qui vaut partout (langues, monnaie, pratique) et ajoute à ses saisons et
    # événements ceux du pays : jours fériés et saison cyclonique la concernent aussi.
    cp = contenu_zone(d["chemins"][z["pays"]]) if d["chemins"][z["pays"]] != relatif else {}
    c = {**c, **{k: c.get(k) or cp.get(k) for k in ("langues", "monnaie", "pratique", "evenements_note") if c.get(k) or cp.get(k)},
         **{k: list({x["nom"]: x for x in cp.get(k, []) + c.get(k, [])}.values()) for k in ("saisons", "evenements")}}  # l'île l'emporte à nom égal
    f = faits.get(z["pays"], {}) if z["pays"] not in SANS_FAITS else {}
    chapo = compte(lieux, publiees, d)
    carte = bloc_carte(d, nom, lieux, publiees, cl["notes"] if cl else None)
    if escales and (len(lieux) > LISTE_OUVERTE or iles):  # la carte (et les cartes d'îles) les montrent déjà : la liste ne repousse pas la suite
        n = n_liste if n_liste is not None else len(lieux) - ouvert.count("<li>")
        escales = f'<details class="z-liste"><summary class="n-btn n-btn--secondaire">Voir la liste des {n} escales</summary>{escales}</details>'
    escales = carte + iles + ouvert + escales + proposer()
    paragraphes = "".join(f"<p>{e(x)}</p>" for x in c.get("description", []))
    histoire = "".join(f'<li><span class="z-frise__date">{e(a)}</span><p>{e(t)}</p></li>' for a, t in c.get("histoire", []))
    pays = z["niveau"] == "pays" or d["chemins"][z["pays"]] == relatif
    avis = avis_officiels.encadre(z["ext_key"], d)  # D064 : avant le texte, daté, organisme cité
    parties = [partie("decouvrir", f"Découvrir {c.get('nom_article', nom)}", avis + paragraphes),
               partie("escales", "Mouillages et ports", escales),
               partie("histoire", "Un peu d’histoire", histoire and f'<ol class="z-frise">{histoire}</ol>'),
               partie("arriver", "Arriver par la mer", bloc_arriver(z, c, dr, formalite.get(d["chemins"][z["pays"]]))),
               partie("saison", "Quand venir", bloc_saison(c)),
               partie("palmares", "Les meilleurs spots", bloc_mieux_notes(d, lieux, cl, z) if cl else "", "l-bref"),
               partie("identite", "Carte d’identité", bloc_identite(f, c, z, dr, pays), "l-bref")]
    code = z["pays"]
    return (drapeau(code, 40, f"Drapeau : {imp.PAYS[code]}"), "", e(chapo), parties,
            bool(carte))


def lien(lieu, url, publiees, notes=None):
    """Une escale : pilule vers sa fiche (avec son Portolea score, D045), ou pilule pointillée quand la fiche reste à écrire."""
    libelle = reperes.libelle(lieu) or donnees.LIBELLE_SOUS_TYPE.get(lieu["sous_type"], LIBELLE[lieu["type"]])
    note = (notes or {}).get(lieu["ext_key"])
    # D115 : « libellé · note » forme un bloc commun à toutes les pages (quelques centaines de couples, traduits une fois)
    type_ = e(libelle)
    if note is not None:
        type_ += f" · {page_lieu._dec(note)}/10"
    if url in publiees:
        return f'<li><a class="h-lien" href="{url}">{e(lieu["nom"])}<span class="h-lien__n">{type_}</span></a></li>'
    return (f'<li><span class="h-lien h-lien--sans">{e(lieu["nom"])}<span class="h-lien__n">{type_} · '
            'fiche à venir</span></span></li>')


def groupes(d, lieux, cle_de_groupe, nom_de_groupe, url_de_groupe, publiees, notes=None):
    """Les escales réparties en groupes (île, archipel ou pays), chacun titré et lié à sa page."""
    par_groupe = defaultdict(list)
    for lieu in lieux:
        par_groupe[cle_de_groupe(lieu)].append(lieu)
    o = []
    for cle, membres in par_groupe.items():
        membres.sort(key=lambda x: -(x["lat"] if x.get("lat") is not None else -90))  # du nord au sud, comme on longe la côte
        items = "".join(lien(x, d["chemins_lieux"][x["ext_key"]], publiees, notes) for x in membres)
        titre = ""
        if len(par_groupe) > 1 or cle is not None:
            nom = e(nom_de_groupe(cle))
            titre = f'<h3 class="t-h3"><a href="{url_de_groupe(cle)}">{nom}</a></h3>' if url_de_groupe(cle) else f'<h3 class="t-h3">{nom}</h3>'
        o.append(f'<section class="h-region">{titre}<ul class="h-liens">{items}</ul></section>')
    return f'<div class="h-regions">{"".join(o)}</div>'


MARINAS = ("Marina", "leisure=marina")


def bloc_iles(d, enfants, lieux, enfant, c, publiees):
    """Zone de groupement (pays, archipel, région ; D053) : une carte par sous-zone qui a des escales, du nord au sud :
    nom, niveau, mouillage le mieux noté, marina ou port, nombre de mouillages et de ports (liens vers la page de la sous-zone)."""
    par_enfant = defaultdict(list)
    for x in lieux:
        k = enfant(x)
        if k:
            par_enfant[k].append(x)

    def latitude(k):
        lats = [x["lat"] for x in par_enfant[k] if x.get("lat") is not None]
        return -(sum(lats) / len(lats)) if lats else 90

    o = []
    for k in sorted(par_enfant, key=latitude):
        z, membres = enfants[k], par_enfant[k]

        def court(lieu, ile=z["nom"]):  # « Mustique : Britannia Bay / Lovell » -> « Britannia Bay » : l'île est déjà le titre de la carte
            return donnees.nom_court(re.sub(rf"^{re.escape(ile)} : ", "", lieu["nom"]))

        lignes = ""
        cles = classement.classes(membres, c)
        if cles:
            top = next(x for x in membres if x["ext_key"] == cles[0])
            lignes += (f'<p class="h-ile__top">Mieux noté&nbsp;: <a href="{d["chemins_lieux"][cles[0]]}">{e(court(top))}</a> '
                       f'{page_lieu._dec(c["fiches"][cles[0]]["note"])}/10</p>')
        ports = sorted((x for x in membres if x["type"] == "port_marina"), key=lambda x: (x["sous_type"] not in MARINAS, x["nom"]))
        if ports:
            p, url = ports[0], d["chemins_lieux"][ports[0]["ext_key"]]
            nom_ = f'<a href="{url}">{e(court(p))}</a>' if url in publiees else e(court(p))
            reste = f" et {len(ports) - 1} autre{'s' if len(ports) > 2 else ''}" if len(ports) > 1 else ""
            lignes += f'<p class="h-ile__top">{reperes.libelle(p) or "Port"}&nbsp;: {nom_}{reste}</p>'
        types = ""
        for t in donnees.COMPTES:
            n = sum(donnees.genre_compte(x) == t for x in membres)
            if not n:
                continue
            texte = donnees.nombre(n, t)
            texte = f'<a href="{d["chemins"][k]}#escales" aria-label="{e(z["nom"])} : {texte}">{texte}</a>'
            types += f'<li>{reperes.svg(REPERE_COMPTE[t], 22, classe="n-repere__svg n-repere--liste")}{texte}</li>'
        o.append(f'<li class="h-ile"><h3 class="h-ile__nom"><a href="{d["chemins"][k]}">{e(z["nom"])}</a></h3>'
                 f'<p class="h-ile__zone">{donnees.NIVEAU[z["niveau"]]}</p>{lignes}<ul class="h-ile__types">{types}</ul></li>')
    return f'<ul class="h-iles">{"".join(o)}</ul>' if o else ""


CONFIANCE = {"elevee": "confiance élevée", "moyenne": "confiance moyenne"}


def bloc_classement(d, cles, c, bassin=False):
    """Liste classée des mouillages (D045) : rang, nom, zone, libellé et confiance, points forts, badge des tops, note.
    Le rang est celui de la zone de référence du mouillage (`bassin` : son rang dans le bassin)."""
    par_cle = {x["ext_key"]: x for x in d["lieux"]}
    o = []
    for k in cles:
        r, f, lieu = c["rangs"][k], c["fiches"][k], par_cle[k]
        zone = d["par_cle"][lieu["zone_key"]]
        ou = donnees.nom_zone(zone) if zone["niveau"] == "pays" else f'{zone["nom"]}, {imp.PAYS[zone["pays"]]}'
        forts = f'<span class="n-lieu__faits">{e(", ".join(f["forts"]))}</span>' if f["forts"] else ""
        top = (f'<span class="n-badge n-badge--top">{icones.svg("star")}{classement.top(r)} · {e(r["zone_nom"])}</span>' if r["top"] else "")
        o.append(f'<li class="z-rang"><span class="z-rang__n">{c["bassin"][k] if bassin else r["rang"]}</span>'
                 f'<a class="n-lieu n-lieu--plat" href="{d["chemins_lieux"][k]}"><span class="z-rang__corps">'
                 f'<span class="n-lieu__nom">{e(donnees.nom_court(lieu["nom"]))}</span>'
                 f'<span class="n-lieu__zone">{e(ou)} · {e(f["libelle"])} · {CONFIANCE[f["confiance"]]}</span>{forts}{top}</span>'
                 f'<span class="z-rang__note">{page_lieu._dec(f["note"])}<small>/10</small></span></a></li>')
    return f'<ol class="z-classement">{"".join(o)}</ol>' if o else ""


def bloc_mieux_notes(d, lieux, c, z):
    """Pages de zone (D045, D046, D054) : dans la colonne de droite, les escales classées de la zone du mieux noté au moins bien,
    10 au plus : rang, picto (mouillage ou port), nom, son île quand ce n'est pas la zone de la page, Portolea score, lien vers la fiche."""
    par_cle = {x["ext_key"]: x for x in d["lieux"]}
    o = []
    rang = 0
    for k in classement.palmares(lieux, c)[:MIEUX_NOTES]:
        lieu, zone = par_cle[k], d["par_cle"][par_cle[k]["zone_key"]]
        ile = f'<span class="z-top__ile">{e(zone["nom"])}</span>' if d["chemins"][zone["ext_key"]] != d["chemins"][z["ext_key"]] else ""
        # hors classement (note sur peu de critères) : « estimée », sans numéro de rang
        num, est = ("–", '<span class="z-top__est">estimée</span>') if k not in c["rangs"] else (str(rang := rang + 1), "")
        o.append(f'<li><span class="z-top__n">{num}</span><a href="{d["chemins_lieux"][k]}">'
                 f'{reperes.svg(reperes.cle(lieu), 22, classe="n-repere__svg n-repere--liste")}'
                 f'<span class="z-top__nom">{e(donnees.nom_court(lieu["nom"]))}{ile}</span></a>'
                 f'<span class="z-top__note">{page_lieu._dec(c["notes"][k])}<small>/10</small>{est}</span></li>')
    return (f'<ol class="z-top">{"".join(o)}</ol><p class="l-corriger">Portolea score sur 10, du mieux noté au moins bien, calculé '
            "d’après les caractéristiques connues de chaque mouillage de nuit, sans avis de membres pour l’instant. "
            "Une note estimée n’entre pas dans le classement.</p>") if o else ""


PHOTOS_ZONE, VIDEOS_ZONE = 6, 3  # D054 : sans média propre, une zone emprunte ceux de ses escales, les mieux notées d'abord


def presentation(zone, nom, medias, lieux=(), c=None):
    """Ce que l'admin a saisi pour la zone (D015) : (texte et activités, galerie, vidéos).
    Le texte : paragraphes séparés par une ligne vide. `medias` : (photos validées, vidéos validées, dimensions).
    Sans photo ni vidéo propre (D054), la zone montre celles de ses escales : une par escale, les mieux notées d'abord, puis du nord au sud."""
    photos_, videos_, dims = medias
    paragraphes = "".join(f"<p>{e(x.strip())}</p>" for x in (zone.get("texte") or "").split("\n\n") if x.strip())
    photos = [p for p in photos_.get(zone["ext_key"], []) if p["id"] in dims]
    videos = videos_.get(zone["ext_key"], [])
    if lieux and not (photos or videos):
        classes = classement.classes(lieux, c) if c else []
        ordre = sorted(lieux, key=lambda x: (x["ext_key"] not in classes, classes.index(x["ext_key"]) if x["ext_key"] in classes else 0,
                                             -(x["lat"] if x.get("lat") is not None else -90)))
        photos = [p for x in ordre for p in photos_.get(x["ext_key"], [])[:1] if p["id"] in dims][:PHOTOS_ZONE]
        vues, videos = set(), []
        for x in ordre:  # une vidéo par escale, jamais deux fois la même : deux escales voisines partagent souvent la même vidéo
            v = next((v for v in videos_.get(x["ext_key"], []) if v["id"] not in vues), None)
            if v:
                vues.add(v["id"]), videos.append(v)
        videos = videos[:VIDEOS_ZONE]
    galerie = page_lieu.bloc_galerie(nom, photos, dims, False) if photos else ""
    return (paragraphes + page_lieu.bloc_activites(zone.get("activites")), galerie, page_lieu.bloc_videos(videos, False),
            photos[0]["id"] if photos else None)  # image de partage (D084)


def colonnes(titre_, chapo, texte, puces, galerie, videos, parties):
    """Page de zone (D046) : la grille des fiches (D022, lieu.html). À gauche, le titre, le décompte des escales puis les
    parties dans l'ordre d'un équipage (escales, arrivée, saison, découverte, histoire) ; à droite, colonne collante,
    « En bref » (pavillon, monnaie, langues…), la carte d'identité, les photos et les vidéos. Sur téléphone, une colonne :
    titre, en bref, photos, sommaire, parties, vidéos, identité (site.css, l'ordre des fiches)."""
    p = {cle: corps for cle, _, corps in parties}
    entete = f'<header class="l-titre">{titre_}<p class="t-lead s-section__chapo">{chapo}</p>{texte}</header>'
    bref = (f'<section class="l-bref" id="bref" aria-labelledby="t-bref"><h2 class="u-masque" id="t-bref">En bref</h2>{puces}</section>'
            if puces else "")
    ordre = ("decouvrir", "escales", "histoire", "arriver", "saison")  # les meilleurs spots et l'identité restent à côté
    sommaire = ""  # D054 : plus d'onglets sur les pages de zone
    principal = "".join(p[k] for k in ordre)
    return (f'<div class="s-contenu l-corps"><div class="l-cote">{bref}{p["palmares"]}{p["identite"]}{galerie}{videos}</div>'
            f'<div class="l-principal">{entete}{sommaire}{principal}</div></div>')


def page(etapes, etiquette, titre, chapo, corps, relatif, titre_page, description, tete=("", "", ""), scripts=(), drapeau_="", puces="",
         parties=()):
    """`tete` : (texte et activités, galerie, vidéos) de presentation(), pour les pages de zone ;
    `drapeau_`, `puces` et `parties` : le drapeau à côté du titre, les faits pratiques dessous et le reste (blocs_zone)."""
    texte, galerie, videos = tete[:3]
    partage = tete[3] if len(tete) > 3 else None
    titre_ = f'<p class="t-etiquette{" l-bref__sur" if parties else ""}">{e(etiquette)}</p><h1 class="t-h1">{e(titre)}</h1>'
    if drapeau_:
        titre_ = f'<div class="z-titre">{drapeau_}<div>{titre_}</div></div>'
    fil = f'<nav class="l-fil" aria-label="Fil d’Ariane">{bloc_fil(etapes)}</nav>'
    if parties:
        contenu = f'<div class="s-contenu">{fil}</div>{colonnes(titre_, chapo, texte, puces, galerie, videos, parties)}'
    else:
        entete = f'<header class="s-section__tete">{titre_}<p class="t-lead s-section__chapo">{chapo}</p>{puces}{texte}</header>{galerie}'
        contenu = f'<div class="s-contenu">{fil}<section class="s-section">{entete + corps}{videos}</section></div>'
    url = f"{SITE_URL}{relatif}"
    graphe = noeuds_site() + [
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": i, "name": n, "item": f"{SITE_URL}{u or relatif}"} for i, (n, u) in enumerate(etapes, 1)]},
        {"@type": "CollectionPage", "@id": url, "url": url, "name": titre_page, "description": description,
         "inLanguage": donnees.LANGUE, "isPartOf": {"@id": f"{SITE_URL}/#site"}, "dateModified": donnees.DATE_DONNEES_ISO},
    ]
    return {"nom": relatif.strip("/").replace("/", "-"), "chemin": relatif.strip("/") + "/index.html", "url": url,
            "relatif": relatif, "titre": titre_page, "description": description, "json_ld": json_ld(graphe),
            "contenu": contenu, "contenu_apercu": None, "symboles": "",
            "meta_image": f'<meta property="og:image" content="{SITE_URL}/assets/photos/{partage}-960.webp">' if partage else "",
            "scripts": (["site.js", "lieu.js"] if galerie or videos or parties else ["site.js"]) + list(scripts), "index": False}  # galerie, lecteur, sommaire, colonne collante


def compte(lieux, publiees, d):
    """« 12 mouillages, 3 champs de bouées et 4 ports répertoriés, dont 17 avec leur fiche. Données vérifiées le … »."""
    n = Counter(donnees.genre_compte(x) for x in lieux)
    texte = donnees.decompte(n)
    fiches = sum(d["chemins_lieux"][x["ext_key"]] in publiees for x in lieux)
    if not texte:
        return "Aucun mouillage ni port répertorié pour l’instant."
    date = (d.get("bassin") or {}).get("date_donnees") or donnees.DATE_DONNEES  # un bassin ouvert plus tard a sa propre date
    if sum(n[g] for g in donnees.COMPTES) == 1:  # accord au singulier (recette du 16/12 : « 1 port répertoriés »)
        return f'{texte} répertorié, {"avec sa fiche" if fiches else "sans fiche pour l’instant"}. Données vérifiées le {date}.'
    avec = "avec sa fiche" if fiches == 1 else "avec leur fiche"
    return f'{texte} répertoriés, dont {fiches} {avec}. Données vérifiées le {date}.'


# Article des zones sans texte rédigé (bassins ouverts par D114) : « les Seychelles », « la Turquie » ; les îles s'en passent.
ARTICLES = lire(ICI / "contenu/articles-zones.json")


def titre_mouillages(article):
    """Titre d'une page de zone : « Mouillages de la Floride », « du Panama », « des Abacos », « d’Antigua » (article du nom_article, ou le nom)."""
    if article.startswith("les "):
        return "Mouillages des " + article[4:]
    if article.startswith("le "):
        return "Mouillages du " + article[3:]
    if article.startswith(("la ", "l’", "l'")):
        return "Mouillages de " + article
    if article[:1] in "AEIOUÉÈÊÂÎÔÛ":
        return "Mouillages d’" + article
    return "Mouillages de " + article


# Titres des pages de zone dans les autres langues (D0xx) : le nom de la zone, puis le gabarit de la langue.
TITRE_LG = {"en": "{} anchorages", "de": "Ankerplätze in {}", "es": "Fondeaderos de {}", "pl": "Kotwicowiska: {}"}
NOM_PAGE_LG = {  # la page du pays et celle de la région Floride parlent de la Floride (Wikidata donne « United States »)
    "US": {"en": "Florida", "de": "Florida", "es": "Florida", "pl": "Floryda"},
    "US/region:Floride": {"en": "Florida", "de": "Florida", "es": "Florida", "pl": "Floryda"},
    "SX": {"en": "Sint Maarten", "de": "Sint Maarten", "es": "Sint Maarten", "pl": "Sint Maarten"},  # Wikidata : « San Martín » pour les deux
}


def nom_lg(z, lg, article):
    """Le nom de la zone dans la langue : pays d'après Wikidata, sinon le nom français court (îles, archipels)."""
    if z["ext_key"] in NOM_PAGE_LG:
        return NOM_PAGE_LG[z["ext_key"]][lg]
    if z["niveau"] != "pays":
        return z["nom"]
    return i18n.libelle(z["ext_key"], lg) or re.sub(r"^(la |le |les |l’|l')", "", article or donnees.nom_zone(z))


def titres_zones(d):
    """{clé de zone : (h1 français, {langue : titre})} des pages de zone, uniques dans chaque langue (D0xx).
    Quand deux pages portent le même titre, la page non pays reçoit le nom de son parent entre parenthèses."""
    zones = [z for z in d["zones"] if z["pays"] not in donnees.HORS_ACCUEIL]
    brut = {}
    for z in zones:
        article = contenu_zone(d["chemins"][z["ext_key"]]).get("nom_article") or ARTICLES.get(z["ext_key"])
        h1 = titre_mouillages(article or donnees.nom_zone(z))
        brut[z["ext_key"]] = [h1, {lg: TITRE_LG[lg].format(nom_lg(z, lg, article)) for lg in TITRE_LG}]
    for cle in ["fr", *TITRE_LG]:
        valeur = (lambda v: v[0]) if cle == "fr" else (lambda v, c=cle: v[1][c])
        compte = Counter(valeur(v) for v in brut.values())
        for z in zones:
            v = brut[z["ext_key"]]
            if compte[valeur(v)] < 2 or z["niveau"] == "pays" or z.get("parent") not in d["par_cle"]:
                continue
            p = d["par_cle"][z["parent"]]
            nom_p = i18n.libelle(p["ext_key"], cle) or donnees.nom_zone(p)
            if cle == "fr":
                v[0] = f"{v[0]} ({nom_p})"
            else:
                v[1][cle] = f"{v[1][cle]} ({nom_p})"
    return {k: (v[0], v[1]) for k, v in brut.items()}


def traductions_titres(d):
    """{langue : {texte français : traduction}} des h1 et <title> des pages de zone, à ranger dans data/traductions (i18n.ecrire)."""
    out = {lg: {} for lg in TITRE_LG}
    for h1, lgs in titres_zones(d).values():
        for lg, t in lgs.items():
            out[lg][h1] = t
            out[lg][f"{h1} | Portolea"] = f"{t} | Portolea"
    return out


def description_zone(nom, lieux):
    """« Bahamas : 120 mouillages et 40 ports, … » : sans préposition devant le nom (« de Bahamas ») et avec ses chiffres (D084)."""
    compte = donnees.decompte(Counter(donnees.genre_compte(x) for x in lieux))
    if not compte:
        return f"{nom} : aucun mouillage ni port répertorié pour l’instant."
    return f"{nom} : {compte}, avec abri, services et formalités, fiche par fiche."[:155]


def fusion_page(classements):
    """Le classement d'une page de pays à plusieurs bassins (D114) : notes et rangs de chaque bassin, ses escales classées
    puis estimées du mieux noté au moins bien, tous bassins confondus."""
    res = {**classements[0], "notes": {}, "rangs": {}, "fiches": {}}
    for c in classements:
        for cle in ("notes", "rangs", "fiches"):
            res[cle].update(c.get(cle, {}))

    def par_note(cles):
        return sorted(cles, key=lambda k: -res["notes"].get(k, 0))
    palmares_ = [k for c in classements for k in c.get("palmares", [])]
    res["palmares"] = par_note([k for k in palmares_ if k in res["rangs"]]) + par_note([k for k in palmares_ if k not in res["rangs"]])
    res["par_zone"] = {**res["par_zone"], None: par_note([k for c in classements for k in c["par_zone"].get(None, [])])}
    return res


def construire(d, publiees, c=None, par_bassin=None):
    """Les pages de destination d'un bassin (`d` : donnees.vue, D109). `publiees` : chemins des fiches construites ;
    `c` : classement.calculer de ce bassin (D045). `par_bassin` : {clé : (vue, classement)} de tous les bassins ; un pays
    présent dans plusieurs (D114 : la France, l'Espagne, le Maroc) a une seule page, faite avec le premier, qui montre
    les zones de chaque bassin sous son nom."""
    c = c or classement.VIDE
    mots = donnees.libelles(d["bassin"])
    ici = (mots["nom"], mots["url"])
    escales = [x for x in d["lieux"] if x["type"] in ESCALES]
    dans = defaultdict(list)  # zone -> ses escales, sous-zones comprises
    for lieu in escales:
        for z in ancetres(d, lieu["zone_key"]):
            dans[z["ext_key"]].append(lieu)
    pages, faites = [], set()
    medias = (fiche_auto.photos_validees(), fiche_auto.videos_validees(), page_lieu.index_photos())
    sources = (lire(FAITS), lire(DRAPEAUX), formalites())

    # Deux pages de zone au même nom dans un pays (Great Guana Cay des Abacos et des Exumas) : titres départagés
    chemins_par_nom = defaultdict(set)
    for z in d["zones"]:
        chemins_par_nom[(donnees.nom_zone(z), z["pays"])].add(d["chemins"][z["ext_key"]])
    titres = titres_zones(d)
    ordre = list(par_bassin or {})
    zones_de = {k: {x["ext_key"] for x in v["zones"]} for k, (v, _) in (par_bassin or {}).items()}

    for z in d["zones"]:  # les parents précèdent leurs enfants
        cle, relatif = z["ext_key"], d["chemins"][z["ext_key"]]
        if relatif in faites or z["pays"] in donnees.HORS_ACCUEIL:
            continue
        faites.add(relatif)
        autres = [k for k in ordre if k != d["bassin"]["cle"] and cle in zones_de[k]]
        if any(ordre.index(k) < ordre.index(d["bassin"]["cle"]) for k in autres):
            continue  # D114 : déjà faite avec un bassin précédent
        nom = donnees.nom_zone(z)
        etapes, vus = [("Portolea", f"/{donnees.LANGUE}/")] + ([] if autres else [ici]), set()
        for a in ancetres(d, cle):
            if d["chemins"][a["ext_key"]] not in vus:
                vus.add(d["chemins"][a["ext_key"]])
                etapes.append((donnees.nom_zone(a), d["chemins"][a["ext_key"]]))
        fil = etapes[:-1] + [(nom, None)]
        # Les escales groupées par sous-zone directe (celle qui mène à l'escale), les escales de la zone même à part.
        vues = [(d, c, dans[cle])] + [(par_bassin[k][0], par_bassin[k][1],
                                       [x for x in par_bassin[k][0]["lieux"] if x["type"] in ESCALES
                                        and cle in {a["ext_key"] for a in ancetres(d, x["zone_key"])}]) for k in autres]
        enfants = {x["ext_key"]: x for v, _, _ in vues for x in v["zones"]
                   if x["parent"] == cle and d["chemins"][x["ext_key"]] != relatif}

        def enfant(lieu, enfants=enfants):
            return next((a["ext_key"] for a in ancetres(d, lieu["zone_key"]) if a["ext_key"] in enfants), None)

        def nom_groupe(k, nom=nom, enfants=enfants):
            return enfants[k]["nom"] if k else f"{nom} : autres escales"

        def url_groupe(k, enfants=enfants):
            return d["chemins"][k] if k else None

        lieux = [x for _, _, ls in vues for x in ls]
        cz = fusion_page([r for _, r, _ in vues]) if autres else c
        # Un groupement (D053) : une carte par sous-zone, ses escales hors sous-zone toujours visibles, la liste par sous-zone repliée.
        # Un pays à plusieurs bassins (D114) : les cartes et escales visibles de chaque bassin, sous son nom.
        sections = [(v, r, ls, bloc_iles(v, enfants, ls, enfant, r, publiees)) for v, r, ls in vues]
        iles, ouvert, par_sous_zone, n_liste = "", "", lieux, None
        if any(s[3] for s in sections):
            par_sous_zone = [x for x in lieux if enfant(x) is not None]
            for v, r, ls, iles_ in sections:
                directs = [x for x in ls if enfant(x) is None]
                o = (f'<h3 class="t-h3">{e(nom_groupe(None))}</h3>'
                     + groupes(v, directs, lambda x: None, nom_groupe, url_groupe, publiees, r["notes"])) if directs else ""
                if autres:
                    iles += f'<h3 class="t-h3 z-bassin">{e(v["bassin"]["nom"][donnees.LANGUE])}</h3>{iles_}{o}' if iles_ or o else ""
                else:
                    iles, ouvert = iles_, o
            n_liste = len(par_sous_zone) if autres else None
        corps = groupes(d, par_sous_zone, enfant, nom_groupe, url_groupe, publiees, cz["notes"]) if par_sous_zone else ""  # D046 : sans lien vers les hubs
        if not lieux and enfants:
            corps += '<ul class="h-liens">' + "".join(
                f'<li><a class="h-lien" href="{d["chemins"][k]}">{e(x["nom"])}</a></li>' for k, x in enfants.items()) + "</ul>"
        ou = imp.PAYS[z["pays"]] if z["niveau"] != "pays" else mots["nom"]
        precis = ""
        if len(chemins_par_nom[(nom, z["pays"])]) > 1:
            parent = donnees.nom_zone(d["par_cle"][z["parent"]]) if z.get("parent") in d["par_cle"] else None
            ou = f'{parent if parent not in (None, nom, ou) else donnees.NIVEAU[z["niveau"]].lower()}, {ou}'
            precis = f" ({ou})"
        dz = ({**d, "bassin": {**d["bassin"], "fond": "monde"}, "lieux": [x for v, _, _ in vues for x in v["lieux"]]}
              if autres else d)  # deux bassins : le fond de carte mondial, les lieux des deux
        drapeau_, puces, chapo, parties, carte = blocs_zone(dz, z, nom, relatif, lieux, corps, publiees, sources, cz, iles, ouvert, n_liste)
        h1 = titres[z["ext_key"]][0]
        pages.append(page(fil, donnees.NIVEAU[z["niveau"]], h1, chapo, "", relatif,
                          f"{h1} | Portolea",
                          description_zone(nom + precis, lieux),
                          presentation(z, nom, medias, lieux, cz), ["carte.js", "zone.js"] if carte else [], drapeau_, puces, parties))
        # D084 : sans escale ni texte, la page n'est que du gabarit ; hors moteurs et hors plan du site jusqu'à sa première escale
        pages[-1]["noindex"] = not lieux and not (z.get("texte") or "").strip()

    # L'annuaire du bassin et ses deux hubs, groupés par pays.
    racine = f"/{donnees.LANGUE}/"
    fil = [("Portolea", racine)]
    corps = (f'<ul class="h-liens"><li><a class="h-lien" href="{ici[1]}mouillages/">Tous les mouillages</a></li>'
             f'<li><a class="h-lien" href="{ici[1]}ports/">Tous les ports et marinas</a></li></ul>'
             f'<div class="h-regions">{bloc_regions(d)}</div>')
    du = mots["du"]
    pages.append(page(fil + [(ici[0], None)], "Bassin", f"Toutes les destinations {du}",
                      e(compte(escales, publiees, d)), corps, ici[1],
                      f"Destinations {du} : mouillages et ports par pays | Portolea",
                      f"{mots['etendue_maj']} : les pays, îles et archipels {du}, et leurs mouillages et ports."))

    for type_ in ESCALES:
        pluriel = donnees.TYPES[type_][2]
        choisis = sorted((x for x in escales if x["type"] == type_ and d["par_cle"][x["zone_key"]]["pays"] not in donnees.HORS_ACCUEIL),
                         key=lambda x: imp.PAYS[d["par_cle"][x["zone_key"]]["pays"]])
        chapo_, corps_ = compte(choisis, publiees, d), groupes(d, choisis, lambda x: d["par_cle"][x["zone_key"]]["pays"], lambda k: imp.PAYS[k],
                                                              lambda k: d["chemins"][k], publiees, c["notes"])
        if type_ == "mouillage" and c["par_zone"].get(None):
            genre = {x["ext_key"]: donnees.genre_compte(x) for x in d["lieux"]}
            n = donnees.decompte(Counter(genre[k] for k in c["par_zone"][None]))  # « 177 mouillages et 13 champs de bouées »
            chapo_ = f"{n} classés par Portolea score, du mieux noté au moins bien, toutes îles confondues. {chapo_}"
            corps_ = (bloc_classement(d, c["par_zone"][None], c, bassin=True)
                      + f'<h2 class="t-h2">Tous les mouillages, pays par pays</h2>{corps_}')
        pages.append(page(fil + [ici, (pluriel.capitalize(), None)], "Bassin", f"{pluriel.capitalize()} {du}",
                          e(chapo_), corps_,
                          f"{ici[1]}{donnees.TYPES[type_][0]}/", f"{pluriel.capitalize()} {du} | Portolea",
                          f"Tous les {pluriel} {du} répertoriés par Portolea, pays par pays."))
    return pages
